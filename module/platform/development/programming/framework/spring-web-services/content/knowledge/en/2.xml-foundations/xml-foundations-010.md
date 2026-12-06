# Comparing XML Semantically Instead of Comparing Prefix Strings and Whitespace

> **Chapter:** XML Foundations  
> **Context:** Developing contract-first SOAP services with **Spring Web Services (Spring-WS)**, XSD/WSDL design, JAXB mapping, endpoints, and SOAP clients. Comparing XML messages properly enables compatibility testing across Spring-WS, JAX-WS, Apache CXF, and enterprise systems.

## 1. Why Can Two Visually Different XML Documents Carry the Same Message?

When testing SOAP services, you typically have an *expected* XML and an *actual* XML. If you rely on `String.equals()`, plain-text snapshot comparisons, or string-based prefix find-and-replace, tests easily break due to presentation differences even when both endpoints exchange identical contract data.

For example, the two payloads below represent the exact same `GetOrderResponse` when the contract defines only a `status` element and two attributes `id` and `source`:

```xml
<!-- XML A -->
<ord:GetOrderResponse xmlns:ord="urn:demo:orders:v1"
                      id="ORD-1001" source="ERP">
  <ord:status>PAID</ord:status>
</ord:GetOrderResponse>
```

```xml
<!-- XML B -->
<r:GetOrderResponse source="ERP" id="ORD-1001"
                    xmlns:r="urn:demo:orders:v1"><r:status>PAID</r:status></r:GetOrderResponse>
```

Viewed as raw strings, A differs from B in the `ord`/`r` prefix, attribute order, line breaks, and indentation. Viewed by **namespaced XML names**, attribute contents, and business values, they can be equivalent. The proper comparison rules must be determined by **XSD/WSDL and business requirements**, not by pretty-printing formatting.

**Core principle:** *XML has multiple textual representations for the same structure; however, not every textual difference is meaningless.* Specifically, whitespace inside text, element order, namespace URIs, and data used for XML signatures can all carry critical meaning.

## 2. Decide Which Layer "Equality" Operates On

Before picking a library or writing assertions, clarify the goal of your comparison.

| Comparison Layer | What Is Compared? | Best Suited For | Limitations |
|---|---|---|---|
| Byte/string | Exact characters or bytes, encoding, prefixes, blank lines | Matching immutable artifacts, checking exact serialized output | Reports differences even when XML is structurally equivalent |
| Namespaced XML structure | Expanded names of elements/attributes, node tree, text, attributes, order | Most SOAP payload assertions and XML integration tests | Needs explicit policies for whitespace, comments, PIs, and QName-typed values |
| XSD-typed values | Type-checked data, e.g., integers, booleans, date-times | Validating contracts and business values | Requires schema/type-aware binding; cannot be inferred from plain text |
| Business objects | Java/JAXB/domain fields after unmarshalling | Verifying endpoint behavior, mappings, and business logic | May overlook invalid XML or unmapped fields if validation is skipped |
| XML Signature/canonical form | Node-set and canonical form per signature algorithm | Verifying integrity of signed messages | Cryptographic rules differ from business comparison; never alter XML before verification |

A SOAP integration test usually needs **both assertion groups**: (1) XML is valid and conforms to the contract, and (2) business values match. Add raw-byte comparison only when *exact byte serialization* is an explicit requirement.

## 3. Namespaces: Compare URI and Local Name, Not Prefix

### 3.1 Expanded Name Is the Element's True Identity

A namespaced XML name is identified by the pair:

```text
expanded name = {namespace URI}local name
```

With:

```xml
<a:GetOrderRequest xmlns:a="urn:demo:orders:v1"/>
<b:GetOrderRequest xmlns:b="urn:demo:orders:v1"/>
```

both elements share the same expanded name `{urn:demo:orders:v1}GetOrderRequest`. Prefixes `a` and `b` are merely **local aliases** declared via `xmlns`. Their qualified names are identical, so a SOAP endpoint routing by `QName` treats them as the same payload type.

Conversely:

```xml
<a:GetOrderRequest xmlns:a="urn:demo:orders:v1"/>
<a:GetOrderRequest xmlns:a="urn:demo:orders:v2"/>
```

