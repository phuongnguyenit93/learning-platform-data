# Detecting Invalid Schemas and Resolving Cross-File References

In a **contract-first** SOAP system, the XSD serves as the contract defining XML structure and data types. Spring Web Services (Spring-WS) services typically use XSDs to publish WSDLs, generate Java classes via JAXB/XJC, validate SOAP payloads at endpoints, and support SOAP clients on external systems. A broken XSD or misconfigured file reference can cause **the entire integration to fail before any business logic runs**.

This lesson belongs to the **XSD Design** chapter. Its goal is to distinguish failure layers, pinpoint why tools fail to find type or element definitions, clarify `xs:include` and `xs:import`, build standalone schema verification pipelines, and handle reference resolution reliably when packaging and deploying Spring-WS. These choices directly affect WSDL, JAXB, SOAP Faults, validating interceptors, and enterprise interoperability.

## 1. Identify Which Layer the Error Lives In

"Invalid schema" is often used loosely for very different failures. In practice, check these distinct layers:

| Layer | Question | Example Failure |
| --- | --- | --- |
| **XML well-formedness** | Is the XSD file itself syntactically valid XML? | Missing closing tag, unbound namespace prefix, unescaped `&` |
| **XSD structure** | Does the schema comply with XML Schema grammar? | Placing `xs:element` in a disallowed slot, putting `minOccurs` on a global element |
| **Schema linking** | Do `include`, `import`, and QNames resolve properly? | Missing `common-types.xsd`; importing wrong `targetNamespace`; `type="com:MoneyType"` not found |
| **XSD model consistency** | Do declarations conflict or introduce ambiguity? | Duplicate global declarations; content model violating Unique Particle Attribution |
| **XML instance validity** | Does a specific SOAP Body conform to the compiled XSD set? | `orderId` contains letters; missing required field; wrong `xs:sequence` order |
| **WSDL contract** | Does WSDL reference the right XSDs, operations, and bindings? | `wsdl:part` points to a non-existent element; unreachable import URL |
| **Business and security** | Is schema-valid data permitted to execute? | Order ID does not exist; invalid WS-Security token |

These layers do not substitute for one another. An `orders.xsd` file can be completely well-formed XML yet **fail to compile into a schema** due to a missing import. Conversely, a schema may compile cleanly yet reject a `GetOrderRequest` payload for bad data types. Even schema-valid XML can produce a SOAP Fault due to business rules.

To diagnose systematically, trace **root XSD → dependency files → compiled model → sample payloads → published WSDL**. Never tweak Spring-WS endpoints or JAXB models before confirming the schema compiles cleanly.

## 2. Understanding QNames, `targetNamespace`, and Definition References

XSD uses QNames (*qualified names*) to identify schema components. A QName pairs a **namespace URI** and a **local name**. Example:

```xml
<xs:element name="totalAmount" type="com:MoneyType"/>
```

When `com` is declared as:

```xml
xmlns:com="https://example.com/common/v1"
```

`com:MoneyType` identifies the type with expanded name `{https://example.com/common/v1}MoneyType`. Prefix `com` is just an alias within that XML file; you can swap in another prefix bound to the same URI without changing the referenced component.

Distinguish three things:

1. **`targetNamespace`** on `xs:schema`: the namespace of global components declared inside that XSD.
2. **`xmlns:prefix`**: declares an alias for referencing QNames; it does not create or load any types by itself.
3. **`schemaLocation`**: hints at the physical location of another XSD document so compilers/validators can load and link it.

Namespaces often look like URLs, yet the URI itself **is not an automatic download path for XSDs**. Two schemas can have valid namespaces without any web server hosted at the namespace URI. Conversely, physical XSD file paths can change while the published contract namespace remains unchanged.

For example, `type="MoneyType"` and `type="com:MoneyType"` do not necessarily point to the same definition. In XSD QName attributes like `type` and `ref`, you must **write the explicit namespace prefix**; never assume `targetNamespace` automatically applies to an unprefixed QName. A clear, testable convention is declaring `xmlns:tns` or `xmlns:com` and using that prefix explicitly in `type`/`ref`.

