# XXE testing: testing XML parsers not to read unintended resources

## 1. What is XXE testing and why is it important?

**XXE (XML External Entity)** is a class of security issues that occurs when an application parses untrusted XML data while allowing **external entities, external DTDs, or features related to external resource references** to be processed outside the application's intent. Consequences may include reading local resources, making network requests from the server environment, leaking information through output/errors, or exhausting resources via entity expansion. Actual behavior depends on the XML library, parser type, configuration, execution environment, and enabled features.

**XXE testing** is testing aimed at proving that **user-supplied XML data cannot cause the application to access resources disallowed by the business contract**, and that invalid cases are rejected in a controlled manner. Rather than testing only a single XML payload, the test suite must examine **parser configuration, paths reaching the parser, file/network permissions, returned information, and side effects**.

A normal XML example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<report-request>
  <report-id>rpt_84ae</report-id>
  <format>pdf</format>
</report-request>
~~~

If the API only needs `report-id` and `format`, it **does not need to read a DTD or fetch external resources** during parsing. A document containing a DOCTYPE such as below must be handled according to an explicit policy, typically complete rejection for untrusted XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE report-request [
  <!ENTITY harmless "pdf">
]>
<report-request>
  <report-id>rpt_84ae</report-id>
  <format>&harmless;</format>
</report-request>
~~~

In the example above, the entity only contains static text and **causes no file/network access**. It is a safe fixture for testing whether the system prohibits DTD/entity processing. DTDs should not be allowed merely because a simple fixture does not cause an error: **external resolution must be disabled in parser configuration and verified with dedicated tests**.

The **"XXE testing"** lesson belongs to the **"Testing"** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection where untrusted data is interpreted as commands, queries, or executable syntax — SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection — while covering parameterization, contextual output encoding, testing, and context-aware defense. In the XML context, the dangerous boundary is **XML bytes from an untrusted source → a parser capable of resolving resource references or expanding structures**. XXE testing confirms that boundary is not crossed.

### Learning Objectives

After this lesson, you will be able to:

1. Explain DTDs, general entities, parameter entities, and external resource resolution in XML.
2. Distinguish external-entity access, SSRF, local file disclosure, and entity-expansion DoS.
3. Identify XML parsing across HTTP, SOAP, SAML, SVG, XML uploads, office documents, XSLT, and background jobs.
4. Design a **test matrix** from parser-level to HTTP/integration, including side effects.
5. Verify secure configurations for **Python defusedxml/lxml, Java JAXP DOM/StAX, and .NET XmlReader**.
6. Use fixtures, fake resolvers/transports, and filesystem sandboxes to test **without triggering real access**.
7. Write negative assertions: no external file reads, network requests, leaks in responses/logs, or unintended jobs.
8. Verify DTD/XInclude/XSD/XSLT as **distinct processing paths**, rather than treating a single flag as complete protection.
9. Establish appropriate size, depth, time, and entity expansion limits.
10. Integrate XXE regression tests into CI after changes to libraries, parser factories, and runtime configurations.

## 2. Trust boundary of an XML parser

~~~mermaid
flowchart TD
    A["HTTP / SOAP / Webhook / Upload / Queue"] --> B["Untrusted XML bytes"]
    B --> C["Size, encoding, content-type limits"]
    C --> D["Secure parser factory"]
    D --> E{"DTD / external entity?"}
    E -->|Reject per policy| R["Controlled error + cleanup"]
    E -->|No| F["Typed XML tree / events"]
    F --> G["Schema/domain validation"]
    G --> H["Authorization + business processing"]
    H --> I["Safe storage / response"]
    D -. "Default-deny external resolver" .-> X["Filesystem / network: no access"]
    J["Raw XML error / expanded entity text"] -. "Must not leak" .-> R
    K["XXE unit tests"] -. "Factory/parser behavior" .-> D
    L["Integration tests"] -. "Egress / file / side effects" .-> H
~~~

Points to distinguish:

- **Successful parsing** does not mean the data is safe; the parser may have already performed external resource resolution **before** the application received the XML tree.
- **Post-parse schema validation** cannot undo file reads or network calls already made by the parser.
- **Error masking** does not prevent SSRF, even though it may reduce content leakage through the response.
- **Output encoding** when rendering results does not replace XML parser configuration.
- **OS/network permissions** are a damage-mitigation layer if logic/parsers fail, not a replacement for parser hardening.

### 2.1. Layers requiring separate verification

| Layer | Responsibility | Test Evidence |
| --- | --- | --- |
| Transport | Accept only supported data and formats; limit bytes | Oversized body is rejected |
| Parser factory | Disable DTD/external entity resolution per policy | DOCTYPE fixture is rejected |
| Entity resolver | Default-deny if a resolution callback exists | No file reads or network calls |
| XML feature processing | XInclude, XSD imports, XSLT document access | No external loads outside allowlist |
| Domain validation | Elements/attributes/schema match the contract | Unknown nodes/values are rejected |
| Authorization | Actor has permission on the referenced resource | No cross-tenant operations |
| Output/error | No exposure of internal paths, XML fragments, secrets | Body/log redaction |
| Execution environment | Network egress/file permissions/time/memory limits | No policy-violating resource access |

### 2.2. There is no generic "anti-XXE XML encoder"

HTML-escaping `<` in a string is not a solution if the application **needs to parse real XML**. XXE is mitigated via **parser features, resolver policies, resource boundaries, and tests**, not by replacing a few characters in input data.

## 3. DTDs and entities: understanding the testing grammar accurately

A DTD (Document Type Definition) can describe structure and define **entities** for XML. An internal entity typically only performs text substitution:

~~~xml
<!DOCTYPE doc [
  <!ENTITY greeting "Xin chào">
]>
<doc>&greeting;</doc>
~~~

An **external entity** differs in that its declaration points to a URI/system identifier, for example a **fake address used solely in test environments**:

~~~xml
<!DOCTYPE doc [
  <!ENTITY external SYSTEM "https://xxe-test.invalid/fixture">
]>
<doc>&external;</doc>
~~~

Do not send this fixture to an insecurely configured parser on a machine with network access. The `.invalid` address is merely a reserved domain for examples; actual testing uses a **fake resolver or blocked transport inside a sandbox**, without relying on external DNS.

### 3.1. General entity

A general entity is referenced inside document content using `&name;` syntax. If the entity has an external system identifier and the parser allows resolution, parsing can trigger resource access.

### 3.2. Parameter entity

DTDs support parameter entities, referenced within the DTD content using `%name;` syntax. A parser that disables only external general entities while overlooking **external parameter entities or external DTD loading** may still leave a resource-processing path open.

### 3.3. External DTD

A document can declare a DTD from an external URI:

~~~xml
<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/test.dtd">
<doc>text</doc>
~~~

Even when the document **does not contain `&external;` in the body**, the parser may attempt to fetch the external DTD if that feature is enabled. Therefore, tests must include separate **DOCTYPE SYSTEM** and **internal subset** cases.

### 3.4. XML predefined entities differ from external entities

XML has predefined entities such as `&amp;` and `&lt;`. A policy prohibiting DTDs usually **does not mean prohibiting standard escapes needed to parse valid XML**. Tests must verify that the application can still parse:

~~~xml
<doc>Tom &amp; Jerry</doc>
~~~

and receive the text `Tom & Jerry` according to the contract. Blocking all ampersand characters can break normal data without properly addressing the external entity resolution boundary.

## 4. Consequences to model in XXE testing

| Impact | Typical Technical Condition | What Must Be Tested |
| --- | --- | --- |
| Local file disclosure | Parser/processor reads a local file via an external URI | File is not opened or contents are not leaked |
| SSRF | Parser sends requests to an XML-controlled URI | No outbound requests violating policy |
| Error-based leak | Parser/adapter includes error details/paths in API output | Public errors do not expose details |
| Blind/OOB access | External URI access occurs without returning results in response | Network observer/fake resolver sees zero calls |
| Entity expansion DoS | Many/recursive entities cause parser to exhaust CPU/memory | Entity limits, size/depth/time bounds |
| Stored XML side effects | XML is stored and reparsed by a worker | Consumer also uses a safe parser |
| Cross-tenant resource access | XML references a resource/app object outside permissions | Independent authorization |
| XSLT/XSD/XInclude loads | XML processing pipeline enables separate resource features | Separate policy per processor |

### 4.1. "Not seeing a secret in the HTTP body" is insufficient

A parser may have sent an HTTP request from the server to an external URI without returning the content to the client. Therefore, you must test **external access behavior**, not just the response body.

### 4.2. "The parser threw an exception" is also insufficient

If the exception occurs **after the parser fetched the DTD**, a test that only asserts an exception can produce a **false pass**. Stronger evidence is **zero access attempts in resolver/transport logs** or sandbox egress strictly blocking all unauthorized requests.

### 4.3. No harmful payloads are needed to verify safety

You can use a harmless internal DOCTYPE, fake URIs, a fake resolver, and a fixture containing `TEST_XXE_SENTINEL` inside an isolated test directory. Do not attempt to read real OS files, real metadata services, or exfiltrate data to external endpoints to "prove XXE".

## 5. Practical XML surface to include in inventory

XML does not necessarily appear only on endpoints with a `/xml` path.

| Entry Point | Example | Testing Question |
| --- | --- | --- |
| HTTP REST XML | `application/xml` or `text/xml` | Which parser factory is used? |
| SOAP | XML body + envelope | Does the SOAP library enable DTDs? |
| SAML | XML assertions/metadata | How are signature validation and parser isolation handled? |
| SVG upload | XML-based image | Are sanitization, resource loading, and conversion controlled? |
| Office documents | OOXML inside ZIP | Is the parser for every XML part secure? |
| XML configuration | Settings import | Does it read external files/links? |
| RSS/Atom | Feed fetch and parse | Are DTD/XInclude/XSLT enabled? |
| XML webhook | Event body | HMAC/signature, parsing, replay |
| Queue message | XML-serialized event | Does the worker use a different parser than the API? |
| Database field | Stored XML | Is secondary parsing hardened? |
| XML-to-PDF | Server-side renderer | Does the processor have network/file access? |
| XSLT transform | HTML/report generation | `document()`, imports, includes? |
| XSD validation | Imported/referenced schemas | External schema access? |
| Plugin/SDK | Third-party XML APIs | Are internal parser defaults safe? |

