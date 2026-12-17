# Disabling External Entities When Not Needed

This lesson belongs to the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **XML context** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls help prevent injection and XSS, handle dangerous files safely, and limit data leakage through logs, APIs, and shells.

XML includes features that allow a document to reference external entities and resources. When a parser automatically resolves external entities in an untrusted document, the application can be forced to read resources accessible to its process, send requests to other systems, or exhaust resources while expanding content. This risk category is commonly known as **XML External Entity (XXE)**.

If the functionality does not require DTDs or external entities, the safe choice is to disable DTDs and external entity resolution directly in the parser. Do not rely on checking XML strings with regex, filtering only certain entity names, or assuming that default parsers across all libraries share the same configuration. Configuration must be applied to the actual parser reading the data, tested on the deployed library version, and fail closed if required security options cannot be set.

## 1. What Are XML Entities and External Entities?

An XML entity is a mechanism allowing a name to represent a piece of content. Entities can be declared in a DTD (Document Type Definition) and substituted by the parser when reading the document. An XML document can also reference a DTD or entity defined in an external resource.

At a high level, the relevant types include:

- **Internal general entity:** content declared directly within the internal subset of the DTD.
- **External general entity:** content fetched from an external resource when the parser resolves the entity.
- **Parameter entity:** an entity used inside a DTD; it can be declared or referenced externally and affects how the DTD is processed.
- **External DTD subset:** DTD definitions retrieved from a resource outside the XML document.
- **XInclude:** an XML mechanism that allows a document to merge content from another resource into the XML tree when an XInclude processor is enabled.

Not every XML document needs these features. Many APIs only need to read element structure, attributes, and text; in such cases, DTDs and external entities increase the attack surface without providing any business value.

## 2. Why Disable External Entities?

A parser typically runs with the privileges of the application process. If the parser resolves external references automatically, an untrusted document can cause the process to attempt accessing resources that the sender has no direct permission to access. Impact depends on the library, supported protocols, OS permissions, and network configuration.

Common consequences:

| Risk | How It Arises | Potential Impact |
|---|---|---|
| Local resource reading | Parser attempts to open an external resource referenced in XML | Exposure of configuration files, data, or environment details readable by the process |
| Server-Side Request Forgery (SSRF) | Parser issues a request to a referenced network resource | Access to internal services or network targets the application should not call |
| Blind XXE | Resolution result does not appear directly in the response but triggers side effects | Harder to detect via simple response inspection; can trigger requests or out-of-band signals |
| Entity expansion / resource exhaustion | Parser expands many entities or deeply nested structures | Increased CPU, memory, processing depth, or parse time |
| External DTD retrieval | Parser downloads an external DTD to continue parsing | Unintended outbound connections, external dependency, and increased processing complexity |

Disabling external entities eliminates an attack vector where the parser accesses resources. It does not replace limits on size, depth, node count, processing time, or least privilege. A large or structurally complex XML document can still overload the system if the parser lacks appropriate limits.

## 3. Parser Policy Based on Actual Requirements

Before configuring, determine whether the functionality truly needs DTDs, external entities, or XInclude. For most APIs receiving XML from clients, webhooks, partners, or file uploads, the answer is no.

| Requirement | Recommended Policy |
|---|---|
| Only reading elements, attributes, and text | Disable DTDs, external entities, and XInclude |
| Need to validate XML structure with a trusted schema | Use application-provided schemas; forbid external schemas/DTDs and restrict resource access |
| Need a small set of known internal declarations | Consider a parser or pipeline allowing only the necessary subset; do not enable external resolution |
| Receiving arbitrary XML from users or partners | Disable DTDs/external entities; limit size, depth, time, and node count |
| Processing documents with XInclude | Enable only with a clear business requirement; control sources, paths, permissions, and allowed resources |

**Deny by default** is the appropriate choice when a parser cannot guarantee that external resource resolution is disabled. If a library does not support the required configuration, switch to a safer parser or isolate the processing workflow; never silently continue with unclear defaults.

## 4. Secure Configuration in Java

For the Java DOM parser, configure the factory before creating the builder and parsing documents. The example below illustrates a policy that blocks DOCTYPE and external entities, disables XInclude, blocks external DTD/schema access, and enables secure processing:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new org.xml.sax.SAXException("External entity resolution is disabled");
});
~~~

Feature URIs depend on the implementation/parser. Verify that they are supported by the deployed provider. If a required security feature or attribute is unsupported, the application should abort parser initialization and report a configuration error; never ignore the exception and continue with an unprotected parser. A denying entity resolver serves as an extra defense layer to ensure external resources are not resolved.

`setExpandEntityReferences(false)` and `setXIncludeAware(false)` are helpful, but they do not replace disabling DTDs/external entities and restricting external access. Maintain all controls according to the parser policy rather than picking a single option and assuming XXE is prevented.

