# XML Catalog in Java 9+: `CatalogFeatures` and Policy When Not Found

## 1. The Problem to Solve

XML may reference resources outside the document: DTDs in `DOCTYPE`, external entities, `include`/`import`ed XSDs, XSLT stylesheets, or resources used by `document()`. If every processing run fetches the original URI over the network, the application may be slow, fail offline, and make it hard to control which resources are allowed to be accessed.

**XML Catalog** is a table mapping external identifiers (public ID, system ID, or URI) to another resource, typically a local copy controlled by the application. Java provides the standard API in the `java.xml` module, package `javax.xml.catalog`, **since Java 9 and still supported on current JDKs**. The main components are:

- `Catalog`: the catalog model, created and used to look up mappings.
- `CatalogFeatures`: options controlling the catalog list, lookup behavior, and handling when no match is found.
- `CatalogManager`: creates a `Catalog` or `CatalogResolver`.
- `CatalogResolver`: connects the catalog to the familiar resolver interfaces of SAX, StAX, DOM LS, and XSLT.

**Distinguish two cases:** "not found" in this lesson means **no entry in the catalogs matches the requested identifier**. The case where *a mapping exists, but the target file was deleted, is unreadable, or the target XML/DTD has syntax errors* is a different error; setting `RESOLVE=ignore` does not automatically fix errors in an already mapped resource.

## 2. Lookup Mechanism and Catalog Entry Types

A catalog following OASIS XML Catalogs v1.1 typically looks like:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system systemId="https://example.invalid/dtd/book.dtd"
            uri="book.dtd"/>
    <public publicId="-//EXAMPLE//DTD Book 1.0//EN"
            uri="book.dtd"/>
    <uri name="https://example.invalid/schema/book.xsd"
         uri="schema/book.xsd"/>
</catalog>
~~~

- `system` maps a `systemId` (e.g., a DTD URL); `public` maps a `publicId`; `uri` maps a URI (commonly used with XSD, XSLT, XInclude). There are also `rewriteSystem`, `systemSuffix`, `rewriteURI`, `uriSuffix`, and alternative catalogs for handling groups of identifiers.
- In the example, `book.dtd` and `schema/book.xsd` are **URIs relative to the catalog's location**; the corresponding files must actually exist when the parser needs to read them.
- `CatalogResolver` prioritizes `system`-type entries first, then considers `public` according to `PREFER`, and then checks `uri`-type entries; it can traverse delegated or chained catalogs when the current catalog has no match. A matching entry is used without checking subsequent entries.
- If the application has already attached a custom resolver to the XML processor, JAXP invokes that resolver first; only when it returns `null` may the processor try the catalog. If the custom resolver already supplied a resource (even an empty source), the catalog is not queried further.

## 3. The Four `CatalogFeatures.Feature` Values Still Applicable Today

| Feature | Property / Values | Default and Effect |
|---|---|---|
| `FILES` | `javax.xml.catalog.files` = list of absolute URIs, separated by `;` | No default catalog specified by `FILES` itself. Points to catalog files; the first catalog is the main catalog. Use `Path.toUri()` rather than OS path strings. |
| `PREFER` | `javax.xml.catalog.prefer` = `public` or `system` | `public`. **Does not mean public always beats system**: matching `system` entries are still checked first; when `public` is preferred, the public ID may be checked if system does not match. |
| `DEFER` | `javax.xml.catalog.defer` = `true` or `false` | `true`: loads alternative catalogs when needed; `false`: loads alternative catalogs early. Controls loading timing, not error-handling policy. |
| `RESOLVE` | `javax.xml.catalog.resolve` = `strict`, `continue`, or `ignore` | `strict`: decides what happens after searching all configured catalogs without finding a mapping. |

These values are **case-sensitive** and must be syntactically exact; a `RESOLVE` value like `STRICT` or `skip` is invalid and can throw `IllegalArgumentException` at configuration time. You can obtain the property name via `Feature.RESOLVE.getPropertyName()` to avoid typos.

Create a feature configuration via the API:

~~~java
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogFeatures.Feature;
import java.nio.file.Path;

// Illustrative snippet: place inside an appropriate Java method.
String catalogUri = Path.of("catalog.xml").toAbsolutePath().toUri().toString();