are not equivalent in name: same `GetOrderRequest` text, same `a` prefix, yet **different namespace URIs**. This can be a contract version change causing Spring-WS `@PayloadRoot` to miss the request or causing a client to fail parsing the response.

In Java DOM, read:

```java
Element root = document.getDocumentElement();
String namespaceUri = root.getNamespaceURI();
String localName = root.getLocalName();
// For example: "urn:demo:orders:v1" and "GetOrderRequest"
```

`getNodeName()` or `getTagName()` can include prefixes like `a:GetOrderRequest`; do not use those strings to check element identity across systems where namespace aliases can vary.

### 3.2 Default Namespaces Do Not Apply to Unprefixed Attributes

Another trap:

```xml
<!-- Attribute code is NOT in the orders namespace -->
<item xmlns="urn:demo:orders:v1" code="A"/>

<!-- Attribute code IS in the orders namespace -->
<item xmlns="urn:demo:orders:v1"
      xmlns:o="urn:demo:orders:v1" o:code="A"/>
```

The two XML snippets above **differ**: the `item` elements share the same namespace, yet their `code` attributes have expanded names `{}code` and `{urn:demo:orders:v1}code`, respectively. In DOM, `getAttribute("code")` and `getAttributeNS("urn:demo:orders:v1", "code")` access two distinct attributes. Default namespaces apply to unprefixed elements, **not automatically to unprefixed attributes**.

When comparing attribute sets, normalize **keys by `(namespaceURI, localName)`**, not prefixed name strings; ignore purely syntactic differences in `xmlns` declarations when they do not change identity or data meaning. Actual attributes such as `xml:lang`, `xml:space`, `xsi:nil`, and `wsu:Id` must still be evaluated according to the contract.

### 3.3 Prefixes Can Appear Inside *Values*, Not Just Tag Names

Do not replace every `a:` with `b:` via string replacement. For example:

```xml
<value xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:p="urn:demo:types"
       xsi:type="p:PremiumOrder">...</value>
```

If a partner renames `p` to `q` and updates the corresponding namespace declaration, **the value of `xsi:type`** may still point to the exact same XML Schema type even though the strings `p:PremiumOrder` and `q:PremiumOrder` differ. On the other hand, a plain text node holding `"p:PremiumOrder"` defined by the schema as `xs:string` represents **two different strings**. Resolve values as `QName`s only when the contract/data type specifies QName semantics; generic DOM comparisons do not know the inner semantics of every text and attribute value.

## 4. Whitespace: When to Ignore It and When to Preserve It

XML has no universal rule that "all whitespace can be ignored".

| Kind of Difference | Can Be Treated as Equivalent? | Conditions |
|---|---|---|
Newlines/indentation between *child elements* | Usually yes | Element-only content under XSD or test policy confirming whitespace is formatting |
Leading/trailing whitespace in text, e.g., `<name> Lan </name>` | Not automatically | May be part of `xs:string` or signed data |
Whitespace between words: `A B` vs. `A  B` | Not by default | Can be normalized only if XSD type or business rules permit |
Attribute order | Yes | Attribute order carries no meaning in the XML model |
Child element order | Usually no | `xs:sequence` and many contracts enforce order |
CDATA vs. plain text | Usually yes | When parsed character content matches and there are no special lexical requirements |
Comments / processing instructions (PI) | Depends on purpose | Business tests may ignore comments; processing/canonical signatures may care |

### 4.1 Element-Only Content Differs from Mixed Content

Example of an element containing only child elements:

```xml
<o:Order xmlns:o="urn:demo:orders:v1">
  <o:id>ORD-1</o:id>
  <o:status>PAID</o:status>
</o:Order>
```

If the XSD defines `Order` as **element-only content**, indentation whitespace between `id` and `status` is normally not business data; tests can safely ignore whitespace-only text nodes in those exact positions.

However, with **mixed content**:

```xml
<p>Pay <strong>on time</strong> please.</p>
```

the text nodes before and after `strong` are content components. Calling `trim()`, stripping whitespace-only text nodes, or concatenating carelessly can collapse the sentence into `Payon timeplease.`. Even `<value> </value>` is not always equivalent to `<value/>`: one contains a space character, while the other is empty.

