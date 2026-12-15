# Relationship Between XML Catalog and External Resource Access Limits in JAXP (Java 9+)

## 1. The Problem to Solve

When reading XML, a JAXP processor may encounter references to external DTDs/entities, XSDs, or XSLTs outside the document. For example: `<!DOCTYPE message SYSTEM "https://example.invalid/vocab/message.dtd">` asks to locate a DTD identified by an HTTPS URL. If the application accesses that URL on its own, it may depend on the network, slow down processing, or create an XXE/SSRF attack path and read unintended resources.

Since **Java 9**, the `java.xml` module provides the **XML Catalog API** (`javax.xml.catalog`), supporting the OASIS XML Catalog 1.1 standard. Catalog maps resource identifiers in XML documents to controlled resources, typically files bundled with the application. Alongside it, JAXP provides **External Access Properties (EAP)** to restrict the protocols a processor is allowed to use on its own when connecting externally.

The two mechanisms complement each other:

- **Catalog answers "where should a resource with this identifier be resolved?"** For example, the DTD URL in the document is mapped to a packaged `local.dtd`.
- **External Access Properties answer "if JAXP has to open an external resource itself, which protocols are permitted?"** For example, `ACCESS_EXTERNAL_DTD=""` prevents the processor from connecting over HTTP, HTTPS, or `file` to fetch a DTD.
- **The configuration for when Catalog finds no matching entry** decides whether to continue normal resolution, skip the resource, or throw an error. This is a separate decision from the EAP protocol list.

Catalog **is not a firewall**, and EAP **is not a URL mapping tool**. To use vetted internal resources while blocking arbitrary access, configure both on the appropriate XML processors.

## 2. Processing Flow and Control Points

For an external reference handled by a Catalog-capable JDK processor, picture the sequence:

1. XML/XSD/XSLT presents a `systemId`, `publicId`, or URI to resolve.
2. If the application attached a **custom resolver**, the JDK calls that resolver first. If it returns a valid (non-`null`) source, that source is used; Catalog generally does not participate.
3. If the custom resolver did not handle it, and `XMLConstants.USE_CATALOG` is enabled with a configured Catalog, the JDK searches for a matching entry in Catalog, such as `<system systemId="..." uri="local.dtd"/>`.
4. **Catalog match:** the processor uses the resource returned by Catalog (the local DTD in the example); there is no need to fetch the DTD from the original URL.
5. **Catalog miss:** `javax.xml.catalog.resolve` determines how to proceed:
   - `strict` (Catalog API default): throws `CatalogException` when no matching entry is found.
   - `continue`: lets the processor proceed with its normal resolution mechanism.
   - `ignore`: requests skipping the unresolved reference when the processor type supports it.
6. If the flow reaches the step where **JAXP opens an external resource itself**, the corresponding EAP checks the protocol. If disallowed, access is denied and a processor-specific exception is usually raised.

**Subtle point:** According to the JAXP security documentation, EAP does not govern sources already successfully returned by a resolver (non-`null` sources). Therefore, when Catalog or a resolver supplies a local path, treat **the contents and mapping targets of the resolver/Catalog as trusted, vetted inputs**. Do not interpret `ACCESS_EXTERNAL_DTD=""` as "all file paths are forbidden even when a resolver explicitly supplies that file."

### Key Behavior Table

| Catalog / Resolver | Setting When Unmatched | EAP Applied on Direct Access | Main Consequence |
| --- | --- | --- | --- |
| Catalog matches URL to trusted local file | `strict` or `continue` | No need to access original URL | Uses local copy chosen by Catalog |
| No matching entry | `strict` | Does not reach fetching original URL | Throws Catalog error, useful for resource allowlists |
| No matching entry | `continue` | `ACCESS_EXTERNAL_DTD=""` | Processor cannot fetch DTD via external protocols itself |
| No matching entry | `continue` | `ACCESS_EXTERNAL_DTD="file"` | May access DTD via `file:`, but not `http:`/`https:` |
| Custom resolver returns a source | Any | EAP does not block a source already provided by the resolver | You must ensure the resolver only returns safe sources |
| Catalog disabled (`USE_CATALOG=false`) | Not applicable | EAP still applies to connections made by JAXP | No Catalog mapping, so original reference is handled by remaining policy |