### 5.1. Look for trust boundaries, not just `.xml` file extensions

An `.svg` or `.docx` upload can contain XML even when the HTTP Content-Type is not `application/xml`. A SOAP library may parse XML inside middleware before the controller. Test coverage must follow **actual parsing paths**.

### 5.2. Trusted XML can also pass through untrusted pipelines

Even when XML is generated by the server, part of it may contain user data and later be transformed by another processor. You must test **how XML is encoded when generated** and **how it is parsed when consumed again**, without assuming "stored by an internal service" exempts it from validation.

## 6. Choosing a policy: prohibit DTDs completely when unnecessary

For XML APIs that do not need DTDs, the simplest and strongest policy is usually:

> **Do not accept DOCTYPE, do not expand external entities, do not load external DTDs, and do not resolve references to files or the network.**

That means:

- Parsers are created from a **secure factory** or vetted wrapper.
- DTD/external access features are disabled **before parsing**.
- There is no fallback to a less secure parser if configuration fails.
- Libraries with resolver callbacks use **default deny**.
- XInclude/XSLT/XSD external loading must be reviewed separately.
- Tests verify both **accepting normal XML** and **rejecting DOCTYPE**.
- Changes to parsers/libraries/runtimes must trigger regression runs.

### 6.1. When business logic genuinely requires DTDs

Some legacy standards or integrations depend on DTDs. In that case, **banning DOCTYPE entirely may be incompatible**, yet unrestricted entity resolution must still not be enabled.

Alternative design includes: an XML parser with strict limits, a resolver allowing only **internal DTDs/schemas pinned by hash/version**, no network access, no attacker-supplied URIs, and restricted file permissions. Test both **allowlisted resources being permitted** and **any URI outside the allowlist being denied**. Allowing DTDs must be expressed through a specific contract, never arbitrary `resolve_entities=True`.

### 6.2. Disabling one feature does not automatically disable all features

Some libraries have separate flags for:

- DTD declarations.
- External general entities.
- External parameter entities.
- External DTD loading.
- XInclude.
- XML schema imports/includes.
- XSLT external document/stylesheet access.
- Entity expansion limits.

Never assume one flag replaces every layer; verify against the **exact provider/version/parser type**.

## 7. Minimum test matrix

| Test Input | Expected under DTD-deny Policy | Key Assertion |
| --- | --- | --- |
| Simple XML | Accept | Accurate data |
| XML with `&amp;` | Accept | Standard entity decoded |
| DOCTYPE + harmless internal entity | Reject | No XML tree or business calls |
| DOCTYPE SYSTEM fake URI | Reject | No resolver/network activity |
| DOCTYPE PUBLIC + system URI | Reject | No external DTD fetch |
| External general entity fake URI | Reject | No file/network access |
| External parameter entity in DTD | Reject | No resource access |
| Undefined entity | Controlled rejection | No stack/path leak |
| Small nested entity expansion | Reject due to DTD | No expansion |
| Malformed XML | Reject | No side effects |
| Unsupported encoding declaration | Reject per contract | No parser confusion |
| Oversized XML | Reject at ingress | No unbounded RAM read |
| Deeply nested XML | Reject/limit | Bounded CPU/stack |
| XML with XInclude | Treat as data/reject per policy | No external include |
| External XSD `schemaLocation` | Do not fetch externally | No external schema fetch |
| XSLT import/document reference | Do not fetch externally | Processor access policy enforced |
| SOAP/SAML parser wrapper | Per profile | No bypass of secure parser |
| Worker reparsing stored XML | Same policy as API | No second-order access |

### 7.1. Test the success path too

An "ultra-secure" parser configuration that cannot parse normal XML allowed by the contract can break the system. At minimum, include fixtures for `<doc>hello</doc>`, escaped ampersands, UTF-8 Vietnamese text, valid attributes, and normal size limits.

### 7.2. Error tests must not succeed silently

If the resolver is denied yet the controller returns `200 OK` with missing data or continues partial imports, the test must fail when the contract requires atomic rejection. The returned response must accurately state that parsing failed.

### 7.3. Test fail-open configuration

Some APIs throw an exception when a security feature is unsupported. Code like `catch(Exception) { /* ignore */ }` followed by continuing to parse can reintroduce XXE. Injecting/mocking a parser factory that reports "unsupported feature" must test that **startup fails or parsing is denied**, never falling back to defaults.

## 8. Designing safe test fixtures

A fixture set should have **non-sensitive content**, small size, and deterministic outcomes.

### 8.1. Normal XML

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<doc>
  <title>Kiểm thử XML an toàn</title>
  <note>Tom &amp; Jerry</note>
</doc>
~~~

Expected: parser returns exact title and note; external resolver is not invoked.

### 8.2. Harmless internal DTD

~~~xml
<!DOCTYPE doc [
  <!ENTITY sample "SAFE_INTERNAL_ENTITY_MARKER">
]>
<doc>&sample;</doc>
~~~

If policy prohibits DTDs, this must be rejected even though the entity is only text; this is evidence testing **DOCTYPE policy**, not simulating a file read.

### 8.3. External DTD with a fake URI

~~~xml
<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/unused.dtd">
<doc>hello</doc>
~~~

Expected: rejected **before any attempt** reaches the resolver or network. Run the test in an isolated environment; do not rely solely on DNS/egress failing for `.invalid` as the only assertion.

### 8.4. External general entity with a fake URI

~~~xml
<!DOCTYPE doc [
  <!ENTITY ext SYSTEM "https://xxe-test.invalid/unused.txt">
]>
<doc>&ext;</doc>
~~~

Use this fixture **only against a parser designed to reject it** and inside a sandbox with blocked network/fake resolver. Do not modify the URI to point to real files or private services.

### 8.5. External parameter entity

~~~xml
<!DOCTYPE doc [
  <!ENTITY % param SYSTEM "https://xxe-test.invalid/unused.ent">
  %param;
]>
<doc>hello</doc>
~~~

A DTD-deny policy must reject the whole document rather than merely checking "did external data appear in the body?". When business requirements allow DTDs, test that the resolver denies external parameter entities separately.

### 8.6. Probing with a sentinel

Use a **fake** string in a test-only fixture, such as `TEST_XXE_SENTINEL_DO_NOT_EXPOSE`, and assert it does not appear in the HTTP body, response headers, generated artifacts, or public logs. Testing that content does not appear is only an additional layer; **zero external resolution** is the stronger condition.

## 9. Unit testing parser factories vs. endpoint testing

Unit tests verify that the parser function returns results or exceptions for an XML string. Endpoint tests verify the entire transport flow.

~~~mermaid
flowchart TD
    A["Secure XML parser factory"] --> B["Unit: normal XML parses"]
    A --> C["Unit: DTD rejected"]
    A --> D["Unit: resolver denied"]
    E["HTTP controller / SOAP middleware"] --> F["Integration: correct factory used"]
    F --> G["Integration: no outbound I/O"]
    F --> H["Integration: no DB/job effects"]
    F --> I["Integration: safe HTTP error"]
    J["Queue / storage reparse"] --> K["Consumer integration tests"]
~~~

### 9.1. Why test the factory?

If you only test a properly configured `parseXml` helper while the HTTP controller calls a different parser with defaults, unit tests pass while the vulnerability remains. Testing the factory ensures **every call site uses the same secure entrypoint**.

### 9.2. Do not mock the parser under test itself

To test XXE at the parser layer, you must invoke the **real parser**. A mock parser that always returns `<doc/>` proves nothing about feature flags. Faking **external resolvers/network/file access** is appropriate to verify zero calls while still executing the real parser library.

### 9.3. Provider-specific behavior

In Java, the same JAXP interfaces can use different underlying providers. In Python, `xml.etree` and `lxml` behave differently. In .NET, `XmlReader` and other processors have distinct options. The test suite must run against the **exact deployed library/provider and version**.

## 10. How to assert "no external access"?

Three levels of evidence:

1. **Configuration:** feature flags/attributes and resolver policy are set to deny.
2. **Parser behavior:** fixtures with external references are rejected; the fake resolver is not called.
3. **System behavior:** container/test sandbox blocks network egress and files outside root; integration tests observe zero outbound calls, artifacts, or leaks.

### 10.1. Do not rely on an HTTP timeout

If the parser attempts an outbound connection and times out, that proves an external request **was attempted**, not that defense succeeded. A test waiting on timeouts can be slow and flaky while depending on DNS/network behavior.

### 10.2. Controlled resolver

A fake XML resolver can:

- Record every time the parser requests a system/public ID.
- Deny all IDs by default.
- Return **test-only** content for allowlisted fixtures if business logic genuinely requires DTDs.
- Never open real files or send real HTTP requests.

If policy completely forbids DOCTYPE, **the resolver should not even be called**; if it is called and then denied, that signals a need to evaluate parser configuration and the security contract.

### 10.3. Network interception

When testing a library that does not support resolver callbacks, run the process in an isolated test environment, block outbound traffic, and monitor attempted egress. Avoid using public canary endpoints or trying to exfiltrate real data externally.

### 10.4. File-system boundaries

You may create a test-only file in a temporary directory with minimal permissions, but **never run an insecure parser against paths to sensitive documents or real OS files**. Block file access outside the sandbox; marker contents used to test leaks must be dummy data.

## 11. Python: defusedxml for parsing untrusted XML

Python has multiple XML APIs. For untrusted XML input, the **defusedxml** library provides wrappers designed to reject dangerous XML features. In this example, the policy is **ban DOCTYPE completely**, with no external resolution needed.

