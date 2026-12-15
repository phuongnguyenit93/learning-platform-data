# Limiting Input Data and Testing Malicious XML with StAX (Java 17+)

## 1. Why Does a Fast XML Parser Still Need Limits?

Java's **StAX (Streaming API for XML)** processes XML sequentially via `XMLStreamReader` or `XMLEventReader`, typically without building a full DOM. However, **streaming does not automatically mean input XML is safe**. A request carrying XML that is too large, too deep, packed with millions of attributes/elements, containing a gigantic text field, or declaring external entities can still slow down the application, exhaust the heap, tie up connections, or access external resources if the parser is misconfigured.

This topic focuses on two complementary tasks:

1. **Multi-layered input limits:** capping bytes from the source; capping element count, depth, attributes, text units, and business records directly inside the StAX event loop; and enforcing timeouts, concurrency limits, and resource budgets across HTTP/JDBC/files.
2. **Controlled testing of malicious XML:** building a suite of valid and invalid XML samples to prove each limit works, detect weak XXE/DTD configurations, verify cleanup, and avoid drawing false conclusions from a single test.

Crucial point: **No single flag solves all XML attacks.** `XMLInputFactory.SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` mitigate many DTD/entity risks, yet **do not** replace limits on size, depth, attributes, text, or time. Conversely, capping bytes alone **does not** prevent XXE from accessing files or the network when DTDs are enabled.

Example protection flow:

```text
HTTP / file / JDBC / import
           |
  [1] Authentication + source allowlist
           |
  [2] Transfer/compressed-size policy
           |
  [3] Bounded InputStream: max decoded XML bytes
           |
  [4] XMLInputFactory: block DTD/external entities
           |         + external DTD protocols = ""
           |         + deny XMLResolver
           |
  [5] XMLStreamReader / XMLEventReader
           |
  [6] Element/depth/attributes/text counters
           |
  [7] Validate namespaces / structure / business data
           |
  [8] Bounded sink + deadlines + backpressure
           |
  [9] Close parser, close input, rollback/cleanup if needed
```

**Special Note:** All guidance uses APIs supported on Java 17 and above, noting modern JAXP/StAX provider and JDK behaviors. Never use legacy XML parser code lacking XXE protection.

### 1.1. Scope and Core APIs

| Component | API | Effect |
| --- | --- | --- |
| Parser factory | `javax.xml.stream.XMLInputFactory` | Creates parsers, disables DTDs/external entities, sets provider-supported security limits. |
| Cursor parser | `javax.xml.stream.XMLStreamReader` | Iterates `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, and counts limits. |
| Event parser | `javax.xml.stream.XMLEventReader` | Receives `XMLEvent` objects; likewise requires limits and hardening. |
| XML security constants | `javax.xml.XMLConstants` | Sets `ACCESS_EXTERNAL_DTD` when supported by provider. |
| I/O | `java.io.InputStream` / `FilterInputStream` / `Reader` | Limits actual data read and closes sources properly. |
| JDK XML processing limits | `jdk.xml.maxElementDepth`, `jdk.xml.elementAttributeLimit`, etc. | **JDK-specific** options, not portable property names across every StAX provider. |
| Runtime budgets | Deadlines, thread/connection pools, bounded queues | Caps CPU, time, concurrency, and downstream memory. |

The `javax.xml.stream` packages remain inside the **`java.xml`** module on modern JDKs; the `javax` package prefix **does not** mean StAX is deprecated.

## 2. Threat Model: Malicious XML Inputs to Prepare For

A system accepting XML across a trust boundary may encounter:

| Input Category | Brief Example | Primary Risk | Control Layer |
| --- | --- | --- | --- |
| Excessively large document | One element holding MB/GB of text. | Bandwidth, heap, and time exhaustion. | Limit **decoded bytes** on `InputStream` + ingress controls. |
| Deeply nested XML | `<a><a><a>...</a></a></a>` | Parser stack/state exhaustion, CPU; recursive code may overflow. | `maxElementDepth` or depth counter in event loop. |
| Excessive elements | Millions of `<item/>`. | CPU, object allocations, excessive record creation. | Element count/record count, time budget. |
| Excessive attributes | One element with thousands of attributes. | Parsing/memory overhead, validation complexity. | JDK/provider attribute limit and per-event business limit. |
| Extremely long text field | `<comment>...very long...</comment>` | Heap exhaustion if `getElementText()`/`StringBuilder` is unbounded. | Sum text units per event and bound per-field/total. |
| Entity expansion | DTD defining nested entities / "billion laughs." | CPU/memory exhaustion. | Disable DTD/entity expansion; provider limits if DTD is mandatory. |
| XXE / SSRF | Entity referencing `file://` or `http://`. | Local file/metadata disclosure, outbound requests. | Disable external entities, deny resolver and external DTD access. |
| Malformed XML | Unclosed tags, badly escaped attributes. | Exceptions, partial processing, log spam. | Parser errors + rollback/cleanup; never retry verbatim. |
| Invalid encoding | Truncated UTF-8 bytes or invalid XML prolog. | Parse errors, corrupted data, validation bypass. | Decode per contract, test BOM/prolog, byte limit. |
| Foreign namespace/schema | Matching local name under a different namespace URI. | Processing wrong records, logic bypass. | `QName` URI + local name, validate root/structure. |
| Bombs from compressed sources | Tiny ZIP/gzip expanding hugely. | Decompression bomb. | Cap **decompressed bytes** as well as compressed input, ratio/CPU budget. |
| External data in XSLT/XSD | `xsl:include` / `xs:import` / `document()`. | Network/file fetches via non-StAX APIs. | Harden `TransformerFactory`/`SchemaFactory` separately. |

**Do not test only for XXE.** A DTD-free document can still cause DoS via node count, depth, or field size. A tiny document can still be dangerous if the parser fetches external entities. Controls must **complement one another**.

### 2.1. Never Treat "Stored in DB" as a Trust Signal

XML in a database may still originate from uploads, other services, partner files, or legacy records inserted before parsers were hardened. `SQLXML.getCharacterStream()` is merely a JDBC retrieval API; it **performs no sanitization** and does not ensure the application parser rejects external DTDs. Apply the same policy to untrusted XML regardless of whether it comes from a DB, HTTP, or a file.

### 2.2. Which Limit Uses Which Unit?

Keep units distinct:
- **Bytes**: `InputStream` / decompressed payload; UTF-8 emoji often span multiple bytes.
- **Java `char` units**: `Reader`, `String.length()`, `XMLStreamReader.getTextLength()`; non-BMP Unicode (e.g., `🌏`) typically occupies **two** UTF-16 units.
- **Unicode code points**: `String.codePointCount(...)`; differs from `char` units.
- **Grapheme clusters**: user-perceived characters; combining marks can form multi-code-point clusters.
- **Element count/depth**: XML structure, independent of bytes.
- **Attribute count**: attributes on **each** `START_ELEMENT`, distinct from total attributes across the document.
- **Business record count**: valid `<order>` elements at the expected path/namespace, not identical to raw XML element count.

For example, XML containing emoji and Vietnamese accents may exceed a byte budget while staying under a `char` budget, or vice versa depending on data and encoding. **Never substitute `String.length()` for a byte limit.**

