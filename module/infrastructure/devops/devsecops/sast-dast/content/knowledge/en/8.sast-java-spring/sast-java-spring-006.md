# Detecting Unsafe Deserialization and Risky XML Parsers

A Spring API may receive JSON, XML, a configuration file, or binary data from outside. When the application **converts bytes/text into objects or XML structures**, that processing step becomes a **trust boundary**: data supplied by a client, partner, or queue turns into function calls, objects, and resources used by the program. Two major risk groups are **unsafe deserialization** and **insecure XML parsing**, notably **XML External Entity (XXE)**.

Within the **SAST Java and Spring** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides you through finding dangerous spots with **Semgrep and CodeQL**, reading and verifying alerts, distinguishing true root causes from false positives, applying safe configurations, and retesting in CI/CD. Dynamic testing with **OWASP ZAP** or complementary API tests only evaluates reachable paths on the running application; their results do not replace source and parser-configuration reviews.

**After this lesson, you will be able to:**

- Distinguish object deserialization risks from XML external entity risks, even though both accept data from untrusted parties.
- Recognize Java/Spring APIs requiring review: `ObjectInputStream`, `XMLDecoder`, deserialization libraries, Jackson polymorphism, JAXP DOM/SAX/StAX, JAXB, and XML converters.
- Trace **data source → conversion/decoding → sensitive API → impact**, accounting for wrappers, filters, and runtime configuration.
- Propose fixes by dropping unsafe formats when possible, restricting types, disabling DTD/external entities, capping resources, and retesting.
- Build regression test cases and establish evidence-based CI/CD quality gates instead of merely counting alerts.

> **Assumptions:** Examples use modern Java and Spring Boot illustratively. XML security properties and features depend on the actual JDK version, parser library, and provider. When a provider does not support mandatory security settings, processing must **fail closed** rather than continuing to parse with weak defaults.

## 1. Identifying the Two Risk Classes

| Aspect | Unsafe Deserialization | Insecure XML Parser / XXE |
|---|---|---|
| Input | Java binary streams, object graphs, dynamically typed payloads, object XML | XML containing DTD/entities, external schemas, stylesheets, XInclude, or external resource references |
| Sensitive point | Object construction APIs, class resolution, deserialization callbacks/hooks | Parsers or transformers permitting external resource access and entity expansion |
| Potential impact | Unintended behavior via classpath gadgets, DoS, object state manipulation, type-assumption bypasses | Internal file reads, SSRF, data leakage, or DoS via entity expansion, depending on environment |
| Key conditions | Does an attacker control bytes/type metadata? What classes do the classpath and filters permit? | Are DTD/external entities enabled? Can the parser access the filesystem/network? |
| SAST indicators | `ObjectInputStream.readObject()`, `XMLDecoder.readObject()`, other deserialization APIs, unconstrained polymorphic typing | `DocumentBuilderFactory`, `SAXParserFactory`, `XMLInputFactory`, `SchemaFactory`, `TransformerFactory` lacking safe settings or enabling external entities |
| Risk reduction | Do not accept native Java serialization externally; use explicit DTOs/schemas; restrict types, validate data | Disable DTD/entities and external access when unneeded; allowlist only trusted resources if strictly required |
| CWE reference | **CWE-502** | **CWE-611**; entity expansion variants also relate to **CWE-776** |

**Do not conflate them:** XML is a data format that can be processed safely when parsers are properly configured. JSON is likewise not automatically safe if an application lets clients pick arbitrary classes to instantiate. Risk depends on **object-creation mechanisms, parser privileges, and data sources**.

### Data Flow Model

```mermaid
flowchart TD
    A["Client / file upload / queue / webhook"] --> B{"Received format?"}
    B -->|Java serialized bytes / type metadata| C["ObjectInputStream / XMLDecoder / polymorphic mapper"]
    B -->|XML| D["DOM / SAX / StAX / JAXB / transform"]
    C --> E{"Type restriction + trust boundary?"}
    D --> F{"DTD, entities, external access blocked?"}
    E -->|No| G["Risk of object instantiation / gadgets / DoS"]
    F -->|No| H["Risk of XXE / SSRF / entity expansion"]
    E -->|Verified| I["Validate DTO + regression tests"]
    F -->|Verified| I
```

## 2. Identifying Data Sources and Paths in Spring