~~~python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

MAX_XML_BYTES = 64 * 1024

class InvalidXml(ValueError):
    pass

def parse_report_xml(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise InvalidXml("INVALID_TYPE")

    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise InvalidXml("INVALID_SIZE")

    try:
        return SafeET.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException as exc:
        raise InvalidXml("DISALLOWED_XML_FEATURE") from exc
    except SafeET.ParseError as exc:
        raise InvalidXml("MALFORMED_XML") from exc
~~~

### 11.1. Policies in the snippet

- `forbid_dtd=True`: rejects documents containing DOCTYPE.
- `forbid_entities=True`: rejects entity definitions per policy.
- `forbid_external=True`: disallows external entity references.
- `MAX_XML_BYTES` enforces a bound on bytes **already passed to the function**, not replacing an HTTP streaming body-size limit.
- Public responses should map `InvalidXml` to fixed error codes without exposing raw `str(exc)` externally.

### 11.2. defusedxml does not replace system-wide limits

The parser still consumes memory/CPU for very large XML, deeply nested elements, or attribute-heavy payloads. Input byte caps, depth/node budgets tailored to the workload, timeouts, and resource policies are still required at the appropriate entrypoint.

### 11.3. Versions and APIs must be pinned

The example uses a common `defusedxml` structure, but **behavior/exceptions must be verified on the pinned dependency version**. Do not assume every Python XML library offers equivalent protection by default.

## 12. Pytest: positive/negative cases for defusedxml

Assuming `parse_report_xml` and `InvalidXml` are imported into the test module:

~~~python
import pytest

def test_plain_xml_parses():
    root = parse_report_xml(
        b"<report><format>pdf</format></report>"
    )

    assert root.tag == "report"
    assert root.findtext("format") == "pdf"


def test_predefined_xml_entity_is_allowed():
    root = parse_report_xml(
        b"<report><title>Tom &amp; Jerry</title></report>"
    )

    assert root.findtext("title") == "Tom & Jerry"


@pytest.mark.parametrize(
    ("document", "expected_code"),
    [
        (
            b'<!DOCTYPE report><report/>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report ['
            b'<!ENTITY sample "SAFE">'
            b']><report>&sample;</report>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report SYSTEM '
            b'"https://xxe-test.invalid/unused.dtd">'
            b'<report/>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report ['
            b'<!ENTITY ext SYSTEM '
            b'"https://xxe-test.invalid/unused.txt">'
            b']><report>&ext;</report>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<report><unclosed></report>',
            "MALFORMED_XML",
        ),
    ],
)
def test_bad_xml_fails_closed(document, expected_code):
    with pytest.raises(InvalidXml) as error:
        parse_report_xml(document)

    assert str(error.value) == expected_code


def test_xml_byte_budget():
    huge = b"<report>" + b"a" * (64 * 1024) + b"</report>"

    with pytest.raises(InvalidXml, match="INVALID_SIZE"):
        parse_report_xml(huge)
~~~

These are **test examples**, not results executed during authoring. This test does not replace transport-level size enforcement or a network sandbox.

### 12.1. Malformed XML tests do not replace XXE tests

A parse error may stem from broken syntax rather than the parser disabling external entities. Therefore, **well-formed** DOCTYPE fixtures and assertions checking the exact `DISALLOWED_XML_FEATURE` error are necessary.

### 12.2. Test that the parser does not leak raw errors

The parse function maps exceptions to fixed codes; the API error mapper also needs separate tests: never send raw parser exceptions, paths, entity URIs, connection details, or stack traces in HTTP bodies/headers.

## 13. Python lxml: configuring the parser feature by feature

With **lxml** (based on libxml2), avoid enabling DTD loading, entity resolution, or network access for untrusted input. An illustrative factory:

~~~python
from lxml import etree

class DenyAllResolver(etree.Resolver):
    def resolve(self, system_url, public_id, context):
        raise ValueError("XML_EXTERNAL_RESOURCE_DENIED")

def make_secure_lxml_parser():
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        dtd_validation=False,
        attribute_defaults=False,
        huge_tree=False,
    )
    parser.resolvers.add(DenyAllResolver())
    return parser

def parse_with_lxml(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise ValueError("INVALID_TYPE")
    if len(xml_bytes) == 0 or len(xml_bytes) > 65536:
        raise ValueError("INVALID_SIZE")

    return etree.fromstring(
        xml_bytes,
        parser=make_secure_lxml_parser(),
    )
~~~

**This configuration restricts resource resolution; it does not mean automatically rejecting every DOCTYPE declaration.** If the contract requires banning DOCTYPE completely, you need a parser/wrapper that enforces DOCTYPE checks per proper XML grammar, or use an API like `defusedxml` with `forbid_dtd=True`. **Do not search for DOCTYPE using simple regex on raw bytes** as a "prohibition control" because XML has its own encodings, comments, and parser semantics.

### 13.1. `no_network=True` does not mean "no files"

The `no_network` flag only targets network access; **do not assume it blocks all file URIs**. `load_dtd=False` and `resolve_entities=False` disable those respective processing paths, while a deny-all resolver and sandbox/file permissions provide defense in depth.

### 13.2. Do not use `huge_tree=True` for external data without justification

`huge_tree` relaxes protective limits in libxml2/lxml. Test with clear input size/depth policies and do not enable it just to bypass parse errors on huge XML inputs.

### 13.3. XInclude must be evaluated independently

An XML tree containing XInclude elements may remain unresolved at parse time. If code later invokes processing such as `tree.xinclude()` or an equivalent feature, it can open resource references under a different policy. Tests must cover the **entire transform pipeline**, not just `etree.fromstring`.


## 14. Java DOM/JAXP: fail-closed configuration before parsing

In Java, `DocumentBuilderFactory` creates DOM parsers. The factory/API name **does not guarantee XXE-safe configuration** if the provider changes or the application explicitly enables external resolution.

Example factory for XML **not requiring DTDs**:

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class SecureDomXml {
    private SecureDomXml() {}

    public static DocumentBuilder newBuilder() throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Fail if the provider does not support a required security flag.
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
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "EXTERNAL_XML_RESOURCE_DENIED"
            );
        });
        return builder;
    }

    public static Document parse(String xml) throws Exception {
        InputSource source = new InputSource(
            new StringReader(xml)
        );
        return newBuilder().parse(source);
    }
}
~~~

### 14.1. Multiple layers of protection are not redundant

- `disallow-doctype-decl`: prohibits DOCTYPE declarations (when supported by the provider).
- `external-general-entities=false` and `external-parameter-entities=false`: additional defense if DTD handling is enabled on another code path.
- `load-external-dtd=false`: disables automatic fetching of external DTDs.
- `setXIncludeAware(false)`: disables XInclude on the factory.
- `ACCESS_EXTERNAL_DTD=""` and `ACCESS_EXTERNAL_SCHEMA=""`: restricts external protocols via JAXP security properties on compliant providers.
- `FEATURE_SECURE_PROCESSING`: enables implementation-specific processing limits, **does not replace all flags**.
- `EntityResolver`: denies any external resolution request.
- `setExpandEntityReferences(false)`: affects DOM entity-reference expansion semantics, **must not be treated as the sole XXE mitigation**.

### 14.2. Unsupported security settings must fail closed

A provider may not support a given feature or attribute. **Do not catch and ignore**:

~~~java
// ANTI-PATTERN: falls back to parser defaults.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Ignoring and continuing to parse is dangerous.
}
~~~

Depending on the environment, this error can be caught at startup/DI initialization to refuse launching the XML-processing feature. Test configuration failures using a fake factory/provider or deployment bootstrap tests: **there must be no fallback path to an unprotected factory**.

### 14.3. Do not assume all JAXP providers support the same features

When switching JVMs, vendors, or parser providers, feature URIs, supported properties, and exception types can change. Do not silently relax the policy "to make parsing work"; check the documentation and write **provider-specific regression tests**.

## 15. JUnit 5: test the real Java parser, do not mock the DOM tree

Example unit tests for `SecureDomXml` from section 14:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SecureDomXmlTest {
    @Test
    void parsesNormalXml() throws Exception {
        Document document = SecureDomXml.parse(
            "<doc><title>Safe &amp; sound</title></doc>"
        );
        assertEquals(
            "Safe & sound",
            document.getDocumentElement()
                .getElementsByTagName("title")
                .item(0)
                .getTextContent()
        );
    }

    @Test
    void rejectsHarmlessInternalDoctype() {
        String xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY sample 'SAFE_MARKER'>"
            + "]><doc>&sample;</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalDtdWithoutResolution() {
        String xml =
            "<!DOCTYPE doc SYSTEM "
            + "'https://xxe-test.invalid/unused.dtd'>"
            + "<doc>hello</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalGeneralEntity() {
        String xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY ext SYSTEM "
            + "'https://xxe-test.invalid/unused.txt'>"
            + "]><doc>&ext;</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }
}
~~~

### 15.1. `assertThrows` is a starting point, not the whole test

The tests above verify that **DOCTYPE is rejected according to parser behavior**. For stronger tests, verify:

- The exception matches the expected parse/security error rather than a `NullPointerException` or accidental misconfiguration.
- The fake resolver **is not called** if the contract prohibits DOCTYPE prior to resolution.
- No network/file access occurs inside the sandbox.
- No XML tree or business result is produced.
- The public error mapper does not leak raw system identifiers or stack traces to the client.

### 15.2. Tests must not accidentally become DNS checks

An `assertThrows` assertion might pass because DNS fails to resolve or a request times out after the parser **already attempted external access**. Therefore, **egress restrictions and observing resolver attempts** are critical for integration tests. With `.invalid` fixtures, do not treat "non-existent domain" as the sole proof.

### 15.3. Do not run tests against live services

Tests must run against local parsers, dummy test data, and zero real credentials or resources. Public endpoints or metadata services are likewise unnecessary to test external resolution.

## 16. Java SAX: handler/event APIs must also prohibit DTDs

An application that consumes SAX events instead of DOM can still suffer from XXE if the parser permits external entities.

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.XMLReader;
import org.xml.sax.SAXException;

public final class SecureSaxXml {
    public static XMLReader newReader() throws Exception {
        SAXParserFactory factory =
            SAXParserFactory.newInstance();

        factory.setNamespaceAware(true);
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
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        XMLReader reader = factory
            .newSAXParser()
            .getXMLReader();

        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "EXTERNAL_XML_RESOURCE_DENIED"
            );
        });
        return reader;
    }
}
~~~

