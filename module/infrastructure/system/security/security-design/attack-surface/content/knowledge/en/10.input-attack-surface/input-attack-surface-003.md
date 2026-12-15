# XML input

XML input encompasses all XML data that an application ingests, parses, validates, transforms, or uses to trigger actions. XML appears in SOAP services, SAML assertions, RSS/Atom feeds, SVG images, Office documents, application configurations, import/export files, and integration APIs. Although XML is commonly viewed as a structured data format, processing it can trigger parsers to read external resources, expand entities, load schemas, execute XSLT, or pass data to other components.

In managing the input attack surface, you must inventory both XML ingestion points and every component that processes it: parsers, libraries, schema validators, XSLT engines, gateways, queues, file storage, and downstream services. An endpoint might not parse XML itself yet forward an XML file to another worker; an application might not expose SOAP yet still receive XML via webhooks or import features. Without knowing which parsers XML traverses and how those parsers are configured, an organization cannot properly assess risks such as XML External Entity (XXE), unintended resource access, XPath injection, and denial of service from overly complex XML processing.

The goal is to identify XML sources, restrict structure and size, disable unnecessary parser features, validate data against trusted schemas, control all external resource access, and ensure XML data does not cross trust boundaries unverified. The inventory should link each endpoint with its owner, data type, parser/version, security configuration, dependencies, and verification evidence.

## 1. What is XML input?

XML (Extensible Markup Language) is a text format representing structured data using elements, attributes, and content. An XML document can contain namespaces, comments, processing instructions, DTDs, entity references, and links to schemas or stylesheets. A parser converts XML text into a tree or event stream for the application to read and process.

Simple XML example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:commerce">
  <orderId>ORD-10025</orderId>
  <customerId>CUST-204</customerId>
  <items>
    <item sku="BOOK-01" quantity="2" />
  </items>
</order>
```

This is structured data, yet the application must still decide:

- Which XML versions and encodings are accepted?
- Are DTDs or entity declarations allowed?
- Which namespaces and schemas are trusted?
- Are external schemas, DTDs, stylesheets, or entities fetched?
- What are the maximum size, depth, and element counts?
- Does the parser allow XInclude or XSLT processing?
- Is parsed data checked for permissions and business rules?

XML must not be assumed safe simply because it contains no scripts or is sent with `Content-Type: application/xml`. XML is a data language with complex referencing and processing mechanisms; parser and library behavior determines many practical risks.

## 2. Where XML appears in the attack surface

XML can enter an application from users, partners, internal systems, or uploaded files. When building an inventory, look for both synchronous and asynchronous flows.

| Source | Example | Components that may process XML |
|---|---|---|
| SOAP API | Business web services, accounting services, enterprise integrations | SOAP stack, XML parser, WS-* middleware |
| SAML | SAML Responses, Assertions, Identity Provider metadata | SAML library, XML signature verifier, parser |
| REST/API upload | Endpoints accepting `application/xml` or XML files | API framework, parser, schema validator |
| Webhook/partner integration | XML events or payloads from partners | Gateway, webhook handler, queue worker |
| RSS/Atom | News feeds, calendars, syndicated content | Feed parser, background fetcher |
| SVG | Avatars, illustrations, diagrams, or documents | Image library, browser renderer, thumbnail worker |
| Office/OpenDocument | DOCX, XLSX, PPTX, ODT, and ZIP/XML-based formats | Archive extractor, XML parser, document converter |
| Configuration | Config files, policies, deployment metadata | Framework config loader, custom parser |
| Import/export | User lists, orders, accounting data | Batch jobs, ETL, migration workers |
| Message queue | XML messages sent between services | Consumer, deserializer, integration middleware |
| XSLT transformation | Converting XML to HTML, text, or another XML | XSLT processor and extension functions |

A system may ingest XML across multiple layers. For example, a user uploads an SVG; the gateway stores the file; a worker generates a thumbnail; a search service extracts metadata. Each step may use a different parser or library. Checking only the parser at the ingress API misses downstream processing points.

## 3. XML processing pipeline and trust boundaries

An XML processing flow typically involves: receiving bytes, decompressing if needed, determining encoding, parsing, resolving namespaces/entities, validating schema, transforming, mapping to objects, and executing business logic.

```mermaid
flowchart TD
    A[Client / Partner / File] --> B[API Gateway / Upload Handler]
    B --> C[Size and type limits]
    C --> D[Archive extraction if applicable]
    D --> E[XML Parser]
    E --> F[Schema Validation]
    F --> G[Application Mapping]
    G --> H[Business Authorization and Rules]
    H --> I[Database / Queue / External Service]
    E -.-> X[DTD / Entity / External Resource Resolver]
    F -.-> Y[Schema / Import Resolver]
    G -.-> Z[XSLT / Transformation Engine]
