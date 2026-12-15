# Preventing Path Traversal, XXE, and Untrusted Deserialization in Java 27

A Java application handling user-supplied paths, parsing XML from external APIs, or accepting serialized bytes over the network is bringing **untrusted data across a security boundary**. If that data is treated as part of a filesystem path, a directive to fetch XML resources, or an arbitrary Java object, the application may inadvertently read files outside allowed scope, reach internal systems, or trigger dangerous behavior while reconstructing objects.

This lesson belongs to the **Java Application Security** chapter and focuses on three vulnerability classes often rooted in **confusing data with authority to perform actions**:

1. **Path traversal (CWE-22):** an input alters the file location a program opens, including via `..`, absolute paths, or symbolic links.
2. **XML External Entity – XXE (CWE-611):** an XML processor accesses unauthorized DTDs, entities, schemas, or external resources.
3. **Unsafe deserialization (CWE-502):** reconstructing objects from untrusted byte streams, potentially triggering class logic before the application checks the resulting type.

Examples use APIs current in **Java 27**: `Path`, `Files`, `SecureDirectoryStream`, JAXP, `ObjectInputFilter`, and resource-bounding APIs. Do not rely on `SecurityManager` as a solution: Java permanently disabled the Security Manager under **JEP 486 (JDK 24)**. The goal is designing **without granting authority to input data**, rather than patching flaws with a simple character denylist.

> **General principle:** explicitly define **permitted resources**, **which components may open resources**, **parser/filter configuration**, and **size/time limits**. When a required security control cannot be configured, **fail closed** rather than continuing with unclear defaults.

## 1. Three Attack Surfaces and Trust Boundaries

| Entry Point | Untrusted Data | Dangerous Action if Mishandled | Primary Strategy |
| --- | --- | --- | --- |
| File download/access APIs | Filenames/paths from URLs, forms, messages | `Files.readAllBytes`, `Files.newInputStream`, deleting/writing outside allowed directory | Reject arbitrary paths; constrain names, use `Path` and race-resistant operations |
| XML ingestion APIs | XML, DTD, `xsi:schemaLocation`, XSLT directives | Parser/transformer reads local files or calls disallowed URLs | Disallow DTDs when unneeded; lock down external access on every JAXP factory type |
| Bytes/object ingestion APIs | Java Serialization streams, `XMLDecoder`, or automatic bindings | Instantiating unexpected objects/graphs, invoking deserialization hooks | Avoid native deserialization; when unavoidable, use allowlists + resource limits + filters |

Example data flow:

```text
HTTP request / upload / queue message
       │
       ▼
[Untrusted bytes / string]
       │
       ├─ path parameter ───> resolver ───> OS file system
       │                         ▲
       │                 must validate scope and links
       │
       ├─ XML document ────> JAXP parser/validator/transformer
       │                         ▲
       │                 block DTDs, external resources
       │
       └─ serialized bytes ─> ObjectInputStream / binding
                                 ▲
                         prefer avoiding Java serialization
```

**Input validation** is only part of the defense. A syntactically valid filename can still point to a symbolic link; well-formed XML can still carry external-access directives; a serialization stream with a valid header can still instantiate disallowed classes.

## 2. Path Traversal: Mechanism and Enabling Conditions

Suppose an application serves documents from a configured directory:

```text
/opt/app/documents/
  handbook.pdf
  invoice-001.pdf

/opt/app/secrets/
  credentials.txt
```

An unsafe implementation:

```java
// DO NOT USE: concatenating/resolving user data directly into a path.
Path root = Path.of("/opt/app/documents");
Path requested = root.resolve(userProvidedPath);
byte[] content = Files.readAllBytes(requested);
```

If `userProvidedPath` is `../secrets/credentials.txt`, `resolve` can produce a path escaping the documents directory. This is purely an illustration of the path bug; when testing, use dummy files and never access real sensitive data.

Other variants to consider:

- Absolute paths can make `resolve` **discard `base`** depending on the provider.
- On Windows, there are `\` separators, drive letters, UNC paths, and special naming rules.
- Multiple URL-decoding layers may exist: `%2e%2e%2f` can turn into `../` at one processing layer; never validate before decoding and open after decoding.
- Symbolic links inside a valid directory can point outside the allowed directory.
- Files/directories can be swapped **between check time and open time** (*time-of-check-to-time-of-use*, TOCTOU).
- Hard links, mount points, and filesystem providers can create relationships beyond what string comparison alone sees.

Security cannot rest on `input.contains("..")`. That check easily misses alternative path encodings while accidentally rejecting valid names.

### 2.1. `normalize` and `startsWith`: Important, Yet Insufficient

```java
Path base = Path.of("/opt/app/documents").toAbsolutePath().normalize();
Path candidate = base.resolve(userProvidedPath).normalize();

