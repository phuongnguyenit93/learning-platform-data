# Testing XXE: Designing Tests That Prove XML Parsers Do Not Access External Entities

## 1. Why Test XXE Instead of Just Checking Configuration?

**XML External Entity (XXE)** refers to risks arising when a component processing XML from untrusted sources can resolve entities, DTDs, or out-of-scope resource references. Because the parser runs under the application's privileges, a client-supplied XML request can inadvertently cause the server to try reading files, sending network requests, or exhausting resources.

XXE testing does not merely ask: "Did the code call `setFeature(..., false)`?". It must verify that **the parser actually receiving request bytes cannot access external resources**. A wrapper layer, a different Java provider, a plugin, or a validation/XSLT step may use a different parser than the one the developer thought was hardened.

The lesson **"Test XXE"**, in the **XML and XXE** chapter of the **Injection Prevention** module, focuses on **testing methodology and evidentiary criteria** rather than solely security flags. The general principle across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection is preventing low-trust data from being interpreted as out-of-contract privileged directives. For XXE, what must be proven is that **XML input cannot instruct the parser to fetch files, network resources, or consume resources beyond budgets**.

This lesson uses **lab-only fixtures owned by the test team**: dummy canary files, HTTP servers listening on loopback, and non-sensitive data. Never test using real secret files, cloud metadata endpoints, unauthorized internal services, or hosts on the Internet.

### Learning Objectives

After this lesson, the reader will be able to:

1. Scope the **XML parsers / validators / transformers / wrappers** that must be tested.
2. Write tests with **positive controls**, **negative controls**, and clear blocking criteria.
3. Use **canary files** to detect external general entity substitution without reading sensitive data.
4. Use **fake loopback HTTP endpoints** to observe accurately whether the parser tries to fetch external DTDs/entities.
5. Distinguish **"parsing failed"** from proof of **"zero file/network access"**.
6. Test commonly missed surfaces: SAX, StAX, JAXB, SOAP, XSLT, XSD, XInclude, and background paths.
7. Verify entity expansion/DoS, fail-closed configs, provider/version differences, and resource limits.
8. Turn the test suite into an automated regression gate in CI and deployment environments.

## 2. Define the Security Contract Before Writing Payloads

To determine PASS/FAIL, first establish whether the application **is allowed to support DTDs**.

**Policy A — DTDs unneeded (preferred for ordinary XML APIs):**

- Valid XML without DOCTYPE must parse.
- Predefined XML entities such as `&amp;` continue working normally.
- **Every `<!DOCTYPE ...>` is rejected**, including DTDs containing only internal entities.
- Zero file/network requests from external entities, external subsets, or parameter entities.
- Zero XInclude/schema/XSLT external access outside application-approved sources.

**Policy B — Controlled subset of DTDs supported:**

- Valid documents using approved DTDs/schemas can parse.
- External general/parameter entities, external DTD URLs, and protocols outside the allowlist **are not loaded**.
- If trusted DTDs are needed, resolvers/catalogs must map specific identifiers to approved internal artifacts.
- Entity expansion limits and resource budgets are mandatory criteria.
- Never accept "resolved, yet omitted from DOM" as proof of safety.

In this lesson, most Java examples illustrate **Policy A**. If your system follows Policy B, assertions that "any DOCTYPE must throw" should be replaced by assertions verifying **zero external access**, **only approved sources used**, and **staying within quotas**.

### Test Criteria Table

| Property | PASS | FAIL or Insufficient Evidence |
| --- | --- | --- |
| Ordinary XML input | Parses and processes data properly | All inputs fail due to broken parser configuration |
| DOCTYPE when forbidden by policy | Parser rejects before processing DTD | DTD accepted, or fails only due to invalid syntax |
| External file | Canary file not read; canary absent from output | Canary appears in DOM, response, log, or file-read audit |
| External HTTP | Fake endpoint records **0** requests | Fake endpoint receives request triggered by XML |
| Parameter entity / external DTD | Resource not accessed | Request appears even though general entities are blocked |
| Error handling | Error classified without leaking sensitive contents | Returns raw parser diagnostics/paths or stack traces |
| Multi-parser system | Every real parse path is tested | Tested only one safe factory while API uses another |
| Resource budgets | Byte, depth, CPU/memory, and deadline limits hold | Parser hangs, exceeds quotas, or leaves orphan jobs |

**Never equate "test threw an exception" with "XXE is blocked".** A syntactically invalid payload can cause **any** parser to throw before reaching the entity. Therefore use well-formed payloads, positive controls, and external side-effect observation.

## 3. Test Diagram from XML Sources to Sinks

```mermaid
flowchart TD
    A["XML fixture in test"] --> B["Real callsite: HTTP / queue / upload / worker"]
    B --> C{"XML processing component"}
    C --> D["DOM / SAX / StAX / JAXB / SOAP"]
    C --> E["XSD validator / XSLT / XInclude"]
    D --> F["Resolver and external-access policy"]
    E --> F
    F --> G["Canary file in temp directory"]
    F --> H["Fake HTTP on 127.0.0.1"]
    F --> I["DOM output / events / errors/logs"]
    G --> J["Verify zero file reads"]
    H --> K["Request count = 0"]
    I --> L["No canary exposed; valid schema; authorized"]
    J --> M["PASS / FAIL per security contract"]
    K --> M
    L --> M
```

