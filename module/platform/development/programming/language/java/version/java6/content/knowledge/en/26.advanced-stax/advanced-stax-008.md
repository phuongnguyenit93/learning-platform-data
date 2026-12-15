# Disabling DTDs or External Entities When Unneeded in StAX (Java)

## 1. Purpose and Use Cases

When a Java application receives XML from HTTP uploads, message queues, integration services, customer-submitted files, or any untrusted source, merely choosing a StAX parser does not make the XML automatically safe. XML documents can contain **`DOCTYPE`/DTDs**, **internal entity** declarations, **external entities** pointing to files or URLs, and structures that force the parser to consume excessive resources.

In many systems, business logic only needs to read XML elements, attributes, and text. **There is no legitimate requirement to load DTDs or open entities from the filesystem or network.** In that case, the security principle is:

> **Disable DTD processing and external entity resolution before creating any XML reader. If policy forbids `DOCTYPE` altogether, enforce a mechanism that actually rejects `DOCTYPE`, rather than merely ignoring DTD contents.**

That is the focus of **"Disabling DTDs or External Entities When Unneeded,"** part of **Advanced StAX**.

After this article, you will be able to:

1. Distinguish `DOCTYPE`, internal/external DTDs, general entities, parameter entities, and the five predefined XML entities.
2. Understand the risks of **XXE**, SSRF, local file disclosure, and XML entity expansion.
3. Properly configure `XMLInputFactory.SUPPORT_DTD=false` and `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES=false`.
4. Use `XMLConstants.ACCESS_EXTERNAL_DTD=""` on supporting implementations and a fail-closed `XMLResolver` that rejects external resources.
5. Distinguish **ignoring DTDs** from **rejecting DTDs**; understand the JDK 22+ `jdk.xml.dtd.support=deny` option.
6. Apply security configuration to **both `XMLStreamReader` and `XMLEventReader`**.
7. Identify misconfigurations that can leave parsers unprotected; avoid conflating similarly named properties.
8. Add limits on bytes, depth, events, text, and time because disabling DTDs alone does not block every XML denial-of-service vector.
9. Distinguish closing a StAX reader from ownership of the input `Reader`/`InputStream`.
10. Run a Java 17+ program against a real StAX parser, testing valid documents alongside dangerous DTD/entity payloads.

**Current scope:** The APIs in `javax.xml.stream` inside the `java.xml` module remain current in Java SE 26. The example targets `--release 17` and was compiled and executed on OpenJDK 24. Both execution modes—default and with `-Djdk.xml.dtd.support=deny`—passed **29/29 checks**.

## 2. What Are DTDs and Entities?

### 2.1. DOCTYPE and DTD

An XML document can begin with a `DOCTYPE` declaration:

```xml
<?xml version="1.0"?>
<!DOCTYPE invoice [
  <!ELEMENT invoice (number)>
  <!ELEMENT number (#PCDATA)>
]>
<invoice>
  <number>INV-001</number>
</invoice>
```

`<!DOCTYPE ...>` can carry an **internal subset** with declarations like `<!ELEMENT>`, `<!ATTLIST>`, and `<!ENTITY>`. It can also reference an **external subset** via `SYSTEM` or `PUBLIC`.

External DTD example:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/invoice.dtd">
<invoice><number>INV-001</number></invoice>
```

If an application **does not need DTDs** to do its job, allowing the parser to process DTDs opens up unnecessary attack surface. That is why it should be turned off directly in factory configuration.

### 2.2. Internal General Entities

A DTD can declare an entity and reference it with `&name;`:

```xml
<!DOCTYPE root [
  <!ENTITY greet "Xin chào">
]>
<root>&greet;</root>
```

When DTD processing is enabled, the parser can expand `&greet;` into `Xin chào`. For untrusted input where DTDs are unneeded, it is best **not to process declarations of this kind**.

### 2.3. External Entities

An external entity points to another resource:

```xml
<!DOCTYPE root [
  <!ENTITY ext SYSTEM "file:///not-a-real-secret">
]>
<root>&ext;</root>
```

This is an **illustrative rejected sample**, not a real resource. If a parser fetches content from files or URLs supplied by user-controlled identifiers, it can cause **local file disclosure**, **SSRF**, or data leaks.

A `DOCTYPE` can also point straight to a DTD at a URL:

```xml
<!DOCTYPE root SYSTEM "https://example.invalid/not-fetched.dtd">
<root/>
```

With untrusted sources, the application should never automatically open a URL simply because it appears in XML.

### 2.4. Parameter Entities and External Subsets

DTDs also support **parameter entities**, written `%name;` inside a DTD. They can reference other declarations or external resources; blocking only general external entities while ignoring external DTDs/parameter entities is insufficient for comprehensive protection.

**Simple policy when DTDs are unneeded:** disallow DTD processing, disallow external entity resolution, disallow external DTD access, and (if strict rejection is required) reject `DOCTYPE`.

### 2.5. The Five Predefined XML Entities Should Still Work

XML has five predefined entities:

| Entity | Corresponding Character |
| --- | --- |
| `&amp;` | `&` |
| `&lt;` | less-than sign |
| `&gt;` | greater-than sign |
| `&quot;` | double quote |
| `&apos;` | single quote |

These are built-in XML entities that **do not require a user-declared DTD**. Disabling DTDs or external entities **does not mean** rejecting valid text escapes like `&amp;`.

Valid XML example:

```xml
<root>
  <name>Xin chào &amp; Java 🌿</name>
</root>
```

After parsing, the text is `Xin chào & Java 🌿`.

Distinguish entity references from text inside CDATA:

```xml
<root>
  <safe><![CDATA[<not-an-element>]]></safe>
