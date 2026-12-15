# XML Catalog in Java: `Catalog`, `CatalogManager`, and `CatalogResolver`

**Scope:** Java 9 and later, using the standard `javax.xml.catalog` API from the `java.xml` module (still supported on current JDKs). This lesson focuses on how to map external XML resources to controlled resources, create a catalog, and attach a resolver to Java XML processors.

## 1. Why Do We Need XML Catalog?

An XML document, DTD, XSD, or stylesheet may contain references to other resources by URI:

```xml
<!DOCTYPE article SYSTEM "https://example.invalid/dtd/article.dtd">
```

If the XML processor tries to fetch this URL directly, the application may depend on the network, fail when the endpoint is unavailable, encounter differences across environments, or inadvertently access unintended resources. An **XML Catalog** is an XML file declaring a lookup table: when encountering an external identifier, the processor uses the target URI specified by the catalog, usually a locally packaged copy.

```text
XML -> external systemId/URI
    -> CatalogResolver queries Catalog
    -> mapped URI (e.g. file:///.../article.dtd)
    -> XML processor uses the corresponding resource
```

Catalog solves **locating resources**; it does not parse XML itself, does not replace XSD validation, and does not by itself guarantee safety against all XML attacks. Its usefulness remains practical in XML integration systems, offline testing, schema import/include, and XSLT with external references.

## 2. Roles of the APIs

| Component | Primary Role | How to Use |
| --- | --- | --- |
| `Catalog` | Represents a set of mapping rules; a catalog object is immutable once created. | `matchSystem(id)`, `matchPublic(id)`, `matchURI(uri)` return the target URI as a `String`, or `null` if not found in the corresponding lookup scope. |
| `CatalogManager` | `final` utility class providing `static` methods to create catalogs/resolvers. | `catalog(features, uris...)`, `catalogResolver(catalog)`, `catalogResolver(features, uris...)`. |
| `CatalogResolver` | Resolver that applies catalog entries to references being handled by an XML processor. | Created via `CatalogManager`, then attached to DOM/SAX, StAX, Schema Validation, or XSLT. |
| `CatalogFeatures` | Configures how catalogs are read and processed. | `defaults()` or `builder().with(Feature.RESOLVE, "strict").build()`. |

`CatalogResolver` simultaneously extends four standard interfaces: SAX `EntityResolver`, StAX `XMLResolver`, DOM LS `LSResourceResolver` (commonly used with XSD), and XSLT `URIResolver`. Therefore, **a single resolver** can be attached to multiple compatible XML processor types without writing four separate lookup implementations. These APIs reside in the `javax.xml.catalog` package even in modern Java applications; no extra Maven/Gradle libraries are needed when running on a standard JDK.

### Relationships to Remember

```java
CatalogFeatures features = CatalogFeatures.builder()
        .with(CatalogFeatures.Feature.RESOLVE, "strict")
        .build();

Catalog catalog = CatalogManager.catalog(features, catalogFileUri);
CatalogResolver resolver = CatalogManager.catalogResolver(catalog);

// Shorthand when you do not need to keep a Catalog variable:
// CatalogResolver resolver = CatalogManager.catalogResolver(features, catalogFileUri);
```

This is an **illustrative code snippet**, assuming `catalogFileUri` already holds a valid absolute `java.net.URI` pointing to the XML Catalog file. A complete runnable example is in Section 4.

## 3. Structure of an OASIS XML Catalog File

Java supports **OASIS XML Catalogs 1.1**. The file requires the root element `catalog` with the exact namespace:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
         prefer="public">
    <system
        systemId="https://example.invalid/dtd/article.dtd"
        uri="article.dtd"/>
    <public
        publicId="-//EXAMPLE//DTD ARTICLE 1.0//EN"
        uri="article.dtd"/>
    <uri
        name="https://schemas.example.invalid/common.xsd"
        uri="schemas/common.xsd"/>
