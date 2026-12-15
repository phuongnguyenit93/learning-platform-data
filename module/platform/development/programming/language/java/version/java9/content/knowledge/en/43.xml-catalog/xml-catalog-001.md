# Mapping XML Identifiers to Application-Controlled Resources with XML Catalog (Java 9+)

## 1. The Problem: XML Referencing Resources Outside the Document

An XML document may refer to a DTD, external entity, XSD, XSLT file, or another XML document using an identifier. For example:

```xml
<!DOCTYPE invoice SYSTEM "https://schemas.example.invalid/invoice.dtd">
<invoice>&message;</invoice>
```

Here, `https://schemas.example.invalid/invoice.dtd` is a **system identifier** (`systemId`). Without an appropriate resolution mechanism, the XML processor may attempt to access that address. For applications that need reliable operation, vetted resources, or offline execution, we want to keep the identifier in the XML unchanged while **replacing where the actual content is fetched from** with a file packaged and managed by the application.

XML Catalog solves this problem with a declarative mapping list:

```text
XML references an identifier
  → SAX / DOM / StAX / Schema validator / XSLT transformer
  → CatalogResolver looks up the identifier in the catalog
  → URI of an application-controlled resource
  → XML processor reads the replacement resource
```

For example, every document using `https://schemas.example.invalid/invoice.dtd` is redirected to `resources/invoice.dtd` bundled with the application. The XML document itself **does not need to be modified**; changes to the DTD version or file location are managed in the catalog and the release package.

This serves three goals: availability (no dependency on remote servers), reproducibility (the same vetted version of a DTD/XSD/XSLT), and reducing the external resource access surface when processing XML.

## 2. Standard API Available Since Java 9 and Still Current Today

Java 9 added the `javax.xml.catalog` package to the standard `java.xml` module, implementing **OASIS XML Catalogs 1.1**. This API is built into modern JDKs, so no third-party catalog library is needed for standard JAXP scenarios.

| Component | Role |
| --- | --- |
| `Catalog` | Represents a set of mapping rules; a created catalog object is immutable. |
| `CatalogFeatures` | Configures the catalog list, precedence order, loading of additional catalogs, and behavior when no match is found. |
| `CatalogManager` | Creates `Catalog` and `CatalogResolver`. |
| `CatalogResolver` | Looks up the catalog; simultaneously implements `EntityResolver` (SAX/DOM), `XMLResolver` (StAX), `LSResourceResolver` (XSD), and `URIResolver` (XSLT). |
| `XMLConstants.USE_CATALOG` | Enables JAXP processors to use catalogs (defaults to `true` for JDK processors). |

If the application uses `module-info.java`, declare `requires java.xml;`. Running the examples with `javac`/`java` on the classpath in the hands-on section does not require a module declaration.

Distinguish between **the identifier to look up** and **the target address it maps to**:

- `systemId`: the system identifier of a DTD or external entity; usually a URL or URI.
- `publicId`: a public identifier, such as `-//Example//DTD Invoice 1.0//EN`, which may accompany `systemId` in `DOCTYPE PUBLIC`.
- URI/href: commonly seen in `xsd:include`, `xsd:import`, `xsl:include`, `xsl:import`, and certain XSLT resource sources.
- Target URI: the location of the application-controlled resource, e.g. `resources/invoice.dtd`; when relative, it is resolved against the catalog's URI or the appropriate `xml:base`.

**XML Catalog does not automatically download, vet, or update resources.** The application must proactively include trusted DTD/XSD/XSLT copies in the deployment package and ensure target URIs are actually readable.

## 3. Declaring Mappings in an XML Catalog File

A catalog file uses the standard namespace `urn:oasis:names:tc:entity:xmlns:xml:catalog`. Below is an example illustrating several types of identifiers (each target URI must point to a file the application actually provides):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system
        systemId="https://schemas.example.invalid/invoice.dtd"
        uri="resources/invoice.dtd"/>

    <public
        publicId="-//Example//DTD Invoice 1.0//EN"
        uri="resources/invoice.dtd"/>

    <uri
        name="https://schemas.example.invalid/xsd/invoice-v1.xsd"
        uri="resources/invoice-v1.xsd"/>

    <uri
        name="https://schemas.example.invalid/xslt/common.xsl"
        uri="resources/common.xsl"/>