A scanner may alert only at `readObject()` or `parse()`. An evaluator must connect that call to where the data **comes from**, how it is **transformed**, and what **controls** are applied.

| Common Source | Spring/Java Example | Verification Questions |
|---|---|---|
| HTTP body | `@RequestBody`, `HttpServletRequest.getInputStream()` | Which content types are accepted? Who authenticates? Can any client control the body? |
| Uploaded files | `MultipartFile.getInputStream()` | Are size, format, and uploader restricted? Is the file parsed directly? |
| Events/messages | Kafka/RabbitMQ consumers, webhook handlers | Is the producer trusted? Can payloads be forged or tampered with? |
| Stored data | DB blobs, object storage, caches | Who originally wrote the data? Does storage become an untrusted source upon read-back? |
| Configuration files | XML imports, batch files, partner documents | Can outsiders or other systems modify contents? |
| Internal APIs | Services calling `XmlHelper.parse` or `BinaryDecoder.decode` | Which parser does the wrapper hide? Are protections enforced inside? |

**Note on trust boundaries:** Data from an internal queue or database is not inherently safe. If a client can write data into a store and wait for a worker to read it back, that still forms a path from an untrusted source to a sensitive API (*second-order*). Conversely, a deserialization API reading only bytes created and integrity-protected by the server itself carries a different risk level. Record evidence; never dismiss an alert solely because a system is labeled "internal."

In Spring Boot, serialization/deserialization can also occur inside **HTTP message converters**, framework mappings, SDK libraries, caches, or session stores. Searching only for `new ObjectInputStream` in controllers can miss paths inside dependencies or wrappers.

## 3. Native Java Deserialization: Detection and Verification

### Code Requiring Alerts

An endpoint accepting HTTP bytes and reconstructing a Java object:

```java
@RestController
class ImportController {
    @PostMapping(
        path = "/api/import/object",
        consumes = "application/octet-stream"
    )
    public ResponseEntity<String> importObject(HttpServletRequest request)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in =
                     new ObjectInputStream(request.getInputStream())) {
            Object value = in.readObject();  // REVIEW POINT
            return ResponseEntity.ok(value.getClass().getSimpleName());
        }
    }
}
```

This is an **unsafe example**, not for deployment. Data from `request.getInputStream()` flows directly to `ObjectInputStream.readObject()`. Native Java deserialization can reconstruct an object graph spanning many classes; this process is not equivalent to "simply creating one DTO." Certain classes execute behavior during reconstruction; whether exploitation is possible depends on the **classpath, filters, and runtime configuration**.

APIs/operations to look for in code:

- `new ObjectInputStream(...)`, `readObject()`, `readUnshared()`, and where the input stream originates.
- `java.beans.XMLDecoder.readObject()`, which decodes objects from XML via its own mechanism and can trigger dangerous behavior on controlled data.
- Helpers such as `org.springframework.util.SerializationUtils.deserialize(...)` or `org.apache.commons.lang3.SerializationUtils.deserialize(...)`; confirm exact library names and versions in use.
- Custom APIs like `CacheCodec.restore(bytes)` or `ImportService.fromBinary(...)` invoking sensitive deserialization calls internally.
- Libraries relying on **type metadata** inside payloads to pick classes; evaluate these as covered below rather than assuming all JSON implies native Java deserialization.

**Key observation:** The `readObject()` call itself is a **review point**, not sufficient alone to confirm CWE-502. Verification requires inspecting byte origin, permitted classes, object filters, depth/size limits, process privileges, and reachability.

### Preferred Remediation: Use Schema-Driven Data and Fixed Types

For external APIs, avoid native Java serialization; use JSON with concrete DTOs, data constraints, and server-side validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record ImportRequest(
    @NotBlank String name,
    @Size(max = 30) String description
) {}

