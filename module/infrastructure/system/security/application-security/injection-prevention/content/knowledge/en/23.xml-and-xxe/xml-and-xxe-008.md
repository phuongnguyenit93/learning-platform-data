# Schema Validation: Validating XML Structure Without Opening Paths to XXE

## 1. Overview and Objectives

**Schema validation** in XML is the process of comparing an XML document against a predefined **schema** to verify whether elements, attributes, namespaces, ordering, data types, and specific constraints conform to the **data contract**. An XML document is called *schema-valid* when it satisfies the rules of the schema used.

In application security, schema validation helps **constrain the shape of input data**: which fields may appear, which are required, how many times they may occur, and which types or ranges values must belong to. However:

> **Schema-valid does not mean XML is safe from XXE, does not prove data is trustworthy, and does not grant permission to perform an action.**

**XML External Entity (XXE)** vulnerabilities can occur if the XML parser or related processing components resolve external entities, reading local or network resources from untrusted content. Those actions can occur **before or during** tree construction and validation. Therefore, applying an XSD after an insecure parse **cannot retroactively undo side effects that have already happened**.

This lesson belongs to the **XML and XXE** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module covers injection flaws where untrusted data is interpreted as commands, queries, or executable syntax — SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection — emphasizing context-aware defense, parameterization, output encoding, and testing. For XML, the primary context is the **parser/validator and resource resolver**, alongside data contracts, authorization, and resource limits.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain what schema validation can and **cannot** do regarding XXE.
2. Distinguish **well-formed XML**, DTD validation, XSD validation, Relax NG, and business validation.
3. Identify trust boundaries: **XML bytes → parser → resolver → schema validator → domain object → business action**.
4. Design narrow XSDs with explicit namespaces, data types, occurrence bounds, and value constraints.
5. Prevent XML documents from choosing **schemas or external resources** outside server policy.
6. Configure parsers/validators safely by environment, illustrated with **Python/`lxml`, Java/JAXP, and .NET `XmlReader`**.
7. Test DTDs/external entities, schema imports/includes, parser limits, namespaces, duplicate data, and access control.
8. Create checklists for review, operations, and incident response when XXE/schema bypasses are found.

## 2. Well-Formed, Schema-Valid, Authorized: Three Distinct Layers

An XML document can be **syntactically valid** yet **violate the data contract**; it can also satisfy an XSD yet request an operation the actor is unauthorized to perform.

| Layer | Verification Question | Example | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Well-formed** | Is the XML syntactically valid with matching open/close tags, quotes, and nesting? | `<Order><Amount>10</Amount></Order>` | Does not know whether `Amount` is allowed. |
| **Schema-valid** | Do structure/types/constraints match the chosen XSD? | `Amount` must be a decimal greater than 0. | Does not know if the actor is allowed to create an order or which tenant. |
| **Authorized/domain-valid** | Are objects, relationships, and actions valid per business rules/permissions? | Account A may create orders only in tenant A. | Does not replace the requirement for the parser to block XXE beforehand. |
| **Resource-safe** | Can the parser/validator be abused to read files/networks or exhaust CPU/RAM? | Does not resolve DTDs/entities/schema URLs from input. | Does not replace schema or business permissions. |

Example of a syntactically valid document with an invalid data type:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>not-a-number</Amount>
  <Currency>VND</Currency>
</Order>
~~~

This document can be **well-formed**, yet an XSD requiring `Amount` to be a decimal will reject it.

Another example:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

This document may be XSD-valid, yet if the API receives it from an actor lacking order-creation rights, or `OrderId` collides with an order in another tenant, **the business/authorization layer must still reject it**.

### 2.1. Schema Validation Does Not Establish Source Integrity

XSD is not a digital signature; it does not verify the sender, validate TLS, or check who created the XML. A document **crafted by an untrusted sender** can still be **schema-valid**.

### 2.2. Validation Should Have No Business Side Effects

Complete **safe parse → validate schema → map to DTO → validate permissions/business rules** before writing to a database, publishing messages, or calling external services. Avoid updating state incrementally during parsing only to discover a schema error later.

## 3. XML Schema Types: DTD, XSD, and Relax NG

XML has several mechanisms for describing and validating structure.

| Mechanism | Characteristics | Security Considerations |
| --- | --- | --- |
| **DTD** | Element/attribute and entity declaration rules; can be declared inside or outside XML. | **DTD is directly tied to entity handling**; if unneeded, prohibit DOCTYPE/DTD. |
| **XSD (XML Schema Definition)** | XML-based schema language supporting namespaces, types, occurrences, facets, identity constraints. | Useful for constraining data; **does not automatically disable external entities** or external schema resolution. |
| **Relax NG** | Grammar-based XML structure description; supports XML or compact syntax. | Still requires configuring parsers/resolvers and resource limits; validators do not replace XXE defenses. |
| **Schematron** | Checks conditions/assertions over XML, often backed by XPath/XSLT in implementations. | May expose execution/resource capabilities depending on engine; requires isolation, rule management, and untrusted-source protections. |

This lesson focuses on **XSD** because it is widely used in XML/SOAP services and enterprise data integrations. The principles concerning resolvers, privileges, and untrusted data also apply to other validation mechanisms.

### 3.1. DTD Validation Differs from XXE Policy

A DTD can describe document formatting, yet can also carry **entity declarations**. Using an **external DTD** or enabling entity expansion depending on the parser can cause filesystem/network access. If the protocol does not mandate DTDs, the strongest option is usually **rejecting DOCTYPE**.

If a protocol genuinely requires supporting DTDs, design a dedicated threat model and implementation: **only packaged and approved DTDs, allowlist resolvers, no untrusted resource fetches, and bounded parsers**. Never enable DTDs for all documents merely "to make schema validation work".

## 4. Secure Processing Flow: The Parser Comes Before the Validator

In many libraries, XML must be parsed into a structure or event stream **before the schema validator can verify its content**.

~~~mermaid
flowchart TD
    A["XML bytes from HTTP / file / queue"] --> B["Limit request bytes"]
    B --> C["XML parser with DTD/external resolution disabled"]
    C --> D{"DOCTYPE present, parse error, or quota exceeded?"}
    D -->|"Yes"| R["Reject, record error safely"]
    D -->|"No"| E["Schema validator using server-approved XSD"]
    E --> F{"Valid structure and datatypes?"}
    F -->|"No"| R
    F -->|"Yes"| G["Map to typed domain DTO"]
    G --> H["Business validation + actor/tenant authorization"]
    H --> I{"Authorized and business-valid?"}
    I -->|"No"| R
    I -->|"Yes"| J["Execute controlled operation"]
~~~

**Critical point:** If the parser already accessed a file or called a URL in step C, the validator in step E **cannot undo side effects that occurred**. Therefore, secure configuration must start **before parsing untrusted input**.

### 4.1. Trust Boundaries to Inspect

- **Network → XML bytes:** cap size, authenticate source, and enforce content type per contract.
- **XML bytes → parser:** disallow documents from enabling DTDs/external entities or requesting external resources.
- **Parser → schema:** choose only deployed, controlled schemas; never trust URLs from XML.
- **Schema → domain model:** map only exact elements/namespaces/types; never instantiate arbitrary objects.
- **Domain model → action:** enforce actor permissions, tenant scope, counts, and business invariants.
- **Errors/logs → users:** never leak file contents, network endpoints, stack traces, or sensitive data via errors.

## 5. XXE: Why Is Schema Validation Insufficient?

An XML document can declare a **DTD** and external entity. Academically safe illustrative example using a **dummy path in a lab environment**:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE Order [
  <!ENTITY labText SYSTEM "file:///tmp/xxe-lab.txt">
]>
<Order xmlns="urn:example:orders:v1">
  <OrderId>&labText;</OrderId>
  <Amount>10.00</Amount>
  <Currency>VND</Currency>