**Test separately** using a `ContentHandler` that records events and a fake resolver that records attempted loads. Do not infer that hardening `DocumentBuilderFactory` automatically hardens `SAXParserFactory`.

### 16.1. SAX features can vary by provider

If a security feature is unsupported, the factory must fail closed or switch to a vetted provider. You can also set JAXP external access properties on `XMLReader` where supported by the implementation, but **do not rely on them as the sole layer**.

### 16.2. An EntityResolver returning empty content is a different policy

Some applications return an empty stream for external entities, making parsing "succeed" with missing data. If the contract requires **rejecting DTDs completely**, returning empty content is insufficient: it masks the fact that input contained disallowed structures and can cause unexpected behavior. Explicitly test for **rejection**.

## 17. Java StAX: checking XMLInputFactory

StAX is an event/pull parser commonly used in streams, SOAP, and message consumers. Illustrative configuration:

~~~java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

public final class SecureStaxXml {
    public static XMLInputFactory newFactory() {
        XMLInputFactory factory =
            XMLInputFactory.newFactory();

        // Fail if the provider lacks mandatory support.
        factory.setProperty(
            XMLInputFactory.SUPPORT_DTD,
            Boolean.FALSE
        );
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );

        factory.setXMLResolver(
            (publicID, systemID, baseURI, namespace) -> {
                throw new XMLStreamException(
                    "EXTERNAL_XML_RESOURCE_DENIED"
                );
            }
        );
        return factory;
    }
}
~~~

### 17.1. Testing provider behavior

- Plain XML produces expected events.
- DOCTYPE is rejected or unsupported according to explicit policy.
- External DTDs are not loaded.
- External general/parameter entities are not resolved.
- The resolver is not invoked on early-rejected input.
- Stream reading enforces deadlines and byte budgets.

**Warning:** support for `ACCESS_EXTERNAL_DTD` and certain StAX flags can vary across implementations. If a mandatory property is rejected, **do not fall back to the default StAX parser**. The configuration above must be verified on the real provider and version.

### 17.2. Do not treat `IS_SUPPORTING_EXTERNAL_ENTITIES=false` as sufficient

If `SUPPORT_DTD=true`, the parser may still process DTDs, internal entities, or external declarations depending on implementation behavior. For untrusted XML not requiring DTDs, test **DTD denial** and **zero I/O**, rather than merely asserting that a single property was set.

## 18. Java XML schema validation: imports/includes are a separate access path

An application may parse XML safely and subsequently validate it with **XML Schema (XSD)** containing `include`/`import` or references to external resources.

Example configuration restricting external access:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Schema;

public final class SecureSchemaFactory {
    public static SchemaFactory newFactory()
        throws Exception {

        SchemaFactory factory =
            SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI
            );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA,
            ""
        );
        return factory;
    }
}
~~~

**`SchemaFactory` has its own parser/resource policy** and does not inherit settings from the DOM parser by default. When creating `Schema` and `Validator` instances, review the corresponding properties/resolvers on the actual objects used. If schema imports are needed, map them to an **allowlisted internal catalog** instead of arbitrary URIs.

### 18.1. Testing XSD policy

- Trusted schemas without includes/imports still compile and validate valid documents.
- Schemas or XML referencing external URIs use only fake IDs in tests and generate no requests.
- External DTD/schema URIs are not resolved.
- If a catalog permits an internal schema, test only exact known mappings.
- Unknown external imports must be rejected without falling back to network fetches.

### 18.2. `xsi:schemaLocation` is not automatically a fetch instruction in every parser

An XML document containing an `xsi:schemaLocation` attribute does not necessarily cause a network request **if the application does not enable corresponding validation/resolution**. Tests must inspect the actual processor rather than assuming every occurrence of this attribute constitutes XXE.

### 18.3. Do not let clients choose XSDs themselves

Unless business requirements include user-uploaded schemas, XML input must not decide schema/DTD paths. The server selects trusted, versioned schemas, verifies ownership, and restricts resource loads.

## 19. Java XSLT: import/include/document access must be restricted

XSLT transforms can resolve URIs to external stylesheets or documents in some processors. **Disabling DTDs in the XML parser does not automatically disable XSLT resource access**.

Example restricted `TransformerFactory`:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

public final class SecureXslt {
    public static TransformerFactory newFactory()
        throws Exception {

        TransformerFactory factory =
            TransformerFactory.newInstance();

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET,
            ""
        );
        return factory;
    }
}
~~~

### 19.1. XSLT test matrix

- Trusted inline stylesheets transform static XML into expected output.
- Stylesheets containing external `xsl:import`/`xsl:include` are denied unless permitted by policy.
- `document()` or external document access mechanisms cannot exceed the allowlist.
- XML input is also parsed via a secure parser/source.
- Output does not leak paths/stacks/XML internals when transformation fails.
- The transformer provider/runtime does not silently ignore unsupported properties.

### 19.2. Trusted stylesheets are an independent requirement

Do not accept XSLT source from users and compile it under server privileges unless explicitly required by the domain. XSLT source can evaluate syntax and access resources depending on the engine; maintain a trusted stylesheet registry and resource policy.

### 19.3. Safe Catalog/URIResolver

If internal includes are needed by business logic, build a `URIResolver` restricting resources by code-determined ID/catalog rather than user-supplied relative paths or URLs. Test path traversal outside root, alternate schemes, redirects, and aliases in the target environment.

## 20. .NET: XmlReaderSettings and behavioral testing

In .NET, an `XmlReader` can be created with a DTD-prohibition policy:

~~~csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXml
{
    public static string ReadRootName(string xml)
    {
        if (xml is null || xml.Length == 0 ||
            xml.Length > 65536)
        {
            throw new ArgumentException("INVALID_SIZE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100000,
            MaxCharactersFromEntities = 0,
        };

        using var textReader = new StringReader(xml);
        using var reader = XmlReader.Create(
            textReader, settings
        );

        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                return reader.Name;
            }
        }

        throw new XmlException("EMPTY_XML");
    }
}
~~~

### 20.1. Configuration points

- `DtdProcessing.Prohibit`: the parser must throw when encountering DOCTYPE.
- `XmlResolver=null`: disables resolving external resources through the reader.
- `MaxCharactersInDocument` and `MaxCharactersFromEntities` help constrain resources at the XML reader level.
- Byte-size limits are still needed at the network/HTTP entrypoint; `string.Length` measures UTF-16 code units, not bytes.
- If using `XmlDocument`, `XDocument`, or an XSLT processor, verify that they **receive data from a safe reader/proper configuration** rather than opening new parser defaults.

### 20.2. Illustrative xUnit test

~~~csharp
using System;
using System.Xml;
using Xunit;

public class SecureXmlTests
{
    [Fact]
    public void ParsesPlainXml()
    {
        var name = SecureXml.ReadRootName(
            "<doc><title>Safe</title></doc>"
        );
        Assert.Equal("doc", name);
    }

    [Fact]
    public void RejectsDoctype()
    {
        var xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY sample 'SAFE_MARKER'>"
            + "]><doc>&sample;</doc>";

        Assert.Throws<XmlException>(
            () => SecureXml.ReadRootName(xml)
        );
    }
}
~~~

These tests require the actual runtime and configuration; do not assume all .NET versions handle entities/DTDs identically. Any parser other than `XmlReader` requires its own regression tests.

### 20.3. Resource bounds do not solve every DoS

XML can contain large numbers of nodes/attributes or deeply nested elements that consume CPU/memory in post-parse domain handlers. Add appropriate node/depth limits, timeouts, streaming policies, and quotas.

## 21. JavaScript/Node.js: choose parsers by behavior, not library name

Node.js has many XML parser packages; support for DTDs, external entity resolution, XInclude, and entity expansion varies by **package/version/options**. Never claim all JS parsers are vulnerable to XXE by default or safe by default.

### 21.1. Test against the contract instead of guessing defaults

Create a `parseUserXml(bytes)` wrapper using only one approved parser and enforcing policy:

~~~text
parseUserXml(bytes):
  enforce byte budget
  decode with fixed encoding policy
  use reviewed XML parser/options
  disallow DTD/external entities
  validate expected document schema
  return typed DTO
  no external file/network access
~~~

The snippet above is **pseudocode**, not a specific package API.

### 21.2. Node tests can use fake resolvers

If the package exposes a resolver callback, block all external lookups and assert zero calls. If the package lacks a resolver or only parses content without DTD support, tests must still **verify actual behavior**: normal fixtures, DOCTYPE, external URIs, and resource limits; do not assume greater safety simply because no resolver API is visible.

### 21.3. XML generated by JavaScript also needs encoding

When generating XML responses, text such as `Tom & Jerry` must be serialized properly as `&amp;`. That is **XML output escaping**, distinct from disabling external entity resolution in an input parser.

## 22. Go encoding/xml: lacks an external entity resolver like some other libraries

Go's `encoding/xml` processes XML with its own API and **does not automatically perform external entity fetching like XML parsers with DTD resolvers enabled**. Nevertheless, test **DOCTYPE/Directive** policies, size limits, and structure checks, especially if the application passes data to another library or external XML/XSLT processor.

An illustrative wrapper rejecting all `xml.Directive` tokens, including DOCTYPE:

~~~go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const MaxXMLBytes = 65536

func ParseNoDirective(raw []byte) error {
    if len(raw) == 0 || len(raw) > MaxXMLBytes {
        return errors.New("INVALID_SIZE")
    }

    decoder := xml.NewDecoder(bytes.NewReader(raw))
    decoder.Strict = true

    for {
        token, err := decoder.Token()
        if err == io.EOF {
            return nil
        }
        if err != nil {
            return errors.New("MALFORMED_XML")
        }

        switch token.(type) {
        case xml.Directive:
            return errors.New("DISALLOWED_XML_DIRECTIVE")
        }
    }
}
~~~

### 22.1. Limitations of the Go example

- `xml.Directive` covers directives disallowed by this policy; if business logic requires different handling, design a tailored parser contract.
- The function only scans the token stream and does not enforce full document schema, unique root, or domain types. `encoding/xml` handles syntax, while schema/domain validators must verify post-parse structure.
- The input is `[]byte` already in memory, so **HTTP stream budgets** must be enforced earlier.
- Do not use this wrapper as an excuse to skip testing other SVG/XSLT/Office XML conversion libraries in the same service.

### 22.2. Go test

~~~go
package xmlsafe

import "testing"

func TestNoDirective(t *testing.T) {
    tests := []struct{
        name string
        input string
        wantErr bool
    }{
        {
            "simple",
            "<doc>Hello</doc>",
            false,
        },
        {
            "internal doctype",
            "<!DOCTYPE doc [<!ENTITY x 'text'>]>" +
              "<doc>&x;</doc>",
            true,
        },
        {
            "external doctype",
            "<!DOCTYPE doc SYSTEM " +
              "'https://xxe-test.invalid/unused.dtd'>" +
              "<doc/>",
            true,
        },
    }

    for _, tc := range tests {
        t.Run(tc.name, func(t *testing.T) {
            err := ParseNoDirective([]byte(tc.input))
            if (err != nil) != tc.wantErr {
                t.Fatalf("err=%v wantErr=%v", err, tc.wantErr)
            }
        })
    }
}
~~~

## 23. XML expansion DoS: test within limits, do not build a real "bomb"

XML entity expansion can produce output far larger than the input if a parser permits nested/repeated entity definitions and references. This is a form of **resource exhaustion** often taught alongside XXE, though **not identical** to external file/network resolution.

### 23.1. Under a DTD-deny policy

Only a tiny DOCTYPE fixture is needed:

~~~xml
<!DOCTYPE doc [
  <!ENTITY a "hello">
  <!ENTITY b "&a;&a;">
]>
<doc>&b;</doc>
~~~

Expected: **reject DOCTYPE immediately** prior to expansion. There is no need to generate millions of entities or hang CI just to prove DTDs are disabled.

### 23.2. If business logic permits internal DTDs

Verify limits on:

- Number of entity declarations/references.
- Total expanded characters.
- Expansion depth and XML nesting depth.
- Number of elements/attributes.
- Parse time and memory cap.
- Total bytes before/after parsing.
- Fail-closed behavior when budgets are exceeded.

Heavy tests must run inside an **isolated performance sandbox** with timeouts/process kills and no real data.

### 23.3. Do not use a regex to filter entity bombs

DTD/XML supports multiple encodings, escaping rules, and grammar features. Regex on raw XML does not replace parser limits or feature flags; incorrect filtering can occur **before** the parser establishes its trust boundary.

## 24. XInclude: an XML element may remain dormant until processed

A document may contain:

~~~xml
<doc xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="https://xxe-test.invalid/unused.txt"
    parse="text"/>
</doc>
~~~

In many APIs, normal XML parsing simply returns a `xi:include` element **without fetching the URI**. The risk appears when the application or a library later invokes an **XInclude processor**.

### 24.1. Tests must follow the pipeline

- Parsing XML causes no external access.
- If business logic forbids XInclude, DOM/schema validation rejects `xi:include` or never calls the processor.
- If XInclude is needed in a trusted workflow, the resolver permits only known internal resources.
- Unit/integration tests cover **the exact XInclude invocation step**, not just factory flags.
- URIs outside the allowed scheme/origin/allowlist are denied before fetching.
- A failed include must not result in partial rendering/publishing contrary to contract.

### 24.2. XInclude differs from DTD-based XXE

Prohibiting DOCTYPE may **not prevent XInclude** if a separate processor is enabled. Therefore, the test matrix must have a dedicated row for XInclude.

## 25. SVG, SOAP, SAML, and packaged XML documents

### 25.1. SVG

SVG is an XML format that can reference external images, fonts, or links depending on the renderer and embedding method. An SVG validator must enforce XML parser policy, **SVG/HTML sanitization**, resource loading rules, and output Content-Type — especially when SVGs are converted by tools with file/network access.

Testing:

- DOCTYPE/external entities are rejected.
- External resource references are restricted per SVG policy.
- The sanitizer does not retain scripts/active content outside the contract.
- Files are not published before scanning/validation.
- Renderers execute in a sandbox with minimal file and network privileges.

### 25.2. SOAP

A SOAP framework may parse the envelope before reaching the handler. Test against the **real SOAP pipeline** to ensure parsers, validators, and fault serializers are safe. A hardened JSON controller does not prove SOAP middleware is safe.

### 25.3. SAML

SAML uses XML, but issues around signature validation, canonicalization, reference selection, and authorization **differ from XXE**. XXE tests verify only the XML parser/resource boundary; a SAML implementation must also validate signatures, audience, issuer, timestamps, and assertion selection per the protocol. Do not treat "XXE tests pass" as proof that SAML is secure.

### 25.4. Office/OOXML and ZIP containers

A `.docx`/`.xlsx` file can contain many XML parts. The parser for **each part** needs an appropriate policy; add archive size/depth/entry-path checks to prevent ZIP bombs and path traversal. Do not trust filename extensions or claimed MIME types as proof of safe content.

### 25.5. XML-to-PDF / image conversion

Server-side converters may hold filesystem/network privileges and load external resources via XML/CSS/SVG. Beyond XXE, test URL/SSRF policies, process sandboxes, size/time limits, and artifact cleanup. Never run real converters on untrusted external URIs on hosts holding sensitive data.

## 26. Stored XML and second-order XXE

An XML document may be uploaded and stored unparsed, then later parsed by a **worker** or export service under different conditions:

~~~text
Upload service:
  validate filename/MIME
  -> store XML bytes

Background worker:
  -> load XML from DB/storage
  -> parse with default parser
  -> generate report
~~~

The upload endpoint might not suffer from immediate XXE, while the worker hits XXE later. Testing must locate **every parse site**:

1. Upload validation.
2. Queue consumers.
3. Scheduled imports/exports.
4. Database reparsing.
5. Preview/render services.
6. Third-party conversion libraries.

### 26.1. "Validated at upload" may not be enough

If only metadata is checked before storing raw XML, the worker still receives untrusted XML. Even if XML was parsed once, later transformations/imports or another processor may enable external features. Each consumer must uphold its own security contract.

### 26.2. Version drift

A newer producer version adds XML features or a worker upgrades a library with different defaults. Queue event schemas and parser library versions require **compatibility/regression tests**; do not quietly drop security policy just to "re-read legacy data".

### 26.3. Do not partially publish on parse errors

If a worker created a job/artifact before detecting DOCTYPE, tests must check cleanup, idempotency, outbox/DB transactions, and confirm unverified files/reports are not published.


## 27. Unit test: "resolver is never called"

One of the strongest assertions is **zero external-resolution attempts** when policy forbids DTDs. This differs from "resolver was called and then threw". In tests, a spy/fake resolver can count invocations.

### 27.1. General pattern

~~~text
Given:
  secure XML parser with DTD disabled
  resolver spy counting resolution attempts
  XML containing DOCTYPE SYSTEM with fake URI

When:
  parse XML

Then:
  parse is rejected with a controlled security error
  resolver.attempts == 0
  outbound_http_calls == 0
  local_file_reads == 0
  no domain objects or side effects created
~~~

Depending on the parser, when DTDs are disabled, implementations typically fail before invoking the resolver; preserve that behavior as a regression check.

### 27.2. When a legitimate DTD catalog exists

Business requirements may permit a DTD **deployed alongside the application**. Here the spy may be called **at most once for an allowlisted ID**, but must never fetch arbitrary URIs externally. Test:

- Only known public/system IDs resolve to an in-memory catalog entry.
- Unknown IDs are rejected.
- No fallback to file/network access.
- Aliases, relative paths, or alternate URI schemes cannot bypass the allowlist.
- Catalog contents are version- and hash-pinned per policy.

### 27.3. Do not test only a single resolver method

A pipeline might use distinct parser resolvers, schema resolvers, and XSLT URI resolvers. Test **all potential dereference points** in your inventory, not just one callback.

### 27.4. Do not disable networking in a mock and claim zero access attempts

A mocked HTTP client that returns an error while still being called represents an **attempted access**. When prohibited by policy, assert **zero calls** to the client. OS/network sandbox egress denial serves as a second layer if the library has alternative access paths bypassing the mocked client.

## 28. Integration test: XML HTTP endpoint

Suppose a service exposes:

~~~text
POST /api/reports/import
Content-Type: application/xml
Authorization: Bearer <test-token>
Body: XML report document
~~~

A test through the real HTTP entrypoint should check:

| Input | Expected Response | Side Effects |
| --- | --- | --- |
| Valid XML, valid schema, authorized actor | Accepted per contract | Correct data imported |
| Valid XML, invalid report ID | Validation error | Zero imports |
| Internal DOCTYPE | Controlled invalid XML | Zero imports |
| External DOCTYPE | Controlled invalid XML | No outbound request, zero imports |
| General/parameter entity | Controlled invalid XML | No resolver/network activity |
| Malformed XML | Controlled parse error | Zero imports |
| Wrong Content-Type | Unsupported media type per contract | Not misparsed |
| Oversized body | Resource-limit error | No business side effect |
| Excessively nested XML structure | Bounded rejection | No memory/CPU exhaustion |
| Unauthorized actor | Auth error per policy | Zero imports |
| Report belonging to another tenant | Not found/forbidden per policy | Zero imports |
| Parser dependency exception | Generic error | No raw stack/path |
| Repeated request/idempotency key | Policy-defined outcome | No duplicate imports beyond contract |