## 3. `xs:include` and `xs:import`: Both Load Schemas, With Different Scopes

This pair causes the most frequent bugs when splitting a contract across multiple files.

| Feature | `xs:include` | `xs:import` |
| --- | --- | --- |
| Purpose | Merge declarations from the **same target namespace** | Reference components from a **different namespace** |
| Key attribute | `schemaLocation` | `namespace`, usually paired with `schemaLocation` |
| Loaded schema's namespace | Normally must match the including schema's `targetNamespace`; *chameleon* exception exists | Must match the imported `namespace` when loaded |
| Automatically binds a QName prefix? | No | No |
| Typical use | Split order types into `order-types.xsd` | Reuse shared money types from `common-types.xsd` |

### Using `xs:include` for the Same Namespace

```xml
<xs:include schemaLocation="order-types.xsd"/>
```

Both the including schema and the included schema can declare:

```xml
targetNamespace="https://example.com/orders/v1"
```

If `order-types.xsd` instead declares `targetNamespace="https://example.com/common/v1"`, that include violates namespace rules. When referencing types in another namespace, switch to `xs:import`.

One exception to know is **chameleon include**: an included schema without a `targetNamespace` can be adopted into the including schema's namespace. This helps reuse unnamespaced structures, yet causes confusion if multiple schemas include the same file. In enterprise SOAP contracts, define an explicit namespace strategy and avoid chameleon includes unless genuinely needed.

### Using `xs:import` for a Different Namespace

```xml
<xs:import namespace="https://example.com/common/v1"
           schemaLocation="../common/common-types.xsd"/>
```

Here `namespace` is the **URI identifying components**. `schemaLocation` points to a concrete location tools may try resolving. `schemaLocation` on `xs:import` may be omitted per XML Schema; when omitted, processors need another way to locate imported components, such as preloaded schemas or a catalog resolver. Hence **an import without a location does not guarantee tools will find the schema automatically**.

To use `MoneyType` from the common schema, the importing file also needs a prefix binding:

```xml
xmlns:com="https://example.com/common/v1"
```

and the reference:

```xml
<xs:element name="total" type="com:MoneyType"/>
```

Adding `xmlns:com` without `xs:import` fails to find the definition; adding `xs:import` while using the wrong QName fails identically.

## 4. Complete Example: One Contract Split Across Three XSD Files

Let us design an order-lookup service. To reuse currency/money types, split the schema as shown:

```text
schemas/
├── common/
│   └── common-types.xsd
└── orders/
    ├── order-types.xsd
    └── orders.xsd
```

The three files below form a **complete working set ready to compile XSDs together**.

### File 1 — `schemas/common/common-types.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.com/common/v1"
           xmlns:com="https://example.com/common/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="CurrencyCode">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="MoneyType">
        <xs:sequence>
            <xs:element name="amount" type="xs:decimal"/>
            <xs:element name="currency" type="com:CurrencyCode"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
