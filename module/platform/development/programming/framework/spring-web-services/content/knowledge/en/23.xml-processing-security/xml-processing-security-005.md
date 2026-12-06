# Schema Imports, XSLT Imports, and Uncontrolled External Resource Access

When building SOAP services with **Spring Web Services (Spring-WS)**, XML contains more than business data. XML processors can also **reference and load other resources**: XSD uses `xs:import` and `xs:include`, XML carries `xsi:schemaLocation`, and XSLT uses `xsl:import`, `xsl:include`, and `document()`. If references are resolved permissively, a service that appears to read only the SOAP Body can connect to external websites, internal network addresses, or local server files.

This lesson, **"Schema Imports, XSLT Imports, and Uncontrolled External Resource Access"**, belongs to the **XML Processing Security** chapter of module `SPRING_WEB_SERVICES` and focuses on **restricting external resource reads during schema compilation, validation, transformation, and SOAP processing**. The topic ties into **contract-first** SOAP development, **XSD/WSDL** design, **JAXB** mapping, building `@Endpoint`/`WebServiceTemplate`, interceptor management, SOAP Faults, XML security, WS-Security, certificates, and integration testing.

**Overarching principle:** *never let untrusted XML input or unvetted stylesheets/schemas choose arbitrary URLs or files for the server to open*. Configuration should be **deny-by-default**, resolving only bundled/reviewed XSDs and XSLTs via **allowlists, resolvers, or catalogs**, and failing explicitly on unknown references. In production, pair this with network egress policies, size/time limits, and monitoring.

Domain names like `example.test`, `schemas.example.test`, order data, and paths in examples are illustrative placeholders. Code snippets use standard Java JAXP in a JDK 17+ context; **property support and precedence still depend on the actual XML provider/runtime**, especially when replacing Xerces/Xalan with other libraries.

## 1. Paths Through Which XML Processors Can Open External Resources

Do not think only of **XXE** (XML External Entity). Even when a parser blocks `DOCTYPE`, schema compilers and XSLT transformers still have other resource-fetching paths.

~~~mermaid
flowchart TD
    R["SOAP request / XML / XSD / XSLT"] --> P["XML parser"]
    R --> S["SchemaFactory / Validator"]
    R --> T["TransformerFactory / Transformer"]

    P --> D["DOCTYPE / external entity / external DTD"]
    S --> X["xs:include, xs:import, schemaLocation"]
    T --> I["xsl:import, xsl:include"]
    T --> F["document() and extension functions"]

    D --> N["file://, http(s)://, jar:, network"]
    X --> N
    I --> N
    F --> N
    N --> V["SSRF, file disclosure, data leakage, network dependency, DoS"]
~~~

Some reads occur **at application startup or when compiling schemas/stylesheets**, while others occur **at request validation or transformation time**.

| Mechanism | Example | When Typically Processed? | Risk Surface |
| --- | --- | --- | --- |
| External DTD/entity | `<!DOCTYPE ... SYSTEM "...">` | Parsing XML/XSD/XSLT. | XXE, file read, SSRF, entity expansion. |
| `xs:include` | `schemaLocation="common.xsd"` | Compiling XSD set. | Loading out-of-scope schemas, unintended contract overrides. |
| `xs:import` | Importing another namespace from a URL. | Compiling XSD or via resolver. | Outbound network calls, external host dependencies. |
| `xs:redefine` or `xs:override` (per XSD version) | Loading another schema to redefine types. | Schema compilation when supported. | Altering semantics of trusted schemas. |
| `xsi:schemaLocation` | Hint inside an XML instance. | When validator/parser relies on hint to locate schema. | Clients can suggest URLs to fetch; ignored if validator uses a fixed schema. |
| `xsl:include` / `xsl:import` | Loading secondary stylesheets. | Compiling XSLT/`Templates`. | Stylesheets outside approved repository. |
| `document()` in XSLT | Reading additional XML by URI. | During transformation execution. | SSRF, external resource read, data leakage. |
| XSLT extension functions | Java extensions or vendor-specific functions. | Compile/run XSLT depending on engine. | Can escape pure XPath/XSLT model. |
| XInclude | `xi:include` in XML. | When XML parser/processor enables XInclude. | Loading resources from external hrefs. |

**Trust in XSD/XSLT differs from SOAP request data.** XSDs and XSLTs are typically packaged by the development team and treated as **trusted artifacts**, yet still require review and dependency pinning; if fetched from or edited by partners, they become untrusted inputs. Network XML requests remain untrusted even when well-formed.

### 1.1. Typical Consequences

- **SSRF:** the SOAP server process is directed to call an unauthorized URL, potentially internal networks or metadata services.
- **Local file disclosure:** the XML processor reads existing server files if permitted.
- **Attacker-controlled resource loading:** stylesheets/schemas dynamically fetch content from external hosts, changing behavior outside releases.
- **DoS or startup failure:** recursive imports, network timeouts, oversized payloads, entity expansion, or complex XSLT spiking CPU/heap.
- **Contract drift:** an XSD imported at runtime changes without updating the WSDL, causing validator and JAXB contract mismatches.
- **Security leakage:** data or HTTP metadata can appear in logs, callbacks, or error reports when processors fetch external resources.

### 1.2. Example of a Client-Chosen Resource Reference

An XML instance carrying a schema hint:

~~~xml
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      urn:example:orders:v1
      https://schemas.example.test/unreviewed/orders.xsd">
  <ord:clientOrderId>WEB-00042</ord:clientOrderId>
</ord:CreateOrderRequest>
~~~

`xsi:schemaLocation` is a **hint**, not a command forcing a validator with a preconfigured schema to fetch that URL. However, if an application constructs a validator without a trusted schema or treats the hint as the contract source, it can trigger external lookups.

**Never use partner-sent `xsi:schemaLocation` to decide which schema to trust or where the server should load schemas from.** In contract-first Spring-WS, the server already knows the operation and XSD from its own configuration.

## 2. XSD `include`/`import` Are Valid Features, but Sources Must Be Controlled

A SOAP contract often splits XSDs across files: `orders.xsd` for requests/responses, `common.xsd` for shared types, and `payment-types.xsd` for types from another namespace. Using import/include **is not a security bug by itself**; the issue is **where they are loaded from**.

### 2.1. `include` Within the Same `targetNamespace`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!-- orders.xsd: excerpt, shared types in common.xsd -->
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:include schemaLocation="common.xsd"/>

  <xs:element name="CreateOrderRequest"
              type="ord:CreateOrderRequestType"/>
</xs:schema>
~~~

In XSD 1.0, `xs:include` combines schema documents sharing a target namespace (or chameleon schemas per standard rules). `common.xsd` resolves **relative to the base URI/`systemId` of `orders.xsd`**, not necessarily the current working directory.

If code builds a `StreamSource` from an `InputStream` **without setting `systemId`**, relative imports/includes can fail even when the file exists, or some libraries may search unexpected locations. Missing base URIs affect both correctness and security.

### 2.2. `import` from Another Namespace

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    xmlns:pay="urn:example:payments:v1"
    targetNamespace="urn:example:orders:v1">

  <xs:import
      namespace="urn:example:payments:v1"
      schemaLocation="https://schemas.example.test/payments/v1/payments.xsd"/>

  <!-- Other business elements/types -->
</xs:schema>
~~~

`namespace` is the **logical identifier** of the imported schema, whereas `schemaLocation` is a **location hint** for finding the document. They are not identical. An HTTPS address shown in a schema **does not have to be downloaded over the network at runtime**; it can be mapped to a bundled local resource via **`LSResourceResolver`/XML Catalog**.

### 2.3. Why Not Allow All HTTPS?

A configuration such as:

~~~java
schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA, "https");
~~~

only restricts the **protocol**, not the host, path, target IP, or schema release. It still allows arbitrary HTTPS URLs outside your approved resources whenever a resolver/provider performs a lookup.

In production, prefer:

1. **Pinning** XSDs and dependencies in the release artifact by version/hash.
2. Setting **`ACCESS_EXTERNAL_SCHEMA=""`** so the schema processor never fetches external URLs/files on its own.
3. Supplying a **resolver/catalog mapping only exact known IDs** to trusted local bytes/resources.
4. **Rejecting** unknown references without falling back to `schemaLocation` URLs.
5. Testing completely offline and blocking outbound network access at the infrastructure layer.

### 2.4. Schema Processing Typically Has Two Phases

~~~mermaid
sequenceDiagram
    participant APP as Spring-WS service
    participant SF as SchemaFactory
    participant RES as Allowlist Resolver
    participant V as Validator
    participant XML as SOAP payload

    APP->>SF: newSchema(trusted orders.xsd)
    SF->>RES: resolve common.xsd / import
    RES-->>SF: Allowed local schema bytes
    SF-->>APP: Compiled Schema
    APP->>V: newValidator()
    XML->>V: validate(payload)
    V-->>APP: valid / SAXException
~~~

Never compile schemas from the internet on **every SOAP request**. Schema compilation has cost, depends on import trustworthiness, and creates network dependencies. Compile `Schema` from **trusted artifacts** at startup/deployment, test the import closure, and reuse `Schema` where appropriate; **`Validator` is not thread-safe**, so create or manage it per validation per API rules.

## 3. JAXP: Three External Access Properties Not to Confuse