```

Key boundaries:

- **Client to gateway:** untrusted data; must enforce size, content type, and rate limits.
- **Gateway to parser:** must identify which exact parser handles the data and whether configurations are inherited.
- **Parser to resolver:** DTDs, entities, or schemas can issue file-read or network requests if permitted.
- **Parser to validator:** schemas may contain imports/includes or external references.
- **Validator to application:** structurally valid XML does not mean business-valid or authorized data.
- **Application to downstream:** mapped data can affect databases, queues, filesystems, or other APIs.

Do not allow parsers to freely access the network or filesystem simply because a document contains a URI. If the application needs schemas or stylesheets, manage those resources as approved dependencies and serve them via a controlled local catalog.

## 4. XML components to understand

Several XML features have direct security implications:

- **Elements and attributes:** core data structures mapped by the application into objects or records.
- **Namespaces:** distinguish element/attribute names across vocabularies; applications must verify the exact namespace rather than comparing only local names.
- **DTD (Document Type Definition):** declares document structure and entities; external DTDs can reference external resources.
- **Entities:** names representing content snippets; entities may be defined internally or reference external sources depending on the parser.
- **External entities:** entities with an external source URI, which can cause the parser to access files or networks if enabled.
- **Parameter entities:** entities used inside DTDs that can expand DTD structure and create additional reference paths.
- **XInclude:** mechanism for including content from other resources into an XML document if supported and enabled in the parser.
- **XSD:** XML Schema describing data types and structure; schemas can import/include other resources.
- **XSLT:** XML transformation language; some processors support resource access or extension functions.
- **XML Signature:** mechanism for digitally signing XML content; applications must verify the exact signed data portion that is actually used.

Not every parser enables all of these features. Behavior depends on the library, version, API, and configuration. Therefore, verify against documentation for the deployed version and test in an approved environment.

## 5. XML External Entity (XXE)

XXE is a vulnerability class that occurs when a parser processes external entities supplied in an XML document and permits references to external resources. Depending on the environment, impacts can include reading local files accessible to the process, sending server-initiated network requests, exfiltrating data via responses or out-of-band channels, and affecting internal services.

A DTD construct can declare an entity with an external source. If the parser allows resolving that entity, it may attempt to fetch the specified resource. In this lesson, it is sufficient to recognize `DOCTYPE` constructs and `SYSTEM` declarations as indicators requiring inspection; never test against real files or internal endpoints outside a purpose-built lab environment.

### Impact types

- **Local file disclosure:** the parser may read filesystem resources the process has permission to read and include the contents in parsed output or logs.
- **Server-side request forgery (SSRF):** the parser may issue server-side requests to referenced network addresses, exposing infrastructure reachability.
- **Out-of-band XXE:** the response does not contain data directly, but the parser initiates outbound connections that another observable channel records.
- **Blind XXE:** the application does not display parsed results, yet resource-access behavior still occurs.
- **Denial of service:** entity expansion or complex DTD processing can exhaust CPU, memory, or network resources.

Exploitability depends on process permissions, permitted networks, parser behavior, and application error handling. A parser running inside a restricted-privilege container with no egress must still be securely configured; network segmentation and least privilege are defense-in-depth impact-reduction layers, not substitutes for disabling unneeded external entities.

## 6. DTDs and external entities

DTDs can declare document structure and entities. In many modern applications, DTDs are unnecessary for business processing. Unless a specific compatibility requirement exists, the safe choice is to reject `DOCTYPE` and disallow external entities.

Review questions:

- Does the parser accept `DOCTYPE`?
- Are external general entities enabled?
- Are external parameter entities enabled?
- Does the parser load external DTDs?
- Is entity expansion or recursive entity resolution allowed?
- Can any custom resolver access files or the network?
- Are resolution errors returned to clients or logged with internal paths?

If a system must support DTDs for legacy business requirements, explicitly define the accepted set of DTDs, serve them from an approved local source, and block resolvers from arbitrary access. Never let input documents choose arbitrary URIs for the parser to fetch DTDs.

## 7. Entity expansion and XML denial of service

XML allows nested or repeated entity definitions. If a parser expands them without limits, a small document can generate massive amounts of data in memory or consume heavy CPU. This scenario is commonly known as Billion Laughs or an entity expansion attack.

Another variant is quadratic blowup: the parser repeatedly processes a large content block many times, causing computational cost to surge. Attacks can occur even without file or network access.

Controls:

- Disable DTDs and entity expansion when unneeded.
- Use parsers with limits on entity count, depth, and total expanded size.
- Limit node, attribute, namespace counts, and text length.
- Enforce processing time limits and abort tasks when thresholds are exceeded.
- Limit request bodies and decompressed file sizes.
- Limit concurrent XML processing jobs and queue depth.
- Run parsers in workers with bounded CPU, memory, and filesystem/network privileges.
- Monitor parse failure rates, processing durations, and resource consumption.

Limiting only the input file size is insufficient. A small document can produce massive structures or content during parsing; processing costs must be bounded both after decompression and after expansion.

## 8. SSRF and parser-initiated resource access

When an XML parser or processor is permitted to fetch external entities, schemas, stylesheets, or XInclude targets, it can issue requests from the server. This is a critical boundary because servers typically have different network access than external users.

Risks to consider:

- Accessing private addresses or internal services that clients cannot reach directly.
- Sending requests to cloud infrastructure metadata endpoints if network and policies allow.
- Reaching internal services lacking authentication because they are assumed to reside only on a private network.
- Exfiltrating data via URLs or requests to systems outside the organization.
- Being abused as a request originator, increasing load or establishing unwanted connections.

The primary control is preventing parsers from resolving external URIs automatically. If schemas or resources must be accessed, use an allowlisted resolver pointing to vetted local copies. At the network layer, restrict parser/worker egress, block unnecessary address ranges, and never rely on URL validation alone to replace network policy.

## 9. XPath injection

XPath is a query language for selecting nodes in an XML document. If an application concatenates user data directly into an XPath expression, input can alter query semantics. Depending on how the application uses results, this can disclose data, bypass authentication checks, or access nodes outside expected scope.

Conceptual example of an unsafe design:

```text
expression = "//user[name='" + userInput + "']"
```

When `userInput` is concatenated directly into the expression, data can be interpreted as part of XPath syntax. A better approach is using APIs that support variable binding or parameterized XPath when provided by the library; otherwise, build expressions from fixed structures and validate input against an appropriate allowlist.

Controls:

- Never concatenate input strings directly into XPath expressions.
- Use library-supported variable resolvers/bindings.
- Restrict node access permissions by data and principal.
- Avoid using a single combined query for both authentication and authorization.
- Verify results per object/tenant at the business layer.
- Limit query complexity and execution time.
- Never return detailed XPath errors or internal XML structure to clients.

## 10. XSLT and extension functions

XSLT transforms XML into XML, HTML, or other text. Some processors support functions to read documents, import/include stylesheets, invoke extension functions, or access external resources. If the stylesheet or transformation-controlling data comes from an untrusted source, the processor may perform actions beyond data conversion.

Review:

- Where do stylesheets originate and who can modify them?
- Are `document()` or external URI accesses allowed?
- Are `xsl:include` and `xsl:import` restricted to approved local resources?
- Can extension functions access the filesystem, network, or invoke code?
- Does the processor enable secure processing mode and access restrictions?
- Are limits enforced on time, memory, recursion, and processed node counts?
- Is transformation output properly encoded when displayed in HTML?

Never execute user-uploaded stylesheets with application process privileges without sandboxing and explicit controls. When only fixed-format transformations are needed, use organization-managed stylesheets and disable unnecessary external access features.

## 11. Schema validation and external resources

XSD helps define XML data structure, types, and constraints. However, schemas can use `include` or `import` to reference other resources. If a validator automatically fetches schemas from URIs inside the document or from an untrusted source, validation itself can cause SSRF, load unexpected dependencies, or use tampered schemas.

Principles:

- Use schemas managed, versioned, and reviewed by the organization.
- Store schemas in local locations or trusted registries.
- Disable external schema access when unneeded.
- Use allowlist resolvers mapping namespaces to approved schemas.
- Never let input documents choose schemas from the Internet.
- Review schema updates through code review and change management.
- Limit the number of imports/includes and dependency depth.
- Verify that both the parser and the validator are securely configured; one safe layer does not compensate for an unsafe one.

Successful validation only indicates that the document conforms to the schema used. It does not prove the sender has permission to perform the action, the data is business-valid, or the content is harmless when displayed or forwarded.

## 12. XML Signature and SAML

XML Signature is used to ensure integrity and origin authentication for a portion of XML data. SAML uses XML to exchange assertions and can use digital signatures to prove assertions come from a trusted Identity Provider.

Common risks:

- Verifying the signature on one node while the application consumes a different node.
- Failing to properly verify issuer, audience, recipient, destination, timestamps, or request correlation.
- Accepting weak signature algorithms or improper configurations.
- Inconsistent XML namespace handling between the signature verifier and application mapper.
- Accepting multiple assertions or multiple nodes with duplicate IDs.
- Using an unsafe parser before signature verification occurs.

For SAML, use a maintained library and follow the provider/standard verification flow. Signature verification must bind to the exact assertion the application consumes; do not roll custom XML Signature logic without appropriate expertise and testing. Disabling external entities in the parser remains necessary even for signed documents, because a valid signature does not inherently stop a parser from accessing external resources.

## 13. Namespaces and XML processing logic

Namespaces distinguish XML vocabularies. Applications must verify the namespace URI, local name, and structure against the schema/contract. Checking only element names while ignoring namespaces can cause an application to accept unexpected nodes or misinterpret the document.

Items to check:

- Namespaces are matched by exact URI, not arbitrary prefix.
- Do not assume prefixes are fixed; the same namespace may use different prefixes.
- Handle default namespaces properly in XPath and mappings.
- Explicitly reject or handle unsupported elements/attributes.
- Do not select nodes using overly broad `local-name()` when a specific vocabulary check is required.
- Verify unique IDs and ID references when using XML Signature or node linking.
- Avoid mapping data with unclear namespaces into sensitive business fields.

## 14. Secure parsers by default-deny principle

A secure parser configuration should enable only genuinely necessary features. For data from users or partners, default to rejecting DTDs, external general entities, external parameter entities, external DTD loading, XInclude, and external schema/stylesheet access unless there is an explicit business requirement.

General principles:

1. Choose a maintained parser with security patches and a supported version.
2. Explicitly identify which parser API is used in each flow.
3. Enable secure processing or equivalent mode.
4. Disable DTDs and external entities when unneeded.
5. Disable XInclude and external resource resolution when unneeded.
6. Use schemas/stylesheets only from vetted sources.
7. Set limits on size, depth, node count, entities, and time.
8. When a library lacks required security configuration, do not silently proceed with unknown defaults; replace the parser or reject processing.
9. Test the configuration at runtime, including asynchronous processing paths.

### Java DOM configuration example

The example below illustrates configuring `DocumentBuilderFactory` to restrict DTDs and external access. Feature names may depend on the parser implementation; applications must verify the actual parser supports the settings and fail closed if security requirements cannot be applied.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

var builder = factory.newDocumentBuilder();
var document = builder.parse(inputStream);
```

