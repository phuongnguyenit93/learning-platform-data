# Local Resources and Offline XML Processing with XML Catalog (Java 9+)

## Goal

After this lesson, you will be able to explain why an XML document stored locally can still cause an application to access the network, map those external references to local resources using **XML Catalog**, configure JAXP in Java 9 and later, and test **offline, fail-closed** mode. The content uses the standard `javax.xml.catalog` and `javax.xml.parsers` APIs in the `java.xml` module, still supported in modern JDKs.

## 1. Why Are Local Resources Needed?

An XML document can reference other components using network addresses, such as:

- DTDs or external entities via `<!DOCTYPE ... SYSTEM "https://...">`;
- XSDs via `schemaLocation`, `xs:include`, `xs:import`;
- XSLTs via `xsl:include`, `xsl:import`, or the `document()` function;
- XInclude if the application explicitly enables XInclude processing.

If the XML processor looks up the resource at the original address, parsing, schema validation, or transformation may fail when offline. Results may also depend on the content hosted on the external server at runtime.

An **XML Catalog** is a set of rules mapping an external identifier (system ID, public ID, or URI) to another resource, usually a controlled local copy. Catalog does not download or generate copies itself: the application must provide the dependent DTD, XSD, XSLT, or XML files beforehand.

```text
XML / XSD / XSLT
      |
      v
Java JAXP Processor
      |
      v
XML Catalog: look up external identifier
      |                         \
      | match                   \ no match, resolve=strict
      v                           v
Local DTD/XSD/XSLT             Controlled error
      |
      v
Parse / validate / transform without fetching resources from the network
```

Distinguish two concepts: **XML Catalog decides where a reference is resolved**; **JAXP external access restrictions decide which protocols are allowed if the processor tries to fetch a resource itself**. Secure configurations typically combine both.

## 2. Current Components of XML Catalog

Since Java 9, the JDK provides the `javax.xml.catalog` package in `java.xml`, supporting the OASIS XML Catalog 1.1 standard:

| Component | Role |
| --- | --- |
| `Catalog` | Immutable set of mapping entries, queried by identifier. |
| `CatalogFeatures` / `CatalogFeatures.Feature` | Configures the catalog list and behavior when no match is found. |
| `CatalogManager` | Creates `Catalog` or `CatalogResolver`. |
| `CatalogResolver` | Resolver usable with SAX, StAX, DOM/Schema Validation, and XSLT via their respective resolver interfaces. |

An XML catalog uses the standard namespace `urn:oasis:names:tc:entity:xmlns:xml:catalog`. Common entries:

| Catalog Entry | Suited For | Meaning |
| --- | --- | --- |
| `<system systemId="..." uri="..."/>` | DTD / external entity with system ID | Maps a system ID exactly to a target URI. |
| `<public publicId="..." uri="..."/>` | DTD with public ID | Maps a public ID; system/public selection rules follow the Catalog standard. |
| `<uri name="..." uri="..."/>` | XSD include/import, XSLT include/import, URI references | Maps a URI exactly. |
| `<rewriteSystem .../>`, `<rewriteURI .../>` | Resource sets with a stable URI prefix | Replaces the identifier prefix with a target prefix. |
| `<nextCatalog catalog="..."/>` | Splitting catalogs into groups | Queries an additional catalog when needed. |

For example, `uri="local/note.dtd"` is a path **relative to the location of the catalog file** (or `xml:base` if set), not relative to the Java working directory by default. External identifiers must match exact characters, protocol, and path; `https://...` differs from `http://...`.

## 3. Complete Runnable Example: Reading XML and DTD Completely Locally

The example uses an XML declaring a DTD at a hypothetical HTTPS address. The actual DTD resides in the `local` directory. The DTD itself declares the `offline` entity; if the DTD cannot be loaded, the program cannot produce the expected output.

Create the structure:

```text
offline-xml/
├── OfflineCatalogDemo.java
├── catalog.xml
├── note.xml
└── local/
    └── note.dtd
```

**File `catalog.xml`** — maps the system ID from the XML document to the DTD bundled with the application:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system
        systemId="https://schemas.example.invalid/note.dtd"
        uri="local/note.dtd"/>