Java API for XML Processing (**JAXP**) defines **External Access Properties (EAPs)** in `javax.xml.XMLConstants`. They specify which protocols an XML processor may use when opening external resources.

| Java Constant | Corresponding System Property | Primary Control |
| --- | --- | --- |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | `javax.xml.accessExternalDTD` | DTDs and external entity references in XML/XSD/XSLT. |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | `javax.xml.accessExternalSchema` | Schema references: `xs:include`, `xs:import`, schema-location hints per usage. |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | `javax.xml.accessExternalStylesheet` | `xsl:include`, `xsl:import`, `document()`, and certain stylesheet loads. |

Allowed values are **protocol lists**, not hostname allowlists.

~~~java
// Prevent JAXP provider from opening any external resources automatically.
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

~~~text
""           = no external protocols allowed
"file"       = allows file: (very broad, not a directory sandbox)
"https"      = allows any reachable HTTPS host
"file,https" = allows both file: and https:
"all"        = allows every protocol supported by the provider
~~~

**Do not use `"none"` instead of `""`**: EAPs take protocol lists, and there is no standard `none` deny-all keyword. **Do not use `"false"` as a boolean** because these are String properties, not `true/false` flags.

In particular, `file` permits referencing any file readable by the process, **not restricted to a schema folder**. `https` permits a protocol **without checking hostnames, IPs, or redirects**. That is why production typically needs `""` plus an allowlisted resolver/catalog.

### 3.1. `FEATURE_SECURE_PROCESSING` Helps but Does Not Replace EAPs

JAXP factory APIs commonly support:

~~~java
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

`FEATURE_SECURE_PROCESSING` (**FSP**) signals intent for secure processing, imposing limits or restricting features depending on the provider. On the JDK, **explicitly enabling FSP via API** generally restricts external connections; however, default factory states, precedence, overrides, and XML providers can vary across JDKs/versions.

Therefore, **never enable FSP alone and assume every path is protected**. Explicitly set required EAPs, verify the provider accepts them, govern resolvers, disable DTDs when unneeded, and test network/file denial. Specifically, StAX `XMLInputFactory` does not share the same FSP interface; configure dedicated StAX security properties.

### 3.2. Why Configure Every Factory/Processor Individually?

A Spring-WS application can contain multiple XML processors created by different libraries:

~~~text
MessageFactory / SOAP parser
    ├─ SAX / DOM / StAX parser
XSD loading / validation
    ├─ SchemaFactory
    └─ Validator
JAXB marshalling
    ├─ JAXBContext / Marshaller / Unmarshaller
XSLT transformation
    ├─ TransformerFactory
    ├─ Templates
    └─ Transformer
WSDL generation
    └─ Spring-WS / Apache WS-Commons XMLSchema resolver
~~~

Blocking external access on **one** `TransformerFactory` does not automatically configure a `SchemaFactory` in another library. Similarly, setting `ACCESS_EXTERNAL_SCHEMA` on your own `SchemaFactory` **does not prove** `PayloadValidatingInterceptor` uses that factory.

**Every place creating an XML parser, validator, or transformer is a configuration boundary.** Identify the factories/providers actually running and ensure policy applies from startup through runtime.

### 3.3. Property Scope and Precedence

The Oracle JAXP Security Guide describes multiple configuration levels:

1. Direct configuration **on the factory/processor**, narrowest scope and typically highest precedence.
2. **JVM system properties** such as `-Djavax.xml.accessExternalSchema=`.
3. **JAXP configuration file** (`conf/jaxp.properties` or JDK-specific location).
4. **Provider/JDK defaults**, which must not be assumed always safe.

In multi-module applications, **avoid calling `System.setProperty` while handling requests**. It is process-wide state; one thread can alter XML policies for another. Prefer per-factory configuration verified at startup. JVM flags/JAXP config can serve as defense-in-depth to standardize defaults.

Example runtime flags for all three EAPs:

~~~text
-Djavax.xml.accessExternalDTD=
-Djavax.xml.accessExternalSchema=
-Djavax.xml.accessExternalStylesheet=
~~~

Even with JVM flags, **a custom resolver can actively open resources** and is no longer constrained by EAPs for sources it returns directly. Hence audit resolvers and forbid uncontrolled fallback.

## 4. `SchemaFactory`: Compiling XSDs with a Deny-by-Default Policy

A minimal way to compile a **trusted XSD without imports/includes** creates a `SchemaFactory` with explicit constraints:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

import java.io.InputStream;

public final class SchemaValidationSetup {

    public static Schema loadOrdersSchema() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);

        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (InputStream in = SchemaValidationSetup.class
                .getResourceAsStream("/xsd/orders/orders.xsd")) {
            if (in == null) {
                throw new IllegalStateException(
                    "Missing trusted orders.xsd");
            }

            StreamSource main = new StreamSource(in);
            main.setSystemId("urn:bundled:orders:orders.xsd");

            return factory.newSchema(main);
        }
    }

    public static void validateXml(
            Schema schema, StreamSource xml) throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(xml);
    }
}
~~~

**Important limitation of this example:** `validateXml` takes an application-constructed `StreamSource`; in production, ensure the **input XML parser** is also hardened so `DOCTYPE` or external resources are never opened before reaching the validator. On a SOAP server, `WebServiceMessageFactory`'s parser must be configured separately per runtime. See Section 9.

Here, `orders.xsd` is assumed to **have no imports/includes**; if it does, external access is blocked and compilation will fail. Never "fix" that with `ACCESS_EXTERNAL_SCHEMA="all"`. Instead, switch to an **allowlisted resolver/catalog** as in Section 5.

### 4.1. Fail Closed When Configuration Is Rejected by the Provider

Calls such as:

~~~java
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

may throw an exception if a **specific provider does not support the API/property** or uses an overly old JAXP implementation. Safe handling:

- **Fail startup/tests** with a clear configuration error.
- Never swallow the exception and continue with permissive defaults.
- Never treat "application compiles" as proof the property takes effect; write **negative tests** proving external resources cannot be fetched.
- Log provider class/version and config status at startup as safe metadata (without logging XML containing secrets).

You do not need to read sensitive files to test security. Test with simulated resources on a managed loopback/test server and verify zero connections occur.

### 4.2. `Schema` Is Reusable; `Validator` Is Not Thread-Safe

Per JAXP, a compiled `Schema` can be shared to create multiple `Validator` instances across requests. Conversely, **`Validator` is not safe for concurrent multi-thread reuse**. Good practice:

~~~java
Schema compiledSchema = SchemaValidationSetup.loadOrdersSchema();

// Per validation:
Validator validator = compiledSchema.newValidator();
// ... set properties/resolver per policy on validator
// ... validate safely parsed input
~~~

Never share a singleton `Validator` across concurrent SOAP requests. Never re-run `SchemaFactory.newSchema(...)` from the network per request: it wastes CPU and widens attack surface.

### 4.3. Do Not Trust `schemaLocation` from XML Requests

A validator configured with a known schema should validate against the **trusted `Schema`**. Avoid patterns like:

~~~java
// Avoid: extracting schemaLocation URL from SOAP Body or
// xsi:schemaLocation attribute and loading it directly.
Schema schema = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
).newSchema(untrustedUrl);
~~~

That turns a partner hint into **a dynamic URL fetch** and can open SSRF. Even when `newSchema(URL)` is called by internal code, that URL could come from untrusted data. Keep schemas fixed by operation and release version.

## 5. Allowing Controlled Schema Imports with `LSResourceResolver`

When an XSD contract is split across files, a resolver translates **known identifiers** into **pre-packaged resources**. For `SchemaFactory`, the standard interface is `org.w3c.dom.ls.LSResourceResolver`.

Easy-to-miss detail: **EAPs do not restrict what a resolver returns when it returns non-null**. Per the JAXP Security Guide, once a resolver returns an `LSInput`/`Source` it constructed itself, external access restrictions do not block connections opened inside that resolver. Thus, if your resolver runs `new URL(systemId).openStream()`, **`ACCESS_EXTERNAL_SCHEMA=""` cannot save the application** from connections opened by the resolver.

### 5.1. Wrong: A Resolver Fetching Arbitrary `systemId`s

~~~java
// DO NOT USE: anti-pattern illustration.
LSResourceResolver unsafe = (type, ns, publicId,
                              systemId, baseUri) -> {
    // An implementation opening arbitrary URLs from systemId
    // can cause SSRF, file reads, or external XSD loading.
    return fetchArbitraryResource(systemId);
};
~~~

`fetchArbitraryResource` is a fictional name illustrating **what not to do**, not a JAXP method. Even when `systemId` is relative, resolving it unchecked against `baseURI` can enable path traversal or internal URL access.

### 5.2. Right Direction: Allowlist Exact Namespace and `systemId`

Suppose a project has only **two approved schema dependencies**:

~~~text
src/main/resources/
  xsd/
    orders/
      orders.xsd
      common.xsd
    payments/
      payments.xsd
~~~

They must never be fetched from a website at runtime. The code below shows a resolver that **never builds URLs from input** and **never passes user-supplied filesystem paths**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;