## 3. Seven Sensible Defensive Layers

### 3.1. Layer 1 — Source and Access Control

Before parsing:
- Accept only content types/sources allowed by application policy; never treat `Content-Type` as an absolute trust signal.
- Use TLS, authentication, authorization, and host/path allowlists for HTTP/files.
- Never pass user-supplied URLs or file paths straight to a parser permitted to open resources on its own; XXE controls **do not stop the application from opening the initial source**.
- For uploads, cap size **while receiving** before writing temp files; never rely solely on HTTP `Content-Length` because requests can be chunked or headers falsified.
- For compressed files, bound compressed size, decompressed size, entry count, and decompression ratio/CPU.
- For JDBC, limit retrieved size if supported by the schema/vendor; note that connections/transactions may remain held throughout parsing.

### 3.2. Layer 2 — InputStream with a Real Byte Limit

**Never check `Content-Length` once and assume the payload cannot be longer.** When reading a streaming source, wrap it in a byte-counting stream that **rejects before the application consumes past the budget**.

An approach that looks right yet is unsafe:

```java
// WRONG: this limit silently truncates input instead of failing when oversized.
InputStream silentlyTruncated =
        new java.io.ByteArrayInputStream(allBytes, 0, allowedBytes);
```

This is an intentionally flawed snippet. Silently truncating XML can produce an incomplete file or cause the parser to accept a short prefix while the real source held out-of-budget data. **Reject—never truncate.** Additionally, `InputStream.available()` does not tell you the total remaining size on a network stream, so never use it to decide a payload is "small."

A sound wrapper:
- Tracks a byte counter whenever `read()` or `read(byte[],off,len)` is called.
- Permits reading **at most the remaining budget plus one probe byte** to detect overruns.
- Throws `IOException` or a typed limit exception as soon as total bytes read exceed the threshold.
- Disallows `skip()`/`reset()` from bypassing the counter if the wrapper serves as a security boundary.
- Closes the underlying `InputStream` inside `try-with-resources`.
- In production, pairs the byte counter with a **deadline/timeout**.

The complete `BoundedInputStream` example in Section 7 implements these rules. In the demo, input is built from `byte[]` for standalone execution; **that is not how large files should be ingested in production**. In real applications, wrap the actual HTTP/file/JDBC `InputStream` directly without materializing the whole XML upfront.

### 3.3. Layer 3 — Hardening the Parser Before createXMLStreamReader()

Use `XMLInputFactory.newDefaultFactory()` when wanting the built-in JDK provider; if using `newFactory()` via JAXP provider discovery, verify the actual implementation and security settings.

```java
XMLInputFactory factory =
        XMLInputFactory.newDefaultFactory();

factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

factory.setXMLResolver(
        (publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException("EXTERNAL_REFERENCE");
        });
```

This is a **snippet** requiring imports `javax.xml.XMLConstants`, `XMLInputFactory`, and `XMLStreamException`. These settings must be applied **before** calling `createXMLStreamReader(...)` or `createXMLEventReader(...)`.

**Individual purpose of each option:**
1. `SUPPORT_DTD=false`: disables DTD processing for normal data documents.
2. `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: forbids resolving external parsed entities.
3. `ACCESS_EXTERNAL_DTD=""`: allows zero external DTD/entity protocols.
4. Throwing `XMLResolver`: prevents fallback to file or network resources.
5. `IS_NAMESPACE_AWARE=true`: lets code inspect URIs/local names instead of treating prefixes as identifiers.
6. The event loop can additionally reject `DTD` and `ENTITY_REFERENCE` events.

**Property limitation:** `SUPPORT_DTD=false` **does not guarantee every StAX provider throws an exception on `<!DOCTYPE>`**. Some implementations skip DTDs. Therefore, if policy **forbids all `DOCTYPE`s**, test and enforce using a parser/provider capable of complete rejection; never write a naive regex and call it a secure parser. In the demo, DTD/entity payloads are tested and rejected on the JDK used, though that result **does not prove identical behavior across all providers**.

**Fail closed:** if a required security setting is unsupported by the provider and `setProperty()` throws `IllegalArgumentException`, **halt processing of untrusted XML**. Never catch and continue parsing with a weaker configuration.

**Do not apply `XMLConstants.FEATURE_SECURE_PROCESSING` to StAX like DOM/SAX**: StAX does not support that directive under the same contract; use StAX controls and JAXP/JDK-specific processing limits instead. Never re-enable DTDs just to make a test XML containing `DOCTYPE` pass.

### 3.4. Layer 4 — JDK/Provider Processing Limits

For the built-in JDK parser, the JAXP security documentation lists processing limit properties such as:

| Property (JDK-specific) | Limit |
| --- | --- |
| `jdk.xml.maxElementDepth` | Maximum XML element depth. |
| `jdk.xml.elementAttributeLimit` | Maximum attributes per element. |
| `jdk.xml.entityExpansionLimit` | Maximum entity expansions. |
| `jdk.xml.totalEntitySizeLimit` | Total size of entities. |
| `jdk.xml.maxGeneralEntitySizeLimit` | Size of a single general entity. |
| `jdk.xml.maxParameterEntitySizeLimit` | Size of parameter entities. |
| `jdk.xml.maxXMLNameLimit` | Length of XML names. |
| `jdk.xml.entityReplacementLimit` | Total nodes produced by entity replacement. |

These values are **JDK-implementation- and version-dependent**. For some limits, `0` or negative values mean **unlimited**, so never set `0` thinking it "disables risk." Set **positive values suited to the workload** and test error behavior. Defaults change across releases and can differ from documentation; never hardcode security assumptions onto defaults.

Example on built-in JDK StAX:

```java
XMLInputFactory factory =
        XMLInputFactory.newDefaultFactory();