</catalog>
```

- `<system>` matches the `systemId` of a DTD or external entity.
- `<public>` matches a `publicId`. When XML declares both `PUBLIC` and `SYSTEM`, the resolver still tries `system` mappings first; the `prefer` setting determines whether `public` is consulted after `system` fails to match.
- `<uri>` matches a URI/href, suitable for resolving XSD, XSLT, XInclude, or other URI resources. Java's `CatalogResolver` can also perform `uri`-style lookups for an unmapped `systemId`.
- Relative target URIs such as `resources/invoice.dtd` are resolved relative to the location of the `catalog.xml` file itself, **not relative to the current working directory by default**.

For a group of URIs sharing a common prefix, you can use `rewriteURI` or `rewriteSystem`; for example:

```xml
<rewriteURI
    uriStartString="https://schemas.example.invalid/xsd/"
    rewritePrefix="resources/xsd/"/>
```

When encountering `https://schemas.example.invalid/xsd/customer.xsd`, this rule replaces the prefix with `resources/xsd/` to point to `resources/xsd/customer.xsd` (if present). Prefix rules are useful when there are many resources under the same namespace, but you must **keep the prefix narrow enough** so unrelated URIs are not mapped by mistake. There are also `systemSuffix`, `uriSuffix`, and `nextCatalog`; use them only when there is a specific management need, because exact mappings are easier to control and test.

**Lookup order:** within the current catalog, the resolver checks the `system` group (`system`, `rewriteSystem`, `systemSuffix`); if appropriate according to `prefer`, it checks `public`; next comes the `uri` group (`uri`, `rewriteURI`, `uriSuffix`). Only then are delegated or next catalogs checked if no match was found. For prefix/suffix rules of the same kind, match length also affects the result according to the standard. Do not rely on the line order in XML to guess which rule wins.

## 4. Complete Example: Mapping a DTD to an Application File

The following example runs directly on **Java 17+** (and also works on newer JDKs). To make the result easy to observe, the DTD defines a `message` entity; the XML references a dummy URL under the `.invalid` domain, while the catalog redirects it to a local file. Thus, the output only appears when the local DTD is actually read.

Create the directory and four files as follows:

```text
xml-catalog-demo/
├── CatalogDemo.java
├── catalog.xml
├── invoice.xml
└── resources/
    └── invoice.dtd
```

**File `catalog.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system systemId="https://schemas.example.invalid/invoice.dtd"
            uri="resources/invoice.dtd"/>
</catalog>
```

**File `resources/invoice.dtd`:**

```dtd
<!ELEMENT invoice (#PCDATA)>
<!ENTITY message "Resolved via XML Catalog">
```

**File `invoice.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE invoice SYSTEM "https://schemas.example.invalid/invoice.dtd">
<invoice>&message;</invoice>
```

**File `CatalogDemo.java`:**

```java
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilderFactory;
import java.nio.file.Path;
import org.w3c.dom.Document;

public class CatalogDemo {
    public static void main(String[] args) throws Exception {
        Path catalogFile = Path.of("catalog.xml").toAbsolutePath();

        CatalogFeatures features = CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.RESOLVE, "strict")
                .build();

        CatalogResolver resolver =
                CatalogManager.catalogResolver(features, catalogFile.toUri());

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        var builder = factory.newDocumentBuilder();
        builder.setEntityResolver(resolver);

        Document document =
                builder.parse(Path.of("invoice.xml").toFile());

        System.out.println(
                document.getDocumentElement().getTextContent().trim()
        );
    }
}
```

Open a terminal in the `xml-catalog-demo` directory and run:

```bash
javac -encoding UTF-8 CatalogDemo.java
java CatalogDemo
```

Exact stdout output:

```text
Resolved via XML Catalog
```

Step-by-step explanation:

1. `Path.of("catalog.xml").toAbsolutePath().toUri()` creates an absolute `file:` URI for the catalog; the API requires a valid catalog URI, not an arbitrary filename string.
2. `CatalogFeatures.builder()` sets `RESOLVE=strict` so an unmapped identifier triggers an error instead of silently falling back to another source.
3. `CatalogManager.catalogResolver(...)` reads the catalog and builds the resolver.
4. `builder.setEntityResolver(resolver)` attaches the resolver to DOM. When encountering `SYSTEM "https://schemas.example.invalid/invoice.dtd"`, DOM uses the `system` mapping to `resources/invoice.dtd`.
5. The parser reads the `message` definition from the local DTD; `getTextContent()` returns `Resolved via XML Catalog`. No access to `https://schemas.example.invalid/....` is needed.
6. `ACCESS_EXTERNAL_DTD=""` prevents the parser from opening external DTDs via the default access mechanism; sources explicitly provided by the resolver are still used. `FEATURE_SECURE_PROCESSING` adds XML processing limits, but does not replace external access restrictions.

This is a **complete Java program**, not pseudocode. The sample above was compiled and run with OpenJDK 24; Java 17+ provides all the APIs and syntax used by the example.