</root>
```

`<![CDATA[...]]>` is not a DTD declaration, and its content is plain text. The article's secure configuration still reads CDATA properly.

## 3. Why Disabling DTDs and External Entities Matters

### 3.1. XXE: XML External Entity Injection

**XXE** occurs when an XML processor lets an untrusted document drive resolution of external entities. Risks include:

- Reading files or metadata accessible to the Java process.
- Opening unintended connections to internal addresses (**SSRF**).
- Sending requests to unauthorized hosts.
- Exfiltrating content via errors, output, or other side effects.
- Pushing the parser or system into resource exhaustion.

Not every parser accesses external resources in every default setup; the core rule is **never rely on provider defaults**. Java SE 26 `XMLInputFactory` documents the default of `IS_SUPPORTING_EXTERNAL_ENTITIES` as *unspecified*, while `SUPPORT_DTD` defaults to allowing DTDs. Always set security values **explicitly**.

### 3.2. Entity Expansion and XML Bombs

An internal DTD can declare nested entities that cause text expansion to grow exponentially. An entity expander without limits can exhaust CPU and RAM. The "billion laughs" pattern is the best-known example of this family.

This article **does not execute actual attack payloads**. Test examples use a single tiny entity to confirm the DTD-denial policy applies immediately rather than waiting for entity expansion.

### 3.3. Disabling DTDs Does Not Prevent Every DoS

Dangerous inputs still exist without any DTD:
- XML with extreme **nesting depth**.
- Millions of elements/events.
- A gigantic text node.
- Huge documents or compressed payloads with high decompression ratios.
- Stalled network streams with no deadline.
- Oversized attributes, names, or structures exceeding budgets.

Hence you must combine **input byte budgets**, **processing time budgets**, and **event/depth/content limits**, not merely two StAX flags.

## 4. Two Core StAX Properties

### 4.1. `XMLInputFactory.SUPPORT_DTD`

```java
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
```

This property corresponds to standard name `javax.xml.stream.supportDTD`. Setting `false` requests that the parser not process DTDs. It is the first setting to apply when the application does not need DTDs.

**Warning:** "Not processing" **does not equal** "throwing an exception upon seeing `DOCTYPE`" across every StAX implementation. A parser may **skip the DTD** and keep parsing the remaining XML. If business/security policy demands **rejecting documents containing `DOCTYPE`**, add a verification layer suited to your JDK/provider.

### 4.2. `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES`

```java
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
        false);
```

This property corresponds to standard name `javax.xml.stream.isSupportingExternalEntities`, controlling support for **external parsed entities**.

**Do not treat this as a complete replacement for `SUPPORT_DTD=false`.** If internal DTDs remain enabled, the parser can still process internal entities or other declarations. For an application that **does not need DTDs**, set **both properties to `false`**.

### 4.3. Why Set These Before Creating Readers?

`XMLInputFactory` uses its current configuration to create `XMLStreamReader` or `XMLEventReader`. Follow this sequence:

```text
Create XMLInputFactory
        |
        v
Set SUPPORT_DTD = false
        |
        v
Set IS_SUPPORTING_EXTERNAL_ENTITIES = false
        |
        v
Deny external DTD protocols and resolver
        |
        v
Create XMLStreamReader / XMLEventReader
        |
        v
Read events with DOCTYPE policy
```

Do not configure a factory **after** a reader has been created and expect existing readers to pick up all changes. Build the hardened factory first, then construct readers from it.

### 4.4. `getProperty` and `isPropertySupported`

You can call `factory.getProperty(name)` to verify configured state, or `factory.isPropertySupported(name)` to probe implementation support.

However:
- `isPropertySupported(...)` only indicates the property is recognized; **it does not prove the parser under attack will avoid fetching resources**.
- `getProperty(...)` is a good configuration sanity check, yet **does not substitute for testing with hostile XML**.
- A provider that does not support a security setting can throw `IllegalArgumentException` on `setProperty`. **Fail closed**: never catch and keep parsing.

## 5. Adding External DTD Access Restrictions and a Denying Resolver

### 5.1. `XMLConstants.ACCESS_EXTERNAL_DTD`

On the JDK's built-in JAXP provider, you can set:

```java
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
```

The empty string forbids external DTD access per the external-access property mechanism. In tests on OpenJDK 24, `getProperty(XMLConstants.ACCESS_EXTERNAL_DTD)` returns the exact empty string.

**Compatibility:** This is a JAXP external-access property, not one of the two core constants defined directly on `XMLInputFactory`. Check your real provider and **never ignore unsupported-property errors**; do not assume every StAX provider supports it identically to the JDK's built-in implementation.

Do not confuse `ACCESS_EXTERNAL_DTD` with `ACCESS_EXTERNAL_SCHEMA` or `ACCESS_EXTERNAL_STYLESHEET`. Schema validation and XSLT transformation have **separate** security APIs/settings and are not automatically protected merely because the StAX reader is hardened.

### 5.2. `XMLResolver` Denying Every External Resource

`javax.xml.stream.XMLResolver` lets the StAX processor request an external resource via:

```java
Object resolveEntity(
        String publicID,
        String systemID,
        String baseURI,
        String namespace)
        throws XMLStreamException;
```

This is an illustrative interface signature. If the application forbids loading external resources, the resolver can throw an exception:

```java
factory.setXMLResolver(
        (publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException(
                    "External resource resolution is prohibited");
        });