This is a configuration illustration, not a snippet to copy verbatim for every parser or Java version. Handle exceptions when features/attributes are unsupported; never ignore configuration failures and proceed to parse. For XSD validation, separately configure `SchemaFactory`/`Validator` to restrict external DTD and schema access.

### Java StAX configuration example

With `XMLInputFactory`, DTDs and external entities can be disabled via StAX API properties:

```java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty("javax.xml.stream.isSupportingExternalEntities", false);
```

Verify the implementation supports these properties and set a resolver that rejects external resources. If mandatory settings cannot be applied, abort processing instead of running the parser in an indeterminate state.

### Python example

For untrusted XML in Python, use `defusedxml` instead of assuming default parsers are safe:

```python
from defusedxml import ElementTree

root = ElementTree.fromstring(xml_bytes)
```

Input size, processing time, and data structures still require limits. Verify library versions and how the application invokes parsers; an application might inadvertently call a different parser in a subsequent step.

## 15. Size and complexity limits

XML can have deep nesting, many nodes, many attributes, huge text blocks, or complex namespaces. Parsers can consume substantial memory even without entity expansion.

Limits to define based on business needs:

- Maximum request body and uploaded file size.
- Maximum decompressed size for ZIP, Office, or archive files.
- Maximum nesting depth.
- Total number of elements, attributes, namespaces, and text nodes.
- Maximum length of text, attributes, and node names.
- Entity count and total expanded size if entities are permitted.
- Timeouts for parsing, validation, and transformation.
- Concurrent XML jobs, queue depth, and worker resources.
- Maximum output size after transformation.