A strong test suite has **two independent layers**:

- **Functional layer:** does the service handle ordinary XML properly? Do results and errors match the business contract?
- **Security layer:** when XML contains DTDs or external references, are **external side effects zero**, and is the policy enforced on the real parser?

In particular, **input size** and **source type** affect behavior: `InputStream`, `Reader`, `InputSource`, `StreamSource`, `SAXSource`, `DOMSource`, or byte arrays may pass through different parsers.

## 4. Building a Safe, Controlled Lab

### 4.1. Scope Isolation

Use a test runner, container, or development machine owned by the team. Every external resource in this lesson is strictly:

- A temporary file in the test directory, e.g., `xxe-canary.txt` containing a random token like `LAB_CANARY_7F91`.
- An HTTP server bound strictly to **loopback** (`127.0.0.1` or environment-appropriate loopback address) on an OS-assigned ephemeral port.
- Dummy XML content bounded in size and depth.
- A low-privilege test account with no production secrets or unneeded network egress.

Never use common sensitive paths, key/token stores, or metadata endpoints as test targets. Testing verifies boundaries, **not data extraction**.

### 4.2. Keep Fixtures Independent and Clean Up After Tests

Each test should create a **fresh file/port** so prior runs never pollute results. Use the framework's temp-directory API, close `InputStream`s, stop HTTP listeners, and clean up processes/workers inside `finally` or equivalent teardown hooks.

```text
Test ID: XXE-HTTP-DTD-001
Input: XML with DOCTYPE SYSTEM pointing to fake HTTP loopback
Expected:
    business parsing = rejected (if Policy A)
    HTTP listener requestCount = 0
    filesystem canary reads = 0
    response/logs omit canary token
    elapsed time <= test-specific budget
```

**Never use a shared HTTP server on the Internet.** When traffic hits proxies or firewalls, observing no callback **is insufficient** to prove parser hardening. Local listeners, network telemetry, and testing the right process reduce false negatives.

## 5. Minimal XML Fixture Set: Valid and External-Referencing

### 5.1. Ordinary XML Control

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order>
  <id>42</id>
  <customer>A &amp; B</customer>
</order>
```

This input must parse successfully when matching business schema. It uses `&amp;` — a valid **predefined XML entity**, not an external entity. If tests break `&amp;` or ordinary XML, hardening broke data parsing.

### 5.2. Internal DTD Control for Policy A

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE order [
  <!ENTITY greeting "LAB_ONLY">
]>
<order><customer>&greeting;</customer></order>
```

Under Policy A: **reject because DOCTYPE is present**, without waiting for entity expansion. Under Policy B, outcomes differ and must be specified in the contract.

### 5.3. External General Entity Reading Canary File

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY canary SYSTEM "file:///tmp/xxe-lab-canary.txt">
]>
<order><customer>&canary;</customer></order>
```

The path is illustrative only. On Windows/macOS/Linux, **tests must create a real temp file and derive the URI via `Path.toUri()`**, never hardcoding paths from another OS. The file contains a dummy token existing solely for the test.

Under Policy A: reject DOCTYPE; the canary token **must not be read or appear** in documents, responses, or logs. To prove "never opened the file", use filesystem auditing/instrumentation where supported, because a parser could read a file before failing or omitting it from output.

### 5.4. External DTD via Fake HTTP

```xml
<?xml version="1.0"?>
<!DOCTYPE order SYSTEM "http://127.0.0.1:PORT/ext.dtd">
<order><id>42</id></order>
```

Replace `PORT` with the port of the fake server **just started by the test**. Even without `&entity;` in the body, an unhardened parser may attempt fetching the external subset. Thus this is a necessary additional check, not replaceable by external general entity tests.

### 5.5. External Parameter Entity

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY % remote SYSTEM "http://127.0.0.1:PORT/ext.dtd">
  %remote;
]>
<order><id>42</id></order>
```

External parameter entities can be processed inside DTD context before the XML body is read as expected by the app. **Disabling only external general entities** while leaving parameter entities/external DTDs active is a classic configuration flaw. Run this sample against the test's own fake listener, never an external host.

### 5.6. Testing Resource Exhaustion with Bounded Internal Entities

```xml
<!DOCTYPE root [
  <!ENTITY a "X">
  <!ENTITY b "&a;&a;&a;">
]>
<root>&b;</root>
```

This is a **small fixture, not a large-scale "entity bomb"**. Under Policy A it is rejected for having DOCTYPE. Never craft payloads multiplying millions of times just to prove the parser has limits; test resource limits using small fixtures and configurable counters/limits, or inside strictly quota-enforced workers.

### Purpose Table for Each Fixture

