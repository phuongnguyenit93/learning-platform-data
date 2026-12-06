# xs:include, xs:import, and Splitting Schemas by Namespace

As a SOAP service grows, placing every data type, request, and response in a single XSD file makes the contract hard to maintain. Enterprise systems share common types like order IDs, monetary amounts, and addresses, yet each domain group may own its **own namespace** and independent release lifecycle. XML Schema provides two key mechanisms to modularize a contract across multiple files: **`xs:include`** and **`xs:import`**.

In the **SPRING_WEB_SERVICES** module, we build SOAP services **contract-first**: XSD defines payloads, WSDL describes operations and bindings, JAXB maps XML to Java, and Spring-WS provides endpoints and SOAP clients. Concerns like SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing all depend on every party **understanding the exact same XML contract**. Splitting schemas properly by namespace is therefore not just source-file organization; it directly affects QNames, WSDL, JAXB, and interoperability.

## 1. Why Split an XSD Across Multiple Files?

Suppose an order-processing system has:

- `GetOrderRequest` and `GetOrderResponse` for the order-lookup SOAP operation.
- `OrderIdType` and `OrderStatusType` reused across multiple messages in the orders domain.
- `MoneyType` owned by the finance domain, reused across orders, invoices, and payments.

If `MoneyType` were duplicated into every schema, each team could alter currency lists or numeric types differently. If all definitions were dumped into one giant file, small edits would cause merge conflicts and hamper version management.

An intentional layout:

~~~text
xsd/
├── orders.xsd
├── order/
│   └── order-types.xsd
└── finance/
    └── money-types.xsd
~~~

In this structure, `orders.xsd` is the **root schema** used to compile/validate order payloads. `order-types.xsd` shares the root schema's namespace and is brought in via `xs:include`; `money-types.xsd` has a different namespace and is referenced via `xs:import`.

Note: **XSD files and namespaces are not one-to-one.** One namespace can be described across multiple XSD documents. Conversely, an XSD document has one `targetNamespace` (or omits it) and can reference components from other namespaces via import.

## 2. Understanding targetNamespace, QNames, and Prefixes

Before contrasting include and import, master three concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **`targetNamespace`** | Namespace to which **global declarations/definitions** in this XSD belong | `urn:example:orders:v1` |
| **QName** | Identity of an XML name: **namespace URI + local name** | `{urn:example:orders:v1}GetOrderRequest` |
| **Namespace prefix** | Short alias pointing to a namespace URI inside one XML document | `ord`, `fin`; may vary per document |

Example:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
<o:GetOrderRequest xmlns:o="urn:example:orders:v1"/>
~~~

The two elements share the **same QName** despite different prefixes. Conversely, changing the URI to `urn:example:orders:v2` changes the QName, even though the local name stays `GetOrderRequest`.

In an XSD, the default namespace used for schema syntax elements (e.g., `xs:element`) does not automatically place attribute values like `type` or `ref` into the namespace you want. When referencing a global type/element, use a QName with an explicitly declared prefix, such as `type="ord:OrderIdType"` or `type="fin:MoneyType"`. Names like `xs:string` are built-in types in the XML Schema namespace.

### `elementFormDefault` Is Not `targetNamespace`

These two settings solve different problems:

- `targetNamespace` establishes the namespace of **global elements/types** declared in the schema.
- `elementFormDefault="qualified"` requires **local element declarations** in that XSD document to belong to the target namespace when appearing in XML instances, unless overridden by `form`. Otherwise, local elements default to having no namespace.

Because each XSD file can declare a different `elementFormDefault`, check this setting **per file** when splitting schemas—do not assume it is blindly "inherited" from the root file.

## 3. `xs:include`: Combining Schemas in the Same Namespace

**`xs:include`** lets an XSD document incorporate declarations and definitions from another schema document sharing the **same `targetNamespace`**. It is suited for splitting one domain across multiple files while keeping a single namespace.

Example `orders.xsd`:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">
    <xs:include schemaLocation="order/order-types.xsd"/>
    <!-- Can reference ord:OrderIdType from the included file. -->
