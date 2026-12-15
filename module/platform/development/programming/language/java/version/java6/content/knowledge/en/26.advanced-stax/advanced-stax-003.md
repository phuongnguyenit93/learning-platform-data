# XMLResolver and External Resource Policy in Advanced StAX

In StAX, an XML document can contain references to **DTDs or entities declared in external resources**. If the parser automatically opens `file:`, `http:`, `https:`, or other URIs supplied by the XML document, the application can suffer **XXE (XML External Entity), SSRF, unintended file reads, data exfiltration, or excessive resource consumption**. Therefore, the issue is not merely "whether the XML can be parsed," but **who has authority to decide which external sources may be accessed**.

`javax.xml.stream.XMLResolver` is StAX's interface for **custom external-resource resolution**. You register a resolver on `XMLInputFactory` via `setXMLResolver(XMLResolver)`; when the parser needs to resolve an external resource and the corresponding feature is enabled, it can call the resolver instead of fetching the XML-supplied URI directly.

Two policies suit modern systems:

- **Deny-by-default:** if the application does not need DTDs/external entities, disable those features, set `XMLConstants.ACCESS_EXTERNAL_DTD=""`, and provide no fallback path to open resources.
- **Allow only approved resources (explicit allowlist):** if the application genuinely requires a fixed DTD/entity, a custom `XMLResolver` or **XML Catalog** maps external identifiers to local content/files managed by the application. Any identifier not on the allowlist must **throw an error**, never silently return `null` to let the parser fall back to default resolution.

**Most critical security point:** if `XMLResolver.resolveEntity(...)` returns `null`, StAX is permitted to use the **default resolution mechanism**. Conversely, if the resolver returns **a non-null resource**, the `ACCESS_EXTERNAL_DTD` restriction **does not control resource-opening actions performed by the resolver itself**. A resolver that calls `URL.openStream()` on a user-supplied URI remains dangerous even when the factory has `ACCESS_EXTERNAL_DTD=""`.

This article belongs to **Advanced StAX** and uses only APIs **still applicable in Java 17+ and current Java SE**: `XMLResolver`, `XMLInputFactory`, `XMLStreamReader`, `XMLStreamException`, `XMLConstants.ACCESS_EXTERNAL_DTD`, and `javax.xml.catalog`. Two **standalone Java 17+** demonstration programs compiled with `javac --release 17` and ran on **JDK 24**, totaling **9 PASS checks**. The examples use no database, make no network connections, and do not depend on any live Internet URI.

## 1. Learning Objectives

By the end of this article, you will:

1. Know that `XMLResolver` is invoked to resolve external references in StAX when the parser needs them and DTD/entity processing is enabled.
2. Understand all four parameters—`publicID`, `systemID`, `baseURI`, `namespace`—and the valid return types from `resolveEntity`.
3. Distinguish **returning `null`** from **returning a resource** and **throwing `XMLStreamException`**.
4. Configure the default **no external access** policy using `XMLInputFactory.SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and `ACCESS_EXTERNAL_DTD`.
5. Build an **exact-identifier allowlist** resolver returning an immutable local `InputStream` without making network calls based on input.
6. Know when to use `CatalogResolver` from the Java XML Catalog API with `CatalogFeatures.Feature.RESOLVE="strict"`.
7. Understand why a resolver can partially *bypass* external-access controls if its implementation opens URIs carelessly.
8. Analyze relative URIs, `baseURI`, percent encoding, path traversal, redirects, and host/path allowlists.
9. Control resources: input bytes, entity expansion, nesting, memory, timeouts, stream lifecycle, and parser providers.
10. Write negative tests against XXE/SSRF verifying that unapproved URIs are rejected rather than accessed.
11. Know the limitation of `SUPPORT_DTD=false`: disabling DTD processing **does not guarantee** an error is thrown whenever a `DOCTYPE` appears.
12. Distinguish StAX's `XMLResolver` from SAX/DOM's `EntityResolver`, XSLT's `URIResolver`, and XSD validation's `LSResourceResolver`.

## 2. Where Do DTDs and External Entities Come From?

An XML document may declare an external DTD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE doc SYSTEM "https://schemas.example.invalid/approved.dtd">
<doc>&company;</doc>
```

In this example, `SYSTEM "https://schemas.example.invalid/approved.dtd"` is the **system identifier**. If the parser reads the DTD, the DTD can define an entity such as:

```text
<!ENTITY company "Approved-Co">
```

When entities are processed, `&company;` can expand to the text `Approved-Co` inside `<doc>`. The DTD is not in the original XML document, so the parser needs a mechanism to fetch it.

Another example uses an external general entity declared in the **internal subset**:

```xml
<!DOCTYPE doc [
  <!ENTITY external SYSTEM "https://example.invalid/private.txt">
]>
<doc>&external;</doc>
```

If the parser opens uncontrolled URIs automatically, untrusted XML can trigger unintended resource access. This is one of the forms of XXE/SSRF risk.

**DTD/entity processing is a separate capability, unnecessary for most XML applications.** If data consists only of regular elements, attributes, text, CDATA, and namespaces, the safer solution is usually to **disable DTD and external entity resolution**, rather than building a complex resolver just to handle basic XML.

### 2.1. Uncontrolled vs. Controlled Processing Flow

```text
Risk-prone model:

XML upload
  -> StAX parser
  -> DTD/entity systemId supplied by XML
  -> parser or custom resolver opens URL/file itself
  -> external data enters the parsing process

Proactively controlled model:

XML upload
  -> XMLInputFactory configured to block default access
  -> external resource needed?
       | no -> parse XML without external DTD/entities
       | yes
       v
    XMLResolver / CatalogResolver
       | allowlisted exact identifier -> approved TRUSTED InputStream/file
       | any other identifier -> THROW / REJECT
  -> parser processes within size/depth/entity limits
```

URIs ending in `example.invalid` are **mock identifier values** for testing. They are not real DTD addresses and require no Internet connection.

## 3. The XMLResolver Interface

Signature of `javax.xml.stream.XMLResolver` in Java SE:

```java
public interface XMLResolver {
    Object resolveEntity(
            String publicID,
            String systemID,
            String baseURI,
            String namespace) throws XMLStreamException;
}
```

This is an **API explanation signature**, not a standalone source file. `XMLResolver` is a **functional interface in practice** with a single abstract method, so it can be implemented as a lambda.