</catalog>
```

- **`system`** maps a `systemId`, commonly used to locate a DTD or external entity.
- **`public`** maps the `publicId` of a public entity; only useful when the referencing document has the corresponding identifier.
- **`uri`** maps a resource URI, useful for XSD `import`/`include`, XInclude, XSLT `include`/`import`, etc.
- Values `uri="article.dtd"` and `uri="schemas/common.xsd"` are **URIs relative to the catalog's location** (or relative to `xml:base` if declared), not arbitrary paths relative to the application's working directory. The target file must exist.
- `prefer="public"` allows considering `public` when no `system` entry matches; **a matching `system` entry still takes precedence first**. Do not misunderstand `prefer="public"` as ignoring `system`.

When there are many mappings, use exact entries (`system`, `public`, `uri`) if possible for easier control. For multi-file systems, XML Catalog also provides `rewriteSystem`, `systemSuffix`, `rewriteURI`, `uriSuffix`, `delegate*` entries, and `nextCatalog`. For example:

```xml
<systemSuffix systemIdSuffix="/schemas/customer.dtd"
              uri="dtd/customer.dtd"/>
<nextCatalog catalog="other-catalog.xml"/>
```

`systemSuffix` is useful when the prefix of `systemId` varies by environment; `nextCatalog` chains to another catalog file. Broad-scope rules can match unintended resources, so apply them only when truly needed. On `Catalog`, `matchSystem`/`matchPublic`/`matchURI` mainly look up entries of their respective types; `CatalogResolver` executes the appropriate search procedure across main and alternative catalogs.

## 4. Complete Java Example: Loading a Local DTD via Catalog

Create the following four files in **the same directory**. The `example.invalid` URL is used as an identifier to demonstrate that the program parses XML successfully without downloading the DTD from the Internet.

**File `article.dtd`:**

```dtd
<!ELEMENT article (#PCDATA)>
```

**File `catalog.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog" prefer="public">
  <system systemId="https://example.invalid/dtd/article.dtd" uri="article.dtd"/>
</catalog>
```

**File `article.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE article SYSTEM "https://example.invalid/dtd/article.dtd">
<article>Java XML Catalog</article>
```

**File `CatalogDemo.java`:**

```java
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.Catalog;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public class CatalogDemo {
    public static void main(String[] args) throws Exception {
        Path catalogPath = Path.of("catalog.xml").toAbsolutePath();
        String externalId = "https://example.invalid/dtd/article.dtd";

        CatalogFeatures features = CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.RESOLVE, "strict")
                .build();

        // Catalog is a mapping table; not yet an XML parser.
        Catalog catalog = CatalogManager.catalog(features, catalogPath.toUri());
        System.out.println("Mapping exists: " + (catalog.matchSystem(externalId) != null));

        // CatalogManager creates a resolver from the catalog.
        CatalogResolver resolver = CatalogManager.catalogResolver(catalog);

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver(resolver); // DOM uses the SAX EntityResolver interface.

        Document doc = builder.parse(Path.of("article.xml").toFile());
        System.out.println("Root: " + doc.getDocumentElement().getTagName());
        System.out.println("Text: " + doc.getDocumentElement().getTextContent().trim());
    }
}
```

Run from the directory containing the four files, with **JDK 17 or later** (the Catalog API has existed since Java 9):

```bash
javac CatalogDemo.java
java CatalogDemo
```

Expected output:

```text
Mapping exists: true
Root: article
Text: Java XML Catalog
```

**Step-by-step explanation:**

1. `Path.toUri()` creates a valid absolute `file:` URI for `catalog.xml`; avoid passing a raw Windows path string such as `C:\...` into an API expecting a `URI`.
2. `CatalogFeatures` sets `RESOLVE=strict` so a missing mapping produces a clear error instead of silently searching for external resources.
3. `CatalogManager.catalog(...)` loads the rules; `Catalog.matchSystem(...)` lets you check whether a `system` entry matches. This lookup step itself does not parse `article.xml`.
4. `CatalogManager.catalogResolver(catalog)` creates a `CatalogResolver`; `DocumentBuilder.setEntityResolver(...)` attaches it to the parse process.
5. Upon encountering `DOCTYPE ... SYSTEM "https://example.invalid/dtd/article.dtd"`, the resolver returns the local source `article.dtd`; DOM reads the XML and builds the `Document`.
6. Configuring `FEATURE_SECURE_PROCESSING` and `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` restricts external access. They are a separate protection layer; the example still allows resources explicitly mapped by the resolver.

The example above was verified to compile and run on OpenJDK 24; no extra dependencies and no HTTP server are needed. In a real application, keep the catalog and mapped files at controlled paths, or implement a resource lookup mechanism inside your package/JAR suited to your environment.

## 5. `CatalogFeatures`: Controlling Lookup Behavior

| Feature | Meaning | Default / Key Values |
| --- | --- | --- |
| `FILES` | List of absolute URIs of catalog files (separated by `;`). | Configurable via `javax.xml.catalog.files`; when URIs are passed directly to `CatalogManager.catalog(...)`, those exact URIs are used. |
| `PREFER` | Whether to consider `public` entries after a `system` entry fails to match. | Default `public`; `system` is still searched first. |
| `DEFER` | Defers loading alternative, delegate, or `nextCatalog` catalogs until needed. | Default `true`; `false` loads earlier. |
| `RESOLVE` | Behavior when the resolver finds no mapping. | Default `strict`; options `strict`, `continue`, `ignore`. |

For `RESOLVE`:

- **`strict`**: throws `CatalogException` when no match is found. Appropriate when references must be declared, especially in controlled offline pipelines.
- **`continue`**: hands the next step to the XML processor; the processor **may** access external resources itself if no access restriction policy is in place.
- **`ignore`**: instructs the processor to skip unmatched external references. This may alter the content read or cause validation to fail; do not use it as a way to hide missing files.

Configuring via builder:

```java
CatalogFeatures features = CatalogFeatures.builder()
        .with(CatalogFeatures.Feature.RESOLVE, "strict")
        .with(CatalogFeatures.Feature.DEFER, "true")
        .build();