</xs:schema>
~~~

The included file `order/order-types.xsd` also declares:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">
    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4,}"/>
        </xs:restriction>
    </xs:simpleType>
</xs:schema>
~~~

After processing the root schema and its includes, `OrderIdType` becomes a **global simple type** with QName `{urn:example:orders:v1}OrderIdType`, referenceable in `orders.xsd` as `ord:OrderIdType`.

### Rules for `xs:include`

1. `schemaLocation` on `xs:include` is required and specifies the location of the schema document to incorporate. Relative paths resolve against the base URI of the document containing the include.
2. The included file must have a `targetNamespace` **matching** the including file's namespace, **or have no `targetNamespace`** in the chameleon schema case explained later.
3. A schema with a different namespace **cannot** be brought in via `xs:include`. Renaming prefixes does not resolve namespace mismatches.
4. **Global components** merge into the same namespace definition set. Conflicting global declarations with the same QName cause schema compilation errors; splitting files does not create isolated name scopes.
5. Include is a **compile-time schema document relationship**, not a runtime XML string copy. SOAP clients do not send `xs:include` contents inside every message.

**Use include when:** splitting one domain/namespace into `order-types.xsd`, `order-requests.xsd`, `order-responses.xsd`, or extracting shared types within **that same namespace**.

## 4. `xs:import`: Referencing Components from Another Namespace

**`xs:import`** allows an XSD document to reference global components belonging to **another namespace** (or the empty namespace via the corresponding import syntax).

Example where orders uses `MoneyType` owned by the finance domain:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           xmlns:fin="urn:example:finance:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">
    <xs:import namespace="urn:example:finance:v1"
               schemaLocation="finance/money-types.xsd"/>

    <xs:element name="OrderTotal" type="fin:MoneyType"/>
</xs:schema>
~~~

`finance/money-types.xsd` must define `MoneyType` in **`urn:example:finance:v1`**, e.g.:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:finance:v1"
           elementFormDefault="qualified">
    <xs:complexType name="MoneyType">
        <xs:sequence>
            <xs:element name="amount" type="xs:decimal"/>
            <xs:element name="currency" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

Here, global element `OrderTotal` still belongs to the **orders namespace**. Only its **data type** is `fin:MoneyType`. In an XML instance using `MoneyType`, local elements `amount` and `currency` belong to the finance namespace because `elementFormDefault="qualified"` in `money-types.xsd`.

### Special Rules for `xs:import`

- `namespace` declares the **namespace being imported**. When importing a specific namespace, its URI must differ from the current document's `targetNamespace`.
- `schemaLocation` on `xs:import` is **optional**: it is a location hint for the processor to find the schema. Tools may already receive schemas elsewhere or resolve them via an XML Catalog, resolver, or custom configuration.
- Importing a namespace **does not guarantee** the tool can locate all referenced definitions. You must supply/load the schema dependencies properly and verify compilation.
- When importing components **with no namespace**, `xs:import` is written **without the `namespace` attribute** per spec.
- Declaring `xmlns:fin="..."` **only binds a prefix**; it does not make that namespace's types available. `xs:import` is required for the schema processor to recognize the cross-namespace dependency.
- Namespace URIs are **identifiers**, not necessarily downloadable URLs. `schemaLocation` is the resource location hint; the two attributes have different roles.

**Use import when:** the orders schema uses types from the finance namespace, an external standard contract, or a separately versioned partner namespace.

## 5. Quick Comparison: `xs:include` vs. `xs:import`

| Criterion | `xs:include` | `xs:import` |
| --- | --- | --- |
| Referenced schema's namespace | Same namespace; or no `targetNamespace` for chameleon schemas | Different namespace, or no `targetNamespace` when importing unnamespaced components |
| Purpose | Split **one** namespace across multiple files | Use definitions from **another namespace** |
| `schemaLocation` attribute | Required | Optional (hint) |
| `namespace` attribute | Not allowed | Optional in syntax; specifies the imported namespace |
| Example | `orders.xsd` includes `order-types.xsd` | `orders.xsd` imports `money-types.xsd` |
| Referencing global types | `type="ord:OrderIdType"` | `type="fin:MoneyType"` |
| Common mistake | Including a schema from a different namespace | Importing the right URI without giving the tool a way to resolve the schema |

