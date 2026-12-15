# Mapping Public Identifiers, System Identifiers, and URIs with XML Catalog (Java 9+)

XML Catalog is a table mapping **XML resource identifiers** to an alternative location, usually a file packaged with the application. Since Java 9, the JDK provides the standard `javax.xml.catalog` API in the `java.xml` module. This API remains available in modern Java versions and is supported by JDK XML processors. The topic here is **how the three identifier types are recognized, matched, and prioritized during resolution**, not how to modify XML content.

After this lesson, you will be able to read a `DOCTYPE` declaration or XSD/XSLT reference, determine whether to write a `public`, `system`, or `uri` entry, explain why a particular entry is selected, and configure the resolver in Java.

## 1. Why Is Mapping Needed?

An XML file may reference external resources: DTDs, external entities, XSDs via `xs:include`/`xs:import`, or XSLTs via `xsl:include`/`xsl:import`. The address appearing in the document might be a URL specified by a partner, whereas the application wants to use a controlled copy in its deployment directory.

For example, the XML states:

```xml
<!DOCTYPE report PUBLIC "-//EXAMPLE//DTD Report 1.0//EN"
                        "https://example.invalid/report.dtd">
<report>&where;</report>
```

Instead of accessing the URL in `DOCTYPE`, the catalog can point the resolver to `system.dtd` right next to the application. The string `https://example.invalid/report.dtd` here is **the identifier used for lookup**; a running server at that address is not required. Catalog decouples the resource name referenced by the XML from where the resource is actually stored.

Practical benefits: reliable offline operation, reproducible builds, reduced network dependency, version control of DTD/XSD/XSLT files, and avoiding unwanted resource downloads. Catalog only applies to references that the processor actually passes through the resolution mechanism; merely having a catalog file does not block all connections.

## 2. Three Identifiers: How Do They Differ?

| Concept | Where It Appears | Example | Primary Mapping Entry |
| --- | --- | --- | --- |
| **Public identifier** (`publicId`) | String after the `PUBLIC` keyword in a DTD/entity | `-//EXAMPLE//DTD Report 1.0//EN` | `<public publicId="..." uri="..."/>` |
| **System identifier** (`systemId`) | URI after `SYSTEM`, or the second URI after `PUBLIC` | `https://example.invalid/report.dtd` | `<system systemId="..." uri="..."/>` |
| **URI reference** | `href`/`schemaLocation`/other resource address in XML | `https://example.invalid/report.xsd` | `<uri name="..." uri="..."/>` |

A **public identifier** is a conventional public name, not a download address. A **system identifier** is a URI referencing an entity, and may be relative or absolute. With `DOCTYPE ... PUBLIC "P" "S"`, the XML provides **both P and S**, not just P. A **URI reference** is a string identifying another resource, common in XSD/XSLT.

Distinguish the two attributes of a catalog entry: `systemId`/`publicId`/`name` is the **lookup key**, whereas `uri` is the **replacement target**. Do not confuse `<uri name="...">` with the `uri="..."` attribute on `<system>` and `<public>` entries.

XSD example:

```xml
<xs:import xmlns:xs="http://www.w3.org/2001/XMLSchema"
           namespace="urn:example:types"
           schemaLocation="https://example.invalid/schemas/types.xsd"/>
```

Here `schemaLocation` holds **the URI of the resource to load**; `namespace="urn:example:types"` identifies the schema's namespace. A namespace URI does not necessarily point to a downloadable file, so do not assume it is an address to rewrite. Map the value the processor actually asks to look up (in this example, `schemaLocation`).

## 3. Creating a Valid OASIS XML Catalogs 1.1 Catalog

File `catalog.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
         prefer="public">
  <system systemId="https://example.invalid/report.dtd"
          uri="dtd/system.dtd"/>

  <public publicId="-//EXAMPLE//DTD Report 1.0//EN"
          uri="dtd/public.dtd"/>

  <uri name="https://example.invalid/report.xsd"
       uri="xsd/report.xsd"/>

  <uri name="https://example.invalid/xslt/common.xsl"
       uri="xslt/common.xsl"/>
</catalog>
```

Example directory structure:

```text
project/
├── catalog.xml
├── dtd/
│   ├── system.dtd
│   └── public.dtd
├── xsd/
│   └── report.xsd
└── xslt/
    └── common.xsl
```

Points to remember:

- The root element must belong to the `urn:oasis:names:tc:entity:xmlns:xml:catalog` namespace. Omitting this namespace is a common mistake that prevents the catalog from being recognized properly.
- Each entry says: **when seeing key X, use URI Y**. `uri="dtd/system.dtd"` is a relative path, resolved against the catalog's base URI (or `xml:base` if declared). It does not depend on the current working directory the way regular file paths do.
- `prefer="public"` allows using the public identifier when no suitable system mapping exists; it **does not** mean public takes precedence over a matching system entry.
- Names, letter casing, hyphens, `/` slashes, URI encoding, and paths must match according to catalog rules. Do not rely on "close enough" matches or guess filenames.
- In real projects, place the catalog and copies of DTD/XSD/XSLT in the same deployment resources; manage the contents of these files like a versioned dependency.

## 4. Selection Mechanism Between System, Public, and URI

A JDK `CatalogResolver` receives a reference from the XML processor, queries the current catalog, and only then consults delegated or fallback catalogs if needed. For a reference with a `systemId` and possibly a `publicId`, the main order is:

1. **System:** look for an exact `system` match, then applicable `rewriteSystem`/`systemSuffix` mechanisms. If found, stop; the corresponding `public` entry is not chosen.
2. **Public:** if system was not found and the `prefer` policy allows it (usually `public`, which is also the default), try `public`/`delegatePublic` by `publicId`.
3. **URI:** if still not found, the Java resolver may try `uri`/`rewriteURI`/`uriSuffix` entries for the queried URI or `systemId`. For `URIResolver`-style calls (such as XSLT references), `href` is the primary input.
4. **No result:** apply the `resolve` policy: `strict`, `continue`, or `ignore` (Section 8).

Mechanisms such as `delegateSystem`/`delegateURI`, `delegatePublic`, and `nextCatalog` allow querying additional catalogs. The specific step ordering follows rules by entry type, catalog group, and prefix/suffix length; do not infer from XML line order that the first line always wins. A result already found in the primary catalog does not trigger searching fallback catalogs.

**Two easily confused scenarios:**

| Input Reference | Existing Entries | Result |
| --- | --- | --- |
| `PUBLIC "P" "S"` | Both `system(S)` and `public(P)` exist | **system(S)** wins |
| `PUBLIC "P" "S2"` | No `system(S2)`; `public(P)` exists and `prefer=public` | **public(P)** is selected |
| `SYSTEM "S"` | `system(S)` exists, no `publicId` | **system(S)** is selected |
| An `href` or `schemaLocation` is `U` | `uri(name=U)` exists | **uri(U)** can be selected when that XML component is routed through the catalog |

The value `prefer="system"` has a different meaning: when the reference has a system identifier, the resolver does not use public fallback just because system did not match; public is useful when there is no system identifier. For documents having both `PUBLIC` and `SYSTEM`, `prefer="public"` usually meets expectations more easily.

**Direct lookup APIs and the resolver API are not synonymous.** `Catalog.matchSystem(id)` only queries system-type entries; `matchPublic(id)` only queries public-type entries; `matchURI(uri)` only queries URI-type entries. They return the target URI (`String`) on match or `null` when unmatched. `CatalogResolver` combines the rules and integrates with DOM/SAX, StAX, schema validation, and XSLT.

## 5. Standalone Java 17+ Example Verifying All Three Types

The program below **creates test files in a temporary directory**, builds a catalog, invokes all three direct lookup methods, and parses two XML documents. Both DTD files declare the `where` entity with different values, making the precedence rule clearly visible. All `example.invalid` URLs are lookup keys only and require no network connection.

Save everything as `CatalogIdentifiersDemo.java`:

```java
import java.io.StringReader;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.Catalog;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.catalog.CatalogManager;
import javax.xml.catalog.CatalogResolver;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

public class CatalogIdentifiersDemo {
    private static final String PUBLIC_ID = "-//EXAMPLE//DTD Report 1.0//EN";
    private static final String SYSTEM_ID = "https://example.invalid/report.dtd";
    private static final String XSD_URI = "https://example.invalid/report.xsd";

    private static String parse(CatalogResolver resolver, String systemId)
            throws Exception {
        String xml = "<!DOCTYPE report PUBLIC \"" + PUBLIC_ID + "\" \"" + systemId
                + "\"><report>&where;</report>";

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        var builder = factory.newDocumentBuilder();
        builder.setEntityResolver(resolver);
        return builder.parse(new InputSource(new StringReader(xml)))
                .getDocumentElement().getTextContent();
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("catalog-demo-");
        Files.writeString(dir.resolve("system.dtd"), "<!ENTITY where 'SYSTEM'>\n");
        Files.writeString(dir.resolve("public.dtd"), "<!ENTITY where 'PUBLIC'>\n");
        Files.writeString(dir.resolve("report.xsd"),
                "<schema xmlns='http://www.w3.org/2001/XMLSchema'/>\n");

        Path catalogFile = dir.resolve("catalog.xml");
        Files.writeString(catalogFile, """
                <?xml version="1.0" encoding="UTF-8"?>
                <catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
                         prefer="public">
                  <system systemId="https://example.invalid/report.dtd"
                          uri="system.dtd"/>
                  <public publicId="-//EXAMPLE//DTD Report 1.0//EN"
                          uri="public.dtd"/>
                  <uri name="https://example.invalid/report.xsd"
                       uri="report.xsd"/>
                </catalog>
                """);

        CatalogFeatures features = CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.PREFER, "public")
                .with(CatalogFeatures.Feature.RESOLVE, "strict")
                .build();

        Catalog catalog = CatalogManager.catalog(features, catalogFile.toUri());
        System.out.println("system="
                + Path.of(URI.create(catalog.matchSystem(SYSTEM_ID))).getFileName());
        System.out.println("public="
                + Path.of(URI.create(catalog.matchPublic(PUBLIC_ID))).getFileName());
        System.out.println("uri="
                + Path.of(URI.create(catalog.matchURI(XSD_URI))).getFileName());

        CatalogResolver resolver = CatalogManager.catalogResolver(features,
                catalogFile.toUri());
        System.out.println("both=" + parse(resolver, SYSTEM_ID));
        System.out.println("publicFallback="
                + parse(resolver, "https://example.invalid/unlisted.dtd"));
    }
}
```

Compile and run from the directory containing the source code:

```bash
javac -encoding UTF-8 CatalogIdentifiersDemo.java
java CatalogIdentifiersDemo
```

Exact output:

```text
system=system.dtd
public=public.dtd
uri=report.xsd
both=SYSTEM
publicFallback=PUBLIC
```

**Line-by-line explanation:**

- `matchSystem` picks `system.dtd` from `systemId`; `matchPublic` independently picks `public.dtd` from `publicId`; `matchURI` picks `report.xsd` from the URI. These are three direct lookups, not XSD processing execution.
- Case `both`: the XML carries both a public ID and a system ID; the catalog has both entries. Through `CatalogResolver`, the DOM parser loads the **system** DTD, so `&where;` becomes `SYSTEM`.
- Case `publicFallback`: the system ID is changed to the unmatched `.../unlisted.dtd`; `prefer=public` allows falling back to the public ID and loading the other DTD, resulting in `PUBLIC`.
- `ACCESS_EXTERNAL_DTD=""` restricts accessing DTDs that are not resolved through controlled resources; the resolver maps to local files. This is a protection layer alongside the catalog, not the `prefer` lookup policy.

If running on Java 9–16, replace the text block syntax `"""` and `var` type inference with syntax compatible with that version; **the XML Catalog API has existed since Java 9**, while this example intentionally uses Java 17+ language features.

## 6. Integrating with XML Processors in Applications

There are two standard ways: **attach `CatalogResolver` directly** (as used in the example), or **configure the catalog location on the JDK XML processor** so the processor uses the resolver automatically. The following snippets are **integration fragments** to be placed inside a method that already has the required imports and variables, not standalone programs.

Suppose `catalogFile` is a `Path` pointing to the catalog. Obtain the absolute URI:

```java
String catalogUri = catalogFile.toAbsolutePath().toUri().toString();
String catalogProperty = CatalogFeatures.Feature.FILES.getPropertyName();
```

| Processor | Register Catalog on Object | Typical Reference Type |
| --- | --- | --- |
| DOM | `DocumentBuilderFactory.setAttribute(catalogProperty, catalogUri)` | DTD, entity |
| SAX | `SAXParser.setProperty(catalogProperty, catalogUri)` | DTD, entity |
| StAX | `XMLInputFactory.setProperty(catalogProperty, catalogUri)` | References from XML stream |
| XSD | `SchemaFactory.setProperty(catalogProperty, catalogUri)` | `xs:include`, `xs:import` |
| XSLT | `TransformerFactory.setAttribute(catalogProperty, catalogUri)` | `xsl:include`, `xsl:import` |

Example using DOM without creating a resolver manually:

```java
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setAttribute(CatalogFeatures.Feature.FILES.getPropertyName(), catalogUri);
var builder = dbf.newDocumentBuilder();
// builder.parse(xmlSource); // xmlSource is an InputSource/File supplied by the application
```