```

This schema defines `{https://example.com/common/v1}MoneyType` and `CurrencyCode`. Due to `elementFormDefault="qualified"`, child elements `amount` and `currency` also carry the `common/v1` namespace in XML instances.

### File 2 — `schemas/orders/order-types.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NEW"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>
</xs:schema>
```

This file shares the same namespace as `orders.xsd`, so it can be included.

### File 3 — `schemas/orders/orders.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           xmlns:com="https://example.com/common/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:include schemaLocation="order-types.xsd"/>
    <xs:import namespace="https://example.com/common/v1"
               schemaLocation="../common/common-types.xsd"/>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="ord:OrderStatusType"/>
                <xs:element name="total" type="com:MoneyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Relationship diagram:

```mermaid
flowchart LR
    A["schemas/orders/orders.xsd<br/>namespace: orders/v1"] -->|"xs:include<br/>same namespace"| B["schemas/orders/order-types.xsd<br/>OrderStatusType"]
    A -->|"xs:import<br/>different namespace"| C["schemas/common/common-types.xsd<br/>MoneyType / CurrencyCode"]
    D["WSDL / JAXB / Spring-WS"] -->|"compiles from entrypoint schema"| A
```

`orders.xsd` is the **entrypoint** of this example: the compiler starts here and follows both references. `order-types.xsd` does not need to re-import `orders.xsd` because they share one namespace. `common-types.xsd` has no knowledge of orders, keeping the common schema reusable.

A schema-valid XML response:

```xml
<ord:GetOrderResponse
    xmlns:ord="https://example.com/orders/v1"
    xmlns:com="https://example.com/common/v1">
    <ord:status>PAID</ord:status>
    <ord:total>
        <com:amount>125.50</com:amount>
        <com:currency>USD</com:currency>
    </ord:total>
</ord:GetOrderResponse>
```

Notice `ord:total` is an **element declared in the orders schema**, while its child elements `com:amount` and `com:currency` belong to the **`MoneyType` schema**. Changing `com:amount` to `ord:amount` keeps the XML well-formed yet makes it XSD-invalid.

## 5. How Are `schemaLocation` Paths Resolved?

Most linking failures stem from the **base URI**. Paths in:

```xml
<xs:include schemaLocation="order-types.xsd"/>
<xs:import namespace="https://example.com/common/v1"
           schemaLocation="../common/common-types.xsd"/>
```

are references **relative to the URI of the enclosing XSD document** (or the base URI given to the processor). They are not automatically relative to:

- the project root directory;
- the JVM working directory;
- the SOAP client's directory;
- the `targetNamespace` path;
- the SOAP endpoint URL.

For instance, if `orders.xsd` loads from `file:/app/schemas/orders/orders.xsd`, the two references normally resolve to:

```text
file:/app/schemas/orders/order-types.xsd
file:/app/schemas/common/common-types.xsd
```

If a tool receives only an `InputStream` **without a system ID/base URI**, it may have no directory context to locate `order-types.xsd`. In Java applications, loading schemas from a `File`, `URL`, or `StreamSource` with an explicit `systemId` is far easier to control.

For resources inside a JAR, URLs look like `jar:file:...!/schemas/orders/orders.xsd`; reference resolution then depends on the parser, resource resolver, and packaging layout. **Never assume two XSDs can locate each other merely because both sit somewhere on the classpath.**

### A Path That Works in Development Can Break After Packaging

Suppose an absolute path is used:

```xml
<xs:include schemaLocation="C:/dev/project/schemas/orders/order-types.xsd"/>
```

When deployed to Linux, containers, or partner environments, that path no longer exists. Similarly, `../common/common-types.xsd` works in the source tree yet breaks if a pipeline packages `orders.xsd` without copying the `common` directory.

Designs should **bundle the full dependency schema set**, preserve relative directory layouts, or use an explicitly configured XML Catalog resolver. When WSDL is published over HTTP, verify resolution from an external client's perspective, since relative URLs may resolve against the WSDL URL fetched by the client.

## 6. Common Errors and Diagnostic Messages

Different XSD processors (JAXP/Xerces, XJC, IDEs, XML tooling) emit different error codes and wording. The table below lists **typical message patterns**, not exact strings across every version:

| Symptom / Similar Message | Likely Cause | How to Check |
| --- | --- | --- |
| `Content is not allowed in prolog` | File is not valid XML; unexpected bytes before root | Open exact file; inspect encoding, BOM/contents, and root tag |
| `The prefix ... is not bound` | Missing `xmlns:...` declaration | Inspect QNames and prefixes in each file |
| `schema_reference.4: Failed to read schema document` | Wrong location, HTTP error, permissions, or resolver blocked access | Log the resolved URI; confirm file/URL exists |
| `src-include` or include namespace mismatch | `xs:include` points to a schema with a different `targetNamespace` | Compare both files' `targetNamespace`; consider `xs:import` |
| `src-import` or import namespace mismatch | `namespace` in import does not match the loaded schema | Compare exact URIs, including casing and trailing `/` |
| `src-resolve: Cannot resolve the name ...` | QName undeclared or dependency schema not loaded | Check `type`, `ref`, import/include, and dependency files |
| `Two global ... have the same name` | Duplicate QName declarations when merging schemas | Audit included files, entrypoints, and duplicate definitions |
| `cos-nonambig` or `Unique Particle Attribution` | Ambiguous content model (two branches match the same element) | Inspect `xs:choice`, wildcards, and adjacent optional elements |
| `cvc-elt.1.a: Cannot find the declaration of element` | XML instance root QName not in loaded schema | Check root namespace, schema entrypoint, and document type |
| `cvc-complex-type.2.4...` | XML instance missing or misordered elements | Compare against `xs:sequence` and `minOccurs` |
| XJC reports type not found | Incomplete schema graph or incompatible custom bindings | Compile XSD standalone first, then check codegen settings |

Do not fixate solely on the first downstream error. When an `xs:import` fails to load, the parser can emit dozens of cascading `src-resolve` errors wherever types from that namespace are referenced. **Fix the root file-loading error first**, then recompile to see what remains.

### Error Examples and Fixes

**Mistake 1: using include for a different namespace.**

```xml
<!-- Wrong if common-types.xsd has targetNamespace common/v1 -->
<xs:include schemaLocation="../common/common-types.xsd"/>
```

Fix:

```xml
<xs:import namespace="https://example.com/common/v1"
           schemaLocation="../common/common-types.xsd"/>
```

**Mistake 2: right import, wrong QName reference.**

```xml
<!-- Wrong: type does not live in the unprefixed namespace -->
<xs:element name="total" type="MoneyType"/>
```

Fix to `type="com:MoneyType"` after declaring `xmlns:com` with the exact URI. Never "fix" this by copying `MoneyType` into the orders schema, which duplicates models across systems.

**Mistake 3: namespaces that look alike to the eye but differ strictly.**

```xml
<!-- Import specifies trailing / -->
<xs:import namespace="https://example.com/common/v1/"
           schemaLocation="../common/common-types.xsd"/>
```

If `common-types.xsd` declares `targetNamespace="https://example.com/common/v1"` (no trailing `/`), the two namespaces **are different**. No rule strips trailing slashes or normalizes casing to equate them.

**Mistake 4: dependency file exists, yet resolver looks in the wrong place.** If `orders.xsd` loads from a stream without a source URI, supply a `systemId` on the source, load via `new File(...)` / clean URL, or attach an `LSResourceResolver`/XML Catalog. Never rewrite every `schemaLocation` to production HTTP URLs just to make local tests pass.

## 7. Standalone Schema Verification Workflow in Java

Before generating JAXB models or starting Spring-WS, **compile the schema entrypoint** with an XML Schema processor. In Java, JAXP's `SchemaFactory` compiles XSDs and `Validator` validates XML instances against the compiled `Schema`.

The example below runs on modern Java with JAXP, accepting XSD and XML instance paths as arguments. It permits loading dependency schemas via **file paths** while blocking arbitrary HTTP(S) resource access:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.xml.sax.SAXParseException;

public final class CheckXsd {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: java CheckXsd <entrypoint.xsd> <instance.xml>");
        }

        File xsd = new File(args[0]);
        File xml = new File(args[1]);
        if (!xsd.isFile() || !xml.isFile()) {
            throw new IllegalArgumentException("XSD or XML file not found");
        }

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        // Allow import/include resolution only via file: URIs.
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");

        try {
            // newSchema(File) supplies a system ID from the file's URI.
            // Compiles all includes/imports before reading the XML instance.
            Schema schema = factory.newSchema(xsd);
            System.out.println("XSD compiled successfully");

            Validator validator = schema.newValidator();
            validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");
            validator.validate(new StreamSource(xml));
            System.out.println("XML instance is valid");
        } catch (SAXParseException ex) {
            System.err.printf("File: %s, line %d, column %d%n",
                    ex.getSystemId(), ex.getLineNumber(),
                    ex.getColumnNumber());
            System.err.println(ex.getMessage());
            throw ex;
        }
    }
}
```

Example usage with `GetOrderResponse.xml` containing the valid response from Section 4:

```text
javac CheckXsd.java
java CheckXsd schemas/orders/orders.xsd GetOrderResponse.xml
```

These are **reference commands to run in an appropriate project**, not commands already executed during this lesson. When the paths and three XSD files are right, compilation succeeds and the instance validates. If you remove `order-types.xsd`, `newSchema(...)` fails before `validator.validate(...)`; if you keep the schemas intact yet change `<com:currency>USD</com:currency>` to `EUR`, the error occurs during **instance validation**.

The default JAXP `SchemaFactory` for `XMLConstants.W3C_XML_SCHEMA_NS_URI` normally targets **XML Schema 1.0**. If a contract uses **XSD 1.1** features like `xs:assert`, explicitly select and test an XSD 1.1-capable processor; do not assume every Spring/JAXB tool supports XSD 1.1 syntax.

### Why Have Both "Compile" and "Validate" Steps?

Compiling the schema catches structural schema errors, missing definitions, and broken includes/imports. Validating XML instances catches bad values or misordered elements. Calling `JAXBContext` to unmarshal without schema validation can let errors like `orderId=-1`, out-of-enum strings, or missing required fields slip through silently.

When managing multiple XSD entrypoints, test each published contract and its schema bundle separately. `SchemaFactory.newSchema(Source[])` can compile an array of sources, yet duplicate definitions or namespace conflicts must be fixed properly rather than forcing every file into one array.

## 8. Ensuring Resolvers Work Offline Without Internet Access

Enterprise environments require reproducible builds, offline testing, and zero unexpected schema downloads. If an XSD references a URL:

```xml
<xs:import namespace="https://partner.example.com/common/v1"
           schemaLocation="https://partner.example.com/xsd/common-types.xsd"/>