</Order>
~~~

If a parser is configured to **resolve external entities**, it may attempt to read `/tmp/xxe-lab.txt` while parsing. This file illustrates only the file-read boundary and **does not need to exist or be read during exercises**. Defensive code must reject XML containing DOCTYPE/external entities before they can be processed.

Potential XXE impacts include:

- **Local file disclosure** if the parser has file read permissions and an output channel exists.
- **Server-side requests** to network resources when supported by the resolver and permitted by the network.
- **Resource exhaustion** via entity expansion or complex processing structures.
- Other variants depending on library, protocol, parser, resolver, outbound network policy, and how the app uses results.

Not every payload or parser exhibits all of these behaviors; risk analysis must inspect **actual configuration and version**.

### 5.1. Why Can XSD Reject Output Yet Still Be Too Late?

Suppose the entity above expands into a string failing the `OrderId` pattern. XSD will reject the document. Yet if the file read occurred during parsing, an "XSD invalid" outcome **does not prove zero security impact**.

### 5.2. Can You Just Block the Keyword `ENTITY` with Regex?

No. XML has its own grammar, internal/external DTD subsets, entity references, encodings, namespaces, and parser behaviors. Regex matching a few tokens cannot replace **parser configuration** or true XML parsing.

**Priority defenses:** disallow DOCTYPE/DTD when unneeded; disable external entities and external resource resolution; use server-controlled XSDs; enforce limits and isolation.

## 6. XSD for a Small XML Contract with Explicit Namespaces

Suppose an API accepts order details. The contract requires:

- Root element is `Order` in namespace `urn:example:orders:v1`.
- `OrderId` is required, uppercase letters, digits, and hyphens only, max 40 characters.
- `Amount` is a decimal greater than 0 and at most 1,000,000, with up to two fractional digits.
- `Currency` is strictly `VND` or `USD`.
- Fixed element order: `OrderId`, `Amount`, `Currency`.
- No arbitrary elements or attributes outside the schema.

### 6.1. Valid XML Under the Contract

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

### 6.2. Illustrative XSD

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1"
    xmlns:ord="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="AmountType">
    <xs:restriction base="xs:decimal">
      <xs:minExclusive value="0"/>
      <xs:maxInclusive value="1000000"/>
      <xs:fractionDigits value="2"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="VND"/>
      <xs:enumeration value="USD"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="Order">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="OrderId" type="ord:OrderIdType"/>
        <xs:element name="Amount" type="ord:AmountType"/>
        <xs:element name="Currency" type="ord:CurrencyType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

**How this XSD constrains data:**

- `xs:sequence` enforces exact element ordering.
- Elements without explicit `minOccurs/maxOccurs` default to **required, occurring exactly once** in XSD.
- `xs:decimal` with facets checks range and precision within XSD's **decimal lexical/value space**.
- `xs:enumeration` rejects undefined currencies.
- `targetNamespace`/`elementFormDefault` enforce the proper namespace on elements.
- Absence of `xs:any` or `xs:anyAttribute` prevents arbitrary extra elements/attributes at these positions.

**Note:** This example is scoped to the lesson, not a complete production payment schema. Real currencies have distinct minor-unit rules, rounding, business limits, and fraud controls not solved by `fractionDigits` alone.

### 6.3. Why Use Decimal Instead of Float for Money?

Binary floating-point types can introduce representation and comparison inaccuracies. When handling currency, map validated XSD values to **exact decimals or integer minor units** per currency policy, never converting automatically to floating-point for payments.

## 7. What XSD Can and Cannot Validate

| Requirement | Can XSD Enforce? | Practical Limitation |
| --- | --- | --- |
| Root element and namespace | Yes | Must validate against server-side schema with matching namespace/version. |
| Element count and order | Yes, via occurrence/`xs:sequence`/`choice` | Broad schemas or wildcards can weaken the contract. |
| Data types | Yes: string, decimal, integer, date, boolean... | Mapping to host language types requires care for precision/timezones. |
| Length/pattern/enum/range | Yes, via facets | XSD regex differs from some language regexes; watch resource cost. |
| Uniqueness/key/keyref within schema scope | Yes (`xs:unique`/`xs:key`/`xs:keyref`) | Does not replace DB unique constraints or tenant authorization. |
| Complex business validity rules | Partially, depending on XSD version/engine | Requires dedicated business validation. |
| User permission to create/edit order | No | Server authorization. |
| DTD/external entities not resolved | **No** | Configure parser/resolver before and during validation. |
| Not loading XSD from user URL | **Not automatically** | Select local/pinned schema; block remote imports/includes. |
| Immunity to DoS/XML bombs | **No** | Bound bytes, depth, nodes/attributes, CPU/RAM/time. |
| Digital signature/source integrity | No | Signatures/TLS/authentication per protocol. |
| Safe HTML/SQL output | No | Contextual encoding/binding at downstream sinks. |

### 7.1. XSD Validity Does Not Prove "Clean Input"

XML might allow a notes field containing `<script>` as text. If XSD permits `xs:string`, that value is valid. If the application later inserts it into `innerHTML`, **XSS** can still occur. XSD constrains XML structure; it **does not automatically encode for HTML, SQL, shells, or template engines**.

## 8. The Server Must Choose the Schema, Not Hints in the XML

An XML document may contain namespace/schema location hints:

~~~xml
<Order
  xmlns="urn:example:orders:v1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:schemaLocation="
    urn:example:orders:v1 https://schemas.example.test/order-v1.xsd">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

`xsi:schemaLocation` is a **schema location hint**, not permission for the client to specify an arbitrary URL that the server must fetch. Depending on the library/validator, enabling automatic schema discovery or location-hint processing lets untrusted documents trigger external schema loads.

**Secure design:**

1. The server maps **API endpoint/version → schema ID** via trusted configuration.
2. Schemas are deployed as **local artifacts** or an approved catalog with version/hash management.
3. The validator never fetches schemas from `xsi:schemaLocation`, `xsi:noNamespaceSchemaLocation`, or request-provided URLs.
4. External schema imports/includes are also rejected or resolved via an **allowlisted catalog without arbitrary networking**.
5. Input XML still requires DTD/entity restrictions and resource limits.

### 8.1. Avoid Letting Users Upload XSDs to Self-Validate

If an endpoint lets callers supply both XML and an XSD for arbitrary backend validation, the XSD becomes **untrusted input controlling grammar, resolvers, and resource cost**. That is not a typical data API pattern.

If a product genuinely offers an "arbitrary XML/XSD validator" service for users, treat schemas as untrusted too: run in a low-privilege sandbox/worker, restrict imports/includes/network/files, enforce quotas, classify errors, and never treat validation success as proof that data is safe for other business operations.

### 8.2. External Includes/Imports in Schemas

An XSD can reference other schemas via `xs:include`, `xs:import`, or equivalent directives. Even if the **root schema is local**, if the resolver can reach the Internet or uncontrolled filesystems, the dependency chain can still read outside policy.

For schemas managed in source code, a practical approach is **packaging all dependencies and configuring a catalog/allowlist** keyed by versioned identifiers. If schema dependencies are unneeded, **reject external resolution completely**.

## 9. Namespaces: Verify by URI Rather Than Guessing by Prefix

XML namespaces distinguish identically named elements across different systems.

These two documents express the exact same expanded name:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-2026-001</OrderId>
  <Amount>125.50</Amount>
  <Currency>VND</Currency>
</Order>
~~~

~~~xml
<o:Order xmlns:o="urn:example:orders:v1">
  <o:OrderId>ORD-2026-001</o:OrderId>
  <o:Amount>125.50</o:Amount>
  <o:Currency>VND</o:Currency>