```

Note that feature values are case-sensitive strings. Setting `prefer`, `defer`, or `resolve` directly on the catalog element can also affect the effective value according to the API's configuration precedence rules; do not assume builder values always override XML Catalog attributes.

## 6. Two Ways to Connect to JAXP

**Approach A — create `CatalogResolver` explicitly:** as in Section 4's example. This is useful when you want to share the same resolver across multiple processors, manage configuration in one place, or explicitly control missing-mapping rules.

With the `resolver` variable created in the example above, the following **API-illustrative** lines show the corresponding attachment points (not a standalone Java program):

```java
// DOM or SAX uses EntityResolver:
builder.setEntityResolver(resolver);

// StAX uses XMLResolver:
javax.xml.stream.XMLInputFactory stax =
        javax.xml.stream.XMLInputFactory.newFactory();
stax.setXMLResolver(resolver);

// XML Schema validation uses LSResourceResolver:
javax.xml.validation.SchemaFactory schemaFactory =
        javax.xml.validation.SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setResourceResolver(resolver);

// XSLT uses URIResolver:
javax.xml.transform.TransformerFactory transformerFactory =
        javax.xml.transform.TransformerFactory.newInstance();
transformerFactory.setURIResolver(resolver);
```

**Approach B — configure the catalog directly on the JAXP processor:** JDK-provided XML processors support catalogs via the `javax.xml.catalog.files` property. With this approach, you typically do not need to create a `CatalogResolver` manually.

The snippet below replaces the `DocumentBuilderFactory` setup in Section 4 and reuses the `article.xml`, `catalog.xml`, and `article.dtd` files already created (these statements sit inside a method declaring `throws Exception`):

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setAttribute(
        CatalogFeatures.Feature.FILES.getPropertyName(),
        Path.of("catalog.xml").toAbsolutePath().toUri().toString());
factory.setAttribute(
        CatalogFeatures.Feature.RESOLVE.getPropertyName(), "strict");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");

Document doc = factory.newDocumentBuilder()
        .parse(Path.of("article.xml").toFile());
System.out.println(doc.getDocumentElement().getTextContent());
```

The output of snippet B is `Java XML Catalog` (verified on OpenJDK 24). JDK XML processors enable catalog usage by default (`XMLConstants.USE_CATALOG`), yet still **require a valid catalog to be declared**. An application-registered custom resolver generally takes precedence; whether JAXP falls back to the catalog depends on what that resolver returns. Choose A when you want explicit control; choose B when you want centralized configuration on the processor/JAXP.

### Modern XSD Scenario

Suppose an XSD contains:

```xml
<xs:include xmlns:xs="http://www.w3.org/2001/XMLSchema"
            schemaLocation="https://schemas.example.invalid/shared/types.xsd"/>
```

You can map it with the following entry in the catalog (assuming `xsd/types.xsd` exists beside the catalog):

```xml
<uri name="https://schemas.example.invalid/shared/types.xsd"
     uri="xsd/types.xsd"/>
```