```

CI environments may lack internet access, remote servers may mutate schemas, or network timeouts may break builds. One solution is **committing versioned schema snapshots into the repository/artifact** and using an **XML Catalog** or resolver to map published URIs to local resources.

Illustrative XML Catalog file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <uri name="https://partner.example.com/xsd/common-types.xsd"
         uri="schemas/common/common-types.xsd"/>
</catalog>
```

Here, `uri` is relative to the **catalog file's** base URI. You must explicitly configure the schema processor or build plugin to use the catalog; **merely dropping a catalog file into the project does not make JAXP parsers, Spring-WS, or XJC use it automatically**. Depending on the toolset, use XML Catalog, `LSResourceResolver`, `EntityResolver`, or JAXB plugin options.

In Java, attach a resolver to `SchemaFactory` via `setResourceResolver(...)` (`org.w3c.dom.ls.LSResourceResolver`). The resolver must inspect `namespaceURI`, `systemId`, and `baseURI` properly; when returning an `LSInput`, supply consistent content and system IDs so nested imports/includes continue resolving.

### XML Security Note

XSD references are inputs that can cause processors to fetch external resources if left unrestricted. For untrusted schemas or SOAP payloads:

- Restrict permitted protocols via `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and parser security settings.
- Never unconditionally allow `file:`, HTTP(S), or internal network access in production; the JAXP sample in Section 7 allows `file:` strictly for testing **trusted local schemas**.
- Use source- and version-controlled schemas; never let resolvers fetch arbitrary client-supplied URLs.
- Enable secure processing on all active parsers and test resource limits directly.

**XML Schema validation does not replace WS-Security.** Schema validation constrains data shapes, while verifying XML signatures, certificates, timestamps, and tokens in SOAP belongs to message security. Configure both whenever the contract requires them.

## 9. Applying This to JAXB/XJC and Spring Web Services

Typical contract-first workflow:

```mermaid
flowchart TD
    A["Design orders.xsd and dependencies"] --> B["Compile full XSD set and check URIs"]
    B --> C["Validate sample request/response XMLs"]
    C --> D["Generate JAXB classes from schemas"]
    D --> E["Configure Spring-WS endpoint + marshaler"]
    E --> F["Publish WSDL and verify imports"]
    F --> G["SOAP client generates/reads live WSDL"]
    G --> H["Interoperability and SOAP Fault testing"]