@RestController
class SafeImportController {
    @PostMapping(
        path = "/api/import",
        consumes = "application/json"
    )
    public ResponseEntity<Void> importData(
            @Valid @RequestBody ImportRequest input) {
        // Pass validated DTO to controlled business logic.
        // Also verify permission to perform import before saving.
        return ResponseEntity.noContent().build();
    }
}
```

This example targets Spring 6+/Boot 3+ using the `jakarta.validation` namespace; older projects may use a different namespace. Bean Validation does not replace **authorization**, whole-request size limits, or downstream sink controls. Record-based DTOs constrain the schema, yet you must avoid configuring mappers to pick arbitrary classes from payloads.

**If native serialization must be retained** in a legacy system, consider an `ObjectInputFilter` with a very narrow type allowlist, depth/reference/size bounds, byte-origin controls, and reduced process privileges. A filter is a **mitigation layer**, not a license to let untrusted data instantiate arbitrary objects. Verify the filter is applied **before** `readObject()` runs, test with valid and invalid objects, and never swallow filter exceptions or fall back to an unfiltered deserialization stream.

### Jackson: When JSON Turns into Arbitrary Class-Selection Risk

Spring MVC commonly uses Jackson to bind JSON to DTOs. Default mapping to a **concrete type** is not equivalent to native Java serialization. Watch for **polymorphic type handling**, where classes are chosen from client-supplied metadata, especially when resolving overly broad classes.

Code needing close review:

```java
// CODE REQUIRING REVIEW: do not use with untrusted JSON.
ObjectMapper mapper = new ObjectMapper();
mapper.activateDefaultTyping(
    permissiveTypeValidator, // Assumes validator allows overly broad classes.
    ObjectMapper.DefaultTyping.NON_FINAL
);
Object data = mapper.readValue(untrustedJson, Object.class);
```

This shows an **overly permissive configuration**: actual risk depends on the validator, base type, classpath, type policies, and Jackson version. Never infer that every `@JsonTypeInfo` or polymorphic model is automatically exploitable.

Appropriate measures include **mapping into concrete DTOs**, permitting only truly needed subtypes, and avoiding `Id.CLASS`/`Id.MINIMAL_CLASS` from untrusted clients if they allow arbitrary class selection; when polymorphism is necessary, prefer logical type identifiers with an explicit subtype allowlist and verify mapper settings. Declaring a `PolymorphicTypeValidator` only helps when its policy is genuinely strict.

## 4. XML: Which APIs Expose XXE?

XML includes **Document Type Definitions (DTD)** and **entities**; depending on configuration, parsers may open external filesystem or network resources. If XML is externally controlled, that can enable XXE. Some parsers also risk excessive resource consumption via entity expansion or complex XML structures.

Example Spring endpoint receiving XML:

```java
@PostMapping(
    path = "/api/import/xml",
    consumes = "application/xml"
)
public ResponseEntity<String> importXml(HttpServletRequest request)
        throws Exception {
    DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
    DocumentBuilder builder = factory.newDocumentBuilder();
    Document document = builder.parse(request.getInputStream());
    return ResponseEntity.ok(document.getDocumentElement().getTagName());
}
```

This **code must be audited** because it configures no DTD/external-access policy. Safety cannot be concluded from the API name alone: defaults vary by parser provider, version, and system configuration. From a secure design standpoint, any endpoint accepting untrusted XML must explicitly verify **whether DTDs and external access are disabled**.

### Inventory of Java XML APIs to Audit

| API / Group | How XML Enters | Settings to Inspect |
|---|---|---|
| `DocumentBuilderFactory` / `DocumentBuilder` | `parse(InputStream/File/...)` | DOCTYPE, external general/parameter entities, external DTD, XInclude, access controls |
| `SAXParserFactory` / `SAXParser` / `XMLReader` | `parse(...)`, `parse(InputSource)` | DTD/entity features on parser/reader; EntityResolver if needed |
| `XMLInputFactory` / `XMLStreamReader` (StAX) | `createXMLStreamReader(...)` | `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and provider external access |
| `Unmarshaller` (JAXB/Jakarta XML Binding) | `unmarshal(InputStream, Source, ...)` | The **actual** XML parser/Source supplied to the unmarshaller; never assume JAXB blocks XXE automatically |
| `SAXTransformerFactory` / `TransformerFactory` | XSLT/transform | External stylesheets, document(), and import/include mechanisms |
| `SchemaFactory` / `Validator` | XSD validation | Schema import/include, external schemas/DTDs |
| `XMLDecoder` | XML into Java objects | Object deserialization risk; not solved merely by disabling DTDs |
| Spring XML converters/OXM | HTTP body into objects | Underlying parser used by converter or mapping library, and XML source settings |

**Do not search only for the word `parse`.** `Unmarshaller.unmarshal` or `Transformer.transform` can invoke parsers underneath. An XML-to-DTO library may instantiate its own internal XML parser; review source/config and library versions to verify. For `SchemaFactory` or XSLT, disabling external general entities on a separate DOM parser does not protect the entire schema/stylesheet pipeline.