Do not treat "no network connection" as proof that the application is safe from all XXE attacks: the processor can still read local files or open resolver-supplied sources; entity expansion can also exhaust resources without any network.

## 3. Configuration Properties to Master

### 3.1. External Access Properties (EAP)

| API / Property | Typical Usage | Type of Access Controlled |
| --- | --- | --- |
| `XMLConstants.ACCESS_EXTERNAL_DTD` / `javax.xml.accessExternalDTD` | DOM, SAX, processors handling DTD/entity references | External DTDs and external XML entities |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` / `javax.xml.accessExternalSchema` | `SchemaFactory`/validator | XSDs referenced via `schemaLocation`, `xs:include`, `xs:import`, etc. |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` / `javax.xml.accessExternalStylesheet` | `TransformerFactory`/XSLT | External stylesheets, `xsl:include`, `xsl:import`, `document()`, etc. |

Values are comma-separated lists of **protocols**: `""` means no protocols are allowed; `"file"` allows only `file:`; `"file,https"` allows those two protocols; `"all"` allows all protocols. This is a protocol-based policy, **not a path or domain allowlist**. Allowing `file` does not restrict reading to a specific directory.

Configure directly on the factory/processor of the flow being protected; configuring via system properties or a JAXP file is useful when applying JVM-wide. Precedence order in current JAXP: **factory/processor API > system property > optional JAXP configuration file > `$JAVA_HOME/conf/jaxp.properties` > default**. Do not rely on defaults across environments or JDK versions.

### 3.2. XML Catalog Properties

| API / System Property | Meaning |
| --- | --- |
| `CatalogFeatures.Feature.FILES` / `javax.xml.catalog.files` | URI(s) of one or more Catalog files |
| `CatalogFeatures.Feature.RESOLVE` / `javax.xml.catalog.resolve` | `strict`, `continue`, `ignore` when no entry is found |
| `CatalogFeatures.Feature.PREFER` / `javax.xml.catalog.prefer` | Lookup priority rule for `public`/`system` per the Catalog standard |
| `CatalogFeatures.Feature.DEFER` / `javax.xml.catalog.defer` | Whether to defer loading referenced Catalogs |
| `XMLConstants.USE_CATALOG` / `javax.xml.useCatalog` | Enable/disable Catalog usage; defaults to `true` in modern JDKs |

In common cases, only `FILES` and an explicit `RESOLVE` choice are needed. The Catalog itself may contain `system`, `public`, `uri`, `rewriteSystem`, `rewriteURI`, or `nextCatalog` entries; use entry types matching the identifiers that actually appear in documents. Depending on the scenario, Catalog can serve DTD, XSD, XSLT, and other URIs, provided the reference type and processing API support the corresponding mapping.

**Distinguish two easily confused properties:** `javax.xml.catalog.resolve=strict` specifies *fail if not found*; `javax.xml.accessExternalDTD=""` specifies *do not connect over external protocols yourself to fetch a DTD*. Setting one property does not replace the other.

## 4. Java 17+ Example: Using a Local DTD and Denying External Access

Create **four files in the same directory**. The `example.invalid` URL is only an identifier in the XML; it neither requires nor should trigger network access.

**File `input.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message SYSTEM "https://example.invalid/vocab/message.dtd">
<message>&greeting;</message>
```

**File `local.dtd`:** this is the controlled local source; the parser reads the `greeting` declaration from this file.

```dtd
<!ELEMENT message (#PCDATA)>
<!ENTITY greeting "Xin chào từ DTD nội bộ">
```

**File `catalog.xml`:** maps the exact `systemId` in `input.xml` to a relative path beside the Catalog.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <system
        systemId="https://example.invalid/vocab/message.dtd"
        uri="local.dtd"/>