```

### JAXB/XJC Must See the Exact Same Schema Graph

Suppose `GetOrderResponse` uses `com:MoneyType`. When generating JAXB classes, XJC must resolve `orders.xsd` → `common-types.xsd`. Passing only one file without preserving reference paths causes XJC to report `MoneyType` missing.

Practical checks:

1. Align the codegen plugin's **schema entrypoint** and input paths with the directory structure.
2. Verify the build copies all dependent schemas where the compiler can find them.
3. If using an XML Catalog, wire the catalog into both schema validation **and** code generation.
4. When splitting namespaces, check generated JAXB packages; avoid colliding Java class names across different namespaces.
5. Never build against one XSD version while serving a different XSD in the published WSDL; that causes runtime failures despite clean Java compilation.

In modern Java projects, JAXB libraries use `jakarta.xml.bind`, while older projects may use `javax.xml.bind`. This is a build/runtime API difference and does not alter `xs:include`, `xs:import`, or XSD QName rules.

### Spring-WS Loading Schemas and Validating SOAP Payloads

Simple classpath resource configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersSchemaConfig {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("schemas/orders/orders.xsd"));
    }
}
```

Assume all three XSD files are packaged preserving structure under `src/main/resources/schemas/`. This illustrates locating the entrypoint resource for Spring-WS; **how dependent schemas resolve still depends on Spring-WS, the underlying parser, and any configured resolvers**. For complex, multi-namespace contracts or auto-generated WSDLs, test the entire XSD collection using the appropriate mechanism for your Spring-WS version rather than assuming one `SimpleXsdSchema` handles every case automatically.