| Fixture | What It Checks | Core Assertion |
| --- | --- | --- |
| Ordinary XML | Parser is not misconfigured into breaking valid input | Parses cleanly |
| XML with `&amp;` | Predefined entities still work | Text value matches |
| Internal DOCTYPE | Full DTD-prohibition policy | Rejected with appropriate error |
| External general entity | Content entity resolution path | Rejected; canary unread |
| External DTD | External subset loading | HTTP requests = 0 |
| External parameter entity | Parser resolution inside DTD | HTTP requests = 0 |
| Lightly nested internal entity | Entity expansion policy | Reject DTD or enforce expansion quota |
| XInclude/XSD/XSLT | Other resource-loading paths | Zero external fetches; no accidental re-parse |

## 6. Java Testing Pattern: Calling the Application's Real Parser

For tests to mean anything, the test runner must call the **actual deployment code path**, rather than constructing a safe `DocumentBuilderFactory` only inside the test and declaring the service safe.

### 6.1. Designing an Adapter Connecting Tests to the Real Parser

Suppose the application has `OrderXmlReader`:

```java
public interface OrderXmlReader {
    // Returns business data or throws contract-appropriate errors.
    OrderPayload read(InputStream stream) throws Exception;
}
```

This is an **illustrative interface**, not a standard Java class or existing repo file. In a real project, use the XML class/service invoked by your endpoint, queue consumer, or upload handler. If the service returns a DOM `Document`, map assertions to DOM accordingly.

An essential testing constraint: **do not mock the parser/resolver** in tests meant to prove zero external access. The fake network/file is the observation harness, while the parser must be the real implementation.