```

**Why throw instead of returning `null`?** Under the resolver contract, returning `null` can let the parser use its default resolution mechanism. Returning `null` **is not a deny-all policy**. Throwing `XMLStreamException` guarantees the dereference request is denied in this code.

**Note:** A resolver never being called is not standalone proof that all resources were blocked: the parser may simply not attempt resolution because DTDs were disabled. Test policy, provider, and inputs together. In the fixture, zero resolver callbacks occur across the test samples.

### 5.3. Resolvers Do Not Block the Initial Input Source

If the application itself opens:

```java
InputStream input = url.openStream();
XMLStreamReader reader = factory.createXMLStreamReader(input);
```

then **the initial network request already happened before the XML parser ran**. External entity controls do not stop the application from opening that initial URL. This snippet illustrates a design hazard: use caller-owned sources and enforce URL allowlists, network policies, or valid storage paths **before** handing streams to the parser.

For XML uploads, prefer obtaining an `InputStream` from the framework's size-bounded request rather than trusting a `systemId` that could be a client-supplied path or URL.

## 6. Ignoring DTDs vs. Rejecting DOCTYPE

This is the single most important distinction in this article.

| Policy | Meaning | Action |
| --- | --- | --- |
| **Disable DTD processing** | Do not process declarations/subsets | `SUPPORT_DTD=false` |
| **Disable external entities** | Do not resolve external parsed entities | `IS_SUPPORTING_EXTERNAL_ENTITIES=false` |
| **Deny external DTD access** | Disallow external protocols | `ACCESS_EXTERNAL_DTD=""` if supported by provider |
| **Deny resolver** | Reject every resolver callback | `setXMLResolver` throwing an exception |
| **Reject `DOCTYPE`** | Documents containing `DOCTYPE` must fail | JDK 22+ `jdk.xml.dtd.support=deny`, or guaranteed provider/pipeline rejection mechanism |

### 6.1. Checking the `DTD` Event

StAX provides `XMLStreamConstants.DTD`. With the cursor API:

```java
int event = reader.next();
if (event == XMLStreamConstants.DTD) {
    throw new XMLStreamException(
            "DOCTYPE is forbidden",
            reader.getLocation());
}
```

With the event API:

```java
XMLEvent event = events.nextEvent();
if (event.getEventType() == XMLStreamConstants.DTD) {
    throw new XMLStreamException(
            "DOCTYPE is forbidden",
            event.getLocation());
}
```

Both are snippets placed inside loops within the scope of already-created readers.

**Limitation to note explicitly:** A provider may **ignore the DTD without emitting a `DTD` event** when `SUPPORT_DTD=false`. Checking for the `DTD` event is *defense in depth*, not an **absolute portable `DOCTYPE` rejection mechanism** across every provider. If business contracts mandate rejecting `DOCTYPE` on every XML input, test your actual provider or add a dedicated parser/validation step with guaranteed `DOCTYPE` rejection.

### 6.2. JDK 22+ Offers `jdk.xml.dtd.support=deny`

The current JAXP Security Guide describes the `jdk.xml.dtd.support` property with three values:

| Value | Behavior |
| --- | --- |
| `allow` | Permits DTD processing (default of this setting) |
| `ignore` | Ignores DTDs |
| `deny` | **Rejects DTDs as an error** |

On **JDK 22 or newer**, you can configure the JDK system property, for example:

```bash
java -Djdk.xml.dtd.support=deny StaxDtdGuardDemo
```

This command was verified on OpenJDK 24. It is a **JDK-specific setting**, not a portable `XMLInputFactory` constant guaranteed across all providers. If a project compiles targeting Java 17 and runs on Java 17, **do not rely on `jdk.xml.dtd.support`** as though it existed and worked in Java 17.

Keep these distinct:
- `SUPPORT_DTD=false`: portable StAX API, disables DTD processing.
- `jdk.xml.dtd.support=deny`: newer JDK property, rejects DTDs at the supporting JAXP processor layer.
- Event-level rejection: additional check when the reader emits a `DTD` event.

**Never write** a regex like `xml.contains("<!DOCTYPE")` and treat it as a parser security policy: that string can appear legitimately inside comments or CDATA, and lexical variants or different input encodings easily break regex filters. The fixture shows that `<!DOCTYPE` inside a comment is not a DTD declaration.

## 7. Distinguishing Similarly Named Security Settings

| Setting | Appropriate for StAX? | Why |
| --- | --- | --- |
| `XMLInputFactory.SUPPORT_DTD=false` | **Yes** | Disables DTD processing |
| `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES=false` | **Yes** | Disables external parsed entity resolution |
| `XMLConstants.ACCESS_EXTERNAL_DTD=""` | **Yes on supporting providers** | Restricts external DTD access protocols |
| Reject-all `XMLResolver` | **Yes** | Fails closed if resolution is requested |
| `jdk.xml.dtd.support=deny` | **Yes on supporting JDKs (22+)** | Rejects DTDs instead of ignoring them |
| `XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES=false` | **Do not use as primary XXE control** | Controls how entity references are reported/replaced, does not block external DTDs on its own |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | **Not a standard StAX property to set on `XMLInputFactory`** | DOM/SAX/Schema/Transformer have their own configurations |
| `SAXParserFactory` feature `disallow-doctype-decl` | **Do not set directly on `XMLInputFactory`** | Belongs to SAX/DOM parser configuration |
| `TransformerFactory` external stylesheet restriction | **Needed at XSLT layer, does not replace StAX settings** | Stylesheet imports/includes and `document()` use separate loading paths |
| `SchemaFactory` external schema restriction | **Needed at validation layer, does not replace StAX settings** | Validator/schema loading is separate |

A common anti-pattern:

```java
factory.setProperty(
        XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES,
        false);
// Wrong if treated as complete XXE protection.
```

This property does not replace disabling DTDs, external entities, external access, and resolvers.

## 8. Reusable Secure Configuration

In Java 17+ with the JDK default provider, a clearly configured factory looks like:

```java
static XMLInputFactory secureFactory() {
    XMLInputFactory factory =
            XMLInputFactory.newDefaultFactory();

    factory.setProperty(
            XMLInputFactory.IS_NAMESPACE_AWARE, true);
    factory.setProperty(
            XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            false);
    factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setXMLResolver(
            (publicId, systemId, baseUri, namespace) -> {
                throw new XMLStreamException(
                        "External resource resolution is prohibited");
            });

    return factory;
}
```

This is an illustrative Java method using imports `javax.xml.stream.*` and `javax.xml.XMLConstants`. It assumes the JDK built-in provider. In real applications:

1. Create the factory before receiving input.
2. Set **all** required controls.
3. Never catch `IllegalArgumentException` and ignore it.
4. Create readers from the controlled factory.
5. If policy requires rejecting `DOCTYPE`, add a rejection mechanism guaranteed by your provider (JDK 22+ property or suitable pipeline).
6. Use parsers along trust boundaries: never share a factory whose properties are mutated concurrently across threads without synchronization.
7. Close readers and input sources according to ownership.
8. Cap bytes, time, depth, event count, and text.

### 8.1. Why `newDefaultFactory()`?

`XMLInputFactory.newDefaultFactory()` chooses the JDK's **built-in system-default implementation**, ideal for reproducible JDK examples. `XMLInputFactory.newFactory()`/`newInstance()` undergoes JAXP provider lookup and may select a third-party provider.

If production uses Woodstox, Aalto, or another provider, verify the documentation and integration tests for that **exact version**. Compiling cleanly does not prove a provider blocks all external access as intended.

### 8.2. Limitations of `ACCESS_EXTERNAL_DTD`

Per JAXP security guidance, external-access properties control **protocol access** and are not per-host or per-path allowlists. If a system needs a few valid resources, prefer an XML Catalog or strict resolver pointing to **approved local resources** rather than broadly enabling `http`, `https`, or `file`. Any such case requires its own threat model.

If you **do not need DTDs**, there is no reason to re-enable external protocols; the simplest direction is **deny all**.

## 9. Reading XML with `XMLStreamReader` and `XMLEventReader`

### 9.1. Cursor API

`XMLStreamReader` reads XML via `next()` and returns constants such as `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, and `DTD`. Processing loops should check:

```java
while (reader.hasNext()) {
    int event = reader.next();

    if (event == XMLStreamConstants.DTD) {
        throw new XMLStreamException(
                "DTD forbidden", reader.getLocation());
    }

    if (event == XMLStreamConstants.ENTITY_REFERENCE) {
        throw new XMLStreamException(
                "Unexpected entity reference", reader.getLocation());
    }

    // Process start/end/text within limits.
}
```