The schema can power `PayloadValidatingInterceptor` when registered in the message pipeline. When a SOAP request sends `<ord:GetOrderRequest>` missing `ord:orderId`, schema validation catches the missing field. When a request binds `xmlns:ord` to the wrong URI, it fails to match the XSD global element or fails `@PayloadRoot` dispatch.

Valid XSD does not guarantee business success. A positive `orderId` may not exist in the database; the app then handles the business error and returns a SOAP Fault per convention. Keep **validation errors** distinct from **business errors** in logs, metrics, and tests.

## 10. WSDL Can Be Valid While XSD Paths Are Still Broken

A WSDL 1.1 document normally embeds or references schemas in `wsdl:types`. Illustrative example:

```xml
<wsdl:types xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:schema targetNamespace="https://example.com/orders/v1">
        <xs:include schemaLocation="schemas/orders/orders.xsd"/>
    </xs:schema>
</wsdl:types>
```

This snippet assumes `wsdl:types`'s base URI is valid and the wrapper `xs:schema` shares `orders.xsd`'s namespace. When serving a **static WSDL**, ensure reference paths resolve from the **WSDL URL clients actually fetch**, not only from source files in the repository.

If WSDL is published at:

```text
https://api.example.com/ws/orders.wsdl
```

a reference `schemas/orders/orders.xsd` resolves on the client relative to that URL as:

```text
https://api.example.com/ws/schemas/orders/orders.xsd
```

If the server does not serve the XSD at that URL, clients cannot generate code, even though the `https://api.example.com/ws` endpoint might still process SOAP requests. With dynamic WSDLs via `DefaultWsdl11Definition`, published artifacts may **inline** or rewrite schema definitions depending on configuration; always inspect the **actual published WSDL**.