## 5. Configuring a DOM Parser Safely When DTDs Are Unneeded

If business logic **does not require DTDs**, the simplest approach is **disallowing DOCTYPE**, restricting external access, and disabling XInclude. Example:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

final class SecureXml {
    private SecureXml() {}

    static Document parse(InputStream xml) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

        // Reject all DOCTYPE declarations, including internal DTDs.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);

        // Complementary flags, effective when the provider supports JAXP/Xerces features.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd", false);

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(xml);
    }
}
```

**Understanding the controls:**

- `disallow-doctype-decl` directly rejects DOCTYPE; when DTDs are unnecessary, this is the clearest policy.
- `external-general-entities`, `external-parameter-entities`, and `load-external-dtd` block loading external entities/DTDs when supported by the provider.
- Setting `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` to the empty string restricts protocols for external resource access on applicable JAXP APIs.
- `FEATURE_SECURE_PROCESSING` assists with certain resource limits and security behaviors, yet **does not replace** disabling DTDs and external access.
- `setXIncludeAware(false)` and `setExpandEntityReferences(false)` are complementary settings; setting `setExpandEntityReferences(false)` alone **is insufficient to block XXE**.

**Fail closed:** Depending on the JAXP provider, `setFeature`/`setAttribute` may throw an exception if unsupported. The example intentionally does not swallow exceptions. If an application catches errors and silently proceeds with a default factory, the security policy is disabled. Choose a compatible parser/provider and add tests confirming the flags truly take effect.

Request size limits, node counts, XML depth, and processing timeouts still need separate enforcement to mitigate DoS. Never load untrusted XML from production data into test tools without authorization.

### When XML **Requires** Partial DTDs or Schemas

You cannot disable everything if business workflows depend on DTDs/schemas. In those cases, design a **trusted resource allowlist**, use a controlled catalog/resolver, lock down arbitrary network access, and enforce resource limits. Verify every parser, schema validator, and transformer separately; an EntityResolver returning safe data only helps if every relevant resource lookup passes through that resolver.

To avoid SSRF, do not rely on simple string filtering of URLs. Process filesystem/network permissions and egress policies add another defense layer alongside parser settings.

## 6. StAX, JAXB, and Converters: Protecting the Right Layer

When using **StAX**, the properties disabling DTDs and external entities differ from DOM:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;

public static XMLStreamReader openXml(InputStream input) throws Exception {
    XMLInputFactory factory = XMLInputFactory.newFactory();
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
    return factory.createXMLStreamReader(input);
}
```

This is a minimal example for **JAXP StAX**: supported properties and behavior vary across providers. Add provider/JDK external-access policies where supported, verify settings with fixtures, and manage closing `XMLStreamReader` and `InputStream`. If setting an unsupported property causes code to ignore errors, do not consider the parser protected.

With **JAXB**, supply a safely configured `XMLStreamReader` or `SAXSource` to `Unmarshaller` when supported by the API, rather than assuming `unmarshal(InputStream)` inherits flags set on **some other factory**. Conceptual flow:

```java
// Usage idea: create JAXBContext/Unmarshaller for a fixed DTO,
// use a safely configured XMLStreamReader and pass the reader to unmarshal.
try (InputStream input = upload.getInputStream()) {
    XMLStreamReader reader = openXml(input);
    try {
        // With compatible JAXB, use the unmarshal(XMLStreamReader) overload.
        Object result = unmarshaller.unmarshal(reader);
        // Verify expected DTO type and validate business data.
    } finally {
        reader.close();
    }
}
```

Variables `upload` and `unmarshaller` in the snippet are assumed properly declared in the application. Never assume the overload behaves identically on every provider without testing. If JAXB processes a `Source` using its own default parser or a Spring converter creates its own parser, inspect the **actual parser path** rather than just external setup code.

**XSLT and XSD:** `TransformerFactory`, `SchemaFactory`, and `Validator` must be configured with their corresponding external resource limits (such as `XMLConstants.ACCESS_EXTERNAL_DTD`, `XMLConstants.ACCESS_EXTERNAL_STYLESHEET`, and `XMLConstants.ACCESS_EXTERNAL_SCHEMA` where supported). They handle resource imports distinct from ordinary entities. Never infer that locking down `DocumentBuilderFactory` automatically locks down schema imports or XSLT `document()` on a separate factory.