The `ENTITY_REFERENCE` check is an extra safeguard for specific policies; it cannot replace factory settings. With default replacement of predefined entities enabled, `&amp;` enters text normally. Never reject valid XML-escaped `&` characters.

### 9.2. Event API

`XMLEventReader` returns event objects exposing `event.getEventType()` and `event.getLocation()`:

```java
while (events.hasNext()) {
    XMLEvent event = events.nextEvent();

    if (event.getEventType() == XMLStreamConstants.DTD) {
        throw new XMLStreamException(
                "DTD forbidden", event.getLocation());
    }

    if (event.isEntityReference()) {
        throw new XMLStreamException(
                "Unexpected entity reference", event.getLocation());
    }
}
```

Use the **same hardened factory** to create the event reader. If the application uses another wrapper that instantiates its own StAX provider, verify that the wrapper accepts a pre-configured reader instead of silently parsing raw `InputStream`s with defaults.

### 9.3. Never Re-Parse to Recover Failed XML

If XML is rejected because of a DTD, never attempt a second parse with `SUPPORT_DTD=true` to "salvage data" from an untrusted source. Weakening configuration defeats the defense.

Upon catching `XMLStreamException`, capture `Location` if available, log sanitized diagnostics, and **fail closed**.

## 10. Controlling Resources Beyond DTDs

### 10.1. Capping Bytes Before the Parser

A streaming `XMLReader` **does not automatically** bound a request's byte count. For uploads, enforce a hard byte limit at the ingress layer or in an `InputStream` wrapper before creating the reader. For compressed inputs, limit **both compressed and decompressed data**. Never trust a client-supplied `Content-Length` header alone.

### 10.2. Capping Depth

Inside the cursor loop:

```java
if (event == XMLStreamConstants.START_ELEMENT) {
    depth++;
    if (depth > MAX_DEPTH) {
        throw new XMLStreamException(
                "Maximum XML depth exceeded",
                reader.getLocation());
    }
} else if (event == XMLStreamConstants.END_ELEMENT) {
    depth--;
}
```

This example assumes `depth`/`MAX_DEPTH`/`reader` are defined in the method. Use it to prevent deeply nested input trees.

### 10.3. Capping Event Count

An XML document can pack vast numbers of short tags even when total text is small. Count events after each `next()` and reject if the budget is exceeded. Event counts **do not replace** byte limits; they protect application-layer per-event processing.

### 10.4. Capping Text and Attributes

`XMLStreamReader.getText()` can allocate or return large text chunks. Track total characters processed; for large byte streams, an upstream byte budget is still needed to avoid premature allocation.

Attributes and tag names can also be huge; check provider/JDK limits and request bounds. JDKs provide JAXP processing limit properties, though you should not extrapolate JDK-specific settings to third-party providers.

### 10.5. Time and Concurrency Limits

A parser may block waiting on a network `Reader`/`InputStream`. Configure network read timeouts and HTTP request deadlines at the transport layer and avoid unbounded retries. Many small concurrent documents can also spike RAM and CPU.

**Never** claim disabling DTDs makes a parser completely immune to XML DoS. It is one essential defensive layer among several.

## 11. Complete Java 17+ Program: `StaxDtdGuardDemo.java`

### 11.1. Design

This program uses a **real StAX parser**, not a mocked XML parser. It includes:

- `Guard.factory()` creating a configured `XMLInputFactory.newDefaultFactory()`.
- `XMLStreamReader` reading valid XML, inspecting events, and enforcing budgets.
- `XMLEventReader` reading events under **the same security configuration**.
- `XMLResolver` counting callbacks and throwing on external resource requests.
- `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, `ACCESS_EXTERNAL_DTD=""`.
- Tests for `&amp;`/Unicode, CDATA, internal DTD, external entity, external DTD, comments containing literal `DOCTYPE`, and malformed XML.
- Tests for depth/event/text limits using small payloads rather than real XML bombs.
- Tests verifying `XMLStreamException` carries `Location` on budget violations and that the input source remains caller-owned.

Test cases intentionally avoid real secret files and make zero outbound requests. The URL `example.invalid` is an illustrative name, and `file:///not-a-real-secret` points to no file the program needs to read.

### 11.2. Full Source Code

Save as **`StaxDtdGuardDemo.java`**:

```java
import java.io.Reader;
import java.io.StringReader;
import java.util.concurrent.atomic.AtomicInteger;
import javax.xml.XMLConstants;
import javax.xml.stream.Location;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.events.XMLEvent;

public final class StaxDtdGuardDemo {
    static int passed;

    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    record Limits(int depth, int events, int chars) {}

    record Summary(int starts, int ends, int events,
                   int deepest, String text) {}

    static final Limits BUDGET = new Limits(4, 60, 120);

    static final class TrackReader extends StringReader {
        boolean closed;

        TrackReader(String value) {
            super(value);
        }

        @Override
        public void close() {
            super.close();
            closed = true;
        }
    }

    static final class Guard {
        final AtomicInteger resolverCalls = new AtomicInteger();

        XMLInputFactory factory() {
            XMLInputFactory f = XMLInputFactory.newDefaultFactory();

            f.setProperty(
                    XMLInputFactory.IS_NAMESPACE_AWARE, true);
            f.setProperty(
                    XMLInputFactory.SUPPORT_DTD, false);
            f.setProperty(
                    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                    false);
            f.setProperty(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");

            f.setXMLResolver(
                    (publicId, systemId, baseUri, namespace) -> {
                        resolverCalls.incrementAndGet();
                        throw new XMLStreamException(
                                "External access is forbidden");
                    });

            return f;
        }
    }

    static Summary cursor(
            XMLInputFactory f,
            Reader source,
            Limits lim) throws XMLStreamException {

        XMLStreamReader r = f.createXMLStreamReader(source);
        XMLStreamException primary = null;

        try {
            int events = 0;
            int starts = 0;
            int ends = 0;
            int depth = 0;
            int deepest = 0;
            int chars = 0;

            StringBuilder collected = new StringBuilder();

            while (r.hasNext()) {
                int event = r.next();

                if (++events > lim.events()) {
                    throw new XMLStreamException(
                            "Event limit",
                            r.getLocation());
                }
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                            "DTD forbidden",
                            r.getLocation());
                }
                if (event == XMLStreamConstants.ENTITY_REFERENCE) {
                    throw new XMLStreamException(
                            "Entity forbidden",
                            r.getLocation());
                }

                if (event == XMLStreamConstants.START_ELEMENT) {
                    starts++;
                    deepest = Math.max(deepest, ++depth);

                    if (depth > lim.depth()) {
                        throw new XMLStreamException(
                                "Depth limit",
                                r.getLocation());
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT) {
                    depth--;
                    ends++;
                } else if (event == XMLStreamConstants.CHARACTERS
                        || event == XMLStreamConstants.CDATA) {
                    String chunk = r.getText();
                    chars += chunk.length();

                    if (chars > lim.chars()) {
                        throw new XMLStreamException(
                                "Text limit",
                                r.getLocation());
                    }
                    collected.append(chunk);
                }
            }

            return new Summary(starts, ends, events,
                    deepest, collected.toString());

        } catch (XMLStreamException e) {
            primary = e;
            throw e;
        } finally {
            try {
                r.close();
            } catch (XMLStreamException closeError) {
                if (primary == null) throw closeError;
                primary.addSuppressed(closeError);
            }
        }
    }

    static int eventStarts(
            XMLInputFactory f,
            Reader source,
            Limits lim) throws XMLStreamException {

        XMLEventReader r = f.createXMLEventReader(source);
        XMLStreamException primary = null;

        try {
            int events = 0;
            int starts = 0;

            while (r.hasNext()) {
                XMLEvent event = r.nextEvent();

                if (++events > lim.events()) {
                    throw new XMLStreamException(
                            "Event limit",
                            event.getLocation());
                }
                if (event.getEventType() == XMLStreamConstants.DTD) {
                    throw new XMLStreamException(
                            "DTD forbidden",
                            event.getLocation());
                }
                if (event.isEntityReference()) {
                    throw new XMLStreamException(
                            "Entity forbidden",
                            event.getLocation());
                }
                if (event.isStartElement()) starts++;
            }

            return starts;

        } catch (XMLStreamException e) {
            primary = e;
            throw e;
        } finally {
            try {
                r.close();
            } catch (XMLStreamException closeError) {
                if (primary == null) throw closeError;
                primary.addSuppressed(closeError);
            }
        }
    }

    @FunctionalInterface
    interface XmlTask {
        void run() throws XMLStreamException;
    }

    static XMLStreamException expectFailure(XmlTask run) {
        try {
            run.run();
        } catch (XMLStreamException expected) {
            return expected;
        }
        throw new AssertionError(
                "Expected a parsing failure");
    }

    public static void main(String[] args) throws Exception {
        Guard guard = new Guard();
        XMLInputFactory f = guard.factory();

        check("dtd-support-disabled",
                Boolean.FALSE.equals(f.getProperty(
                        XMLInputFactory.SUPPORT_DTD)));
        check("external-entities-disabled",
                Boolean.FALSE.equals(f.getProperty(
                        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES)));
        check("external-dtd-protocols-denied",
                "".equals(f.getProperty(
                        XMLConstants.ACCESS_EXTERNAL_DTD)));
        check("namespace-aware",
                Boolean.TRUE.equals(f.getProperty(
                        XMLInputFactory.IS_NAMESPACE_AWARE)));
        check("deny-resolver-installed",
                f.getXMLResolver() != null);

        String ok = "<root><name>Xin chào &amp; Java 🌿</name>"
                + "<safe><![CDATA[<x>]]></safe></root>";

        TrackReader input = new TrackReader(ok);
        Summary parsed = cursor(f, input, BUDGET);

        check("valid-xml-start-elements",
                parsed.starts() == 3);
        check("valid-xml-end-elements",
                parsed.ends() == 3);
        check("valid-xml-depth",
                parsed.deepest() == 2);
        check("built-in-ampersand-resolves",
                parsed.text().contains(
                        "Xin chào & Java 🌿"));
        check("cdata-kept-as-text",
                parsed.text().contains("<x>"));
        check("valid-document-no-resolver-call",
                guard.resolverCalls.get() == 0);

        // Input source belongs to caller, not the StAX parser.
        input.close();
        check("caller-closes-source",
                input.closed);

        check("event-reader-valid-document",
                eventStarts(f, new StringReader(ok),
                        BUDGET) == 3);

        String external =
                "<!DOCTYPE root [<!ENTITY ext SYSTEM "
                + "'file:///not-a-real-secret'>]>"
                + "<root>&ext;</root>";

        XMLStreamException externalError = expectFailure(
                () -> cursor(f,
                        new StringReader(external), BUDGET));
        check("external-entity-declaration-rejected",
                externalError != null);
        check("external-rejection-has-location",
                externalError.getLocation() != null);

        check("external-event-reader-rejects-dtd",
                expectFailure(() -> eventStarts(f,
                        new StringReader(external), BUDGET)) != null);
        check("external-resolver-not-entered",
                guard.resolverCalls.get() == 0);

        String internal =
                "<!DOCTYPE root [<!ENTITY item 'text'>]>"
                + "<root>&item;</root>";

        check("internal-dtd-declaration-rejected",
                expectFailure(() -> cursor(f,
                        new StringReader(internal), BUDGET)) != null);

        String externalSubset =
                "<!DOCTYPE root SYSTEM "
                + "'https://example.invalid/not-fetched.dtd'>"
                + "<root/>";

        check("external-subset-rejected",
                expectFailure(() -> cursor(f,
                        new StringReader(externalSubset),
                        BUDGET)) != null);
        check("still-no-resolver-use",
                guard.resolverCalls.get() == 0);

        String comment =
                "<root><!-- <!DOCTYPE root> -->"
                + "<item>ok</item></root>";

        check("comment-containing-doctype-is-safe",
                cursor(f, new StringReader(comment),
                        BUDGET).starts() == 2);

        String malformed = "<root><child></root>";
        check("bad-xml-still-fails",
                expectFailure(() -> cursor(f,
                        new StringReader(malformed),
                        BUDGET)) != null);

        String nested =
                "<a><b><c><d><e/></d></c></b></a>";
        XMLStreamException depth = expectFailure(
                () -> cursor(f,
                        new StringReader(nested), BUDGET));
        check("depth-budget-protects",
                depth.getMessage().contains("Depth limit"));

        String manyElements =
                "<root>" + "<item/>".repeat(50) + "</root>";
        XMLStreamException count = expectFailure(
                () -> cursor(f,
                        new StringReader(manyElements),
                        BUDGET));
        check("event-budget-protects",
                count.getMessage().contains("Event limit"));

        String bigText =
                "<root>" + "x".repeat(140) + "</root>";
        XMLStreamException text = expectFailure(
                () -> cursor(f,
                        new StringReader(bigText), BUDGET));
        check("text-budget-protects",
                text.getMessage().contains("Text limit"));

        check("budget-failures-retain-location",
                depth.getLocation() != null
                && count.getLocation() != null
                && text.getLocation() != null);

        check("events-outnumber-start-elements",
                parsed.events() > parsed.starts());
        check("factory-implementation-available",
                !f.getClass().getName().isBlank());
        check("no-external-resolver-calls-throughout",
                guard.resolverCalls.get() == 0);

        System.out.println("passed=" + passed);
    }
}
```