</o:Order>
~~~

Prefix `o` is only a local alias. Correct verification must check **namespace URI + local name**, without requiring identical literal prefixes.

### 9.1. Avoid Comparing Only `localName`

If code checks "element with local name `Order`" while ignoring the namespace, an element from another namespace can be misinterpreted. In many cases, an XSD with the right target namespace will reject that document. When mapping XML to a DTO, **continue respecting the validated namespace and order**.

### 9.2. A Namespace URI Is Not a URL to Auto-Fetch

A namespace URI may look like an HTTP URL, yet it is typically a **logical identifier**, not an instruction for the parser to fetch that page. Never write code that "downloads the namespace URI to verify validity" unless required by a protocol; doing so introduces an unnecessary server-side resource boundary.

## 10. Designing Narrow, Fail-Closed Schemas

Certain XSD features introduce flexibility that can weaken validation if left unrestricted.

### 10.1. Avoid Overly Broad Wildcards

~~~xml
<!-- Far broader than a fixed-element contract. -->
<xs:any minOccurs="0" maxOccurs="unbounded"
        processContents="skip"/>
~~~

`xs:any` permits extensible elements; `processContents="skip"` skips schema validation on wildcard element content, while `lax` accepts content when no matching schema exists. While useful for carefully designed extension points, they **should not be used by default** on sensitive APIs.

If extensions are needed:

- Define a specific namespace or element scope for extensions.
- Limit size and count.
- Process only explicitly permitted extensions in code.
- Never treat XSD skipping extensions as justification for the backend executing them.

### 10.2. `minOccurs`/`maxOccurs` Must Match Business Logic

An `Amount` field should appear exactly once. If `maxOccurs="unbounded"` is left open unintentionally, callers can submit multiple elements and different layers may pick "first" vs. "last", creating **parser differentials or business-logic ambiguity**.

XSDs should be exact: no ambiguous choices, required fields appearing once, and lists having **finite bounds** matching the business use case.

### 10.3. `xs:anyType` and Attribute Wildcards

`xs:anyType` or `xs:anyAttribute` can accept extensible data, yet if the backend subsequently interprets extra fields as configs, queries, commands, templates, or class names, **the schema no longer enforces a narrow contract**. Use them only where genuinely needed and enforce an allowlist afterward.

### 10.4. Patterns Do Not Replace Types and Quotas

XSD `xs:pattern` constrains lexical values using XML Schema's pattern language. Do not assume it behaves identically to JavaScript/PCRE regex. Complex regexes can cause performance issues depending on implementation; limit input sizes and review patterns rather than relying on a "tight enough regex" for everything.

### 10.5. Schema Versioning

For long-lived integration systems, specify:

- Which version is supported at each endpoint.
- Which schema artifact is the source of truth, with explicit hash/version.
- How legacy-version data is migrated/validated.
- Whether unknown elements/attributes are rejected.
- How new schema rollouts affect parsers, resolvers, authorization, and domain DTOs.

**Fail closed:** if an approved schema version cannot be determined, reject rather than fetching an XSD from a sender-supplied URL or letting `anyType` pass.

## 11. Mapping XML to Domain Objects: Validation Is Not the Finish Line

An XML document can conform to an XSD, yet when mapping to objects the application still needs to:

1. Select elements and attributes by exact **expanded QName**.
2. Convert types without losing precision.
3. Validate values against external state (foreign keys, account ownership).
4. Ensure resources belong to the current tenant/actor.
5. Handle transactions/idempotency properly.
6. Never feed raw XML text into other interpreters such as SQL, HTML, shells, or XPath.

### 11.1. `Amount` Example

`<Amount>125.50</Amount>` satisfies XSD `xs:decimal`. In Python, map it to `Decimal("125.50")` and enforce currency rules rather than automatically using `float` when precision matters.

### 11.2. `OrderId` Example

`OrderId` matching pattern `[A-Z0-9-]+` means only that the string satisfies the lexical contract. It **does not guarantee** the ID does not already exist, does not belong to another tenant, or that the actor has permission to view/modify that order. Permissions must be verified using authenticated context and scoped queries.

### 11.3. XML Schema `keyref` Does Not Replace Database Constraints

XSD `xs:key` and `xs:keyref` can verify certain identity constraints within an XML document's scope. However, they do not check system-wide state, race conditions, or permissions; database constraints and business transactions remain necessary.

## 12. Reject DOCTYPE Before Trusting Parse Results

If the protocol does not support DTDs, the policy must be **disallow DOCTYPE**, not merely "do not expand certain external entities".

### 12.1. Why Not Inspect Only the Post-Parse XML Tree?

After parsing, the tree may not preserve everything the parser processed; if external access already occurred, post-checks are too late. Configure the parser **before receiving XML bytes** to forbid external access or DOCTYPE at the exact API, and optionally add a post-parse check **as defense in depth**.

### 12.2. "No Network" Is Insufficient If a File Resolver Remains

A flag like `no_network=True` in one library may block network access while **not automatically blocking all `file:` URIs or relative local paths**. If the application has no reason to read external resources, attach a **resolver that denies all external resolution**, alongside disabling DTDs/entities.

### 12.3. Do Not Blindly Ban XML Comments or Standard Entities

XML includes predefined character entity references like `&amp;`, `&lt;`, and `&quot;`. These are normal XML syntax, not external entities. A secure parser handles them properly **without permitting DTDs or external entity resolution**.

Do not use string replacement or ban all `&` characters; follow XML grammar and parser policy.

## 13. Python/`lxml`: Parse Safely, Then Validate a Fixed XSD

**`lxml`** wraps libxml2/libxslt and provides parsers, XSD validators, and resolvers. These features are useful yet must be explicitly configured before reading untrusted XML. The example below illustrates an endpoint accepting **small, DTD-free XML documents with zero external references**, validated against a **fixed local XSD**.

### 13.1. Define the Policy Before Writing Code

- XML input does not exceed a specific byte cap, e.g., **64 KiB** (an illustrative number that must fit business needs).
- Zero DOCTYPE/DTD, zero external entity expansion, and zero resource fetches via network/file resolvers.
- Do not enable limit-bypassing options like `huge_tree=True` or silent error-repair mode `recover=True`.
- The XSD is a deployed artifact; **never accept a schema URL/path from the client**.
- In this example, the XSD **must not contain `import`/`include`/`redefine`**; if a real project has schema dependencies, replace with a reviewed catalog allowlist.
- After schema validation, map only defined fields and check authorization.

### 13.2. Implementation Example

The illustrative code uses `/srv/app/schemas/order-v1.xsd` managed by deployment, containing the XSD from Section 6. The path is an example of a **trusted local artifact**, not a request-supplied path.

~~~python
from pathlib import Path
from decimal import Decimal, InvalidOperation
from lxml import etree

MAX_XML_BYTES = 64 * 1024
MAX_XSD_BYTES = 128 * 1024

SCHEMA_FILE = Path("/srv/app/schemas/order-v1.xsd")
XML_NS = "urn:example:orders:v1"
XSD_NS = "http://www.w3.org/2001/XMLSchema"

class DenyExternal(etree.Resolver):
    def resolve(self, url, pubid, context):
        # Fail closed: prevent the parser from loading files or URLs
        # when asked to resolve an external reference.
        raise ValueError("External XML resource is not allowed")

def restricted_parser():
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    parser.resolvers.add(DenyExternal())
    return parser