if (!candidate.startsWith(base)) {
    throw new SecurityException("Outside document directory");
}
```

The snippet above **checks lexical path containment**, blocking `..` escapes beyond `base` in many cases. However:

- `normalize()` **does not touch the filesystem**; it does not resolve symbolic links.
- `Path.startsWith(Path)` checks by **path components** (better than string prefix matching), yet still does not stop races or hard links.
- `candidate.startsWith(base)` can pass **before** an entry inside `base` is swapped for a symlink; the subsequent open can then follow the link.
- Paths across different providers do not necessarily share identical comparison or case-sensitivity rules.

Therefore, the snippet above is **one defensive layer, not complete proof of safety**.

### 2.2. `toRealPath`: Checking Against the Live Filesystem

For files that **already exist**, you can compare resolved real paths:

```java
Path baseReal = configuredRoot.toRealPath();
Path fileReal = baseReal.resolve(relativeName).toRealPath();

if (!fileReal.startsWith(baseReal)) {
    throw new SecurityException("Resolved file leaves allowed root");
}
```

`toRealPath()` resolves symbolic links to their targets by default, so it can catch outward-pointing links **at check time**. Still, entries can be swapped before `Files.newInputStream(fileReal)` runs. `toRealPath(LinkOption.NOFOLLOW_LINKS)` also **does not equal** “having a sandbox”: depending on the filesystem, it may leave links unresolved, so it cannot replace access-control policies.

**Conclusion:** use canonical/real-path checks where appropriate to detect boundary escapes, but for directories modifiable by attackers, use **directory-handle** operations or stricter OS/FS boundaries to address races.

## 3. Designing Path Traversal Defenses for Single-File Download Endpoints

If an API only needs to serve **a single file by name** rather than traversing arbitrary directory trees, the simplest design is **never letting the client supply a path**.

Example contract:

```http
GET /documents/handbook.pdf
```

The controller accepts a **leaf filename**, never paths containing separators. Sample policy:

```java
import java.util.regex.Pattern;

private static final Pattern SAFE_LEAF =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,127}");

static String validateLeaf(String userValue) {
    if (userValue == null || !SAFE_LEAF.matcher(userValue).matches()) {
        throw new IllegalArgumentException("Invalid document name");
    }
    return userValue;
}
```

These rules:

- Accept only an allowed character set and bounded length.
- Disallow `/`, `\`, colons, or strings consisting solely of `..`.
- Never use input as an absolute path or to pick directories.
- May still not cover every filesystem quirk (such as special device names on Windows), so tailor the contract to the deployment environment.

Even safer is **never exposing internal filenames in the API**: accept a UUID document ID, look up metadata/ACL on the server, and map it to a server-controlled path.

### 3.1. Access Control Checks Are Mandatory

A path-safe filename **does not mean the user is authorized to read that file**. The endpoint must also verify:

1. Is the user/tenant authenticated?
2. Does the document belong to the current tenant?
3. Does the user have permission to read or download this document?
4. Is the metadata result still valid at execution time?
5. Are permission errors vs. not-found errors returned under an anti-disclosure policy?

**Path traversal** and **broken object-level authorization** are two separate risks. Fixing one does not automatically resolve the other.

## 4. `SecureDirectoryStream`: Preventing Path Swaps During Open

`java.nio.file.SecureDirectoryStream<Path>` enables operations relative to an **open directory handle**. It is designed for security-critical applications that must reduce races when path components are swapped or moved by another process.

**Critical condition:** the API works only when supported by the filesystem provider and OS. The result of `Files.newDirectoryStream(...)` is **not always** a `SecureDirectoryStream`. For untrusted data inside a directory an attacker can modify, never silently fall back to normal path-opening and assume equivalent safety.

### 4.1. Standalone Example: Reading a File Through a Directory Handle

The example below accepts only a single-level filename, rejects a final symbolic link, caps data size (1 MiB), and **fails closed** if the provider lacks `SecureDirectoryStream`. It assumes `configuredRoot` is a fixed, server-configured directory, **not** taken from the request.

```java
// File: SecureDocumentReaderDemo.java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.util.Set;
import java.util.regex.Pattern;