### 11.3. Compiling and Running

In the directory containing `StaxDtdGuardDemo.java`:

```bash
javac --release 17 -encoding UTF-8 StaxDtdGuardDemo.java
java StaxDtdGuardDemo
```

The following command also passed verification on OpenJDK 24:

```bash
java -Djdk.xml.dtd.support=deny StaxDtdGuardDemo
```

**Note:** On a Java 17 runtime, do not assume JDK-specific `jdk.xml.dtd.support` is supported; Java 17 code still needs `SUPPORT_DTD=false`, external entity policies, and provider testing. The commands require no external libraries and open no files/URLs containing sensitive resources.

### 11.4. Verified Actual Stdout

Both execution modes on OpenJDK 24 printed the exact lines below (differing only by a runner-added marker when comparing the two runs):

```text
PASS dtd-support-disabled
PASS external-entities-disabled
PASS external-dtd-protocols-denied
PASS namespace-aware
PASS deny-resolver-installed
PASS valid-xml-start-elements
PASS valid-xml-end-elements
PASS valid-xml-depth
PASS built-in-ampersand-resolves
PASS cdata-kept-as-text
PASS valid-document-no-resolver-call
PASS caller-closes-source
PASS event-reader-valid-document
PASS external-entity-declaration-rejected
PASS external-rejection-has-location
PASS external-event-reader-rejects-dtd
PASS external-resolver-not-entered
PASS internal-dtd-declaration-rejected
PASS external-subset-rejected
PASS still-no-resolver-use
PASS comment-containing-doctype-is-safe
PASS bad-xml-still-fails
PASS depth-budget-protects
PASS event-budget-protects
PASS text-budget-protects
PASS budget-failures-retain-location
PASS events-outnumber-start-elements
PASS factory-implementation-available
PASS no-external-resolver-calls-throughout
passed=29
```

**QA results:** `javac --release 17` on JDK 24 PASS. Normal run **29/29 PASS**. Run with `-Djdk.xml.dtd.support=deny` **29/29 PASS**. No database needed, no huge XML bomb used, and no attempt to access real external resources.

### 11.5. Meaning of Results

| Test Group | What Was Verified | Limitations of Conclusion |
| --- | --- | --- |
| Factory properties | DTDs and external entities off, external DTD protocols denied | Verified only on the tested JDK provider |
| Resolver | Denying resolver installed, never invoked on test XML | Does not prove every provider has identical internal resolution behavior |
| Plain XML | Reads Unicode, `&amp;`, CDATA | No DTD present, so no essential feature traded off |
| XML with external entity | Document rejected | Does not open a real file; test does not measure network |
| Event API | Event reader also rejects DTDs | Does not harden only the cursor path |
| Internal DTD | Internal entity also rejected per policy | Does not execute an expansion DoS |
| External subset | `DOCTYPE SYSTEM` URI rejected | Sends no HTTP request to URI |
| Comment | Literal `<!DOCTYPE` inside comment not mistaken for declaration | Regex string scans cannot replace a parser |
| Malformed XML | Still throws `XMLStreamException` | Does not bypass well-formedness validation |
| Depth/events/text limits | App logic stops when budgets are exceeded | Does not replace byte limits or provider resource limits |
| Input ownership | Caller proactively closes `Reader` | Does not rely on the provider auto-closing at EOF |

## 12. A Practical Observation About Closing the Reader

The Javadoc of `XMLStreamReader.close()` states that it frees resources owned by the reader and **has no contract to close the underlying input source**. Therefore, the caller must own and close the `InputStream` or `Reader` it opened, for example:

```java
try (InputStream in = Files.newInputStream(path)) {
    XMLStreamReader parser =
            secureFactory().createXMLStreamReader(in);
    try {
        // Parse bounded XML.
    } finally {
        parser.close();
    }
}
```

This is a **snippet requiring imports `java.io.InputStream`, `java.nio.file.Files`/`Path`**, the `secureFactory` method, and variable `path`. This pattern keeps ownership clear.

An implementation nuance: during fixture runs with `StringReader`, the JDK provider caused the source reader to close upon reaching the end of the document. **Never rely on this observation as a portable promise that `parser.close()` always closes the input.** Therefore, the final code always has the caller invoke `input.close()` per ownership, even if a provider closed it earlier.

**Do not** write secure XML handling while forgetting to close file/socket streams. Denying DTDs does not replace resource management.

## 13. DTD Is Not the Only Layer Capable of Loading External Resources

An XML pipeline may include:

```text
Untrusted InputStream
       |
       v
Hardened StAX reader
       |
       +--> Business parsing / data extraction
       |
       +--> JAXB unmarshal (if handed a hardened reader)
       |
       +--> Schema validation (needs separate SchemaFactory/Validator controls)
       |
       +--> XSLT transformation (needs separate TransformerFactory controls)
```

Notes:

- **JAXB**: If a wrapper accepts a raw `InputStream` and creates its own parser, your StAX factory settings may **not be applied**. Pass a hardened `XMLStreamReader`/`XMLEventReader` where supported by the API, and test the wrapper.
- **`SchemaFactory`/`Validator`**: External schema loading has separate `ACCESS_EXTERNAL_SCHEMA`, `ACCESS_EXTERNAL_DTD`, and resolvers. Do not treat `SUPPORT_DTD=false` on StAX as sufficient for schema validation.
- **`TransformerFactory`**: XSLT has `xsl:include`, `xsl:import`, and `document()`, requiring `ACCESS_EXTERNAL_STYLESHEET`, `ACCESS_EXTERNAL_DTD`, and a suitable `URIResolver`. A hardened StAX reader does not restrict network fetches initiated by a stylesheet.
- **DOM/SAX**: Have their own factories and features. Do not copy `XMLInputFactory.SUPPORT_DTD` to a DOM parser assuming identical APIs.
- **XInclude**: Some other XML processors can load external resources via XInclude; StAX settings are not a universal security sandbox across every step.