| Parameter | Meaning | What Not to Assume |
| --- | --- | --- |
| `publicID` | Public identifier of the external entity; may be `null`. | Neither a safe URL nor verified information. |
| `systemID` | System identifier of the external entity; may be a relative or absolute URI depending on context. | Must not be opened directly as a user-supplied URL. |
| `baseURI` | Base URI used to resolve relative system identifiers when provided. | Not always non-null; does not grant permission to open arbitrary files under the base. |
| `namespace` | Namespace related to the resource per the API/processor. | Not a host whitelist; not guaranteed to be populated. |
| `Object` return value | Resource for the parser to read, or `null`. | Not every arbitrary Java `Object` is supported. |

Per the Java SE 17 API, the resolver can return one of three specified resource types:

- `java.io.InputStream`.
- `javax.xml.stream.XMLStreamReader`.
- `javax.xml.stream.XMLEventReader`.

The method may throw `XMLStreamException` to report that resolution is impossible or forbidden.

### 3.1. Three Different Outcomes

| What Does the Resolver Return? | Interpretation | When Appropriate? |
| --- | --- | --- |
| `new ByteArrayInputStream(approvedBytes)` | Parser receives content chosen by the application. | The URI is an exact match on the allowlist; bytes/resource are supplied from trusted application data. |
| Valid `XMLStreamReader` / `XMLEventReader` | Parser receives an XML event source. | Specialized cases per the provider's contract. |
| `null` | Parser **may proceed with default resolution**; does not mean rejection. | Only when you intentionally accept fallback and have an independent protective policy. |
| `throw new XMLStreamException(...)` | Provides no resource and signals an error. | **Fail-closed** behavior for unapproved identifiers. |

**Contraindication:** writing a resolver that returns `null` for every unlisted URI and concluding "it has been denied." Doing so hands the decision back to the default parser/catalog; external access may still occur depending on runtime configuration.

### 3.2. Registering the Resolver on the Factory

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External resources are disabled");
});
```

This is a code fragment inside a method importing `javax.xml.stream.*`. `setXMLResolver` is the direct API, equivalent to setting the `XMLInputFactory.RESOLVER` property via `setProperty` when supported properly by the implementation.

Any `XMLStreamReader`/`XMLEventReader` created **after** the factory is configured receives that resolver. Do not mutate factory settings while multiple threads are concurrently creating readers without a clear synchronization/ownership strategy.

## 4. Default Policy: Disallow External Access

A StAX factory used for XML that does not need DTDs can be configured as:

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External reference denied");
});
```

**Each property plays a distinct role:**

| Setting | Policy |
| --- | --- |
| `SUPPORT_DTD=false` | Disables DTD processing as requested by the application. |
| `IS_SUPPORTING_EXTERNAL_ENTITIES=false` | Disables resolving external parsed entities. |
| `ACCESS_EXTERNAL_DTD=""` | Blocks external protocols that the parser **itself** opens for DTDs/external entities. |
| Always-throw resolver | If the parser calls the resolver on an external reference, the callback rejects it rather than returning a resource or `null`. |

Configure the factory before creating parsers. `setProperty` can throw `IllegalArgumentException` if the parser/provider does not support a property or value; **never catch and silently ignore security configuration errors**. When using a non-JDK provider, test the actual effectiveness of each setting.

### 4.1. Disabling DTDs Differs from Rejecting a Document Containing DOCTYPE

`SUPPORT_DTD=false` asks the processor not to process DTDs, but **does not guarantee every implementation will reject an entire document merely because `<!DOCTYPE ...>` is present**. Some parsers skip the DTD and continue processing the rest of the document.

If application policy is **no `DOCTYPE` allowed at all**, you need an explicit, verified control:

- Check for the `DTD` event on the parser in use when appropriate, and reject before continuing.
- Or use a verified JDK DTD *deny* configuration supported by your version/processor.
- Do not rely on a substring search for `"<!DOCTYPE"` on raw XML as a complete XML parser/security control: encoding, whitespace, entities, and other lexical cases can bypass superficial checks.
- Either way, keep `ACCESS_EXTERNAL_DTD=""` and prevent uncontrolled resolver fallbacks.

**Example code in Section 7:** `configured(false, false)` demonstrates the parser not processing DTDs and denying resolver requests; this test **does not claim to reject every `DOCTYPE` automatically**. Negative test branches allow the parser to encounter the DTD in order to verify the resolver rejects the request.

### 4.2. StAX Does Not Use FSP Like DOM/SAX

`XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) applies to other JAXP factories such as DOM/SAX/Transformer in their own ways. Per the **JAXP Security Guide**, StAX **does not support FSP** like those factories; therefore, do not call:

```java
// Not a portable FSP configuration for XMLInputFactory:
factory.setProperty(XMLConstants.FEATURE_SECURE_PROCESSING, true);
```

Use StAX properties, external access restrictions, JDK XML processing limits, and appropriate application-level policies instead. Disabling DTDs/external entities does not replace limits on large inputs.

## 5. ACCESS_EXTERNAL_DTD: What Scope Does It Restrict?

`XMLConstants.ACCESS_EXTERNAL_DTD` is an **External Access Property (EAP)**. Values can be:

- `""`: no protocols allowed.
- `"file"`: parser may open file resources per EAP policy.
- `"https"`: parser may open HTTPS resources per EAP policy.
- `"file,https"`: allows both schemes.
- `"all"`: does not restrict protocols via EAP; **do not use for untrusted XML**.

The value is a **list of protocols/schemes**, **not a list of specific approved hostnames, paths, or resources**. Setting `"https"` **does not restrict** the parser to calling only one safe host; if the resolver/parser can make HTTP requests to any HTTPS address, SSRF risk remains.

Therefore, the most conservative configuration for most applications is:

```java
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
```

### 5.1. A Crucial Exception: Application-Written Resolvers

Oracle documentation confirms that EAP **does not apply** to external references already resolved by a custom resolver returning a **non-null source**. This is useful for local catalogs, but it is also a dangerous trap:

```java
// Anti-pattern: DO NOT USE with untrusted XML.
// A resolver that opens a URL sent by XML.
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    return java.net.URI.create(systemId).toURL().openStream();
});
```

The snippet above is **security-broken code** illustrating the cause of the risk, not an example to run. It also lacks handling for relative/null URIs, redirects, timeouts, and lifecycle. EAP `""` **does not block** calling `openStream()` inside Java application code.

**Right policy:** the resolver returns only **application-controlled** resources; never let a URI from XML determine the network/file path opened by a resource-loading function. If controlled fetching is truly necessary, build a dedicated resource-fetch layer with URI canonicalization, strict allowlists, DNS/IP validation, redirect policy, timeouts, and size limits, rather than fetching directly inside `XMLResolver` from untrusted input.

## 6. Designing an Allowlist XMLResolver

The safest resolver when only a few fixed DTDs/entities are needed can do the following:

1. Receive `publicID`, `systemID`, `baseURI`, and `namespace`.
2. Accept only configured **exact identifiers**, along with `publicID` conditions if needed.
3. Never derive the source directly from `systemID`/`baseURI`.
4. Return **application-packaged/controlled bytes** or an approved local file.
5. For every other identifier, **throw `XMLStreamException`**—never return `null` to let the parser fall back.
6. Add size and entity-expansion limits in the parser, even for approved DTDs.

Conceptual snippet:

```java
private static final String APPROVED =
        "https://schemas.example.invalid/approved.dtd";