factory.setProperty("jdk.xml.maxElementDepth", "16");
factory.setProperty("jdk.xml.elementAttributeLimit", "32");
factory.setProperty("jdk.xml.entityExpansionLimit", "256");
```

This is an **optional JDK-dependent snippet**, not portable standard StAX for Woodstox/Aalto or every provider. Pair it with DTD/external-entity protections from Section 3.3; **never use `entityExpansionLimit` as a substitute for disabling DTDs**. The runnable example in Section 8 verifies several JDK-specific properties in the test JDK environment. Never assume a successful `setProperty` call means every XML bomb is blocked.

### 3.5. Layer 5 — Limits Inside the Event Loop

Even when the parser has native limits, the application should enforce **business budgets**:
- `maxDepth`: increment at `START_ELEMENT`, decrement at `END_ELEMENT`, reject if exceeded.
- `maxElements`: increment at every `START_ELEMENT`, not only on records.
- `maxAttributes`: check `xml.getAttributeCount()` at `START_ELEMENT`.
- `maxTextUnits`: add `xml.getTextLength()` across `CHARACTERS`/`CDATA`/`SPACE` events.
- `maxRecords`: count valid `<order>` elements at the proper depth/namespace.
- `maxFieldLength`: cap text of **each individual** field, not only total text.
- Validate root, namespace URI, local name, attribute allowlists, numeric precision, and parent-child structure.

**Why check "before doing work"?** If you already built a huge `StringBuilder` or inserted a record into the DB before noticing a limit at the end of the document, the app has already burned resources or triggered side effects. Whenever possible, increment and compare before appending, allocating, or emitting.

`getElementText()` on `XMLStreamReader`/`XMLEventReader` is handy for small text-only fields, yet **can materialize oversized text** on hostile input. For untrusted fields, process `CHARACTERS` events in chunks and enforce limits before accumulating into a `String`.

**Do not confuse whitespace with empty data:** whether whitespace is significant depends on XML schema/mixed content; to preserve document semantics, never strip whitespace outside contract.

### 3.6. Layer 6 — Timeouts, Concurrency, and Backpressure

Byte/depth/text limits bound **finite resource quantities**, not wall-clock deadlines. An `InputStream` could trickle one byte every 30 seconds, or downstream could stall on DB/network writes. Enforce:
- Read/connect/request timeouts on HTTP clients and servers.
- Job deadlines, cancellation, and closing the source upon cancellation.
- JDBC query/network/socket timeouts per driver, limiting how long connections stay held.
- Concurrency caps and bounded queues; never let each XML request hold a thread/connection indefinitely.
- Batch sizes and idempotency when partial records were written before rejection.
- CPU budgets/worker isolation for untrusted XML under high DoS risk.

**Never use `Thread.stop()`, `Runtime.exec()`, or obsolete mechanisms** to abort a parser. Handle cancellation and timeouts at the I/O and execution layers with guaranteed cleanup.

### 3.7. Layer 7 — Validation and Output Policy

"Well-formed XML" **does not** mean "business-schema-valid XML." You must:
- Validate root + namespace, child order, and required attributes/fields.
- Validate numeric/date/text lengths and business invariants.
- If XSD is needed, use a separately hardened `SchemaFactory`/`Validator`, lock down external DTD/schema access, and use trusted schemas.
- If using XSLT/`Transformer`, lock down external stylesheet/DTD access on `TransformerFactory`.
- If deserializing XML into domain objects, ensure the framework uses a controlled parser. Never pass raw XML to a framework that silently instantiates a weak parser.

A parser with XXE disabled **does not automatically make input safe** for downstream transformations. If XML contains embedded URLs or paths acted on by business logic, validate and authorize them at the application layer as well.

## 4. StAX Data Rules When Building Limiters

### 4.1. Event Model for Counting

| StAX Event | Counter/Check | Notes |
| --- | --- | --- |
| `START_ELEMENT` | `++depth`, `++elements`, attribute count, namespace/root. | Check limits before creating record state. |
| `END_ELEMENT` | `--depth`. | Marks scope exit; XML parser ensures matching tags if well-formed. |
| `CHARACTERS` | `+getTextLength()`. | One element can emit multiple `CHARACTERS` events. |
| `CDATA` | `+getTextLength()`. | Depending on `IS_COALESCING`, CDATA may surface as `CHARACTERS`. |
| `SPACE` | `+getTextLength()` if budget includes whitespace. | Never drop whitespace when meaningful. |
| `DTD` | Reject if forbidden by policy. | Some providers ignore DTDs when `SUPPORT_DTD=false`. |
| `ENTITY_REFERENCE` | Reject per policy. | Does not replace disabling external entities. |
| `COMMENT`, `PROCESSING_INSTRUCTION` | Per policy and budget. | Comments/PIs can also be large; byte budgets still cover them. |

**`XMLStreamReader.getTextCharacters()`** returns a char array tied to the **current event**; do not retain the array across `next()`. For very long text, process current chunks (or `getTextCharacters(int,char[],...)`), bounding total and field length. Never copy everything into a `List` before checking limits.

### 4.2. Names and Namespaces Must Not Be Ignored

Malicious data may use `<other:order>` with local name `order` in an unauthorized namespace. Therefore, application code must verify **`QName`/namespace URI + local name**, not just `getLocalName()`. Also bound the length of element/attribute names and the number of namespace declarations (metadata has cost too).

In the runnable program in Section 7, test XML is intentionally kept schema-simple without namespaces; production code must add namespace allowlists when required by the XML contract. Never treat the demo as a full XML schema validator.

### 4.3. Never Rely on a Simple DOCTYPE Regex as the Primary Defense

Checking `xml.contains("<!DOCTYPE")` before parsing looks easy, yet:
- It cannot scan the whole document easily if input is streaming.
- It can mishandle XML encoding/BOM, whitespace, combining marks, comments, and CDATA.
- It can produce false positives or misses relative to how an XML parser actually tokenizes.
- It does not restrict parser external resources if the check is bypassed.

**Block DTDs/entities in the parser and enforce parser/provider policy**, testing `DOCTYPE` both with and without references. When rejecting all `DOCTYPE`s on Java 17 with a provider-backed guarantee, pick a parser with true rejection support or a controlled validation layer rather than raw-XML regexes.

## 5. Designing a Test Suite: Positive + Negative + Observability

A good test suite includes both valid and bad XML. If every input fails due to a broken config, a security test claiming "XXE rejected" can pass falsely. **A positive control is mandatory.**

### 5.1. Minimum Test Matrix

| Test | Data | Expected |
| --- | --- | --- |
| Valid document | `<orders>` with 2 orders and Vietnamese/emoji. | ACCEPT; exact record count and data. |
| Over bytes | XML with 500 bytes/chars of text, lower byte cap. | REJECT by source limiter. |
| Over depth | Nested elements exceeding depth budget. | REJECT before allocating deeper domain records. |
| Over elements | More empty elements/records than element budget. | REJECT even if XML is well-formed. |
| Over attributes | One element with many attributes. | REJECT before consuming attributes. |
| Over text | Valid text exceeding total text budget. | REJECT without building a huge `String`. |
| Malformed XML | Missing end tag. | REJECT via `XMLStreamException`. |
| External entity | DTD with referenced `SYSTEM "file:///not-for-reading"`. | REJECT with zero file/network access. |
| Internal DTD/entity | DTD declaring an internal entity. | REJECT per strict test/provider policy. |
| Empty/simple `DOCTYPE` | `<!DOCTYPE orders><orders/>`. | If all `DOCTYPE`s are forbidden, must REJECT (test provider explicitly). |
| Very long name | Huge XML tag/attribute name. | REJECT per provider name-size policy or app schema. |
| Wrong namespace/root | Wrong root or spoofed namespace. | REJECT in application validation. |
| Invalid UTF-8 | Truncated byte sequence. | REJECT or report decode error; never "silently fix." |
| Nested compression | Tiny compressed input, massive XML output. | REJECT at decompressed-stream byte limit. |
| Many slow requests | Multiple slow-sending clients. | Does not exhaust threads/connection pools; times out/cancels. |

This table shows expected outcomes **per this lesson's policy**, without claiming every StAX provider throws the identical exception class/message. Execute tests on the real JDK/provider and verify the exact causal path.

### 5.2. "REJECTED" Alone Does Not Prove Zero XXE

A parser might read a file or send an HTTP request first and throw only at a later step. Production XXE tests must therefore:
- Configure external-access denial on the factory upfront.
- Install a **denying resolver** that detects/counts any resolution attempt.
- In controlled integration tests, use a canary file or safe local HTTP sink and assert **zero side effects**.
- Never run payloads targeting real credential files, metadata endpoints, or the live Internet.
- Verify parser provider and security settings in CI.
- Include a valid XML positive control so total parse failure never creates false positives.

The example in Section 7 prints `externalEntity=REJECTED` because the hostile input was not accepted. **It does not independently prove the parser never attempted file/network I/O** across every provider; combine deny settings with integration instrumentation for that proof.

### 5.3. Error Handling Tests Must Not Mask Root Causes

Avoid:

```java
// WRONG: catches all errors and silently treats input as empty valid XML.
try {
    parseXml(input);
} catch (Exception ignored) {
    return Collections.emptyList();
}
```

This is **intentionally wrong pseudocode**, omitting `parseXml`/`input` declarations. Real systems must return categorized errors or fail/roll back the job, never turning malicious XML into "zero orders."

In tests, catching `XMLStreamException`, `IOException`, and validation exceptions works to assert rejection, yet **production must distinguish causes** (bytes, depth, XXE, syntax, business schema) for responses, logs, and metrics. Never expose raw XML payloads or secrets in client errors.

## 6. Multi-Layered Protection Pattern in Java 17+

The main example uses:
- **`BoundedInputStream`**: ensures the app catches read-byte budget overruns.
- **`secureFactory()`**: disables DTDs, disables external entities, and denies external access.
- **`parse(...)`**: reads `XMLStreamReader` with depth, element, attribute, and text-unit counters.
- **`parseText(...)`**: helper turning a string into UTF-8 bytes **for standalone testing only**; production should pass HTTP/file `InputStream`s directly.
- **`expectReject(...)`**: runs negative tests with assertions; if bad input is accepted, the test **fails** instead of printing fake success.
- **Positive test**: valid XML with 2 orders containing decimal amounts, Vietnamese text, and emoji.

### 6.1. Choosing Demo Budgets

These tiny values are for the unit demo only:

```java
new Limits(
    240, // maxBytes: readable UTF-8 bytes
    3,   // maxDepth: element depth
    4,   // maxElements: total start elements
    2,   // maxAttributes: attributes/element
    60   // maxTextUnits: total Java char units across text events
);
```

Never adopt these thresholds as default production policy. Production budgets must reflect valid file sizes, schemas, and real threat models. A 241-byte XML file is not inherently "malicious"; it is rejected because it **exceeds the demo's budget**.

### 6.2. Why Check Counts Before Accumulating?

At `START_ELEMENT`, increment depth/elements and compare against limits before creating records. On `CHARACTERS`, add `getTextLength()` and stop if total budget is exceeded. When parsing monetary amounts, validate format/length before `new BigDecimal(...)`. Never use `double` to sum decimal currency.

**Scope limits of this article:** it covers only part of resource exhaustion—no multi-threaded timeouts, max XML names/namespace declarations, decompression ratios, per-field text limits, real HTTP sizes, or DB-side quotas. Add those layers for real deployments.

## 7. Complete Program: StaxAdversarialTests.java

The Java 17+ example below is **self-running**, uses standard JDK APIs, and requires no Maven/JDBC driver/database. It contains one positive test and **8 negative tests** targeting distinct defensive layers.

### 7.1. Full Source Code

Save **`StaxAdversarialTests.java`** in UTF-8:

```java
import java.io.ByteArrayInputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class StaxAdversarialTests {
    record Limits(long maxBytes, int maxDepth, int maxElements,
                  int maxAttributes, long maxTextUnits) {}

    record Summary(int orders, BigDecimal total, long textUnits) {}

    static final class BoundedInputStream extends FilterInputStream {
        private final long maxBytes;
        private long count;

        BoundedInputStream(InputStream input, long maxBytes) {
            super(input);
            if (maxBytes < 1 || maxBytes == Long.MAX_VALUE) {
                throw new IllegalArgumentException(
                        "Invalid byte budget");
            }
            this.maxBytes = maxBytes;
        }

        private void add(long n) throws IOException {
            count += n;
            if (count > maxBytes) {
                throw new IOException("BYTE_LIMIT");
            }
        }

        @Override
        public int read() throws IOException {
            int ch = in.read();
            if (ch >= 0) add(1);
            return ch;
        }

        @Override
        public int read(byte[] b, int off, int len) throws IOException {
            if (len == 0) return 0;
            long remainWithProbe = maxBytes - count + 1;
            if (remainWithProbe <= 0) {
                throw new IOException("BYTE_LIMIT");
            }
            int take = (int) Math.min(
                    (long) len, remainWithProbe);
            int n = in.read(b, off, take);
            if (n > 0) add(n);
            return n;
        }

        @Override
        public long skip(long n) throws IOException {
            throw new IOException(
                    "Skipping bounded input is forbidden");
        }

        @Override
        public boolean markSupported() {
            return false;
        }

        @Override
        public synchronized void reset() throws IOException {
            throw new IOException(
                    "Resetting bounded input is forbidden");
        }
    }

    static XMLInputFactory secureFactory() {
        XMLInputFactory factory =
                XMLInputFactory.newDefaultFactory();
        factory.setProperty(
                XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver(
                (publicId, systemId, baseURI, namespace) -> {
                    throw new XMLStreamException(
                            "EXTERNAL_REFERENCE");
                });
        return factory;
    }

    static Summary parse(InputStream original, Limits limits)
            throws Exception {

        try (InputStream source =
                     new BoundedInputStream(
                             original, limits.maxBytes())) {

            XMLStreamReader xml =
                    secureFactory().createXMLStreamReader(source);

            try {
                int depth = 0;
                int elements = 0;
                int orders = 0;
                long textUnits = 0;
                boolean sawRoot = false;
                BigDecimal total = BigDecimal.ZERO;

                while (xml.hasNext()) {
                    int event = xml.next();

                    if (event == XMLStreamConstants.DTD
                            || event
                                == XMLStreamConstants.ENTITY_REFERENCE) {
                        throw new XMLStreamException(
                                "DTD_OR_ENTITY_FORBIDDEN");
                    }

                    if (event == XMLStreamConstants.START_ELEMENT) {
                        ++depth;

                        if (depth > limits.maxDepth()) {
                            throw new XMLStreamException(
                                    "DEPTH_LIMIT");
                        }
                        if (++elements > limits.maxElements()) {
                            throw new XMLStreamException(
                                    "ELEMENT_LIMIT");
                        }
                        if (xml.getAttributeCount()
                                > limits.maxAttributes()) {
                            throw new XMLStreamException(
                                    "ATTRIBUTE_LIMIT");
                        }

                        if (depth == 1) {
                            if (sawRoot
                                    || !"orders".equals(
                                            xml.getLocalName())) {
                                throw new XMLStreamException(
                                        "INVALID_ROOT");
                            }
                            sawRoot = true;

                        } else if (depth == 2) {
                            if (!"order".equals(
                                    xml.getLocalName())) {
                                throw new XMLStreamException(
                                        "INVALID_ORDER");
                            }
                            ++orders;

                            String amount = xml.getAttributeValue(
                                    null, "amount");

                            if (amount == null
                                    || !amount.matches(
                                        "[0-9]{1,6}(\\.[0-9]{1,2})?")) {
                                throw new XMLStreamException(
                                        "INVALID_AMOUNT");
                            }
                            total = total.add(new BigDecimal(amount));
                        }

                    } else if (event == XMLStreamConstants.END_ELEMENT) {
                        --depth;

                    } else if (event == XMLStreamConstants.CHARACTERS
                            || event == XMLStreamConstants.CDATA
                            || event == XMLStreamConstants.SPACE) {
                        textUnits += xml.getTextLength();

                        if (textUnits > limits.maxTextUnits()) {
                            throw new XMLStreamException(
                                    "TEXT_LIMIT");
                        }
                    }
                }

                if (!sawRoot || depth != 0) {
                    throw new XMLStreamException(
                            "INVALID_DOCUMENT");
                }

                return new Summary(orders, total, textUnits);
            } finally {
                xml.close();
            }
        }
    }

    static Summary parseText(String xml, Limits limits)
            throws Exception {
        byte[] bytes =
                xml.getBytes(StandardCharsets.UTF_8);
        return parse(new ByteArrayInputStream(bytes), limits);
    }

    static void expectReject(String name, String xml, Limits limits)
            throws Exception {

        boolean rejected;
        try {
            parseText(xml, limits);
            rejected = false;
        } catch (XMLStreamException
                | IOException
                | IllegalArgumentException ex) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Unexpected accept: " + name);
        }

        System.out.println(name + "=REJECTED");
    }

    public static void main(String[] args) throws Exception {
        Limits limits = new Limits(240, 3, 4, 2, 60);

        String valid = """
                <?xml version="1.0" encoding="UTF-8"?>
                <orders><order amount="12.50">Hà Nội 🌏</order><order amount="7.25">Đà Nẵng &amp; XML</order></orders>
                """;

        Summary result = parseText(valid, limits);

        System.out.println("validOrders=" + result.orders());
        System.out.println("validTotal=" + result.total());
        System.out.println("validTextUnits=" + result.textUnits());

        expectReject(
                "overBytes",
                "<orders><order amount=\"1\">"
                        + "x".repeat(500)
                        + "</order></orders>",
                limits);

        expectReject(
                "overDepth",
                "<orders><order amount=\"1\"><a><b/></a></order></orders>",
                limits);

        expectReject(
                "overElements",
                "<orders><order amount=\"1\"/><order amount=\"1\"/>"
                        + "<order amount=\"1\"/><order amount=\"1\"/></orders>",
                limits);

        expectReject(
                "overAttributes",
                "<orders><order amount=\"1\" a=\"1\" b=\"2\"/></orders>",
                limits);

        expectReject(
                "overText",
                "<orders><order amount=\"1\">"
                        + "x".repeat(80)
                        + "</order></orders>",
                limits);

        expectReject(
                "badSyntax",
                "<orders><order amount=\"1\"></orders>",
                limits);

        expectReject(
                "externalEntity",
                "<!DOCTYPE orders [<!ENTITY leak SYSTEM "
                        + "\"file:///not-for-reading\">]>"
                        + "<orders>&leak;</orders>",
                limits);

        expectReject(
                "internalEntity",
                "<!DOCTYPE orders [<!ENTITY a \"ha\">]>"
                        + "<orders>&a;</orders>",
                limits);
    }
}
```

### 7.2. Compiling and Running

Save in UTF-8 and open a terminal in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 StaxAdversarialTests.java
java StaxAdversarialTests
```