### 28.1. Verify the server actually uses the hardened parser

A unit test of `SecureDomXml.newBuilder()` can pass while a controller calls `DocumentBuilderFactory.newInstance()` elsewhere. Integration tests must invoke the **production route** or a test harness preserving middleware/DI wiring without substituting code paths.

### 28.2. Independently test "no external access" and "no import"

If the parser fails after creating a job or writing a DB row, the HTTP response may still be 4xx while side effects occurred. Inspect DB/outbox/artifact state before and after, not just status codes.

### 28.3. Media types and charsets

XML carries an encoding declaration and may be transported with a Content-Type charset. The parser needs a consistent encoding policy; test malformed/contradictory encodings against the API contract. Avoid decoding bytes to strings multiple times and parsing differently between gateway and backend.

### 28.4. Do not echo the XML document in errors

If a parser exception contains raw line/column info, a system identifier, or a document fragment, the error mapper must not return raw `str(exception)`. Use fixed public error codes and server-generated request IDs; redact sensitive data in private logs.

## 29. Error response testing for XXE

Example public API error:

~~~json
{
  "error": {
    "code": "INVALID_XML",
    "message": "The XML document is not supported.",
    "request_id": "req_72d1"
  }
}
~~~

This is an illustrative envelope. APIs using Problem Details, SOAP faults, GraphQL, or gRPC follow their own contracts.

### 29.1. Do not return external content through errors

Ensure public responses never contain:

- Local file paths or fake sentinels returned by a fake resolver.
- Internal hostnames, IPs, or service discovery names.
- Connection strings, credentials, or secret tokens.
- Raw DTDs or XML fragments containing PII.
- Java/Python/.NET stack traces and parser provider details.
- Raw URIs with query tokens or cookies.
- Debug objects from XML libraries.

### 29.2. XML parse errors can also contain untrusted bytes

XML tag names, attribute values, and DTD system identifiers are **untrusted data**. If the application concatenates them into HTML error pages, headers, or plaintext logs, XSS/CRLF/log injection can also occur. XML parsing failure does not turn them into safe text.

### 29.3. Do not mask XXE errors by faking "import succeeded"

A handler that catches all parser errors and returns 200 with empty data can lead to broken logic or silent partial imports. When input is rejected, preserve **failure semantics** and run no out-of-policy business actions.

### 29.4. Testing with synthetic sentinels

Place `TEST_XXE_SENTINEL_DO_NOT_EXPOSE` inside a fake resource or error fixture; assert that response bodies, headers, and log fields per policy do not contain the marker. Also assert **zero external resolution attempts**, because absence of response leaks does not rule out SSRF.

## 30. XML canonicalization and signatures do not replace XXE protection

Some XML standards use canonicalization (C14N) and digital signatures. **C14N is a canonical XML representation algorithm**, not a mechanism to disable external entities. Signature validation may execute **after an XML parser** or through a separate parser.

### 30.1. Risk of misaligned trust boundaries

~~~text
Raw XML
  -> parser A (safe) to verify signature
  -> parser B (unrestricted) to process data
~~~

Such a flow may be safe in parser A while XXE happens in parser B. Beyond XXE, signed XML also involves selecting the right element/reference to prevent signature wrapping; that is a **separate threat model** that must also be tested independently.

### 30.2. Test each parser instance

- Does the signature library instantiate its own parser or dereference external references?
- Does the application parser consume the **exact verified representation** or reparse raw bytes via a different factory?
- Do signature/canonicalization operations permit external resource retrieval outside policy?
- Does the domain service consume the verified signed element and verify actor/issuer/tenant?
- Are XML documents with DOCTYPE rejected **before** any external dereference?

### 30.3. Do not assume signed XML is automatically trusted

A valid signature from a partner authenticates the **source per protocol**, not authorization for the partner to read internal files or networks through your XML parser. XML input policies and authorization over references/business resources are still required.

## 31. XML parser differential and encoding testing

When gateways, middleware, applications, and workers use **different XML parsers**, identical bytes can be interpreted differently if parser options or encoding handling diverge.

### 31.1. Representation-based testing

- Normal UTF-8 XML.
- XML with valid encoding declarations per contract.
- XML byte-order marks (BOM) if supported.
- XML whose encoding declaration contradicts transport headers.
- Invalid UTF-8/surrogates or malformed character references.
- Internal/external DTDs across XML versions accepted by the parser.
- XML comments, whitespace, and processing instructions.
- Nested XML/attributes and namespace aliases.
- XML containing percent-encoded URIs in attributes when downstream processors parse URIs.

You do not need to invent parser-crashing payloads to test: the goal is that **no interpretation bypasses DOCTYPE/resource policy**.

### 31.2. Do not use regex byte-scans as primary defense

Checking UTF-8 bytes for `"<!DOCTYPE"` using `contains` is unreliable across XML encodings, comments, and grammar rules. A **parser configured to reject DOCTYPE** is the authority; if a pre-scan is used to optimize early rejection, treat it purely as defense in depth and test that it never replaces parser controls.

### 31.3. Avoid multiple unsafe parse passes

An XML request might be parsed for auditing, parsed to verify signatures, and parsed again for import. Every parse must enforce the secure policy; better yet, pass a **trusted parsed representation** matching the contract and avoid reparsing raw bytes.

## 32. Controlled property-based and fuzz testing

Unit tests with a handful of fixtures cover only part of the space. Property-based tests exercise many valid XML trees/strings and invalid variants.

### 32.1. Property: DTD-deny contract

Under a DTD-prohibition policy, any **well-formed** document containing a **DOCTYPE** must be rejected. In test generators, emit small DOCTYPEs with harmless internal entity names; no external file/network targets or large expansions are needed.

### 32.2. Property: round-trip text semantics

For normal XML without DTDs, generate text containing Unicode, ampersands, quotes, tabs, and whitespace, then serialize it using a **trusted XML serializer**. When parsed back, the text must preserve semantics per policy. This avoids "preventing XXE" by naively banning all special characters.

### 32.3. Property: bounded rejection

For XML exceeding max bytes, ingress/validators must reject early without invoking expensive parser passes. When testing parser depth/resource limits, run small boundary inputs with timeouts and size caps to protect CI.

### 32.4. Corpus regression

Whenever an XML input causes parser behavior to violate contract (such as after a library upgrade), retain a minimal fixture using dummy data, attach the expected outcome, and add it to regression tests.

### 32.5. Do not fuzz production

Parser fuzzing can trigger resource exhaustion, network activity, or crashes. Execute fuzzing only in authorized systems inside an egress-denied sandbox with process memory/time caps and zero sensitive data.

## 33. False positives and false negatives in XXE testing

### 33.1. False positive: DOCTYPE rejected because XML is malformed

A syntactically invalid fixture can cause an "assert throws" test to pass even when the parser still allows external entities on valid grammar. Use **well-formed** fixtures and assert the exact reason code/security exception specified by policy.

### 33.2. False negative: no leaked content observed

Even if the response does not return external entity content, the parser may still have performed SSRF. Network/filesystem observers or spies are required.

### 33.3. False negative: no DNS response

A failed DNS lookup does not make a parser safe. If the resolver attempted outbound access, that is already a violation when disallowed by policy.

### 33.4. False positive: test fixture domain sits in plain element text

If a URI sits inside element text or a comment, the parser may never treat it as an external reference. Tests must place the URI in the **exact XML feature being tested** (DOCTYPE, XInclude, XSD, XSLT) and confirm the parser exercises that code path.

### 33.5. False confidence: safe parser unit, unsafe renderer

A safe XML parser does not imply a safe PDF converter, XSLT processor, or SVG sanitizer. Each component has distinct resource-loading and syntax features.

### 33.6. False confidence: `no_network=True`

A setting blocking only networking may still allow local file URIs. Test file resolution inside a sandbox rather than treating network tests as complete coverage.

### 33.7. False confidence: entity expansion disabled

`setExpandEntityReferences(false)` or similar flags may affect return values without disabling external DTD loading, depending on the provider. DTD denial and external resolver controls must be tested independently.

### 33.8. False confidence: only one endpoint tested

An XML upload endpoint might skip immediate parsing while a background worker parses later. Inventorying all parse call sites is required for full coverage.

### 33.9. False confidence: HTTP 400 with side effects

A handler may create a job before the parser throws. Verify DB/outbox/filesystem/process/network state.

### 33.10. False confidence: tests not running production configuration

Framework or library test profiles may select a different parser provider than production. Pin versions and verify startup runtime policies.

## 34. Case study: multi-tenant XML invoice ingestion

Suppose an asset-management platform lets tenants upload XML invoices, then creates accounting records, emits queue events, and uses a worker to export PDF reports.

### 34.1. Risky legacy flow

~~~text
POST /invoices/upload
  -> read full XML into memory without limits
  -> default parser library
  -> extract invoice-number, total, tenant-id
  -> save invoice
  -> push queue message with raw XML
  -> worker reparses using a different XML parser
  -> run XML-to-PDF converter
~~~

Weaknesses:

1. Default parser may allow external entity/DTD resolution.
2. Upload can trigger SSRF/file reads **before** the app validates invoice fields.
3. `tenant-id` is read from XML instead of the trusted actor context.
4. Large XML or DTD expansion can exhaust resources.
5. Queue worker uses a different parser unverified by the API tests.
6. The PDF converter has independent network/file access.
7. Public errors may leak paths, system identifiers, or raw XML.
8. Jobs/events may be emitted before XML is fully accepted.