CatalogFeatures features = CatalogFeatures.builder()
        .with(Feature.FILES, catalogUri)
        .with(Feature.PREFER, "public")
        .with(Feature.DEFER, "true")
        .with(Feature.RESOLVE, "strict")
        .build();
~~~

`CatalogFeatures.defaults()` provides the default configuration; `features.get(Feature.RESOLVE)` returns the feature's value. When using `CatalogManager.catalogResolver(features, uri1, ...)`, the catalog URIs passed directly to the method are used as catalog inputs instead of the `FILES` list in the builder.

## 4. Focus: The Three `RESOLVE` Policies When Unmatched

| `RESOLVE` | Result in SAX `CatalogResolver.resolveEntity(publicId, systemId)` | Runtime Meaning |
|---|---|---|
| `strict` (**default**) | Throws `CatalogException` | Stops resolving an unmapped reference; suitable when all external resources must be listed in the catalog. |
| `continue` | Returns `null` | Allows the processor to proceed with its normal resolution mechanism, potentially trying the original URI or another resolver. **Does not guarantee successful processing or no network access.** |
| `ignore` | Returns an `InputSource` containing an empty `Reader` | Requests skipping the external reference in the manner supported by SAX; suitable when the resource is truly optional. |

For example: a document contains `<!DOCTYPE book SYSTEM "https://example.invalid/dtd/missing.dtd">`, while the catalog only maps `book.dtd`. In that case, `strict` reports a missing-mapping error; `continue` lets the parser try normal handling (which may fail because the URL cannot be reached); `ignore` may allow SAX to skip the missing DTD. For XML needing entity declarations or constraints from the DTD, skipping it can still result in invalid XML or loss of required data.

**`ignore` behavior differs across resolver interfaces; do not generalize that it can always skip a resource:**

- **SAX `EntityResolver`:** `ignore` returns an empty source; `continue` returns `null`.
- **StAX `XMLResolver`:** when unmatched, both `ignore` and `continue` return `null`; this interface cannot directly express a "skip" operation, so both values are treated similarly.
- **DOM LS `LSResourceResolver`:** when unmatched, `ignore` is also treated like `continue` and returns `null`.
- **XSLT `URIResolver`:** `ignore` returns an empty `Source`; `continue` returns a `Source` pointing to the original URI (combined with `base` if appropriate).
- **`strict`:** `CatalogResolver` throws `CatalogException` when no mapping is found, regardless of the interfaces above; the calling processor may wrap the error at a higher layer.

Thus, **`RESOLVE` is a catalog resolver policy**, not a switch guaranteeing every parser shares the same "skip" behavior, nor a substitute for resource access controls.

## 5. Runnable Example on Java 17+ and Current JDKs

Create **four files in the same directory**. The example uses the `example.invalid` domain solely as an identifier; when a mapping exists, the parser reads the local DTD without needing the network.

**File `catalog.xml`:**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system systemId="https://example.invalid/dtd/book.dtd"
            uri="book.dtd"/>
</catalog>
~~~

**File `book.dtd`:**