The program uses `record` and `String.repeat()`, both stable since before Java 17; no `--enable-preview`, external libraries, or legacy tools are needed. It uses `XMLInputFactory.newDefaultFactory()` and `XMLStreamReader` from the `java.xml` module.

**Executed on OpenJDK 24 with APIs available since Java 17**, producing stdout:

```text
validOrders=2
validTotal=19.75
validTextUnits=22
overBytes=REJECTED
overDepth=REJECTED
overElements=REJECTED
overAttributes=REJECTED
overText=REJECTED
badSyntax=REJECTED
externalEntity=REJECTED
internalEntity=REJECTED
```

This is **verified stdout** of the program in the test environment, not a promise that every StAX vendor provider categorizes exceptions identically. `REJECTED` labels are printed by `expectReject` upon catching `XMLStreamException`, `IOException`, or a validation error; if input is accepted, the method throws `AssertionError`, failing the test.

### 7.3. Reading Results Layer by Layer

- **`validOrders=2`:** positive control with two valid `<order>` elements.
- **`validTotal=19.75`:** sum `12.50 + 7.25` via `BigDecimal`, without `double`.
- **`validTextUnits=22`:** total Java `char` units reported across text events, not UTF-8 bytes; the emoji occupies 2 UTF-16 units.
- **`overBytes=REJECTED`:** source larger than `maxBytes=240`; `BoundedInputStream` detects and stops it.
- **`overDepth=REJECTED`:** XML nested deeper than `maxDepth=3`; the event loop rejects it.
- **`overElements=REJECTED`:** total start elements exceed `maxElements=4`.
- **`overAttributes=REJECTED`:** element carries three attributes against a budget of two.
- **`overText=REJECTED`:** text units exceed `maxTextUnits=60`.
- **`badSyntax=REJECTED`:** mismatched closing tag triggers a well-formedness error.
- **`externalEntity=REJECTED`:** XML declaring an external entity referencing a mock path is rejected by parser/policy.
- **`internalEntity=REJECTED`:** XML declaring an internal DTD entity is rejected per policy in the test environment.