Limits must be enforced across layers: gateway, upload handler, archive extractor, parser, validator, and worker. Limiting only at the gateway may fail to protect workers receiving messages from queues or internally generated files.

## 16. Encoding, MIME types, and multi-format content

XML often declares encoding in its XML declaration and may include a byte-order mark. Applications must use encoding-compliant parsers, reject invalid byte sequences, and avoid transforming data by ambiguously truncating or substituting characters.

Do not trust client-supplied `Content-Type` or file extensions as sole proof. An `.xml` file may not be valid XML; an SVG file is XML yet processed differently by browsers or image libraries; an Office file is an archive containing multiple XML parts. Determine actual format using appropriate parsers/validators, while limiting decompression and inspecting embedded components.

For SVG, consider both XML parsers and browser renderer behavior. SVGs can contain scripts, external references, event handlers, or embedded content depending on context. If the purpose is solely an image, rasterize in an isolated environment using an updated library, strip unnecessary content, and serve under a safe content type. Do not assume disabling XXE in the XML parser is enough to make SVG safe when rendered in a browser.

## 17. Error handling and logging

Parse errors may contain file paths, parser names, stack traces, schema locations, or internal details. Returning those details to clients can expose system structure and aid probing.

Principles:

- Return generic error messages with a reference ID for lookup.
- Write technical logs to access-controlled storage, without logging full sensitive payloads.
- Redact tokens, personal data, and content that may hold secrets.
- Do not log raw external URIs or file paths if they expose internal info; normalize or mask sensitive parts.
- Log parser name/version, request ID, endpoint, size, processing time, and error type.
- Distinguish invalid input errors, policy violations, resource limits, and infrastructure errors.
- Rate-limit repeated parse errors to prevent log flooding.
- Protect logs from tampering and enforce retention per policy.