This article teaches **StAX** only; never use one configuration to claim the entire XML stack is secure.

## 14. What If Business Logic Strictly Requires a DTD?

In many applications, the best answer remains **not needing a DTD**—using XML Schema or a service-controlled rule set instead. Yet if a trusted XML format genuinely uses a DTD:

1. Identify *why* the DTD is needed and where the trust boundary lies.
2. Distinguish usable internal DTDs from external subsets/parameter entities.
3. Never open external protocols broadly just to accept one file.
4. Use an **allowlisting resolver** or XML Catalog with strict resolution to system-approved resources.
5. Keep network/file permissions and resource budgets as tight as required.
6. Enforce limits on entity expansion, entity size, total entity size, depth, memory, and time per provider.
7. Test with hostile data under identical production configurations.
8. Maintain versioned configuration and security reviews for policy exceptions.

**Never** advise flipping `IS_SUPPORTING_EXTERNAL_ENTITIES=true` casually. A DTD-enabled configuration is a special trust policy, never the default for external XML.

### 14.1. Fail Closed on Unsupported Properties

If a provider rejects a setting:

```java
try {
    factory.setProperty(
            XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
} catch (IllegalArgumentException unsupported) {
    throw new IllegalStateException(
            "Cannot enforce required XML security settings",
            unsupported);
}
```

This is an in-method snippet with `factory`. **Never** merely log a warning and keep parsing untrusted XML. Also never treat `isPropertySupported` as a "safety certificate": test end-to-end with malformed/XXE-shaped inputs.

## 15. Integration Testing on the Production Parser/Provider

The fixture tested the JDK default provider. For production, build a matrix:

| Test | Data | Expected |
| --- | --- | --- |
| Basic XML | Elements/attributes/text | Parses successfully |
| Escaped text | `&amp;`, `&lt;`, Unicode | Decodes properly |
| CDATA | `<![CDATA[...]]>` | Preserves content as text |
| Empty `DOCTYPE` | `<!DOCTYPE root>` | Rejects if policy forbids `DOCTYPE` |
| Internal DTD | Small internal entity | Does not process DTD if disallowed |
| External entity | Mock `SYSTEM` file URI | No file read; rejects per policy |
| External DTD | Mock `SYSTEM` HTTP URI | No request sent; rejects/denies access |
| Parameter entity | DTD with parameter entity | Neither fetched nor expanded |
| XML-bomb shape | Small payload with nested declarations | Blocked early without triggering real resource exhaustion |
| `DOCTYPE` in comment | Literal inside XML comment | Not mistaken for declaration |
| Namespaces | Valid/invalid prefixes | Behaves per namespace-aware parser |
| Malformed XML | Mismatched closing tag | Throws `XMLStreamException` |
| Deep nesting | Depth exceeds limit | Stops per budget |
| Event count | Excessive tags | Stops per budget |
| Long text | Text exceeds char budget | Stops; byte cap still enforced at input layer |
| Unsupported property | Provider lacks security setting | Fails closed |
| `XMLEventReader` | Separate event API | Does not bypass policy |
| Parser provider change | Switching JDK/third-party | No regression blocking DTD/entities |
| Source ownership | File/HTTP stream | Caller closes source |
| Schema/XSLT integration | Transformer/validator | Separate restrictions enforced |

For external-access tests, use a network-isolated test environment and harmless file identifiers. Never test XXE by attempting to read real secret files or performing SSRF in production.

**Crucial point:** If a provider emits no `DTD` event when `SUPPORT_DTD=false`, integration tests must verify the actual policy: does it merely ignore or genuinely reject? If the product requires strict rejection, use another mechanism guaranteed by the runtime/provider, such as the JDK 22+ DTD deny property or an explicit parser validation layer.

## 16. Common Mistakes

**1. Calling only `newFactory()` and parsing untrusted XML.**  
Defaults are not guaranteed safe. Set explicit security controls.