> **Quick rule of thumb:** first compare the **`targetNamespace`** of both documents. Same namespace usually means `xs:include`; different namespace means `xs:import`. Never decide based on filenames, folder counts, or XML prefixes.

## 6. Complete Example: One Root Schema, Two Dependencies

To see how the files link together, let us build a contract set suitable as Spring-WS project resources:

~~~text
src/main/resources/
└── xsd/
    ├── orders.xsd
    ├── order/
    │   └── order-types.xsd
    └── finance/
        └── money-types.xsd
~~~

### 6.1. Same-Namespace File: `order/order-types.xsd`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4,}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>
</xs:schema>
~~~

Both global types belong to `urn:example:orders:v1`. `ORD-1234` matches the pattern; `1234` does not. `OrderStatusType` permits only the three declared values.

### 6.2. Finance-Namespace File: `finance/money-types.xsd`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:fin="urn:example:finance:v1"
           targetNamespace="urn:example:finance:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="CurrencyCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="MoneyType">
        <xs:sequence>
            <xs:element name="amount" type="xs:decimal"/>
            <xs:element name="currency" type="fin:CurrencyCodeType"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

Prefix `fin` must be declared **inside this file itself** so `type="fin:CurrencyCodeType"` resolves. Each XSD document is an independent XML document: prefix bindings in `orders.xsd` are **not inherited** into `money-types.xsd`. This is an easy mistake when splitting a large schema into multiple files.

### 6.3. Root Schema: `orders.xsd`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           xmlns:fin="urn:example:finance:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:include schemaLocation="order/order-types.xsd"/>
    <xs:import namespace="urn:example:finance:v1"
               schemaLocation="finance/money-types.xsd"/>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
                <xs:element name="status" type="ord:OrderStatusType"/>
                <xs:element name="total" type="fin:MoneyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Reading the root schema in order:

1. `xs:include` brings `OrderIdType` and `OrderStatusType` from the same orders namespace into the schema component set.
2. `xs:import` enables referencing `fin:MoneyType` from the finance namespace.
3. `GetOrderRequest` and `GetOrderResponse` are **global elements in the orders namespace**; local elements `orderId`, `status`, and `total` also belong to the orders namespace thanks to `elementFormDefault="qualified"`.
4. Inside `total`, child content follows `fin:MoneyType`. The two local elements `amount` and `currency` are defined in the finance schema and belong to the finance namespace.

### 6.4. Valid XML Response Requiring Two Namespaces

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderResponse
    xmlns:ord="urn:example:orders:v1"
    xmlns:fin="urn:example:finance:v1">
    <ord:orderId>ORD-1234</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
    <ord:total>
        <fin:amount>125000.00</fin:amount>
        <fin:currency>VND</fin:currency>
    </ord:total>
</ord:GetOrderResponse>
~~~

In this example:

- `ord:total` belongs to the **orders** namespace, even though its XML/Java type is defined by the finance domain.
- `fin:amount` and `fin:currency` belong to the **finance** namespace, because `MoneyType` defines those local elements in that namespace.
- Amount `125000.00` satisfies `xs:decimal`; `VND` is in `CurrencyCodeType`.

The XML below looks similar yet is **schema-invalid** because the two children of `total` use the orders namespace instead of finance:

~~~xml
<ord:total xmlns:ord="urn:example:orders:v1">
    <ord:amount>125000.00</ord:amount>
    <ord:currency>VND</ord:currency>
</ord:total>
~~~

Sharing the local name `amount` does not make two QNames equivalent. This is a real-world failure where JAXB, a schema validator, or a .NET client rejects messages generated by another party.

## 7. Dependency Flow and Namespace Organization

The diagram below separates the two relationship kinds:

~~~mermaid
flowchart TD
    O["orders.xsd<br/>urn:example:orders:v1"]
    T["order/order-types.xsd<br/>urn:example:orders:v1"]
    F["finance/money-types.xsd<br/>urn:example:finance:v1"]
    W["orders.wsdl<br/>SOAP service contract"]
    O -->|"xs:include — same namespace"| T
    O -->|"xs:import — different namespace"| F
    W -->|"WSDL types reference root schema"| O
~~~

Schema-splitting guidelines:

1. **Split by data ownership and change lifecycle.** Order types live in the orders namespace; currency/money types live in the finance namespace when the two domains maintain separate contracts.
2. **Do not invent a new namespace just to split a file.** If `order-types.xsd` and `orders.xsd` belong to the same data contract, keep one namespace and use `xs:include`.
3. **Avoid treating namespaces as arbitrary Java package names.** XML QNames are the public contract; Java packages are generated via JAXB bindings and can be customized independently.
4. **Avoid circular dependencies.** Mutual import cycles are hard to deploy, hard to test for compatibility, and create tangled type dependencies.
5. **Choose one entry point/root schema per contract.** Clients should be able to compile all public global elements from one consistent published document set.
6. **Do not accidentally mix namespace versions.** Importing `urn:example:finance:v2` while clients expect v1 is a contract change, not merely a path update.

### Domain Namespaces and Versioning

No rule forces namespaces to contain `v1`, yet versioned URIs like `urn:example:orders:v1` or `https://example.org/schema/orders/v1` help signal breaking contract changes. Most importantly:

- Keep a namespace stable for the contract's supported lifetime.
- When changing a namespace, re-evaluate **every affected QName**, WSDL, endpoint mapping, and JAXB binding.
- All schema dependencies in a release must match coherently; never publish WSDL v1 accidentally importing XSD v2.

## 8. Chameleon Schemas: Including Documents Without a targetNamespace

An important exception to include rules is the **chameleon schema**: the included file **omits `targetNamespace`**. When included into a namespaced schema, eligible global components from that file adopt the including schema's namespace.

Example standalone `audit-types.xsd`:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           elementFormDefault="qualified">
    <xs:complexType name="AuditInfoType">
        <xs:sequence>
            <xs:element name="createdBy" type="xs:string"/>
            <xs:element name="createdAt" type="xs:dateTime"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

If `orders.xsd` with `targetNamespace="urn:example:orders:v1"` includes this file, the type becomes referenceable as `ord:AuditInfoType`. If a schema in `urn:example:customers:v1` includes the exact same file, the resulting global type belongs to the **customers namespace**.

**Pitfall:** a chameleon file does not create "one shared global type across namespaces." It stamps out schema components with different namespace identities depending on the including context. If you want a **shared contract with a single stable QName** referenced by multiple domains, give that shared contract its **own dedicated namespace** and let each domain **import** it.

Chameleons also cause confusion with internal QName references, local element `form` settings, and package-based JAXB code generation. In enterprise SOAP contracts, use them only if you thoroughly understand and test their behavior; most teams find explicit `targetNamespace` declarations far easier to maintain.

## 9. `schemaLocation`, Base URI, and Packaged Application Resources

Having `xs:include` and `xs:import` does not guarantee the processor can locate dependencies.

In `orders.xsd` under `src/main/resources/xsd/`:

~~~xml
<xs:include schemaLocation="order/order-types.xsd"/>
<xs:import namespace="urn:example:finance:v1"
           schemaLocation="finance/money-types.xsd"/>
~~~

These relative paths resolve against the **base URI of `orders.xsd`**. If a loader passes a bare `InputStream` without a system ID/base URI into a validator, the processor may not know where `order/order-types.xsd` lives.

### Dependency Resolution Options

| Deployment Approach | Advantage | What to Watch |
| --- | --- | --- |
| Schema files in matching folder tree loaded via `File`/`URL` with base URI | Simple on regular filesystems | Must ship the entire directory tree to runtime |
| Schema files packaged inside a JAR loaded from classpath | Bundled with application | Do not assume filesystem `File` paths exist inside a JAR |
| JAXP **`LSResourceResolver`** | Controls import/include resolution by namespace and system ID | Must map resources reliably and return proper base/system IDs |
| XML Catalog | Maps URIs/schemaLocations deterministically to local copies | Configure resolver/toolchain with catalog support |
| WSDL/XSD published together as a cohesive artifact bundle | Easy for partner clients to fetch and run codegen | Verify all import paths after publishing, proxying, or URL rewriting |