Do not ignore parse errors and proceed to process a partial XML tree. For business data, partial processing can create inconsistent states or bypass checks. Reject the entire document if the parser/validator fails to complete per contract.

## 18. Designing an XML input inventory

The inventory must record every ingestion point and every significant parser/processor. An endpoint may invoke multiple libraries or push data to workers; therefore, link input sources with downstream processing steps.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identity | XML flow ID, application ID, endpoint ID | Link to assets and entry points |
| Source | User, partner, IdP, file upload, queue, internal service | Determine trust level |
| Interface | Host, path, method, content type, file type | Identify where XML enters |
| Parser | Library, version, API, runtime, worker | Identify processing component |
| Features | DTD, external entity, XInclude, schema, XSLT | Record allowed parser features |
| Resource policy | Size, depth, entity, timeout, concurrency | Bound resources |
| Validation | Schema ID/version, resolver policy, business validation | Define how data is verified |
| Network/filesystem | Egress policy, file access, sandbox, resolver | Assess resource access capability |
| Data | Classification, retention, downstream destination | Assess data impact |
| Ownership | Business owner, technical owner, platform owner | Assign accountability |
| Evidence | Config source, test date, `observed_at`, review date | Traceability and freshness |
| Lifecycle | Active, deprecated, retired, exception | Manage change |