private static final byte[] APPROVED_BYTES =
        "<!ENTITY company \"Approved-Co\">"
                .getBytes(StandardCharsets.UTF_8);

// Inside XMLInputFactory.setXMLResolver(...)
(publicId, systemId, baseUri, namespace) -> {
    if (publicId == null && APPROVED.equals(systemId)) {
        return new ByteArrayInputStream(APPROVED_BYTES);
    }
    throw new XMLStreamException("External resource not allowed");
}
```

This is a **design snippet**, not a standalone source file. `APPROVED_BYTES` is a fixed DTD; the URI ending in `example.invalid` is only a **mock identifier**. No network is required: it merely opens a `ByteArrayInputStream` over known content.

### 6.1. Why Not Use startsWith to Validate Addresses?

Avoid:

```java
// Wrong: host/path are not checked precisely.
if (systemId.startsWith("https://trusted.example")) {
    // Allow opening URL...
}
```

Addresses such as `https://trusted.example.evil.invalid/...` or `https://trusted.example@other.invalid/...` render prefix matching unsafe. URI encoding, Unicode hostnames, redirects, path normalization, and relative paths introduce further bypasses.

**In the runnable example**, `APPROVED.equals(systemId)` accepts only **a single defined absolute identifier** and **does not support relative identifiers**. This is intentional: every relative ID is rejected rather than guessed from a potentially untrusted `baseURI`.

### 6.2. When Relative systemId and baseURI Are Needed

If business logic genuinely requires relative references such as `"schemas/book.dtd"`:

```text
systemID = "schemas/book.dtd"
baseURI  = "https://schemas.example.invalid/v1/"
effective URI = "https://schemas.example.invalid/v1/schemas/book.dtd"
```

A component granted **resolution authority** can use `java.net.URI` to resolve:

```java
URI base = URI.create(baseURI);
URI resolved = base.resolve(systemID).normalize();
```

Yet this is only the **URI calculation step**, not a security control by itself. Before opening any source, you must:

- Verify that `baseURI` was genuinely issued by a trusted part of the application or approved by policy.
- Validate `scheme`, `host`, `port`, `userInfo`, `fragment`, normalized path, and encoding against consistent rules.
- Reject `file:`, `jar:`, `http:`, or unusual schemes if policy only permits internal resources.
- Prevent path traversal via `..`, encoded separators, and symbolic links when mapping to a filesystem.
- If a separate layer performs HTTP fetches, verify the final DNS/IP and **every redirect**, blocking loopback/metadata/private endpoints per the threat model.
- Never turn `URI.resolve` into `URL.openStream` on user-controlled URIs without all of the above checks.

For most XML imports, **strict mapping to embedded resources** carries less risk and is easier to test than network fetching.

## 7. Program 1: Strict Resolver with In-Memory DTD Only

This is a complete, runnable Java 17+ program requiring **no config files, no database, and no Internet connection**. It tests:

- XML without DTDs is read with a factory that has DTD/external entities disabled.
- A DTD with an **allowlisted `systemId`** is returned from `ByteArrayInputStream`, and the entity is expanded into text.
- A non-allowlisted DTD is rejected with `XMLStreamException`.
- In another negative test, the resolver always denies even when the parser is configured to process DTDs.
- Counters verify the resolver is actually called the expected number of times.

**Full file:** `XmlResolverPolicyDemo.java`.

### 7.1. Source Code

```java
import java.io.ByteArrayInputStream;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class XmlResolverPolicyDemo {
    private static final String APPROVED =
            "https://schemas.example.invalid/approved.dtd";
    private static final String DTD =
            "<!ENTITY company \"Approved-Co\">";
    private static final AtomicInteger allowed = new AtomicInteger();
    private static final AtomicInteger denied = new AtomicInteger();

    private static XMLInputFactory configured(boolean allowApproved,
                                              boolean needsDtd) {
        XMLInputFactory f = XMLInputFactory.newDefaultFactory();
        f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        f.setProperty(XMLInputFactory.SUPPORT_DTD, needsDtd);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, needsDtd);
        f.setProperty(XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES, true);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            if (allowApproved && publicId == null
                    && APPROVED.equals(systemId)) {
                allowed.incrementAndGet();
                return new ByteArrayInputStream(
                        DTD.getBytes(StandardCharsets.UTF_8));
            }
            denied.incrementAndGet();
            throw new XMLStreamException("External resource not allowed");
        });
        return f;
    }

    private static String readText(XMLInputFactory f, String xml)
            throws XMLStreamException {
        XMLStreamReader reader =
                f.createXMLStreamReader(new StringReader(xml));
        try {
            while (reader.hasNext()) {
                if (reader.next() == XMLStreamConstants.START_ELEMENT
                        && reader.getLocalName().equals("doc")) {
                    return reader.getElementText();
                }
            }
            throw new XMLStreamException("Missing doc root");
        } finally {
            reader.close();
        }
    }

    private static void check(String name, boolean value) {
        if (!value) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        check("normalXml",
                "Xin chào 😀".equals(readText(
                        configured(false, false), "<doc>Xin chào 😀</doc>")));

        String safe = "<!DOCTYPE doc SYSTEM '" + APPROVED +
                "'><doc>Chào 😀 &company;</doc>";
        String output = readText(configured(true, true), safe);
        check("approvedLocalDtd", "Chào 😀 Approved-Co".equals(output));
        check("approvedResolverCalls", allowed.get() == 1);

        String unknown = "<!DOCTYPE doc SYSTEM "
                + "'https://schemas.example.invalid/unlisted.dtd'>"
                + "<doc>blocked</doc>";
        try {
            readText(configured(true, true), unknown);
            throw new AssertionError("Unknown URI should have been blocked");
        } catch (XMLStreamException expected) {
            check("unlistedRejected",
                    expected.toString().contains("External resource not allowed"));
        }
        check("deniedResolverCalls", denied.get() == 1);

        try {
            readText(configured(false, true), safe);
            throw new AssertionError("Deny-all resolver should block DTD");
        } catch (XMLStreamException expected) {
            check("denyAllRejected",
                    expected.toString().contains("External resource not allowed"));
        }
        check("denyAllResolverCalls", denied.get() == 2);
    }
}
```