## 7. Detection with SAST: Semgrep and CodeQL

### Build an Inventory Before Concluding

Suggested API names to locate across codebases and inspect manually:

| Category | Search Indicators | What to Verify |
|---|---|---|
| Native deserialization | `ObjectInputStream`, `readObject`, `readUnshared` | Where do bytes come from? Are filters, class allowlists, and resource limits present? |
| Deserialization helpers | `SerializationUtils.deserialize`, `XMLDecoder` | What implementation does the helper use? Can it receive untrusted payloads? |
| Jackson polymorphism | `activateDefaultTyping`, `@JsonTypeInfo`, `PolymorphicTypeValidator` | Can clients select overly broad types? Which base type, validator, and subtypes are allowed? |
| DOM/SAX | `DocumentBuilderFactory`, `SAXParserFactory`, `XMLReader` | Does the parser allow DTD/external entities? Which flags are set before parsing? |
| StAX | `XMLInputFactory`, `createXMLStreamReader` | DTD and external entity properties, provider, XML origin? |
| XML mapping/transform | `Unmarshaller`, `TransformerFactory`, `SchemaFactory` | Does each layer enforce its own external access settings? |

Do not treat API name matches as proof of a vulnerability. SAST supplies **candidates requiring inspection**, while confirmation depends on data flow, configuration, classpath, parser provider, and actual call paths.

### Semgrep Examples: Simple Rules Auditing Sensitive Calls

These rules illustrate locating **ObjectInputStream instantiation** and **explicitly enabling external general entities**:

```yaml
rules:
  - id: java-native-deserialization-entrypoint-review
    languages: [java]
    severity: WARNING
    message: Review data source and ObjectInputFilter before deserializing.
    pattern: new ObjectInputStream(...)

  - id: java-xml-external-general-entities-enabled
    languages: [java]
    severity: ERROR
    message: External general entities are enabled; verify XXE.
    pattern: $FACTORY.setFeature("http://xml.org/sax/features/external-general-entities", true)
```

If saved in `rules/java-serialization-xml.yml` in a lab repo, a test run might be:

```bash
semgrep scan --config rules/java-serialization-xml.yml --json --output sast-java.json .
```

**Intentional limitations of these rules:**

- The first rule matches **API construction**, not proof that untrusted bytes reach `readObject`. It may flag legitimate, tightly bounded internal native serialization; triage is required.
- The second rule matches **enabling external general entities with literal true**. It misses unconfigured parsers, other XML readers, dynamically computed true booleans, or factories built inside wrappers. Absence of alerts **does not prove XXE is blocked**.
- For higher accuracy, extend into engine-appropriate taint/source-to-sink rules: define HTTP/queue inputs as sources, `readObject` or unhardened XML parsers as sinks, alongside wrappers and configuration states. Never claim a sample rule traces every cross-file path.
- Every pattern excluding safe parsers must have **negative tests**; never write broad suppression patterns ignoring all `setFeature` calls.

### Where Does CodeQL Provide Deeper Analysis?

CodeQL leverages type information, call graphs, and data flow in a Java/Kotlin database to find suspicious paths missed by string matching, **when supported by queries and library models**. When reading reports:

1. Check query ID/CWE, file/line, flagged API type, and **code flow** if provided.
2. Confirm whether input genuinely comes from HTTP, queues, storage, or client-controlled sources.
3. Check whether wrappers such as `XmlImportService.parse` or `LegacyBinaryCodec.decode` are modeled.
4. Read filter/parser configuration preceding deserialize/parse, plus the deployed provider and version.
5. If flows are missing, check source scope/database extraction, generated code, build profiles, and framework models; **never equate 0 findings with safety**.

Use security query suites matching your project's CodeQL version and language. Query IDs, packs, and support levels can change across versions; avoid hardcoding policies around unverified IDs. In multi-module Java/Spring builds, confirm the database captures controllers, XML helpers, and internal libraries under assessment.

**When scanners disagree:** Semgrep matching `ObjectInputStream` while CodeQL stays silent may mean missing source-to-sink flow in rules/queries, or that bytes originate strictly from a safe source. Read the implementation and test. Conversely, CodeQL may trace through a helper missed by simple Semgrep patterns; that is why combining techniques helps.

## 8. Verification Workflow and Distinguishing False Positives

SAST output should be turned into a record containing:

| Field | Example |
|---|---|
| Identifier | Rule/query ID, CWE-502 or CWE-611 |
| Location | `XmlImportService.java:84`, `LegacyCodec.java:51` |
| Data source | User HTTP upload body, app-generated file, message queue |
| Sensitive sink | `ObjectInputStream.readObject`, `DocumentBuilder.parse` |
| Controls | ObjectInputFilter, DTO allowlist, disallow DOCTYPE, external access settings |
| Runtime | JDK, Spring, Jackson/JAXB/parser provider and versions |
| Evidence | Code flow, parser logs, regression tests, staging runtime results |
| Classification | Confirmed / Needs verification / False positive / Accepted risk |
| Action | Code fix, rule/model update, regression test, assignee |

### Scenario 1: Native Java Serialization Alert

- **Suspicious:** HTTP request body flows to `ObjectInputStream.readObject()` with no filter; prioritize impact assessment.
- **Inconclusive:** `readObject` reads only from an internal cache; inspect who can write to the cache and whether integrity protection exists.
- **Mitigated:** filter blocks classes outside an allowlist, yet you must still inspect allowed classes, graph limits, byte sources, and dependency flaws.
- **Root-cause fix:** when possible, migrate to fixed-schema DTOs and disable native Java byte endpoints; test that old content types are rejected.

### Scenario 2: XXE Alert on DOM Parser

- **Suspicious:** uploaded XML reaches `builder.parse`, DOCTYPE is allowed, and external entities can open resources.
- **Possible false positive:** factory was safely configured before creating the parser in a helper unmodeled by the rule; verify the exact instance, provider, and runtime path.
- **Still risky:** code catches `setFeature` errors and proceeds anyway; parser disables only general entities while leaving external parameter entities or schema fetches active; inspect the entire pipeline.
- **Fix:** apply full configuration to the actual parser or switch to an API/library not needing DTDs; test DOCTYPE rejection and external access limits.

### When Must an Alert Not Be Closed?

**DAST reporting no errors** may mean ZAP never reached the endpoint, lacked authentication, sent the wrong content type, or failed to probe the risky format. **SAST reporting zero findings** may mean unmodeled wrappers, skipped generated code, parsers configured via external libraries, or incomplete CodeQL databases. Two silences do not add up to proof of safety.

For alerts lacking sufficient information, assign **Needs verification** and note missing checks; **never** flip to false positive just to clear a quality gate. Accepted risks require dedicated approvers, rationale, and expiration dates.

## 9. Writing Regression Tests for XML Settings and Deserialization Paths

### Testing DOCTYPE Rejection for DOM

A small self-contained XML document with an internal DTD suffices in a unit test to verify the "reject DOCTYPE" policy:

```xml
<?xml version="1.0"?>
<!DOCTYPE root [
  <!ENTITY greeting "hello">
]>
<root>&greeting;</root>
```

The JUnit 5 test below touches neither files nor external networks:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class SecureXmlTest {
    @Test
    void rejectsDoctype() {
        String xml = """
            <?xml version="1.0"?>
            <!DOCTYPE root [<!ENTITY greeting "hello">]>
            <root>&greeting;</root>
            """;

        assertThrows(SAXException.class, () -> {
            try (var input = new ByteArrayInputStream(
                    xml.getBytes(StandardCharsets.UTF_8))) {
                SecureXml.parse(input);
            }
        });
    }
}
```

When the provider rejects DOCTYPE, `SecureXml.parse` must fail rather than expanding the entity. This test verifies **one specific policy**; it does not replace separate tests for StAX, JAXB, schemas, XSLT, or resource limits if used. Include **positive tests** for ordinary DTD-free XML documents so security fixes do not break valid functionality.

### Testing Rejection of Native Java Serialization from Clients

Once a legacy endpoint is replaced with a JSON DTO, write HTTP integration tests:

| Case | Input | Expected Result |
|---|---|---|
| Valid JSON API call | Schema-compliant JSON body, authorized user | 2xx per API contract; only allowed fields processed |
| Invalid schema | JSON missing required field / oversized value | 4xx; no data created |
| Legacy native Java format | Binary/serialized content type sent to new endpoint | 415 for unsupported media type; deserialization never called |
| Insufficient permissions | Valid JSON, unauthorized user | 403/404 per policy; no side effects |
| Oversized payload | Body exceeding configured limit | 413 or appropriate error status; no further processing |

You do not need gadgets or exploit payloads to prove the new endpoint rejects unsupported formats. If a legacy system must accept Java serialization, write dedicated tests for the **filter allowlist**, size, and object graph; run only in isolated environments with team-controlled fixtures and no dangerous gadget objects.

### What Should DAST / ZAP Do?

In an authorized staging environment, ZAP can:

- Record HTTP requests/responses, confirming XML endpoints are reachable and accept only expected content types.
- Test handling of **benign** XML payloads with a DTD to confirm proper rejection.
- Observe API responses when sending unsupported formats, oversized payloads, or invalid permissions.
- Support active/passive scans within approved scope, while **never relying solely on ZAP alerts** to evaluate native Java deserialization or full XXE exposure.

Never run probes capable of accessing internal files or external networks against unauthorized environments. Impactful checks must run on isolated staging using synthetic data, request caps, and safe log observability.

## 10. Integrating Checks into CI/CD

A sound pipeline combines **early static SAST**, **post-build parser and DTO tests**, and **DAST against the running app**:

```mermaid
flowchart LR
    A["PR modifying Java/Spring code"] --> B["Semgrep: sensitive API rules"]
    B --> C["CodeQL: source-to-sink (if supported)"]
    C --> D["Build + JUnit regressions"]
    D --> E["Deploy isolated staging"]
    E --> F["ZAP + valid API tests"]
    F --> G{"Meets policy?"}
    G -->|No| H["Fix parser/DTO, retest"]
    H --> B
    G -->|Yes| I["Approve release"]