For XSD, use the corresponding API:

```java
SchemaFactory sf = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
sf.setProperty(CatalogFeatures.Feature.FILES.getPropertyName(), catalogUri);
// Schema schema = sf.newSchema(schemaFile);
```

For XSLT:

```java
TransformerFactory tf = TransformerFactory.newInstance();
tf.setAttribute(CatalogFeatures.Feature.FILES.getPropertyName(), catalogUri);
// Transformer transformer = tf.newTransformer(stylesheetSource);
```

When using an explicit resolver, the equivalent integration points are `DocumentBuilder.setEntityResolver(resolver)`, `XMLReader.setEntityResolver(resolver)`, `XMLInputFactory.setXMLResolver(resolver)`, `SchemaFactory.setResourceResolver(resolver)`, and `TransformerFactory.setURIResolver(resolver)`. Choose the configuration point matching the resource actually being loaded. Non-JDK XML processor providers may have different support mechanisms; test against the implementation actually used.

Standard options in `CatalogFeatures`:

| Feature | Values | Meaning |
| --- | --- | --- |
| `FILES` | Absolute URI(s) of one or more catalogs (separated by `;`) | Declares catalog locations |
| `PREFER` | `public` (default), `system` | Condition for public fallback lookup |
| `DEFER` | `true` (default), `false` | Defers or eagerly loads secondary catalogs |
| `RESOLVE` | `strict` (default), `continue`, `ignore` | Action when no mapping exists |

In addition to per-processor configuration, you can set the `javax.xml.catalog.files` system property with an **absolute file URI**, e.g., `-Djavax.xml.catalog.files=file:///opt/app/catalog.xml` (this path is illustrative and must be adjusted to the OS and deployment location). `XMLConstants.USE_CATALOG` is the flag enabling catalog usage on JDK processors; it is normally enabled by default when catalog configuration is present. Distinguish the user catalog's `javax.xml.catalog.resolve` from `jdk.xml.jdkcatalog.resolve` of the **JDK built-in catalog**: these are two separate settings.

## 7. Mapping When Many Names or Varying Paths Exist

With many DTDs/XSDs in the same directory, you do not have to write hundreds of `system`/`uri` entries. OASIS XML Catalog supports the following rules (add only the entries that fit your actual data):

```xml
<rewriteSystem systemIdStartString="https://example.invalid/dtd/"
               rewritePrefix="dtd/"/>
<systemSuffix systemIdSuffix="/common.dtd" uri="dtd/common.dtd"/>

<rewriteURI uriStartString="https://example.invalid/schemas/"
            rewritePrefix="xsd/"/>
<uriSuffix uriSuffix="/shared.xsd" uri="xsd/shared.xsd"/>
```

- `rewriteSystem`/`rewriteURI` replaces the matching URI prefix with `rewritePrefix`; the remaining suffix is appended to determine the target. If multiple prefixes match, the **longest matching prefix** wins.
- `systemSuffix`/`uriSuffix` matches the URI tail; if multiple suffixes match, the **longest matching suffix** wins. Suffix rules are useful when a parser resolves a relative `common.dtd` into an absolute URI with varying base paths, though name collisions are easy if every project has a `common.dtd`.
- `delegateSystem`, `delegatePublic`, and `delegateURI` hand off work to another catalog; `nextCatalog` adds a fallback catalog. Use them when organizing multiple independent schema packages; they are unnecessary for a handful of simple mappings.
- `xml:base` on `catalog`/`group` adjusts the base URI for relative targets. When moving a catalog to a new location, re-verify target URIs and file packaging.

Rewrite and suffix entries also follow resolver ordering and precedence; an exact `system` mapping usually resolves the resource directly before general rules are needed. Avoid creating broad rules that redirect URIs from untrusted sources to unintended resources.

## 8. Catalog Misses, Error Handling, and Safety

If no mapping exists, `RESOLVE` determines the behavior of `CatalogResolver`:

- **`strict`:** throws `CatalogException` when the resource cannot be found. Suitable when the application requires every external reference to be declared and does not want silent fallback.
- **`continue`:** returns control to the XML processor to continue normal resolution; if the external access policy allows, it may try the original URI.
- **`ignore`:** requests skipping the reference in APIs that support it. Do not assume every resolver can skip: in StAX `XMLResolver` and DOM LS `LSResourceResolver`, `ignore` behavior may be equivalent to `continue`.