### 34.2. New design

~~~mermaid
flowchart TD
    A["Authenticated XML upload"] --> B["Request/byte budget"]
    B --> C["Secure parser: DTD disabled"]
    C --> D["XML document schema + field validation"]
    D --> E["Resolve tenant from auth context"]
    E --> F["Invoice authorization + domain rules"]
    F --> G["Transaction: invoice + outbox event"]
    G --> H["Worker loads typed invoice ID"]
    H --> I["Trusted PDF template + sandbox"]
    I --> J["Authorized artifact download"]
    C -->|DOCTYPE, malformed, oversized| K["Safe public error + cleanup"]
    C -. "No external resolution" .-> L["File/network denied"]
    M["Parser unit tests"] -.-> C
    N["Integration tests"] -.-> G
    O["Sandbox/resource tests"] -.-> I
~~~

### 34.3. Test fixtures

- **Good invoice:** XML without DTD, valid schema name/amount, authorized actor.
- **Internal entity:** small DOCTYPE with text marker; must be rejected.
- **External DTD/entity:** fake URIs in a resolver-denied sandbox; zero network/file calls.
- **Malformed XML:** parse error mapped to a fixed public code, no raw exceptions.
- **Oversized/nested:** byte/node/time limits enforced without unbounded full reads.
- **Cross-tenant:** valid schema referencing an invoice outside the tenant; authorization denies.
- **Stored XML:** if the worker still parses raw XML, run equivalent XXE tests on the worker.
- **PDF renderer:** external asset/style references outside policy are not fetched.
- **Retry:** repeated events/imports do not create duplicate invoices violating the idempotency contract.

### 34.4. Layered test plan

| Layer | Test | Required Outcome |
| --- | --- | --- |
| XML parser unit | Plain XML + DOCTYPE variants | Valid parsed, DTD denied |
| Resolver unit | Fake URI / allowed catalog | Zero unauthorized calls |
| Schema unit | Missing/unknown invoice fields | Strict validation |
| Auth policy unit | Actor tenant vs invoice reference | Correct denial |
| HTTP integration | Invalid XML upload | 4xx + zero business writes |
| Queue integration | Worker reparse if present | Safe parser or typed data |
| Egress/sandbox | Controlled external references | No outbound requests |
| Artifact integration | PDF converter failure | Cleanup, no unauthorized output |
| Error response | Fake secret sentinels | No stack/path/XML leaks |
| CI regression | Dependency/parser upgrade | Security behavior unchanged |

### 34.5. Acceptance evidence

A test checking "dummy file content did not appear" is **insufficient**. Acceptance requires **zero attempted external resolution**, no unintended invoices/outbox events, safe API error responses, and parser policies enforced across **every XML processing path**.

## 35. CI/CD pipeline for XXE regression

An effective strategy:

### 35.1. Pull request unit suite

- Test normal XML and predefined entities.
- Test rejection of DOCTYPE/internal/external declarations.
- Test that unsupported parser security features fail closed.
- Test post-parser JSON/XML schema validation.
- Test public-safe error mapping and no-side-effect service spies.

Unit tests run fast with small fixtures and zero real network or file access.

### 35.2. Integration suite

- Real HTTP/SOAP upload path with middleware.
- Queue worker parser paths.
- Active XML → XSD/XSLT/XInclude/SVG/PDF processors.
- Fake resolvers/blocked egress and sandboxed file permissions.
- Database/outbox/queued-job state.
- Authorization/tenant isolation.

### 35.3. Dependency upgrade gate

When upgrading the JDK/JAXP provider, lxml/libxml2, defusedxml, .NET runtime, XML SDKs, SOAP/SAML, or PDF converters, rerun **behavioral tests**, rather than merely comparing configuration strings. New defaults can alter semantics.

### 35.4. Run fuzzing/performance separately

Entity expansion benchmarks, deeply nested XML, and XML parser fuzzing can be resource-intensive. Run them only with bounded resources, timeouts, process isolation, and synthetic data. Minimize newly discovered failing cases into regression fixtures.

### 35.5. Static review as an additional layer

Code review and static rules searching for parser factories missing security flags, `resolve_entities=True`, unrestricted `XMLResolver`, or raw XSLT imports help uncover new parse sites. However, static scans have false positives and false negatives; **runtime parser tests and environment restrictions** remain essential.

## 36. Measurement and observability during test runs

Useful signals in test/staging:

| Signal | Meaning |
| --- | --- |
| Count external resolver invocations | Detects parser attempting resolution |
| Count outbound HTTP/DNS attempts | Detects SSRF attempts |
| Count file reads outside test root | Detects local resource access |
| XML validation error class/code | Distinguishes policy rejection from crash |
| Parser time/memory | Detects resource exhaustion |
| DB/outbox mutation count | Proves invalid XML creates no business effects |
| Raw response + headers | Detects metadata/sentinel leakage |
| Processor name/version | Confirms test ran on expected runtime |
| Worker job state | Detects second-order parse errors |

### 36.1. Do not log full XML for debugging

XML may contain PII, tokens, or control characters. Use structured logs, field redaction, max lengths, and request IDs/server trace IDs. System identifiers or external URLs inside errors should not be written verbatim to public dashboards.

### 36.2. Distinguish "attempt blocked" from "no attempt"

If a network firewall blocks a request, that shows **defense-in-depth working**, yet the parser still attempted policy-violating access. Security tests should track both: parser configuration must produce **zero attempts** when prohibited by contract, while the sandbox still blocks access if an upper layer fails.

### 36.3. Never expose public diagnostic endpoints

Test-only routes that trigger parse errors or display exception stacks may only be used in authorized test/staging environments, never deployed as public APIs "for QA convenience".

## 37. Common misconceptions

**"XML validated against XSD cannot have XXE."** False. External resolution can happen **before** XSD validation.

**"Not returning secrets in the response means XXE is blocked."** False. The parser can still send network requests or read files.

**"Disabling general entities alone is enough."** Insufficient if external parameter entities or external DTD loading remain enabled.

**"`no_network=True` blocks all files."** False. Network access and filesystem resource access follow separate policies.

**"Internal DTDs are safe so they can be allowed freely."** Not by default; entity expansion can cause DoS, and configurations may open other external resolution paths.

**"No network call happened because `.invalid` does not exist."** Does not prove the attempt was blocked; use spies and egress logging.

**"Asserting that the parser throws is enough."** No. It may throw after an external lookup or due to a malformed fixture.

**"DOM is hardened, so SAX/StAX/XSLT are safe too."** No. Different factories and processors require separate configurations.

**"`setExpandEntityReferences(false)` alone prevents XXE."** No. DTD loading and external entity behavior require dedicated settings and tests.

**"Banning DOCTYPE also blocks XInclude/XSLT."** No. Those are separate processors/features.

**"A regex searching for `<!DOCTYPE` is sufficient."** No. XML grammar and encodings mean string scans are not authoritative.

**"Valid SVG or XML MIME/extension means bytes are safe."** No. Metadata can be spoofed; parser and format validation are required.

**"XXE only happens on REST `application/xml` endpoints."** No. SOAP, SAML, SVG, OOXML, queues, stored XML, and converters can all parse XML.

**"Upload was checked, so the worker doesn't need checks."** No. The worker may reparse raw bytes with a different library.

**"The JAXP secure processing flag turns everything off automatically."** No. Explicit external access/DTD/processor policies and provider-specific tests are still needed.

**"Unsupported security features can be caught and ignored."** Dangerous: turns secure config into the default parser; you must fail closed.

**"Using `defusedxml` removes the need for byte/time limits."** No. Resource budgets are still needed.

**"Banning all ampersands prevents entities."** False. `&amp;` is standard XML escaping; banning it breaks valid data.

**"XXE testing means trying to read real OS system files."** Unnecessary and unsafe. Use synthetic fixtures, sandboxes, and fake resolvers.

**"SAML signature validation replaces XML parser hardening."** False. Signature trust and parser resource access are distinct boundaries.

**"A 400 response proves there were no side effects."** False. Verify DB/outbox/file/network state.

**"Unit testing factory config covers the entire app."** Not if middleware or workers use a different factory; integration inventory is needed.

**"Passing happy-path tests after a library upgrade is enough."** No. Regressions must test DTD/external policies on the new runtime.

**"No outbound HTTP calls means no local file leaks."** No. File access policies must also be tested.

**"XXE is purely a syntax injection bug."** Consequences depend on dereferencing, filesystem/network privileges, data exposure, and resource limits.


## 38. Code review and XXE testing checklist

### 38.1. Inventory and trust boundaries

1. Have all places receiving XML from HTTP, SOAP, SAML, webhooks, queues, file uploads, DBs, SVGs, and OOXML been inventoried?
2. Does each XML parse site accept raw bytes from untrusted sources?
3. Do any libraries instantiate parsers implicitly before handlers/resolvers?
4. Are there code paths that reparse XML after storage or queueing?
5. Are other processors present such as XInclude, XSD, XSLT, or SVG/PDF renderers?
6. Have actual deployed parser versions, providers, and runtimes been identified?
7. Is a single **secure parser factory** consistently reused across all parsing paths?
8. If a security option is unsupported, does it **fail closed** instead of falling back to defaults?

### 38.2. Parser features and resource resolution

9. For XML not requiring DTDs, is DOCTYPE completely prohibited?
10. Are external general entities disabled?
11. Are external parameter entities disabled?
12. Is external DTD loading disabled?
13. Does the parser enforce a deny-all resolver or an allowlisted internal catalog per contract?
14. Is the entity resolver tested for **zero policy-violating attempts**?
15. Is `no_network` verified not to be mistaken for blocking local file access?
16. Is XInclude disabled or handled via its own resolver/policy?
17. Do XSD imports/includes and `schemaLocation` enforce dedicated external access policies?
18. Are XSLT `import`/`include`/`document()` operations restricted?
19. Do schema/stylesheet sources come from trusted deployments instead of raw user input?
20. Do SAML/SOAP/XML SDKs create internal parsers differing from the shared policy?
21. Are URI canonicalization, schemes, relative paths, and redirects tested when catalogs/allowlists are required?
22. Are sandboxing, file permissions, and network egress controls used as defense in depth?
23. Are insecure default parsers avoided in fallback and error paths?