### 7.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 XmlResolverPolicyDemo.java
java XmlResolverPolicyDemo
```

`XMLInputFactory.newDefaultFactory()` has existed since Java 9 and still works on Java 17+, helping the demo select the default JDK StAX provider instead of accidentally picking a third-party provider on the classpath. In real products, `newFactory()` may pick an implementation via JAXP provider discovery; verify settings on the real provider.

### 7.3. Exact Stdout Verified on JDK 24

```text
normalXml=PASS
approvedLocalDtd=PASS
approvedResolverCalls=PASS
unlistedRejected=PASS
deniedResolverCalls=PASS
denyAllRejected=PASS
denyAllResolverCalls=PASS
```

**7/7 checks PASS.** There are no HTTP calls or file network fetches in the program. The `example.invalid` URIs are merely identifiers and are never used to open network connections.

### 7.4. Explaining Each Output

**`normalXml=PASS`:** the factory sets `needsDtd=false`, so it does not process DTDs or resolve external parsed entities for plain `<doc>Xin chào 😀</doc>`. Reading ordinary XML text does not trigger a resolver callback.

**`approvedLocalDtd=PASS`:** in this test **only**, `needsDtd=true` so the parser can use the DTD. The resolver receives the exact identifier `APPROVED` and returns a `ByteArrayInputStream` from the hardcoded `DTD`. The resulting text is `Chào 😀 Approved-Co`, proving the `company` entity was replaced properly and Unicode from the main document was preserved.

**`approvedResolverCalls=PASS`:** the allowlist callback was invoked **exactly once** in the tested JDK 24 environment. Do not infer that every parser/version must invoke the exact same number of callbacks for every document, complex DTD, or nested entity.

**`unlistedRejected=PASS`:** a URI different from `APPROVED` causes the resolver to throw `XMLStreamException` rather than **returning `null` to trigger a fallback**. The test does not need to access a real URL.

**`deniedResolverCalls=PASS`:** the `denied` counter incremented once for the unknown URI.

**`denyAllRejected=PASS`:** the test intentionally enables DTD processing with `needsDtd=true` while setting `allowApproved=false` to ensure the callback rejects even the `APPROVED` URI. This is a negative test to observe the resolver, **not** a recommended default configuration for XML that does not need DTDs.

**`denyAllResolverCalls=PASS`:** the counter shows one more denied request.

### 7.5. Limitations of the Example

- The permitted DTD defines only an ASCII entity `Approved-Co`. The main XML text has Vietnamese characters and emoji, but this article **is not an exhaustive test of all DTD encoding edge cases**.
- There is no network to test real SSRF; the example's safety comes from **logic that never opens URIs**, not from a network monitoring tool demonstrated here. Production should add network egress policies and tests verifying blocked access.
- `XMLInputFactory.newDefaultFactory()` makes the test deterministic on the JDK; other providers may differ in callback/event-handling details.
- `AtomicInteger` is used only for counting in the test; it does not make sharing an arbitrary `XMLInputFactory` across multiple threads safe.
- The program reads only a text-only element with `getElementText()`. If XML has nested elements, use a scoped StAX event loop instead of `getElementText`.

## 8. XML Catalog: Managing Multiple DTDs/Entities

If a system needs to manage many fixed DTDs/XSDs/resources, instead of manually writing dozens of `if (...)` branches, you can use the **XML Catalog API** in the `javax.xml.catalog` package (still supported on Java 17+).

`CatalogResolver` implements:

- `javax.xml.stream.XMLResolver` for StAX.
- `org.xml.sax.EntityResolver` for SAX/DOM.
- `javax.xml.transform.URIResolver` for transformations.
- `org.w3c.dom.ls.LSResourceResolver` for schema validation.

Thus one catalog can **map external identifiers to internal resources** across multiple APIs; however, the specific policy of each parser/validator must still be configured independently.

### 8.1. Example Catalog XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
  <system
      systemId="https://schemas.example.invalid/approved.dtd"
      uri="approved.dtd"/>
</catalog>
```

This catalog file says: when encountering the exact `systemId` of the approved DTD, use the file `approved.dtd` **relative to the catalog's location**. In production, the catalog and DTDs must be provisioned from a **trusted installation source**, never from an upload directory or path modifiable by an attacker.

Other mapping forms in OASIS XML Catalog include `public`, `uri`, `rewriteSystem`, `systemSuffix`, and catalog chaining. Broad mappings using suffixes or rewrites can cause surprises if the goal is to allow only a single absolute URI: prefer **exact `system` mappings** for sensitive resources.

### 8.2. Strict Is an Important Choice

`CatalogFeatures.Feature.RESOLVE` accepts values such as:

| Value | When No Mapping Is Found | Security Impact |
| --- | --- | --- |
| `"strict"` | Throws `CatalogException`/rejects per the Catalog API. | Appropriate when every external resource must be in the catalog. |
| `"continue"` | Allows the parser to continue resolving via another mechanism. | Can open unintended fallback paths if other controls are weak. |
| `"ignore"` | Ignores the external resource when unmapped. | Not equivalent to full document validation; may cause parsing to miss entities/DTDs. |

Policy should **fail closed** when a required resource is unmapped; use `"strict"` and still keep `ACCESS_EXTERNAL_DTD=""` to stop the parser from fetching URIs not resolved by the resolver.

**Specifically:** Catalog is a resolver. When it returns an approved local file, `ACCESS_EXTERNAL_DTD=""` **does not automatically block** supplying that resource, because it came from the resolver rather than the parser's default access. Hence you must control the contents of the catalog and internal files.

## 9. Program 2: Strict CatalogResolver with a Temporary Local DTD

The following complete program creates **a temporary directory**, writes a local DTD and catalog, registers `CatalogResolver` with StAX, reads XML, and confirms an unknown ID is rejected. Finally, it **deletes the temporary files it created**.

No JDBC driver and no network connection required. The URI in the XML is used only as a **system identifier**. The local DTD file is a resource **the program itself** created in its private temp directory.

**File:** `CatalogPolicyDemo.java`.

### 9.1. Source Code