For SAX or StAX, configure the respective parsers explicitly. Never assume `DocumentBuilderFactory` settings automatically apply to every parser in the application. With StAX, set DTD and external entity support properties to `false`, and reject external resolvers; if the provider does not support a required property, fail closed.

## 5. Configuration in .NET

In .NET, use `XmlReader` with explicit `XmlReaderSettings` when reading untrusted XML:

~~~csharp
using System.Xml;

var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersInDocument = 1_000_000,
    MaxCharactersFromEntities = 1_024
};

using var reader = XmlReader.Create(inputStream, settings);
while (reader.Read())
{
    // Process nodes according to application schema and business logic.
}
~~~

`DtdProcessing.Prohibit` rejects documents containing a DTD; `XmlResolver = null` prevents the resolver from fetching external resources. The character limits are illustrative examples and must be chosen based on the data contract, system capacity, and limits at other layers. If the application truly needs DTDs, do not switch to unrestricted parsing; design a dedicated policy, control trusted DTD sources, and keep the resolver strictly scoped.

Do not rely solely on runtime version defaults. Construct explicit settings at every XML reading entry point, including auxiliary libraries, SOAP handlers, feeds, configuration loaders, and uploaded documents.

## 6. Configuration in Python with lxml

If using `lxml` to parse untrusted XML, configure the parser not to load DTDs, not to resolve entities, and not to access the network:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
    recover=False,
)

tree = etree.parse(untrusted_stream, parser)
~~~

Options must be verified against the installed `lxml`/`libxml2` version. `resolve_entities=False` prevents substituting entities with resolved content; `load_dtd=False` prevents loading DTDs; `no_network=True` blocks network access; `huge_tree=False` retains parser safety limits; `recover=False` prevents automatically recovering malformed documents in unpredictable ways.

Do not treat `no_network=True` as sufficient to block all resource access: entity resolution and DTD loading must be disabled as required. If DTD declarations do not need to be retained, reject DOCTYPE at the appropriate parser layer. Never enable `resolve_entities=True`, `load_dtd=True`, or `huge_tree=True` merely to make a malformed input pass without assessing the security impact.

For Python applications that only need simple XML handling, consider a library specifically designed for untrusted XML such as `defusedxml`. Regardless of the library used, enforce limits on input size, time, memory, and nesting structure.

## 7. Notes on PHP and libxml

When using PHP, verify the exact PHP and `libxml` versions running in production because default behaviors and APIs have changed across versions. For untrusted data, do not enable options that make the parser substitute entities or load external DTDs unless required by business logic. Avoid casually passing flags such as `LIBXML_NOENT` or `LIBXML_DTDLOAD`; they can trigger entity substitution or DTD loading.

Prefer parser APIs that allow configuring safe resolvers, disabling external resource loading, and enforcing limits. Do not rely on `libxml_disable_entity_loader()` as a universal solution across all versions; this API has been deprecated in newer PHP releases. Follow the documentation for your current runtime, write tests proving external resources are not accessed, and fail closed if the parser cannot be configured according to policy.

## 8. When Business Requirements Need DTD or Schema

Some legacy systems or integration formats may require DTDs, internal entities, or XML schemas. In those cases, do not enable unrestricted external resolution for all documents. Constrain the requirement:

- Use DTDs/schemas packaged with the application or fetched from a trusted repository with version and checksum management.
- Do not let user-provided documents arbitrarily choose `systemId`, URLs, or schema paths.
- Use an allowlisted catalog/resolver mapping known identifiers to controlled local resources.
- Block network and filesystem access outside the permitted resource directory.
- Limit DTD/schema size, entity count, depth, node count, and parse time.
- Isolate parsers that require resource access from the main web process; grant least privilege and monitor activity.

If you only need to validate XML against a schema, provide the schema from the application and configure the schema validator not to load external schemas directed by the XML document. Never allow the sender to control a schema location that the parser fetches automatically. Check both the main parser and the validator, because validation can invoke a separate resource-loading mechanism.

## 9. XInclude, Transformers, and Other XML Processing Paths

Disabling external entities in a DOM parser does not automatically protect every XML processing component. Check:

- SAX, DOM, StAX, and streaming parsers used across different modules.
- XInclude processors that can pull external resources into the document after parsing.
- XSLT transformers that can load external stylesheets or documents if the resolver permits it.
- Schema validators that can fetch schemas referenced in the document.
- SOAP, SAML, RSS/Atom, configuration loaders, and integration libraries that may instantiate their own parsers.
- Tools converting XML to HTML, PDF, or object models that may re-parse content.

Apply equivalent policies at every boundary. Disable XInclude when unused; use denying or allowlisted resolvers for XSLT/schemas; forbid out-of-scope network and file access. If a library wraps an internal parser, locate its official security configuration and verify it via integration tests rather than configuring only the parser invoked directly by application code.

## 10. Resource Limits and Error Handling