**Never rely on namespace URIs to download XSDs.** Identifiers like `urn:example:finance:v1` are not file URLs. If an environment requires external URL imports, establish mirroring/catalogs, access restrictions, and offline resilience.

### Example: Validating the Root Schema in Java

The sample below suits development when all three XSD files reside in a **trusted local directory**. It shows why loading `orders.xsd` with a base URI matters; when running inside a JAR or requiring tighter security, swap in a controlled resolver or catalog.

~~~java
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SchemaCheck {
    public static void validate(Path payloadXml) throws Exception {
        // Application's own schema directory, never derived from client input.
        Path schemaRoot = Path.of("src/main/resources/xsd")
                              .toAbsolutePath().normalize();

        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        // Allow local files to resolve xs:include/xs:import in this example.
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "file");

        Schema schema = factory.newSchema(
                schemaRoot.resolve("orders.xsd").toFile());

        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new StreamSource(payloadXml.toFile()));
    }
}
~~~

This sample is **not production configuration**: `ACCESS_EXTERNAL_SCHEMA="file"` allows the schema compiler to read local files referenced by the XSDs; it does **not restrict** imports strictly to `schemaRoot`. Use it only with **schema files fully controlled by the application**. For untrusted contracts, use an allowlist/catalog/`LSResourceResolver`, disable unnecessary external resource access, bound XML sizes, and fail closed if security properties are unsupported.

Once compiled, a `Schema` is generally thread-safe and shareable to create per-request validators; **`Validator` itself must not be shared across threads**. Manage schema caching, input sources, and payload size limits; separately test XML containing DTDs/XXE or excessive nesting depth.

## 10. Connecting Split XSDs to WSDL and Spring-WS

In **contract-first** design, WSDL typically references the root schema's global elements. Example WSDL 1.1 fragment inside a `wsdl:definitions` declaring matching prefixes:

~~~xml
<wsdl:types>
    <xs:schema targetNamespace="urn:example:orders:service:v1">
        <xs:import namespace="urn:example:orders:v1"
                   schemaLocation="xsd/orders.xsd"/>
    </xs:schema>
</wsdl:types>

<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
</wsdl:message>
~~~

In this illustrative fragment:

- `wsdl:definitions` declares `xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"`, `xmlns:xs="http://www.w3.org/2001/XMLSchema"`, and `xmlns:ord="urn:example:orders:v1"`.
- WSDL `types` imports the **orders** namespace; the root schema `orders.xsd` in turn includes order types and imports finance schemas.
- `wsdl:part` references **global elements** `ord:GetOrderRequest` / `ord:GetOrderResponse`, not `fin:MoneyType` directly, because the finance type is used *inside* the response.
- WSDL still needs **`portType`, `binding`, and `service/port`** to form a callable service description; this snippet only illustrates the WSDL-to-XSD link.

Do not confuse **`wsdl:import`** (importing another WSDL document) with **`xs:import`** (referencing an XML Schema in another namespace). Both use the word "import," yet operate at different contract layers.

### How Spring-WS and JAXB Consume This Schema Set

A Spring-WS endpoint routes requests by the payload root QName:

~~~java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // Business mapping and construct JAXB response per contract.
        return process(request);
    }
}
~~~

This is **illustrative code**: JAXB classes, `process`, imports, marshaler, and Spring-WS configuration must exist in a real application.

JAXB classes are normally generated from the root XSD and its dependencies, or via a SOAP client tool from WSDL. The tool must resolve **both includes and imports**. Toolchains may generate separate Java packages per namespace; working with JAXB classes must never alter external wire QNames.