Distinguish:

- `xs:include`/`xs:import`: link **XML Schema documents**.
- `wsdl:import` in WSDL 1.1: links **WSDL documents**.
- `wsdl:types`: holds or references **XSD** declarations.
- `soap:address` in WSDL: the **service endpoint URL**, not the schema file location.

In interoperability testing, fetch the WSDL from the public/test URL just like a partner, follow every import/include, and generate a fresh client from the published artifacts. That is far more reliable than inspecting XSDs locally in an IDE.

## 11. Diagnostic Strategy for Production-Like Environments

Suppose a client reports:

```text
src-resolve: Cannot resolve the name 'com:MoneyType'
to a(n) 'type definition' component.
```

Investigate in order:

1. **Identify the entrypoint**: is the tool starting from `orders.xsd`, an inline-schema WSDL, or another XSD? Check the exact artifact version.
2. **Check the QName**: does `com` map to `https://example.com/common/v1`? Is `MoneyType` declared globally with exact casing?
3. **Check the import**: does `orders.xsd` have `xs:import` for that namespace? Does `common-types.xsd` declare the matching `targetNamespace`?
4. **Compute the absolute URI**: from `orders.xsd`'s actual base URI, where does `../common/common-types.xsd` point? Is that file present in the package/published URLs?
5. **Check access restrictions**: is a resolver/catalog attached? Is Java blocking access via `ACCESS_EXTERNAL_SCHEMA`? Are proxies, TLS, certificates, or file permissions interfering?
6. **Compile standalone**: run Section 7's JAXP check using the exact schemas pulled from the environment; if it fails before instance validation, focus on schema/resource resolution.
7. **Regenerate a client and test**: only after schemas and WSDL validate cleanly, inspect JAXB, SOAP payloads, endpoints, and SOAP Faults.

If the compiler emits both `schema_reference.4` and `src-resolve`, address the **failed schema load error first**. QName errors are usually secondary symptoms because the parser never loaded the referenced file.

### Quick Fixes to Avoid

| Temporary Workaround | Why It Is Harmful |
| --- | --- |
| Copy-pasting `MoneyType` into every XSD | Creates diverging copies of definitions across services |
| Changing namespace URIs to match filenames | Changes public QNames, breaking live clients and endpoints |
| Hardcoding a developer machine's absolute path in `schemaLocation` | Breaks builds and deployments everywhere else |
| Disabling validation because "SOAP still runs" | Pushes contract bugs to runtime and admits malformed data |
| Allowing arbitrary external schema downloads over the network | Causes flaky builds and widens the security attack surface |
| Fixing only local WSDLs without checking published artifacts | Partner clients keep consuming stale/broken artifacts |

## 12. Test Matrix for a Multi-File Schema Set

Automate at least these test cases in your contract-first pipeline:

| Case | Intentional Change | Expected Result |
| --- | --- | --- |
| S01 | Keep all three sample XSDs intact | `orders.xsd` compiles cleanly |
| S02 | Delete/rename `order-types.xsd` | Reports failure to resolve include or `OrderStatusType` |
| S03 | Change `order-types.xsd`'s `targetNamespace` to `common/v1` | Include fails due to namespace mismatch |
| S04 | Change import `namespace` to `common/v2` | Import fails to match actual schema |
| S05 | Remove common import while keeping `com:MoneyType` | Fails to resolve type definition |
| S06 | Change `type="com:MoneyType"` to a bad QName | Fails to resolve type |
| S07 | Duplicate `OrderStatusType` across same-namespace included XSDs | Detects duplicate or conflicting definition |
| S08 | With valid XSDs, send `orderId=-1` | XML instance rejected by `xs:positiveInteger` |
| S09 | With valid XSDs, send `currency=EUR` | XML instance rejected by `xs:enumeration` |
| S10 | Keep the valid response from Section 4 | XML instance accepted |
| S11 | In response, change `<com:amount>` to `<ord:amount>` | Wrong namespace; XML instance invalid |
| S12 | Package JAR/artifact omitting `common` directory | Fails immediately when loading dependency schemas |
| S13 | Fetch published WSDL and all referenced XSDs | Client resolves the entire dependency graph |
| S14 | Generate JAXB client from actual published artifacts | Client builds cleanly; money and status types map properly |
| S15 | Send schema-invalid SOAP request to Spring-WS with interceptor enabled | Returns configured validation error/SOAP Fault without executing business logic |