Example record:

```yaml
xml_flow_id: partner-order-import-prod
application: commerce-integration
entry_point:
  type: api_upload
  path: /integrations/orders/import
  content_type: application/xml
source_trust: authenticated_partner
processor:
  library: approved-xml-parser
  version: managed-version
  runtime: integration-worker
parser_policy:
  doctype: disabled
  external_general_entities: disabled
  external_parameter_entities: disabled
  xinclude: disabled
  external_schema_access: disabled
  xslt_external_access: disabled
limits:
  max_input_bytes: 1048576
  max_depth: 32
  processing_timeout_seconds: 5
validation:
  schema_source: local-approved-registry
  business_validation: required
network:
  outbound_access: restricted
downstream:
  - orders-service
  - order-import-queue
owner: commerce-integration
lifecycle_status: active
```

Values are illustrative and must be tuned to actual formats and load. Do not store full XML payloads, credentials, secrets, or personal data in the inventory.

## 19. Scoped XML input testing

Testing must define the endpoint, parser, document type, environment, and impact limits. Prioritize checking parser configurations and safe test cases in a test environment.

The plan should document:

- In-scope applications, endpoints, workers, and parsers.
- Supported XML types and schema versions.
- Test accounts, sender sources, and synthetic data.
- Features to verify: DTD, external entities, XInclude, schema resolution, XSLT.
- Maximum size, depth, duration, request count, and concurrency.
- Permitted worker network egress and filesystem access.
- Excluded assets, third-party systems, and stop conditions.
- Contacts, approval tickets, and evidence storage approach.

Safe verification steps:

1. Identify the actual parser/version at every processing step.
2. Verify whether configurations reject DTDs and external entities per policy.
3. Use valid XML fixtures to verify normal business functionality.
4. Use DTD/entity fixtures that do not access real resources to confirm the parser rejects or handles them per policy.
5. Verify external schemas and XInclude cannot initiate out-of-allowlist access.
6. Use safe-level size/depth boundary test cases to check resource caps.
7. Verify errors do not disclose stack traces, file paths, secrets, or sensitive payloads.
8. Cross-check worker egress logs and filesystem access to confirm parsers do not touch unexpected resources.
9. Verify downstream authorization and that mapped data matches the right tenant/object.
10. After remediation, repeat tests and update the inventory.

Never use resource-exhausting payloads, attempt to read real system files, or call real metadata/private network endpoints outside an approved lab. For XXE/SSRF verification, use canary resources and simulated endpoints controlled by the testing team; never include secrets or production resources in tests.

## 20. Remediation and response when XML risks are found

When a parser is found allowing external entities or an endpoint shows signs of unintended resource access, identify the flow, parser, worker service account, filesystem permissions, and network egress.

Handling steps:

1. Identify affected endpoints, documents, parser/version, workers, and timestamps.
2. Preserve necessary logs and metadata; avoid copying payloads containing secrets to uncontrolled locations.
3. Determine which filesystem paths, networks, or internal services the parser can reach.
4. Temporarily disable external entities/DTDs or restrict resolvers via emergency change process.
5. Restrict worker egress and filesystem permissions to reduce impact.
6. Upgrade the parser/library if patches or safer configurations exist.
7. Inspect file access, DNS, proxy, firewall, and cloud network logs for anomalous behavior.
8. Assess data that may have been read, exfiltrated, or misprocessed; coordinate with incident response if signs of compromise exist.
9. Re-test the parser and downstream flow, then update inventory, owners, and exceptions.