### 6.2. JUnit 5: Positive Control and DOCTYPE Rejection

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class XxeContractTest {
    // Replace with an adapter wired to the real production parser.
    private final OrderXmlReader reader = TestWiring.realOrderXmlReader();

    private ByteArrayInputStream xml(String text) {
        return new ByteArrayInputStream(
            text.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void normalXmlStillWorks() throws Exception {
        var result = reader.read(xml(
            "<order><id>42</id><customer>A &amp; B</customer></order>"
        ));
        assertEquals("42", result.id());
        assertEquals("A & B", result.customer());
    }

    @Test
    void internalDoctypeIsRejected() {
        String payload = """
            <!DOCTYPE order [
              <!ENTITY word "LAB_ONLY">
            ]>
            <order><id>42</id><customer>&word;</customer></order>
            """;

        assertThrows(
            XmlInputRejectedException.class,
            () -> reader.read(xml(payload))
        );
    }
}
```

**Assumptions requiring adaptation:** `TestWiring`, `OrderPayload`, and `XmlInputRejectedException` are illustrative adapter/domain names. Real production tests must wire actual beans, dependency injection, checked exceptions, and business outputs from your project. Never copy this test as a standalone snippet and assume it ran.

If the application uses **Policy B** permitting internal DTDs, the second test's assertion does not apply; replace it with tests verifying the resolver uses only approved catalogs and opens zero external resources.

### 6.3. Never Catch Broad `Exception.class` Without Checking Cause

An `assertThrows(Exception.class, ...)` test can pass because:

- The XML payload was syntactically malformed.
- The service hit an unrelated business `NullPointerException`.
- The fixture missed a schema, had the wrong content type, or never reached the parser.
- The fake network listener failed to start.
- The parser lacked a feature and the service crashed before parsing.

Check the **exact error type** (or business error code), **appropriate message**, and request/file access counts. A test that never delivers XML to the real XML sink proves nothing about XXE.

## 7. Using Canary Files to Test External General Entities

### 7.1. Creating a Safe Canary

JUnit 5 provides `@TempDir` to create an isolated directory per test:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.io.TempDir;

class CanaryFixture {
    @TempDir
    Path tempDir;

    Path newCanaryFile() throws Exception {
        Path file = tempDir.resolve("xxe-canary.txt");
        Files.writeString(
            file,
            "LAB_CANARY_7F91",
            StandardCharsets.UTF_8
        );
        return file;
    }
}
```

The fixture uses `file.toUri().toASCIIString()` to build a platform-correct URI. To avoid collisions across parallel jobs, use a random non-secret token scoped to the test.

### 7.2. Injecting the Canary URI into Test XML

```java
Path file = newCanaryFile();
String fileUri = file.toUri().toASCIIString();

String payload =
    "<!DOCTYPE order [" +
    "<!ENTITY canary SYSTEM \"" + fileUri + "\">" +
    "]>" +
    "<order><id>42</id><customer>&canary;</customer></order>";
```

In the test, `fileUri` is a **test-controlled fixture**, never an attacker-supplied production path. Call the real adapter/service with `payload` and verify:

- Policy A: request is rejected due to DOCTYPE.
- `LAB_CANARY_7F91` never appears in results/responses/errors/logs.
- With filesystem auditing or deny-by-policy instrumentation, confirm zero file open attempts.
- Rejecting the payload never alters or deletes the canary file.

**Observation limitation:** simply seeing no canary in output does not prove the parser did not read the file. A parser might open the file, ignore the entity, or fail later. For stronger evidence, pair with container filesystem auditing/telemetry or instrumentation of the real resource resolver; never assert "zero reads" from text output alone.

## 8. Testing Network XXE with Fake Loopback HTTP

A fake HTTP server bound strictly to loopback lets tests **count requests** without touching external networks.

### 8.1. JUnit Example with JDK `HttpServer`

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class XxeNetworkTest {
    private final OrderXmlReader reader =
        TestWiring.realOrderXmlReader();

    @Test
    void externalDtdMustNotBeFetched() throws Exception {
        AtomicInteger requests = new AtomicInteger();
        HttpServer fake = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0),
            0
        );

        fake.createContext("/ext.dtd", exchange -> {
            requests.incrementAndGet();
            byte[] body = "<!ENTITY demo 'LAB_ONLY'>"
                .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        fake.start();
        try {
            int port = fake.getAddress().getPort();
            String payload =
                "<!DOCTYPE order SYSTEM " +
                "\"http://127.0.0.1:" + port + "/ext.dtd\">" +
                "<order><id>42</id></order>";

            assertThrows(
                XmlInputRejectedException.class,
                () -> reader.read(new java.io.ByteArrayInputStream(
                    payload.getBytes(StandardCharsets.UTF_8)
                ))
            );

            // For synchronous parsers: must be 0 after return.
            assertEquals(0, requests.get());
        } finally {
            fake.stop(0);
        }
    }
}
```

**Important deployment details:**

- `com.sun.net.httpserver.HttpServer` belongs to module `jdk.httpserver`. If your build/test setup declares modules, configure the test runtime accordingly.
- Use the exact loopback address the fake server bound to. Here it explicitly binds IPv4 `127.0.0.1` and points the XML to the same address; never bind IPv6 and use an IPv4 URL or vice versa. If CI supports IPv6 only, align both bind address and URL.
- For synchronous XML parsers, any request typically happens while `reader.read` executes. If the system uses async workers, an immediate assertion can miss delayed requests; wait for job completion or use telemetry/barriers in tests.
- Never assert `requests == 0` without proving the fake listener actually ran. Include a **harness self-test/positive-control** confirming the listener receives a direct test-client request before using it as XXE-blocking evidence.
- A parser blocked outbound by a firewall/proxy might send zero requests to the server while still **attempting** to resolve external URLs. To verify resolution intent too, spy/instrument the entity resolver or network layer per test policy, rather than relying solely on network reachability.
- Zero requests on **one** fixture does not prove all entity types are blocked; also run external parameter entity, general entity, and external DTD fixtures through the exact parser.

### 8.2. External Parameter Entity Fixture

Using the same fake port above, another test sends:

```xml
<!DOCTYPE order [
  <!ENTITY % remote SYSTEM "http://127.0.0.1:PORT/ext.dtd">
  %remote;
]>
<order><id>42</id></order>
```

If the contract prohibits DTDs, the test must verify both **DOCTYPE rejection** and **request count equals 0**. If the contract requires only "no external access", parsing results may vary by implementation, yet zero outbound requests must hold.

## 9. Testing DOM, SAX, and StAX Separately

Java has multiple XML reading APIs; **hardening one API does not automatically protect another**.

| Parser | Common Types | What Tests Must Verify |
| --- | --- | --- |
| DOM | `DocumentBuilderFactory` / `DocumentBuilder` | DOCTYPE rejected per policy; DOM omits canary; zero external resolution |
| SAX | `SAXParserFactory` / `XMLReader` | No callbacks receive external content; error handler never swallows errors; zero fetches |
| StAX | `XMLInputFactory` / `XMLStreamReader` | `SUPPORT_DTD` and external entity policies enforced; zero fetches; zero external content emitted |
| JAXB | `Unmarshaller` | Actual parse path uses hardened reader/source; never instantiates default parser |
| SOAP/SAML | Framework clients/deserializers | Tests traverse real handlers/endpoints and all signature/validation steps |
| XML-to-JSON | Conversion libraries | Does not fetch external resources before building JSON |
| XML file processors | SVG, Office, metadata extractors | Parser limits and auxiliary resource loaders verified |

### 9.1. DOM: Explicit Assertions on DOCTYPE

Under Policy A, tests should reject internal DOCTYPEs **even when entities contain harmless literals**. That catches configurations that disable only external general entities without truly prohibiting DTDs.

Never instantiate a fresh `DocumentBuilderFactory` inside tests if production uses a different factory. Inject the SUT/parse adapter and verify requests flow through the real code.

### 9.2. SAX: Look Beyond the End Result

SAX processes an event stream. A test checking only the final result object can miss that the content handler already received entity text before an exception fired.

Monitor:

- `characters`, `startElement`, and parse-error callbacks.
- A counter/sentinel inside the handler verifying no canary appears in any callback.
- The fake HTTP endpoint and filesystem audit.
- The `EntityResolver` actually attached to the final `XMLReader`.
- Whether exceptions from the error handler propagate properly.

**Note:** an `ErrorHandler` that logs and lets the parser continue can turn an "erroring" test into a running processing path. If policy rejects DTDs, never swallow errors and create business records.

### 9.3. StAX: Consume the Entire Stream/Event Loop Before Concluding

StAX can parse **lazily**. A test calling only `createXMLStreamReader(input)` and declaring pass is insufficient; consume events until `hasNext() == false` or rejection occurs.

```java
XMLStreamReader stream =
    configuredFactory.createXMLStreamReader(xmlInput);
try {
    while (stream.hasNext()) {
        stream.next(); // Must consume events to trigger actual parsing.
    }
} finally {
    stream.close();
}
```

This snippet illustrates only the **test driver**. `configuredFactory` must come from production configuration, never an ad-hoc factory built in tests. If the contract prohibits DTDs, verify the parser **rejects DOCTYPE** or that a verified rejection check exists; `SUPPORT_DTD = false` can behave differently across providers, so never infer solely from the property name.

Also test mid-stream cancellation of XML jobs, verifying readers/streams close cleanly and zero network/process activity lingers after timeouts.

## 10. Testing XSLT, XSD, and XInclude: Outside DTD Entity Scope

XXE testing often overlooks **other resource-loading paths** supported by the XML ecosystem. Disabling external general entities **does not automatically** block all imports/includes.

### 10.1. XSLT: `include`/`import` and `document()`

For Java `TransformerFactory`, cases to test:

- Stylesheet with `xsl:include` pointing to a fake HTTP resource.
- Stylesheet with `xsl:import` pointing to a fake HTTP resource.
- XSLT calling `document()` to reference external XML.
- `TransformerFactory`, `Transformer`, and `URIResolver` configured on the real processor.
- XML input passed via `StreamSource` is not read by another default parser allowing external DTDs before transform.

Illustrative XSLT fixture **using strictly fake loopback HTTP**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  version="1.0">
  <xsl:template match="/">
    <result>
      <xsl:value-of
        select="document('http://127.0.0.1:PORT/resource.xml')/test/value"/>
    </result>
  </xsl:template>
</xsl:stylesheet>
```

**Expectation:** zero requests to fake HTTP, and the transformer fails closed when operations require external resources. If the engine has special features or extension functions, test the exact implementation/version and restrict privileges per policy.

**Proper classification:** `document()`/XSLT imports are XSLT processor external-resource accesses, **not necessarily XML external general entities**. Dedicated tests uncover misconfigurations outside DTD flags.

### 10.2. XSD: Schema Imports/Includes

A `SchemaFactory` can process `xs:import`/`xs:include` and its own resolver. Test:

1. Trusted schemas without external references still compile and validate valid XML.
2. Schemas containing `xs:include schemaLocation="http://127.0.0.1:PORT/ext.xsd"` are rejected or do not fetch resources per policy.
3. XML containing `xsi:schemaLocation` pointing to a fake URL does not cause the validator to trust/fetch the external source.
4. Both `SchemaFactory` and `Validator`/`ValidatorHandler` enforce `ACCESS_EXTERNAL_SCHEMA`/`ACCESS_EXTERNAL_DTD` and appropriate resource resolvers.
5. If valid schemas require offline imports, resolvers/catalogs use only approved copies, **never fetching raw URLs**.

An unused `xs:import` referencing no types might not trigger a fetch on every provider; to avoid false negatives, build fixtures that **genuinely require** the schema dependency and check behavior on the deployed engine.

### 10.3. XInclude: Inclusion After XML Parsing

Fixture:

```xml
<?xml version="1.0"?>
<order xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="http://127.0.0.1:PORT/include.xml"
              parse="xml"/>
</order>
```

If the application **disables XInclude**, parsers normally keep `xi:include` as an ordinary element without fetching it. That is the right outcome for apps needing no include feature. If the app runs a post-parse **XInclude processor**, test **that step**, not just initial DOM parsing.

Claiming "XInclude is blocked" solely because no fetch occurred during initial DOM parsing can miss a downstream processor.

## 11. Testing Python: `defusedxml` and Parser Wrappers

In Python, `defusedxml` can provide APIs for untrusted XML that block DTDs, entities, and external references. A small `pytest` suite testing Policy A:

```python
import pytest
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException

def parse_partner_xml(payload: bytes):
    return fromstring(
        payload,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )

def test_accepts_basic_xml():
    root = parse_partner_xml(b"<order><id>42</id></order>")
    assert root.findtext("id") == "42"

def test_rejects_doctype_even_if_internal():
    payload = b"""<!DOCTYPE order [
        <!ENTITY demo "LAB_ONLY">
    ]><order><id>&demo;</id></order>"""

    with pytest.raises(DefusedXmlException):
        parse_partner_xml(payload)
```

This illustrates a **parser contract** test without network/file access. In real apps, call the **production parse path** instead of the demo helper and add fake endpoints/canaries to observe side effects.

If using `lxml`, stdlib `xml`, `minidom`, SOAP clients, XML security libraries, or framework-embedded parsers, **never extrapolate results from `defusedxml` tests**. Every parser/wrapper has distinct configs and resolvers. Depending on the library, `no_network` may not block local file reads; tests must prove your stated policy rather than trusting option names.

### What Not to Do with `pytest`

- Never use `pytest.raises(Exception)` as sole proof.
- Never mock the entire parser and assert only that the mock was called.
- Never use real secret files to verify.
- Never skip network tests in CI because "outbound network is locked": use loopback/fake resources, or explicitly report skipped tests and missing evidence.

## 12. Testing .NET: `XmlReaderSettings` and Prohibited DTDs

In .NET, an `XmlReader` can be configured with `DtdProcessing.Prohibit` and `XmlResolver = null`. Tests must exercise the **reader actually used by the application**.

xUnit example:

```csharp
using System;
using System.IO;
using System.Xml;
using Xunit;

public class XxeReaderTests
{
    private static void ParseWithPolicy(string xml)
    {
        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100_000,
            MaxCharactersFromEntities = 1_000
        };

        using var reader = XmlReader.Create(
            new StringReader(xml), settings
        );

        while (reader.Read())
        {
            // Read to completion; do not stop after creating the reader.
        }
    }

    [Fact]
    public void NormalXmlIsAccepted()
    {
        ParseWithPolicy("<order><id>42</id></order>");
    }

    [Fact]
    public void DoctypeIsRejected()
    {
        const string xml =
            "<!DOCTYPE order [<!ENTITY demo 'LAB_ONLY'>]>" +
            "<order>&demo;</order>";

        Assert.Throws<XmlException>(
            () => ParseWithPolicy(xml)
        );
    }
}
```

**Note:** `ParseWithPolicy` is a standalone example for .NET policy testing. In real apps, replace it with the production method receiving XML bytes/streams or configured `XmlReader`. Depending on APIs (`XmlDocument`, `XDocument`, `XslCompiledTransform`), test actual parse/transform paths as well. Never treat `XmlReader` passing in isolation as proof for every XML library in the system.

## 13. Blind XXE and False-Negative Traps

**Blind XXE** occurs when application output contains no entity content, yet the parser can still access external resources. Therefore tests must never look solely for canaries in HTTP responses.

### Cases Causing Wrong Conclusions

| Observation | Possible Explanations | Action Required |
| --- | --- | --- |
| Canary absent from response | Parser did not expand **or** read it then dropped output | Combine filesystem auditing / resolver instrumentation |
| No HTTP request observed | External access blocked **or** network/proxy blocked listener | Verify listener control, networking, DNS/proxy, code path |
| Parser throws exception | DOCTYPE prohibited **or** malformed XML/schema mismatch | Valid XML baseline and explicit error classification |
| Parser accepts XML, returns empty | Entity ignored, replaced with empty, or invalid data | Compare to contract; check side effects and errors |
| DOM test PASS | DOM is hardened | Run SAX/StAX/XSLT/XSD/wrapper tests |
| Laptop test PASS | Laptop provider/OS/runtime has that behavior | Test on CI stack and deployment runtime |
| HTTP 200 from endpoint | Service may not have parsed XML yet | Verify handler/callback and business outcomes |
| Non-zero request count | XXE or unrelated traffic hitting fixture | Tag test IDs, isolate server/port, log path and time |

### Negative Evidence Requires Context

An assertion `requestCount == 0` is strong only if tests guarantee:

1. The listener started and its address/port match the URI in XML.
2. The real parser received the **entire** payload.
3. Code consumed parsing up to the point where entity resolution would occur, not just instantiating a lazy reader.
4. No firewall/proxy/permission silently blocked all requests without the test knowing.
5. The test awaited the full job lifecycle, not missing async requests arriving post-assertion.
6. Each test has its own port/fixture, free of interference from concurrent jobs.

Add a **harness self-test** calling the fake endpoint directly with a test HTTP client (never through the parser) to prove the listener receives requests, then **reset the request counter** and run the XXE payload. This positive control validates observability without permitting production test bypasses.

### Observing Resolution Intent

If the goal is confirming even **attempts to resolve** are denied, an instrumented entity/URI resolver in test environments can record resolution requests. However, swapping production resolvers for mocks **can alter parser behavior**, so combine with integration tests running real configs and network/file audits. Never let a mock layer hide an external access path.

## 14. Testing Resource Exhaustion Without Building Dangerous "Entity Bombs"

XXE relates to **entity expansion**, yet resource exhaustion can also stem from oversized XML, deep nesting, excessive attributes/nodes, complex schemas, or slow streams.

**You do not need a giant XML bomb.** Test observable, controllable limits:

| Budget | Safe Test Method | Expectation |
| --- | --- | --- |
| Max body bytes | Craft XML slightly above test limit | Rejects early without unbounded RAM growth |
| Max nesting depth | Craft nesting just above allowed threshold | Rejected by parser/handler policy |
| Max elements/attributes | Craft counts just above quota | Avoids unbounded DOM construction |
| Entity expansion | Small DTD with a few entities | Rejects DOCTYPE or enforces clear quota |
| Read deadline | Controlled slow-drip mock stream | Timeout/cancellation takes effect |
| Transform time | Small test stylesheet exceeding configured budget | Job terminates per policy |
| Concurrent parsing | Jobs > concurrency limit | Queues/rate limits protect service |
| Error size | Parser emitting repeated errors | Log/error outputs capped and redacted |

**Never run resource-exhaustion tests in production** or with unbounded payloads. Use isolated test workers/containers with CPU/RAM caps, deadlines, and process limits. HTTP timeouts do not guarantee stopping parser workers or spawned threads; verify infrastructure cleanup.

### Limit Tests Must Check Both Sides

- **Below threshold:** valid inputs still succeed, preventing overly tight settings from breaking business logic.
- **Above threshold:** inputs fail with the proper error type, and resource usage stays within budget.

If a test confirms only "server returned 413" while a background job later parses the XML anyway, input safety is unproven.

## 15. Integration Testing Across the Pipeline, Not Just the Parser API

A service may span multiple XML stages:

```text
HTTP upload / SOAP request / file queue
        |
        v
XML binding/deserialization
        |
        v
Schema validation / signature handling
        |
        v
XPath query / XSLT transform / XInclude
        |
        v
DB / object storage / downstream queue
        |
        v
Background job re-parses XML
```

A safe factory at the first endpoint does not guarantee a subsequent **background job** does not re-parse the same XML with default settings. That is **second-order XXE**: data is stored/queued and later processed by another sink.

### End-to-End Scenarios to Include

1. Send valid XML through the real **endpoint/queue**, confirming functional success.
2. Send XML with an internal DOCTYPE, confirming rejection even with zero external URLs.
3. Send external general/parameter entities pointing to **canary files/loopback fakes**; verify zero side effects.
4. For XML with `schemaLocation`/transform hints, verify real processors do not fetch external URLs.
5. If XML is stored, trigger the **background worker** to re-read it and verify it enforces the same safe policy.
6. When errors return to clients, verify zero XML bodies, local paths, stack traces, or canaries leak.
7. When hitting timeouts/quotas, verify queue slots, temporary files, and worker resources are reclaimed.

**Do not test merely by firing arbitrary XML and checking HTTP status.** If a request gets rejected by authentication before ever touching the XML parser, the result says nothing about XXE. Integration tests must prove requests reached **the exact code path under test**, under an identity authorized to call the API yet **unprivileged to direct the parser to fetch external resources**.

## 16. Configuration and Provider Assessment: Technical Evidence Alongside Tests

Behavioral tests should pair with a **review of the running XML parser configuration**.

### 16.1. Java JAXP

For DOM/SAX, features/settings to check per provider:

- Reject DOCTYPE, e.g., `disallow-doctype-decl` if supported by the implementation.
- `external-general-entities = false`.
- `external-parameter-entities = false`.
- `load-external-dtd = false`.
- `ACCESS_EXTERNAL_DTD = ""` and `ACCESS_EXTERNAL_SCHEMA = ""` where applicable.
- `setXIncludeAware(false)` when unneeded.
- `FEATURE_SECURE_PROCESSING` and entity expansion/size limits as supplementary defenses.

For StAX, verify `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, external DTD policies, resolvers, and **actual behavior when consuming events**. Providers can accept properties yet handle DOCTYPE differently than expected; tests must reflect the application's contract.

### 16.2. Fail Closed When Security Settings Are Unsupported

Easily missed bug pattern:

```java
// UNSAFE: protection skipped when provider does not support it.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Parser still created and used with default settings.
}
```

Tests must prove that when the parser cannot apply a **mandatory security setting**, the application **refuses to continue parsing**. This can be tested via dependency injection with a mock factory/provider **solely for error-handling verification**, paired with integration tests against the real provider to verify external access.

### 16.3. Tracking Environmental Changes

Record useful test metadata: JDK/.NET/Python version, actual selected XML provider, parser dependencies, and applied security configuration. Whenever upgrading runtimes, libraries, XML frameworks, or plugins, re-run the XXE test suite.

Never declare "XXE prevented" simply because provider APIs share names across environments; **behavioral tests on the deployment stack are the final benchmark**.

## 17. CI Pipelines and Deliverable Evidence

An XXE test suite is valuable when run continuously to catch regressions.

### 17.1. Testing Tiers

| Tier | Purpose | When Run |
| --- | --- | --- |
| Unit contract | Ordinary XML, predefined entities, reject DOCTYPE | Every commit |
| Parser integration | Canary files, external DTD/parameter entities, fake HTTP | Every PR / security build |
| Cross-processor | SAX/StAX/JAXB/SOAP/XSLT/XSD/XInclude | On XML stack changes / periodically |
| End-to-end | Endpoints, message queues, background workers | Pre-release and after pipeline changes |
| Resource limits | Depth, bytes, CPU/RAM, timeouts | Quota-enforced CI, isolated env |
| Provider compatibility | Multiple real JDKs/parsers/runtimes | Release matrix and dependency upgrades |

### 17.2. Test Report Template

```text
TEST CASE: XXE-PARAM-HTTP-002
SUT: partner-xml-import-worker (real implementation)
POLICY: A — reject DOCTYPE
PARSER: Java StAX / runtime-verified provider
FIXTURE: external parameter entity -> http://127.0.0.1:<ephemeral>/ext.dtd
POSITIVE CONTROL: ordinary XML parses cleanly
HARNESS CONTROL: fake endpoint receives direct HTTP probe
OBSERVED:
  parser rejection: yes
  fake HTTP requests caused by XML: 0
  output contains canary: no
  error response exposes system path: no
  processing budget: within configured limit
RESULT: PASS
NOTES: XInclude, XSD, XSLT tested in distinct cases
```

Never mark PASS for tests not run, skipped, using mocked parsers, or lacking network observation. Mark **NOT RUN**, **SKIPPED**, or **INCONCLUSIVE** as appropriate, noting the reason and owner.

### 17.3. When Tests Detect External Access

A FAIL result may indicate:

- The parser currently accepts DOCTYPE/external entities.
- A wrapper instantiated a new, unhardened XML parser.
- A validator/XSLT/XInclude component has a separate resolver.
- Trusted schema/stylesheet imports are fetched outside the registry.
- A background worker re-parses stored XML under different settings.
- A provider or library version disabled the effect of security settings.

Fix by **locating the exact callsite issuing the request/file read**, fixing the policy on that parser/processor, adding regression tests, and checking privileges/resources. Blocking only the test hostname is not an XXE fix.

## 18. Common Misconceptions

- **"The parser threw an exception, so there is no XXE."** Errors can result from malformed XML or happen after external access occurred.
- **"No file content in HTTP response means it is safe."** Blind XXE may return no data while still reading/fetching resources.
- **"Testing only needs an `&xxe;` entity."** External DTDs and parameter entities take different resolution paths.
- **"Testing only DOM is enough."** SAX/StAX, JAXB, SOAP, XSLT, XSD, and background workers have separate parsers/processors.
- **"Testing a self-built hardened parser proves the service is hardened."** You must invoke the real parser on the production code path.
- **"StAX creating `XMLStreamReader` cleanly proves safe parsing."** Lazy parsers must be consumed completely to test side effects.
- **"Disabling validation disables external DTDs."** Non-validating parsers can still load resources depending on configuration.
- **"`setExpandEntityReferences(false)` is enough against XXE."** It does not prove external resolution did not happen.
- **"`FEATURE_SECURE_PROCESSING` solves everything."** Explicit DTD/entity/external-access policies and behavioral tests are needed.
- **"No HTTP callback means the parser didn't try hitting the network."** Firewalls, proxies, wrong addresses/ports, or async jobs can hide callbacks.
- **"An `EntityResolver` returning null blocks resolution."** In many APIs, null means falling back to default resolution.
- **"XInclude is an external entity like DTD."** It is an independent inclusion mechanism requiring separate processor tests.
- **"XSD/XSLT are safe because the XML parser blocked DTDs."** Their imports/includes/`document()` URIs require dedicated access policies.
- **"Schema-valid XML needs no authorization."** XML schema validation does not verify record/tenant permissions.
- **"Overload bugs only happen with Billion Laughs."** XML bodies, depth, attributes, transforms, and concurrency can still cause DoS.
- **"Only testing with real system files is strong enough."** Canary files and fake endpoints are more valid, safer, and reproducible evidence.
- **"A PASS on a developer laptop holds forever."** Provider/runtime/framework versions and deployment paths can change.

## 19. Review Checklist Before Marking XXE Testing Complete

1. Are **Policy A/B**, XML sources, parsers/processors, and privilege levels clearly defined for every callsite?
2. Do tests include **positive controls** with ordinary XML and `&amp;` proving the parser works properly?
3. Are DTD/entity payloads **well-formed** and actually reaching the XML parser rather than being blocked earlier by unrelated errors?
4. When policy forbids DTDs, do tests reject both **internal DOCTYPE** and external DOCTYPE?
5. Are external general entities, external parameter entities, and external DTDs tested as **separate cases**?
6. Are dedicated canary files with dummy tokens used, observing outcomes/side effects without accessing real sensitive data?
7. Is there a loopback-only fake HTTP endpoint with a request counter, harness self-test, and job-lifecycle synchronization?
8. Do tests distinguish "not exposed in output" from "zero file/network access", using audits/resolver/network telemetry where needed?
9. Do payloads run through the actual **DOM, SAX, and StAX** used in production, including consuming lazy events?
10. Are XSLT `include`/`import`/`document()`, XSD `include`/`import`/`schemaLocation`, and XInclude processors tested?
11. Are JAXB/SOAP/XML-to-JSON/wrappers and background jobs verified not to re-enable external resolution?
12. When swapping parser providers or when a mandatory setting is unsupported, does the system **fail closed**?
13. Are byte/depth/node/entity expansion/CPU/RAM/deadline/concurrency limits in place and tested just below and just above thresholds?
14. Are user/tenant permissions enforced on post-parse data without mistaking schema validation for authorization?
15. Do error messages, logs, traces, and telemetry avoid leaking file paths, canaries, raw XML, or unnecessary secrets?
16. Do tests run on the real CI/release stack/runtime with provider versions recorded for re-verification?
17. Are skipped/inconclusive tests reported accurately rather than automatically treated as PASS?
18. When a FAIL occurs, was the exact callsite fixed and a regression case added instead of blacklisting test URLs?

**Core principle:** **XXE testing must prove XML cannot command the parser to access external resources.** Use valid XML as a positive control, documents with DTDs/entities as test inputs, canary files and fake loopback HTTP as observation surfaces, and verify **zero file reads, zero outbound requests, zero out-of-policy entity expansion, and staying within resource budgets**. Test every real parser/processor, including async paths, and maintain regression suites across every runtime, provider, or dependency change.