For each failure case, assert the **failure category** (schema compilation, instance validation, WSDL resolution, SOAP runtime) rather than brittle parser-specific log substrings. Archive sample requests/responses for compatibility regression testing across Spring-WS, JAXB/XJC, or deployment layout upgrades.

## 13. Practice Exercise: Find and Fix a Broken Reference Graph

Suppose an integration team receives the three files from Section 4, except `orders.xsd` was replaced with:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           xmlns:com="https://example.com/common/v1"
           targetNamespace="https://example.com/orders/v1">

    <xs:include schemaLocation="../common/common-types.xsd"/>
    <xs:import namespace="https://example.com/orders/v1"
               schemaLocation="order-types.xsd"/>

    <xs:element name="total" type="MoneyType"/>
</xs:schema>
```

**Task:** identify at least three bugs and how to fix them without modifying the original definitions inside the two dependency schemas.

**Analysis:**

1. `xs:include` points to `common-types.xsd`, which has a **different** namespace. Replace it with `xs:import namespace="https://example.com/common/v1"` and the matching location.
2. `order-types.xsd` shares the same namespace as `orders.xsd`. In this layout, use `xs:include schemaLocation="order-types.xsd"` instead of a same-namespace import.
3. `type="MoneyType"` uses an unprefixed QName without the right namespace; change it to `type="com:MoneyType"` after importing the common schema.
4. This shortened snippet omits `elementFormDefault="qualified"`, risking inconsistency with the chosen contract convention. Though not a compilation error, it is a **design bug** to fix so payloads carry the expected namespaces.

After fixing, re-verify the entrypoint with `SchemaFactory`, validate sample XMLs, regenerate JAXB classes, and test a client from the published WSDL. Never declare victory just because red squiggles disappeared on `xs:import` in the IDE.

## 14. Pre-Handoff Checklist for XSD/WSDL Sets

1. **Every XSD is valid XML** and compiles with a processor supporting the exact XSD version used.
2. **Namespaces/QNames are consistent:** `targetNamespace`, prefixes, and `type`/`ref` values point to real definitions; no missed trailing slashes on URIs.
3. **Include/import relationships are accurate:** same namespace uses include; different namespace uses import; any chameleon schemas are deliberate and tested.
4. **Every reference resolves** from the entrypoint using actual base URIs, including nested includes/imports.
5. **No duplicate declarations, ambiguous models, or unsupported types** for the target processor.
6. **Dependent schemas are fully packaged** or backed by a reliable XML Catalog/resolver for offline and CI builds.
7. **Sample request/response XMLs validate:** covering valid payloads plus wrong types, namespaces, ordering, and missing fields.
8. **Published WSDL loads and resolves completely** from an external client's perspective; endpoint addresses and schema URLs are accurate.
9. **JAXB/XJC, Spring-WS endpoints, SOAP clients, and interceptors** share the same version-controlled contract bundle.
10. **XML resource access limits are configured**; validation, WS-Security, and SOAP Fault tests reflect real failure modes.
11. **Regression tests run in build/CI** to catch broken references whenever folder layouts, filenames, or namespaces change.

A reliable SOAP contract needs XSDs that are **syntactically valid, cleanly linked across files, and QName-consistent**. Once you identify which layer failed and trace exactly where each tool resolves `schemaLocation`, you can fix XSD issues at the root before they propagate into WSDL, JAXB, and the Spring Web Services runtime.