## 5. Two Ways to Connect Catalog to JAXP

### 5.1. Attaching `CatalogResolver` Directly (as in the Example)

```java
CatalogResolver resolver = CatalogManager.catalogResolver(
        CatalogFeatures.defaults(), catalogFile.toUri());

var builder = DocumentBuilderFactory.newInstance()
        .newDocumentBuilder();
builder.setEntityResolver(resolver);
```

This is an **illustrative snippet**, assuming `catalogFile` is already a valid `Path`. The advantage is a clear configuration scope: the resolver only serves the processor it is attached to. You can also use the same resolver on APIs supporting the corresponding interfaces, such as `XMLInputFactory.setXMLResolver`, `SchemaFactory.setResourceResolver`, or `Transformer.setURIResolver`.

### 5.2. Letting JDK Processors Use the Catalog Automatically

For DOM, you can set the `FILES` attribute on the factory without manually creating a `CatalogResolver`:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setAttribute(
        CatalogFeatures.Feature.FILES.getPropertyName(),
        catalogFile.toUri().toString()
);
factory.setAttribute(
        CatalogFeatures.Feature.RESOLVE.getPropertyName(),
        "strict"
);
var builder = factory.newDocumentBuilder();
```

This is an **illustrative snippet**; `catalogFile` is a `Path` and `CatalogFeatures` and `DocumentBuilderFactory` must be imported. When JAXP processes an external reference and no custom resolver resolves it first, the JDK processor looks up the configured catalog. `XMLConstants.USE_CATALOG` is enabled by default in JDK processors; if it was previously disabled, it must be re-enabled.

Corresponding configuration points in other APIs:

| Use Case | Catalog Attachment Point |
| --- | --- |
| DOM | `DocumentBuilderFactory.setAttribute(FILES, catalogUri)` or `DocumentBuilder.setEntityResolver(resolver)` |
| SAX | `SAXParser.setProperty(FILES, catalogUri)` or `XMLReader.setEntityResolver(resolver)` |
| StAX | `XMLInputFactory.setProperty(FILES, catalogUri)` or `setXMLResolver(resolver)` |
| XSD `include`/`import` | `SchemaFactory.setProperty(FILES, catalogUri)` or `setResourceResolver(resolver)` |
| XSLT `include`/`import` | `TransformerFactory.setAttribute(FILES, catalogUri)` or attach the appropriate `URIResolver` |

`FILES` in the table is the property name obtained from `CatalogFeatures.Feature.FILES.getPropertyName()`. Some third-party XML libraries may have their own behavior and configuration mechanisms; this table describes JDK JAXP processors.

To configure the entire JVM, you can use startup options (replace the example URI with an actual `file:` URI):

```bash
java -Djavax.xml.catalog.files=file:///opt/app/catalog.xml -Djavax.xml.catalog.resolve=strict CatalogDemo
```

JVM-wide configuration is not required; in applications with multiple processors having different needs, configuring each factory/processor individually is easier to control. When `FILES` contains multiple absolute catalog URIs, separate them with a semicolon (`;`), as specified by the API; do not use a comma.

## 6. Options That Directly Affect Mapping

| `CatalogFeatures.Feature` | Notable Values | Practical Meaning |
| --- | --- | --- |
| `FILES` | Absolute catalog URI(s), multiple URIs separated by `;` | Source of the rule list. The first URI is the main catalog. |
| `PREFER` | `public` (default), `system` | `system` is always tried first; `public` allows checking `publicId` when `systemId` does not match. With `system`, `public` is not checked if a system ID is present. |
| `DEFER` | `true` (default), `false` | Defers reading additional catalogs until needed or loads them eagerly; does not determine whether the target URI itself is trusted. |
| `RESOLVE` | `strict` (default), `continue`, `ignore` | How to react when no mapping is found. |

Specifically for `RESOLVE`:

- `strict`: throws `CatalogException` when no mapping is found; suitable when the allowed resource list must be strictly controlled.
- `continue`: hands control back to the processor's default mechanism. Without external access restrictions, processing may reach the network or unintended files.
- `ignore`: depending on the API, may ignore the reference (such as SAX) or behave almost like `continue` (such as StAX/`LSResourceResolver`). Do not treat `ignore` as a security boundary that applies uniformly across all parsers.

**Note on configuration precedence:** settings applied directly on a factory/processor usually take precedence over system properties and JAXP configuration files; attributes declared directly inside the catalog or `group` have their own precedence rules per the standard/API. Therefore, keep configuration centralized and avoid setting conflicting values across multiple sources at once.

## 7. Designing Safely with Application-Controlled Resources

Catalog is a **mapping mechanism**, not a complete security filter. For XML from untrusted sources, determine up front whether DTDs/external entities are truly needed.

- **DTD not needed:** disable `DOCTYPE` or external entity processing using appropriate parser settings. In that case, a catalog for DTDs does not need to be used.
- **A vetted set of DTD/XSD/XSLT is needed:** keep resources in a version-controlled artifact/directory, declare exact mappings, use `RESOLVE=strict`, and block unauthorized external access.
- **Restrict external access channels:** on DOM/SAX, consider `XMLConstants.ACCESS_EXTERNAL_DTD`; for validation, also use `ACCESS_EXTERNAL_SCHEMA`; for XSLT, use `ACCESS_EXTERNAL_STYLESHEET`. An empty string forbids default protocols for the corresponding resource type. Test in practice because attaching a manual resolver can supply resources outside protocol-restriction mechanisms.
- **Limit processing resources:** enable `FEATURE_SECURE_PROCESSING` and configure appropriate entity/size limits; even a DTD inside the catalog containing entity expansion structures can still be dangerous.
- **Control target URIs:** map only to trusted directories, versions, and files. Avoid overly broad `rewrite` rules; never build a catalog from user input and allow it to point arbitrarily to `file:`, `http:`, or `jar:`.
- **Packaging:** `Path.of("catalog.xml")` in the example assumes the file is on the filesystem. When packaging inside a JAR/container, obtain a valid URI with a protocol supported by the processor and ensure relative target URIs are actually accessible; do not assume a resource inside a JAR is a `Path` on disk.

An important safety test: replace `systemId` in `invoice.xml` with another URL not present in the catalog. With `RESOLVE=strict`, parsing must **fail**; it must not automatically download the new URL. This is the "fail closed" test of the mapping policy.

## 8. Diagnosing Common Errors

| Symptom | Common Cause | How to Verify / Fix |
| --- | --- | --- |
| `CatalogException`, mapping not found | Input `systemId`/`publicId`/URI does not match exactly; wrong `prefer` | Print/log the identifier the parser actually requests; compare with `systemId`/`publicId`/`name` in the catalog. |
| Relative URI does not match | The parser normalized the reference against a base URI into an absolute URI | Declare the actual URI or use `systemSuffix`/`uriSuffix` with a clear scope. |
| Rule matched but file cannot be read | Target `uri` is relative to the catalog's location, or the file is missing when packaged | Check the resolved target URI, file read permissions, and artifact structure. |
| Parser still accesses the network | Set to `continue`, missing mapping, catalog not enabled, or custom resolver returns `null` | Verify catalog configuration; use `strict` and appropriate `ACCESS_EXTERNAL_*` attributes. |
| Catalog is not used | `XMLConstants.USE_CATALOG=false`, wrong namespace, using a different parser, or a custom resolver handled it first | Check the actual processor, namespace, and resolver order. |
| XML errors after mapping | Local DTD/XSD/XSLT is incompatible with the document or processing limits are too tight | Pin resource versions, inspect contents, and read detailed parser errors. |

When debugging, start with **one catalog, one identifier, and `strict`**; expand to multiple catalogs or prefix rules only after basic mapping works. Never temporarily disable external access controls in environments processing untrusted data.

## 9. Application Scenario and Key Takeaways

Suppose an application reads XML invoices from a partner. The partner sends documents with `DOCTYPE SYSTEM "https://schemas.example.invalid/invoice.dtd"`. This DTD has been vetted by the development team and stored as `resources/invoice.dtd` at a fixed version. The catalog holds a `system` rule from the partner's identifier to the local file; the parser has the resolver configured and is prevented from accessing arbitrary DTDs. When the partner changes the identifier or moves to a new DTD version, the development team updates the catalog, and the vetted file is tested together with the release. XML data keeps its standard identifier without requiring an Internet connection.

Check yourself with three questions: (1) **which identifier** does the parser request after resolving the base URI? (2) **which file** does the catalog map that identifier to, and who manages that file's version? (3) if **no mapping exists**, does the application fail or is any external access path still open? Answering all three accurately confirms that mapping is under the application's control.

## Official References

- Oracle Java SE Core Libraries — [XML Catalog API](https://docs.oracle.com/en/java/javase/25/core/xml-catalog-api1.html) and [Use Catalog with XML Processors](https://docs.oracle.com/en/java/javase/25/core/use-catalog-xml-processors.html).
- Java SE API — [CatalogFeatures](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html), [CatalogResolver](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html), [javax.xml.catalog (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/package-summary.html).
- Oracle — [JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html).