When publishing WSDL through Spring-WS, choose intentionally between a **reviewed static WSDL** and **dynamic WSDL generated from XSD**. Never assume loading a single standalone XSD bean will automatically publish every transitive dependency in every setup. With multi-namespace schemas, inspect the emitted WSDL, import URLs, and codegen behavior from an independent client.

## 11. How Namespaces Affect SOAP Faults, WS-Security, and Compatibility

Splitting XSDs affects more than happy-path requests/responses:

**SOAP Fault details:** If a service defines business error types in a dedicated namespace, WSDL may reference fault elements from that schema. Clients must be able to fetch the fault XSD and recognize its QNames, or typed fault handling will fail.

**Schema validation interceptors:** When enabling XSD payload validation in Spring-WS (such as a properly configured `PayloadValidatingInterceptor`), ensure the validator resolves every imported/included schema used by endpoints. Missing `money-types.xsd` prevents schema compilation before any business request can run.

**WS-Security:** Digital signatures often protect the SOAP Body. Changing element names, namespaces, or XML structure after signing breaks signature verification. JAXB marshaling, XML transformations, signing, and verification must follow a clear pipeline. **`xs:include`/`xs:import` do not replace WS-Security**; they solely organize schemas.

**Certificates:** TLS/mTLS and message-signing certificates belong to security/operational configuration, not `schemaLocation`. Never treat namespace URIs or XSD paths as certificate trust sources.

**Java–.NET/ESB interoperability:** Different code generators handle chameleon schemas, cross-namespace imports, optional fields, and enums differently. Contracts must therefore be tested with partners' actual toolchains, not just the server's JAXB generator.

## 12. Typical Errors and Diagnostics

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Include reports "different targetNamespace" | Child schema has a different target namespace from root | Compare `targetNamespace` URIs; switch to import if different |
| Cannot resolve `fin:MoneyType` | Missing `xs:import`, wrong URI, prefix, or imported resource not loaded | Inspect `xmlns:fin`, `namespace`, and schema defining the global type |
| Reports `order-types.xsd` not found | Relative `schemaLocation` resolved without proper base URI | Load root via URL/File with system ID; verify packaged artifact layout |
| "Duplicate global type/element" | Multiple same-namespace files declare duplicate QNames | Assign one canonical owning file per global component |
| JAXB generates multiple identically named classes | Namespace/package layout or repeated codegen binding collision | Check XSD QNames and codegen binding config |
| SOAP payload has all fields yet validator rejects it | Local element uses wrong namespace or wrong `xs:sequence` order | Print actual QNames and compare against XSD |
| WSDL loads yet client codegen fails | WSDL's imported/included XSDs are unreachable | Fetch WSDL and all dependencies using the exact URLs visible to clients |
| After upgrading finance to v2, old requests fail to map | Namespace/QName changed relative to v1 | Diff public contract, JAXB classes, and endpoint mappings |
| Validates on dev machine yet fails inside JAR | Importing local filesystem path missing or no base URI inside JAR | Use resolver/catalog/classpath strategy and test packaged artifact |

### Three Common Mistakes

**Mistake 1 — Including a schema from a different namespace:**

~~~xml
<!-- orders.xsd: targetNamespace="urn:example:orders:v1" -->
<xs:include schemaLocation="finance/money-types.xsd"/>
~~~

The finance file uses `urn:example:finance:v1`, so it must be **imported** with an explicit `namespace` attribute.

**Mistake 2 — Declaring a prefix and assuming it imports the schema:**

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:fin="urn:example:finance:v1"
           targetNamespace="urn:example:orders:v1">
    <xs:element name="total" type="fin:MoneyType"/>
</xs:schema>
~~~

There is no `xs:import`, so the schema compiler may have no knowledge of `MoneyType`. A prefix only binds an alias to a URI; it **does not load definitions**.

**Mistake 3 — Changing a namespace to "fix" a path error:**

If an import fails to find a file, changing `urn:example:finance:v1` to `urn:example:finance:v2` alters QName identity and creates breaking compatibility risks. Fix `schemaLocation` or the resolver instead of arbitrarily altering contract URIs.

## 13. Testing Strategy for Modularized Schemas