When the schema processor traverses a URI reference, `CatalogResolver` or an appropriate catalog configuration can direct it to the local XSD. XML Catalog **does not replace** `SchemaFactory` or `Validator`: they remain responsible for building the schema and validating XML.

## 7. Lookup Flow, Precedence, and Failure Modes

When processing a `systemId`/`publicId`/URI, the resolver follows the corresponding rules: it checks the **`system`** group first (`system`, `rewriteSystem`, `systemSuffix`); next it may check **`public`** if `prefer` allows; finally it may check **`uri`** entries. If the primary catalog does not match, the resolver can traverse delegated catalogs, `nextCatalog`, or alternative catalogs. Once a match is found, subsequent catalogs do not need to be tried.

Three practical points:

1. **Identifiers to match**: URL, scheme, `/` slashes, case sensitivity, and resolving relative URIs into absolute ones can all cause `system` not to match. Inspect the actual `systemId`/URI that the XML processor passes to the resolver. When base URLs vary, consider `systemSuffix` but keep its scope tight.
2. **Ordered catalog list**: the primary catalog is checked before alternative catalogs; `nextCatalog` and delegate entries affect ordering. Do not assume all mappings have equal priority.
3. **Missing mapping differs from missing target file**: a mapping may match while the local file it points to does not exist or cannot be read. Diagnose the two separately: `matchSystem(...)` only confirms that a mapped URI was found, not that parsing the target resource succeeds.

An immutable `Catalog` makes it easy to reuse a consistent configuration. If mappings need to change, update the catalog source and create a new catalog/resolver object according to the application lifecycle, rather than expecting an existing object to auto-sync file edits.

## 8. Security and Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `catalog.xml` without passing the file to `CatalogManager` or JAXP. | Processor does not know which catalog to use. | Pass the URI to `CatalogManager` or configure `Feature.FILES`. |
| Passing a file path as an invalid URL string. | URI error or catalog not found. | Use `Path.toAbsolutePath().toUri()`. |
| Using `<uri>` for a `systemId` and assuming every API uses the same lookup rules. | Unpredictable lookup; entry types and processors may differ. | Use the entry matching the role; test with the real processor. |
| Using `RESOLVE=continue` and thinking the application is offline. | May access the network or read external resources. | Prefer `strict` when fail-closed behavior is required and set external access limits. |
| Assuming `prefer=public` means ignoring `system`. | Misunderstanding mapping results. | Remember `system` is still tried first. |
| Attaching a resolver to one processor and expecting every parser in the app to use it automatically. | Other XML processing paths can still load external URIs. | Configure each relevant processor or apply JAXP configuration intentionally. |
| Treating catalog as complete XXE protection. | Risks remain from untrusted XML or loose parser configuration. | Restrict external access, enable secure processing, and disable DTDs when not required by business logic. |

**Security principle:** For untrusted XML where DTDs are not needed, the clearest approach is to configure the processor to reject DTDs/external entities. When external DTDs/XSDs **are genuinely needed**, map only to trusted, controlled resources, combined with `XMLConstants.FEATURE_SECURE_PROCESSING`, `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and appropriate JAXP limits. Never load catalogs or target files from untrusted sources; `nextCatalog`/delegate references must also be managed. If the parser allows `continue`, the catalog is not a barrier against external access.

## 9. Self-Check After the Lesson

1. Change the `systemId` URL in `article.xml` to a URL with no entry in the catalog while keeping `RESOLVE=strict`: does XML parsing still succeed? Explain the difference between a missing mapping error and an unreadable target file error.
2. Add a `<uri .../>` entry for an XSD `include`; state when to attach the resolver via `SchemaFactory.setResourceResolver(...)` and when direct catalog configuration can be used.
3. Why does `Catalog.matchSystem(id) != null` not prove the entire parse is safe? Describe the separate roles of `CatalogResolver` and `ACCESS_EXTERNAL_DTD`.

**Key takeaways:** `Catalog` holds mappings, `CatalogManager` creates catalogs/resolvers, and `CatalogResolver` performs resolution in JAXP pipelines. Always control the catalog file, target paths, and unmatched-reference policy.

## Applicable Standard References

- [Java SE — `javax.xml.catalog` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/package-summary.html)
- [Java SE — `Catalog`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/Catalog.html)
- [Java SE — `CatalogManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogManager.html)
- [Java SE — `CatalogResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html)
- [Java SE — `CatalogFeatures`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html)
- [Oracle — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)