Do not fix only one endpoint if the same parser is shared by multiple applications or workers. Locate all flows sharing the library/configuration and verify impact scope before closing the finding.

## 21. Integrating controls into SDLC and supply chain

XML parsers and transformers typically come from frameworks or third-party libraries. Secure management must encompass dependencies, configurations, and release workflows.

Measures:

- Maintain a catalog of XML parsers, schema validators, XSLT engines, and versions.
- Use supported versions and track security advisories and patches.
- Place secure parser configurations into shared libraries or secure baselines.
- Review any changes enabling DTDs, external resources, XInclude, or XSLT extensions.
- Manage schemas/stylesheets as code: version control, owners, reviews, and trusted sources.
- Add automated tests for parser configuration and security fixtures.
- Inspect both main applications and background workers, batch jobs, and file conversion services.
- Run dependency scanning and track transitive XML libraries.
- Include input/resource limits in API contracts and deployment configurations.
- Ensure production environments enforce appropriate egress policies and filesystem permissions.

Do not assume framework upgrades automatically apply secure configurations to all parsers. An application may pull in multiple XML implementations via different libraries; inventory dependencies and verify actual runtime behavior.

## 22. Risk prioritization and management metrics

Prioritize based on resource reachability, trust level of the XML source, process privileges, data sensitivity, and parser control strength.

| Factor | Assessment question |
|---|---|
| Source exposure | Does XML come from the Internet, partners, internal users, or trusted systems? |
| Parser behavior | Are DTDs, external entities, XInclude, or external schemas enabled? |
| Network reachability | Does the parser/worker have egress to private networks or sensitive services? |
| Filesystem privilege | Which files can the process read, and does it run with overly broad privileges? |
| Resource limits | Are size, depth, entity expansion, timeout, and concurrency limits enforced? |
| Transformation | Can XSLT or extension functions access resources or execute functionality? |
| Data sensitivity | Does XML contain personal data, identifiers, transactions, or secrets? |
| Downstream impact | Can parsed data alter permissions, create transactions, or trigger other services? |
| Monitoring | Are parser version, errors, egress, and processing times logged? |
| Confidence | Has configuration been verified at runtime or only inferred from source/config declarations? |

Cases typically requiring high priority:

- Parsers processing XML from the Internet/partners with external entities enabled.
- Workers holding permissions to read sensitive files or reach broad internal networks.
- Schemas/stylesheets loaded from sender-controlled URIs.
- XML imports capable of triggering privileged actions or bulk data updates.
- Parsers lacking size, depth, or time limits.
- SAML/XML Signatures verified on a node different from what the application consumes.
- End-of-life parser libraries or unverifiable configurations.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of XML input flows with inventoried parser/version | Measures inventory coverage |
| Percentage of parsers rejecting DTD/external entities per policy | Measures XXE control adoption |
| Number of flows with unapproved external resource access | Tracks SSRF/file access exposure |
| Percentage of schemas/stylesheets from trusted registries | Measures XML dependency governance |
| Percentage of XML workers with egress and filesystem restrictions | Measures blast-radius containment |
| Percentage of flows with size/depth/time limits | Measures resistance to resource exhaustion |
| Number of end-of-life parsers/libraries | Tracks dependency risk |
| Remediation time for critical XML findings | Measures remediation effectiveness |

Each metric needs a clear scope, denominator, data source, and cadence. Do not measure merely whether settings exist in code; verify that the runtime parser actually enforces the policy and that all processing paths use that configuration.

## 23. Practical example: reviewing an XML order import feature

A commerce application allows partners to submit XML order files via an upload API. The gateway limits file size, but the worker processes them using an XML parser shared with a document conversion feature. The security team reviews source code, runtime configuration, and network policies.

Findings:

| Observation | Meaning/risk | Remediation direction |
|---|---|---|
| Parser allows DTDs | May enable external entities depending on resolver | Disable DTDs and external entities per business requirements |
| Schema referenced via URI inside document | Parser/validator may initiate unintended network access | Use vetted local schemas and allowlist resolvers |
| Worker has broad egress | Parser or transformer could reach unnecessary services | Restrict outbound network to required dependencies |
| No XML depth limit | Deeply nested structures can exhaust resources | Set depth, node, timeout, and concurrency limits |
| Logs store payload on parse error | Risk of exposing partner data | Log metadata and evidence references, not raw payloads |

The owner confirms imports do not require DTDs, external entities, or Internet-fetched schemas. The team updates the parser configuration, moves schemas into a local registry, restricts worker egress, sets resource caps, and strips raw XML from error logs. Testing uses valid fixtures and DTD fixtures without touching real resources to confirm policy rejection. The inventory is updated with parser/version, schema, endpoint, owner, and review date.

This example shows that file limits at the gateway are insufficient if downstream workers still use unsafe parsers or hold broad network access. Controls must span from ingestion to every XML-processing component.

## 24. Common mistakes

- **Treating XML as passive data:** overlooking DTDs, entities, schemas, XInclude, and XSLT.
- **Checking parsers only at the API:** missing workers, queue consumers, file converters, and batch jobs.
- **Allowing external entities by default:** creating unintended file or network access capabilities.
- **Disabling only external general entities:** forgetting parameter entities, external DTDs, or custom resolvers.
- **Disabling XXE without resource limits:** still vulnerable to DoS from oversized or deeply nested XML structures.
- **Trusting `schemaLocation` from the document:** letting input data control schema sources.
- **Allowing uncontrolled XSLT:** may expose unnecessary resource access or extensions.
- **Using string concatenation for XPath:** allowing input to alter query semantics.
- **Checking only MIME type or file extension:** failing to verify actual format and renderer behavior.
- **Assuming SVG is safe once XXE is disabled:** ignoring scripts and external references in browser contexts.
- **Ignoring parser configuration errors:** allowing the application to continue with unknown defaults.
- **Logging full XML payloads:** exposing sensitive data and enabling log flooding.
- **Treating validation as authorization:** schema-valid XML can still request unauthorized actions.

## 25. XML input management checklist

- [ ] All XML-accepting endpoints, file uploads, queues, feeds, SOAP/SAML, and workers are inventoried.
- [ ] Actual parsers, validators, XSLT engines, versions, and runtimes are identified.
- [ ] DTDs are rejected unless an approved requirement exists.
- [ ] External general entities, parameter entities, and external DTD loading are disabled per policy.
- [ ] XInclude and external schema/stylesheet access are disabled or allowlist-restricted.
- [ ] Parsers enforce secure processing and limits on entities, nodes, depth, size, and time.
- [ ] XML is validated using local schemas or a trusted registry.
- [ ] XPath uses parameter binding or fixed query structures.
- [ ] XSLT and extension functions are used only from trusted sources with restricted privileges.
- [ ] SAML/XML Signatures are verified on the exact assertion/node consumed by the application.
- [ ] Workers run with least-privilege filesystem access and restricted network egress.
- [ ] SVG/Office/archives are processed in separate pipelines with decompression and content limits.
- [ ] Parsed data undergoes authorization and business-rule checks.
- [ ] Error responses do not leak stack traces, file paths, schema locations, or secrets.
- [ ] Logs do not retain sensitive raw XML, tokens, or credentials.
- [ ] Testing has explicit scope, fixtures, canaries, and stop conditions.
- [ ] XML dependencies are updated and tracked for advisories.
- [ ] Inventory includes owner, evidence, review date, and lifecycle status.

XML input is a data-processing surface that can involve resource access, content transformation, and significant resource consumption. When an organization thoroughly inventories parsers and data flows, disables unneeded features, restricts schemas/stylesheets and egress, enforces resource caps, and verifies at runtime, the risks of XXE, SSRF, XPath injection, and XML denial of service are far better controlled across the entire data path.