The `xml:space="preserve"` attribute signals that applications should preserve whitespace within that scope; `xml:space="default"` does not authorize stripping all whitespace. XSD also has the `whiteSpace` facet (`preserve`, `replace`, `collapse`) applied per data type. Only use `trim`/collapse when **the type or requirement is known** to allow it.

### 4.2 Node Order Can Be Part of the Contract

```xml
<o:Payment xmlns:o="urn:demo:payments:v1">
  <o:account>001</o:account>
  <o:amount>100</o:amount>
</o:Payment>
```

must not be assumed equivalent to a payload swapping `amount` and `account`. Under `xs:sequence`, a reordered document may be invalid against the XSD. Even when both are valid under a permissive schema, parsers or receivers may apply order-sensitive logic. If a contract genuinely treats order as irrelevant (e.g., an unordered collection of items by business definition), express that rule **specifically for that element**, rather than sorting every node in the document.

## 5. Structurally Identical XML Can Still Differ at the Value Level

Suppose the XSD defines `count` as `xs:int` and `enabled` as `xs:boolean`:

```xml
<o:count xmlns:o="urn:demo:orders:v1">01</o:count>
<o:count xmlns:o="urn:demo:orders:v1">1</o:count>
```

`01` and `1` have the **same integer value** after type-aware validation/conversion. Yet the two text nodes are **not character-identical**. Similarly, XSD `xs:boolean` accepts both `true` and `1` for the same logical value. Conversely, if `count` is `xs:string`, those two values are **different**.

Certain differences should never be collapsed automatically:

- **Absent vs. empty vs. nil:** `<a/>`, omitting `a`, and `<a xsi:nil="true"/>` can carry different meanings; XSD `minOccurs`, `nillable`, and business rules decide.
- **Identifiers:** `00123` and `123` are not equivalent when representing a string customer code, even if they look numeric.
- **Date-times and timezones:** compare by *instant* only when the temporal type and business requirements allow; never strip timezones automatically.
- **QName values:** different prefixes can refer to the same qualified identifier, but must be resolved against in-scope namespaces.
- **Unicode and letter case:** XML does not perform case-insensitive matching or Unicode normalization for business data by default.

**Practical rule:** to test a contract, validate XML against the XSD first; to compare typed values, use JAXB or a schema-type-aware reader and compare the target business fields. If you only need to assert that a response payload has `status=PAID`, do not force the whole XML into a single string for character-by-character matching.

## 6. A Reliable Structural XML Comparison Algorithm

For two XML documents sharing a contract, a minimal structural comparator should:

1. **Parse XML safely and namespace-aware.** Never use regex to split XML, and forbid arbitrary external entities/DTD loading.
2. **Compare expanded names** of each element (`namespaceURI`, `localName`), not prefixes.
3. **Compare attributes as key–value maps** keyed by expanded name; never rely on serialization order or DOM `NamedNodeMap` iteration order. Distinguish absent, empty, and differently namespaced attributes.
4. **Traverse child nodes in order**, merging adjacent text/CDATA into character data where appropriate; apply whitespace rules per XSD content type.
5. **Apply explicit policies for comments, PIs, QName-valued attributes, XSD types, and `xsi:nil`** if used by the contract.
6. **Report mismatches with exact paths**, such as `/Envelope/Body/GetOrderResponse/status`, showing expected vs. actual expanded QNames/values for rapid debugging.

Mental model:

```mermaid
flowchart TD
    A["Two SOAP/XML documents"] --> B["Safe, namespace-aware parse"]
    B --> C{"Valid XSD and SOAP binding?"}
    C -->|No| E["Report contract failure"]
    C -->|Yes| D["Compare URI + local name, attributes, and structure"]
    D --> F{"Is whitespace/text significant?"}
    F -->|Per XSD and comparison policy| G["Preserve or normalize under control"]
    G --> H["Compare business values + required faults/headers"]
    H --> I["Conclude equivalence within contract scope"]
```

There is no single safe "ignore all whitespace/prefixes/order" mode for all XML. A good comparator uses an **explicit policy** tested against both positive matches and cases that must fail.

## 7. Java Example: Assertions by QName and Business Values