```java
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class CatalogPolicyDemo {
    private static final String APPROVED =
            "https://schemas.example.invalid/approved.dtd";

    private static String read(XMLInputFactory factory, String xml)
            throws XMLStreamException {
        XMLStreamReader reader =
                factory.createXMLStreamReader(new StringReader(xml));
        try {
            while (reader.hasNext()) {
                if (reader.next() == XMLStreamConstants.START_ELEMENT
                        && reader.getLocalName().equals("doc")) {
                    return reader.getElementText();
                }
            }
            throw new XMLStreamException("No root");
        } finally {
            reader.close();
        }
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("stax-catalog-demo-");
        Path catalogFile = directory.resolve("catalog.xml");
        Path dtdFile = directory.resolve("approved.dtd");
        try {
            Files.writeString(dtdFile, "<!ENTITY source \"FromCatalog\">",
                    StandardCharsets.UTF_8);
            Files.writeString(catalogFile,
                    "<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
                    + "<catalog xmlns=\"urn:oasis:names:tc:entity:xmlns:xml:catalog\">"
                    + "<system systemId=\"" + APPROVED + "\" uri=\"approved.dtd\"/>"
                    + "</catalog>",
                    StandardCharsets.UTF_8);

            CatalogFeatures features = CatalogFeatures.builder()
                    .with(CatalogFeatures.Feature.RESOLVE, "strict").build();
            CatalogResolver resolver = CatalogManager.catalogResolver(
                    features, catalogFile.toUri());
            XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
            factory.setProperty(XMLInputFactory.SUPPORT_DTD, true);
            factory.setProperty(
                    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, true);
            factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setXMLResolver(resolver);

            String approvedXml =
                    "<!DOCTYPE doc SYSTEM '" + APPROVED + "'>"
                    + "<doc>Chào &source;</doc>";
            if (!"Chào FromCatalog".equals(read(factory, approvedXml))) {
                throw new AssertionError(
                        "Catalog did not resolve approved DTD");
            }
            System.out.println("catalogApproved=PASS");

            String unknownXml =
                    "<!DOCTYPE doc SYSTEM "
                    + "'https://schemas.example.invalid/unlisted.dtd'>"
                    + "<doc>blocked</doc>";
            try {
                read(factory, unknownXml);
                throw new AssertionError(
                        "Unknown catalog reference accepted");
            } catch (XMLStreamException | RuntimeException expected) {
                System.out.println("catalogUnlisted=REJECTED");
            }
        } finally {
            Files.deleteIfExists(catalogFile);
            Files.deleteIfExists(dtdFile);
            Files.deleteIfExists(directory);
        }
    }
}
```

### 9.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 CatalogPolicyDemo.java
java CatalogPolicyDemo
```

**Stdout verified on JDK 24:**

```text
catalogApproved=PASS
catalogUnlisted=REJECTED
```

Both checks passed. `catalogApproved` means the approved identifier mapped to the temporary local DTD; `catalogUnlisted` means an out-of-catalog URI was rejected under strict mode.

### 9.3. Details to Understand

- `CatalogFeatures.builder().with(Feature.RESOLVE,"strict")` selects **fail-closed lookup**.
- `CatalogManager.catalogResolver(features,catalogFile.toUri())` creates a resolver from an **absolute URI** pointing to the catalog file.
- `catalogFile` and `approved.dtd` sit in the same temp directory; the catalog uses `uri="approved.dtd"` relative to the application-managed **catalog file**.
- The factory enables DTDs in this **intentional catalog test** so the DTD is exercised. Do not blindly copy `SUPPORT_DTD=true` into a parser meant for XML that does not need DTDs.
- EAP is set to the empty string so the parser cannot freely load external resources.
- `CatalogResolver` implements `XMLResolver`, so it can be passed directly to `factory.setXMLResolver(resolver)`.
- Catching `RuntimeException` captures catalog errors such as `CatalogException`; it is not a recommendation to swallow all `RuntimeException`s in production. In production, distinguish catalog errors, XML syntax errors, filesystem errors, and operational context.
- The test deletes the files it created. It does not modify the repository or leave persistent files behind.
- The catalog file is loaded via the filesystem API **supplied by the application**. StAX's EAP is not a sandbox protecting all file reads across the application.

### 9.4. Trustworthiness and Limitations

A local catalog must also be treated as a **versioned dependency**. If someone else can alter the catalog or DTD, an "approved" mapping can still point to malicious content.

In real environments:

- Package DTDs/catalogs inside artifacts or read-only directories with least-privilege permissions.
- Protect update pipelines and verify integrity/signatures/hashes when required by contract.
- Avoid pointing catalogs at symlinks or user-upload-controlled directories.
- Do not use `CatalogFeatures.RESOLVE="continue"` if all references must resolve within the allowlist.
- Test all referenced nested DTDs/parameter entities, not just the top-level URI.
- Validate canonical/realpath paths and enforce file size limits, even for local resources.
- Implement safe logging on catalog misses without creating raw URL fetch fallbacks.

## 10. Comparing XMLResolver and CatalogResolver

| Criterion | Custom XMLResolver | CatalogResolver |
| --- | --- | --- |
| Purpose | Resolution policy via application logic. | Standard catalog-based resource mapping. |
| Configuration | Java code/lambda/class. | Catalog XML and `CatalogFeatures`. |
| Input | `publicID`, `systemID`, `baseURI`, `namespace`. | Resolves identifiers through the catalog system. |
| Allowlist | Developer writes strict checks manually. | System/public/URI mappings. |
| Unmapped resource | Manually `throw XMLStreamException`. | `RESOLVE="strict"` to fail. |
| Local resource | `InputStream` from trusted bytes or approved source. | Catalog points to configured resource. |
| Portability | Standard StAX API; resolver behavior depends on provider. | Java XML Catalog API since Java 9; supported by JDK. |
| Risk | Mistakenly writing a resolver that opens URLs/paths. | Overly broad catalog/mapping or tampered files. |
| Best suited for | A small number of resources or tightly constrained dynamic policy. | Many DTDs/schemas versioned as artifacts. |

You do not need both at once. If the application simply needs to **deny all external resources**, a deny-by-default configuration without a catalog is simpler. If DTDs must be used, pick the approach that is easiest to verify and most tightly bounded.

## 11. Rules for XMLResolver When an Identifier Is Not Allowlisted

A resolver may receive:

```text
publicID = null
systemID = "https://schemas.example.invalid/unlisted.dtd"
baseURI  = null
namespace = null
```

That is **an example of a possible callback**, not guaranteed values across every implementation or document.

Options:

**A. Return `null`:**

```java
return null;
```

This means **let the parser proceed** with default resource resolution. If EAP is unlocked, this can lead to network/file access. If EAP is locked down, the parser may throw or refuse resolution, but security now depends on another layer.

**B. Return `new ByteArrayInputStream(new byte[0])`:**

```java
return new ByteArrayInputStream(new byte[0]);
```

This supplies an **empty source** to the parser, **not the same as rejecting**. In some cases, the parser may proceed without DTD/entity declarations and produce wrong or incomplete output data. Do not use this as a "deny" when business requirements demand a clear error.

**C. Throw an error:**

```java
throw new XMLStreamException("External resource not allowed");
```

This is the clear choice for a **strict deny policy**, failing the parse instead of staying silent or attempting a fallback. If you need to give the client a safe error, use a generic business error code and correlation ID; avoid returning raw sensitive `systemID`s in HTTP responses.

## 12. DTD/Entity Processing Is a Separate Feature, Not Just Fetching

Even when **no external resources are opened**, a DTD containing **internal entities** can cause resource exhaustion if entities expand excessively. For example, nested entities can amplify text output far beyond a tiny initial XML input.

Therefore, layer your defenses:

1. **No DTD needed:** `SUPPORT_DTD=false`; `IS_SUPPORTING_EXTERNAL_ENTITIES=false`.
2. **No automatic URL/file opening:** `ACCESS_EXTERNAL_DTD=""`.
3. **If a resolver exists:** serve only **approved resources**, throw for everything else.
4. **Processing limits:** cap total entity expansions, entity sizes, input bytes, text length, and nesting depth.
5. **Application limits:** cap business record counts, request timeouts, memory budgets, and parse duration.
6. **Independent tests:** malformed XML, huge input, nested entity definitions, external references, catalog misses, and cleanup.

The JDK JAXP Security Guide describes related settings such as `jdk.xml.entityExpansionLimit`, `jdk.xml.totalEntitySizeLimit`, and `jdk.xml.maxElementDepth`. **Property names/types and applicability must be confirmed on the specific JDK/parser version**; never assume a third-party StAX vendor honors every JDK-specific setting.

### 12.1. XMLInputFactory Is Not a Network Firewall

The parser may be configured properly, yet other code in the application could still open network connections. In sensitive environments, consider:

- Egress network policy/firewall per service role.
- Denying access to cloud instance metadata endpoints.
- Least-privilege file permissions and appropriate filesystem sandboxing.
- DNS/IP/redirect controls if HTTP fetching is genuinely required.
- Never auto-updating catalogs from untrusted XML sources.
- Telemetry to detect attempts rejected by the resolver.

**Defense in depth** matters more than a single boolean flag on a factory.

## 13. Public ID, System ID, Base URI, and Namespace

Each parameter may be absent or vary by provider and how the parser interprets the external reference.

### 13.1. Public ID

XML allows declarations such as:

```xml
<!DOCTYPE doc PUBLIC "-//Example//DTD Doc 1.0//EN"
                     "https://schemas.example.invalid/doc.dtd">