import org.w3c.dom.ls.DOMImplementationLS;
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public final class BundledXsdResolver implements LSResourceResolver {

    private static final int MAX_SCHEMA_BYTES = 256 * 1024;
    private final DOMImplementationLS domLs;

    public BundledXsdResolver(DOMImplementationLS domLs) {
        this.domLs = domLs;
    }

    @Override
    public LSInput resolveResource(
            String type,
            String namespaceUri,
            String publicId,
            String systemId,
            String baseUri) {

        // Allow only (namespace, schema location) pairs
        // present in the approved contract.
        final String trustedResource;

        if ("urn:example:orders:v1".equals(namespaceUri)
                && "common.xsd".equals(systemId)) {
            trustedResource = "xsd/orders/common.xsd";
        } else if ("urn:example:payments:v1".equals(namespaceUri)
                && "https://schemas.example.test/payments/v1/payments.xsd"
                    .equals(systemId)) {
            trustedResource = "xsd/payments/payments.xsd";
        } else {
            throw new IllegalArgumentException(
                "Disallowed schema reference");
        }

        try (InputStream in = getClass().getClassLoader()
                .getResourceAsStream(trustedResource)) {

            if (in == null) {
                throw new IllegalStateException(
                    "Missing bundled schema");
            }

            // Bounded: approved schemas must remain small.
            byte[] data = in.readNBytes(MAX_SCHEMA_BYTES + 1);
            if (data.length > MAX_SCHEMA_BYTES) {
                throw new IllegalStateException(
                    "Bundled schema exceeds configured limit");
            }

            LSInput resolved = domLs.createLSInput();
            resolved.setByteStream(new ByteArrayInputStream(data));
            resolved.setPublicId(publicId);
            resolved.setSystemId("urn:bundled:" + trustedResource);
            return resolved;

        } catch (IOException ex) {
            throw new IllegalStateException(
                "Cannot read approved schema", ex);
        }
    }
}
~~~

**Limitations of this example:** it holds only two allowlist pairs. It does not automatically cover arbitrary multi-level schema graphs, never trusts source URIs blindly, and never passes input filenames to `getResourceAsStream`. In production, also check **base URIs, resource types, dependency signing/integrity, and import depth**, especially when namespaces or identifiers repeat across schema versions. If a provider alters how `systemId` is passed, update the **tested exact mapping** rather than relaxing to `startsWith("http")`.

Obtain `DOMImplementationLS` using standard DOM APIs and attach the resolver:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import java.io.InputStream;

import org.w3c.dom.DOMImplementation;
import org.w3c.dom.bootstrap.DOMImplementationRegistry;
import org.w3c.dom.ls.DOMImplementationLS;

// Initialize during startup/configuration with fail-closed exception handling.
DOMImplementation dom = DOMImplementationRegistry
    .newInstance().getDOMImplementation("LS");

if (!(dom instanceof DOMImplementationLS domLs)) {
    throw new IllegalStateException(
        "DOM Load/Save implementation unavailable");
}

SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
factory.setResourceResolver(new BundledXsdResolver(domLs));

try (InputStream in = getClass().getResourceAsStream(
        "/xsd/orders/orders.xsd")) {

    if (in == null) {
        throw new IllegalStateException(
            "Missing main contract schema");
    }

    StreamSource source = new StreamSource(in);
    source.setSystemId("urn:bundled:orders:orders.xsd");

    Schema schema = factory.newSchema(source);
    // Store Schema for policy-compliant validation.
}
~~~

**This is a configuration snippet inside a method/class**, not a complete standalone runnable Java file with package/imports. `DOMImplementationRegistry` can throw when locating a provider; never ignore errors. `newSchema(source)` must fail if any include/import falls outside the allowlist.

### 5.3. Resolvers Must Reject, Never Silently Fall Back

`LSResourceResolver` allows returning `null`; in many JAXP providers, `null` means **let the implementation use its default lookup mechanism**. With empty EAPs, fallback is usually blocked, yet returning `null` risks **silent permission expansion under another configuration**.

Therefore, a fail-closed design **throws on disallowed identifiers**. Only the managed resolver may return approved bytes. In tests, try loopback HTTP URIs, file URIs, absolute URLs, and path traversal to confirm zero network/file access.

### 5.4. XML Catalogs as an Alternative to Hand-Rolled Resolvers

**XML Catalogs** (JDK `javax.xml.catalog` or equivalent libraries) map external identifiers to local resources via a configuration table. This works well when XSD contracts span many files or use stable partner-published URIs.

Concept:

~~~text
External logical schema URI:
  https://schemas.example.test/payments/v1/payments.xsd

Catalog mapping (version-controlled):
  → xsd/payments/payments.xsd packaged with application

Runtime:
  never contacts schemas.example.test
  loads only bytes from signed/approved artifact
~~~

Configure catalogs with a **strict resolve policy**: unknown references must never hit the internet. **Never configure a catalog while leaving network fallback enabled**, as unmapped imports could still open external connections. The catalog file and its targets must also be **trusted artifacts**, never built dynamically from SOAP requests.

### 5.5. Do Not Sacrifice XSD Validation

A common bad fix is **disabling schema validation** when imports are blocked. That trades an XSD configuration error for business data vulnerabilities. The right approach:

- Resolve imports/includes from approved local sources.
- Compile schemas cleanly at startup or in CI.
- Run `Validator` or Spring-WS payload interceptors with the approved schema.
- Verify schema-invalid requests are still rejected.
- Block unapproved resources **without blocking valid allowlisted schemas**.

## 6. XSLT `import`/`include` and `document()`: Two External Access Moments

XSLT is often used to transform partner XML into an internal format, or normalize XML before JAXB binding. In Spring-WS, XSLT can appear in an interceptor, adapter, or application component using `TransformerFactory`.

### 6.1. `xsl:include` and `xsl:import`: Processed at Compile Time

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

  <xsl:include href="common.xsl"/>

  <xsl:template match="/">
    <normalized>
      <xsl:apply-templates/>
    </normalized>
  </xsl:template>
</xsl:stylesheet>
~~~

This is an **illustrative** XSLT. `common.xsl` may define reusable templates, yet its location must resolve from approved artifacts. In XSLT 1.0, `xsl:import` has special precedence and placement rules (typically before other top-level elements), whereas `xsl:include` behaves closer to stylesheet inclusion. Changing import URLs without checking template order can alter business results.

### 6.2. `document()` Can Read Resources at Transform Time

~~~xml
<xsl:variable name="codebook"
              select="document('codebook.xml')"/>
~~~

XSLT 1.0's `document()` function can load another XML document **during transformation execution**. If `codebook.xml` is reviewed, bundled data, a local resolver can serve it. However, if a stylesheet or caller-supplied parameter injects `document($arbitraryUrl)`, the processor becomes a **network/file reader**.

For untrusted resources, never let stylesheets choose arbitrary URIs, even HTTPS URLs. Even XSLT files stored in source control require code review: a single `document('...')` edit can open an external access path in production.

### 6.3. XSLT Extension Functions Are a Separate Surface

Some XSLT engines support vendor-specific extension functions or XSLT 2.0/3.0 beyond the JDK's standard XSLT 1.0 engine. Depending on the provider, extensions can invoke Java code, read/write resources, or perform other actions.

- Enable `FEATURE_SECURE_PROCESSING` and check the provider's extension-function policy.
- **Never accept arbitrary user/partner-submitted stylesheets to run inside a privileged JVM.**
- If untrusted XSLT must run, **isolate it in a separate process/container** with filesystem/network/CPU/memory limits rather than trusting a single JAXP flag.
- Never assume `ACCESS_EXTERNAL_STYLESHEET=""` governs all extension functions or all output destinations.

## 7. `TransformerFactory` and `URIResolver`: Controlling XSLT Imports and `document()`

JAXP `javax.xml.transform.TransformerFactory` compiles XSLT into `Templates`, creates `Transformer` instances, and executes them against XML inputs. Two moments need protection:

1. **Compiling stylesheets:** `xsl:import`/`xsl:include` and external DTDs.
2. **Executing transformations:** `document()`, parsed XML inputs, extension functions, and output destinations.

### 7.1. Minimal `TransformerFactory` Hardening

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory = TransformerFactory.newInstance();

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Block external DTDs and stylesheets/documents by default.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
~~~

**Use `setAttribute` for `TransformerFactory` EAPs**, rather than mechanically copying `SchemaFactory#setProperty`. When a provider rejects a security attribute, fail startup rather than catching and ignoring exceptions.

This configuration generally **rejects XSLT imports/includes from arbitrary URLs/files**. When a stylesheet needs valid auxiliary files, supply a **`URIResolver` returning only approved local bytes**.

### 7.2. `URIResolver` Must Never Fetch Arbitrary URLs

For XSLT, the interface is `javax.xml.transform.URIResolver`:

~~~java
Source resolve(String href, String base)
    throws TransformerException;
~~~

Both `href` and `base` can participate in URI resolution. **Never write**:

~~~java
// Anti-pattern: never use for untrusted XSLT.
URIResolver unsafe = (href, base) -> {
    return new StreamSource(new java.net.URL(
        java.net.URI.create(base).resolve(href).toString()
    ).openStream());
};
~~~

This snippet illustrates *why unsafe resolvers are dangerous*, not an implementation guide. It can open unapproved network/file targets whenever a stylesheet controls `href`. Remote redirects and alternative URI schemes add further risk without strict controls.

### 7.3. `URIResolver` Returning Only Bundled Resources

Suppose the project permits XSLT to reference only `common.xsl` and XML codebook `codebook.xml` on the classpath:

~~~text
src/main/resources/xslt/
  orders.xsl
  common.xsl
  codebook.xml
~~~

A fail-closed resolver:

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;