</catalog>
```

**File `CatalogSecurityDemo.java`:**

```java
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.catalog.CatalogFeatures;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public class CatalogSecurityDemo {
    public static void main(String[] args) throws Exception {
        Path catalog = Path.of("catalog.xml").toAbsolutePath();

        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(XMLConstants.USE_CATALOG, true);

        // Catalog must be referenced by URI; relative entries resolve against this URI.
        factory.setAttribute(
            CatalogFeatures.Feature.FILES.getPropertyName(),
            catalog.toUri().toString()
        );
        factory.setAttribute(
            CatalogFeatures.Feature.RESOLVE.getPropertyName(),
            "strict"
        );

        // Do not allow JAXP to open external DTDs/entities or schemas itself.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        Document document = builder.parse(Path.of("input.xml").toFile());

        System.out.println(
            document.getDocumentElement().getTextContent().trim()
        );
    }
}
```

Compile and run from the directory containing all four files using JDK 17 or later:

```bash
javac -encoding UTF-8 CatalogSecurityDemo.java
java CatalogSecurityDemo
```

**Standard output:**

```text
Xin chào từ DTD nội bộ
```

Explanation: the parser encounters the DTD URL in `input.xml`, uses the Catalog to locate `local.dtd`, and then expands the `&greeting;` entity using the declaration from the local file. No access to `https://example.invalid/...` is needed. Empty EAP settings block external DTD/schema connections attempted directly by JAXP if they occur.

### 4.1. Verifying the Unmapped Case

Try **changing only `systemId` in `input.xml`** to `https://example.invalid/vocab/unknown.dtd`, keeping the same Catalog and `RESOLVE="strict"`. The expected result is **processing failure**, typically with a `CatalogException` or a parser exception wrapping that error, because the Catalog has no matching entry. This tests blocking unapproved resources, not a defect in the local DTD.

Next, if you change `RESOLVE` to `continue` while keeping `ACCESS_EXTERNAL_DTD=""`, Catalog hands handling of the unmatched reference back to the parser; **the parser is still not allowed to fetch the external DTD itself**. The exception may explicitly state that the `https` protocol is disallowed by `accessExternalDTD`. Do not use `"all"` to "fix" this error when processing untrusted XML.

If `USE_CATALOG=false` is set, Catalog does not participate; whether the parser can access the DTD depends on the EAP policy and other XML settings. On the JDK, `USE_CATALOG` has existed since Java 9 and is enabled by default, though the example sets it explicitly for clarity.

## 5. Applying Properly to XSD, XSLT, and Other Resolvers

- **XSD:** use `SchemaFactory`/`Validator` with `ACCESS_EXTERNAL_SCHEMA` and, when DTDs/entities may appear, `ACCESS_EXTERNAL_DTD`. Catalog can map `xs:import`/`xs:include` URIs to packaged XSDs. With `SchemaFactory`, configure Catalog via `setProperty(CatalogFeatures.Feature.FILES.getPropertyName(), catalogUri)`. If the application explicitly calls `newSchema` with a `Source`, it must control that input source itself; EAP does not replace an input-validation policy for application-supplied sources.
- **XSLT:** use `TransformerFactory` and `ACCESS_EXTERNAL_STYLESHEET` for `xsl:import`, `xsl:include`, `document()`, or related stylesheets; Catalog can be attached via the JDK-supported mechanism. Setting only `ACCESS_EXTERNAL_DTD` is insufficient to guard stylesheet loading.
- **Custom resolvers:** `EntityResolver` (SAX/DOM), `XMLResolver` (StAX), `LSResourceResolver` (Schema), and `URIResolver` (XSLT) may be called before Catalog. When a custom resolver returns a source, validate URLs/paths and never let data from XML arbitrarily decide which file or server to read.
- **Different processors and libraries:** JAXP APIs use different property-setting methods (`setAttribute`, `setProperty`, `setFeature`). Verify that the actual library supports the properties used, and configure **every place where a parser/validator/transformer is created** in the application. Changing a single factory does not automatically protect all other XML processors.

Short example for a `SchemaFactory` using XSD with Catalog (this is a **configuration snippet**, not a standalone program):