```

A resolver/catalog can look up by public identifier, system identifier, or both. Do not equate `publicID` with a DNS host or source authentication. A public ID is document-supplied data; use it only to match against a specific policy.

### 13.2. System ID

A System ID typically represents a URI or URI reference. It can be absolute or relative depending on context and may contain encoded characters. **Never call `new URL(systemId).openStream()` simply because the API provides a `systemID`.**

If you want to permit an ID like `APPROVED`, `APPROVED.equals(systemId)` suffices for **the exact canonical identifier you chose**, though it may reject other valid representations. That is an **intentional** trade-off in a strict policy.

### 13.3. Base URI

`baseURI` assists in resolving relative IDs. When there is no trusted `baseURI` or input could lead to unintended filesystem/network access, **rejecting relative IDs** is the safe strategy. If a resolver accepts relative IDs, you must still validate host/path/encoding and resource scope after resolution.

### 13.4. Namespace

`namespace` does not mean an external resource is safe just because it belongs to a valid XML namespace. A namespace URI in XML is normally just an identifier; **it is not permission to download resources from that URI**. Normal XML parsing with `xmlns="..."` does not require the parser to access the namespace's URL.

## 14. XML schemaLocation, XSD, and XSLT: Not Everything Goes Through XMLResolver

A document may contain:

```xml
<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="urn:example https://schemas.example.invalid/types.xsd"/>
```

**StAX's `XMLResolver` relates primarily to DTD/external entity resolution in the StAX parser.** It does not perform XSD validation itself; if the application subsequently invokes `SchemaFactory`, `Validator`, or transforms with `TransformerFactory`, those processors have **their own policies and resource resolvers**.

| XML Processing API | Typical Resolver | Related External Access Configuration |
| --- | --- | --- |
| StAX `XMLInputFactory` | `javax.xml.stream.XMLResolver` | `ACCESS_EXTERNAL_DTD`, DTD/entity properties. |
| SAX/DOM | `org.xml.sax.EntityResolver` | External DTD/entity feature flags, EAP. |
| XSD `SchemaFactory`/`Validator` | `org.w3c.dom.ls.LSResourceResolver` | `ACCESS_EXTERNAL_SCHEMA` and DTD/other parser controls. |
| XSLT `TransformerFactory` | `javax.xml.transform.URIResolver` | `ACCESS_EXTERNAL_STYLESHEET`, FSP, and extension/function policy. |
| Java Catalog | `CatalogResolver` integrates with many of the above APIs | `CatalogFeatures`/catalog mapping + each processor's own policy. |

`XMLConstants.ACCESS_EXTERNAL_SCHEMA` and `ACCESS_EXTERNAL_STYLESHEET` apply when processing schemas/stylesheets, but **do not replace StAX's `ACCESS_EXTERNAL_DTD`**. Setting one EAP does not automatically apply to every resource category.

If your pipeline parses with StAX and then validates XSD with a schema processor, apply restrictions to **both layers**; do not treat StAX's not fetching the XSD during plain parsing as proof that the validator is also safe.

## 15. Configuration Order and Provider Changes

StAX can be provided by the JDK built-in provider or another XML parser library. Current methods:

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver(resolver);
XMLStreamReader reader = factory.createXMLStreamReader(source);
```

Here `resolver` and `source` are application-supplied variables; this is an **integration snippet**, not standalone source.

Notes:

- The **order** should be: create factory → set policy/properties/resolver → create reader → parse.
- Do not unsafely mutate the policy of a shared factory and assume all readers immediately reflect the update.
- With `newFactory()`, provider discovery may select an external parser; inspect the class/vendor in test environments if important.
- With `newDefaultFactory()` on Java 17+, the JDK default implementation is chosen, which is well-suited for this article's deterministic tests.
- If `setProperty` throws `IllegalArgumentException`, do not ignore critical security settings; fail deployment or switch to a supporting provider.
- `getProperty`/`isPropertySupported` can help probe capabilities, but **support flags do not substitute for behavioral testing**.

### 15.1. The Resolver Can Be Called Multiple Times

A document can reference multiple DTDs, parameter entities, and external general entities. Do not write a resolver that checks only whether "the first call is approved" and waves subsequent ones through. **Every callback must enforce policy independently**, even for references originating inside an already-allowlisted resource.

In this article's simple tests, the callback count is 1 for the allowed DTD, but production code must never rely on that number.

### 15.2. InputStream/Reader Lifecycle