import javax.xml.transform.Source;
import javax.xml.transform.TransformerException;
import javax.xml.transform.URIResolver;
import javax.xml.transform.stream.StreamSource;

public final class BundledXsltResolver implements URIResolver {

    private static final int MAX_RESOURCE_BYTES = 256 * 1024;

    private static final Map<String, String> APPROVED = Map.of(
        "common.xsl", "xslt/common.xsl",
        "codebook.xml", "xslt/codebook.xml"
    );

    @Override
    public Source resolve(String href, String base)
            throws TransformerException {

        // Never concatenate paths directly from input or base URI.
        String resource = APPROVED.get(href);
        if (resource == null) {
            throw new TransformerException(
                "Unapproved XSLT resource reference");
        }

        try (InputStream in = getClass().getClassLoader()
                .getResourceAsStream(resource)) {

            if (in == null) {
                throw new TransformerException(
                    "Approved XSLT resource not packaged");
            }

            byte[] data = in.readNBytes(MAX_RESOURCE_BYTES + 1);
            if (data.length > MAX_RESOURCE_BYTES) {
                throw new TransformerException(
                    "Approved XSLT resource too large");
            }

            // Serve only packaged data; never fetch URIs.
            StreamSource source =
                new StreamSource(new ByteArrayInputStream(data));
            source.setSystemId("urn:bundled:xslt:" + href);
            return source;

        } catch (IOException e) {
            throw new TransformerException(
                "Cannot load approved XSLT resource", e);
        }
    }
}
~~~

**Limitations of this example:** it matches only **exact strings** and does not deeply inspect `base`. In production with nested stylesheets, also constrain **base URIs/versions**, depth, namespaces, and import rules; never relax the resolver to serve arbitrary files under a directory via string concatenation. Mapped resources must be **reviewed in the release**; never let clients write to `xslt/common.xsl` or `xslt/codebook.xml`.

With `document('codebook.xml')`, the provider invokes the resolver at transform time; with `xsl:include href="common.xsl"`, it invokes it at compile time. **Test both paths**: testing compilation alone does not prove `document()` cannot fetch external resources at runtime.

### 7.4. Compiling `Templates` and Creating `Transformer` Safely

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;

BundledXsltResolver resolver = new BundledXsltResolver();

TransformerFactory factory = TransformerFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
factory.setURIResolver(resolver);

Templates templates;

try (InputStream in = getClass().getResourceAsStream(
        "/xslt/orders.xsl")) {
    if (in == null) {
        throw new IllegalStateException("Missing trusted stylesheet");
    }

    StreamSource stylesheet = new StreamSource(in);
    stylesheet.setSystemId("urn:bundled:xslt:orders.xsl");
    templates = factory.newTemplates(stylesheet);
}

// Per request:
Transformer transformer = templates.newTransformer();
transformer.setURIResolver(resolver);

// Source must come from a hardened parser or controlled object.
// Result must target an application-chosen output.
// transformer.transform(trustedXmlSource, safeResult);
~~~

This snippet configures within a method/class with proper exception handling. `Templates` is a compiled stylesheet reusable per JAXP contract; create a `Transformer` per execution and **never share mutable `Transformer` instances across threads**.

When using `Result`:

- `StreamResult(outputStream)` writing to an application-**owned** stream is appropriate.
- Never use `new StreamResult(userSuppliedFilePath)` or a URL supplied by the SOAP Body.
- EAP **`ACCESS_EXTERNAL_STYLESHEET`** controls **reading external sources** during transformation; it **does not automatically protect output targets** explicitly chosen by application code.
- Never log raw `Result` payloads containing PII or credentials.

### 7.5. Both Stylesheets and XML Inputs Need Independent Policies

If you configure a safe `Transformer` yet feed it a `StreamSource` pointing to a request-supplied URL/file, the XML reader/provider can still access that target **before or during transformation**. Read inputs through a **hardened parser** and pass controlled `DOMSource`/`SAXSource`/`StAXSource` instances.

Never consider `transform(new StreamSource(untrustedUrl), result)` safe just because `ACCESS_EXTERNAL_STYLESHEET=""`; that URL is the **primary input passed directly by code**, not an import or `document()` call.

## 8. Input Parsers: Block XXE Before Validation or Transformation

Blocking `xs:import` and `xsl:include` is insufficient if the SOAP parser/DOM/SAX/StAX **still accepts DOCTYPE and external entities** in XML inputs. Enforce parser rules at every boundary.

### 8.1. DOM Parser for Untrusted XML Documents

A common defensive configuration when supported by the parser provider:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

import org.xml.sax.SAXException;

DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setXIncludeAware(false);
dbf.setExpandEntityReferences(false);

dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);

dbf.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
dbf.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
dbf.setFeature(
    "http://apache.org/xml/features/nonvalidating/load-external-dtd",
    false);

dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = dbf.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new SAXException("External entities are not allowed");
});

// Call builder.parse(stream) only after enforcing input size limits.
~~~

**Never catch/swallow `ParserConfigurationException` or `UnsupportedOperationException` and proceed with defaults.** If a provider lacks a mandatory feature, consult its documentation and **fail closed** or switch to a tested compliant parser. `setExpandEntityReferences(false)` is only supplementary; it is **insufficient** if DTDs/external entities are still processed.

To protect a SOAP service, apply these settings to the **parser actually reading SOAP inputs**. A DOM factory inside a service utility does not automatically configure `SaajSoapMessageFactory`/`AxiomSoapMessageFactory` or internal framework SAX parsers.

### 8.2. StAX `XMLInputFactory`

StAX does not share DOM/SAX's `setFeature(FSP)` API. Example:

~~~java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory xif = XMLInputFactory.newFactory();
xif.setProperty(XMLInputFactory.SUPPORT_DTD, Boolean.FALSE);
xif.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    Boolean.FALSE);

xif.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException(
        "External references are not permitted");
});

// Use this factory to create XMLStreamReader over a bounded source.
~~~

Do not assume every StAX provider honors properties identically. Test the exact implementation/version on your Spring-WS classpath, especially when using Axiom streaming.

### 8.3. `JAXBUnmarshaller` Does Not Replace Parser Hardening

When JAXB receives an `InputStream`/`Source`, distinguish:

- A `DOMSource` parsed by a **hardened DOM parser**.
- A `SAXSource` backed by a securely configured `XMLReader`.
- A `StAXSource` from an `XMLStreamReader` configured to block DTDs/external entities.
- A `StreamSource` where JAXB/the provider chooses its own underlying parser.

Calling `Jaxb2Marshaller#setSchemas(...)` or attaching a `Schema` **does not prove** the parser reading the input blocked XXE or external DTDs. XSD contract validation and parser security are complementary responsibilities.

### 8.4. Resource Limits Are Not Just Blocking the Network

Even with all external references blocked, XML/XSD/XSLT can exhaust CPU/heap via:

- Huge XML payloads or deeply nested structures.
- Excessive elements/attributes and nested constructs.
- XSLT with deep template recursion.
- Schema import closures spanning too many files, circular dependencies, or expensive grammars.
- Large MTOM attachments and unbounded disk/temp caching.

Enforce body/attachment size caps, depth/entity-expansion limits where supported, timeouts, concurrency caps, and monitor memory/GC. **EAPs are not file-size or execution-time limits.**

## 9. Applying This to Contract-First Spring Web Services

Spring-WS builds SOAP services from XSD/WSDL and typically processes XML through:

- `MessageDispatcherServlet` receiving HTTP/SOAP requests.
- `WebServiceMessageFactory` creating and parsing the SOAP Envelope (SAAJ or Axiom depending on project).
- `PayloadValidatingInterceptor` validating payloads against XSD.
- `PayloadTransformingInterceptor` transforming request/response payloads via XSLT if needed.
- `Jaxb2Marshaller` and endpoint adapters binding payloads to Java objects.
- `DefaultWsdl11Definition`/`CommonsXsdSchemaCollection` reading/importing/including XSDs when serving WSDL.

**These components do not necessarily share a single `SchemaFactory` or `TransformerFactory` instance.** Audit every XML loading path individually.

### 9.1. `PayloadValidatingInterceptor` Using Trusted Schemas

Server-side configuration example using a bundled XSD:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
class SoapValidationBeans {
    @Bean
    PayloadValidatingInterceptor ordersValidator() {
        PayloadValidatingInterceptor v =
            new PayloadValidatingInterceptor();
        v.setSchema(new ClassPathResource("xsd/orders/orders.xsd"));
        v.setValidateRequest(true);
        v.setValidateResponse(true);
        return v;
    }
}