```java
SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(
    CatalogFeatures.Feature.FILES.getPropertyName(),
    Path.of("catalog.xml").toAbsolutePath().toUri().toString()
);
schemaFactory.setProperty(
    CatalogFeatures.Feature.RESOLVE.getPropertyName(), "strict"
);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

To compile the snippet above inside a Java class, import `javax.xml.validation.SchemaFactory` along with `java.nio.file.Path`, `javax.xml.XMLConstants`, and `javax.xml.catalog.CatalogFeatures`. For XSD, the Catalog contents must have an entry matching the exact referenced URI; you cannot reuse the DTD example's `catalog.xml` unchanged and expect it to map every schema automatically.

## 6. Security Boundaries That Must Not Be Overlooked

1. **If DTDs are not needed, do not process DTDs.** For untrusted XML where business logic does not require `DOCTYPE`/entities, configuring the parser to reject `DOCTYPE` and external entities per the active API/implementation reduces the attack surface more than trying to catalog every URL.
2. **Catalog is trusted configuration and requires version control.** Package Catalog and target files with the application; use fixed local paths, review `rewrite*` and `nextCatalog` entries, and never let users supply arbitrary Catalog contents or target `uri` values. A Catalog mapping to a sensitive file still poses a risk, even if the original URL is HTTPS.
3. **Protocol restrictions do not restrict paths.** `ACCESS_EXTERNAL_DTD="file"` allows the `file:` protocol across the affected processor, without locking it to the application directory. When strict path confinement is required, vet targets and enforce access permissions at the application/OS layer.
4. **Keep `FEATURE_SECURE_PROCESSING` and resource limits.** FSP helps constrain CPU/memory-heavy XML operations; e.g., `jdk.xml.entityExpansionLimit` is useful where XML bomb risks exist. FSP is enabled by default for several JDK factories, but **do not infer that all external connections are blocked by default**; set EAP explicitly.
5. **EAP applies to accesses performed by JAXP.** If application code manually calls `URL.openStream()`, reads files itself, or a resolver fetches over HTTP, those operations must be controlled separately. EAP does not turn into a JVM-wide network filter.
6. **Test both allowed and blocked paths.** A good test suite proves that allowed resources resolve to the right local file, unknown unapproved URLs fail predictably, and changing Catalog/EAP settings does not silently open network access.

## 7. Common Mistakes and Fixes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Catalog file exists, but does not map | `systemId`/URI does not match strictly, wrong entry type `system`/`uri`, or Catalog not attached to parser | Compare actual identifier, check Catalog URI, test with `RESOLVE=strict` |
| Cannot find `local.dtd` | Relative `uri` path is based on Catalog file location, not necessarily the current working directory | Place target file beside Catalog or use an explicit local URI |
| Blocked by `accessExternalDTD` | Catalog missed, disabled, or resolver returned `null` so parser tried to open URL | Check `USE_CATALOG`, `FILES`, entry type, and `RESOLVE` before relaxing EAP |
| Catalog configured, yet outbound connections still occur | Another unmatched external reference exists; `resolve=continue`; another processor unconfigured; or custom resolver connects itself | Inspect actual flow, all factories/processors, and access permissions |
| Set `ACCESS_EXTERNAL_DTD=""`, yet XSLT still loads files | Missing `ACCESS_EXTERNAL_STYLESHEET` on `TransformerFactory` | Lock down the matching property for each resource type |
| XML processing behavior differs across machines | Relying on defaults or differing system properties/JAXP files | Set properties explicitly at initialization and test in the real runtime |

**Design tip:** for XML documents with a fixed set of DTDs/XSDs, prefer a local Catalog with `RESOLVE=strict` and empty EAP; relax permissions only for justified needs after evaluating impact on the specific processor. For input XML that does not need DTDs, prefer disabling DTD processing entirely.

## Actively Maintained References

- [Oracle: XML Catalog API – Java SE Core Libraries](https://docs.oracle.com/en/java/javase/25/core/xml-catalog-api1.html) — standard API available since Java 9.
- [Oracle: Use Catalog with XML Processors](https://docs.oracle.com/en/java/javase/25/core/use-catalog-xml-processors.html) — configuring Catalog with DOM/SAX and other processors.
- [Oracle: JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html) — external access, resolvers, secure XML processing.
- [Java SE 25: XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html) — EAP constants, `USE_CATALOG`, and value meanings.
- [Java SE 25: java.xml module](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/module-summary.html) — JAXP configuration and property precedence order.

The principles and core APIs above apply from Java 9 through current JDKs; hands-on examples use Java 17+ syntax and avoid deprecated mechanisms.