```

**PR-level SAST:** scan Java controllers, message consumers, XML helpers, and serialization wrappers. Collect rule ID, path, line, commit SHA, scanner version, and list of analyzed files. Use high-signal rules for **XML configs enabling external entities**; use "review" rules for APIs that may be valid depending on context. For CodeQL, verify the database did not skip parser-containing modules.

**Build and unit/integration tests:** run JUnit tests asserting DOM/StAX/JAXB configurations reject DTDs and block external access; test endpoints for content types/DTOs, authorization, and request sizes. Ensure runner parser providers do not diverge markedly from production, and test against production-equivalent configs where environments differ.

**Post-staging DAST:** use ZAP/API suites to observe live behavior on reachable endpoints. Maintain account/route inventories, dummy data, and safe scope. Scanners do not automatically prove all gadgets, providers, or deserialization paths were tested.

### Suggested Quality Gate Policy

| Situation | Action |
|---|---|
| Rule confirms external entities enabled on an externally facing parser | Prioritize fix; block promotion per risk policy |
| Native Java deserialization from client-controlled requests without filter/policy | Urgent triage, remediate via DTO migration or verified mitigations |
| `ObjectInputStream` spotted only in internal code | Review byte source/filter; do not assert vulnerability without evidence |
| Parser unit test fails or provider rejects mandatory security flags | Fail check; never continue parsing with weak defaults |
| Semgrep/CodeQL fails to run, database misses targets, or report invalid | Record scan error/coverage gap; never treat as 0 findings |
| Verified finding requiring short-term exception | Record owner, compensating controls, approver, and expiration date |

False positives should be addressed via **rule tuning, wrapper modeling, or narrow documented suppressions**. Never mute an entire "XML parser" category because of a few false positives. Measure **verified finding rate, source-to-sink coverage, parsers covered by security tests, backlog age, and regressions** rather than raw alert counts.

## 11. Hands-on Exercise: Auditing a Configuration Import Service

**Scenario:** A Spring service lets users import profiles via XML; a legacy endpoint still accepts binary configuration files. Source code contains controllers, `XmlProfileParser`, `BinaryProfileCodec`, and a JSON library. You are granted repository and staging access; use synthetic data only.

1. **Build an inventory:** list all endpoints/consumers accepting XML, binary objects, polymorphic JSON, and related wrappers. Record sources, content types, execution privileges, and client-controllable fields.
2. **Run SAST:** scan with sample Semgrep rules and suitable CodeQL configurations (if available); record rule IDs, files/lines, code flows, and scan status. A `new ObjectInputStream` alert must be traced to `readObject` and the byte origin.
3. **Audit XML:** inspect the real parser inside `XmlProfileParser`. Determine whether DTDs, external entities, XInclude, schema imports, or XSLT are enabled, and which provider/version enforces flags. Fix on the exact active factory/parser.
4. **Audit objects:** if accepting client native serialization, plan migration to fixed-schema JSON DTOs. If immediate removal is blocked, propose class-graph and input restrictions as mitigations alongside a deprecation plan.
5. **Write tests:** DOM rejects a small DOCTYPE; normal XML still parses; new endpoint rejects binary content types; invalid schemas create no data. If using JAXB/StAX instead of DOM, test those parsers directly.
6. **Verify on staging:** call valid endpoints with test roles through the ZAP proxy; test a benign XML document containing a DTD and verify rejection; confirm status codes and non-leaky logs.
7. **Report:** summarize findings by CWE, source, sink, controls, remediation, regression tests, unscanned scope, and owner. Attach results to the pre-release pipeline.

### Sample Finding Record

| Field | Sample Value |
|---|---|
| Issue | XML parser can load external entities |
| Source | HTTP file upload `/api/import/xml` |
| Sink | `DocumentBuilder.parse(InputStream)` |
| Cause | Factory does not forbid DOCTYPE/external access along this call path |
| Evidence to verify | Factory configuration, parser provider, DOCTYPE test, staging request trace |
| Remediation | Disable DTD/external resources, fail closed if provider lacks support |
| Regression | JUnit rejects DOCTYPE; normal XML parses |
| Status | Confirmed once evidenced, or Needs verification if gaps remain |

### Self-Check Questions

1. **Does Spring automatically binding JSON to a concrete DTO mean native Java deserialization?** No. Distinguish Java's native object serialization from JSON mapping; still evaluate polymorphic configs if clients can pick types.
2. **Is `ObjectInputStream.readObject()` always an exploitable vulnerability?** No. Check byte origin, classpath, allowlists/filters, and context. However, accepting untrusted bytes over HTTP is a severe risk signal.
3. **Is setting `setExpandEntityReferences(false)` enough to stop XXE?** No. Disable DTDs/external entities and restrict external access on the right parser, verified by tests.
4. **The app uses JAXB rather than DOM. Does configuring a DOM factory elsewhere automatically protect JAXB?** No. Inspect the actual parser JAXB uses or supply a safely configured XML source via supported APIs.
5. **CodeQL reports no XXE, while Semgrep flags `new DocumentBuilderFactory`. Can it be ignored?** No. Inspect parser settings and XML sources; silence from one scanner never dismisses another's alert.
6. **The parser rejects DOCTYPE while accepting valid XML and uses no external schemas/stylesheets. What else needs testing?** Check size/depth limits, malformed inputs, access controls, and any other XML APIs in use.
7. **Should ZAP active scans run against production to prove XXE?** Never without authorization. Use approved environments, synthetic data, safe scenarios, and impact controls.

## 12. Pre-Completion Checklist for Java/Spring SAST Review

- [ ] Distinguished native Java deserialization, Jackson polymorphic mapping, and XML parsing by actual mechanism.
- [ ] Enumerated inputs from HTTP, uploads, queues, caches, DBs, webhooks, and wrappers accepting external data.
- [ ] Located `ObjectInputStream`, `XMLDecoder`, deserialization helpers, DOM/SAX/StAX parsers, JAXB, and XSD/XSLT in scope.
- [ ] For Java deserialization, checked byte origins, permitted classes, filters, graph limits, and DTO migration options.
- [ ] For XML, checked DTDs/external entities/external access/XInclude across every parser/factory processing documents.
- [ ] Protective parser settings apply **before** parsing and **fail closed** if unsupported by the provider.
- [ ] Semgrep/CodeQL rules have positive/negative tests; API name matches are not treated as verified vulnerabilities.
- [ ] JUnit/API regression tests confirm valid XML works, DOCTYPE is rejected per policy, and native binaries are blocked on new endpoints.
- [ ] Staging/DAST evidence gathered within authorized scope without causing unintended side effects.
- [ ] CI separates scanner failures, coverage gaps, findings needing verification, and confirmed flaws; exceptions track owner and expiration date.

**Conclusion:** In Java/Spring, detecting unsafe deserialization and risky XML parsers requires understanding **trust boundaries, actual APIs, and protective configurations**. Semgrep quickly spots review candidates and dangerous settings; CodeQL supports deeper data-flow tracing when queries/models fit. Findings must be verified against code, parser providers, and regression tests. Paired with DAST on staging, teams reduce both false alerts and blind spots while enforcing CI/CD checks that prevent regressions.