The following example uses **Java 17**, JUnit 5, and standard DOM to compare two responses within a small contract. Its goal is to demonstrate assertions **independent of prefixes, attribute order, and indentation**. It reads specifically the `status` element that is a **direct child** of `GetOrderResponse`, avoiding accidentally matching a `status` tag deeper in the XML tree.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.xml.sax.InputSource;

class OrderXmlSemanticTest {
    private static final String NS = "urn:demo:orders:v1";

    private static Document parseXml(String xml) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return factory.newDocumentBuilder().parse(
            new InputSource(new StringReader(xml)));
    }

    private static Element requiredDirectChild(
            Element parent, String namespace, String localName) {
        Element found = null;
        for (Node n = parent.getFirstChild(); n != null; n = n.getNextSibling()) {
            if (n.getNodeType() == Node.ELEMENT_NODE
                    && namespace.equals(n.getNamespaceURI())
                    && localName.equals(n.getLocalName())) {
                assertNull(found, "Duplicate child: " + localName);
                found = (Element) n;
            }
        }
        assertNotNull(found, "Missing child: " + localName);
        return found;
    }

    private static Map<String, String> orderView(String xml) throws Exception {
        Element root = parseXml(xml).getDocumentElement();
        assertEquals(NS, root.getNamespaceURI());
        assertEquals("GetOrderResponse", root.getLocalName());
        assertTrue(root.hasAttribute("id"), "Missing id");
        assertTrue(root.hasAttribute("source"), "Missing source");
        Element status = requiredDirectChild(root, NS, "status");

        // Do not call trim(): whitespace in status should only be removed
        // when the data contract specifies it is allowed.
        return Map.of(
            "id", root.getAttribute("id"),
            "source", root.getAttribute("source"),
            "status", status.getTextContent());
    }

    @Test
    void sameBusinessPayloadEvenWhenPrefixAndIndentationDiffer()
            throws Exception {
        String a = """
            <ord:GetOrderResponse xmlns:ord="urn:demo:orders:v1"
                                  id="ORD-1001" source="ERP">
              <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """;
        String b = """
            <r:GetOrderResponse source="ERP" id="ORD-1001"
                                xmlns:r="urn:demo:orders:v1"><r:status>PAID</r:status></r:GetOrderResponse>
            """;
        assertEquals(orderView(a), orderView(b));
    }

    @Test
    void namespaceVersionChangeMustFail() {
        String changed = """
            <r:GetOrderResponse xmlns:r="urn:demo:orders:v2"
                                id="ORD-1001" source="ERP">
              <r:status>PAID</r:status>
            </r:GetOrderResponse>
            """;
        assertThrows(AssertionError.class, () -> orderView(changed));
    }
}
```

In practice, `orderView` is a **business-focused assertion**, **not a complete comparator for arbitrary XML**: it does not yet check unexpected child elements/attributes, full element order, attribute namespaces, or extensions. For contract-first SOAP, **validate requests/responses against the XSD** and add assertions for headers, faults, security, cardinality, and other key fields. When using JAXB objects, you can compare unmarshalled data, but never skip XML validation for that reason: unexpected fields might simply be absent from the domain object.

**If the parser does not support required security flags**, the application must fail on configuration rather than silently dropping protections. For schema validation, configure `SchemaFactory`/validator and external schema access policies separately; the snippet above only demonstrates **safe parsing**, not XSD validation itself.

## 8. Using XML Comparison Libraries and XML Canonicalization Properly

In Java projects, **XMLUnit 2** supports structural XML comparison via `DiffBuilder`, `NodeMatcher`, `ElementSelector`, and `DifferenceEvaluator`. Configurations often distinguish **identical** (matching down to strict details) from **similar** (allowing specific differences that do not violate defined criteria). Still, always verify whether the comparator compares **namespace URIs or prefixes**, which whitespace it ignores, whether it distinguishes comments/PIs, and how it handles repeated sibling elements.

When using XMLUnit:

- Match elements by **expanded QName** and structure/context; avoid matching strictly by position when a contract-permitted unordered collection contains multiple elements with the same name.
- Use `ignoreWhitespace` or `normalizeWhitespace` **only in tests where whitespace is known to be insignificant**; never enable them globally on mixed content or signed data.
- Keep order and occurrence checks active when XSD enforces `xs:sequence`, `minOccurs`, or `maxOccurs`.
- Write negative tests to verify that changing a namespace URI, changing business values, or omitting a critical element **triggers a failure**.

### 8.1 C14N Is Not a General Business Comparison

**XML Canonicalization (C14N)** specifies how to serialize XML into a canonical byte form for purposes such as **XML Digital Signatures**: normalizing certain representational details like attribute ordering, specific syntax forms, and namespace declarations depending on the algorithm. Keep these distinctions in mind:

1. **C14N does not automatically make XML with different prefixes produce identical bytes.** Standard canonicalization algorithms can preserve prefixes in element/attribute names; XML A and B at the start of this lesson are not guaranteed to be byte-identical after C14N.
2. **C14N is not XSD-aware value comparison.** `01` and `1` remain distinct characters even if XSD treats both as the same integer value.
3. **C14N must not be thought of as stripping all whitespace.** Text nodes containing whitespace can be preserved; canonicalization does not license dropping content arbitrarily.
4. **XML Signature is a cryptographic context.** Before changing prefixes, reformatting, merging nodes, or re-marshalling a signed SOAP message, check the signed reference scope and the signature's c14n algorithm. Modifying the XML can break signature verification.

Therefore, **business payload testing** and **XML Signature/WS-Security verification** should be separate test suites with their own tools and acceptance criteria.

## 9. Applying This in Contract-First SOAP and Spring-WS

Spring-WS typically dispatches requests using `@PayloadRoot(namespace = ..., localPart = ...)`. Two SOAP clients using different prefixes still reach **the same endpoint** if the QName of the root element inside the SOAP Body is identical:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="urn:demo:orders:v1">
  <soap:Body>
    <o:GetOrderRequest><o:orderId>ORD-1001</o:orderId></o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Renaming `soap` to `s` and `o` to `ord` across all XML names and corresponding namespace declarations does not change the QName of `Envelope`, `Body`, or `GetOrderRequest`. However, changing `urn:demo:orders:v1` to `urn:demo:orders:v2` can prevent the request from matching the annotation.

For the Spring Web Services module, apply the following criteria:

| Area to Test | What Must Be Preserved | What Not to Rely On |
|---|---|---|
**SOAP Envelope/Body** | SOAP version, payload QName, structure, and content | `soap`/`soapenv` prefix, attribute order |
**XSD/WSDL contract** | Namespaces, element declarations, types, cardinality, sequences, bindings, and faults | Identical pretty-printing/formatting |
**JAXB mapping** | Field values, nillable/optional states, precision, specified types | `toString()` of JAXB objects or untyped text |
**SOAP Fault** | Fault code/reason, contract detail, error handling rules | Serialized fault string with arbitrary prefixes |
**SOAP Header** | Required headers, SOAP role/mustUnderstand, WS-Addressing if used | Order or whitespace when not mandated by contract |
**WS-Security** | Signatures, timestamps, tokens, certificates, security policies | Concluding "valid" merely from comparing XML after stripping headers |

A Spring-WS `MockWebServiceClient` test should verify that the request reaches the right endpoint, the response conforms to the XSD, and business values match. You can use **XMLUnit** for structural assertions with an appropriate comparison policy. Likewise, a JAX-WS/CXF SOAP client calling a Spring-WS service should verify **wire-level interoperability**, not whether both sides use identical Java class names or produce identical indentation.

### When WS-Security, Signatures, and Certificates Are Involved

With SOAP signed under **WS-Security**, correctness involves at least two independent questions:

1. Is the SOAP payload **semantically valid under XSD/WSDL**?
2. Are the XML signature, signed references, and token/timestamp/certificate policies **verified through the formal security pipeline**?

An XML string "normalized" for business tests **cannot replace** signature verification. Conversely, a valid signature does not prove business validity or caller authorization for the operation. Test valid/invalid XML, SOAP Faults, replay/timestamps, certificate configurations, and cross-stack client compatibility.

## 10. Recommended Positive and Negative Test Suite

Define the contract for `GetOrderResponse`: namespace `urn:demo:orders:v1`, a string `status`, required `id`, required `source`. Each case below should have an **intentional assertion**:

| Case | Expectation | Reason |
|---|---|---|
Replace `ord` with `r`, keep namespace URI | Equivalent | Expanded QName unchanged |
Swap attribute order of `id`/`source` | Equivalent | Attributes have no semantic order |
Add indentation between element-only children | Possibly equivalent | Only when schema policy allows ignoring formatting whitespace |
Change URI `v1` to `v2` | Different | QName changed |
Change `<status>PAID</status>` to `<status> PAID </status>` | Different if `xs:string` preserves | Text gained extra spaces |
Swap `account`/`amount` inside `xs:sequence` | Contract error | Violates XSD sequence |
Add a second `<status>` when `maxOccurs=1` | Contract error | Cardinality violation |
Remove a required element | Contract error | Violates `minOccurs` or business rule |
Replace unprefixed attribute with a namespaced attribute | Different | Attribute expanded QName changed |
Replace `01` with `1` for an `xs:int` field | Possibly equivalent at value level | Only after type-aware parsing/validation |
Replace plain string `"001"` with `"1"` for an identifier | Different | Business strings differ |
Change prefix inside `xsi:type` value with the same binding | Possibly equivalent as QName type | Must resolve QName in scope |
Alter whitespace inside a signed SOAP Body region | May fail signature | Signature verifies against canonicalized signed content |

To evaluate real-world differences, run **cross-stack integration tests** alongside unit tests: a client generated from the WSDL using CXF/JAX-WS calling Spring-WS, checking both positive responses and SOAP Faults. For new contract versions, verify QNames, headers, bindings, fault details, policies, TLS, and certificates.

## 11. Decision Checklist When an XML Assertion Fails

1. **Differs only in prefix?** Check whether both prefixes bind to the same namespace URI; if not, it is a contract error.
2. **Differs in whitespace?** Determine whether it is indentation between element-only children or meaningful text/mixed content.
3. **Differs in order?** Distinguish attributes (unordered) from child elements (usually ordered).
4. **Differs in lexical value?** Check the XSD type: string, int, decimal, boolean, dateTime, or QName.
5. **Missing or extra nodes?** Validate cardinality, nil/optional states, and SOAP Body, Header, and Fault structure.
6. **XML Signature present?** Verify with a proper WS-Security tool; never mutate signed data to force a test green.
7. **Mismatch between Spring-WS and CXF/JAX-WS client?** Compare the WSDL/XSD and actual SOAP on the wire before inspecting JAXB/proxy/endpoint mappings.

### Self-Check Questions

**1.** Two responses use prefixes `a` and `b`, both with `{urn:demo:orders:v1}GetOrderResponse`. Does Spring-WS server code need changes?  
**Hint:** Not because of prefixes; `@PayloadRoot` routes by namespace and local part. Still verify content and bindings.

**2.** Why shouldn't `ignoreWhitespace()` be enabled blindly for all XML?  
**Hint:** Mixed content, `xs:string`, `xml:space`, and signed regions may depend on whitespace.

**3.** Can C14N replace comparing `xs:int` values or prove two payloads share the same business meaning?  
**Hint:** No. C14N produces canonical serialization for purposes like signatures; XSD type comparison and business validation are separate concerns.

**4.** Are `<o:item code="A"/>` and `<o:item o:code="A"/>` identical when `o` binds to the same URI?  
**Hint:** No. Unprefixed attribute `code` does not inherit the default namespace.

**5.** If JAXB successfully unmarshals a SOAP response, is that enough to guarantee contract compatibility?  
**Hint:** Not yet. You also need XSD validation, checks for required elements, headers/faults, and applicable security policies.

**Conclusion:** In **Spring Web Services**, compare SOAP/XML at the level of **expanded QNames, XSD-valid structure, and contract-defined values**. Ignore differences in prefixes, attribute order, and formatting when they genuinely do not affect content; preserve meaningful differences such as namespace URIs, text, element order, nil states, and signatures. Doing so keeps endpoints, SOAP clients, JAXB, interceptors, SOAP Faults, and WS-Security reliable when integrating across heterogeneous stacks.