def compile_trusted_schema():
    schema_bytes = SCHEMA_FILE.read_bytes()
    if not (0 < len(schema_bytes) <= MAX_XSD_BYTES):
        raise ValueError("Invalid schema artifact size")

    root = etree.fromstring(schema_bytes, parser=restricted_parser())
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD not allowed in schema artifact")

    # This example intentionally uses a standalone schema.
    external_schema_nodes = root.xpath(
        ".//xs:include | .//xs:import | .//xs:redefine",
        namespaces={"xs": XSD_NS},
    )
    if external_schema_nodes:
        raise ValueError("Schema dependencies are not allowed")

    # If schema is invalid, fail at startup.
    return etree.XMLSchema(root)

TRUSTED_SCHEMA = compile_trusted_schema()

def parse_order(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise TypeError("Expected XML bytes")
    if not (0 < len(xml_bytes) <= MAX_XML_BYTES):
        raise ValueError("XML request size out of range")

    root = etree.fromstring(xml_bytes, parser=restricted_parser())

    # Supplementary defense. The parser already restricted resolvers pre-parse;
    # post-parse DOCTYPE checking does not replace that configuration.
    if root.getroottree().docinfo.doctype:
        raise ValueError("DOCTYPE is forbidden")

    if not TRUSTED_SCHEMA.validate(root):
        raise ValueError("XML does not match the approved schema")

    # XSD already enforced namespace and element ordering.
    ns = "{" + XML_NS + "}"
    if root.tag != ns + "Order":
        raise ValueError("Unexpected root")

    order_id = root.findtext(ns + "OrderId")
    amount_text = root.findtext(ns + "Amount")
    currency = root.findtext(ns + "Currency")

    if not isinstance(order_id, str) or amount_text is None:
        raise ValueError("Missing validated values")

    try:
        amount = Decimal(amount_text)
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc

    return {
        "order_id": order_id,
        "amount": amount,
        "currency": currency,
    }
~~~

### 13.3. Strengths of the Example

1. **Input cannot pick the XSD:** the schema path is hardcoded/configured by the application.
2. **Schema compiled at startup:** avoids recompiling per request and never uses client-sent URLs.
3. **Deny-all resolver:** if the parser attempts to resolve any external resource, the action is rejected.
4. **No DTD required:** `load_dtd=False` and `resolve_entities=False` reduce entity surface; DOCTYPE checking rejects out-of-protocol inputs.
5. **No relaxed limits:** `huge_tree=False` and the request-byte cap mitigate resource abuse cases.
6. **No ambiguous recovery:** `recover=False` refuses malformed XML instead of silently constructing an unexpected tree.
7. **Namespace-aware:** extracts fields strictly from `urn:example:orders:v1`.
8. **Decimal mapping:** avoids converting monetary values to binary floating-point.

### 13.4. Limitations Still Requiring Production Handling

- APIs accepting request bodies must enforce **byte caps at the HTTP layer**, not only after loading the entire request into RAM.
- Custom resolvers, parser limits, and XXE controls must be verified on the **exact `lxml`/libxml2 version**.
- Do not treat `no_network=True` as deny-all for files; the example adds a resolver denying all external resolution.
- If a project's schema uses valid imports/includes, design a **concrete catalog resolver**, rather than removing the check and enabling unrestricted file/network access.
- Verify thread/concurrency behavior of a shared `TRUSTED_SCHEMA.validate` against actual library documentation/version.
- A 64 KiB cap does not guarantee low CPU/memory for every XML syntax; **worker timeouts, depth/node/attribute limits, and process isolation** may be needed.
- Parser/validator exceptions can leak paths, schema snippets, or system identifiers; **never return raw error logs to clients**.
- `parse_order` only builds a DTO; it does not perform DB writes, authorization, or idempotency checks.

### 13.5. Why Avoid Running XPath on Input Before Validation?

An anti-pattern:

~~~python
# DO NOT: parse input with an unevaluated default parser,
# then run XPath before applying schema/security checks.
root = etree.fromstring(request_body)
order_id = root.xpath("//OrderId/text()")
~~~

Beyond potentially unsafe parser settings, an XPath using `//OrderId` ignores namespaces, scope, and contract structure. If XPath expressions concatenate user input, separate **XPath injection** risks also apply.

A better approach is parsing safely, validating the server-side schema, and selecting elements using **fixed QNames/namespaces** rather than letting clients pick arbitrary XPath queries.

## 14. Java/JAXP: Secure Parser and `SchemaFactory` Must Both Be Configured

In Java, **JAXP** exposes multiple XML APIs: `DocumentBuilderFactory`, `SAXParserFactory`, `SchemaFactory`, `TransformerFactory`, `XMLInputFactory`, and others. Protective settings must be applied to **the exact factory/parser in use**, never assuming one factory protects every XML flow system-wide.

### 14.1. Example DOM Parser with XSD and Prohibited DOCTYPE

~~~java
import java.io.ByteArrayInputStream;
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class ApprovedXmlParser {
    private static final int MAX_XML_BYTES = 65536;

    public static Document parseOrder(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes == null || xmlBytes.length == 0 ||
                xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        SchemaFactory schemaFactory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI
        );

        schemaFactory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        schemaFactory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        // Server-deployed XSD file only, never a URL from input.
        Schema schema = schemaFactory.newSchema(
            new File("/srv/app/schemas/order-v1.xsd")
        );

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setSchema(schema);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        // This feature depends on the XML parser implementation.
        // If unsupported, initialization must fail closed.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException ex)
                    throws SAXException {
                throw ex;
            }

            @Override
            public void fatalError(SAXParseException ex)
                    throws SAXException {
                throw ex;
            }
        });

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
~~~

**Meaning and conditions:**

- `disallow-doctype-decl` aims to reject DOCTYPE at the parser. This is an **implementation-dependent feature URI**; if unsupported, never silently ignore and continue parsing.
- `setExpandEntityReferences(false)` **alone is insufficient** against XXE. DTDs/external access must genuinely be prohibited.
- `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` are set to empty strings to block external resource protocols via applicable JAXP mechanisms.
- `SchemaFactory` must also lock down **external DTD/schema access**; locking only the parser while letting the validator fetch imports/includes leaves another resource resolution path open.
- `FEATURE_SECURE_PROCESSING` is a **supporting processing-limit layer**, not a substitute for prohibiting DTDs/external access.
- `setNamespaceAware(true)` is required for proper XML Schema namespace validation.
- `builder.setErrorHandler(...)` throws exceptions on validation errors instead of quietly logging and continuing.
- A `Schema` built from a **trusted file** still needs its XSD dependencies pinned/controlled. If the application needs no includes, verify the artifact at build time.
- `/srv/app/...` is an example deployment path; on Windows/other containers use trusted config.

### 14.2. Never Swallow Parser Feature Errors

An anti-pattern:

~~~java
// DO NOT: if the parser does not support a protective feature,
// code continues with a potentially insecure configuration.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Continue
}
~~~

If the DTD-prevention feature is mandated by policy, **configuration failure must prevent the parser from being used**. Never claim "XXE disabled" when the API rejected the configuration.

### 14.3. Other JAXP APIs Require Corresponding Policies