**Explicit limitation:** the two DTD/entity tests verify only **two specific payloads** on the tested provider/JDK and do not prove every `DOCTYPE` is rejected. Tests must still verify zero file/network access when evaluating XXE in production. Using `ByteArrayInputStream` enables repeatable unit tests without proving real-world ingress avoids materializing data.

### 7.4. Why Cannot a Byte Limit Replace an XML Event Limit?

A tiny 200-byte document can still declare a malicious DTD/entity if the parser opens external resources. A 100 KB document can contain 50,000 self-closing elements or a single element with 10,000 attributes. Thus a byte limit blocks only one attack class and cannot replace depth/element/attribute limits or DTD policies. Meanwhile, a document with a single text element can exceed a text budget even when element count and depth are tiny.

### 7.5. How Can the Code Be Extended Further?

`BoundedInputStream` in the demo intentionally **forbids `skip` and `reset`** so the counter cannot be bypassed. Production can offer a fuller wrapper while ensuring every data-consumption path charges the budget. Some XML parsers read ahead; the wrapper may detect a limit breach **before the event loop reaches the offending field**. That is normal, safe behavior, not a bug.

**After an `IOException`/`XMLStreamException` occurs:** terminate parsing, close the parser and source, and never attempt to "finish reading the rest of the XML" or deliver partial results as success. If already written to a DB, apply rollback/idempotency policies. Never reuse a consumed `InputStream` to retry; open a fresh source and re-evaluate safely.

## 8. JDK-Specific Processing Limits: Second Standalone Example

When deploying on the **built-in JDK StAX provider**, you can add parser-implementation-specific limits alongside application counters.