`XMLStreamReader.close()` frees resources owned by the reader **but is not guaranteed to close the `InputStream` or `Reader` passed in by the caller**. Resource pattern:

```java
try (InputStream input = Files.newInputStream(path)) {
    XMLStreamReader reader = factory.createXMLStreamReader(input);
    try {
        while (reader.hasNext()) {
            reader.next();
            // Process events.
        }
    } finally {
        reader.close();
    }
}
```

This is an integration snippet requiring `path`, `factory`, imports, and a valid file. External resources returned by a resolver must also be managed per the parser/provider contract, especially if opening files or long streams; do not leak unbounded file descriptors or cache a depleted `InputStream` to reuse across callbacks.

In the demo, each resolution creates a **fresh `ByteArrayInputStream`**, avoiding shared read positions across parses.

## 16. Conditions to Test Before Deployment

| Test | Input/Policy | Required Outcome |
| --- | --- | --- |
| XML without DTD | Ordinary elements/text | Parses normally, no external resource access. |
| Allowlisted URI | Fixed DTD/exact ID | Resolver serves trusted content, parses correctly. |
| Unknown `systemID` | Unlisted URI | **Rejects**, does not return `null` or default fetch. |
| Spoofed `publicID` | Matching `systemID` but policy-mismatched `publicID` | Rejects if policy only accepts `null` or a specific `publicID`. |
| Relative ID | `systemID="a.dtd"` | Rejects if no explicit trusted base/mapping exists. |
| File URI | `file:///...` | Does not access files outside policy. |
| Network URI | Unapproved `http/https://...` | Performs no fetch, returns error. |
| Redirect/host deception | Lookalike host, `userInfo`, redirect | Does not bypass allowlist. |
| Nested external entity | Approved DTD contains a new external reference | Second callback is checked; unknown is rejected. |
| Malformed XML | Mismatched tags | `XMLStreamException`, does not fall back to default fetch. |
| Internal entity expansion | Deeply nested DTD/entities | Processing limits prevent resource exhaustion. |
| Large document | Large XML input | Stays within quotas/timeouts/heap budget. |
| Catalog strict miss | ID absent from catalog | Catalog error, does not search externally. |
| Unsupported property | Provider rejects EAP/DTD setting | Parser setup fails, never silently relaxes policy. |
| Resource cleanup | Parse succeeds or fails mid-way | Reader/input streams closed, no leaks. |

**Separate different outcomes:** "invalid XML syntax," "DTD rejected by policy," "catalog missing mapping," "unsupported property," and "I/O error" are distinct causes. Do not lump every `XMLStreamException` together as "malformed XML."

### 16.1. Safe Logging

You can log:

```text
event=xml.external_resource.denied
operation=import-document
resolutionKind=external-dtd
identifierCategory=unapproved-system-id
parserProvider=<configured provider>
correlationId=<request-id>
outcome=REJECTED
```

This is a **log sample**, not stdout from code. If `systemID` contains sensitive data, query tokens, or internal network paths, redact/hash it or omit the raw URI from logs. Never log the entire user-uploaded XML document without justification and data-security approval.

## 17. Common Mistakes

| Misconception | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Returning `null` from `resolveEntity()` means deny. | The parser may continue with default resolution. | Throw for unapproved IDs. |
| `ACCESS_EXTERNAL_DTD=""` also protects resolver code. | EAP does not restrict non-null resources returned by the resolver. | Resolver must serve only trusted sources. |
| `ACCESS_EXTERNAL_DTD="https"` restricts to my host only. | EAP restricts protocols, not hostnames/paths. | Exact allowlist or local catalog. |
| Blocking only `http:` is enough. | `https:`, `file:`, `jar:`, and other schemes can also pose risks. | Deny-by-default across all schemes. |
| Using `startsWith(trustedHost)` as an allowlist. | Vulnerable to host confusion and URI parser tricks. | Match exact canonical identifiers/URI fields. |
| Calling `new URL(systemId).openStream()` inside resolver. | Untrusted URI drives network/file I/O. | Never fetch directly; map to local resources. |
| `SUPPORT_DTD=false` always throws on `DOCTYPE`. | Some parsers merely skip DTDs. | If `DOCTYPE` must be rejected, apply explicit policy and test. |
| Disabling external entities stops all XML bombs. | Internal entity expansion/huge XML can still exhaust resources. | Enforce processing limits and input quotas. |
| Hardening only for the JDK parser provider. | `newFactory` can select a different provider. | Test the real provider and fail closed. |
| Catalog strict miss falls back to network. | Strict mode defines an error on unmapped entries. | Keep strict mode and EAP deny. |
| Catalog with `continue` still denies. | `continue` lets other mechanisms resolve. | Use `strict` if an allowlist is required. |
| Catalog files are always safe. | Modified files/symlinks can point elsewhere. | Trusted immutable catalog and filesystem access controls. |
| StAX configuration protects XSD/XSLT too. | Validators/transformers have separate resolvers/EAPs. | Configure each processor individually. |
| Namespace URIs in `xmlns` must be fetched over HTTP. | Namespaces are normally just identifiers. | Never auto-dereference namespace URIs. |
| Checking only the first callback is enough. | Nested DTDs/parameter entities trigger more calls. | Check every resolver invocation. |
| Reusing one `InputStream` across multiple resolutions. | Stream may be partially read or closed. | Create a fresh source each time. |
| Closing `XMLStreamReader` closes all inputs. | Caller-owned sources are not guaranteed to close. | Manage `InputStream`/`Reader` separately. |
| Retrying network fetch when XML parsing fails. | Increases risk/latency and breaks policy. | Classify errors; never auto-retry external URIs. |
| Logging full raw `systemID`/DTD. | May expose internal file paths, tokens, or PII. | Redact and use structured logging. |

## 18. Production Architecture Checklist

- [ ] Have you verified whether XML documents **genuinely need DTDs/external entities**?
- [ ] If not needed, are `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` set?
- [ ] Is `ACCESS_EXTERNAL_DTD=""` set before creating parsers?
- [ ] Is a fail-closed resolver in place when needed, never returning `null` for unknown IDs?
- [ ] When permitting a DTD, does the mapping point only to **trusted** content/files?
- [ ] Are there zero `URL.openStream()` or direct file opens driven by untrusted `systemID`s?
- [ ] If relative URIs are allowed, are `baseURI` and the resolved result normalized and re-validated?
- [ ] Are host confusion, redirects, `userInfo`, path traversal, and unsafe schemes blocked?
- [ ] If using a catalog, is `RESOLVE="strict"` set and the catalog immutable?
- [ ] Is policy enforced across all nested references?
- [ ] Are DTD/entity expansion, total input bytes, nesting, and parse duration capped?
- [ ] Is the real parser provider tested in CI with negative cases?
- [ ] Do unsupported security properties fail setup instead of being silently ignored?
- [ ] Are application-level network egress and file permissions further restricted?
- [ ] Are policy rejections distinguished from malformed XML in diagnostics?
- [ ] Are XSD `SchemaFactory`/XSLT `TransformerFactory` protected if used in the pipeline?
- [ ] Are reader/source streams and resolver resources closed according to ownership?
- [ ] Are unknown URIs, relative URIs, `file` URIs, network URIs, nested DTDs, and catalog misses tested?
- [ ] Are SQL/XML StAX business outcomes tested without requiring external fetches?
- [ ] Do rejection errors avoid leaking raw XML/tokens/paths in logs or client responses?