### 38.3. Test fixtures and assertions

24. Are normal XML inputs without DTDs tested to parse accurately?
25. Are predefined `&amp;`/`&lt;` entities tested to confirm they still work?
26. Are harmless internal DOCTYPEs tested for rejection?
27. Are external `SYSTEM`/`PUBLIC` DTDs tested using fake URIs?
28. Are external general entities tested for rejection?
29. Are external parameter entities tested for rejection?
30. Are undefined/malformed entities tested with controlled parser errors?
31. Are small entity expansions tested per policy without using real bombs?
32. Are malformed XML, unknown elements, and schema errors tested?
33. Are encoding declarations, BOMs, and malformed Unicode tested per contract?
34. Are body byte-size, nesting depth, and node/attribute budgets tested?
35. Do fake resolver tests assert **zero calls**, not just exceptions?
36. Do fake outbound HTTP/DNS and file read tests assert **zero attempts**?
37. Are fake sentinels tested not to leak via responses, headers, or artifacts?
38. Is the server error mapper tested not to echo raw parser/DTD/path/stack info?
39. Are exact error codes/classes asserted rather than generic exception catching?
40. Are invalid inputs tested not to create DB rows/outbox entries/jobs/files outside quarantine?
41. Are worker XML consumers and PDF/SVG converter parsers tested?
42. Is actor/tenant authorization tested independently even for well-formed XML?

### 38.4. Testing operations and regression

43. Do unit tests invoke real parsers instead of mocking the parser under test?
44. Are fake resolvers/files/networks used instead of real private targets?
45. Do tests execute against the actual production runtime, library, and provider?
46. Does CI enforce gates whenever XML parser dependencies or configurations change?
47. Are bounded fuzz/property tests and counterexample regression fixtures present?
48. Do heavy tests enforce isolated timeouts, memory caps, and sandboxes?
49. Do CI logs/fixtures use synthetic data without copying credentials or PII?
50. Are public status/error semantics verified to remain distinct from business success?
51. Is cleanup configured for temporary/quarantine files on failure?
52. If business requirements mandate DTDs, is an internal catalog pinned and fallback URIs tested to fail?
53. Are network egress/firewall policies verified in deployed environments?
54. Are XXE policies and owners documented for each XML-processing path?
55. Are regression tests executed after JVM/libxml2/.NET/SDK/renderer/OS upgrades?

**How to use the checklist:** saying "the parser is configured securely" is not enough. For key items, point to the corresponding **fixture, test assertion, runtime, and side-effect observation**.

## 39. Hands-on exercises

### Exercise 1 — XML trust boundary

An endpoint receives XML, runs a DOM parser, and then validates invoice amounts.

**Task:** draw the trust boundary; explain why post-parse schema validation cannot stop the parser from opening an external DTD beforehand. Choose where parser security settings belong.

### Exercise 2 — Normal XML and internal DOCTYPE

Use two fixtures:

~~~xml
<doc>Tom &amp; Jerry</doc>
~~~

~~~xml
<!DOCTYPE doc [
  <!ENTITY name "SAFE_MARKER">
]>
<doc>&name;</doc>
~~~

**Task:** write unit tests verifying plain XML is accepted and DOCTYPE is rejected; distinguish predefined XML escapes from user-defined entities.

### Exercise 3 — External DTD without a body entity

An XML input contains `<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/unused.dtd">` but no `&ext;` in the element body.

**Task:** explain why external DTD loading must still be tested. Use a fake resolver and assert **zero calls** under a DTD-deny policy.

### Exercise 4 — General and parameter entities

A code review discovers a parser setting only `external-general-entities=false`.

**Task:** design tests for external parameter entities and external DTDs; explain why one setting is insufficient proof. Do not connect to real URIs.

### Exercise 5 — Python defusedxml

Write `parse_user_xml(bytes)` using `forbid_dtd=True`, `forbid_entities=True`, and `forbid_external=True`, combined with a byte-size bound.

**Task:** use pytest to test valid documents, escaped ampersands, DOCTYPE, and malformed XML; return only public-safe error codes.

### Exercise 6 — lxml no_network

A team claims `no_network=True` blocks every kind of external entity.

**Task:** explain its limitation regarding local file access; design a factory with `load_dtd=False`, `resolve_entities=False`, and a deny-all resolver. Test DOCTYPE policy separately if required.

### Exercise 7 — Java DOM fail closed

A `DocumentBuilderFactory` ignores exceptions thrown by `setFeature(disallow-doctype-decl, true)`.

**Task:** write unit tests verifying that unsupported configuration fails startup or denies parsing without continuing with the default factory. Run regressions against a real provider.

### Exercise 8 — Java DOM, SAX, and StAX

An application uses all three XML parsers, but only DOM is hardened.

**Task:** build a security-feature matrix and tests for each parser type; do not use DOM tests to conclude SAX/StAX are safe.

### Exercise 9 — .NET XmlReader

Configure `XmlReaderSettings` with `DtdProcessing.Prohibit`, `XmlResolver=null`, and character limits.

**Task:** test normal documents, DOCTYPE rejection, size limit violations, and safe public error serialization.

### Exercise 10 — XInclude and XSD

An application parses XML with a safe factory and subsequently runs XInclude and XSD validation.

**Task:** identify independent external resource policies, design fake URIs/test catalogs, and verify zero network attempts.

### Exercise 11 — XSLT transformation

A report builder receives XML and applies a trusted stylesheet without restricting external imports or `document()`.

**Task:** configure JAXP `ACCESS_EXTERNAL_STYLESHEET`/`ACCESS_EXTERNAL_DTD`, restrict `URIResolver`, and test valid transforms alongside denied external loads.

### Exercise 12 — Blind/OOB XXE

A test finds no sentinel in the HTTP body, yet a fake network adapter records an external request.

**Task:** determine whether the test should PASS or FAIL when resolution is prohibited by policy; explain blind/OOB XXE and why "no body leak" is insufficient.

### Exercise 13 — Entity expansion DoS

An XML parser must support internal DTDs due to legacy business requirements.

**Task:** specify entity count, expansion characters, depth, CPU/time/memory bounds, and catalog policies. Do not craft payloads that overload shared machines.

### Exercise 14 — Stored XML via worker

The upload API is safe, yet a queue worker parses raw XML using a different library.

**Task:** build an inventory, add worker integration tests, and assert zero external I/O plus idempotency/cleanup on malformed XML.

### Exercise 15 — SVG and PDF conversion

An SVG upload is accepted by the XML parser, then a converter fetches external image URLs while generating a PDF.

**Task:** distinguish DTD XXE from renderer external resource loading; design a resource allowlist/sandbox and test zero file/network access.

### Exercise 16 — XML error leakage

A parser error contains a system identifier or internal filesystem path and the API returns raw `exception.message`.

**Task:** use a fake sentinel, public error allowlist, and request ID; verify body/headers/log policies alongside zero resolver attempts.

### Exercise 17 — Parser differential

A gateway and backend use two XML parsers with differing encoding/DOCTYPE options.

**Task:** design tests passing identical raw bytes through both tiers, verifying a single canonical interpretation and identical DTD-deny policies.

### Exercise 18 — SOAP/SAML

A service receives signed SAML assertions over a SOAP pipeline.

**Task:** distinguish XML parsing/XXE tests from XML signature, audience/issuer, and resource authorization tests; create a test matrix covering both middleware and application parsers.

### Exercise 19 — Full integration test

Create a test suite for `POST /api/invoices/upload`:

**Task:** cover valid XML, internal DOCTYPE, external DTD, malformed XML, oversized input, cross-tenant authorization, and retries; inspect HTTP status, file/DB/outbox state, egress observer, and error safety.

### Exercise 20 — CI and version upgrades

After upgrading libxml2, JDK, or an XML processing SDK, a security feature is unsupported by the provider.

**Task:** design startup fail-closed tests, behavioral regressions, and contract-compliant private/public error messages; never remove security flags just to make tests green.

## 40. Summary

**XXE testing** is not merely sending a `<!DOCTYPE>` string in a request and expecting an error. It is the process of **proving that XML parsers and all related processors cannot cross trust boundaries to access files/networks, expand entities, or trigger out-of-contract side effects**.

For XML without DTD needs, policies should **prohibit DOCTYPE, external entities, and external DTD loading**, paired with default-deny resolvers and resource limits. Where systems must use DTDs or schema imports, allow only known internal catalogs/resources with no arbitrary URIs or network fallbacks. Python `defusedxml`/`lxml`, Java DOM/SAX/StAX/JAXP, .NET `XmlReader`, and Go/Node libraries must be **behavior-tested on their exact runtime/provider/version**. XInclude, XSD, XSLT, SVG, SOAP, SAML, XML-to-PDF, and worker reparsing require separate tests because one parser's settings **do not propagate automatically to other processors**.

A trustworthy test suite combines **unit parser fixtures, resolver/network spies, file sandboxes, HTTP/worker integration, error-response safety, no-side-effect assertions, and bounded resource tests**. Rejecting XML is not enough if the parser already ran an external lookup; omitting secrets from the response is not enough if SSRF occurred; a factory unit test is not enough if a controller uses another parser. Distinguish **zero attempted resolution** from a firewall-blocked request, and verify zero unauthorized imports, jobs, or artifacts occur.

For the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, XXE exemplifies the core injection-prevention principle: **untrusted data must be handled strictly as data inside a bounded parser without authority to specify external resources or unintended control syntax**. Tests must turn that principle into concrete, repeatable, CI-safe assertions.