Before releasing a split XSD set, test from raw file compilation through full SOAP messages.

| Test Level | Input | Expectation |
| --- | --- | --- |
| **Compile root XSD** | `orders.xsd` and all includes/imports | Compiles cleanly with no duplicate or undefined QNames |
| **Validate XML instance** | `GetOrderResponse` with `ord:total` and `fin:amount` | PASS against valid schema |
| **Wrong namespace** | Change `fin:amount` to `ord:amount` | FAIL validation |
| **Invalid data** | `orderId=foo` or `status=UNKNOWN` | FAIL pattern/enumeration checks |
| **Invalid structure** | Swap `status` and `total` order | FAIL `xs:sequence` check |
| **Packaged JAR** | Load contract from built artifact | Dependencies resolve with no reliance on dev machine paths |
| **WSDL/codegen** | Fetch published WSDL and generate Java/.NET client | Resolver finds every schema; QNames generate properly |
| **Spring-WS endpoint** | SOAP Body carrying `GetOrderRequest` | QName routing, JAXB unmarshal, and response match contract |
| **SOAP Fault/security** | Bad payload or invalid signature | Returns Fault or rejects per policy without leaking sensitive details |
| **Regression** | v1 client against updated contract | Backward compatibility intact if declared non-breaking |

In particular, distinguish:

1. **XSD valid:** payload conforms to XML Schema structure.
2. **SOAP valid:** Envelope, Header, and version/binding match.
3. **Service compatible:** WSDL, endpoint, operation, and WS-Security match client expectations.
4. **Business correct:** domain rules pass. An `OrderStatusType` valid by enum can still be illegal for a given order's state.

Passing schema validation **does not prove** SOAP Fault handling, TLS, authorization, WS-Security, or business logic are correct.

## 14. Practice: Extending the Schema Set

Starting from the three files in Section 6, perform these exercises:

1. Add `order/addresses.xsd` containing `DeliveryAddressType` in `urn:example:orders:v1`. Decide whether the root schema should use `xs:include` or `xs:import`, and explain why.
2. Create `customer/customer-types.xsd` with namespace `urn:example:customers:v1`, defining `CustomerIdType`. Add `customerId` to `GetOrderResponse` using the proper import and namespace.
3. Write an XML response containing `ord:total` while intentionally placing `amount` and `currency` in the wrong namespace. Predict and verify the XSD validation outcome.
4. Load `orders.xsd` via an `InputStream` without a system ID and observe include/import resolution; compare against loading via a URL with a base URI.
5. Change the finance namespace from v1 to v2 without updating `xs:import` or QNames. List the errors you expect in the schema compiler, JAXB, WSDL, or clients.
6. Create `shared-types.xsd` **without a `targetNamespace`**, include it in two root schemas with different namespaces, and compare the compiled global type QNames. Explain why it is not a single shared-QName type.
7. Test a WSDL referencing `orders.xsd` and run an independent SOAP client code generator against it, verifying both `MoneyType` and order types.

## 15. Guidelines for Production Projects

- **Use `xs:include`** when splitting documents within the same namespace, and **`xs:import`** when referencing another namespace.
- **Design namespaces before splitting files.** Namespaces define contract identity; folders define storage and packaging layout.
- **Keep contract bundles self-contained and resolvable.** Publish WSDL/XSD together with all dependencies and verify import URLs from external clients.
- **Keep shared types stable.** Editing global types, enums, QNames, or SOAP payloads impacts JAXB, endpoint routing, Faults, and partners.
- **Test schemas against real XML**, covering namespaces, element order, invalid data, and differences between dev environments and packaged artifacts.
- **Preserve separation of concerns:** XSD defines data; WSDL defines service interfaces; JAXB maps Java/XML; Spring-WS executes SOAP; WS-Security and certificates secure exchanges per policy.

**Conclusion:** `xs:include` and `xs:import` are complementary tools for building structured XSD sets: include **merges files within the same namespace**, while import **connects distinct namespaces**. Modeling both relationships cleanly makes contract-first SOAP schemas reusable, codegen-friendly, testable, and resilient across enterprise integrations.