**2. Setting only `SUPPORT_DTD=false` and assuming every external access is eliminated across all providers.**  
Also set `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, deny external DTD protocols, and install a denying resolver.

**3. Setting only `IS_SUPPORTING_EXTERNAL_ENTITIES=false` while leaving DTD processing enabled.**  
Internal DTDs/entities can still be processed. When DTDs are unneeded, disable DTDs completely.

**4. Confusing ignoring DTDs with rejecting `DOCTYPE`.**  
A parser may keep reading the XML; strict rejection requires a guaranteed mechanism.

**5. Trusting a `DTD` event check alone to catch every `DOCTYPE`.**  
A provider can skip the DTD without emitting the event.

**6. Using a `contains("<!DOCTYPE")` regex as a security filter.**  
It breaks on comments/CDATA/encodings; use proper parser policies.

**7. Using `IS_REPLACING_ENTITY_REFERENCES=false` as the sole XXE mitigation.**  
No. It controls event representation, not disabling external resolution.

**8. Using `XMLConstants.FEATURE_SECURE_PROCESSING` as a generic property on a StAX factory.**  
StAX lacks this contract compared to DOM/SAX/Transformer; use supported StAX settings.

**9. Returning `null` from `XMLResolver` intending to deny.**  
It can hand resolution back to the parser default. Deny by throwing an exception.

**10. Setting properties after creating `XMLStreamReader`.**  
There is no guarantee an existing reader picks up new settings.

**11. Catching `IllegalArgumentException` from unsupported settings and still parsing.**  
Dangerous fail-open behavior. Configuration failure must stop untrusted XML intake.

**12. Assuming `ACCESS_EXTERNAL_DTD=""` replaces all other protections.**  
The external-access property is one layer, not a substitute for disabling DTDs, resolvers, or limits.

**13. Enabling `http`, `https`, `file` because a single DTD needs fetching.**  
Protocol allowlists are not per-host/per-file allowlists. Use a controlled catalog/resolver.

**14. Assuming `jdk.xml.dtd.support=deny` exists on Java 17.**  
That is a JDK-specific mechanism introduced in JDK 22+; target versions matter.

**15. Believing `TransformerFactory` is safe just because StAX is hardened.**  
XSLT has its own external dependencies; harden the full pipeline.

**16. Believing `XMLEventReader` uses a different default policy and needs no configuration.**  
Every reader must come from a hardened factory.

**17. Neglecting `InputStream`/`Reader` ownership.**  
`parser.close()` does not excuse the caller from closing the input source.

**18. Assuming `parser.close()` always or never closes the source across every provider/runtime.**  
Contract and implementation can diverge in practice. The caller should manage source scope explicitly.

**19. Running huge XML-bomb payloads in production to "test."**  
Unnecessary. Verify early rejection with small samples.

**20. Not capping depth and event counts.**  
XML without DTDs can still cause DoS.

**21. Not capping input bytes and decompressed sizes.**  
Event budgets do not replace hard ingress byte bounds.

**22. Opening user-supplied URLs yourself and assuming `XMLResolver` will block them.**  
Initial URL opening happens outside the parser.

**23. Logging full raw XML or `systemId`s containing secrets on error.**  
Log only the minimum needed data, redacted.

**24. Testing only valid XML without testing external entities and internal DTDs.**  
Insufficient to prove security controls work.

**25. Treating zero resolver callbacks as an absolute safety guarantee.**  
Must combine settings, network/file policies, provider tests, and resource bounds.

**26. Using a raw source `String` to process multi-GB documents.**  
StAX can stream, yet you already materialized the entire input before the parser reads it. Use bounded streams by design.

**27. Not controlling provider lookup when third-party parsers are present.**  
`newFactory()` may pick another provider; test compatibility and security settings.

**28. Reusing one mutable factory while changing properties concurrently across requests.**  
Mutating settings while creating readers is not guaranteed safe. Create/configure at startup and manage lifecycle.

## 17. Adoption Checklist

- [ ] Identify XML sources that may be untrusted.
- [ ] Confirm business logic **does not need DTDs**, or define an explicit policy if needed.
- [ ] Set `XMLInputFactory.SUPPORT_DTD=false` **before creating readers**.
- [ ] Set `IS_SUPPORTING_EXTERNAL_ENTITIES=false`.
- [ ] Restrict external DTD access using a provider-supported property.
- [ ] Install a deny-all `XMLResolver` when external references are unneeded.
- [ ] Never ignore unsupported security configuration errors.
- [ ] If `DOCTYPE` must be rejected, choose a guaranteed mechanism; consider JDK 22+ `jdk.xml.dtd.support=deny`.
- [ ] Add `DTD` event checks as defense in depth, without treating them as universal rejection.
- [ ] Apply configuration to both cursor and event reader paths.
- [ ] Enforce limits on bytes, depth, event count, text, and time.
- [ ] Keep `InputStream`/`Reader` ownership and closing explicit.
- [ ] Handle `XMLStreamException` with `Location` safely; never expose secrets.
- [ ] Configure downstream systems (JAXB/schema/XSLT) independently.
- [ ] Test external/internal DTDs/entities, malformed XML, predefined entities, and CDATA.
- [ ] Test on the exact JDK and provider running in production.
- [ ] Monitor XML parsing failures, security violations, and memory/CPU usage.

## 18. Review Questions

**1. When DTDs are unneeded, which property should be set first?**  
`XMLInputFactory.SUPPORT_DTD=false`.

**2. Why also set `IS_SUPPORTING_EXTERNAL_ENTITIES=false`?**  
To disable external parsed entity resolution.

**3. Does `SUPPORT_DTD=false` guarantee every document containing `DOCTYPE` is rejected?**  
No. A provider may ignore the DTD and keep parsing.

**4. When strict `DOCTYPE` rejection is needed on JDK 22+, which property exists?**  
`jdk.xml.dtd.support=deny` per the JAXP Security Guide.

**5. Can code targeting Java 17 rely on this property on Java 17?**  
No: it is a JDK-specific mechanism of newer JDKs, not part of the Java 17 contract.

**6. Why use a resolver that throws `XMLStreamException` instead of returning `null`?**  
Because `null` can allow the parser to fall back to the default resolver.

**7. What does `ACCESS_EXTERNAL_DTD=""` mean?**  
Denies external DTD access protocols on providers supporting the property.

**8. Why must `&amp;` still parse properly?**  
It is a predefined XML entity requiring no user-defined DTD.

**9. Is CDATA a DTD?**  
No. CDATA represents literal text.

**10. Why can a regex searching for `<!DOCTYPE` be wrong?**  
Because that string may appear as text inside comments or CDATA, aside from lexical and encoding issues.

**11. Does disabling DTDs prevent all XML-based DoS?**  
No. You still need limits on input bytes, depth, events, text, and time.

**12. Does `XMLStreamReader.close()` replace the caller closing `InputStream`/`Reader`?**  
Do not rely on it. Manage source ownership separately.

**13. If a provider does not support a security setting, what should happen?**  
Fail closed and refuse to process untrusted XML.

**14. What if XML is passed to JAXB or XSLT?**  
Ensure wrappers receive hardened parsers and harden transformation/validation layers independently.

**15. Can `getXMLResolver() != null` alone prove safety?**  
No. Proper policies, behavioral tests, and resource bounds are required.

**16. Why must both `XMLStreamReader` and `XMLEventReader` be tested?**  
Because an application might use either API; the event path must not bypass security settings.

**17. Does 29/29 PASS prove every other provider is equally safe?**  
No. It reflects results on the tested JDK provider and test inputs; production-specific tests are still needed.

## 19. Current Documentation

- [Java SE 26 — `XMLInputFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): standard property table, default behavior, `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and factory methods.
- [Java SE 26 — `XMLResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLResolver.html): external-resource resolution interface.
- [Java SE 26 — `XMLStreamReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): cursor events, `next()`, `getLocation()`, `close()`.
- [Java SE 26 — `XMLEventReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): event API and cleanup.
- [Java SE 26 — `XMLStreamConstants`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `DTD`, `ENTITY_REFERENCE`, `START_ELEMENT`, and event codes.
- [Java SE 26 — `XMLStreamException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): error messages, `Location`, and cause.
- [Java SE 26 — `XMLConstants`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): external-access properties.
- [Oracle Java SE 26 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): DTD `allow`/`ignore`/`deny` policies, external resource limits, and XML processor protection.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): current StAX configuration, disabling DTDs/external entities, denying resolvers, and fail-closed guidance.

**Conclusion:** For untrusted XML where business logic does not need DTDs, **disable both DTD processing and external entity resolution**, restrict external DTD access, use a resolver that denies external references, and fail closed if configuration is unsupported. Distinguish **ignoring DTDs** from **rejecting `DOCTYPE`**; when strict rejection is required, apply a mechanism guaranteed on your exact JDK/provider. At the same time, cap bytes, depth, event count, text, and time, test both cursor and event paths, and keep input-source ownership explicit.