@Configuration
class SoapValidationConfig implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    SoapValidationConfig(PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
~~~

This registers the interceptor as a **Spring-managed bean with lifecycle support**, not a complete standalone application. `@EnableWs`, servlet, endpoint adapters, and XML dependencies are assumed configured. Spring calls `afterPropertiesSet()` on bean initialization; avoid instantiating an unmanaged object and skipping lifecycle setup.

**Security point:** passing `ClassPathResource` for the root XSD **does not prove inner `xs:include`/`xs:import` statements are constrained**. Verify how Spring-WS and Spring XML loading/validators resolve the **entire dependency closure** and EAPs; run negative tests against external URL/file references. If a validation library does not expose `SchemaFactory` configuration directly, consider an application-controlled adapter/validator, compatible XML catalog/resolver mechanisms, or deployment-level JAXP security properties **backed by concrete tests**.

Never disable `validateRequest` or `validateResponse` just to bypass import errors. Keep validation aligned with the contract and threat model: network inputs normally require boundary validation; outbound validation helps catch server XSD regressions at some runtime cost.

### 9.2. `CommonsXsdSchemaCollection` and Dynamic WSDL

For multiple included/imported XSDs, Spring-WS documentation uses `CommonsXsdSchemaCollection` built on **Apache WS-Commons XML Schema**. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.commons.CommonsXsdSchemaCollection;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@Bean
public CommonsXsdSchemaCollection ordersSchemas() {
    CommonsXsdSchemaCollection schemas =
        new CommonsXsdSchemaCollection(
            new ClassPathResource("xsd/orders/orders.xsd"));

    schemas.setInline(true);
    return schemas;
}

@Bean
public DefaultWsdl11Definition ordersWsdl(
        CommonsXsdSchemaCollection ordersSchemas) {

    DefaultWsdl11Definition definition =
        new DefaultWsdl11Definition();

    definition.setPortTypeName("OrdersPort");
    definition.setLocationUri("/ws");
    definition.setTargetNamespace("urn:example:orders:v1");
    definition.setSchemaCollection(ordersSchemas);
    return definition;
}
~~~

`setInline(true)` inlines related XSDs into the generated WSDL per library behavior; **it is not a security setting**. `CommonsXsdSchemaCollection` exposes `setUriResolver(org.apache.ws.commons.schema.resolver.URIResolver)` for custom resolution; **that interface differs from JAXP's `org.w3c.dom.ls.LSResourceResolver`**. Do not assume a JAXP resolver applies to Apache WS-Commons.

Goal:

~~~text
Root WSDL/XSD loaded from approved classpath
      → Apache WS-Commons resolver fetches only valid imports/includes
      → Zero network/unknown URI access during startup or WSDL GET
      → Exact versioned XSD collection published via WSDL
~~~

Per Spring-WS Reference 4.1.4, `CommonsXsdSchemaCollection` has a default resolver handling classpath-relative imports, yet **verify actual behavior** when HTTP URLs, custom `URIResolver`s, or third-party XSDs are involved. In particular, **JAXP EAPs do not automatically govern Apache WS-Commons `URIResolver`**.

When a WSDL contract is approved and needs stable publication, you can **generate, review, and serve a static WSDL**. Spring-WS Reference also notes drawbacks of dynamic WSDLs (they can shift on framework upgrades and incur generation cost). Static WSDLs do not replace runtime validation/import security, yet reduce uncertainty in public contracts.

### 9.3. `PayloadTransformingInterceptor`: XSLT Imports Require Auditing

Spring-WS provides `PayloadTransformingInterceptor` to transform payloads between schema versions using configured stylesheets. Conceptual example:

~~~java
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor;

PayloadTransformingInterceptor transforming =
    new PayloadTransformingInterceptor();

transforming.setRequestXslt(
    new ClassPathResource("xslt/old-to-current.xsl"));
transforming.setResponseXslt(
    new ClassPathResource("xslt/current-to-old.xsl"));
~~~

**Do not assume "the stylesheet is on the classpath" is enough.** It could still contain `xsl:import href="https://..."` or `document('file:...')`. If the interceptor instantiates `TransformerFactory` internally, the custom factory settings from Section 7 **do not apply automatically**. Verify the Spring-WS version, `TransformerFactory` provider, and runtime JAXP properties; where deep control is required, build a dedicated transform component using a **hardened `TransformerFactory` + `URIResolver`** integrated cleanly into the pipeline.

When migrating schema versions, XSLT transforms **data** and must never break WS-Security signed content or bypass request validation. Test ordering across transformation, schema validation, and security against the contract.

### 9.4. JAXB Generated Classes and XSD Imports

When using **XJC/JAXB** to generate DTOs from XSDs, codegen tools also resolve `xs:import`/`xs:include`. That occurs at **build time** rather than server runtime, yet remains a supply-chain surface to control:

- Builds must use **pinned XSD dependencies** and approved resolvers/catalogs.
- Never let codegen fetch mutable public schemas over the network.
- Verify generated Java packages/`ObjectFactory`/`JAXBElement` align with the WSDL.
- Manage release artifacts and generated code as part of the contract.
- Still protect **runtime unmarshalling** against parser external entities even when the XJC build is secure.

A clean build does not prove the runtime SOAP parser is safe; a secure runtime cannot fix a codegen pipeline whose schemas were tampered with at build time.

### 9.5. WS-Security and XML Signature: Never Mutate Signed Messages to Fix Schema Imports

WS-Security may sign the SOAP Header, Body, or policy-selected XML parts. Mutating signed XML after signing or before verification (transforming data, adding/removing namespaces, or normalizing) can invalidate signatures.

Never resolve import errors by fetching unvetted schemas, disabling validation, or **rewriting raw XML before WS-Security verification**. Instead, distinguish:

1. **Schema/XSLT config error**: a trusted dependency failed to resolve; fix packaging, catalog, or resolver.
2. **XML parser/security rejection**: external DTD/URL blocked per policy; return a safe error.
3. **XSD/business validation error**: payload parsed safely yet violates the contract; return an appropriate SOAP Fault.
4. **WS-Security failure**: invalid token/signature/certificate; handle per security policy.
5. **HTTP/TLS failure**: connection lacked a SOAP response; do not force into a SOAP Fault.

## 10. Distinguishing Policy Blocks from Contract Configuration Failures

When blocking external access, the application may observe exceptions such as:

~~~text
SAXException / SAXParseException
TransformerConfigurationException
TransformerException
XMLStreamException
Spring bean initialization failure
SOAP Fault if validation fails inside the request pipeline
~~~

Never blindly convert every exception into a `SOAP Server Fault` exposing the attempted URL or file path. An XSD dependency error **at startup** should block deployment; partner-sent XML errors can map to a SOAP Client/Sender Fault per binding/policy with a safe message.

| Scenario | Cause | Safe Handling |
| --- | --- | --- |
| Approved `xs:import` not found | Missing artifact file or bad mapping. | **Fail startup/build**, fix bundle/resolver; never open network automatically. |
| Import to non-allowlisted hostname | Unapproved schema location. | Reject, no URL fallback; log categorized error code. |
| XSLT `xsl:include` missing file | Packaging/build error. | Fail stylesheet compilation; never run partial transforms. |
| XSLT `document()` uses external URL | Stylesheet/runtime requests unknown external resource. | Abort transform, return safe processing error; never fetch URI. |
| XML contains DTD/external entity | Input violates parser policy. | Reject at parse before JAXB/endpoint. |
| SOAP Body violates `xs:pattern` | Data fails XSD. | Return contract validation Fault; do not blame network. |
| Invalid WS-Security signature | Invalid signed references/token/certificate. | Security Fault; never bypass check to debug XSD. |
| SOAP client receives HTML `502` | Proxy or upstream returned no SOAP Envelope. | Transport error; do not parse as SOAP Fault. |

### 10.1. Logging Can Inadvertently Leak Sensitive URIs

If an exception contains a `systemId` pointing to an internal file path or URL with query tokens, logging the raw exception message leaks data. For security outcomes:

~~~text
event=XML_EXTERNAL_RESOURCE_BLOCKED
operation=CreateOrder
processor=SchemaFactory
referenceType=XSD_IMPORT
correlationId=corr-27a
source=trusted_schema_bundle
allowed=false
~~~

This is an **illustrative** log format, not default output. Log only controlled fields; avoid printing full XML Envelopes, raw `schemaLocation`s, URLs with secrets, UsernameTokens, SAML assertions, file contents, or stack traces in public logs. Technical details belong in access-controlled internal logs.

### 10.2. Protocol Blocking Differs from Destination Blocking

| Control | What It Blocks Well | What It Leaves Unsolved |
| --- | --- | --- |
| `ACCESS_EXTERNAL_SCHEMA=""` | Provider-initiated fetches of external schemas within EAP scope. | Resolvers loading resources directly, or source URLs passed directly by code. |
| `ACCESS_EXTERNAL_STYLESHEET=""` | Provider-initiated XSLT import/include/`document()` fetches within EAP scope. | Custom resolvers and extension functions. |
| Exact allowlist resolver | Maps only approved identifiers to local bytes. | Other parsers or outbound HTTP calls made directly by code. |
| Strict XML Catalog | Enables managed offline resolution. | Tampered catalogs or uncontrolled resolver fallback. |
| Network egress firewall | Restricts process/container outbound host/IP reachability. | Local file reads or CPU-heavy computation. |
| OS/container filesystem permissions | Limits readable files. | External SSRF or exfiltration via other components. |
| Limits/timeouts | Bounds size, CPU/heap, depth. | Does not replace trust and authorization checks. |

**Defense-in-depth** matters because a new library may instantiate its own XML processor, a custom resolver may bypass EAPs, or an operator might set `javax.xml.accessExternalSchema=all` during troubleshooting.

## 11. Test Matrix: Prove Zero External Access

Checking only that `SchemaFactory#setProperty(...)` runs without throwing is **not enough**. Test both directions:

- **Positive:** valid packaged XSDs/XSLTs still compile, validate, and transform accurately.
- **Negative:** schemas/stylesheets/XML with unapproved external references **are rejected and generate zero outbound network or local file accesses**.

### 11.1. Minimum Test Cases

| Case | Input Resource | Expectation |
| --- | --- | --- |
| Local XSD without imports | Simple `orders.xsd`. | Compiles cleanly; validates against schema. |
| Approved `xs:include` | `common.xsd` on classpath. | Resolved from bundle, zero network calls. |
| Approved `xs:import` | Partner URI mapped to local XSD. | Compiles with correct namespaces/types. |
| Unapproved HTTP `xs:import` | Test server URL not in allowlist. | Compilation fails; **zero HTTP requests** to that URL. |
| `xs:include` path traversal | `../unknown.xsd` or absolute path. | Resolver rejects; never opens input-chosen filesystem path. |
| Unapproved nested import | Approved schema includes an unknown resource. | Fails closed; zero network fallback. |
| Client `xsi:schemaLocation` | SOAP XML with external URL. | Ignores/rejects client-suggested schema; validates with fixed schema. |
| External DTD/entity | XML instance containing DOCTYPE. | Parser rejects before JAXB/endpoint. |
| Valid XSLT `xsl:include` | Approved `common.xsl`. | `Templates` compiles offline. |
| Unknown URL `xsl:import` | Unapproved URI. | `TransformerFactory` compile fails; zero connections. |
| Local XSLT `document()` | Approved `codebook.xml`. | Transform succeeds with expected output. |
| Remote XSLT `document()` | Unknown HTTP/HTTPS URI. | Runtime transform fails; **zero network requests**. |
| XSLT extension function | Stylesheet tries calling disallowed extension. | Rejected per processor policy. |
| Unapproved XSLT output path | Request suggests target file path. | Application writes no file; `Result` stays server-controlled. |
| Missing local import | Remove approved artifact/mapping in test. | Fails startup/build explicitly; never fetches from internet. |
| Mixed provider | Swap XML provider used by Spring-WS. | Feature/property support and security tests still pass. |
| Oversized or deep XML | Bounded, non-sensitive test payload. | Rejected per size/depth/time limits. |
| SOAP parser vs validator | SOAP Envelope with DOCTYPE blocked. | Request never reaches endpoint or causes side effects. |
| WS-Security failure | Invalid signature or tampered header. | Does not bypass security to reach transform/schema. |

This table is a **test plan**, not test results from this project. Test on the exact JDK, Spring-WS, provider, OS, and network policy of **the target deployment environment**; libraries can pick different internal parsers and defaults.

### 11.2. Network Assertion Diagram: Deny-by-Default Must Be Measurable

A safe testing approach runs a **team-owned HTTP test server** on loopback or an isolated test network with a request counter.

~~~mermaid
sequenceDiagram
    participant T as Unit/Integration Test
    participant P as XML Processor
    participant R as Approved Resolver
    participant H as Local HTTP Test Server

    T->>P: Compile XSD / transform XSLT
    P->>R: resolve external test URI
    alt Identifier allowlisted
        R-->>P: Bundled bytes from classpath
        P-->>T: Expected result
    else Identifier unapproved
        R--xP: Reject
        P-->>T: Expected exception
    end
    Note over H: HTTP request counter = 0
~~~

**Acceptance criterion:** after negative tests, the test server counts **0 requests**. Asserting an exception alone is insufficient because a parser might have opened a connection and thrown only on an invalid response. Tests must prove **zero network side effects**, optionally backed by egress-blocking network namespaces if the test environment supports them.

Never point tests at real production URLs, real metadata endpoints, or sensitive files. Use only dummy destinations or team-controlled test servers.

### 11.3. JUnit Test for Deny-All on `SchemaFactory`

Example test skeleton using an unapproved schema import:

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SchemaExternalAccessTest {

    @Test
    void disallowsRemoteSchemaImport() throws Exception {
        String xsd = """
            <xs:schema
              xmlns:xs="http://www.w3.org/2001/XMLSchema"
              xmlns:remote="urn:example:remote:v1"
              targetNamespace="urn:example:test:v1">
              <xs:import namespace="urn:example:remote:v1"
                  schemaLocation="http://127.0.0.1:18081/blocked.xsd"/>
              <xs:element name="Root" type="remote:RemoteType"/>
            </xs:schema>
            """;

        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        StreamSource source = new StreamSource(
            new StringReader(xsd));
        source.setSystemId("urn:test:root.xsd");

        // Root references a type in the imported namespace.
        // Integration tests should also assert HTTP hits = 0.
        assertThrows(
            org.xml.sax.SAXException.class,
            () -> factory.newSchema(source));
    }
}
~~~

**Caveat to avoid false positives/negatives:** the example references `remote:RemoteType` to force import resolution, yet `SAXException` could still be thrown because the **type is undefined** rather than proving the connection was blocked. In real tests, run a counting HTTP test server and assert **zero hits**, testing both compile-time imports and runtime `xsi:schemaLocation`.

If a provider behaves differently, **never blindly adjust `assertThrows` and assume security works**: analyze the actual semantics, choose a fixture that forces resolution, and verify zero connections occur.

### 11.4. XSLT Tests Must Cover Both Compile Time and Runtime

A stylesheet with `xsl:include href="https://example.test/blocked.xsl"` fails during `newTemplates(...)`. However, `document('https://example.test/blocked.xml')` may only execute during `transform(...)`.

Therefore cover all four:

~~~text
Test 1: TransformerFactory.newTemplates(XSLT with external import)
        → blocked before transform

Test 2: Compile allowed XSLT with document() remote URI
        → run Transformer.transform(...)
        → blocked during execution

Test 3: Compile allowed XSLT + known local common.xsl
        → succeeds, zero network

Test 4: Run allowed XSLT + known local codebook.xml
        → correct output, zero network
~~~

Assert **exact output correctness**, not merely "no exception thrown". If a resolver maps a wrong-version yet syntactically valid XSD/XSLT file, business logic can silently misbehave.

### 11.5. `MockWebServiceClient` Does Not Guarantee Every Layer Is Safe

`MockWebServiceClient` tests Spring-WS endpoints/interceptors inside the `ApplicationContext`. It is useful to verify:

- The XSD validator rejects invalid payloads.
- SOAP Faults match the version/contract.
- JAXB endpoints do not execute on rejected requests.
- Security interceptors reject bad headers/tokens.
- Validation/transforms do not corrupt business responses.

However, **mock SOAP tests do not verify full HTTP/TLS, reverse proxies, actual Axiom/SAAJ parser configs, external schema resolution, or network egress**. Separate integration tests are needed for startup schema compilation, JAXP providers, HTTP connection denial, and MTOM/streaming where applicable.

## 12. Sample Defensive Pipeline from Startup to Request

A complete design separates **startup/build-time** from **request-time**.

~~~mermaid
flowchart TD
    B["Build / CI"] --> C["Pinned XSD/XSLT artifacts and hashes"]
    C --> D["Compile Schema/Templates offline"]
    D --> E{"Resolves only known IDs?"}
    E -- "No" --> F["Fail build/startup"]
    E -- "Yes" --> G["Deploy app with EAP deny + egress controls"]

    G --> H["SOAP request from partner"]
    H --> I["HTTP size limits + TLS/security"]
    I --> J["Secure SOAP parser - no DTD/XXE"]
    J --> K["Spring-WS mapping + WS-Security"]
    K --> L["Validate XSD with trusted schema"]
    L --> M["Transform XSLT if needed, allowlist URIResolver"]
    M --> N["JAXB / business service"]
    N --> O["SOAP response/Fault"]
~~~

This diagram shows a **conceptual architecture**. Ordering among WS-Security, validation, and transformation must align with signatures, schema versions, and your actual interceptor chain; never assume transforming before or after signature verification is automatically safe across every contract.

### 12.1. Startup Checklist

At application startup:

1. Verify XSDs/XSLTs are bundled inside the JAR/container image with matching versions/hashes.
2. Construct XML processors with **FSP + deny-all EAPs** where supported.
3. Register fail-closed resolvers/catalogs for the approved set of imports/includes.
4. Compile `Schema`/`Templates` before accepting traffic.
5. Fail startup if XSD/XSLT references any file/URL outside the bundle or if a security property is rejected.
6. Log provider class/version and actual Spring-WS parser model.
7. Verify network egress rules and filesystem permissions.
8. Pass health/readiness gates only after trusted contract artifacts compile cleanly.

### 12.2. Request-Handling Checklist

When the server receives a SOAP request:

1. Bound HTTP size, attachment size, timeouts, and concurrency.
2. Parse SOAP with DTDs/external entities/XInclude restricted per policy.
3. Verify transport and WS-Security per contract.
4. Route to the endpoint and validate XML against the server-**chosen** schema.
5. If XSLT is used, apply only approved stylesheets, allowlist resolvers, and server-controlled outputs.
6. Never trust client-supplied `xsi:schemaLocation`, stylesheet URLs, or callback addresses to load resources.
7. Handle errors and classify SOAP Faults safely without leaking raw file paths, URLs, or secrets.
8. Attach controlled correlation/trace IDs for diagnostics.
9. Ensure zero business side effects when parsing, validation, or security fails.

### 12.3. Outbound Clients Also Need Protection

A Spring-WS `WebServiceTemplate` receives XML from partners or external services over HTTP. Even when the client initiates the request to a chosen URL, the XML response remains **untrusted input**; response parsers, unmarshallers, and XSLT adapters require the same policy.

Specifically, **valid mTLS or WS-Security signatures do not make arbitrary XSLT/XSD external references safe**: they authenticate peers/messages within their scope, not external resource allowlists. If a client runs `PayloadValidatingInterceptor` or custom transforms before JAXB, inspect that path's factories and resolvers independently of the server.

## 13. Troubleshooting: Intentional Blocks vs Configuration Bugs

| Symptom | Possible Cause | Proper Investigation / Fix |
| --- | --- | --- |
| `ACCESS_EXTERNAL_SCHEMA` denied | Unmapped XSD include/import or code using external location. | Check schema closure, base/`systemId`, and resolver allowlist; never set `"all"`. |
| `ACCESS_EXTERNAL_STYLESHEET` denied | Out-of-scope XSLT import/include/`document()`. | Check stylesheet package, compile-time and runtime `URIResolver`. |
| XML parser rejects disallowed DOCTYPE | Payload has DTD; disallowed by SOAP policy. | Reject input or fix partner to send valid XML; never re-enable XXE. |
| XSD relative include fails even though file exists | `StreamSource` missing `systemId` or resource unpackaged. | Set proper base URI; check classpath/packaging/resolver. |
| Schema compiles in dev, fails in prod | Dev has different network/files, missing artifact file, different JDK/provider. | Test offline, pin dependencies, compare JDK/classpath. |
| XSLT compiles yet transform fails | `document()` triggers only at runtime and gets blocked. | Test `URIResolver` at transform time; map local codebook or remove call. |
| EAPs set yet HTTP calls still occur | Resolver opens URL itself, another library makes HTTP calls, or different provider. | Audit resolvers, call stacks, socket telemetry/egress policy. |
| WSDL GET slow or depends on internet | Dynamic WSDL/`CommonsXsdSchemaCollection` imports from URL. | Bundle XSDs; configure Apache WS-Commons `URIResolver` or static WSDL. |
| Spring-WS `PayloadValidatingInterceptor` uses wrong schema | Missing import, mixed schema versions, or unresolved relative URI. | Audit XSD schema collection and full validation fixtures. |
| Request XSLT produces wrong response | Template version or import precedence changed. | Pin XSLT and dependencies; test output XML against contract. |
| JVM flags have no effect | Factory override or custom resolver bypasses EAP. | Check precedence, XML factory origin, and implementation. |
| StAX does not support FSP | `XMLInputFactory` has different APIs. | Set `SUPPORT_DTD=false`, external entities false, and blocking `XMLResolver`. |
| XSLT reports extension function blocked | FSP/provider-specific security policy. | Remove extension or review trusted transform; never blindly disable guards. |
| Property errors appear after Java upgrade | Newer provider/JDK handles security flags differently. | Read target JDK's JAXP guide and run negative tests. |
| SOAP Fault detail leaks file paths | Raw exception exposed. | Map errors safely; enforce redaction and permissions on logs. |
| Large MTOM causes heap/disk spikes | Library buffers attachments or lacks limits. | Test MIME/MTOM end-to-end; bound size and temp storage. |

**Recommended debugging workflow:**

~~~text
1. Identify whether failure occurred at build, startup, request, or transform runtime.
2. Record JDK, XML provider, Spring-WS version, and invoked method.
3. Identify the rejected reference: DTD, XSD import/include, XSLT import/document().
4. Compare systemId/baseURI against allowlist/catalog and bundled resources.
5. Run positive test with approved resource: must succeed offline.
6. Run negative test with local test URL: must make zero HTTP requests.
7. Check parser (SAX/DOM/StAX) + SchemaFactory/Validator/TransformerFactory.
8. Confirm SOAP Fault/HTTP error matches the right layer and leaks no secrets.
9. Verify egress policy, size limits, log volume, and zero side effects.
10. Only with verified evidence, adjust allowlists for approved contract changes.
~~~

Never "fix" issues with `ACCESS_EXTERNAL_SCHEMA="all"` or `ACCESS_EXTERNAL_STYLESHEET="all"`, and never disable WS-Security or XSD validation to bypass errors. Those shortcuts dismantle the exact defensive boundaries you need.

## 14. Scenario Exercises with Suggested Answers

### Scenario A — HTTPS XSD Import Breaks Startup

A team uses an XSD containing:

~~~xml
<xs:import
    namespace="urn:example:payments:v1"
    schemaLocation="https://schemas.example.test/payments/v1/payments.xsd"/>
~~~

After setting `ACCESS_EXTERNAL_SCHEMA=""`, the application fails to compile the schema. A teammate suggests changing it to `"https"`.

**Question:** Should all HTTPS access be enabled so the service starts?

**Answer:** No. `"https"` permits by **protocol**, placing no limit on host, path, or version. The proper fix is to **bundle the approved payments XSD**, map the exact URI + namespace in an `LSResourceResolver` or strict XML Catalog, compile offline, and verify outbound connections equal 0.

### Scenario B — XSLT Compiles Cleanly, Then Fails on Requests After Deployment

A stylesheet has no `xsl:import`, so `TransformerFactory.newTemplates(...)` passes. However, one transform branch triggered only for a certain order type uses:

~~~xml
<xsl:variable name="lookup"
              select="document('https://schemas.example.test/codebook.xml')"/>
~~~

With `ACCESS_EXTERNAL_STYLESHEET=""`, only requests hitting that branch fail.

**Answer:** `document()` can be evaluated **at runtime**, not compile time. Map the approved `codebook.xml` via `URIResolver` or remove the external document dependency. Test both compilation and transformation across data covering all XSLT branches while verifying zero network access.

### Scenario C — Resolver Silently Falls Back to URL Fetching

An application has a resolver:

~~~text
if (knownSystemId) return classpath schema
else return URL.openStream(systemId)
~~~

JAXP sets `ACCESS_EXTERNAL_SCHEMA=""`, yet tests show the server still sends HTTP requests.

**Answer:** A resolver opening URLs directly **operates outside the fallback controls governed by EAPs**. Make it fail closed on unknown IDs with zero network fetches; map only approved resources. Add a negative test verifying the HTTP test server receives **0** requests.

### Scenario D — Client Supplies `xsi:schemaLocation`

The SOAP Body has `xsi:schemaLocation="urn:example:orders:v1 http://127.0.0.1:18081/schema.xsd"`. A developer wants to extract that URL and call `SchemaFactory.newSchema(url)` to "validate against the client's chosen schema".

**Answer:** Never let clients choose the trusted schema. The service knows the `CreateOrder` contract from its published XSD/WSDL; use the `Schema` compiled from its bundle. Validate incoming XML against parser policy and the approved schema. Test that zero outbound HTTP requests hit `127.0.0.1`.

### Scenario E — XML Contains DOCTYPE Even With XSD Validator Enabled

An application uses `PayloadValidatingInterceptor` and `Jaxb2Marshaller`. The team assumes XSD validation already handles XXE.

**Answer:** **XSD validation does not replace parser hardening.** The parser can read/resolve external entities before the validator runs. Properly configure the SOAP message factory/parser (SAAJ/Axiom/StAX/SAX/DOM), block DTDs/entities/XInclude per policy, and bound resources. Test with a dummy DOCTYPE request in a safe environment.

### Scenario F — Signed XSLT Still Contains a `document()` URL

An XSLT release artifact is signed and packaged from CI, yet still contains `document('http://unreviewed.example.test/lookup.xml')`.

**Answer:** A signature proves the artifact was not tampered with; **it does not prove the stylesheet content lacks dangerous behavior**. Artifacts must undergo dependency review, `URIResolver` allowlisting, EAP enforcement, and offline testing. If a stylesheet needs dynamic lookup data, build a separate **trusted data retrieval service** with allowlists, authentication, timeouts, and caching rather than letting XSLT call URLs directly.

### Scenario G — Dynamic WSDL Import Breaks in Production

Dev starts up cleanly because `common.xsd` happens to sit on the developer's machine, whereas the production JAR omits it. WSDL GET and SOAP validation fail without internet access.

**Answer:** This is a **packaging/dependency closure bug**. Bundle all approved XSDs in the artifact, verify resources in CI, configure `CommonsXsdSchemaCollection`'s resolver properly, and never enable `http`/`file` to compensate. Consider publishing a reviewed **static WSDL** where contract stability matters.

### Scenario H — Blocked External XSDs, Forgot External XSLT

A team configures:

~~~text
javax.xml.accessExternalSchema=
javax.xml.accessExternalDTD=
~~~

and assumes all XML processing is now network-isolated.

**Answer:** `javax.xml.accessExternalStylesheet=` is still missing for XSLT imports/includes/`document()`; also audit `TransformerFactory`, `URIResolver`, and extension functions. No property automatically governs standalone HTTP clients or output `Result`s.

### Scenario I — Valid XML Signature, Then Stylesheet Transforms the Body

An interceptor transforms the Body via XSLT after WS-Security verifies the signature; the application then processes the transformed JAXB object.

**Answer:** Audit **the trust chain and semantics of the signed data**. Verification authenticates the pre-transform Body, yet business logic consumes post-transform data. If transforming is permitted, prove the transform is trusted, versioned/governed by policy, and preserves authorization invariants. Never treat "signature verified" as proof that arbitrary XSLT output was signed by the partner.

### Scenario J — Security Works in Mocks, Fails Under Axiom

Mock tests pass using a simple `StreamSource`. Production runs Axiom streaming with payload caching disabled; a validation/transform interceptor consumes the stream before the JAXB endpoint reads it.

**Answer:** This is a **pipeline/streaming interaction**, not necessarily a security property failure. Test with the exact production message factory and streaming settings; ensure validation, security, and transforms do not exhaust one-shot payloads prematurely. Never disable XML security or validation to work around a consumed stream.

## 15. Self-Check Questions

1. How do `xs:include` and `xs:import` differ regarding namespaces and schema resolution?
2. Does `xsi:schemaLocation` in a SOAP request force the server to download the client's URL? Why or why not?
3. Which paths does `XMLConstants.ACCESS_EXTERNAL_SCHEMA=""` block, and which paths can still execute through custom resolvers?
4. Why are `"file"` and `"https"` not equivalent to directory/hostname allowlists?
5. Why is `FEATURE_SECURE_PROCESSING` helpful yet insufficient without testing providers and resolvers?
6. Which types of references do `SchemaFactory#setResourceResolver` and `TransformerFactory#setURIResolver` handle?
7. Why can returning `null` or opening arbitrary URLs inside a resolver defeat a deny-by-default design?
8. How do `xsl:include` and `document()` differ in when they access resources?
9. Can `Templates` be shared across requests? Should a mutable `Transformer` or `Validator` be shared across threads?
10. Once DTDs are blocked in the DOM parser, why must `SchemaFactory` and `TransformerFactory` still be hardened?
11. Which processors do server-side `PayloadValidatingInterceptor` and `PayloadTransformingInterceptor` use, and why audit their internal factories/providers?
12. Does `CommonsXsdSchemaCollection#setUriResolver` share the same interface as JAXP's `LSResourceResolver`?
13. Why is `CommonsXsdSchemaCollection#setInline(true)` not an SSRF defense?
14. How can a negative test prove **zero HTTP requests** were sent rather than merely asserting an exception?
15. If the XML parser rejects a DTD and the SOAP client gets a Fault, should DTDs be re-enabled so the endpoint accepts the request?
16. If an approved schema is missing from the JAR, should startup fail or fetch it from the internet?
17. Why do TLS/mTLS and WS-Security not replace blocking XSLT external resource access?
18. Which controls beyond JAXP EAPs are needed against DoS, local file reads, and callback SSRF?
19. When changing JDK or `TransformerFactory` providers, which security test suites must be re-run?
20. Why can logging full `systemId`s or URLs with query strings leak sensitive information?

## 16. Secure Implementation Checklist

| Item | Acceptance Condition |
| --- | --- |
| Inventory of XML processors | Know exactly where SAX/DOM/StAX, `SchemaFactory`, `Validator`, `TransformerFactory`, and providers are created. |
| Pinned XSD contracts | All XSDs/imports/includes are bundled, versioned, and reviewed. |
| Offline schema compilation | `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""` applied to relevant JAXP providers. |
| `LSResourceResolver`/catalog | Maps only exact known IDs to local bytes; zero URL fallback. |
| Base URI/`systemId` | `StreamSource` sets sensible `systemId`; relative references do not depend on arbitrary working dirs. |
| Pinned XSLT stylesheets | Main stylesheets and imports/includes/codebooks reviewed; never accept arbitrary stylesheets from SOAP inputs. |
| `TransformerFactory` EAPs | `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_STYLESHEET=""` set on factories where supported. |
| `URIResolver` | Deny-by-default; same policy for compile time and runtime `document()`. |
| XSLT extension controls | Extension functions restricted per provider; never run untrusted stylesheets with high privileges. |
| Secure parsers | DTDs/external entities/XInclude restricted, paired with memory/depth/input limits. |
| Validator isolation | Compiled `Schema` trusted; fresh `Validator` per request with proper security attributes. |
| Transformer isolation | `Templates` reused appropriately; fresh `Transformer` per request with trusted `Result` targets. |
| Spring-WS validation | `PayloadValidatingInterceptor` uses the right schema and tests the import closure. |
| Spring-WS XSLT | `PayloadTransformingInterceptor`/custom transforms never fetch external URLs. |
| WSDL/XSD publication | `CommonsXsdSchemaCollection`/static WSDLs have no uncontrolled network dependencies. |
| JAXB/contract compatibility | DTOs generated from pinned XSDs; input parsers and unmarshalling hardened. |
| WS-Security and TLS | Signature/credential/certificate validation works; XML transforms never break trust boundaries. |
| Deny network tests | Invalid XSD/XSLT/DTD throws errors with 0 outbound requests to test servers. |
| Positive offline tests | Approved imports/includes/`document()` still work and outputs match XSD. |
| Error handling | SOAP Faults/logs use safe error codes; leak no file paths, tokens, or raw XML. |
| Infrastructure | Network egress policy, filesystem permissions, timeouts, body/attachment limits. |
| CI/deployment | Fail build/startup if artifacts are missing or provider rejects security config. |
| Post-upgrade | Re-run test matrix on exact JDK, Spring-WS, JAXB, XML/XSLT engine versions. |

### 16.1. Quick Decision Flow

~~~mermaid
flowchart TD
    A["Does XML need an external resource?"] --> B{"Reviewed and version-pinned?"}
    B -- "No" --> C["Do not auto-fetch: reject or redesign"]
    B -- "Yes" --> D{"Can it be bundled locally?"}
    D -- "Yes" --> E["Bundle + exact resolver/catalog + EAP deny"]
    D -- "No" --> F["Separate trusted integration service + network allowlist"]
    E --> G["Negative network tests + positive offline tests"]
    F --> G
    G --> H{"Compile, transform, security, JAXB pass?"}
    H -- "No" --> I["Fail startup/tests, fix contract/config"]
    H -- "Yes" --> J["Deploy with monitoring, size limits, egress"]
~~~

**When is dynamic fetching genuinely needed?** If lookup data changes frequently, build a **controlled data-retrieval service** outside the XML parser using URL allowlists, authentication, caching, timeouts, and verification. Then pass verified values into business logic or transforms as explicit inputs. Never turn `schemaLocation` or `document($url)` into a general-purpose HTTP client.

## 17. Official References and Verification Sources

Consult the official documentation matching your Java and Spring-WS versions:

- **Oracle — [JAXP Security Guide (Java 17)](https://docs.oracle.com/en/java/javase/17/security/java-api-xml-processing-jaxp-security-guide.html)**: EAPs, `FEATURE_SECURE_PROCESSING`, resolvers/catalogs, limits, and precedence.
- **Oracle — [JAXP Security Guide (Java 25)](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)**: updates on properties, XML processors, DTDs, and strict external access policies in newer JDKs.
- **Java SE 17 — [XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html)**: definitions of `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and `ACCESS_EXTERNAL_STYLESHEET`.
- **Java SE 17 — [SchemaFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)**: `newSchema`, `setResourceResolver`, and external schema/DTD limits.
- **Java SE 17 — [Validator](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/validation/Validator.html)**: validator lifecycle, `setResourceResolver`, and validation-time lookups.
- **Java SE 17 — [TransformerFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/transform/TransformerFactory.html)**: `setURIResolver`, `newTemplates`, and external stylesheet/document restrictions.
- **Spring Web Services — [Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: contract-first, `PayloadValidatingInterceptor`, `PayloadTransformingInterceptor`, `CommonsXsdSchemaCollection`, and WSDL.
- **Spring Web Services — [AbstractValidatingInterceptor API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/interceptor/AbstractValidatingInterceptor.html)**: `setSchema`, `setSchemas`, `setXsdSchemaCollection`.
- **Spring Web Services — [CommonsXsdSchemaCollection API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/xml/xsd/commons/CommonsXsdSchemaCollection.html)**: WS-Commons `URIResolver`, `setXsds`, and `setInline`.
- **Spring Web Services — [PayloadTransformingInterceptor API 4.1.1](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/server/endpoint/interceptor/PayloadTransformingInterceptor.html)**: XSLT transforms in server interceptors.

Implementation-specific flags and defaults vary across Java/Spring-WS/provider versions; **never apply configuration from newer docs to older JARs without verification**.

### Key Takeaways

- **XSD `xs:include`/`xs:import` and XSLT `xsl:include`/`xsl:import`/`document()` can cause XML processors to fetch external resources**; an XXE-hardened parser alone does not govern all these paths.
- **JAXP EAPs:** `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_SCHEMA=""`, and `ACCESS_EXTERNAL_STYLESHEET=""` are core settings blocking provider-initiated external lookups. **FSP is complementary**, not a replacement for real testing.
- **Resolvers/catalogs must fail closed.** An `LSResourceResolver` or `URIResolver` that opens unapproved URLs **bypasses EAP protections**; map only exact known identifiers to bundled bytes without network fallback.
- **XSLT has two external access stages:** imports/includes at compile time, and `document()` at transform time. Protect both `TransformerFactory` and `Transformer`/resolvers.
- **Spring-WS spans multiple XML processors** across SOAP message factories, schema validation, XSLT interceptors, JAXB, and WSDL generation. Audit every implementation/provider, especially Apache WS-Commons' separate resolver.
- **Never let clients pick schemas or stylesheets via URLs in the SOAP Body**; validate against server-owned XSD/WSDL. Never disable validation or WS-Security to work around broken imports.
- **Security tests must verify behavior:** approved resources load offline; unapproved resources fail with **zero network/file access** and zero business side effects. Combine with egress controls, permissions, and resource limits.
