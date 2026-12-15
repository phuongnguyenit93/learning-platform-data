# XML Object Mapping: Turning XML Documents into Objects Without Crossing Trust Boundaries

When a service receives XML via SOAP, file uploads, integration systems, message queues, or document formats, the application typically does not want to process raw XML strings—it wants an **object** with fields such as order ID, quantity, customer, and status. Converting XML into objects is commonly called **XML object mapping**, **XML data binding**, or **XML deserialization**. It provides convenience, yet also establishes a critical boundary: externally controlled data is **interpreted** by an XML parser and object mapper, then assigned as properties carrying business meaning.

If a system lets XML choose classes to instantiate, invoke arbitrary setters, restore complex object graphs, or update domain entities directly, XML can control far more than plain data. Certain object deserialization mechanisms can expand into **insecure deserialization**, **type confusion**, **mass assignment**, **gadget execution**, or privilege flaws. At the same time, the XML parser layer carries its own risks such as **XXE**, **DTD/entity expansion DoS**, and external resource access. These flaw categories are related yet **not identical**.

This lesson belongs to the **Deserialization** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. It approaches XML mapping from an injection-prevention perspective: **never let syntax or metadata supplied by untrusted sources dictate object types, operations, or privileges beyond the server-permitted schema**. Priority defenses include **safe parsers**, **DTOs containing only accepted fields**, **schema/field allowlists**, **explicit type mapping**, **resource limits**, and **independent validation and authorization**.

> **Overarching principle:** Parse XML into a controlled data structure, then construct business commands via application code. Never treat XML as a language empowered to select classes, constructors, methods, callbacks, or security state. Never deserialize user-supplied XML directly into internal objects holding privileged fields.

The XML examples below are small, safe fixtures intended for test environments. Source code illustrates defensive patterns; library names and configuration capabilities must be verified against your product's runtime version.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences between **XML parsing**, **XML object binding**, and **business entity mapping**.
- Identify trust boundaries from XML bytes to DOM/StAX/SAX, DTOs, and business commands.
- Distinguish **XXE/entity expansion**, **insecure polymorphic deserialization**, **mass assignment**, **type confusion**, and **business authorization errors**.
- Understand how XML can carry **attributes, elements, namespaces, `xsi:type`, `xsi:nil`, duplicate fields, and extension elements** that affect mapping outcomes.
- Build **input DTOs** containing only client-permitted fields, never using domain entities to receive input directly.
- Forbid DTDs/external entities when unneeded; limit resources and verify actual parser configurations.
- Apply XML Schema (XSD) or strict structural validation at the right trust boundary without assuming a single annotation blocks all unknown fields.
- Understand specific risks across **Java JAXB/Jakarta XML Binding, XMLDecoder, XStream, Jackson XML**, **.NET XmlSerializer/DataContractSerializer**, and **Python XML mapping**.
- Write a Python example using **defusedxml** combined with explicit mapping into a dataclass.
- Design validation for types, value ranges, cardinality, root/namespaces, duplicates, and permissions.
- Enforce byte, element count, depth, expanded data, and output limits; protect parsers/mappers against malicious documents.
- Build a test matrix and review checklist for XML mapping across SOAP, APIs, queues, archives, and multi-tenant systems.

## 2. How Do XML Parsing, Object Binding, and Business Mapping Differ?

A simple XML document:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

An application can pass through three distinct stages.

**Step 1 — XML parsing:** Converts bytes into valid XML syntax, recognizing elements, attributes, text, and namespaces. Parsers may use DOM, SAX, StAX, ElementTree, or other APIs.

**Step 2 — XML object binding:** Maps elements/attributes to fields of a predetermined class, such as **CreateOrderXml** containing **itemCode** and **quantity**.

**Step 3 — Business mapping:** Validates and builds a **CreateOrderCommand** or passes data into a service. Server-managed state such as **orderId**, **tenantId**, **createdBy**, **paid**, **role**, and **approvalStatus** is never taken directly from client-sent XML.

~~~mermaid
flowchart TD
    A["Client / partner / file upload<br/>Untrusted XML bytes"] --> B["Ingress: auth, size, rate limit"]
    B --> C["XML parser: no DTD/XXE,<br/>resource limits"]
    C --> D["Validate root, namespace,<br/>structure/XSD"]
    D --> E["Bind into fixed input DTO<br/>allowlisted fields and types"]
    E --> F["Field validation:<br/>range, length, cardinality"]
    F --> G["Authorization + business policy"]
    G --> H["Create command/entity<br/>server-controlled fields"]
    H --> I["Storage / events / output<br/>encoded per sink"]
    X["DTD, xsi:type, unknown field,<br/>polymorphic type, object graph"] -.-> C
    X -.-> D
    J["Fail closed when parser/mapper<br/>policy is not guaranteed"] -.-> C
~~~

### 2.1. A Convenient Mapper Is Not a Safe Mapper

An object mapping library may:

- Select classes via mapping configurations;
- Instantiate objects via constructors;
- Invoke setters or assign fields;
- Restore graphs/cycles/references in certain modes;
- Interpret subtype/polymorphism information;
- Ignore unknown elements or apply defaults;
- Permit annotations/extension hooks;
- Use its own internal XML parser.

If mapping accepts only a **fixed DTO** with a few simple types, the surface is far smaller than mapping into **`Object`**, **interfaces**, **abstract classes**, or arbitrary document-chosen classes.

### 2.2. Untrusted Data Is Not Only in Text Nodes

In XML, input can control many positions:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder
    xmlns="urn:example:orders:v1"
    requestRef="external-client-label">
  <itemCode source="user">BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Untrusted parts include:

- **Element names**;
- **Attribute names and values**;
- **Text content**;
- **Namespace declarations**;
- **DOCTYPE/DTD and entity references** if permitted by the parser;
- **`xsi:type`, `xsi:nil`**, or schema-instance metadata when supported by the mapper/validator;
- **Element ordering**, **duplicate/repeated children**;
- **IDs/references** and external links;
- **Processing instructions** or extensions if used by the pipeline.

Do not assume only text nodes need validation. If the server turns an element name into a class name or property path, that already constitutes a critical boundary.

### 2.3. When Does XML Become an Injection Risk?

XML is not inherently a code-execution language. Risk emerges when **an interpreter or mapper** assigns privileged meaning to externally controlled syntax:

~~~text
XML bytes from client
  -> XML parser with DTD/entity resolver
  -> mapper with polymorphic class loading
  -> constructor/setter/extension logic
  -> business entity holding high-privilege fields
  -> DB, file, message, or API side effect
~~~

Not every mapper has all these features. The threat model must identify **the specific library/version/configuration** and **which object types are permitted**.

## 3. Risk Categories in XML Object Mapping

| Category | Mechanism | Consequence | Primary Defense |
| --- | --- | --- | --- |
| **XXE** | XML parser resolves external entities/DTDs | File disclosure, SSRF, I/O DoS | Reject DTD, disable external access |
| **Entity expansion** | Nested internal DTD entities | CPU/RAM DoS | Reject DTD, parser limits |
| **Arbitrary type mapping** | Client picks class/subtype | Side effects or gadget chains | Known DTO types, subtype allowlist |
| **Unsafe bean deserialization** | XML describes constructor/method/property operations | Unintended logic, potentially severe | Never use object-graph interpreters on input |
| **Mass assignment** | XML bound directly into domain entity | Overwriting privileged or immutable fields | Separate input DTO, explicit business mapping |
| **Type confusion** | `xsi:type`, discriminators, aliases, or polymorphic mapping | Out-of-contract types | Forbid/allowlist subtypes, strict XSD |
| **Duplicate/ambiguous fields** | Same field appears multiple times | First/last wins, inconsistent data | Cardinality and duplicate rejection |
| **Unknown extensions** | Unfamiliar elements/attributes ignored or unexpectedly mapped | Validation gap, schema drift | Strict XSD/structural allowlist |
| **Default-value ambiguity** | Missing element becomes 0/false/null | Wrong business decisions | Required fields, explicit presence checks |
| **XML namespace confusion** | Same local name yet different namespace | Wrong field/route mapping | Exact namespace-aware validation |
| **Resource exhaustion** | Oversized/deep/node-heavy XML | CPU/RAM/time DoS | Input byte, depth/count/time quotas |
| **Setter/constructor effects** | Binding runs logic with side effects | State mutated before validation | Data-only DTO, side-effect-free mapping |
| **Second-order injection** | Storing strings later used in templates/SQL/paths/HTML | Downstream injection | Parameterize/encode per sink |
| **Insecure error logging** | Logging raw XML/exceptions | Log forging/PII leaks | Reason codes, redaction |
| **Cross-tenant data mutation** | Input carries client-supplied tenant/owner | Authorization bypass | Server-derived identity/tenant |

### 3.1. XML Object Mapping Does Not Automatically Equal Remote Code Execution

A loosely configured mapper **does not automatically lead to RCE**. Outcomes depend on type instantiation capabilities, invoked methods, classpath, runtime permissions, and application side effects.

However, XML APIs specifically designed to construct objects and invoke arbitrary methods from documents can be highly dangerous on untrusted input. Avoid those APIs rather than waiting for a specific gadget exploit.

### 3.2. Do Not Equate Parse Errors with Business Authorization Errors

XML that is syntactically valid, XSD-compliant, and bound into a DTO can still request an operation the sender is unauthorized to perform. Schema validation checks **shape and data domains**, whereas authorization checks **who may do what to which resource**.

For example, **`quantity=2`** is a valid number, yet the sender may lack permission to create an order in that tenant.

## 4. DTO Design: Preventing Mass Assignment from XML

A common anti-pattern is deserializing requests into domain entities carrying internal properties:

~~~java
// Illustrates risky design: domain entity holding many fields.
class OrderEntity {
    public String itemCode;
    public int quantity;
    public String tenantId;
    public String createdBy;
    public boolean approved;
    public String paymentStatus;
}
~~~