**Catalog does not replace XML security measures.** When handling untrusted data, determine whether external DTDs/entities are truly needed; if not, disable them via the appropriate parser API. If needed, map only to controlled resources, prefer `strict` when all references must be in the catalog, enable secure processing, and restrict external access protocols via:

- `XMLConstants.FEATURE_SECURE_PROCESSING` on factories that support it.
- `XMLConstants.ACCESS_EXTERNAL_DTD` for DTDs/entities.
- `XMLConstants.ACCESS_EXTERNAL_SCHEMA` for schemas.
- `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` for stylesheets.

An empty value `""` for external access properties usually means no external protocols are allowed; a list such as `"file"` allows only that protocol when needed. Check the specific configuration of DOM/SAX/StAX/XSD/XSLT; restriction mechanisms across them are not completely uniform. In particular, **`continue` does not mean "no network usage"**, and an incorrect mapping or missing target file can still cause parsing errors.

## 9. Diagnosing Common Errors

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Parser still looks up the URL on the network | Catalog not registered, lookup URI mismatch, or using `continue` | Verify `CatalogFeatures.Feature.FILES`, attached resolver, and miss policy |
| `public` entry exists, but another DTD is selected | A `system` entry matches; system beats public | Inspect **both** values in `DOCTYPE PUBLIC "P" "S"` |
| `public` is not chosen when system misses | `prefer=system` or the actual `publicId` differs | Check exact public ID spelling and `prefer=public` |
| `systemId` looks right but does not match | Parser normalized a relative path into an absolute URI | Log the actual system ID; use a narrowly scoped `systemSuffix` if appropriate |
| Catalog is valid XML but does not work | Wrong catalog namespace, non-absolute catalog URI, or invalid entry syntax | Compare against standard namespace, use `Path.toUri()`, check `matchSystem`/`matchPublic`/`matchURI` |
| Matches, yet still reports failure to load file | Target URI relative to wrong base, file not packaged, or missing read permission | Check `xml:base`, path relative to catalog location, file existence, and access permissions |
| XSD import or XSLT include is unmapped | Mapping namespace instead of `schemaLocation`/`href`, or configuring the wrong parser | Identify the real lookup value and configure the corresponding `SchemaFactory`/`TransformerFactory` |

A concise debugging workflow: (1) log the actual `publicId`, `systemId`, or `href`; (2) test `Catalog.matchXxx(...)` for each corresponding type; (3) determine precedence rules with `prefer`; (4) check the absolute target URI after base resolution; (5) check the `RESOLVE` policy, external access, and XML processor.

## 10. Self-Check

**Exercise 1.** An XML has `PUBLIC "P" "S"`; the catalog contains both `system(S) -> a.dtd` and `public(P) -> b.dtd`; `prefer=public`. Which file is chosen? **Answer:** `a.dtd`, because there is a system match.

**Exercise 2.** Keep the same public ID, but change the system ID to an unmatched `S2`; `prefer=public`. Which file? **Answer:** `b.dtd` if the public entry matches and the resource exists.

**Exercise 3.** An `xs:include schemaLocation="https://example.invalid/schemas/common.xsd"` needs a local copy. Which entry expresses this most directly? **Answer:** `<uri name="https://example.invalid/schemas/common.xsd" uri="xsd/common.xsd"/>`; configure the catalog on the XSD processing component. Do not use the namespace URI as the key unless that is actually the URI the resolver looks up.

**Exercise 4.** A `systemId="common.dtd"` entry fails to match when the parser passes `file:/data/input/common.dtd`. How to fix it? **Answer:** prefer using an absolute `systemId` key matching the real URI, or consider a sufficiently specific `systemSuffix`; do not edit the source XML merely to mask a base configuration issue.

## Supported References

- [JDK 26 — `javax.xml.catalog` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/package-summary.html): standard API introduced in Java 9.
- [JDK 26 — `Catalog`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/Catalog.html): entry types and matching rules.
- [JDK 26 — `CatalogResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/catalog/CatalogResolver.html): lookup order and behavior when unmatched.
- [JDK 21 — Use Catalog with XML Processors](https://docs.oracle.com/en/java/javase/21/core/use-catalog-xml-processors.html): DOM/SAX/StAX/XSD/XSLT configuration examples still applicable in modern Java.
- [JDK 26 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): secure processing and restricting external resource access.

Key takeaway to apply: **identify the exact key type the parser sends, write a mapping to a real target URI, understand that system matches are checked before public fallback, then verify miss behavior and external access policy.**