### 8.1. File JdkStaxLimitsDemo.java

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class JdkStaxLimitsDemo {

    private static XMLInputFactory factory() {
        XMLInputFactory f = XMLInputFactory.newDefaultFactory();

        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver(
                (publicId, systemId, baseURI, namespace) -> {
                    throw new XMLStreamException(
                            "External reference denied");
                });

        f.setProperty("jdk.xml.maxElementDepth", "2");
        f.setProperty("jdk.xml.elementAttributeLimit", "2");
        f.setProperty("jdk.xml.entityExpansionLimit", "32");

        return f;
    }

    private static boolean rejected(
            XMLInputFactory f, String xml) throws Exception {
        XMLStreamReader r =
                f.createXMLStreamReader(new StringReader(xml));

        try {
            while (r.hasNext()) {
                r.next();
            }
            return false;
        } catch (XMLStreamException e) {
            return true;
        } finally {
            r.close();
        }
    }

    public static void main(String[] args) throws Exception {
        XMLInputFactory f = factory();

        System.out.println("depthRejected="
                + rejected(f, "<a><b><c/></b></a>"));

        System.out.println("attributesRejected="
                + rejected(f, "<a p=\"1\" q=\"2\" r=\"3\"/>"));

        System.out.println("normalAccepted="
                + !rejected(f, "<a><b/></a>"));
    }
}
```

### 8.2. Compilation, Output, and Portability Limits

```bash
javac --release 17 -encoding UTF-8 JdkStaxLimitsDemo.java
java JdkStaxLimitsDemo
```

**Compiled with `--release 17` and verified on OpenJDK 24:**

```text
depthRejected=true
attributesRejected=true
normalAccepted=true
```

This is a **test of the JDK provider**, not a portable rule for every third-party `XMLInputFactory`. Property names beginning with `jdk.xml.` are implementation-specific; if a real environment rejects a required property, **do not ignore the error and continue parsing untrusted XML**. Pick a provider and mechanism able to guarantee your policy, or fail closed.

**Production applications still need app-level limits:** `jdk.xml.maxElementDepth` does not bound business record counts; `jdk.xml.elementAttributeLimit` does not validate numeric ranges or schema logic; `entityExpansionLimit` does not substitute for disabling DTDs and external entities.

## 9. Testing Strict DOCTYPE and Provider Differences

### 9.1. DOCTYPE Is XML Syntax, Not Just an External Entity

Distinct test cases:

```xml
<!DOCTYPE orders>
<orders/>
```

```xml
<!DOCTYPE orders [<!ENTITY name "Alice">]>
<orders>&name;</orders>
```

```xml
<!DOCTYPE orders [<!ENTITY file SYSTEM "file:///not-for-reading">]>
<orders>&file;</orders>
```

These are **three distinct XML documents** for testing; when saving files, handle `DOCTYPE`/root declarations per the XML specification. They carry different risk levels, yet if your application policy forbids all `DOCTYPE`s, **all three** must be rejected. Never test only an external-entity payload and conclude "DOCTYPE policy passes."

With `SUPPORT_DTD=false`, some providers ignore the DTD without throwing right away. When a `DTD` event is emitted, the event loop can reject it, though a provider might omit that event. In environments requiring a **guarantee forbidding every `DOCTYPE`**, consider a parser/provider with a documented DTD-rejection option or a **verified XML syntax checking layer**. Never assert that a StAX event loop enforces strict `DOCTYPE` rejection if a simple test shows the provider silently skipping it.

### 9.2. Provider-Specific Configuration Must Be Tested on Upgrades

`XMLInputFactory.newDefaultFactory()` chooses the built-in JDK provider; `XMLInputFactory.newFactory()` uses service-provider discovery and may select another implementation. Things that can change:
- Whether `XMLConstants.ACCESS_EXTERNAL_DTD` is supported.
- Whether `DTD` events are emitted when DTDs are disabled.
- Whether native `jdk.xml.*` limits are supported.
- Text event splitting, coalescing, comments, and whitespace behavior.
- Error `Location`/cause reporting and exception messages.
- Performance, buffering, and memory footprint.
- Behavior when XML encoding declarations mismatch bytes.

**Never silently fall back from a "secure parser" to an "insecure parser"** when dependencies change. Run canary tests in CI/CD and fail deployment if policies are unmet.

### 9.3. Negative Tests Need Causal Assertions

Seeing `overDepth=REJECTED` tells us input was rejected, yet it might have failed earlier for another reason (e.g., invalid schema). In a production test suite, check:
- Exact application-generated error codes (`DEPTH_LIMIT`, `ELEMENT_LIMIT`, etc.).
- Check ordering, keeping dimensions not under test valid.
- For XXE, zero outbound network/file access, not merely an exception.
- For byte limits, actual bytes read never exceed `budget + 1` probe byte.
- Resource cleanup after rejection, with zero file descriptor/connection leaks.
- Negative cases paired with positive controls and boundary tests at `limit` / `limit+1`.

The runnable example is self-contained; you can strengthen assertions using JUnit 5 (modern dependency) or bounded property-based/fuzz tests. Never run unbounded fuzzing directly against a production DB.

## 10. Fuzz Testing XML: Expanding Carefully

Fuzzing uncovers input edge cases programmers did not anticipate. With StAX, start from a **small curated corpus**:

1. Minimal valid XML `<orders/>`.
2. XML with Unicode, emoji, combining marks, CDATA, and `&amp;`.
3. XML with comments, processing instructions, and namespace aliases.
4. Missing end tags, duplicate attributes, unescaped ampersands.
5. Overly deep/wide XML, huge text, many namespaces/attributes.
6. Declaration-only DTD, internal-entity DTD, file/HTTP external entity.
7. XML with BOM/declarations and mismatched encodings, truncated byte sequences.
8. XML with application-schema violations: bad amount, missing id, wrong root/depth.

Then apply controlled mutations:
- Add or remove closing tags.
- Multiply depth/element counts within test budgets.
- Add attributes/namespace declarations and lengthen element names.
- Insert whitespace/CDATA/comments at all valid positions.
- Vary encodings/BOMs/byte lengths.
- Mutate DOI/XML entity references inside a sandbox without pointing to real data.

**Bound the fuzzer itself:** cap test-case counts, bytes per case, runtime, heap, CPU, and file/network permissions. Attackers are not the only source of DoS; an unbounded fuzzer can also exhaust a CI runner.

### 10.1. Differential Testing

If an application relies on multiple StAX providers, feed the same corpus through both `XMLInputFactory.newDefaultFactory()` and the deployed provider, comparing **policy outcomes**:
- Valid XML is accepted by both and produces equivalent business data.
- External entities are blocked by both.
- Limits are enforced, or the provider refuses to initialize.
- `DOCTYPE` policy matches requirements.
- Parser close/I/O cleanup is unaffected.

**Do not compare exact `CHARACTERS` event counts** across two parsers: chunk splitting and coalescing can differ validly. Compare business semantics/sums/counts and security outcomes instead.

## 11. Timeouts and Cleanup: Commonly Overlooked Tests

### 11.1. Slow Input Attacks

A 240 MB byte limit does not help if a client sends 1 byte per second and stalls for 240 million seconds. Complementary defenses:
- Request/read timeouts.
- Reverse proxy rate and body-size limits.
- Network idle timeouts and overall job deadlines.
- Connection pooling and worker concurrency quotas.
- Canceling/closing the source on timeout.

**Never write a busy-loop retry around `XMLStreamException`**; malformed XML or XML blocked by security policy does not turn valid when replayed verbatim.

### 11.2. Closing in the Right Order

`XMLStreamReader.close()` **does not implicitly close the underlying `InputStream`/`Reader`**. With the cursor API:
1. Open the source under request/job ownership.
2. Build the hardened factory.
3. Create the reader from the source.
4. Iterate events, enforcing limits and validation.
5. Close `XMLStreamReader` in `finally`.
6. Close the source via try-with-resources.
7. For JDBC `SQLXML`, also handle `free()` and transaction/connection lifetimes.

The program in Section 7 places `BoundedInputStream` in try-with-resources and `xml.close()` in `finally`. If parsing throws, the source is still closed. If the application uses `XMLEventReader`, manage source closing separately as well.

### 11.3. Cleanup Failures

A parser may throw `XMLStreamException` and then closing the underlying stream may throw `IOException`. In production code, preserve the original failure and attach cleanup errors as suppressed exceptions where appropriate, rather than turning an over-quota error into an obscure "close failed." Try-with-resources handles suppressed errors automatically for `AutoCloseable` resources like `InputStream`.

**Never return a partial record set as a successful result** when XML is rejected mid-stream. If downstream side effects occurred, apply explicit transaction/compensation/idempotency policies.

## 12. Configuring Limits in Other Infrastructure Layers

### 12.1. HTTP

Enforce body limits at the reverse proxy/server and application layers, including chunked requests. If requests are auto-decompressed, ensure budgets apply to the **decoded XML stream**, not merely compressed bytes. For multipart requests, define separate limits per part and for the total request.

`Content-Length` enables fast rejection yet **does not replace bounded reads**. A source may omit `Content-Length` or misreport it; middleware may also decode or transform input before the parser sees it.

### 12.2. Files and ZIP

`Files.size(path)` checks file size at one instant and does not reflect symlinks/TOCTOU races or decompression. For file uploads:
- Validate storage paths to prevent path traversal.
- Do not follow arbitrary symlinks if forbidden by policy.
- Cap bytes **while reading**, not just via pre-checks.
- For `ZipInputStream`/`GZIPInputStream`, cap **decompressed data**.
- Cap entry counts, nesting, and compression ratios before processing each XML file.
- Never open URLs inside XML referenced by fake paths or namespaces.

### 12.3. Database/JDBC

When reading XML from `SQLXML`:
- Check whether `ResultSet.getSQLXML` returned SQL `NULL`.
- Call **one** getter such as `getBinaryStream` or `getCharacterStream` per `SQLXML` instance.
- With `getBinaryStream`, you can wrap with a byte counter; mind XML encoding and driver buffering.
- With `getCharacterStream`, enforce a **character counter**/DB-driver byte budget because characters are already decoded; you cannot infer network bytes from a `Reader`.
- Keep `ResultSet`, `SQLXML`, and transactions valid until parsing finishes; close streams, call `SQLXML.free()`, and close statements/connections.
- Do not assume JDBC `SQLXML` + StAX always streams over the network; drivers may buffer.
- Set DB query timeouts, connection pool limits, and overall processing deadlines.

The examples in Sections 7 and 8 **require no DB**; the JDBC constraints above must be verified against your actual driver.

## 13. Do Not Let "Parser Security" Be Bypassed Downstream

### 13.1. DOM/XPath

If the system needs XPath:
- Parse with a hardened `DocumentBuilderFactory` disabling external entities and DTDs.
- Never call `XPath.evaluate(InputSource, ...)` on a provider without controlling its internal parser.
- Verify XSD/namespace handling if used.
- For untrusted XPath expressions, defend against XPath injection and expensive queries.

### 13.2. XSLT

An XML document without any DTD can still enter a transformer running XSLT with `xsl:import`/`xsl:include`/`document()`. Configure `TransformerFactory` separately:
- `XMLConstants.ACCESS_EXTERNAL_DTD=""`.
- `XMLConstants.ACCESS_EXTERNAL_STYLESHEET=""`.
- `FEATURE_SECURE_PROCESSING` where supported by the factory.
- Allow only application-trusted or allowlisted stylesheets.
- Never accept arbitrary stylesheet URLs from input if the app has network/file access.

### 13.3. XSD Validation

`SchemaFactory`/`Validator` can fetch external `schemaLocation`, `xs:include`, or `xs:import`. Set `ACCESS_EXTERNAL_SCHEMA=""`/`ACCESS_EXTERNAL_DTD=""`, use trusted schema sources, and enforce resource limits. StAX parser hardening **does not automatically carry over** to another XML Schema validation pipeline.

### 13.4. JAXB/Deserialization

When using Jakarta XML Binding or an XML data-binding framework (a separate dependency from modern JDKs), pass a hardened `XMLStreamReader`/`XMLEventReader` into the appropriate unmarshaller API rather than handing a raw `InputStream` to a framework that creates parsers with uncontrolled security settings. Test the real framework/provider and bound record/object-graph counts.

## 14. Logging and Observability for Rejected XML

A good error handler is informative without leaking data. Log:
- Standardized **error category**: `BYTE_LIMIT`, `DEPTH_LIMIT`, `ATTRIBUTE_LIMIT`, `MALFORMED_XML`, `DTD_BLOCKED`, etc.
- Operation ID / correlation ID per policy.
- Capped input bytes read, elements/depth/text units up to failure.
- Parser/JDK/provider version when helpful for investigation.
- Line/column from `XMLStreamException.getLocation()` if available, strictly as **best effort**.
- Processing duration, rejected/accepted ratios, and timed-out request counts.

**Never log:**
- Full raw XML containing PII, credentials, or sensitive data.
- Entity expansion values, file contents, or URLs containing secrets.
- Filesystem paths/network addresses from payloads if logs reach untrusted environments.
- Unscrubbed XML stack traces/exception messages if the driver/parser echoes input data.
- Unique metric labels per XML filename/ID, causing cardinality explosion.

Distinguish user errors (invalid XML, quota exceeded) from server configuration errors (parser missing security property), infrastructure errors (I/O timeout), and programming bugs. **Never fall back to a weaker parser** if configuration fails.

## 15. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Checking only `Content-Length` | Chunked requests or forged headers bypass | Real bounded reads plus proxy/app limits |
| Using `available()` as total byte count | `available()` is not stream size | Counter in `read()`/`read(byte[])` |
| Capping `InputStream` at `limit` without failing | Silent truncation, partial semantics | Reject upon reading byte `max + 1` |
| Limiting only bytes | Small XML can trigger XXE or deep/many nodes | Combine parser hardening + event counters |
| Setting only `SUPPORT_DTD=false` | External resource policy not fully enforced | Disable external entities, `ACCESS_EXTERNAL_DTD`, deny resolver, and test |
| Believing StAX always rejects every `DOCTYPE` | Some providers skip DTDs silently | Test strict `DOCTYPE` separately; use provider-guaranteed rejection |
| Catching exception on malicious XML and concluding no XXE | Parser may have accessed resources before throwing | Instrument file/network canaries and denying resolver |
| Re-enabling DTD when a test XML fails | Reopens entity expansion/XXE risks | Fix the source and policy rather than disabling security |
| `getElementText()` on unbounded fields | Materializes massive `String` | `CHARACTERS` chunks + per-field budget |
| Storing `List<XMLEvent>` of entire document | Heap grows despite streaming parser | Bounded state/consumer, never keep all events |
| `IS_COALESCING=true` assuming text stays small | Parser may coalesce into large chunks | Cap/measure text and control buffering |
| Counting `String.length()` as UTF-8 bytes | Wrong Unicode semantics | Distinguish bytes/chars/code points |
| Ignoring `QName`/namespaces | Accepts lookalike names in wrong namespace | Validate namespace URI + local name |
| Retrying same malformed/XXE XML | Fails identically and wastes load | Fail fast and report proper error category |
| Continuing DB writes after parse failure | Partial/invalid data may be committed | Transactions/rollback and idempotency |
| Closing parser without closing `InputStream` | Leaks file/network/DB resources | Close both parser and source |
| Testing only one JVM/provider | Swapping providers changes security behavior | Regression tests per JDK/driver/provider |
| Relying on `jdk.xml.*` defaults as guarantees | Defaults/implementations can change | Set explicit limits per provider and test |
| Test XML pointing to real secret files | Unnecessary risk | Use sandbox canaries or nonexistent mock filenames |

## 16. Pre-Production Deployment Checklist

1. Define the **trust boundary** and XML source access rights; never open arbitrary paths/URLs.
2. Set body limits at proxy, app, and decompression layers; measure **actual bytes** while reading.
3. Use `XMLInputFactory.newDefaultFactory()` or an audited provider; configure before creating parsers.
4. Disable DTDs and external entities; set `ACCESS_EXTERNAL_DTD=""` and a denying resolver; fail closed if unsupported.
5. If forbidding all `DOCTYPE`s, test empty/simple `DOCTYPE`s separately and enforce per provider rather than trusting `SUPPORT_DTD=false` alone.
6. Set appropriate positive JDK/provider-specific limits (depth, attributes, names, entities) where supported.
7. Inside the event loop, cap depth, elements, records, attributes, and text units; validate namespace/root/domain schema.
8. Use `getElementText()` only for bounded text-only fields; avoid unbounded accumulation of XML/records/events.
9. Keep source and parser in the same ownership scope; close both on every error path.
10. Configure deadlines/read timeouts, concurrency caps, connection pool quotas, and bounded queues.
11. Include positive controls for valid/Unicode XML and negative tests for bytes/depth/attrs/text/DTD/malformed inputs.
12. For XXE, verify **zero file/network side effects**, not merely an exception.
13. Test both `limit` and `limit+1`; verify clear error categories rather than swallowing errors.
14. Re-test parsers whenever upgrading JDK, provider, JDBC driver, schema validator, or transformer.
15. Monitor error categories, latency, CPU, memory, and GC without logging sensitive XML payloads.
16. For database writes, implement rollback/compensation and idempotent retries per business policy.
17. Tune limits to realistic valid application XML rather than keeping tiny demo budgets.
18. Target Java 17+ with current `java.xml` APIs rather than legacy parser configurations.

## 17. Review Questions

**Q1. Why is StAX streaming alone insufficient against XML DoS?**

Because XML can still be too large, too deep, or packed with attributes/nodes/text; the parser, source, downstream, and application state can all exhaust resources. Multi-layer limits are required.

**Q2. Is `Content-Length` enough to enforce max bytes?**

No. The header may be missing/forged, requests may be chunked, or sources may be decompressed. Enforce byte budgets directly on the actual parsed stream.

**Q3. Does `XMLInputFactory.SUPPORT_DTD=false` prove every `DOCTYPE` is rejected?**

No. Some providers skip DTDs and keep parsing. Test and enforce a separate strict `DOCTYPE` policy if all declarations must be forbidden.

**Q4. Is `jdk.xml.maxElementDepth` portable across all StAX implementations?**

No. It is a JDK-specific property; third-party providers may not support it. Check and fail closed when needed.

**Q5. Why cap attributes separately?**

A single element can carry thousands of attributes even when element count and depth are small. Both parser and domain logic still spend CPU and memory.

**Q6. Why is `getElementText()` dangerous on unbounded fields?**

Because it accumulates text content into a `String`, risking heap pressure or `OutOfMemoryError`. Process `CHARACTERS` events in chunks with total and per-field limits.

**Q7. Does `getTextLength()` measure UTF-8 bytes or Java `char`s?**

Java `char` units of the text event, not UTF-8 bytes or code points; non-BMP emoji normally take two UTF-16 units.

**Q8. In negative tests, is observing an exception enough to prove XXE made no network access?**

No. Side effects could happen before the exception; instrument resolver/file/network sandboxes and deny external resource access.

**Q9. Why is a positive XML test required?**

To prove the parser accepts valid XML; if every input fails due to broken configuration, negative tests would pass falsely.

**Q10. What must a byte counter handle besides single-byte `read()`?**

`read(byte[],off,len)` as well, while blocking `skip`/`reset` bypasses; fail on overrun instead of silently truncating.

**Q11. Can `SQLXML` in a DB be assumed sanitized?**

No. Values can come from untrusted origins, and the driver is not responsible for application-side XML parser security.

**Q12. What if XML exceeds a limit mid-way through DB writes?**

Never return "partial success" unless the contract explicitly allows it. Use rollback/compensation and idempotency policies.

**Q13. Why must byte limits also apply after decompression?**

A tiny compressed payload can expand into enormous XML during parsing. Capping only compressed bytes fails against decompression bombs.

**Q14. Does testing only on JDK 24 guarantee identical Java 17 runtime behavior?**

No. Java 17 language/APIs ensure compilation, yet JAXP provider/runtime versions affect errors and security behavior. Run compatibility tests on the real target JDK.

## 18. Official References and Security Guidance

- [Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): property configuration and creating cursor/event readers.
- [Java SE 17 — XMLStreamReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): `next`, event types, `getAttributeCount`, `getTextLength`, and parser lifecycle.
- [Java SE 17 — XMLEventReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): iterator model and closing readers.
- [Java SE 17 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `DTD`, `ENTITY_REFERENCE`, `START_ELEMENT`, `CHARACTERS`.
- [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html): external-access property.
- [Java SE 17 — FilterInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/FilterInputStream.html): wrapping `InputStream` and overriding methods.
- [Java SE 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html): exact decimal arithmetic.
- [Oracle — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): JDK-specific processing limits, `jdk.xml.maxElementDepth`, `jdk.xml.elementAttributeLimit`, entity limits, factory scoping, and StAX.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XXE across StAX/DOM/SAX/Transformer; warning that `SUPPORT_DTD=false` may not reject all `DOCTYPE`s.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource-limiting and DoS mitigation strategies.
- [Java SE 25 — XMLStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): reference for supported APIs on modern JDKs.