public final class SecureDocumentReaderDemo {
    private static final int MAX_BYTES = 1_048_576;
    private static final Pattern SAFE_LEAF =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,127}");

    private SecureDocumentReaderDemo() {}

    static byte[] readOneFile(Path configuredRoot, String fileName)
            throws IOException {

        if (fileName == null || !SAFE_LEAF.matcher(fileName).matches()) {
            throw new IllegalArgumentException("Invalid file name");
        }

        // Root configured by the server, never from the client.
        Path root = configuredRoot.toRealPath();

        try (DirectoryStream<Path> directory = Files.newDirectoryStream(root)) {
            if (!(directory instanceof SecureDirectoryStream<?>)) {
                throw new IOException("Secure directory access unavailable");
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                    (SecureDirectoryStream<Path>) directory;

            // Single-component filename, opened relative to the directory handle.
            try (SeekableByteChannel channel = secure.newByteChannel(
                    Path.of(fileName),
                    Set.of(StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS))) {

                ByteArrayOutputStream output = new ByteArrayOutputStream();
                ByteBuffer buffer = ByteBuffer.allocate(8_192);

                while (channel.read(buffer) != -1) {
                    buffer.flip();

                    if ((long) output.size() + buffer.remaining() > MAX_BYTES) {
                        throw new IOException("Document exceeds size limit");
                    }

                    output.write(
                        buffer.array(), 0, buffer.remaining());
                    buffer.clear();
                }
                return output.toByteArray();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.out.println(
                "Usage: java SecureDocumentReaderDemo <trusted-dir> <filename>");
            return;
        }

        byte[] bytes = readOneFile(Path.of(args[0]), args[1]);
        System.out.println("Read " + bytes.length + " bytes");
    }
}
```

Explanation:

- `root.toRealPath()` verifies `root` exists, though safety still relies on **`root` coming from trusted configuration**.
- `Files.newDirectoryStream(root)` opens a handle to the directory; the code requires `SecureDirectoryStream` capability rather than silently degrading protection.
- `secure.newByteChannel(Path.of(fileName), Set.of(READ, NOFOLLOW_LINKS))` opens the entry relative to the **directory handle** and refuses to follow a symlink on the final entry.
- `MAX_BYTES` prevents reading oversized files into RAM. In production, prefer **bounded streaming responses** with timeout policies for large files.
- `try-with-resources` closes both the channel and directory handle on completion or exception.
- `main` prints only the byte count, never the file contents.

**Limitations:** a directory handle does not grant read access if the OS denies it; `SecureDirectoryStream` does not replace ACL/tenant checks. Hard links and mount points may require separate policies. If `root` is moved during processing, operations relative to the handle still apply to the already-open directory object; that behavior may need operational consideration.

### 4.2. What If the Filesystem Does Not Support `SecureDirectoryStream`?

Never fall back **silently** to a weaker method when attackers can write to the directory. Choose one of these defensible approaches:

- Move protected content into a directory where **untrusted actors cannot rename entries or swap symlinks**, enforced by proper OS permissions.
- Use a storage service providing explicit object IDs, access control, and atomic operations.
- Use an OS-backed provider/API supporting directory-handle operations.
- Reject functionality whose required protection guarantees cannot be met on that environment.

For **uploads**, never trust the original filename to write files. Generate a random internal name, store original-name metadata separately for display after appropriate escaping, and use `CREATE_NEW`/appropriate permissions to prevent unintended overwrites. Preventing path traversal **does not** solve malware uploads or content execution, so you also need file-type policies, content scanning, and storage outside executable web roots.

## 5. What Is XML External Entity (XXE)?

XML can contain `DOCTYPE`, entity definitions, and references to external resources. When a parser allows loading external DTDs/entities, externally supplied XML can cause the server to:

- Unintentionally read local files.
- Issue requests to internal or external addresses (*server-side request forgery – SSRF*).
- Exhaust CPU/memory via entity expansion or deeply nested XML.
- Leak data via parse outputs, logs, or verbose errors.

An XML example **using only an internal entity** to illustrate syntax (accessing no files or URLs):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note [
    <!ENTITY author "Example">
]>
<note><from>&author;</from></note>
```

For APIs that **do not need DTDs**, **reject `DOCTYPE` altogether** rather than disabling only external entities. Allowing partial DTD support can still leave expansion/DoS risks or other parser features exposed.

**XXE is not limited to DOM**: SAX, StAX, XSLT, schema validators, XPath (if parsing XML beforehand), JAXB/unmarshallers, and third-party XML libraries can expose different surfaces. Every component instantiating a parser or transformer must be configured appropriately.

## 6. Hardening the DOM Parser Against XXE in Java 27

`DocumentBuilderFactory` and `DocumentBuilder` belong to JAXP (`javax.xml.parsers`). Configure security **before creating the builder**:

1. Select a trusted JAXP implementation.
2. **Disallow `DOCTYPE`**.
3. Enable `FEATURE_SECURE_PROCESSING`.
4. Set external DTD/schema access to the **empty string**.
5. Do not enable XInclude.
6. Bound input size per API contract.
7. Halt processing if any mandatory setting is unsupported.

### 6.1. Complete Program: Safe XML Parsing

```java
// File: SecureXmlDemo.java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXmlDemo {
    private static final int MAX_XML_BYTES = 1_000_000;

    private SecureXmlDemo() {}

    static Document parseUntrustedXml(InputStream source)
            throws IOException, ParserConfigurationException, SAXException {

        // Bound bytes before building DOM; caller still owns InputStream.
        byte[] xml = source.readNBytes(MAX_XML_BYTES + 1);
        if (xml.length > MAX_XML_BYTES) {
            throw new IOException("XML body exceeds limit");
        }

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Do not use setExpandEntityReferences(false) as a substitute for blocking DTD.
        try (ByteArrayInputStream input = new ByteArrayInputStream(xml)) {
            return factory.newDocumentBuilder().parse(input);
        }
    }

    public static void main(String[] args) throws Exception {
        String allowed = "<order><id>27</id></order>";
        String withDtd =
                "<!DOCTYPE order [<!ENTITY label 'test'>]>"
                + "<order><id>&label;</id></order>";

        try (InputStream input = new ByteArrayInputStream(
                allowed.getBytes(StandardCharsets.UTF_8))) {

            Document document = parseUntrustedXml(input);
            System.out.println(
                document.getDocumentElement().getTagName()); // order
        }

        try (InputStream input = new ByteArrayInputStream(
                withDtd.getBytes(StandardCharsets.UTF_8))) {

            parseUntrustedXml(input);
            throw new AssertionError("DOCTYPE should have been rejected");
        } catch (SAXException rejected) {
            System.out.println("DOCTYPE rejected");
        }
    }
}
```

**Security significance of the example:**

- `newDefaultInstance()` uses the JDK-provided default JAXP implementation rather than letting provider lookup pick an arbitrary third-party parser. If an application intentionally uses another provider, verify compatibility and retest all settings.
- `disallow-doctype-decl` makes the parser throw when encountering `DOCTYPE`; the example tests with a harmless internal DTD.
- `FEATURE_SECURE_PROCESSING` enables appropriate processing limits per JAXP. Do not treat it as the **sole** layer of defense.
- `ACCESS_EXTERNAL_DTD = ""` and `ACCESS_EXTERNAL_SCHEMA = ""` block external resource access of those types.
- `setXIncludeAware(false)` prevents loading resources via XInclude.
- Bounding byte count stops oversized input; you should also cap XML depth/complexity or JAXP limits when accepting untrusted input.
- Configuration failures (`ParserConfigurationException`, `IllegalArgumentException` from a provider when setting attributes) **are not swallowed**. Never fall back to parsing with a weaker default factory when protections are missing.

The `InputStream` supplied by the **caller** remains owned by the caller; `main` uses `try-with-resources`. Blocking external entities **does not restrict a source URI/file the application itself chose to open before parsing**. Control XML sources at the call site as well, not only parser settings.

### 6.2. Why `setExpandEntityReferences(false)` Alone Is Not Enough

`factory.setExpandEntityReferences(false)` controls how entity references appear in the DOM. It **is not** a general contract to reject external DTDs, forbid network connections, or prevent all forms of XXE.

Prefer **forbidding `DOCTYPE`**. If business requirements strictly mandate DTDs, establish a dedicated policy for trusted DTD sources, an `EntityResolver`/catalog allowlist, external access restrictions, and entity expansion limits; never leave `file` or `http` open by default for all documents.

## 7. Protecting SAX, StAX, XSLT, and Schema Validation

Each XML tool has different triggers for loading external resources. Secure DOM settings **do not automatically apply** to a separate `TransformerFactory` or `XMLInputFactory` in the same application.

### 7.1. SAX: Reject `DOCTYPE` Before Creating the `XMLReader`

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

static void parseSax(InputStream untrusted)
        throws Exception {

    SAXParserFactory factory = SAXParserFactory.newDefaultInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

    XMLReader reader = factory.newSAXParser().getXMLReader();
    reader.setContentHandler(new DefaultHandler());
    reader.parse(new InputSource(untrusted));
}
```

This is a method fragment inside a class; **the caller is responsible for closing `untrusted`**. `newDefaultInstance()` selects the JDK's default parser. For other providers, add appropriate external entity/DTD restrictions and fail closed if unsupported.

### 7.2. StAX: Disable DTDs and External Entities

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

static void parseStax(InputStream untrusted) throws XMLStreamException {
    XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

    factory.setXMLResolver(
        (publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException("External XML resource rejected");
        }
    );

    XMLStreamReader reader = factory.createXMLStreamReader(untrusted);
    try {
        while (reader.hasNext()) {
            reader.next();
        }
    } finally {
        reader.close();
    }
}
```

In StAX, disabling `SUPPORT_DTD` may cause DTDs to be **ignored** rather than throwing an error merely because `DOCTYPE` is present. If policy requires **strictly rejecting every `DOCTYPE`**, test the parser and add appropriate checks instead of assuming StAX has the same semantics as DOM's `disallow-doctype-decl`.

`XMLStreamReader` has a `close()` method but **is not treated as a general `AutoCloseable` in this example**, so `finally` is used. Note that `reader.close()` does not guarantee closing the caller's underlying input stream; the caller must manage the `InputStream`.

### 7.3. XSLT: Do Not Trust External Stylesheets and `document()`

`TransformerFactory` can load stylesheets via `xsl:include`, `xsl:import`, or the `document()` function, independently of DTDs. When using fixed, application-owned stylesheets:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory = TransformerFactory.newDefaultInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
```

Only then compile the trusted stylesheet via `factory.newTransformer(...)`; **never accept user-supplied stylesheets and treat those two attributes as an XSLT execution sandbox**. When the XML input to the transform is untrusted, supply a `SAXSource` backed by an XXE-hardened `XMLReader` or an equivalent safe document ingestion mechanism.

### 7.4. `SchemaFactory` and `Validator`

XSDs can use `xs:import` and `xs:include` to load other resources. Configure both the **schema factory** and the validator per policy:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Build Schema using a trusted XSD chosen by the application.
// If Validator needs its own configuration, set external access and resolver
// on the Validator before validating.
```

If schemas require legitimate dependencies, use a **catalog or resolver allowlist** mapping identifiers to controlled resources rather than allowing any `https://...` URL. Allowing a **protocol** is not equivalent to allowing a safe list of **hosts/resources**.

### 7.5. Global Controls via JAXP Configuration

The JDK offers global configuration properties, such as `jdk.xml.dtd.support=deny` to reject DTDs across applicable parsers/processors. This is useful **defense in depth** at the runtime/JAXP config layer, but **does not** replace explicit security configuration on application-created parsers.

When multiple providers or XML wrapper libraries are present, check whether they **override the configured parser, reader, or resolver**. Turning on a “secure XML” flag in one place **does not protect** every other XML library in the application.

## 8. Untrusted Deserialization: The Risk Happens Before the Cast

`java.io.ObjectInputStream.readObject()` reconstructs an object graph from the **Java Serialization** format. This process can invoke serialization-contract hooks such as `readObject`, `readResolve`, constructors of non-`Serializable` superclasses, and logic inside related classes.

Consider an unsafe example:

```java
// DO NOT USE with bytes supplied by arbitrary clients or partners.
try (ObjectInputStream input =
        new ObjectInputStream(networkInputStream)) {

    UserMessage value = (UserMessage) input.readObject();
}
```

**Casting after `readObject()` does not protect object construction.** Before the cast executes, the runtime has already read class descriptors, processed data, and potentially instantiated numerous objects.

Risks include:

- Instantiating unexpected classes, potentially involving **gadget chains** on the classpath.
- Deeply nested or cyclic object references, large arrays, or long data strings exhausting memory/CPU.
- Logic triggered during deserialization causing side effects the application never authorized.
- Input producing an object graph of a different type than business code expects.
- Legacy protocols lacking versioning, validation, and object update boundaries.

> **Primary recommendation for new designs:** never use `ObjectInputStream` or `XMLDecoder` to receive untrusted content. Prefer plain data formats with an **explicit schema**, deserialize into known DTOs, and validate inputs. JSON/CBOR/Protocol Buffers still require size limits, depth limits, and avoiding arbitrary class instantiation via type names in payloads.

## 9. Replacing Native Java Deserialization with Schema-Defined Data

Suppose an application request only needs three fields:

```json
{
  "orderId": "O-27",
  "quantity": 2,
  "note": "gift"
}
```

Define a DTO with an explicit contract:

```java
record OrderInput(String orderId, int quantity, String note) {
    OrderInput {
        if (orderId == null || !orderId.matches("[A-Z]-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (note != null && note.length() > 200) {
            throw new IllegalArgumentException("Note too long");
        }
    }
}
```

Configure the JSON library to bind **strictly to the `OrderInput` DTO**, cap size/depth, reject unexpected types/data, and only then pass the object to business logic. Java SE **does not ship a general-purpose JSON binding API** equivalent to `ObjectInputStream`; pick a maintained library and version, and configure it per current documentation.

Principles:

1. **Schema/DTO allowlist:** callers must never supply a Java class name in the payload and force the runtime to instantiate that class.
2. **Never enable polymorphic default typing for untrusted input** unless strictly needed and backed by a tightly controlled type allowlist.
3. **Post-parse validation:** enums/ranges/lengths/required fields, authorization, and business consistency.
4. **Resource limits before and during parsing:** message size, object depth, collection element counts, timeouts.
5. **Do not trust a format name:** “JSON” is not automatically safe if auto-instantiation, reflection, or dangerous custom deserializers are enabled.

## 10. When Reading Java Serialization Is Unavoidable: `ObjectInputFilter`

In systems still tied to Java native serialization, `java.io.ObjectInputFilter` can constrain:

- Classes and array types allowed or rejected during deserialization.
- Object graph depth (`maxdepth`).
- Reference count (`maxrefs`).
- Array length (`maxarray`).
- Stream bytes read (`maxbytes`).

Under JEP 290 and JEP 415, there are both **per-stream filters** and **JVM-wide/context-specific filter factories**. This is **risk mitigation**, not proof that native deserialization from untrusted sources is completely safe.

### 10.1. Filter Patterns: Syntax and Policy

```text
maxdepth=8;maxrefs=64;maxbytes=16384;maxarray=256;com.example.dto.*;!*
```

Meaning:

- Limits depth, references, input bytes, and array length.
- Allows classes in package `com.example.dto` per the pattern.
- `!*` rejects other classes when evaluated by the filter.

**This is only a configuration illustration**—replace the package with the exact classes/types required by your protocol. A broad allowlist permitting every class “that looks like it belongs to the application” can still allow dangerous gadgets or inputs if those classes contain unsafe deserialization hooks.

**Specifically:** not every primitive, `String`, or nested value triggers the filter as a class check. Filters have scope and invocation timing limits documented in the Javadoc. Cap payload size **at the byte-ingestion layer** rather than letting a client send an unbounded stream and hoping the filter stops it.

### 10.2. Complete Program: Type Filtering for a Known Internal Format

The example below serializes an **internal** record itself, then reads it back with a filter. It **does not** recommend accepting arbitrary streams from the Internet.

```java
// File: FilteredObjectDemo.java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public final class FilteredObjectDemo {

    record Envelope(String id, long amount) implements Serializable {}

    private static final int MAX_BYTES = 16_384;

    static Envelope readInternalFormat(byte[] data)
            throws IOException, ClassNotFoundException {

        if (data == null || data.length > MAX_BYTES) {
            throw new IOException("Input size exceeds policy");
        }

        ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
            "maxdepth=6;maxrefs=40;maxbytes=16384;maxarray=256;"
            + "FilteredObjectDemo$Envelope;!*"
        );

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(data))) {

            // Must be configured BEFORE the first readObject() call.
            input.setObjectInputFilter(filter);

            Object value = input.readObject();
            if (!(value instanceof Envelope result)) {
                throw new InvalidObjectException("Unexpected root type");
            }
            if (result.id() == null || result.id().length() > 80
                    || result.amount() < 0) {
                throw new InvalidObjectException("Invalid envelope data");
            }

            return result;
        }
    }

    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(new Envelope("internal-27", 42));
        }

        Envelope restored = readInternalFormat(bytes.toByteArray());
        System.out.println(restored); // Envelope[id=internal-27, amount=42]
    }
}
```

**Limitations of the example:**

- Intended only for a **known internal format**, not a public endpoint accepting object streams.
- The pattern allows **strictly** the nested record `FilteredObjectDemo$Envelope` and rejects other classes checked by the filter. In a real protocol, cover the exact required classes and full schema.
- Checks `data.length` before constructing `ObjectInputStream`. For network data, cap bytes read from the socket/body **before allocating `byte[]`**.
- `ObjectInputFilter` does not automatically validate all `String` values, so length limits and field rules must be enforced in business logic.
- If a JVM-wide filter is already configured, **do not assume** calling `setObjectInputFilter` combines both filters. Behavior depends on the installed **filter factory**; inspect the overall policy.
- Even a syntactically sound filter **is not a sandbox** for executing hooks inside allowlisted classes. Never place dangerous classes on the allowlist.

### 10.3. JVM-Wide Filters and Filter Factories

You can configure a filter at **JVM startup**:

```text
-Djdk.serialFilter=maxdepth=8;maxrefs=64;maxarray=256;maxbytes=16384;!*
```

The line above is an **illustrative JVM argument**, not a complete shell command; when run in a shell, strings containing `;` must be quoted/escaped per shell rules. Pattern `!*` denies all classes that the filter checks, so **do not use it verbatim in systems that legitimately need to deserialize other classes**.

Governance points:

- `jdk.serialFilter` is read when filter configuration initializes; calling `System.setProperty("jdk.serialFilter", ...)` after serialization has already started **is not** a reliable way to change the global filter.
- `ObjectInputFilter.Config.setSerialFilter(...)` sets the global filter only when none is installed yet; do not invoke it ad hoc mid-request.
- `jdk.serialFilterFactory` / `setSerialFilterFactory(...)` (JEP 415) controls how filters are assigned or merged when creating an `ObjectInputStream` or setting a per-stream filter. Design it so per-stream filters **never unintentionally weaken JVM-wide constraints**.
- `ObjectInputFilter.Status.UNDECIDED` is not equivalent to `REJECTED`; for strict allowlist policies, account for filter outcomes and undecided classes properly. `ObjectInputFilter.rejectUndecidedClass(...)` is useful in appropriate contexts.
- Never enable native deserialization for Internet inputs merely because you added a filter pattern string.

## 11. `XMLDecoder` and Other Forms of “Deserialization”

`java.beans.XMLDecoder` uses XML describing beans/expressions to instantiate objects; despite its XML name, it **is not an ordinary XML data parser**. Never use `XMLDecoder` on untrusted data. Hardening an XML parser against XXE **does not** eliminate the object-instantiation or execution surface of `XMLDecoder`.

Similarly, data-binding libraries can allow metadata specifying classes/constructors or invoke **custom deserializers**. When an API accepts JSON/XML/YAML from users:

- Specify the target type in application code rather than accepting arbitrary class names from input.
- Control subclassing/polymorphism and extension points.
- Limit depth, array size, field count, and total bytes.
- Never feed parsed data directly into SQL statements, templates, paths, or shell commands without crossing the appropriate protective boundary.
- Enforce authorization after identifying the principal/tenant and target objects.

**Safe deserialization** is not just about format choice; what matters is **preventing input data from deciding which dangerous objects or capabilities get created**.

## 12. Defense in Depth and Common Mistakes

| Mistake or Misconception | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| “Blocking `../` is enough” | Misses absolute paths, Windows separators, encodings, links | Accept IDs/leaf names, enforce tight grammar, use handle-based ops |
| “`normalize()` is a sandbox” | Purely lexical; does not stop symlinks or races | Restrict OS permissions, verify real paths, use `SecureDirectoryStream` when required by threat model |
| “String `startsWith` protects the root” | String prefixes can match sibling directory names | Use `Path.startsWith(Path)`, while still guarding links/TOCTOU |
| “After `toRealPath()`, opening the file is always safe” | File can be swapped between check and open | Use directory-handle ops or storage boundaries attackers cannot alter |
| “Authenticating the user lets them download any file” | Authentication is not authorization | Check ownership/tenant/ACL per document |
| “Default XML parsers always block XXE” | Depends on JAXP/provider config and usage | Disallow `DOCTYPE`, disable external DTD/schema, limit parsing, fail closed |
| “`setExpandEntityReferences(false)` stops XXE” | Only controls entity reference representation in DOM | Block DTD/external access directly on the factory |
| “If DOM is safe, XSLT/Validator are safe too” | Other factories have separate resource-loading paths | Configure `TransformerFactory`/`SchemaFactory`/`XMLInputFactory` explicitly |
| “Blocking HTTP in XML is enough” | `file`, `jar`, or other resolvers may still work | Use empty string for external access; strict resource allowlist when mandatory |
| “Just parse XML and catch Exceptions” | Parser may already have read external resources before throwing | Configure before parsing and cap oversized input |
| “Casting after `readObject()` blocks strange classes” | Hooks may already have run during deserialization | Avoid native deserialization; when unavoidable, filter before reading |
| “`ObjectInputFilter` makes Internet deserialization safe” | Filters have blind spots and allowlisted classes can still have side effects | Avoid Java native serialized input; use DTOs/schemas and cap ingestion bytes |
| “Allowlisting an arbitrary package pattern is safe” | May permit classes with dangerous hooks | Minimal per-protocol allowlist, inspect full class graph |
| “With a global `serialFilter`, per-stream filters always add onto it” | Built-in filter factory may **replace** depending on context | Read Javadoc and design intentional factory composition |
| “Filtering serialization replaces `SecurityManager`” | Different threat models; `SecurityManager` is no longer a sandbox | Use OS isolation, least privilege, and input controls |

## 13. How to Test Defenses Without Sensitive Data

Use an isolated test environment with dummy files and XML. There is no need to access real secrets or internal hosts.

### 13.1. Path Traversal Tests

With a test root containing only dummy data, test:

- Valid name: `report-27.txt`.
- Parent path: `../example.txt`.
- Paths with separators: `subfolder/data.txt`, `subfolder\data.txt`.
- Absolute/drive paths: `/tmp/example.txt`, `C:\test\example.txt` (OS-dependent).
- Post-URL-decoding paths: test at the **exact decoding layer used by the framework**.
- A final symbolic link pointing to a dummy file outside the root.
- Swapping/renaming a directory between check and open, if your harness supports controlled concurrency tests.
- On providers lacking `SecureDirectoryStream`, verify the API **rejects** instead of silently downgrading.

Expected outcome: violating inputs never trigger out-of-scope operations; errors return without leaking server paths or stack traces to clients. Legitimate access tests must still pass on supported providers.

### 13.2. XXE Tests

With configured DOM/SAX parsers, test:

- Valid XML without `DOCTYPE` → parses successfully.
- XML with a **harmless internal** `DOCTYPE`/entity → **rejected** when policy forbids all DTDs.
- Oversized XML → rejected before building DOM.
- Schemas/XSLTs with non-allowlisted external dependencies → parser/transformer never fetches those resources.
- Intentionally switching to another JAXP provider in tests: if mandatory security features/attributes are missing, factory setup must fail closed.

No real file-exfiltration payloads or internal URLs are needed to prove `DOCTYPE` rejection.

### 13.3. Deserialization Tests

In a controlled internal protocol:

- Valid schema and small byte stream → reads and validates cleanly.
- Deep graph, too many references, or oversized array → rejected by filter.
- Class outside allowlist → rejected by filter.
- Wrong root object type → rejected by post-parse type check (not relied upon as primary defense).
- Fields violating rules (`null`, overlong strings, negative numbers) → rejected by business validation.
- Both JVM-wide and per-stream filters work together under the intended **policy composition**, never weakening the global filter.
- Oversized input is rejected **before** buffering into memory or creating `ObjectInputStream`.

If a system currently depends on Java serialization, evaluate a plan to **eliminate native serialized data from untrusted boundaries**, rather than widening allowlists to make tests pass.

## 14. Java 27 Security Checklist

1. **Identify trust boundaries:** where do paths, XML, and serialized bytes originate, and who controls them?
2. **Minimize data authority:** clients send resource IDs or leaf names, never arbitrary filesystem paths.
3. **Check access control:** read/write permissions per user and tenant, separate from path validation.
4. **Use `Path` carefully:** avoid arbitrary string concatenation; treat `normalize`, `startsWith`, and `toRealPath` as distinct check layers.
5. **Control symlinks and TOCTOU:** use `SecureDirectoryStream`/OS-backed capabilities where needed; if unsupported, fail closed or change storage architecture.
6. **Never treat uploaded filenames as internal storage names:** generate internal IDs, restrict write destinations and filesystem permissions.
7. **Lock down JAXP before parsing:** disallow `DOCTYPE` when unneeded; enable `FEATURE_SECURE_PROCESSING`; set external access to empty.
8. **Configure every XML site:** DOM, SAX, StAX, XSLT, XSD/`Validator`, and wrapper libraries.
9. **Bound XML resource consumption:** byte size, depth/complexity, time/cost per threat model; fail closed if settings are unsupported.
10. **Avoid Java `ObjectInputStream` at Internet boundaries:** use schema-driven DTOs with input limits.
11. **If native serialization is unavoidable:** minimal `ObjectInputFilter`, byte/depth/ref/array limits, controlled filter factory, and field validation.
12. **Never use `XMLDecoder` on untrusted XML:** it is an object-creation surface distinct from ordinary data parsing.
13. **Do not rely on `SecurityManager`:** design least privilege, OS/container sandboxing, and network egress policies.
14. **Close resources:** directory streams, channels, input streams, and XML readers must have clear lifecycles.
15. **Test boundary cases:** link swaps, path encodings, providers missing features, DTDs, and oversized arrays/graphs.
16. **Monitor operations:** log rejection reasons with redaction; never leak secrets, sensitive paths, or full payload contents.

## Official References and Defensive Guides

- [`Path` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html) — `resolve`, `normalize`, `startsWith`, and `toRealPath`.
- [`Files` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — opening files, reading contents, directory streams, and symbolic link handling.
- [`SecureDirectoryStream` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SecureDirectoryStream.html) — directory-handle-relative operations, `newByteChannel`, and `NOFOLLOW_LINKS`.
- [`DocumentBuilderFactory` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — DOM parser configuration and `setFeature`/`setAttribute`.
- [`XMLConstants` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html) — `FEATURE_SECURE_PROCESSING` and external access restrictions.
- [`XMLInputFactory` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — disabling DTD and external entity resolution in StAX.
- [`TransformerFactory` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html) — controlling XSLT external stylesheets and DTDs.
- [`SchemaFactory` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) — restricting DTD/schema access during XML validation.
- [`ObjectInputFilter` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.html) — class filtering, resource limits, and filter composition.
- [`ObjectInputFilter.Config` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html) — per-stream/JVM-wide filters, pattern syntax, and filter factories.
- [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — XXE defenses for JAXP and wrapper libraries.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — threat model for untrusted paths.
- [OWASP Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html) — avoiding untrusted deserialization and defense in depth.
- [Oracle JAXP Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html) — DTD configuration, JAXP limits, external access, and catalogs (guidance still applies).
- [JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290) — serial filters.
- [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415) — context-specific filter factories.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — confirms `SecurityManager` is no longer a sandbox mechanism in current Java.