| Java API | Use Case | Configuration Points |
| --- | --- | --- |
| `DocumentBuilderFactory` | DOM tree | DTD, external entities, schema, XInclude, and secure processing. |
| `SAXParserFactory` | SAX events | DTD/entities and external features on actual parser/`XMLReader`. |
| `XMLInputFactory` | StAX | `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and resolver per implementation. |
| `SchemaFactory` / `Validator` | XSD validation | Block external DTD/schema, resolvers, and schema dependencies. |
| `TransformerFactory` | XSLT/transform | Block external stylesheet/DTD, document loading, and URI resolver per use case. |
| `XPathFactory` / expression API | XPath queries | Variable binding, fixed expressions/allowlists, and safely parsed source data. |

**Never copy a few feature URIs across all factories without checking the API contract.** Proper configuration depends on JDK/JAXP provider and version. Test outcomes using **deny-all resolvers, fixtures, and observation of external resource access**.

## 15. .NET `XmlReader`: DTD Prohibition and Trusted Schema Sets

In .NET, `XmlReaderSettings` can configure parsing, schema validation, and document limits. Prefer creating an `XmlReader` with explicit settings over relying on defaults of other APIs.

### 15.1. C# Example with a Fixed Local Schema

~~~csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Schema;

public static class OrderXml
{
    public static void Validate(string xmlText)
    {
        if (xmlText == null || xmlText.Length > 65536)
            throw new ArgumentException("XML size out of range");

        // Server-deployed XSD; never accept URLs from the XML request.
        var schemas = new XmlSchemaSet
        {
            XmlResolver = null
        };
        schemas.Add(
            "urn:example:orders:v1",
            "/srv/app/schemas/order-v1.xsd"
        );
        schemas.Compile();

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            ValidationType = ValidationType.Schema,
            Schemas = schemas,
            MaxCharactersInDocument = 65536,
            MaxCharactersFromEntities = 0,
            ValidationFlags =
                XmlSchemaValidationFlags.ProcessIdentityConstraints
        };

        settings.ValidationEventHandler += (_, e) =>
        {
            throw e.Exception ??
                new XmlSchemaValidationException(e.Message);
        };

        using var input = new StringReader(xmlText);
        using var reader = XmlReader.Create(input, settings);

        // Read the entire stream so every element is validated.
        while (reader.Read()) { }
    }
}
~~~

This is an instructional example. In production systems, **limit bytes at the HTTP/request layer before allocating strings**, compile/cache schemas at application startup, handle XML exceptions with safe logging, and verify behavior on the **exact .NET runtime/version**.

### 15.2. Why Are Both `XmlResolver` and `DtdProcessing` Needed?

- `DtdProcessing.Prohibit` defines the **no-DTD** policy.
- `XmlResolver = null` restricts external resource resolution along corresponding paths.
- `MaxCharactersInDocument` and `MaxCharactersFromEntities` assist with resource limits.
- `ValidationType.Schema` enforces validation against the server-supplied schema.
- `XmlSchemaSet.XmlResolver = null` restricts dependency resolution while compiling XSDs.

Never simply set `ValidationType.Schema` and leave DTD/resolver defaults untouched.

### 15.3. Do Not Trust `xsi:schemaLocation` by Default

If the server should choose the schema, do not enable modes that **process schema location hints** from XML requests. For specialized workflows where `schemaLocation` is genuinely needed, define a trusted mapping/catalog mechanism rather than automatically fetching arbitrary submitted URLs.

### 15.4. Validation Failures Must Fail Closed

`ValidationEventHandler` must not simply log and let the request proceed. If the contract requires valid XML, exceptions/validation decisions must **block business actions**. Never return raw stack traces or schema file paths to clients.

## 16. Schema Resource Resolution: Where Independent Policy Is Required

A system might lock down external entities in the XML document yet allow the validator to **load external XSDs** triggered by an attribute or schema dependency.

### 16.1. Access Paths to Enumerate

- `DOCTYPE SYSTEM/PUBLIC` and external DTDs.
- External general/parameter entities if processed by the parser.
- `xsi:schemaLocation` and `xsi:noNamespaceSchemaLocation` if enabled.
- `xs:include` / `xs:import` / `xs:redefine` from schemas.
- XML catalog/URI resolvers and fallback behavior.
- XInclude, XSLT `document()`/include/import, and processors enabled post-parse.
- File/network references from specialized libraries or transformation pipelines.

Not every item above is **XXE in the narrow sense**, yet all can create **resource boundaries** that must be identified and controlled.

### 16.2. Use a Catalog When Dependencies Are Needed

If an XSD spans multiple valid files:

~~~text
orders-v1.xsd
  ├── common-types-v1.xsd
  └── currency-codes-v1.xsd
~~~

you can implement a **catalog/pinned resource resolver** mapping approved identifiers to **local files inside the release package**. You must:

1. Map **exact** permitted identifiers.
2. Never fall back to arbitrary networking or filesystems.
3. Reject absolute paths, `../`, or symlinks outside policy directories.
4. Package/verify artifact hashes or signatures if required by process.
5. Fail closed when dependencies are missing or schemas mismatch.

**Do not open the entire filesystem just because an XSD contains an include.** Using a catalog reduces risk while retaining legitimate schema reuse.

### 16.3. A URL in an XSD Does Not Authorize API Access

Namespace URIs or schema locations may look like the organization's own domain, yet **URL appearance does not prove authorization**. Consume only resources approved by deployment/policy; never extract URLs from client documents and auto-fetch over the backend network.

## 17. XML Bombs and Resource Exhaustion Despite Valid Schemas

Schema validation primarily checks **structural contracts**, not full resource governance.

### 17.1. Entity Expansion

If DTD/entity expansion is enabled, nested or repeated declarations can bloat post-parse content. A tiny XML document in bytes can consume massive CPU/RAM. **Prohibiting DTDs when unneeded** is the primary defense; parser limits are an additional layer.

### 17.2. DTD-Free XML Can Still Cause Pressure

Other abuse patterns:

- Overly deep nesting.
- Huge counts of elements, attributes, or namespace declarations.
- Extremely large text nodes/attribute values.
- Schema-valid lists exceeding business bounds.
- XSDs containing expensive expressions/patterns or identity checks.
- Concurrent schema dependencies/validations spiking CPU/RAM.
- Slow-drip client XML streams lacking timeouts or size limits.

### 17.3. Necessary Limits

| Layer | Suggested Limit | Why? |
| --- | --- | --- |
| HTTP gateway | Body size, content type, request timeout | Blocks oversized input immediately upfront. |
| XML parser | DTD disabled, no external resolver, depth/node/attribute constraints per API | Avoids resource loading and abusive structures. |
| Validator | Fixed schema, restricted dependencies and compile cost | Prevents clients from controlling grammar/URLs. |
| Domain model | Max records, max strings/numbers, field counts | Prevents a single request from spawning excessive work. |
| Worker/process | CPU, memory, wall-clock, concurrency limits | Mitigates DoS when libraries handle edge cases. |
| Downstream | DB transactions, rate limits, quotas | Prevents unintended side effects. |

Exact numbers depend on workload/SLA and engine. **Never assume 64 KiB suffices for all XML or that an external timeout can cancel every synchronous in-process parser.** For complex adversarial inputs, consider separate killable worker processes.

## 18. XInclude, XSLT, and XPath Are Subsequent Parsers/Sinks

Even after XML has been safely parsed and XSD-validated, the application may perform **more powerful downstream processing**.

### 18.1. XInclude

XInclude allows an XML document to direct inclusion of other resources in certain processors. A basic DOM parser does not necessarily run XInclude automatically; however, if code calls an XInclude processor after validation, **resource loading can occur at that step**.

Safe approach: **do not enable XInclude processing if unneeded by business logic**; if needed, use a narrow catalog/resolver and separate quotas. Never claim "XSD valid means include is safe".

### 18.2. XSLT Transformation

XSLT can support stylesheet includes/imports, external document access, or extension functions depending on processor/config. If stylesheets or XML sources are user-controlled, treat the **XSLT engine as a privileged interpreter**, separating policy and restricting resource access. Do not check DTDs only on the parser while ignoring transformer resolvers.

### 18.3. XPath Injection

After XSD validation, an application might take `OrderId` and concatenate it into an XPath expression:

~~~python
# DO NOT: valid data can still become XPath syntax
# if the contract permits characters usable for injection.
query = "//Order[Id='" + input_id + "']"
~~~

XSD constrains values per a defined grammar; it **does not make every string a safe XPath fragment**. Prefer **XPath variable binding** or fixed expressions with separately passed data per API.

### 18.4. HTML/SQL/Shell Output

Similarly, a schema-valid XML field must never be concatenated raw into SQL, shell commands, or HTML. Choose **parameterized APIs, argv arrays, output encoding, and safe DOM sinks** per target interpreter.

## 19. XML Signatures and Schema Validation: Two Different Proofs

Some XML protocols use XML Digital Signatures, SOAP signatures, or documents carrying verification metadata.

**Schema validation does not replace signature verification**, and **a valid signature does not replace safe parser configuration**. Furthermore, systems verifying a signature on one node while processing a **different node** can suffer **XML signature wrapping or logic mismatches**.

Principles:

- Identify the exact signed element and ensure the **exact same element is used by business logic**.
- Respect namespaces, ID attributes, and reference targets.
- Never allow untrusted schema declarations or transforms to drive resource resolution.
- Validate certificates/trust chains, signature algorithms, and policies per protocol.
- Enforce business authorization **after identifying the verified identity and content**.

XML signatures are a separate topic; the goal here is stressing that **XSD does not verify sender provenance, integrity, or permissions**.

## 20. Parser Differentials and Canonicalization

If an API passes through a gateway, WAF, XML parser A, validator B, and business mapper C, layers can **interpret XML differently** if configurations diverge.

### 20.1. Common Discrepancies

- One layer handles namespaces/prefixes while another reads only local names.
- One layer selects the first element while another selects the last on duplicate fields.
- One layer allows DTDs/entities while another rejects them.
- One layer normalizes whitespace/Unicode or decimals differently from another.
- One layer auto-fetches `schemaLocation` while another uses local schemas.
- One layer runs XInclude/XSLT after validation, adding content outside the checked tree.

**Consistent design:** parse once with a **safely configured parser**, validate the same semantic document, and map from **the exact validated tree/stream**. Avoid re-parsing raw XML using a different library with mismatched policies just because a downstream step needs a field extracted.

### 20.2. Canonicalization Is Not an XXE Defense

XML canonicalization (C14N) normalizes XML representations, important for signatures and comparisons. It **does not disable external entities or enforce authorization**. Canonicalizing after an insecure parse can still be too late; lock down resolvers upfront.

### 20.3. Element and Attribute Ordering

In XML, **child element ordering** can matter per XSD `xs:sequence`; **attribute order** generally lacks the same business significance. Never write regex-based parsers relying on tag/attribute positions. Read data strictly according to the structure and namespaces of the validated parser.

## 21. Separate Structural Errors from Authorization Errors

Systems often return HTTP 400 for invalid XML and 403 when an actor lacks permission. Still, **error messages** must never disclose:

- Internal paths of XSDs, local DTDs, or files.
- Contents of external resources loaded by a resolver.
- Stack traces containing secrets or infrastructure details.
- IDs belonging to other tenants or existence of non-disclosable data.
- Entire XML requests containing PII, account details, or credentials.

### 21.1. Layer-Based Error Classification

| Scenario | Suggested Handling |
| --- | --- |
| Oversized XML or bad body | Reject prior to parser; log size and request ID. |
| Prohibited DOCTYPE/DTD | Reject per XML policy. |
| Schema invalid | Return clear structural error code; leak no raw stack trace. |
| Unsupported schema version | Reject; never auto-fetch schema from client. |
| Actor lacks permission | Reject per authorization; disclose no out-of-scope records. |
| Validator/resolver attempts resource access | Block access and record minimized security signal. |
| Quota/timeout exceeded | Cancel or isolate job and clean up resources; limit auto-retries. |

### 21.2. Do Not Log Raw XML by Default

Input XML can contain PII/secrets or file contents if a parser was insecure. Audits should store metadata such as **request ID, schema ID/version, parser policy version, validity outcome, event type, size, and authenticated tenant/actor**; avoid logging full payloads routinely.

## 22. Testing Schema Validation and XXE via a Matrix

Tests should prove **two independent properties**:

1. XML **cannot trigger external resource resolution** or exceed resource policies.
2. Accepted XML **matches the XSD contract + business permissions**.

### 22.1. Test Matrix

| Test Case | Input / Condition | Desired Invariant |
| --- | --- | --- |
| Valid document | `OrderId`/`Amount`/`Currency` matching XSD | Parsed and mapped accurately to DTO. |
| Malformed XML | Unclosed tag/bad quotes | Rejected, zero side effects. |
| Missing element | No `Amount` | XSD rejects. |
| Duplicate element | Two `Amount`s | XSD rejects when schema allows only one. |
| Wrong order | `Currency` before `Amount` | XSD `xs:sequence` rejects. |
| Wrong namespace | `Order` in different namespace | XSD rejects; no localName fallback. |
| Different prefix, valid URI | `o:Order` in valid namespace | Accepted when expanded QName matches. |
| Invalid numeric type | `Amount=abc` | XSD rejects. |
| Out of range | `Amount=0` or over limit | XSD rejects. |
| Invalid enum | `Currency=ABC` | XSD rejects. |
| Extra element | `AdminOverride` not in schema | XSD rejects. |
| Extra attribute | `role="admin"` when disallowed by schema | XSD rejects. |
| Internal DTD | Contains `<!DOCTYPE ...>` | Rejected per policy, even with internal entities. |
| External entity | DOCTYPE has external SYSTEM identifier | Resolver accesses zero files/networks; input rejected. |
| External DTD | DOCTYPE points to dummy lab address | Zero outbound fetches. |
| Untrusted `xsi:schemaLocation` | Client-chosen URL | Validator does not fetch schema from that URL. |
| XSD import/include | Trusted schema artifact tested with dependency | Rejected or resolved via allowlist catalog, zero external access. |
| XInclude marker | XML contains include node/syntax | Out-of-contract inclusion not processed. |
| XSLT step | Pipeline includes transformer | Resolver/stylesheet policy tested independently. |
| Excessive depth | Deeply nested XML | Controlled rejection by parser/quotas. |
| Long text | XML body/value exceeds limit | Rejected before RAM exhaustion. |
| Entity expansion | XML with nested entities in lab fixture | Not expanded because DTDs forbidden; zero external I/O measured. |
| Monetary values | Valid decimal like `125.50` | Mapping preserves precision, no arbitrary float cast. |
| Cross-tenant ID | Valid XML using another tenant's ID | Business authorization rejects. |
| Concurrent requests | Many valid and invalid XMLs | Limits/concurrency and schema cache remain stable. |
| Error logs | Parser/schema throws exception | Leaks no paths, file contents, or PII. |

### 22.2. Unit Tests Checking XSD with Valid/Invalid Values

Example using `parse_order` from Section 13 (tests run only when deployment provides the matching trusted XSD).

~~~python
def build_order_xml(amount="125.50", currency="VND"):
    return (
        '<Order xmlns="urn:example:orders:v1">'
        '<OrderId>ORD-2026-001</OrderId>'
        f'<Amount>{amount}</Amount>'
        f'<Currency>{currency}</Currency>'
        '</Order>'
    ).encode("utf-8")

def test_valid_order():
    result = parse_order(build_order_xml())
    assert result["order_id"] == "ORD-2026-001"
    assert result["amount"] == Decimal("125.50")
    assert result["currency"] == "VND"

def test_invalid_amount():
    try:
        parse_order(build_order_xml(amount="not-a-number"))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid amount accepted")

def test_invalid_currency():
    try:
        parse_order(build_order_xml(currency="INVALID"))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid currency accepted")
~~~

This test verifies **schema behavior**, and is insufficient alone to prove **XXE produces zero external I/O**. Test parsers/resolvers in an isolated environment.

### 22.3. Testing Resolvers Without Fetching Real Files

A solid method is replacing the external resolver with a **counting deny-all test double** and submitting XML containing a dummy DOCTYPE/identifier. Tests should assert:

- Input is rejected per policy.
- Parser reads no real files and makes no real network requests.
- If the test double logs an attempted resolve, nothing crosses that boundary.
- No logs contain resource contents.

You do not need the parser to read a real secret or reach the Internet to prove the risk. To test network blocking, use a mock HTTP server inside an isolated test network with explicit sandbox config, never external domains/resources.

### 22.4. Testing Untrusted Schema Locations

An XML fixture can include `xsi:schemaLocation` pointing to a dummy test-environment URL. The expected outcome does not necessarily have to be **rejecting all XML with that attribute**: depending on contract, the app may ignore the hint. The critical invariant is that **the validator does not fetch external out-of-policy schemas and continues using the chosen local XSD**.

### 22.5. Testing Across Different Parsers

If a service runs across environments like Java on Linux and .NET on Windows, verify the **exact runtime and XML library version**, as feature support/defaults can vary. Test matrices should reproduce schema validation, DTD rejection, resolver behavior, error handling, and resource limits in real environments.

## 23. Code Review Workflow for an XML API

A reviewer can follow this flow:

~~~text
Request XML bytes
      |
      v
Byte/time limit + Content-Type policy
      |
      v
Parser explicitly configured:
  - no DOCTYPE/DTD
  - no external entity/resource resolver
  - depth/node/size/CPU constraints
      |
      v
Server-chosen pinned XSD:
  - no dynamic schemaLocation
  - no uncontrolled include/import
      |
      v
Schema validation (fail closed)
      |
      v
Typed DTO with namespace-aware fields
      |
      v
Business validation + tenant authorization
      |
      v
Controlled side effect + audit
~~~

### 23.1. Mandatory Questions

1. Where does XML come from? HTTP, SOAP, uploaded document, queue, database, or partner integration?
2. Which API/library/version does the parser use? Are default DTD/entity/resolver settings **verified** safe?
3. Is DOCTYPE rejected when unneeded, and external resource resolution disabled pre-parse?
4. Are there post-parse XInclude/XSLT/XPath steps? Does each have its own resolver?
5. Where does the validator obtain its schema? Does it process `xsi:schemaLocation` from documents?
6. Are XSD includes/imports pinned and restricted from files/network?
7. Does the XSD enforce exact namespaces, types, and occurrence bounds without arbitrary broad wildcards?
8. Do validation errors genuinely **block business actions** rather than just logging?
9. Is the XML document re-parsed by another library after validation?
10. Does domain mapping preserve precision/timezones and enforce namespaces?
11. Does the server verify actor/tenant/resource/action independently of XSD?
12. Are request size, depth/node, CPU/RAM, and timeout/concurrency limits in place?
13. Do unit/integration tests prove **zero external I/O**?
14. Do error messages/audits avoid logging raw XML/secrets/schema paths?
15. When updating parser/libxml/JDK/.NET, are tests re-run?

### 23.2. Do Not Treat "Validate First, Then Parse" as a Universal Solution

Some APIs support streaming validation without building a DOM; others require parsing a tree first. Either way, **a parser is still processing XML**. Never skip DTD/entity/resolver configuration simply because the API is named `validate` and runs before mapping. Inspect the specific implementation: does it parse, resolve, include, or transform during validation?

## 24. When Valid XML Extensions Must Be Supported

An API may need partner-supplied extension fields or multiple schema versions.

### 24.1. Never Open `xs:any processContents="skip"` to Fix Integration Errors

Opening broad wildcards can let XML "get through" while losing validation. Better implementation:

- Add an extension container with an explicitly specified namespace.
- Grant dedicated schemas and **capabilities** for extensions.
- Limit counts, depth, and sizes.
- Never let extensions choose classes, functions, URLs, or business actions.
- Write parsers/validators for allowed extensions; never execute raw XML fragments as code.

### 24.2. Managing Versions via Endpoints or Verified Message Metadata

Example:

~~~text
POST /api/v1/orders/xml -> order-v1.xsd
POST /api/v2/orders/xml -> order-v2.xsd
~~~

This illustrates **endpoint → local schema** mapping. Payload version fields can also be supported if specified by contract and mapped server-side to deployed schemas; never use a version string to build unchecked arbitrary file paths/URLs.

### 24.3. Deprecation and Rollback

When retiring old schemas, manage deadlines and migrations properly. If rolling back an app version, never accidentally restore default parsers that once enabled DTDs/external resolvers. **Security parser policies** must remain an invariant across release lifecycles.

## 25. Defense in Depth for XML and Schema Validation

| Layer | Control | Role |
| --- | --- | --- |
| **Protocol design** | Accept XML only when truly needed, with explicit version/content contracts | Shrinks unnecessary parser surface. |
| **Parser configuration** | Prohibit DTD/DOCTYPE, external entities, and resource resolution | **Direct defense against XXE**. |
| **Schema trust** | Local/pinned XSDs; ignore client `schemaLocation` | Stops external sources from choosing grammars/resources. |
| **Schema strictness** | Namespaces, types, order, occurrences, ranges, enums | Constrains input per contract. |
| **Resource limits** | Body, depth, attributes, CPU/RAM, timeouts/concurrency | Mitigates DoS and resource abuse. |
| **Domain mapping** | Narrow DTOs, proper decimal/date handling | Prevents interpretation bugs between XML and code. |
| **Authorization** | Actor/tenant/resource/action | Stops unauthorized operations despite valid XML. |
| **Downstream injection prevention** | Parameterized SQL, XPath variables, safe DOM encoding | Keeps data as data at subsequent interpreters. |
| **Isolation** | Low-privilege workers, network/file ACLs | Limits blast radius if a library/resolver has bugs. |
| **Audit/testing** | Test resolvers, schemas, error paths, side effects | Proves policy and catches regressions. |

Choosing only one layer like "strict XSD" while the parser still fetches external DTDs leaves XXE risk open. Prohibiting DTDs without validating elements leaves **type confusion, business-logic bugs, or input ambiguity** open.

## 26. When XXE or Validation Bypass Is Discovered

1. **Identify entry points:** which endpoints/files/queues accept XML, and which parsers/validators handle them?
2. **Identify external access:** which DTDs/entities, `schemaLocation`, includes/imports, XInclude/XSLT, or resolvers can reach files/network?
3. **Assess process privileges:** filesystem, credentials, internal services, network egress, and exposure channels.
4. **Contain:** temporarily restrict XML upload/import features, block external resolvers/egress, or disable risky features as needed.
5. **Preserve evidence safely:** parser configs, schema versions, errors, resource access logs; never expose XML with PII/secrets.
6. **Fix root cause:** prohibit DOCTYPE/DTD if unneeded, use deny-all/catalog resolvers, pin local schemas, bound resources.
7. **Audit business logic:** did previously accepted requests violate schemas, tenant boundaries, or authorization?
8. **Check dependencies:** libxml, JAXP providers, .NET/XML processors, and schema artifacts.
9. **Add regression tests:** DTDs/entities, schema hints, includes, invalid structures, and resource exhaustion.
10. **Monitor post-fix:** confirm zero external I/O, consistent structural/authorization error handling, and no retry storms.

Never conclude impact solely from seeing a `<!ENTITY` string in logs. Verify **how the parser handled it, whether resources were resolved, under what privileges, and whether an exfiltration path existed**.

## 27. Common Misconceptions

**"Using XSD automatically prevents XXE."** False. XXE involves parsers/resolvers/DTDs and can occur before schema validation rejects the XML.

**"XML that fails XSD validation definitely read no files."** No. External entities can be resolved during parsing before validation reports errors.

**"Just strip `<!DOCTYPE` strings using regex."** Unreliable. Configure the parser per XML grammar and reject DTDs at the exact API.

**"`no_network` means local files cannot be read."** Not by default. Inspect parser semantics and use a deny-all resolver when external resources are unneeded.

**"Disabling entity expansion is enough while leaving DOCTYPE open."** Do not extrapolate from a single flag. When unneeded, prohibit DOCTYPE and external access, verifying on the real runtime.

**"`SchemaLocation` is a URL from a trusted authority, so fetch it."** A value sent by a document is an **untrusted hint**, not permission for the backend to hit the network.

**"A local schema means its includes/imports are definitely local too."** False if the resolver can fetch dependencies outside an allowlist. Manage the full XSD dependency chain.

**"Namespace URIs are addresses that must be fetched to validate."** No. Namespace URIs are usually just identifiers, not automatic network fetch instructions.

**"Matching tag names is enough without namespaces."** False for namespace-aware data. Check expanded QNames to avoid confusing element types.

**"Allowing `minOccurs=0`/`maxOccurs=unbounded` in XSD is harmless."** Can permit out-of-contract optional/multiple fields and waste resources; constrain per business rules.

**"`xs:any`/`processContents=skip` aids compatibility and is always safe."** It can pass unvalidated content through. When opening extension points, apply dedicated scopes/policies.

**"XML parser errors are just for logging; keep saving data."** When schemas are mandatory, errors must fail closed prior to side effects.

**"Strict XSD sanitizes strings for HTML/SQL."** No. XSD-valid strings still require output encoding, parameter binding, and sink-specific protections.

**"Schema validation proves the actor is allowed to edit that `OrderId`."** No. Authorization is a separate boundary requiring server checks on tenant/resource/action.

**"Using XML signatures eliminates needing XXE configuration."** No. Signature verification and XXE defense are separate layers; you must also verify the processed node is the signed node.

**"Testing malformed XML is sufficient."** No. Test external entities/resolvers, schema locations, namespaces, duplicate fields, limits, and side effects.

**"Enabling JAXP secure processing stops all XXE."** No. Configure DTD/external access on every factory/validator and test the exact provider/version.

## 28. Pre-Merge Checklist

1. **Source:** Does XML arrive via HTTP, uploads, queues, databases, SOAP, or partners?
2. **Necessity:** Does the protocol genuinely need XML/DTD, or would a simpler schema-typed format work?
3. **Size:** Are request bytes capped early, with quotas for depth/nodes/attributes?
4. **Parser:** Is the parser explicitly configured without relying on version-sensitive defaults?
5. **DTD:** If unneeded, are DOCTYPE/DTDs rejected?
6. **External resources:** Are external entities, file/network resolvers, and fallbacks blocked?
7. **Schema choice:** Are XSDs server-selected rather than client-dictated via URL/path?
8. **Schema location:** Does the validator ignore/control `xsi:schemaLocation` and equivalents?
9. **Dependencies:** Do `xs:include/import/redefine` use a pinned catalog or deny-all?
10. **Namespaces:** Are target namespaces validated and fields mapped by expanded QName?
11. **Cardinality:** Are `max/minOccurs` bounded per contract without unnecessary broad wildcards?
12. **Types:** Are decimal, enum, range, length, pattern, and date/time rules appropriate?
13. **Versioning:** Are schemas versioned with approved endpoint → schema mappings?
14. **Failure:** Do parser/schema errors halt operations and return non-leaking errors?
15. **Typed DTO:** Are fields mapped from the validated tree without re-parsing in another unhardened parser?
16. **Authorization:** Are actor, tenant, record, and action checked independently of XSD?
17. **Resource quotas:** Are CPU/RAM/time/concurrency limits and worker isolation applied when needed?
18. **Downstream:** Do XPath, XSLT, XInclude, SQL, shell, and HTML outputs have their own policies?
19. **Logging:** Do logs avoid raw XML with PII/secrets or external resource content?
20. **Tests:** Are there schema-positive/negative, DOCTYPE, entity, `schemaLocation`, namespace, limit, and tenant tests?
21. **Resolver tests:** Do tests prove file/network access is blocked, not just "XML invalid"?
22. **Providers:** Are parser/XSD validator features verified on the real version/runtime?
23. **Code review:** Do unsupported protective flags fail closed at init rather than being ignored?
24. **Operations:** Are schema/parser-policy versions audited and re-verified on dependency updates?

## 29. Self-Assessment Questions

**Question 1.** Why can XSD-valid XML still trigger XXE?

**Answer:** Schema validation checks structure and value contracts, whereas XXE involves **parsers/resolvers that can process external entities before or during validation**. Lock down DTD/external resolution pre-parse and use server-selected schemas.

**Question 2.** The parser reads a file via an external entity and then XSD rejects `OrderId` for failing the pattern. Is the system protected?

**Answer:** No. Validation reporting an error does not undo the file read that already occurred. External resolution must be stopped at the parser.

**Question 3.** Should XML requests be allowed to point directly to XSDs via `xsi:schemaLocation`?

**Answer:** Not by default. That is a hint from an untrusted source; the server should choose local/pinned XSDs by endpoint/version and never fetch out-of-policy URLs.

**Question 4.** If networking is blocked yet the parser can still open `file:` resources, is all XXE prevented?

**Answer:** No. Inspect library resolver semantics and block local file resolution along with unneeded external references.

**Question 5.** A document uses prefix `o` instead of the default namespace, with an identical namespace URI. Should it be rejected solely for the different prefix?

**Answer:** No. XML namespace identity rests on URI and local name; prefixes are local aliases. An XSD with the matching target namespace accepts both.

**Question 6.** What is `xs:any processContents="skip"` useful for, and why be cautious?

**Answer:** It allows extensible elements without schema validation in appropriate cases. If overly broad, it lets out-of-contract data pass or get executed by the backend; strict scoping and separate checks are needed.

**Question 7.** When handling currency, why avoid mapping every `xs:decimal` to `float`?

**Answer:** Binary floating-point cannot represent certain decimal values accurately. Use decimals or integer minor units per domain rules alongside XSD validation.

**Question 8.** DTDs are forbidden; do we still need checks for huge and deeply nested XML?

**Answer:** Yes. Without DTDs, deep/wide structures, giant text nodes, and costly schema validation still exist. Body limits, parser limits, and resource quotas remain necessary.

**Question 9.** An XSD-valid document contains an `OrderId` belonging to tenant B, submitted by an actor in tenant A. Should it be accepted?

**Answer:** No if the actor lacks permission. XSD checks lexical structure only; the backend must verify actor/tenant/record/action before modifying data.

**Question 10.** A local XSD uses `xs:include` pointing to an external URL. Is choosing a local XSD enough?

**Answer:** No. The schema validator's resolver can fetch out-of-policy dependencies. Package/catalog approved dependencies or reject includes/imports.

## 30. Key Takeaways

**Schema validation with XSD is an essential control for ensuring XML conforms to structure, namespace, data type, and value range contracts**, yet it **is not a direct anti-XXE layer**. Never use "schema-valid" as proof that the parser read no files, made no network calls, or that the sender is authorized to perform the operation.

**The proper defensive chain is input limits → XML parser configured to reject DTDs/external entities/resources → validation via server-approved local XSD → mapping to typed DTOs → business validation and authorization → bounded execution.** Monitor schema dependencies, XInclude/XSLT/XPath processing, CPU/RAM quotas, errors, and side effects; test for **zero external resource access**, not merely valid/invalid XML. The core principle of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module is **never letting low-trust data sources dictate the syntax, resources, or privileges of an interpreter**.