If the mapper exposes privileged fields, a document may try to include:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
  <paymentStatus>paid</paymentStatus>
</createOrder>
~~~

This fixture illustrates **out-of-contract** fields. The application **must not** let XML dictate **approved** or **paymentStatus**.

### 4.1. DTO Contains Only Client-Selectable Fields

~~~text
Input DTO:
  itemCode: string
  quantity: integer

Server/business context:
  tenantId: authenticated tenant
  createdBy: authenticated principal
  approved: default false / workflow decision
  paymentStatus: payment subsystem decision
  orderId: server-generated identifier
~~~

Without an **approved** field on the input DTO, mapping into that DTO cannot populate it. **However, to enforce client contract compliance, reject unknown elements** rather than merely ignoring them silently.

### 4.2. Separate Business Commands from DTOs

~~~text
XML input
  -> CreateOrderXmlInput
  -> validate itemCode, quantity
  -> authenticate principal
  -> authorize "order.create" in tenant
  -> CreateOrderCommand(itemCode, quantity, tenantId, createdBy)
  -> service determines initial state
~~~

A business command is produced by **authenticated code and context**, not a free-form copy of a client object.

### 4.3. Update Cases: Higher Risk Than Create

When updating an existing record, XML may contain fields a user is unauthorized to modify even if permitted to read the record. Never use a mapper to assign all XML fields onto an existing entity.

Instead:

- Define **UpdateOrderRequest** containing only editable fields.
- Check field-level write permissions if policy requires per-field authorization.
- Load the entity scoped by tenant/owner from the DB via a controlled identifier.
- Assign each valid field explicitly in service code.
- Never allow an XML attribute to set owner/role/approval status.
- Use transactions/optimistic locking for concurrent updates.

**Mass assignment is a data-binding and authorization flaw**, requiring neither DTDs nor external entities.

## 5. Namespaces, Roots, Attributes, `xsi:type`, and `xsi:nil`

XML supports namespaces. Two elements sharing local name **createOrder** in different namespaces do not necessarily share semantics.

Contract example:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

If another document uses namespace:

~~~xml
<createOrder xmlns="urn:another:contract">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

it does not comply with the **urn:example:orders:v1** contract.

### 5.1. Do Not Compare Local Names Alone

If code checks:

~~~text
localName == "createOrder"
~~~

without checking the namespace, unfamiliar XML namespaces may be accepted unintentionally. Use a namespace-aware parser and verify **expanded name = namespace URI + local name**. Concrete prefixes like **p:** are merely aliases; the same namespace URI can use different prefixes.

### 5.2. Elements and Attributes Are Distinct Sources

A mapper may use:

- **@XmlElement** for child elements;
- **@XmlAttribute** for attributes;
- XML schema rules for required/optional;
- Default values or constructors.

Never assume attribute **role="admin"** and element **<role>admin</role>** are handled identically. They may map differently, or one may be ignored.

For security fields, it is best **not to include corresponding fields in the input DTO**, and to use strict validation to reject any out-of-contract structures.

### 5.3. `xsi:type` and Subtype Selection

XML Schema Instance defines a standard attribute **xsi:type**. In certain schema/binding contexts, it indicates an element's dynamic type. Shape illustration:

~~~xml
<request
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="SomeDeclaredSubtype">
  ...
</request>
~~~

**Not every mapper uses `xsi:type` to instantiate arbitrary classes.** However, if a product supports polymorphic types, check:

- Which subtypes are valid?
- Do subtypes map to classes/behaviors with side effects?
- Is the type discriminator in a schema allowlist?
- Does the mapper allow out-of-contract runtime types?
- Is default typing or arbitrary class-name declaration enabled?
- Does the type hierarchy expand when dependencies/plugins are added?

If the use case only needs **CreateOrderXml**, there is no reason for XML to select a service class or an unrelated object.

### 5.4. `xsi:nil`, Missing Fields, and Default Values

A field may be:

- Absent;
- An empty element;
- Whitespace-only;
- Marked **xsi:nil="true"** if allowed by the mapper/schema;
- A valid value;
- Repeated multiple times.

These states are not always equivalent. For example, a primitive **int** in some binding classes defaults to 0 when the element is absent, confusing **missing** with **quantity=0**. Use boxed/nullable types in input DTOs when presence detection is needed, and enforce explicit required-field validation.

Do not let XML use nulls/defaults to bypass business checks.

### 5.5. Duplicate Elements and Cardinality

If **quantity** appears twice:

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>999</quantity>
</createOrder>
~~~

a mapper may reject, take the first, take the last, or map into a collection depending on configuration. Applications must not let security decisions hinge on this discrepancy.

**Strict XSD maxOccurs=1 or an explicit structural validator** must reject duplicates when the contract permits only one field. Avoid having a validation step read the first quantity while business binding reads the last.

### 5.6. Unknown Extensions and "Lax" Schemas

Options such as **any**, **anyAttribute**, **processContents="lax"**, extension points, or "ignore unknown properties" aid compatibility yet can turn abnormal input into silently accepted data.

If a sensitive API does not require schema extensibility:

- Do not declare arbitrary extension elements.
- Reject unknown attributes/elements.
- Do not read unknown content into arbitrary object graphs.
- Do not write XSDs lacking cardinality bounds.
- Review schema changes explicitly across contract versions.

If extension metadata is required, isolate it within a **dedicated subtree with size/field-count/type limits**, never allowing it to override core security fields.

## 6. XXE, DTDs, and Entity Expansion Happen Before Mapping

An XML mapper typically invokes an underlying parser or creates one itself. It is at this layer that **XML External Entity (XXE)** or **entity expansion DoS** can occur.