## 19. Practical Exercises

**A — Deny-by-default.** In `XmlResolverPolicyDemo.java`, try a plain XML document without a DTD. Explain why `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` are appropriate.

**B — No fallback.** Replace the `throw new XMLStreamException(...)` branch with `return null` in a sandbox where EAP remains locked down; observe how the error type changes. Explain why returning `null` **is not** a safe deny policy if EAP or provider configuration changes.

**C — Allowlist.** Add a second DTD identifier in code with its own content. How do you ensure each identifier receives only its own approved content?

**D — Public ID.** Supply XML with a `PUBLIC` identifier alongside the same `systemID`. Inspect the `publicID` callback argument and update the policy to match business requirements.

**E — Relative URI.** Pass `"approved.dtd"` instead of an absolute `systemID`. In the current strict demo it is rejected. Explain the security benefit of not auto-resolving against an XML-supplied `baseURI`.

**F — Strict catalog.** In `CatalogPolicyDemo.java`, change the input's `systemId` to an unmapped URI; why is the outcome `REJECTED` rather than a successful HTTP request?

**G — Catalog continue.** Compare `RESOLVE="strict"` with `"continue"` in a sandbox with EAP deny and in an environment with permissive EAP. Why can differing environment configurations alter fallback behavior?

**H — Nested entities.** Add an external entity inside the approved DTD pointing to an unallowlisted URI. Design a test proving the second callback is still rejected.

**I — Resource limits.** Construct XML with multiple internal entity expansions while **keeping the scale small and safe in a sandbox**. Enable entity-expansion limits and check the failure category.

**J — Provider differences.** Swap the parser provider in a test environment and verify `isPropertySupported`, security settings, expected exceptions, and reader cleanup. Do not assume every implementation has identical event layouts or callback counts.

**K — Egress policy.** At the deployment environment layer, block all outbound Internet requests from the XML-import worker so that even a miswritten resolver cannot read metadata or internal networks.

**L — Logging.** Write a formatter that logs only operation ID, event category, correlation ID, and policy rejection code; avoid raw `systemID`s or document contents containing sensitive data.

## 20. Self-Check Questions

**1.** What is `XMLResolver.resolveEntity` called for? — To let the application customize how StAX resolves external resources when the parser needs to process references.

**2.** What parameters does the callback take? — `publicID`, `systemID`, `baseURI`, `namespace`.

**3.** Which object types can it return? — Per Java SE: `InputStream`, `XMLStreamReader`, or `XMLEventReader`, or `null` to let the parser try its default mechanism.

**4.** Is `return null` an absolute deny? — **No.** It gives the parser an opportunity to fall back; a strict policy should throw.

**5.** Does `ACCESS_EXTERNAL_DTD=""` stop a resolver from calling `URL.openStream` itself? — **No.** EAP does not govern non-null resources returned by a custom resolver.

**6.** Should you set `ACCESS_EXTERNAL_DTD="https"` to allow only a single host? — **No.** The value lists protocols, not hosts.

**7.** When DTDs are not needed, what configuration is typically appropriate? — `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, `ACCESS_EXTERNAL_DTD=""`, and a denying resolver if invoked.

**8.** Does `SUPPORT_DTD=false` always reject XML containing a `DOCTYPE`? — **Do not assume so**; some parsers ignore DTDs. If all `DOCTYPE`s must be rejected, add explicit policy and tests.

**9.** Can an approved DTD contain nested references? — Yes. Every callback must re-check the allowlist.

**10.** Can `CatalogResolver` be used as a StAX `XMLResolver`? — **Yes.** It implements `XMLResolver` in the Java XML Catalog API.

**11.** What does `CatalogFeatures.Feature.RESOLVE="strict"` mean? — When no mapping is found, the catalog throws an error instead of letting the parser search elsewhere.

**12.** If you already have a safe `XMLResolver`, do you still need processing limits? — **Yes.** Trusted content can still be huge or declare resource-intensive internal entities.

**13.** Does a namespace URI in `xmlns` always point to an address that must be downloaded? — **No.** It is typically just an identifier; the parser does not need to open a URL just because a namespace declaration appears.

**14.** If the pipeline also validates XSD or transforms XSLT, must other resolvers be configured? — **Yes.** Those processors have their own policies, EAPs, and resolvers.

**15.** In what environment were the two example programs tested? — `javac --release 17` on JDK 24, with 7 checks for the custom resolver and 2 checks for the strict XML catalog. No network or database dependencies.

## 21. Current Official Documentation

- [XMLResolver — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLResolver.html): `resolveEntity(publicID,systemID,baseURI,namespace)`, return types, and `null` fallback.
- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): `setXMLResolver`, `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, `RESOLVER`, and `ACCESS_EXTERNAL_DTD`.
- [XMLStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): StAX reader events, `getElementText`, and lifecycle.
- [XMLStreamException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): resolution/parse errors, location, and cause.
- [CatalogResolver — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html): multi-interface implementation, resolve modes, and mappings.
- [CatalogFeatures — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html): `FILES`, `PREFER`, `DEFER`, `RESOLVE`, strict/continue/ignore.
- [CatalogManager — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/catalog/CatalogManager.html): creating catalogs and catalog resolvers.
- [XMLConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, `ACCESS_EXTERNAL_STYLESHEET`.
- [JAXP Security Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): explains resolver precedence, EAPs, StAX FSP limitations, XML Catalog API, DTDs, and processing limits.

**Key takeaway:** `XMLResolver` is not merely a DTD lookup utility; it is a **resource-control boundary**. **When external resources are unnecessary, disable DTD/entity resolution and set EAP to deny.** When genuinely required, map only **strictly approved** identifiers to trusted resources and **throw for every other ID**, never returning `null` to fall back. `ACCESS_EXTERNAL_DTD=""` does not substitute for writing a safe resolver, because non-null resolver results bypass the parser's protocol check. Use a strict `CatalogResolver` when managing multiple resources, and verify nested references, limits, providers, and lifecycles with concrete tests.