Disabling external entities does not mean a parser is immune to denial of service. XML can be very large, deeply nested, contain large numbers of elements or attributes, or cause validators to consume heavy CPU. Additionally apply:

- Input byte limits before parsing and total decompressed size limits if XML arrives inside an archive.
- Limits on element depth, node count, attribute count, text length, and entity count if internal entities are allowed.
- Timeouts/deadlines and CPU/memory budgets for the parser or worker.
- Streaming parsers when there is no need to hold the entire XML tree in RAM.
- Concurrency limits on parse requests and queue/backpressure limits.
- Running complex document processing in least-privilege workers/processes/containers.

When encountering a prohibited DOCTYPE or external reference, reject the document according to the API contract. Return a generic error with a classification code, without exposing file paths, internal URLs, stack traces, or resolver configuration. Do not retry the same input with a weaker parser. Clean up temporary resources and close streams after rejection.

## 11. Testing to Prove External Resolution Is Disabled

Do not rely only on inspecting configuration in source code. Test actual parser behavior on the exact library and runtime version deployed. You can create safe test XML payloads in a test environment containing DTDs or external references pointing to a controlled test endpoint; verify the parser rejects the document or generates no access whatsoever in accordance with policy.

Test matrix:

| Case | Expected Result |
|---|---|
| Valid XML without DTD | Parses successfully and business data is read accurately |
| XML with DOCTYPE when policy forbids DTD | Explicitly rejected; DTD is not loaded |
| External general entity | Not resolved and external resource is not accessed |
| External parameter entity | Not resolved and external resource is not fetched |
| External DTD subset | No outbound network request or external file read |
| XInclude | External content is not included when the feature is disabled |
| Input-specified schema location | External schema is not fetched; only configured trusted schema is used |
| Oversized or deeply nested XML | Terminated at limit; no CPU/memory exhaustion |
| Parser/provider missing required option | Initialization fails closed |
| Library or runtime upgrade | Regression tests confirm policy remains intact |

In the test environment, monitor requests to the mock endpoint and inspect filesystem sandboxes to confirm no unintended access occurs. Never use real internal resources or confidential data as test targets. Check logs to ensure sensitive raw XML or internal resource details are not recorded.

## 12. Common Mistakes

| Mistake | Why It Is Insufficient | Proper Approach |
|---|---|---|
| Only stripping DOCTYPE strings with regex | XML has complex syntax, encodings, and parsing rules; string filtering is out of sync with the parser | Configure the parser to disable DTDs/external entities |
| Only disabling external general entities | Parameter entities, external DTDs, or other resolvers may still be active | Disable all unnecessary external resolution and inspect resolvers |
| Setting resolver to null while leaving DTD unrestricted | Depending on the parser, other features may still expand or fetch resources via their own mechanisms | Explicitly configure DTD, entities, XInclude, schemas, and transformers |
| Only enabling secure processing | This is a supplementary limit layer; not every provider disables external access by default | Set specific features/properties and test |
| Assuming `no_network` blocks local files too | Blocking network access does not necessarily block all resolvers or local file access | Disable entity/DTD resolution and restrict resolvers/file access |
| Parsing with one library then validating with an unconfigured library | The validator may instantiate its own parser and fetch resources | Configure every component and test end-to-end |
| Only checking that responses do not contain unexpected content | Blind XXE may not reflect output in the response | Monitor network/file side effects in the test environment |
| Disabling entities while omitting size limits | Large or deeply nested XML can still cause resource exhaustion | Limit bytes, depth, nodes, time, memory, and concurrency |

## 13. Review Checklist

- [ ] Identified the XML parser, provider, version, and all libraries that parse/validate/transform XML.
- [ ] Parser rejects DOCTYPE when DTDs are not needed.
- [ ] External general entities and external parameter entities are disabled.
- [ ] External DTD loading and external DTD/schema access are blocked.
- [ ] XInclude is disabled if there is no business requirement.
- [ ] Resolvers cannot freely access the network or filesystem.
- [ ] Required schemas and stylesheets come from trusted, version-managed sources.
- [ ] Unsupported security configurations cause initialization to fail (fail closed).
- [ ] Limits exist for size, depth, node count, time, memory, and concurrency.
- [ ] Tests prove no unintended network or file access occurs.
- [ ] All hidden parsers in SOAP, SAML, feeds, uploads, and transformers have been reviewed.
- [ ] Logs do not expose sensitive XML content, paths, or internal details.

## Conclusion

External entities are an XML feature that can cause a parser to access resources outside the document. For untrusted XML, if business logic does not require DTDs or external entities, disable them directly in the parser, disable XInclude, and block resolvers from accessing the network or filesystem. If schemas or DTDs are required, allow only trusted resources via controlled allowlists/resolvers with restricted permissions. Configuration must be applied across every parser, validator, and transformer, fail closed when security options cannot be enforced, and be verified through integration tests. Combine these measures with size, depth, and time limits to mitigate both XXE and resource exhaustion risks.