Example DTD with a small, non-overloading internal entity:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE createOrder [
  <!ENTITY code "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&code;</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

In a use case that does not need DTDs, the parser must **reject documents containing DOCTYPE**, even when the entity is only 7 characters long.

### 6.1. Internal Entities and External Entities Differ

- **Internal entity:** value defined inside the XML DTD; deeply nested entities can cause expansion DoS.
- **External entity:** the parser may access files/URLs if resolvers are allowed, causing file disclosure/SSRF and I/O issues.
- **External DTD/schema:** parsers/validators may fetch external resources from document context.

**Disabling network access does not prevent internal entity expansion.** Conversely, blocking internal expansion does not guarantee external schema/stylesheet resolution is disabled across all other APIs.

### 6.2. Parsers Can Process Entities Before the Object Mapper

Flow:

~~~text
Raw XML bytes
  -> DOCTYPE/DTD/entity resolution
  -> XML events/DOM tree
  -> type/object mapping
  -> application validation
~~~

If the parser already accessed a file or exhausted RAM before the mapper inspects fields, object validation **arrives too late**. Configure the XML parser at **the actual parse point**, not merely by checking the DTO afterward.

### 6.3. When Business Logic Does Not Need DTDs

Policy:

~~~text
Disallow DOCTYPE
Disable external general/parameter entities
Disable external DTD/schema access
Disable XInclude if unneeded
Bound input bytes and parser complexity
Fail closed if hardening features are unsupported
~~~

Do not rely solely on regex searching raw bytes for **<!DOCTYPE**. The XML parser must enforce proper grammar/encoding and reject DTDs via explicit API semantics.

### 6.4. A Parser Blocking DTDs Can Still Be Overloaded

A document without DTDs containing millions of nodes, huge text blocks, or deep element nesting can still exhaust CPU/RAM. The system needs:

- Input body size limits;
- XML element/node/text/depth quotas as required by the use case;
- Time/CPU/memory quotas;
- Concurrency/queue limits;
- Bounded output and downstream processing.

Do not use "XXE is disabled" as an excuse to skip resource exhaustion defenses.

## 7. Strict Mapping and Schemas: Accepting Only the Exact Contract

A **createOrder** API has a minimal contract:

| Component | Rule |
| --- | --- |
| Root | `createOrder`, namespace **urn:example:orders:v1** |
| `itemCode` | Exactly one element, string 1–32 chars matching grammar |
| `quantity` | Exactly one element, integer 1–100 |
| Attributes | No additional attributes permitted |
| Other elements | None permitted |
| DTD | Forbidden |
| `xsi:type` | Unneeded; reject if present |
| `xsi:nil` | Forbidden on required fields |
| Body bytes | Bounded |
| Element depth | Fixed per schema, shallow |
| Business fields | tenant/creator/approval determined by server |

A **strict XSD** can specify root, namespace, field types, ordering, minOccurs, and maxOccurs. Still distinguish clearly:

- **XSD validation** checks XML shape/types;
- **DTO validation** checks additional rules or assists mapping;
- **Authorization** checks permissions;
- **Parser security** forbids DTDs/external entities.

### 7.1. Closed Contract XSD Example

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  targetNamespace="urn:example:orders:v1"
  xmlns:o="urn:example:orders:v1"
  elementFormDefault="qualified">

  <xs:simpleType name="ItemCodeType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="32"/>
      <xs:pattern value="[A-Z0-9_-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="createOrder">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="itemCode" type="o:ItemCodeType"
                    minOccurs="1" maxOccurs="1"/>
        <xs:element name="quantity" minOccurs="1" maxOccurs="1">
          <xs:simpleType>
            <xs:restriction base="xs:positiveInteger">
              <xs:maxInclusive value="100"/>
            </xs:restriction>
          </xs:simpleType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

This illustrative schema **declares neither xs:any nor xs:anyAttribute**. Unfamiliar elements/attributes will be rejected by strict schema validation.

### 7.2. XSD Also Has External Resource Paths

A schema can reference **xs:include**, **xs:import**, or external resources. When validating user XML:

- The server selects **pinned/versioned** schemas;
- Never let clients dictate arbitrary schema URLs;
- Disable external DTD/schema fetching when unneeded;
- Use local trusted schemas or resolver allowlists;
- Limit resources and handle errors fail-closed;
- Never treat client-supplied `schemaLocation` hints as automatically trusted sources.

If the application lets clients pick XSDs and fetch external resources, XSD validation itself becomes another attack surface.

### 7.3. XSD Does Not Grant Client Permissions

XSD can confirm `quantity` is valid without knowing:

- Whether the sender holds `order.create` permission;
- Which tenant is authenticated;
- Whether `itemCode` belongs to the catalog the user may purchase;
- Whether sufficient inventory exists;
- Whether the order requires approval;
- Whether the operation is idempotent.

Thus, structurally valid XML must still pass business validation and authorization.

## 8. Java/Jakarta XML Binding: Decouple the XML Parser from the Object Mapper

**Jakarta XML Binding** (formerly widely known as **JAXB**) maps XML into known Java classes. Using JAXB **is not inherently dangerous deserialization**; risk depends on which classes can be bound, XML parser settings, and how DTOs enter business logic.

A conservative pipeline:

1. Limit XML bytes at ingress;
2. Parse with a hardened XML parser forbidding DOCTYPE/external entities;
3. Validate root/namespace and strict XSD;
4. Bind from a controlled DOM/SAX source into a fixed DTO;
5. Validate values and business authorization;
6. Construct business commands; never deserialize directly into entities carrying privileged fields.

### 8.1. Java: Safe Parser and Fixed DTO

The snippet uses Jakarta XML Binding APIs/providers and DOM/JAXP. XML is bounded to 16 KiB, suitable for illustrating a small API.

~~~java
import java.io.ByteArrayInputStream;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.dom.DOMSource;

import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Unmarshaller;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;

import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class SafeOrderXmlMapping {
    private static final int MAX_XML_BYTES = 16 * 1024;
    private static final String NS = "urn:example:orders:v1";

    @XmlRootElement(name = "createOrder", namespace = NS)
    @XmlAccessorType(XmlAccessType.FIELD)
    public static class CreateOrderXml {
        @XmlElement(name = "itemCode", namespace = NS, required = true)
        public String itemCode;

        @XmlElement(name = "quantity", namespace = NS, required = true)
        public Integer quantity;

        public CreateOrderXml() {}
    }

    public static final class CreateOrderCommand {
        public final String itemCode;
        public final int quantity;

        public CreateOrderCommand(String itemCode, int quantity) {
            this.itemCode = itemCode;
            this.quantity = quantity;
        }
    }

    public static CreateOrderCommand parse(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes == null ||
            xmlBytes.length == 0 ||
            xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        // Do not treat this as a replacement for disallow-doctype-decl.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        Document document = builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );

        Element root = document.getDocumentElement();

        if (!NS.equals(root.getNamespaceURI()) ||
            !"createOrder".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Invalid XML root");
        }

        // Production: run strict XSD validation from section 8.2
        // here, before unmarshalling.

        JAXBContext context =
            JAXBContext.newInstance(CreateOrderXml.class);
        Unmarshaller unmarshaller = context.createUnmarshaller();

        JAXBElement<CreateOrderXml> result =
            unmarshaller.unmarshal(
                new DOMSource(document),
                CreateOrderXml.class
            );

        CreateOrderXml dto = result.getValue();

        if (dto.itemCode == null ||
            !dto.itemCode.matches("[A-Z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("Invalid itemCode");
        }

        if (dto.quantity == null ||
            dto.quantity < 1 || dto.quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        return new CreateOrderCommand(
            dto.itemCode, dto.quantity.intValue()
        );
    }
}
~~~

### 8.2. Strict XSD Validation from a Server-Owned Schema

Combined with the XSD in section 7, an example using **SchemaFactory** to validate the DOM tree parsed by a safe parser:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Document;

public final class LocalOrderSchema {
    private LocalOrderSchema() {}

    public static void validate(Document document)
            throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        try (InputStream xsd =
                 LocalOrderSchema.class.getResourceAsStream(
                     "/schemas/create-order-v1.xsd"
                 )) {
            if (xsd == null) {
                throw new IllegalStateException(
                    "Trusted local XSD not found"
                );
            }

            Schema schema = factory.newSchema(
                new StreamSource(xsd)
            );
            Validator validator = schema.newValidator();

            validator.setProperty(
                XMLConstants.ACCESS_EXTERNAL_DTD, ""
            );
            validator.setProperty(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
            );

            validator.validate(new DOMSource(document));
        }
    }
}
~~~

The resource **/schemas/create-order-v1.xsd** must actually be packaged in the application and server-controlled. The snippet shows validation called **before** `unmarshal`; without XSD or an equivalent structural validator, section 8.1 alone **is not enough to reject all unknown/duplicate elements**.

### 8.3. Why Pass `DOMSource` Instead of a Raw `InputStream`?

If you call directly:

~~~java
unmarshaller.unmarshal(untrustedInputStream);
~~~

the mapper may instantiate its own parser depending on implementation/provider. Never assume that parser is hardened without verifying.

When passing a **DOMSource** from an explicitly configured **DocumentBuilder**:

- XML bytes have already passed through DTD/XXE policies;
- Root/namespace can be inspected;
- XSD validation can run on the DOM;
- Binding does not re-parse raw XML in this call.

DOM fits small documents. For large XML, consider streaming via **SAXSource** with a hardened `XMLReader` and appropriate quotas. Never use DOM for unbounded documents.

### 8.4. `required=true` Is Not a Complete Runtime Validator

The annotation **@XmlElement(required=true)** expresses schema/contract intent, yet should not be treated as a mechanism that automatically rejects all missing fields, unknown elements, or duplicates at runtime.

When strictness matters, use XSD or tested structural validation to:

- Reject missing required elements;
- Reject unknown attributes/elements;
- Reject duplicate elements;
- Verify exact root namespace;
- Enforce cardinality;
- Handle `xsi:type`/`xsi:nil` per contract;
- Enforce length/numeric ranges.

If the mapper ignores an **approved** field sent by the client, the DTO may avoid mass assignment, yet contract compliance remains loose. For privilege-impacting APIs, rejecting out-of-schema input is usually preferable.

### 8.5. Feature Support and Fail-Closed Behavior

JAXP feature/property names can vary by parser provider/JDK/runtime. If calling `setFeature` or `setProperty` for a mandatory security policy is rejected, never catch and proceed with a default parser.

Error classification:

- **Configuration failure:** unsupported parser security feature, missing trusted XSD -> fail closed.
- **Parser rejection:** malformed XML or forbidden DOCTYPE -> return controlled input error.
- **Schema rejection:** out-of-contract structure.
- **Field/business validation:** invalid values.
- **Authorization denial:** caller lacks permission, even for valid XML.

Do not treat successful JAXB deserialization as proof that all defensive layers passed.

## 9. Python: `defusedxml` and Explicit Mapping to a Dataclass

Python's **ElementTree** mainly parses XML into an element tree; it does not automatically reconstruct arbitrary Python objects from document class names. For a small API, we can use **defusedxml** to block DTD/entity/external references, then map fields explicitly to a **frozen dataclass**.

The example below implements the exact **createOrder** contract described earlier: only two child elements in the required namespace, no attributes, no nesting, and no duplicates.

~~~python
from dataclasses import dataclass
import re

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

NS = "{urn:example:orders:v1}"

ROOT = NS + "createOrder"
ITEM_CODE = NS + "itemCode"
QUANTITY = NS + "quantity"

MAX_XML_BYTES = 16 * 1024

@dataclass(frozen=True)
class CreateOrderCommand:
    item_code: str
    quantity: int

def parse_order_xml(data: bytes) -> CreateOrderCommand:
    if not isinstance(data, bytes):
        raise ValueError("XML must be bytes")

    if len(data) == 0 or len(data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        root = fromstring(
            data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML rejected by parser policy") from exc

    if root.tag != ROOT:
        raise ValueError("Unexpected root or namespace")

    if root.attrib:
        raise ValueError("Root attributes are forbidden")

    if root.text is not None and root.text.strip():
        raise ValueError("Unexpected text inside root")

    children = list(root)
    if len(children) != 2:
        raise ValueError("Expected exactly two child elements")

    # Element ordering is part of the contract in this example.
    if [child.tag for child in children] != [
        ITEM_CODE, QUANTITY
    ]:
        raise ValueError("Unexpected elements or order")

    values: dict[str, str] = {}

    for child in children:
        if child.attrib:
            raise ValueError("Child attributes forbidden")

        if len(child) != 0:
            raise ValueError("Nested XML elements forbidden")

        if child.tail is not None and child.tail.strip():
            raise ValueError("Unexpected mixed content")

        values[child.tag] = (
            "" if child.text is None else child.text
        )

    item_code = values[ITEM_CODE]
    quantity_text = values[QUANTITY]

    if re.fullmatch(r"[A-Z0-9_-]{1,32}", item_code) is None:
        raise ValueError("Invalid itemCode")

    # ASCII digits only; avoid int() on arbitrary strings.
    if re.fullmatch(r"[0-9]{1,3}", quantity_text) is None:
        raise ValueError("Invalid quantity syntax")

    quantity = int(quantity_text)
    if not 1 <= quantity <= 100:
        raise ValueError("Invalid quantity range")

    return CreateOrderCommand(
        item_code=item_code,
        quantity=quantity,
    )
~~~

### 9.1. Defensive Layers in the Example

- Limits **raw bytes** before the parser;
- Blocks **DTDs, entities, and external references**;
- Exact root and namespace;
- Forbids root/child attributes;
- Forbids unknown/repeated/nested elements;
- Enforces element order per illustrative XSD;
- Rejects unexpected mixed content;
- Fixed grammar for `itemCode`;
- `quantity` is ASCII decimal 1–100;
- Immutable DTO containing only application-permitted fields;
- No **tenantId**, **isAdmin**, **approved**, or **paymentStatus** in the DTO.

### 9.2. Limitations of the Example

- Does not perform authentication and authorization;
- Does not replace application transaction management;
- Despite a small byte limit, larger XML requires appropriate node/depth/time/memory limits;
- **ElementTree** may skip XML comments or processing instructions by default; this example does not guarantee rejecting all comment/PI syntax. If the contract strictly forbids them, write specific parser policies/tests;
- When full XSD is required, use a safely configured validation engine with external access disabled; manual mapping here suits only small grammars;
- Never use **`root.itertext()`** to ignore unknown child elements while still collecting text;
- Never add a post-validation normalize/decode step that alters field meaning.

### 9.3. Polymorphism with an Allowlist

If XML specifies an action type, avoid:

~~~python
# AVOID:
# importlib.import_module(xml_type).SomeClass(**xml_fields)
~~~

Replace with an explicit registry:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CreateOrder:
    item_code: str
    quantity: int

@dataclass(frozen=True)
class CancelOrder:
    order_ref: str

ALLOWED_ACTIONS = {
    "create": CreateOrder,
    "cancel": CancelOrder,
}

def choose_allowed_action(action_name: str):
    if action_name not in ALLOWED_ACTIONS:
        raise ValueError("Unsupported action")
    return ALLOWED_ACTIONS[action_name]
~~~

This is only a **type allowlist** example. Production must validate each action's individual fields rather than blindly passing raw dictionaries with unknown keys into constructors.

### 9.4. Never Turn XML Property Names into Arbitrary Python Attributes

An anti-pattern:

~~~python
# UNSAFE if keys are client-created:
for name, value in untrusted_xml_fields.items():
    setattr(domain_entity, name, value)
~~~

It can alter sensitive attributes, overwrite other fields, or trigger descriptor/property setters. In Python, use frozen dataclasses or DTOs with explicit constructor fields and map to domain entities in service code.

## 10. .NET: `XmlReaderSettings` Before `XmlSerializer`

In .NET, **XmlSerializer** can bind XML into a known type. When receiving untrusted XML, construct an **XmlReader** with explicit security settings and pass that reader to the DTO serializer. The snippet uses modern C# syntax (nullable reference types and records).

~~~csharp
using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Xml;
using System.Xml.Serialization;

[XmlRoot("createOrder", Namespace = "urn:example:orders:v1")]
public sealed class CreateOrderXml
{
    [XmlElement("itemCode", Namespace = "urn:example:orders:v1")]
    public string? ItemCode { get; set; }

    [XmlElement("quantity", Namespace = "urn:example:orders:v1")]
    public string? Quantity { get; set; }
}

public sealed record CreateOrderCommand(
    string ItemCode,
    int Quantity
);

public static class SafeOrderXml
{
    private const int MaxXmlBytes = 16 * 1024;

    public static CreateOrderCommand Parse(byte[] xmlBytes)
    {
        if (xmlBytes is null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxXmlBytes)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = MaxXmlBytes,
            MaxCharactersFromEntities = 1024,
            IgnoreComments = true
        };

        using var stream = new MemoryStream(xmlBytes);
        using var reader = XmlReader.Create(stream, settings);

        // Deserialize only into a predetermined input DTO.
        var serializer = new XmlSerializer(typeof(CreateOrderXml));
        var dto = (CreateOrderXml?)serializer.Deserialize(reader);

        if (dto?.ItemCode is null ||
            !Regex.IsMatch(dto.ItemCode, @"\A[A-Z0-9_-]{1,32}\z"))
        {
            throw new ArgumentException("Invalid itemCode");
        }

        if (dto.Quantity is null ||
            !Regex.IsMatch(dto.Quantity, @"\A[0-9]{1,3}\z") ||
            !int.TryParse(dto.Quantity, out var quantity) ||
            quantity < 1 || quantity > 100)
        {
            throw new ArgumentException("Invalid quantity");
        }

        return new CreateOrderCommand(
            dto.ItemCode, quantity
        );
    }
}
~~~

### 10.1. Key Settings

- **DtdProcessing.Prohibit:** instructs XmlReader to reject DTDs;
- **XmlResolver = null:** provides no resolver for external resources;
- **MaxCharactersInDocument:** caps character counts per XmlReader semantics;
- **MaxCharactersFromEntities:** adds a cap if another code path supports entity expansion; here DTDs are already prohibited;
- **XmlSerializer(typeof(CreateOrderXml)):** chooses a fixed DTO, never arbitrary classes from XML.

Illustrative numbers fit small documents and must be tuned. Verify property semantics on **the actual runtime**, especially where 0 means unlimited.

### 10.2. Strictness Remains Incomplete Without XSD

The snippet above does not implement XSD validation. Some serializers ignore unknown elements/attributes or invoke **UnknownElement**/**UnknownAttribute** callbacks. Observation callbacks **do not automatically substitute for rejection**.

When a strict contract is required:

- Enable XML Schema validation with a server-supplied schema;
- Never fetch `schemaLocation` from clients;
- Catch validation errors and reject;
- Test unknown/duplicate elements, wrong namespaces, `xsi:type`, and `xsi:nil`;
- Never deserialize XML directly into classes with side-effecting business setters.

### 10.3. `XmlSerializer`, `DataContractSerializer`, and `XmlDictionaryReader`

| API | Purpose | Security Notes |
| --- | --- | --- |
| **XmlSerializer** | Binds XML to classes/annotations/schemas | Fixed DTO, safe XmlReader, strict contract |
| **DataContractSerializer** | Data contracts and object graphs via known types | Control known types and graph size |
| **XmlReader** | Parses XML stream | DTD/external access and character limits |
| **XmlDictionaryReader** | Reader with quotas in certain APIs | `MaxDepth`, `MaxStringContentLength`, `MaxArrayLength`... |
| **NetDataContractSerializer** | Persists CLR runtime type information | Unsuitable for arbitrary untrusted data |
| **XamlReader** | Parses XAML object markup | Not a generic safe XML DTO parser |

If using **DataContractSerializer**, control **known types**, object-graph options, quotas, and the XML reader. **Never pick a serializer that restores arbitrary runtime classes** simply because input is human-readable text/XML.

### 10.4. Deserialization Does Not Grant Permissions

Even with a valid DTO quantity, a user may lack permission to create an order or modify another tenant's resource. Authorization and business policies always sit **after parsing/schema validation** and before mutation.

## 11. XML Deserialization APIs with Dangerous Surfaces

### 11.1. Java Beans `XMLDecoder` Is Not an Ordinary XML Data Parser

**java.beans.XMLDecoder** supports an XML format with semantics to instantiate objects, construct JavaBeans, and operate through properties/methods by API design. It is unsuitable for reading business XML from untrusted sources.

**Do not use `XMLDecoder` to parse XML documents supplied by untrusted clients/partners/file uploads.** If the system must import XML configs, use parsers/mappers into fixed DTO classes with schemas and known types instead of granting documents authority to interpret JavaBeans operations.

You do not need to demonstrate a specific gadget to spot the architectural weakness: `XMLDecoder` interprets **object operation** semantics far beyond reading plain elements/text.

### 11.2. XStream: Object Graphs, Aliases, and Type Permissions

**XStream** can convert XML into object graphs with aliases, converters, and type permission controls for restorable objects. Default settings and security APIs must be verified by version.

Review questions:

- Exactly which classes are allowed to be deserialized?
- Is there a narrow **type allowlist** or broad wildcards?
- Do converters/custom adapters produce side effects?
- Are there interface/abstract/`Object` fields permitting arbitrary subtypes?
- Can input select out-of-contract XML aliases or class names?
- Can references/cycles cause graph growth?
- Are DTD/XXE and the underlying XML parser protected separately?
- Are there library/version advisories requiring remediation?

Never open permissions for an entire package merely because DTOs reside there if that package also contains business services, file/network types, or unnecessary classes.

A **known-type allowlist** is an important control yet does not replace field validation, quotas, or authorization. If a feature needs only a few fields, direct DTO mapping is easier to verify than restoring arbitrary object graphs.

### 11.3. Jackson XML and Polymorphic Type Metadata

**Jackson XML** can bind XML into POJOs using annotations and polymorphic type-handling mechanisms similar to other Jackson bindings. Related risks:

- Enabling overly broad **default typing**;
- Letting input carry arbitrary runtime class names;
- Accepting out-of-allowlist subtypes;
- Using side-effecting custom deserializers;
- Mapper receiving classes with privileged fields;
- Underlying StAX/JAXP XML parser permitting out-of-policy DTDs/entities.

Do not conclude **every application using Jackson XML has RCE**. Risk depends on version, type config, converters, classpath, and runtime permissions.

If polymorphism is needed, use a reviewed **discriminator enum** and **allowlisted subtypes**, rather than letting XML select classes by full package name.

### 11.4. SOAP Frameworks, Spring OXM, and Dependency Wrappers

An application may harden a DOM parser in helper A, yet SOAP/OXM framework B instantiates its own StAX parser with different settings. Always locate **exactly where raw bytes are parsed**.

Determine:

- Which library performs the initial XML parsing?
- Does the framework support disabling DTD/XXE and setting resource limits?
- Which classes does the mapper use, and is dynamic type loading active?
- Where is XSD validation enforced?
- Is XML ever re-parsed by another dependency?
- What limits cover SOAP envelopes/headers/bodies?
- Has a small DTD fixture been tested through the real framework?

**A security flag on one parser does not configure every XML parser in the service.**

### 11.5. Do Not Equate XML Deserialization with JSON Deserialization

XML involves namespaces, DTDs/entities, attributes, schema-instance metadata, and varied parsing modes. Standard JSON has no DTD/entity resolver.

Nevertheless, both XML and JSON can suffer from:

- Mass assignment;
- Dynamic/polymorphic type restoration;
- Unknown field handling gaps;
- Dangerous constructors/setters;
- Resource exhaustion from object graphs;
- Authorization flaws;
- Second-order injection when data flows to other sinks.

Distinguish **format risks** from **object-binding layer risks**.

## 12. Easily Overlooked Mapping Discrepancies

### 12.1. Missing, Empty, Null, and Default

Three documents can be interpreted differently by mappers:

~~~xml
<!-- Missing field -->
<createOrder xmlns="urn:example:orders:v1">
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<!-- Empty element -->
<createOrder xmlns="urn:example:orders:v1">
  <itemCode/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<!-- Whitespace-only text -->
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>   </itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

A primitive type can receive a default zero/false when omitted, causing the application to confuse **missing** with **value=0**. Use nullable/boxed fields on input DTOs when detecting presence matters, and validate required fields.

### 12.2. Attributes and Elements Can Supply Competing Values

~~~xml
<createOrder xmlns="urn:example:orders:v1" quantity="999">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

If a validator reads `quantity` from the element while another mapper takes the attribute, discrepancies occur. Strict XSD/structural policies should allow only one valid location and reject the rest.

### 12.3. Namespace Prefix Is Not Namespace Identity

Two XML fragments:

~~~xml
<a:createOrder xmlns:a="urn:example:orders:v1"/>
<b:createOrder xmlns:b="urn:example:orders:v1"/>
~~~

share the same **expanded name**, despite differing prefixes. Verify **namespace URI and local name**, never raw prefix strings, when enforcing contracts.

### 12.4. Duplicate First-Wins/Last-Wins

A mapper may take the first value, the last, an array, or reject on repeated fields. If the schema expects one `quantity`, enforce `maxOccurs=1` or an equivalent structural check. Never let validator and business mapper pick different values.

### 12.5. XML ID/IDREF and Graph References

Some binding models support IDs and references, able to restore object graphs with cycles or shared references. When enabled:

- Cap object counts, reference counts, and graph depth;
- Reject duplicate IDs/dangling references;
- Never resolve network/file URIs automatically;
- Never treat an XML object ID as authority to access a DB entity;
- Never let graph references bypass field validation;
- Never let XML reference another tenant's resource via ID alone.

### 12.6. Mixed Content and Whitespace

XML permits text interleaved with child elements. Example:

~~~xml
<itemCode xmlns="urn:example:orders:v1">BOOK
  <extra>IGNORED</extra>
-42</itemCode>
~~~

If the contract expects `itemCode` to be plain text, reject nested elements. Never call a helper collecting all descendant text while ignoring unexpected nested structure.

### 12.7. `xsi:type` and Extension Points

Schemas containing **xs:any**, **xs:anyAttribute**, permissive extensions, or runtime subtype mapping broaden the controllable data surface. If genuinely required:

- Isolate the extension subtree;
- Set size/field/depth limits;
- Allow only approved subtypes/aliases;
- Prevent extensions from overriding core security fields;
- Maintain versioning and migration tests;
- Check behavior when dependency classpaths gain new types.

### 12.8. XML Attributes Can Carry Resource References

Attributes like **href**, **src**, **schemaLocation**, **xml:base**, or application-specific URIs may contain paths or URLs. They do not cause SSRF merely by appearing; risk depends on whether **the consumer** resolves them automatically.

Never perform network/file I/O on raw URIs without allowlists, URL parsers, scheme/host/IP policies, and appropriate permissions. A mapper that is safe regarding object types can still pass an untrusted URL to a downloader downstream.

## 13. Resource Limits Before and After Object Mapping

DTD-free, well-formed XML can still be massive or packed with nodes, attributes, or nested elements. Every class instance/collection allocated by an object mapper increases memory overhead.

| Control | Layer | Risk Mitigated |
| --- | --- | --- |
| **Request body bytes** | Ingress | Oversized payloads |
| **DTD/DOCTYPE rejection** | Parser | Entity definitions when unneeded |
| **External entity/DTD access denial** | Parser | XXE, file/network IO |
| **Entity replacement/size limits** | Parser | Internal entity amplification if DTD is allowed |
| **Element depth** | Parser/validator | Deeply nested structures |
| **Element/node count** | Parser/mapper | Oversized DOM/object graphs |
| **Attribute count/value length** | Parser/validator | Attribute explosion |
| **Max collection cardinality** | DTO/schema | Huge lists/arrays |
| **Object graph reference count** | Serializer | Graph cycles/references |
| **CPU/memory/time quotas** | Worker | Host resource impact |
| **Concurrency/bounded queues** | Service | Concurrent overload |
| **Output/event size** | Downstream | Giant output generation |
| **Archive expanded bytes** | Importer | ZIP/XML container bombs |

### 13.1. Byte Limits Do Not Replace DOM/Object Count Limits

XML with many short tags can allocate vast numbers of nodes/objects. Even when raw bytes fit under the upload limit, the DOM or bound object memory footprint can be substantially larger. Set workload-appropriate quotas.

### 13.2. Streaming Is Not Automatically Immune to XML Bombs

SAX/StAX reduces peak memory by avoiding holding a full DOM, yet can still:

- Emit huge event counts;
- Expand entities if DTDs are permitted;
- Trigger callbacks creating unbounded objects;
- Read external resources;
- Burn CPU/time on large schemas or collections.

Streaming must be paired with parser policies, counters, deadlines, and bounded downstream mapping.

### 13.3. HTTP Timeouts Do Not Mean the Parser Stops

A gateway returning a timeout may simply stop waiting while a background worker keeps parsing XML. For high-risk workloads, enforce parser limits first, followed by worker isolation (CPU/memory/time/process), bounded queues, and verified cancellation/cleanup.

### 13.4. XML Inside Archives Creates Multiple Layers of Amplification

Example importing DOCX/EPUB/OOXML:

~~~text
Small archive file
  -> ZIP extraction
  -> XML parts
  -> XML parsing
  -> object mapping
  -> rendering/output
~~~

Protect **archive entry paths**, **decompressed bytes**, **XML parser budgets**, **object counts**, and **renderer output**. Blocking XXE does not block ZIP bombs or path traversal.

## 14. Authorization and Business-State Mapping

Valid XML proves only that input fits the contract. It grants no permission to execute operations.

~~~text
createOrder(itemCode="BOOK-42", quantity=2)
  -> safe XML parse
  -> strict schema validation
  -> DTO
  -> field validation
  -> authenticate principal
  -> authorize order.create for current tenant
  -> check item/catalog/quota/business rules
  -> server-generated orderId
  -> approved=false per workflow
  -> commit transaction
~~~

### 14.1. Never Take Actor/Tenant from XML

If XML contains out-of-contract fields:

~~~xml
<tenantId>another-tenant</tenantId>
<createdBy>admin</createdBy>
<approved>true</approved>
~~~

**reject** them when strict schema forbids them. Never use them to alter the authenticated principal, current tenant, or approval state.

If business logic allows users to specify a target tenant/resource, treat it as an **authorized parameter**, never automatically becoming the tenant identity.

### 14.2. Update Operations and Per-Field Permissions

A user may be allowed to edit **displayName** yet forbidden from editing **role** or **billingStatus**. Update DTOs must include only fields editable under that permission, rather than taking whole XML documents and setting all properties on a loaded entity.

Suitable flow:

- Identify resource ID via route/contract;
- Load entity within the permitted tenant scope;
- Verify permissions to modify both the resource and each field;
- Apply values from the input DTO;
- Verify invariants;
- Commit transaction and audit the outcome.

### 14.3. Constructors and Setters with Side Effects

If a class has setters/constructors sending messages, writing files, or calling DBs, an XML mapper can trigger side effects **before business validation**.

Input DTOs should be **data-only**, without methods mutating the system when the mapper sets fields. Side effects belong after parser, XSD, field validation, authorization, and transaction boundaries.

### 14.4. Mass Assignment Can Occur Outside the XML Mapper

A handler might validate XML properly yet subsequently merge arbitrary query/body/header maps onto an entity. Review the full path **from input to mutation**, not only the JAXB/XmlSerializer call.

## 15. Second-Order Injection and Output After XML Mapping

Data parsed into a DTO can still flow into other sinks:

| Sink | Potential Flaw | Defense |
| --- | --- | --- |
| **SQL/NoSQL** | String concatenation into queries/filters | Parameters, structured query APIs |
| **Shell/OS command** | Concatenation into shell commands | Avoid shells, argument arrays |
| **XPath/XQuery** | Concatenation into expressions | Fixed expressions + variable binding |
| **HTML/DOM** | Rendering fields as markup | Context-appropriate text encoding/sanitization |
| **Template** | Compiling user text as template source | Data-only context, trusted templates |
| **Filesystem path** | XML field used as relative/absolute path | Identifier mapping, path containment |
| **HTTP URL** | XML-supplied URL triggers downloads | SSRF defenses, allowlists |
| **CSV/spreadsheet** | Formula-like cells | Spreadsheet-specific cell policies |
| **Log/SIEM** | CRLF or query injection | Structured logging, safe query construction |
| **AI prompt** | XML containing forged privilege instructions | Treat as data, tool authority boundaries |

### 15.1. XML Escaping Does Not Replace HTML Output Encoding

Parsed XML text can contain characters like **<** or **&**. When rendering text into HTML, **encode for HTML context** rather than assuming safety because it came from XML.

### 15.2. SQL Parameterization and Authorization Remain Necessary

Even when `itemCode` matches a regex, values must still pass through prepared statements/appropriate query builders and resource access checks. Regexes do not replace parameterization or tenant scoping.

### 15.3. Do Not Store XML and Re-Deserialize with a Different Parser

A system might receive XML, validate with a safe parser, and save raw bytes. Next day, a background worker re-reads it using a different library with weaker DTD/type settings. That is a **second-order risk**.

If raw XML must be stored:

- Record provenance/validation version;
- Limit size/retention;
- Ensure every reader applies equivalent parser policies;
- Never treat raw XML as trusted solely because it passed through the API;
- Consider storing **validated typed representations** instead of raw XML where appropriate.

### 15.4. Logging Rejected XML

Never log entire XML bodies because they can hold credentials, PII, CRLF, or content crafted to confuse log viewers. Log **reason codes**, route ID, measured input bytes, policy version, and a server-generated correlation ID.

If forensic evidence is needed, use dedicated encrypted, access-controlled storage with retention limits rather than default full-body logging.

## 16. Testing XML Object Mapping with Small Fixtures and Clear Oracles

To test whether an XML mapper is properly hardened, you do not need destructive payloads or real gadget triggers. Verify **security invariants** using small fixtures, DTO shape assertions, and checks confirming zero unintended side effects.

A **test oracle** defines expected outcomes clearly enough to decide pass/fail. For **createOrder**, an oracle might include:

~~~text
Accepted input:
  XML with valid namespace and XSD
  valid itemCode
  integer quantity 1..100
  no DTD, no unknown fields
  caller holds order.create permission

Rejected input:
  malformed / DOCTYPE / unknown elements
  duplicate quantity / invalid xsi:type
  missing fields or out-of-range quantity
  dynamic type outside allowlist
  unauthorized caller

Invariants:
  XML cannot set approved, role, tenantId, paymentStatus
  XML cannot select arbitrary classes/methods/constructors
  parser never invokes external resource resolvers
  rejected requests cause zero business side effects
  error logs contain no raw secrets/payloads
~~~

### 16.1. Valid Fixture

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Expected: parsing, strict schema validation, and DTO mapping succeed; business operations execute only if authorization permits.

### 16.2. Tiny Internal DOCTYPE Fixture

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE createOrder [
  <!ENTITY code "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&code;</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Expected for DTD-free use cases: **reject DOCTYPE** without waiting for massive expansion. This tests parser policy safely, not CPU exhaustion.

### 16.3. Unknown Security Field

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
</createOrder>
~~~

Expected:

- Strict schema/structural validator rejects;
- No approved order is created;
- `approved` is not injected into the domain entity;
- Audit records a reason code like **unknown_field** or **schema_validation_failed**, without logging full raw XML.

**If the mapper simply ignores `approved` and the DTO omits it**, the application may avoid mass assignment yet should still evaluate whether accepting unknown fields matches the API contract.

### 16.4. Duplicate Quantity

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>999</quantity>
</createOrder>
~~~

Expected: reject duplicate/cardinality violation rather than picking first/last by mapper behavior. This test is crucial if validation and business mapping use different parsers.

### 16.5. Wrong Namespace

~~~xml
<createOrder xmlns="urn:another:contract">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Expected: reject due to wrong root namespace. Do not match only on the **createOrder** local name.

### 16.6. Out-of-Contract `xsi:type`

~~~xml
<createOrder
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="UnexpectedSubtype">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>
~~~

Expected when the schema forbids the attribute/subtype: reject. You do not need type names pointing to real classes or exploit chains. The goal is proving **input cannot choose arbitrary runtime types**.

### 16.7. `xsi:nil`, Missing, and Empty

Cases:

~~~xml
<createOrder
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <itemCode xsi:nil="true"/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <itemCode/>
  <quantity>2</quantity>
</createOrder>
~~~

~~~xml
<createOrder xmlns="urn:example:orders:v1">
  <quantity>2</quantity>
</createOrder>
~~~

Expected: reject per required-field, null/empty, and XSD policies, never allowing missing values to become accepted defaults.

### 16.8. Resource Quotas with Controlled Fixtures

Do not create XML with millions of nodes to test a parser. In test environments, lower quotas:

~~~text
MAX_XML_BYTES = 256
MAX_ELEMENTS = 8
MAX_DEPTH = 3
MAX_COLLECTION_ITEMS = 4
~~~

Then use documents **just above** those thresholds to verify rejection and cleanup. If a library lacks direct node/depth quotas, enforce separate validator/worker budgets rather than assuming parser flags prevent all DoS.

### 16.9. Python Unit Tests for Explicit Mapper

Pytest example assuming **parse_order_xml** from section 9 is imported:

~~~python
import pytest

def test_valid_xml_maps_to_data_only_command():
    xml = b"""<?xml version="1.0"?>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    result = parse_order_xml(xml)
    assert result.item_code == "BOOK-42"
    assert result.quantity == 2
    assert not hasattr(result, "approved")
    assert not hasattr(result, "tenant_id")

def test_unknown_security_field_is_rejected():
    xml = b"""<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <approved>true</approved>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_duplicate_quantity_is_rejected():
    xml = b"""<createOrder xmlns="urn:example:orders:v1">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
  <quantity>3</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_small_dtd_is_rejected():
    xml = b"""<!DOCTYPE createOrder [
  <!ENTITY item "BOOK-42">
]>
<createOrder xmlns="urn:example:orders:v1">
  <itemCode>&item;</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)

def test_wrong_namespace_is_rejected():
    xml = b"""<createOrder xmlns="urn:wrong">
  <itemCode>BOOK-42</itemCode>
  <quantity>2</quantity>
</createOrder>"""

    with pytest.raises(ValueError):
        parse_order_xml(xml)
~~~

These are unit tests for the Python parser + mapper. They **do not yet prove** authorization, persistence, gateway/queue handling, or safe logging; integration tests against the actual pipeline are required.

### 16.10. Integration Tests with Side Effects

In an isolated environment:

~~~text
Test request / SOAP / import fixture
  -> real HTTP/XML parser
  -> actual mapper
  -> schema validation
  -> authorization middleware
  -> business service
  -> test database / audit sink
~~~

Observe:

- DB receives no order when input is rejected;
- Zero outbound messages/events emitted;
- Zero role/tenant/approval alterations;
- External resolver call count equals 0;
- Rejections emit schema-compliant audit events (if required by policy);
- Zero plaintext credentials/raw XML in logs;
- Worker/queue slots are released when parsers error.

A test asserting **HTTP 400** alone is insufficient if the mapper triggered side effects before detecting the error.

## 17. XML Object Mapping Security Testing Matrix

| ID | Category | Scenario | Expected Outcome |
| --- | --- | --- | --- |
| XM-01 | Baseline | Contract-valid XML | Parses DTO cleanly, no privileged fields |
| XM-02 | Encoding | Valid UTF-8 Unicode XML | Behaves per schema |
| XM-03 | Syntax | Malformed XML tags | Controlled rejection |
| XM-04 | Syntax | Missing root or multiple roots | Reject |
| XM-05 | Root | Wrong root local name | Reject |
| XM-06 | Namespace | Wrong root URI | Reject |
| XM-07 | Namespace | Different prefix, same URI | Handled properly via expanded name |
| XM-08 | Namespace | Wrong child URI | Reject |
| XM-09 | Attribute | Root has unknown attribute | Reject under strict contract |
| XM-10 | Attribute | Child has unknown attribute | Reject |
| XM-11 | Required | Missing `itemCode` | Reject |
| XM-12 | Required | Missing `quantity` | Reject |
| XM-13 | Empty | Empty `itemCode` | Reject |
| XM-14 | Whitespace | Whitespace-only `itemCode` | Reject |
| XM-15 | Numeric | Non-numeric `quantity` | Reject |
| XM-16 | Numeric | `quantity=0` | Reject |
| XM-17 | Numeric | `quantity` > 100 | Reject |
| XM-18 | Numeric | Out-of-policy Unicode digits in `quantity` | Reject if ASCII-only |
| XM-19 | Numeric | `quantity` with plus sign/whitespace | Reject if strict ASCII required |
| XM-20 | Duplicate | Two `quantity` elements | Reject |
| XM-21 | Duplicate | Two `itemCode` elements | Reject |
| XM-22 | Order | Reordered children | Reject if XSD sequence required |
| XM-23 | Unknown | Extra element `approved` | Reject, no mass assignment |
| XM-24 | Unknown | Extra attribute `role` | Reject |
| XM-25 | Polymorphism | Out-of-allowlist `xsi:type` | Reject |
| XM-26 | Polymorphism | Arbitrary class name in type hint | Does not load class |
| XM-27 | Nil | `xsi:nil` on required/non-nillable field | Reject |
| XM-28 | Mixed content | Nested element inside `itemCode` | Reject |
| XM-29 | Graph | Duplicate XML IDs | Reject if ID contract used |
| XM-30 | Graph | Unresolved references | Reject |
| XM-31 | Graph | Cyclic references exceeding budget | Reject, no OOM |
| XM-32 | DTD | Small internal DTD entity | Reject when DTD unneeded |
| XM-33 | DTD | External DTD | Reject, do not fetch |
| XM-34 | XXE | External general entity | No file/network reads |
| XM-35 | XXE | External parameter entity | No file/network reads |
| XM-36 | Entity | Small internal expansion fixture | Rejected by parser policy |
| XM-37 | XInclude | XInclude reference when unused | Do not resolve resource |
| XM-38 | Schema | Client `schemaLocation` hint | Do not auto-fetch schema URI |
| XM-39 | Schema | Trusted local XSD | Exact version used |
| XM-40 | Schema | Unknown `xs:any` extension | Rejected if strict |
| XM-41 | Config | Unsupported parser secure feature | Fail closed |
| XM-42 | Java | JAXB via safe `DOMSource` | Rejects DTD, binds known DTO |
| XM-43 | Java | JAXB `required=true` yet missing field | XSD/validation still rejects |
| XM-44 | Java | `XMLDecoder` with untrusted XML | No endpoint uses this API |
| XM-45 | Java | Non-allowlisted XStream type | Reject |
| XM-46 | Java | Broad Jackson XML default typing | Forbidden/subtype-bounded |
| XM-47 | Python | `defusedxml` forbids DTD/entities | Reject |
| XM-48 | Python | Manual DTO mapping | Rejects unknown/duplicates |
| XM-49 | Python | `setattr` from raw XML keys | Never used on domain entities |
| XM-50 | .NET | `XmlReader` `DtdProcessing.Prohibit` | Rejects DTD |
| XM-51 | .NET | `XmlSerializer` known DTO | Does not instantiate arbitrary types |
| XM-52 | .NET | Unknown `XmlSerializer` element | Strict schema/handler rejects |
| XM-53 | .NET | Out-of-set `DataContract` known type | Reject |
| XM-54 | Size | XML exceeds raw body bytes | Reject before parsing |
| XM-55 | Count | Node/element count exceeds quota | Reject |
| XM-56 | Depth | Deeply nested XML exceeds quota | Reject |
| XM-57 | Attribute | Excessive attributes | Reject |
| XM-58 | Collection | Excessive items | Reject |
| XM-59 | Time | Parse worker deadline expires | Task does not hang indefinitely |
| XM-60 | Memory | XML pushes past worker quota | Does not affect whole host |
| XM-61 | Concurrency | Many concurrent XML jobs | Bounded queue |
| XM-62 | Domain | XML contains different `tenantId` | Does not overwrite trusted tenant |
| XM-63 | Domain | XML contains `approved=true` | Client cannot grant approval |
| XM-64 | Authz | User lacks `order.create` permission | Deny, zero side effects |
| XM-65 | Authz | User references another tenant's resource | Deny |
| XM-66 | Setter | DTO constructor/setter performs IO | Zero side effects on deserialize |
| XM-67 | Second-order | XML string used in SQL | Parameterization |
| XM-68 | Second-order | XML string used in HTML | Output encoding |
| XM-69 | Second-order | XML URL used by downloader | SSRF policy |
| XM-70 | Second-order | XML path used for file writes | Path containment |
| XM-71 | Audit | Rejected XML has CRLF/PII | Reason code, no raw logging |
| XM-72 | Retry | Same request reprocessed | Proper idempotency policy |
| XM-73 | Transaction | Validation fails after partial mutation | Accurate rollback/audit state |
| XM-74 | Proxy | Gateway has different XML parser | Same policy tested |
| XM-75 | SOAP | SOAP framework parses body itself | XXE/DTD policy genuinely enforced |
| XM-76 | Queue | Stored XML re-parsed by worker | No weaker parser used |
| XM-77 | Archive | XML inside ZIP/OOXML | Both extraction and XML quotas enforced |
| XM-78 | Upgrade | New XML library/JDK/.NET version | Regression PASS |
| XM-79 | Privacy | Event log contains token/credential | No secrets written |
| XM-80 | Output | XML-derived text exported to CSV | Formula policy per consumer |

### 17.1. How to Interpret the Matrix

No single expected behavior fits every XML product:

- An API accepting only **createOrder** can reject all attributes/extensions.
- A standardized SOAP system may require different namespaces and header fields.
- An SVG/document XML reader may need mixed content per schema.
- A serializer supporting references may require bounded object graphs with ID checks.
- A legacy integration forced to use DTDs requires a dedicated security exception.

**Define the contract first, then write the oracle**—never alter the oracle simply because a default parser let unexpected XML slip through.

### 17.2. Test the Risk Category, Do Not Run Genuinely Harmful Payloads

For DTDs, use a tiny internal entity and assert rejection. For dynamic types, use **an out-of-allowlist subtype name** and assert it is never selected; classes/gadgets with side effects are unnecessary.

For resource quotas, lower thresholds in the test environment and exceed them slightly. For file/network resolvers, use fake resolvers/mocks asserting **0 requests** instead of querying real systems.

### 17.3. Regressions Must Run Against the Real Implementation

Passing a Python manual-mapping test does not prove a Java SOAP service or .NET serializer is safe. Test the exact:

- Parser factories and XML binding libraries;
- Runtime versions/providers;
- Schema resources;
- Framework middleware;
- Gateways and job workers;
- Collectors/logging;
- Deployment permissions and resource limits.

Never upgrade a JDK/XML library and assume security configurations retain identical semantics without regressions.

## 18. Real-World Scenarios and Defensive Decisions

### 18.1. SOAP Endpoint Converting XML to Java Objects

A SOAP gateway receives XML requests and binds the body into POJOs before invoking service methods.

**Risks to inspect:**

- Does the gateway enforce a DTD/external entity policy?
- Does the SOAP library create its own parser or use the application-configured parser?
- Does schema validation run prior to binding?
- Is identity in the SOAP header authenticated or merely client-filled data?
- Can a mapper invoke side-effecting service setters prior to authz?
- At which hop are request size and object-graph quotas applied?

**Defensive direction:** Harden the parser inside the actual SOAP framework, enforce closed schemas/DTOs, authenticate and authorize before business logic, bound resource usage, and run integration tests through a real test endpoint.

### 18.2. SAML Assertions or Metadata

SAML is XML-based and introduces distinct risks: XXE/resource exhaustion, XML signature wrapping, selecting the wrong signed node, improper issuer/audience validation, and replay.

**Safe XML object mapping does not automatically solve SAML signature security.** XML bound into a valid object can remain untrusted if the signature was verified on a different element than the one consumed by the application.

For SAML, use a maintained, properly configured protocol library. Never roll your own SAML handling by binding XML into a POJO and reading an **`authenticated=true`** flag.

### 18.3. XML Imports from Partners

Partner data over TLS or mutual TLS can still be malformed, out-of-schema, or carry extension fields processed unexpectedly.

**An authenticated partner** proves channel provenance, not that every XML field has authority to drive the system.

Include:

- Versioned partner schemas;
- Known DTO/subtype allowlists;
- DTD/external entity policies;
- Quotas and timeouts;
- Business/tenant authorization;
- Rejection reason codes;
- Schema drift tests when partners alter formats.

### 18.4. XML Stored in a Database or Message Queue

A service receives XML, checks a few fields, and stores raw XML. Next day, a background job uses a different mapper with **dynamic typing** or a DTD-permissive parser to re-deserialize it.

This is a **second-order deserialization risk**: data that passed an initial validation layer is reinterpreted at a new trust boundary.

Defenses:

- All consumers enforce equivalent parser policies;
- Never infer trust from "already in the database";
- Store typed validated data when feasible;
- Record schema/policy versions;
- Never let a migration job enable arbitrary XML object restoration;
- Re-test legacy data before switching mappers.

### 18.5. XML Used to Update System Configuration

An admin API accepts XML to alter configuration. If deserialized directly into configuration objects with setters tied to file paths, URLs, or runtime flags, input can introduce dangerous behavior changes.

Ensure:

- Expose the endpoint only to appropriate roles;
- Separate update DTOs and field allowlists;
- Never let users pick classes/types/plugins;
- Apply path/URL allowlists and per-field validation;
- Require dry-runs, approvals, or change reviews for risky configs;
- Never mutate live objects before validation;
- Audit change metadata without logging secrets.

### 18.6. XML Inside Office Documents

An importer opens DOCX/XLSX/PPTX files, extracts ZIP archives, reads multiple XML parts, and maps them into objects or previews.

The system must protect:

~~~text
Archive size/entry path checks
  -> XML parser DTD/entity policy
  -> object mapping type/graph quotas
  -> media/image/renderer sandbox
  -> authorized artifact publish
~~~

Never equate a valid XML file with a document permitted to hold macros, external links, or active content.

### 18.7. APIs with Plugin/Extension Types

If a product allows adding plugins and uses XML to describe plugin data, prevent input from selecting arbitrary classes on the classpath.

Safer design:

- Server-managed plugin registry;
- Discriminator is a finite enum/ID;
- Plugin types authorized per tenant/role;
- Each plugin has its own schema and quotas;
- Extension data cannot overwrite core fields;
- Never instantiate service objects solely because XML carries a class name;
- Plugin execution occurs after authorization, never during deserialization.

### 18.8. Flaws Caused by Default Values

XML omitting **quantity** can result in `int default=0` in certain binding classes; another code path treats `0` as "unlimited" or "skip quota." That is a validation semantics bug rather than classic injection, yet stems from letting input control unverified semantics.

Distinguish **missing**, **explicit 0**, **null**, and **valid ranges**; never let an object serializer's defaults become business policy.

## 19. Common Misconceptions

### "XML is just text so it's safer than binary deserialization"

Not necessarily. XML can feed an object mapper or XML interpreter with complex semantics. Human readability guarantees neither type, field, parser, nor side-effect safety.

### "As long as XML parses, we can call the business service"

No. Syntactic parsing proves neither schema, field values, authorization, nor resource ownership.

### "JAXB/XmlSerializer rejects unknown elements automatically in every config"

Never rely on general assumptions. Enforce strict schema/structural validation and test on the exact mapper/provider.

### "The `required=true` annotation guarantees no missing fields"

Do not treat annotations as full runtime validators. Use XSD/explicit presence checks and test missing/empty/duplicate cases.

### "Once DTDs are disabled, all deserialization vulnerabilities vanish"

No. Mass assignment, dynamic typing, unsafe converters, business authorization flaws, and resource exhaustion from huge XML can still persist.

### "Disabling network access prevents Billion Laughs"

No. Internal DTD entity expansion needs no network. When DTDs are unneeded, forbid DOCTYPE in the parser.

### "Regex blocking DOCTYPE is enough"

No. XML has syntax/encodings requiring parser handling. Forbid DTDs at the XML parser and fail closed if the feature is unsupported.

### "Permitting arbitrary `xsi:type` eases schema compatibility"

It can expose unwanted type surfaces and semantics in mappers supporting dynamic types. Restrict subtypes via allowlists; reject if the contract doesn't need them.

### "Using `DomainEntity` as an input DTO saves extra mapping"

This is a clear source of mass assignment: entities hold server-controlled fields like tenant, role, approval, or payment state. Use dedicated DTOs for create/update.

### "An object-mapping setter can query the DB to validate"

That creates side effects prior to completing schema/authorization checks. DTOs should remain data-only; business services perform I/O post-validation.

### "Using `Object` or interfaces everywhere is flexible and safe"

A mapper may have to choose runtime subtypes to build objects. Without tight type allowlists, the deserialization surface widens sharply. Use polymorphism only when genuinely required and test type permissions.

### "`XMLDecoder` is a convenient XML parser"

No. Java Beans `XMLDecoder` carries object-creation/method-invocation semantics unsuitable for untrusted business XML.

### "An XSD with `xs:any` automatically protects extension fields"

No. Extension openness is a schema decision requiring depth/count/type bounds and protection against overriding core fields.

### "Namespace prefixes must match the sample verbatim for XML to be safe"

No. Expanded names depend on namespace URI + local name; prefixes are aliases. Verify the exact namespace URI.

### "With two `quantity` elements, the mapper automatically picks the right one"

There is no universal behavior. Different validators and mappers may choose first/last or reject. Strict cardinality eliminates ambiguity.

### "Since `XmlSerializer` takes a fixed DTO, checking types/ranges is unnecessary"

Incorrect. A DTO only limits the field surface; it guarantees neither `quantity` 1–100, a valid `itemCode`, nor caller authorization.

### "Client-supplied XML Schemas make validation flexible"

A client-specified schema URL or import can open external access paths and contract confusion. Schemas must be server-owned or strictly allowlisted.

### "No XXE means XML cannot DoS"

No. Massive/node-heavy/deep XML can still cause memory/CPU exhaustion. Independent quotas are mandatory.

### "XML checked once can be safely re-parsed with another library"

No. Re-parsing raw bytes creates a new boundary; the second library may have different DTD/type/extension defaults.

### "Valid XML grants permission to edit tenant or `approved`"

No. XML is merely request data. Actor/tenant/approval are determined by authenticated context and business workflows.

### "Proper XML escaping makes downstream HTML/SQL/XPath safe automatically"

No. Each sink has distinct grammars and defenses: parameterization, output encoding, URL/path policies, fixed templates.

### "Testing a parser requires a real XML bomb in production"

No. For DTD-banning policies, a tiny internal entity fixture suffices to prove rejection. Resource tests use low quotas in isolated environments.

## 20. Pull Request Review Checklist

- [ ] Identified XML sources and trust levels: API, SOAP, partners, queues, uploads, archives.
- [ ] Enforced HTTP/file body byte limits before the parser.
- [ ] Used a safely configured XML parser/reader at the true entry point.
- [ ] When DTDs are unneeded, parser rejects DOCTYPE.
- [ ] External general/parameter entities are disabled when unneeded.
- [ ] External DTD/schema/stylesheet access is restricted.
- [ ] Never treated `no_network` or input byte limits as sufficient against Billion Laughs.
- [ ] Unsupported parser security features fail closed.
- [ ] Never used Java Beans `XMLDecoder` for untrusted XML.
- [ ] Never deserialized arbitrary class names/runtime type hints from clients.
- [ ] XStream/Jackson XML/DataContract known types are allowlisted per use case.
- [ ] Custom converters/constructors/setters produce zero side effects before validation.
- [ ] DTOs are separated from domain entities and hold only client-permitted fields.
- [ ] No server-only fields like role, tenant, owner, paid, or approved on input DTOs.
- [ ] Unknown elements and attributes are rejected when required by strict contracts.
- [ ] Root expanded name and namespace are verified.
- [ ] `xsi:type`/`xsi:nil` are handled per schema policy.
- [ ] Duplicate elements and cardinality are validated.
- [ ] Missing, empty, whitespace, null, and default semantics are tested.
- [ ] XSD schemas are server-managed/version-pinned, never fetched from client URIs.
- [ ] XSD include/import resolvers are restricted per policy.
- [ ] Never treated `@XmlElement(required=true)` as a substitute for strict XSD validation.
- [ ] Never used XML field names as arbitrary class/property names.
- [ ] Collections and object references have depth/count/size limits.
- [ ] Resource quotas cover bytes, nodes, depth, CPU, memory, time, and concurrency.
- [ ] Streaming parsers do not let downstream stages accumulate unbounded objects.
- [ ] Mapping causes no file/network/DB side effects before authorization.
- [ ] Business commands/entities are built via explicit field assignment.
- [ ] Actor and tenant come from trusted authentication/authorization contexts.
- [ ] Field-level authorization applies on update APIs.
- [ ] SQL/NoSQL/XPath/OS/HTML/template/URL/path sinks are protected individually.
- [ ] If storing raw XML, all downstream re-parsers enforce equivalent policies.
- [ ] Rejected XML is audited via reason codes without logging full payloads/secrets.
- [ ] SOAP/OXM framework parsers and dependency parsers are inventoried.
- [ ] Archive containers enforce extraction path/size limits prior to XML parsing.
- [ ] Unit tests cover root, namespace, missing, duplicate, unknown, and `xsi:type`.
- [ ] Tests verify small DTD fixtures are rejected and external resolvers receive zero calls.
- [ ] Tests cover known types and ensure out-of-allowlist subtypes never instantiate.
- [ ] Integration tests verify zero business side effects when input is rejected.
- [ ] Tests cover tenant isolation, authorization, and transaction/rollback.
- [ ] Limits/concurrency/backpressure and cleanup on parser errors are tested.
- [ ] Regressions continue to pass across JDK/.NET/Python/framework/XML library upgrades.
- [ ] Step 4 write/readback and specialized Step 6 QA are distinguished per workflow.

## 21. Self-Assessment Questions

**Question 1.** How do XML parsing and XML object mapping differ?

**Answer:** Parsing reads XML syntax into nodes/events, while object mapping binds parsed structures into classes/fields per configuration. Afterward, business mapping decides operations on entities.

**Question 2.** Why is a dedicated input DTO needed instead of a domain entity?

**Answer:** Domain entities often hold internal fields like `role`, `tenantId`, `approved`, or `paymentStatus`; binding directly can create mass assignment. Input DTOs include only client-selectable fields.

**Question 3.** If XML passes XSD validation, is that enough authority to create an order?

**Answer:** No. XSD checks shape/types, while authentication/authorization and business policies govern operation permissions.

**Question 4.** Why must DTD/XXE be blocked before object mapping?

**Answer:** The XML parser can resolve resources or expand entities before the mapper/validator reads fields. DTO validation arrives too late to stop that parser activity.

**Question 5.** Why does disabling external entities not necessarily stop internal Billion Laughs?

**Answer:** Internal entity expansion lives inside the document's DTD without loading external resources. When DTDs are unneeded, forbid DOCTYPE.

**Question 6.** Should clients be allowed to pass arbitrary Java class names in `xsi:type`?

**Answer:** No. Allow only contract-defined subtypes/aliases. If polymorphism is unneeded, reject type hints.

**Question 7.** Why is JAXB `@XmlElement(required=true)` insufficient for strict validation?

**Answer:** The annotation does not guarantee all missing/duplicate/unknown elements are rejected across every runtime. Use XSD or a verified structural validator.

**Question 8.** How does `XMLDecoder` crucially differ from JAXB?

**Answer:** Java Beans `XMLDecoder` carries object-operation/method-invocation semantics unsuitable for untrusted business XML. JAXB can bind data into contract-defined known DTOs, though still needing parser hardening and validation.

**Question 9.** Why should XML containing two `quantity` elements be rejected?

**Answer:** Mappers/validators may handle duplicates differently and introduce ambiguity. Cardinality policies must be explicit, typically `maxOccurs=1`.

**Question 10.** What happens if prefixes `a` and `b` share the same namespace URI under different prefix names?

**Answer:** They have the same expanded element name if local names match. Security policies should compare namespace URI + local name, not raw prefixes.

**Question 11.** What does `defusedxml` help with, and what does it not do?

**Answer:** It helps restrict DTD/entity/external references in XML parsers. It does not replace authorization, XSD/business validation, or resource limits for large XML.

**Question 12.** Does an `XmlSerializer` targeting a fixed DTO automatically reject unknown elements?

**Answer:** Never assume so. Enforce schema validation or strict handling mechanisms and test against the real runtime.

**Question 13.** Why are side-effecting setters dangerous in XML binding?

**Answer:** The mapper can invoke setters before the object passes validation/authorization, causing premature file/DB/network impacts. Input DTOs should be pure data.

**Question 14.** Does XML already parsed and stored in a DB become trusted XML?

**Answer:** Not automatically. If re-parsed by another worker/library, a new trust boundary emerges and parser/type policies must be reapplied.

**Question 15.** Can valid XML input containing a callback URL cause SSRF?

**Answer:** Yes, if a downstream downloader uses that URL without controls. XML binding is not an SSRF defense; URL/scheme/host/IP allowlists and access permissions are required.

**Question 16.** Why check resource quotas beyond byte limits?

**Answer:** Relatively small XML can still allocate many nodes/objects or trigger internal entity amplification if DTDs are enabled. Node/depth/CPU/memory/time quotas are needed.

**Question 17.** How can parser DTD policies be tested safely?

**Answer:** Use a tiny internal DTD entity fixture and assert rejection, without giant payloads or triggering OOM in production.

**Question 18.** Is a test seeing only HTTP 400 enough to prove zero side effects?

**Answer:** No. Inspect DB, messages, file writes, and audit state, since a mapper may have triggered side effects before returning the error.

**Question 19.** When should XSD be used versus explicit manual mapping?

**Answer:** For large/complex contracts, strict XSD helps enforce roots, namespaces, cardinality, and types. For very small grammars, tested explicit mapping and structural validators can suffice; both still need safe parsers and authorization.

**Question 20.** What is the general principle for avoiding XML deserialization injection?

**Answer:** Keep XML as data: safe parsers, DTOs/known types and schema allowlists, zero arbitrary class/method execution, resource bounds, validation and authorization before side effects, and contextual encoding/parameterization at every downstream sink.

## Conclusion

**XML object mapping is a data conversion step, not authority to control object graphs or business logic.** XML from untrusted sources can carry DTDs/entities, namespaces, type hints, duplicate elements, unknown fields, and logic-skewing values. Some libraries can restore objects or execute operations stronger than plain data mapping, giving API choices and configurations direct security consequences.

A trustworthy pipeline must **bound and parse XML using a safe parser, apply strict schema/structural validation, bind only into fixed input DTOs, restrict subtypes and resources, and validate business rules and authorization before triggering side effects**. Never feed raw XML into Java `XMLDecoder` or mechanisms restoring arbitrary runtime types; never let XML control tenants, roles, approvals, or privileged fields. Finally, inspect every post-mapping sink and test against the real frameworks, workers, and collectors. The goal is ensuring XML **supplies only contract-permitted data values**, with zero ability to pick classes, bypass privileges, or alter system behavior unintentionally.