~~~dtd
<!ELEMENT book (#PCDATA)>
~~~

**File `book.xml`:**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE book SYSTEM "https://example.invalid/dtd/book.dtd">
<book>XML Catalog offline</book>
~~~

**File `CatalogResolveDemo.java`:**

~~~java
import java.nio.file.Path;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogException;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogFeatures.Feature;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

public class CatalogResolveDemo {
    public static void main(String[] args) throws Exception {
        var catalogUri = Path.of("catalog.xml").toAbsolutePath().toUri();

        // Compare the same catalog and the same unmapped ID.
        for (String policy : List.of("strict", "continue", "ignore")) {
            CatalogFeatures features = CatalogFeatures.builder()
                    .with(Feature.RESOLVE, policy)
                    .build();

            CatalogResolver resolver =
                    CatalogManager.catalogResolver(features, catalogUri);

            InputSource hit = resolver.resolveEntity(
                    null, "https://example.invalid/dtd/book.dtd");
            System.out.print(policy + ": matched="
                    + (hit != null && hit.getSystemId() != null)
                    + ", missing=");

            try {
                InputSource miss = resolver.resolveEntity(
                        null, "https://example.invalid/dtd/missing.dtd");
                if (miss == null) {
                    System.out.println("null");
                } else if (miss.getCharacterStream() != null) {
                    System.out.println("empty InputSource");
                } else {
                    System.out.println("other InputSource");
                }
            } catch (CatalogException ex) {
                System.out.println("CatalogException");
            }
        }

        // Native catalog integration with DOM: DTD URL is mapped to book.dtd.
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setAttribute(Feature.FILES.getPropertyName(),
                catalogUri.toString());
        factory.setAttribute(Feature.RESOLVE.getPropertyName(), "strict");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        var document = factory.newDocumentBuilder()
                .parse(Path.of("book.xml").toFile());
        System.out.println("DOM: "
                + document.getDocumentElement().getTextContent().trim());
    }
}
~~~

Compile and run **from the directory containing the four files**:

~~~bash
javac CatalogResolveDemo.java
java CatalogResolveDemo
~~~

Stdout output:

~~~text
strict: matched=true, missing=CatalogException
continue: matched=true, missing=null
ignore: matched=true, missing=empty InputSource
DOM: XML Catalog offline
~~~

Explanation:

1. All three resolvers find `book.dtd`, so `matched=true`. The not-found policy does not interfere with a successful mapping.
2. For the `missing.dtd` identifier, `strict` throws an exception, `continue` returns `null`, and `ignore` returns an empty SAX source. Because the program calls the resolver directly, it does not attempt a network connection for the `continue` case.
3. The DOM section registers the catalog via the factory's `FILES` attribute. Even though the document uses `https://example.invalid/...`, the catalog leads to the local DTD. Setting `ACCESS_EXTERNAL_DTD=""` restricts accessing external DTDs through protocols outside the provided resolver mechanism; this is an **additional control**, not a `RESOLVE` value.

Note: the Java code above is a standalone program; `CatalogFeatures` and `CatalogResolver` are built into the `java.xml` module, requiring no external libraries. Modular environments with `module-info.java` should declare `requires java.xml;`.

## 6. Using `CatalogFeatures` with Real XML Processors

There are two common approaches:

**A. Let JAXP use the catalog automatically:** set `Feature.FILES.getPropertyName()` and `Feature.RESOLVE.getPropertyName()` on a factory/parser that supports `setAttribute` or `setProperty`, as in the `DocumentBuilderFactory` example above. `XMLConstants.USE_CATALOG` defaults to `true` in the JDK; the catalog is only used when that feature is enabled **and** a valid catalog file is specified. You can configure SAX, StAX, DOM, schema validation, and XSLT individually via their respective APIs.

**B. Create the resolver explicitly:** use `CatalogManager.catalogResolver(features, catalogUri)`, then attach the resolver to `XMLReader.setEntityResolver(...)`, `XMLInputFactory.setXMLResolver(...)`, `SchemaFactory.setResourceResolver(...)`, or `TransformerFactory.setURIResolver(...)` as needed. Choose this approach when you want explicit control over a resolver chain; remember the precedence between a custom resolver and the catalog when combining mechanisms.

Not all factories share the same property-setter method name; use the exact API published by that factory/parser. If Java code creates `CatalogResolver` manually, `Feature.RESOLVE` passed to the builder controls that resolver; if JAXP activates the catalog automatically, the properties set on the factory/processor are the inputs to check.

## 7. Configuration Scope and Precedence

Values can be configured via:

- API (`CatalogFeatures.builder().with(...)` or attributes/properties on the JAXP factory/processor);
- system property, e.g. `-Djavax.xml.catalog.resolve=continue`;
- JAXP configuration file, typically at `$JAVA_HOME/conf/jaxp.properties`;
- certain attributes directly on the **primary catalog** (e.g., `prefer`, `defer`, `resolve`).

In typical JAXP configuration, the API has higher precedence than system properties, followed by configuration files and default values. **However, attributes declared inside the XML catalog itself can take precedence over those sources.** For instance, when `<catalog resolve="continue">` is declared, you cannot simply look at Java code setting `RESOLVE=strict` and conclude the running policy is strict. To keep the example transparent, `catalog.xml` in Section 5 omits the `resolve` attribute.

When using `Feature.FILES` as a system property, the value is one or more **absolute URIs**, e.g. `file:///opt/app/catalog/catalog.xml`; do not pass a raw Windows path `C:\...` as a URI. `PREFER` has no corresponding system property in the standard feature table; configure it via the API or supported attributes in the catalog.

**Distinguish the application-declared catalog from the JDK's built-in catalog:** on current JDKs, the built-in catalog's resolver has its own property `jdk.xml.jdkcatalog.resolve` (defaulting to `continue`). Do not confuse this property with `javax.xml.catalog.resolve`, which governs how the application catalog's resolver behaves when unmatched and defaults to `strict`.

## 8. Choosing a Policy by Scenario

| Scenario | Reasonable Choice | What to Control |
|---|---|---|
| Application needs offline parsing, fixed resource list, CI must catch missing catalog entries | `strict` | Include all used DTD/XSD/XSLT files; check target paths and file read errors. |
| System has a catalog for acceleration while intentionally allowing fallback to trusted external sources | `continue` | Timeouts, network access, protocol/host allowlist, behavior when original URL fails. |
| SAX processes XML with truly optional external DTDs and wants to skip when unmatched | `ignore` | Data/entities/validation depending on the DTD may be missing; test on the actual parser. |
| Using StAX or DOM LS and assuming `ignore` always blocks external access | Do not rely solely on `ignore` | For these resolvers, `ignore` may act like `continue`; use proper resource access blocking mechanisms. |

**Security:** catalogs help map resources, but by themselves are neither XXE protection nor a guarantee against network I/O. When XML input is untrusted, configure external resource limits and appropriate parser features, such as `XMLConstants.ACCESS_EXTERNAL_DTD`, `XMLConstants.ACCESS_EXTERNAL_SCHEMA`, and DTD/entity handling policies. `continue` deserves special scrutiny because it can trigger fallback to the original URI. When processing documents that do not need DTDs, block DTDs per application requirements rather than using `ignore` to mask a missing reference.

## 9. Common Mistakes and How to Check

1. **Wrong ID causes catalog mismatch:** compare the exact `systemId`/`publicId`/`href` supplied by the parser. For relative URIs, the parser may convert them into absolute URIs; where appropriate, use `systemSuffix` or `uriSuffix` with a sufficiently narrow scope.
2. **Missing catalog file or mapping to a non-existent file:** check the catalog URI, OASIS namespace, paths relative to the catalog, and file read permissions. A missing mapping differs from an error opening the target file.
3. **Using `PREFER=public` and expecting public to beat every system entry:** matching system entries are still searched first according to the standard.
4. **Setting `RESOLVE=continue` and expecting the application to always succeed:** `continue` only permits trying the next resolution mechanism; network, security policies, syntax, or validation can still cause parser failure.
5. **Setting `RESOLVE=ignore` and trusting StAX/`LSResourceResolver` to skip:** check the resolver interface; in StAX and DOM LS, this value does not represent a SAX-style skip operation.
6. **Configuring only `RESOLVE` without declaring a valid catalog:** JAXP has no catalog to search; the catalog policy alone does not create a mapping.
7. **Configuration overridden:** check the `resolve` attribute in the primary catalog, factory settings, system properties, `jaxp.properties`, and any custom resolver attached to the parser.
8. **Hiding configuration errors with `ignore`:** during development, use `strict` with tests covering both matching and non-matching IDs, then choose the production policy intentionally.

## 10. Self-Check Questions

- A `system` mapping already matches: do the three `RESOLVE` values change the result? **No**; `RESOLVE` only decides what happens when no suitable mapping remains.
- Does `continue` mean "ignore DTD"? **No**; it lets the parser continue its resolution mechanism, which may access the original URI.
- Does `ignore` on StAX's `XMLResolver` always block external resources? **No**; when unmatched it is handled like `continue`, returning `null`.
- Why not pass `C:\app\catalog.xml` directly to `FILES`? Because `FILES` requires an **absolute URI**; use `Path.toUri()`.
- Can this API be used without installing external dependencies? **Yes**; `javax.xml.catalog` belongs to the `java.xml` module in Java 9+.

## Current References

- [Java SE 26 — `CatalogFeatures`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html): features, default values, precedence, and JAXP.
- [Java SE 26 — `CatalogResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html): lookup order and error-handling differences across interfaces.
- [Java SE 26 — `CatalogManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogManager.html): creating resolvers with features/catalog URIs.
- [Java SE 26 — `XMLConstants`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): `USE_CATALOG` and properties restricting external resource access.
- [Java SE 26 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): controlling external XML access and the JDK built-in catalog.