</catalog>
```

**File `local/note.dtd`** — pre-prepared local resource:

```dtd
<!ELEMENT note (#PCDATA)>
<!ENTITY offline "Offline OK">
```

**File `note.xml`** — still references the external URL; no need to edit this URL to run offline:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note SYSTEM "https://schemas.example.invalid/note.dtd">
<note>&offline;</note>
```

**File `OfflineCatalogDemo.java`** — standalone Java 17+ program using standard APIs:

```java
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public class OfflineCatalogDemo {
    public static void main(String[] args) throws Exception {
        Path catalogFile = Path.of("catalog.xml").toAbsolutePath();
        Path xmlFile = Path.of("note.xml").toAbsolutePath();

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(XMLConstants.USE_CATALOG, true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

        // JAXP uses the Catalog to replace the DTD URL with the local file.
        factory.setAttribute(
                CatalogFeatures.Feature.FILES.getPropertyName(),
                catalogFile.toUri().toString());
        factory.setAttribute(
                CatalogFeatures.Feature.RESOLVE.getPropertyName(), "strict");

        // Do not allow the parser to access external DTDs/XSDs on its own.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Document document = factory.newDocumentBuilder()
                .parse(xmlFile.toFile());

        System.out.println(
                document.getDocumentElement().getTextContent().trim());
    }
}
```

Open a terminal in the `offline-xml` directory (with JDK 17 or later installed):

```sh
javac -encoding UTF-8 OfflineCatalogDemo.java
java OfflineCatalogDemo
```

Exact output:

```text
Offline OK
```

**Output explanation:** JAXP encounters system ID `https://schemas.example.invalid/note.dtd` in the DOCTYPE; Catalog points to `local/note.dtd` and the parser reads the `&offline;` declaration from that file. `ACCESS_EXTERNAL_DTD=""` blocks external access paths if the parser attempts to fetch the DTD itself. Thus, the example requires neither DNS nor HTTP access; this execution flow was verified on OpenJDK 24, while the code uses only APIs available since Java 9 and Java 17-compatible syntax.

Configuration points to understand:

1. `Path.toUri().toString()` produces an OS-appropriate absolute catalog URI; do not pass an arbitrary relative path to `javax.xml.catalog.files`.
2. `XMLConstants.USE_CATALOG` is the feature enabling the processor to use catalogs (enabled by default in the JDK; set explicitly in the example).
3. `CatalogFeatures.Feature.RESOLVE = "strict"` causes unmatched references to raise an error instead of silently falling back to the network.
4. `FEATURE_SECURE_PROCESSING` applies XML processing limits, while `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` lock down automatic access to external resources.
5. `DocumentBuilderFactory` only creates the parser; in a real application, keep configuration consistent on the exact factories/processors actually reading XML.

## 4. Using Catalog for XSD, XSLT, and Multiple Resources

Catalog is not limited to DTDs. For an XSD with a dependency:

```xml
<xs:include xmlns:xs="http://www.w3.org/2001/XMLSchema"
            schemaLocation="https://schemas.example.invalid/xsd/common.xsd"/>
```

You can place `common.xsd` under `local/xsd/` and add the following entry to the catalog:

```xml
<uri name="https://schemas.example.invalid/xsd/common.xsd"
     uri="local/xsd/common.xsd"/>
```

For `xsl:include href="https://schemas.example.invalid/xsl/common.xsl"`, use a matching `uri` entry pointing to the local XSLT file. When many URIs share a controlled prefix, you can use:

```xml
<rewriteURI uriStartString="https://schemas.example.invalid/xsd/"
            rewritePrefix="local/xsd/"/>
```

The snippets in this section are **configuration fragments** to insert into the body of an existing XML catalog, not standalone XML files. Exact rules are generally easier to audit than prefix-rewriting rules; use `rewriteURI` only for trusted URI scopes and ensure the target directory contains all required resources.

The application must configure Catalog at the exact JAXP point handling the reference:

| Task | Common Configuration Point in JDK |
| --- | --- |
| DOM | `DocumentBuilderFactory.setAttribute(FILES, catalogUri)` or `DocumentBuilder.setEntityResolver(...)` |
| SAX | `SAXParser.setProperty(FILES, catalogUri)` or `XMLReader.setEntityResolver(...)` |
| StAX | `XMLInputFactory.setProperty(FILES, catalogUri)` or `setXMLResolver(...)` |
| XSD validation | `SchemaFactory.setProperty(FILES, catalogUri)` or `setResourceResolver(...)` |
| XSLT transform | `TransformerFactory.setAttribute(FILES, catalogUri)` or `Transformer.setURIResolver(...)` |

In the table above, `FILES` is `CatalogFeatures.Feature.FILES.getPropertyName()` and `catalogUri` is the catalog's absolute URI. These are **illustrative integration points**, not standalone executable statements; you must create the factory/parser and apply appropriate security properties for each case. Catalog only helps locate XSDs; it **does not enable schema validation itself**. To validate, you still must use `SchemaFactory` / `Validator` or the corresponding validation settings.

If you need to create a resolver explicitly instead of relying on JAXP's default Catalog feature, the standard API can be used as follows (assuming `catalogUri` is a valid `java.net.URI`):

```java
CatalogResolver resolver = CatalogManager.catalogResolver(
        CatalogFeatures.builder()
                .with(CatalogFeatures.Feature.RESOLVE, "strict")
                .build(),
        catalogUri);
```

This snippet requires importing `javax.xml.catalog.CatalogManager`, `CatalogResolver`, and `CatalogFeatures`. Attach `resolver` to `DocumentBuilder.setEntityResolver(resolver)` or the corresponding resolver API of SAX/StAX/XSD/XSLT. An application custom resolver may take precedence over the default catalog; check resolution order if using both a custom resolver and `FILES`.

## 5. Ways to Configure Catalog When Running the Application

**Direct configuration in Java** as in Section 3 is suitable when a component needs its own resource set. This choice has a clear scope, is easy to test, and does not depend on setting global JVM properties early enough.

For applications using JDK JAXP processors that want to supply configuration at launch time, system properties can be used:

```sh
java -Djavax.xml.catalog.files=file:///absolute/path/catalog.xml -Djavax.xml.catalog.resolve=strict YourApp
```

This is a **configuration command template**; replace `YourApp` and the URI with real values, run the compiled application, and **do not simultaneously overwrite `FILES` in Java** if you want the command-line value to take effect. On Windows, use a URI like `file:///C:/path/to/catalog.xml` or generate the URI with `Path.toUri()`. A list of multiple catalogs is separated by semicolons (`;`), per the `CatalogFeatures.FILES` specification.

JAXP also supports configuration via `jaxp.properties` in the JDK's `conf` directory or an application-specified JAXP configuration file via `java.xml.config.file` on supported JDKs. For system-wide configuration, set properties **before initializing the first JAXP factory**, because when configuration is read/cached is not guaranteed to reflect mid-run changes.

| Property | Useful Value | Effect |
| --- | --- | --- |
| `javax.xml.catalog.files` | `file:///.../catalog.xml` | List of catalogs as absolute URIs. |
| `javax.xml.catalog.resolve` | `strict` | Throws `CatalogException` on miss (Catalog default). |
| `javax.xml.catalog.resolve` | `continue` | Allows the parser to continue processing as unmatched, potentially causing external access. |
| `javax.xml.catalog.resolve` | `ignore` | Skips unmatched external references; may cause missing information. |
| `javax.xml.useCatalog` | `true` | Enables Catalog usage; enabled by default in the JDK. |

For strict offline requirements, `strict` is the easiest option to verify. `continue` is unsuitable when the system must guarantee no network requests occur. `ignore` should only be used when business requirements explicitly accept skipping dependent resources.

## 6. XML Safety When Using Local Resources

**Being offline does not mean being safe from XML External Entity (XXE) attacks.** Malicious XML can still leak local files, exhaust resources via entity expansion, or trigger unexpected application behavior.

For documents requiring trusted DTDs/XSDs, apply the following together:

- Package only reviewed resources, pin versions, and verify origins; never point a catalog to arbitrary user-supplied paths.
- Enable `XMLConstants.FEATURE_SECURE_PROCESSING` and set resource limits appropriate to document sizes.
- Restrict external access, such as `XMLConstants.ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""` for parsers/validators; for XSLT use `XMLConstants.ACCESS_EXTERNAL_STYLESHEET=""` on the appropriate factory.
- Keep `resolve=strict` and test missing-mapping cases; never open `http`/`https` in `ACCESS_EXTERNAL_*` attributes just to work around a catalog error.
- Do not enable XInclude or other external-reference resolution features unless required by the problem. If XML is untrusted data and does not need DTDs, configure the parser to reject `DOCTYPE` rather than trying to handle DTDs through a catalog.

Note: `ACCESS_EXTERNAL_*` restrictions block **external access performed by JAXP itself**. Resources supplied explicitly through a trusted resolver/catalog have separate handling; this is why target paths and inputs must be controlled rather than relying on a single security flag.

## 7. Packaging for Offline Execution in Real Projects

1. **Gather all dependencies:** starting from the main XML, root XSD, or main XSLT, trace `import`/`include`/`DOCTYPE` declarations to identify every required file; a catalog cannot help if the target file is missing.
2. **Use stable resource placement:** store the catalog next to the `local/` tree packaged inside the image/container or a read-only config directory. Build URIs from actual paths rather than hard-coding `C:\...` or `/home/...`.
3. **Pin versions:** keep the exact DTD/XSD/XSLT versions required by documents; updates must pass testing because a new schema version can change data semantics.
4. **Test disconnected from the network:** run in an environment without outbound networking and verify parse/validate/transform complete. Use dummy `example.invalid` addresses in tests to catch unintended fallbacks easily.
5. **Treat failures as configuration signals:** if a reference fails to match or a local file is missing, report a clear error and stop the affected processing step. Avoid re-fetching over the network unless explicitly required by the application.

If resources are packaged **inside a JAR**, do not assume `getResource(...).toURI()` can be converted directly to a `Path`: `jar:` URLs are not always regular filesystem files. You can extract resources to a read-only directory at deployment time, or provide a resolver reading from classpath `InputStream`s under an explicit allowlist policy. Always test on the exact packaging and JAXP implementation used in production.

## 8. Testing and Troubleshooting

| Symptom | Common Cause | How to Verify/Fix |
| --- | --- | --- |
| Parser tries to access `https://...` | Catalog not specified, `USE_CATALOG=false`, `RESOLVE=continue`, or mapping mismatch | Check catalog URI, system identifier, and feature values. |
| Reports catalog not found | `FILES` is an invalid path/non-absolute URI, or file is unreadable | Print `catalogFile.toUri()`, verify permissions and deployment location. |
| Mapping exists, but DTD/XSD still not found | `uri` points to wrong file, wrong base URI, or letter-case mismatch | Compare files under the catalog directory and `xml:base` path (if any). |
| No match and throws `CatalogException` | `resolve=strict` working as expected, missing mapping entry | Add the approved resource/mapping; do not switch to `continue` to hide errors. |
| XML parses, but validation fails | Mapping only supplies the resource; document is invalid against the schema or wrong schema used | Check namespace, `schemaLocation`, XSD contents, and `Validator` flow. |
| Works in IDE, fails in JAR/container | Relative paths, working directory, or packaged resources differ | Build catalog URI from actual deployment location; test the packaged image/artifact. |
| Security error `accessExternalDTD` / `accessExternalSchema` | Parser still tries to open external URL, usually due to missing mapping or another resolver | Keep access restrictions, verify catalog, and check custom resolver order. |

**Minimal test suite:**

- **Happy path:** keep all four files from Section 3, block networking, compile and run; output must be `Offline OK`.
- **Missing mapping:** temporarily remove the `<system>` entry in a test copy of the catalog and run; must fail with an error, never silently fetch the URL.
- **Missing local file:** rename the DTD file in a test environment copy; must fail clearly, never skip or HTTP-fetch.
- **Deployment test:** re-run the same cases inside the container/JAR with the real user and working directory, checking logs/monitoring for any unexpected outbound connections.

## 9. Common Misconceptions

- **Catalog is not an HTTP cache.** It is an identifier mapping table; data must already exist and be version-managed.
- **URLs in XML do not have to be rewritten to `file:`.** Catalog preserves logical identifiers and swaps the physical source during resolution.
- **Not every application URL goes through JAXP.** HTTP clients or libraries fetching resources outside XML resolver mechanisms need separate controls.
- **`javax.xml.catalog` is still a modern Java standard API.** The `javax` package prefix does not mean the API is deprecated; it belongs to the standard `java.xml` module.
- **Catalog does not validate XML itself.** It locates DTDs/XSDs; the parser or validator must still be invoked and configured properly.
- **Enabling `FEATURE_SECURE_PROCESSING` alone is not enough to guarantee no network access.** Also set `ACCESS_EXTERNAL_*` and test with networking actually disabled.

## 10. Adoption Checklist

- [ ] Identify all dependent DTD/XSD/XSLT/XML files and store controlled local copies.
- [ ] Write an OASIS XML Catalog with the correct namespace and `system`/`public`/`uri` identifiers.
- [ ] Supply an absolute URI to `javax.xml.catalog.files` and verify relative paths inside the catalog.
- [ ] Enable Catalog, choose `resolve=strict`, and apply JAXP limits suited to the XML source.
- [ ] Run successfully with no network access at all; test missing-mapping and missing-file cases.
- [ ] Repeat tests on the actual packaged artifact and update the catalog in a controlled manner when resources change.

**Standard references for further lookup:**

- [Java SE 25 — `javax.xml.catalog` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/package-summary.html)
- [Java SE 25 — CatalogFeatures and meaning of `FILES`/`RESOLVE`](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/catalog/CatalogFeatures.html)
- [Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)