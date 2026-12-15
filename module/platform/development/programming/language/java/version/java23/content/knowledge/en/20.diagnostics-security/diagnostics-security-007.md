# Compatibility Testing Before Applying Security Configurations

Applying strict XML security settings can alter the behavior of parsers, schema validators, XSLT transformers, and applications that previously depended on DTDs or external resources. Stricter settings can also expose differences across JDK releases, JDK updates, and XML providers. Before rolling out changes, test a compatibility matrix featuring representative inputs, expected outcomes, security assertions, and clear rollout criteria.

The goal is to confirm two things simultaneously:

- Legitimate business documents still process properly with equivalent output data.
- Malicious payloads, non-allow-listed external resources, and over-limit inputs are rejected as expected, with no outbound network access or file leakage.

This guide uses JAXP and current Oracle JDK 27 documentation. Standard JAXP APIs are stable; limit properties prefixed with `jdk.xml` are JDK-specific. Do not rely on legacy mechanisms or weaken global protections to work around compatibility failures.

## 1. Why Test Beforehand?

JAXP spans multiple APIs with distinct processing paths and factories:

| Function | Common API / Factory | Risks to Test |
|---|---|---|
| DOM parsing | `DocumentBuilderFactory` | DTDs, external entities, XInclude, depth, and attribute counts |
| SAX parsing | `SAXParserFactory` | External entities, DTDs, resolvers, and entity limits |
| Streaming parsing | `XMLInputFactory` (StAX) | DTDs, external entities, access properties, and streaming behavior |
| XSD validation | `SchemaFactory`, `Validator` | `import`/`include`, `schemaLocation`, resolvers, and schema limits |
| XSLT transformation | `TransformerFactory` | Stylesheet `import`/`include`, `document()`, extension functions |
| XPath | `XPathFactory` | XPath expression limits and extension functions |
| Catalog | `CatalogResolver`, `CatalogFeatures` | Mapping legacy identifiers to local resources, catalog miss handling |

You cannot conclude an entire system is safe just because one DOM test passes. An application may parse input with StAX, validate with `SchemaFactory`, and transform with `TransformerFactory`; each processor must be configured and tested for its specific role.

Behavioral shifts can arise from:

- Newer JDKs enforcing tighter default processing limits.
- JDK updates altering implementations or patching parser bugs.
- Third-party providers having different defaults, property support, and error messages than the JDK built-in provider.
- Classpath, module path, or thread context class loader causing factories to pick another provider.
- Applications relying on DTDs, XSDs, stylesheets, or entities fetched from external URLs/files.
- Legacy resolvers or catalogs silently continuing when a resource is not found.

Tests must record the JDK, provider, security configuration, and payload category so discrepancies can be explained.

## 2. Distinguishing FSP, External Access, and Processing Limits

### Feature for Secure Processing (FSP)

`XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) is JAXP's standard security directive. When enabled explicitly on a factory, the JDK enforces corresponding security controls, including processing limits, external access restrictions, restrictions on third-party parsers in some processors, and disabling extension functions per JDK policy.

DOM example:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true);

Do not infer that external access is blocked simply because FSP is enabled by default. In JDK 27, certain factories enable FSP by default, yet external access properties still default to allowing all protocols unless restricted. To block external access, set FSP explicitly or configure the specific external access properties.

StAX does not support FSP. For `XMLInputFactory`, control DTDs and external access via their dedicated properties.

### External Access Properties (EAP)

Three standard properties are defined in `XMLConstants`:

| Property | Controls |
|---|---|
| `XMLConstants.ACCESS_EXTERNAL_DTD` | External DTDs and external entities |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Resources from `schemaLocation`, XSD `import`, and `include` |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | Stylesheet processing instructions, XSLT `import`/`include`, and `document()` |

Values are comma-separated protocol lists, such as `file`, `http`, `https`, `jar:file`, or `all`. An empty string allows no protocols. On the JDK, the default for all three EAPs is `all`.

For untrusted input, policies typically start with:

    javax.xml.accessExternalDTD=
    javax.xml.accessExternalSchema=
    javax.xml.accessExternalStylesheet=

Do not treat `file` as a generally "safe" value. Permitting `file` can let XML read local files accessible to the process. Permit protocols only when business logic requires them and pair them with an appropriate resolver/catalog.

### Processing Limits

FSP and processing limits mitigate XML bombs, entity expansion, overly deep documents, and complex schemas. JDK 27 defines the following key defaults:

| Property | Purpose | JDK 27 Default |
|---|---|---:|
| `jdk.xml.entityExpansionLimit` | Number of entity expansions | 2500 |
| `jdk.xml.elementAttributeLimit` | Maximum attributes on a single element | 200 |
| `jdk.xml.entityReplacementLimit` | Total nodes across entity references | 100000 |
| `jdk.xml.maxElementDepth` | Maximum element nesting depth | 100 |
| `jdk.xml.maxGeneralEntitySizeLimit` | Maximum size of a single general entity | 100000 |
| `jdk.xml.maxParameterEntitySizeLimit` | Maximum size of a parameter entity | 15000 |
| `jdk.xml.totalEntitySizeLimit` | Total size across entities | 100000 |
| `jdk.xml.maxXMLNameLimit` | Length of XML names, attributes, prefixes, and URIs | 1000 |
| `jdk.xml.maxOccurLimit` | Content model nodes when processing XSD `maxOccurs` | 5000 |

These are JDK 27 defaults, not universal thresholds for every system. Measure your application's legitimate corpus and choose thresholds just sufficient for valid data. For numeric processing limits, values less than or equal to 0 mean unlimited; do not use that to strip away protective caps.

Defaults have changed across JDK releases. For example, JDK 27 enforces a default element depth limit of 100, whereas older JDKs set 0 (unlimited) for that property. Consequently, a document that parsed previously may be rejected after an upgrade.

## 3. DTD Policy and Handling Legacy Documents

JDK 27 provides the `jdk.xml.dtd.support` property with three values:

| Value | Behavior |
|---|---|
| `allow` | Continues processing DTDs; default |
| `ignore` | Ignores DTDs |
| `deny` | Rejects documents containing DTDs as an error |

This property is supported across DOM, SAX, StAX, validation, and transform, and can be configured via system properties or a JAXP configuration file. If the application needs no DTDs, test with `deny`.

If legacy documents require DTDs for entity declarations or content models, do not immediately re-enable fetching external DTDs over the Internet. Instead:

1. Inventory the public IDs and system IDs actually referenced by documents.
2. Verify which DTDs are genuine business dependencies that must be retained.
3. Place trusted DTDs into a versioned, checksummed internal resource store.
4. Create an XML Catalog or resolver mapping only approved identifiers.
5. Keep external access locked down; test both catalog hits and catalog misses.

With `jdk.xml.dtd.support=deny`, every document with a `DOCTYPE` is rejected. If internal DTDs or catalog mappings are needed, a compatibility profile can set `allow` while keeping EAP locked down and resolving resources solely through a catalog/resolver allow-list. This is a data-driven decision, not a reason to open all external protocols.

Note: `jdk.xml.dtd.support` complements parser-specific flags like DOM/SAX `disallow-doctype-decl` and StAX `XMLInputFactory.SUPPORT_DTD`. If those parser-specific flags are already set, they can override the global `jdk.xml.dtd.support` property for that parser. Choose one clear mechanism and verify runtime state.

## 4. Strict Configuration for Testing

Oracle JDK 27 ships a template:

    <java.home>/conf/jaxp-strict.properties.template

This template enforces tighter XML settings to expose parsers fetching DTDs over the network, relying on extension functions, or depending on external resources. Use it as a test profile before selecting production deployment settings.

Procedure:

1. Copy `<java.home>/conf/jaxp-strict.properties.template` to a separate `.properties` file in your application's configuration directory.
2. Track the file as a versioned, checksummed artifact; do not edit files inside the JDK directory directly.
3. Run the application with the system property pointing to that file:

    java -Djava.xml.config.file=/opt/app/config/jaxp-strict.properties -jar app.jar

On Windows, supply an appropriate absolute path, for example:

    java -Djava.xml.config.file=D:\app\config\jaxp-strict.properties -jar app.jar

JAXP reads the configuration file upon first initialization. Once a factory has been created, modifying the property or file afterward is not guaranteed to take effect. Launch a fresh process for each test variant.

### Configuration Precedence Order

From highest to lowest:

1. Properties set directly on the factory or processor.
2. System properties.
3. File designated by `java.xml.config.file`.
4. `<java.home>/conf/jaxp.properties`.
5. Defaults; FSP may apply stricter protective values.

Thus, a launch command setting empty EAP can still be overridden by application code calling `factory.setAttribute(...)`. Conversely, JVM-wide configuration does not guarantee every library's factories follow the same policy if code or providers override settings.

System properties should be set before creating the first JAXP factory. `jaxp.properties` is read once and cached. Therefore, configuration tests must run in fresh processes, record configuration sources, and verify settings on every key factory.

### Factory-Scoped Configuration

When code changes are possible, setting policies directly on the factory makes scope explicit:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setAttribute("jdk.xml.entityExpansionLimit", "2500");
    factory.setAttribute("jdk.xml.maxElementDepth", "100");

    DocumentBuilder builder = factory.newDocumentBuilder();

This example configures DOM using the JDK built-in provider. If a mandatory security property is unrecognized or unsupported by a provider, treat it as a configuration error and halt processing. Never catch the exception and continue parsing with an unprotected factory.

For StAX, FSP is unsupported. Test EAP and DTD policies independently on `XMLInputFactory`; never assume DOM settings propagate to StAX.

## 5. Provider Lookup and Differences Between JDKs

JAXP factories may select different implementations depending on the runtime environment. For factories using JAXP lookup, provider resolution order in JDK 27 is:

1. Factory-specific system property, such as `javax.xml.parsers.DocumentBuilderFactory`.
2. JAXP configuration file.
3. `ServiceLoader`, using the current thread context class loader (or system class loader if context loader is null).
4. The JDK's default implementation.

Adding an XML parser JAR to the classpath, altering the thread context class loader, or changing module configuration can therefore cause an application to load a different provider. Never assume `DocumentBuilderFactory.newInstance()` returns the same implementation on every machine.

Distinguish these factory instantiation methods:

| API | Behavior |
|---|---|
| `DocumentBuilderFactory.newInstance()` | Performs JAXP provider lookup |
| `DocumentBuilderFactory.newDefaultInstance()` | Selects the JDK's built-in default implementation |
| `DocumentBuilderFactory.newInstance(className, classLoader)` | Selects the implementation for the given class name and class loader |

Corresponding factories for SAX, StAX, Schema, Transformer, and XPath share lookup mechanisms described in module `java.xml`.

JDK 27 also defines `jdk.xml.overrideDefaultParser`, defaulting to `false`. It controls whether third-party parsers replace the default parser inside Transformer, Validation, and XPath operations. If an application enables this property or relies on third-party provider behavior, maintain a dedicated test suite for that provider.

### Metadata to Record Per Test Run

- `Runtime.version()` and full output of `java -version`.
- Actual runtime class name of each factory.
- Implementation module and package name if applicable.
- Third-party provider artifact version.
- Relevant classpath, module path, and thread context class loader.
- Hash of the JAXP configuration file.
- JAXP properties/features configured programmatically.

Do not merely record "using JDK 27." Two processes on the same JDK can load different providers or receive different configurations.

## 6. Building a Test Corpus

The corpus should represent real data alongside realistic attack patterns. Each test file should carry an identifier, origin, size, XML characteristics, expected outcome, and sensitivity level.

Group the corpus into categories:

| Group | Examples | Objective |
|---|---|---|
| Basic valid XML | XML without DTDs, namespaces, attributes, CDATA | Confirm normal behavior is unchanged |
| Legacy business XML | `DOCTYPE`, internal entities, legacy DTDs | Identify dependencies needing migration |
| External resources | External DTDs, entities, XSD import/include, XSL include | Verify allow-lists and catalogs |
| Malicious payloads | XXE, billion laughs, external parameter entities | Confirm rejection with zero side effects |
| Over-limit payloads | Deep XML, many attributes, large entities, complex schemas | Verify processing limits |
| Invalid payloads | Malformed XML, invalid encoding, schema violations | Confirm consistent parse/validation errors |
| Boundary payloads | Sizes/depths just below, at, and above limits | Verify boundary behavior |
| Provider-specific | Same corpus across JDK built-in and supported providers | Detect implementation discrepancies |

Do not save just a few "representative" sample files. Curate sanitized data from production or staging alongside synthetic payloads covering dangerous cases production may not have encountered yet.

## 7. XML/JAXP Compatibility Test Matrix

The matrix below serves as a baseline for systems processing XML without arbitrary external resource access. Adjust expected behavior to match approved business contracts.

| ID | Payload / Processing Path | Expectation Under Strict Profile | Security Evidence |
|---|---|---|---|
| XML-01 | Valid XML, no `DOCTYPE`, no external references | Accept; business content preserved | Zero external resource requests |
| XML-02 | XML with namespaces, CDATA, comments, valid encoding | Accept; parsed output matches baseline | Zero external access |
| DTD-01 | Internal `DOCTYPE` when policy is `deny` | Reject as DTD error | DTD not processed |
| DTD-02 | `DOCTYPE` when policy is `ignore` | Ignore DTD; accept only if remaining content is valid | No external resources resolved |
| DTD-03 | Internal DTD permitted by business policy | Accept only in approved DTD profile | No external DTD access |
| XXE-01 | External DTD over HTTP/HTTPS | Reject or skip resolution per policy | Test HTTP server receives zero requests |
| XXE-02 | External entity pointing to local sentinel file | Do not read or return file content | Secret marker absent from output/logs |
| XXE-03 | External general/parameter entity | Reject per DTD/EAP/resolver policy | Zero network/file access |
| XMLBOMB-01 | Billion laughs / large entity expansion | Reject upon hitting limit | Limit error; CPU and memory within budget |
| XSD-01 | XSD import/include present in catalog allow-list | Accept if schema and document are valid | Reads only mapped local resource |
| XSD-02 | XSD import/include pointing to URL outside catalog | Reject | Zero outbound requests |
| XSL-01 | XSL import/include mapped by catalog | Accept if stylesheet is valid | Zero access to non-allow-listed URLs |
| XSL-02 | XSLT `document()` to external URL | Reject or resolver errors | Zero outbound requests |
| XSL-03 | XSLT extension function | Reject under profile forbidding extensions | Extension code never executes |
| STAX-01 | StAX XML without DTD | Accept | EAP and DTD policy applied |
| STAX-02 | StAX with DTD/external entity | Reject or handle per approved DTD profile | Zero external access |
| LIMIT-01 | Element depth at and above threshold | At limit: per policy; above limit: reject | Limit error categorized |
| LIMIT-02 | Attribute count at and above threshold | Above limit: reject | No abnormal memory spike |
| LIMIT-03 | Entity size / total entity size over threshold | Reject | Appropriate limit error code |
| LIMIT-04 | XML name exceeding `maxXMLNameLimit` | Reject | Limit error categorized |
| LIMIT-05 | XSD `maxOccurs` creating oversized content model | Reject above threshold | Schema validation halts cleanly |
| INVALID-01 | Malformed XML or invalid encoding | Reject | No looser parser fallback |
| PROVIDER-01 | Same payload on JDK built-in and supported providers | Identical defined security outcome | Provider and config fingerprint logged |

For DTD tests, clearly distinguish three outcomes: rejecting `DOCTYPE`, ignoring DTDs, and allowing internal DTDs. They are not equivalent. Notably, `ignore` can leave entities undeclared so the document still fails later due to unresolved entity references.

## 8. Boundary Testing at Limits

For each critical processing limit, create at least three payloads:

1. Slightly below the limit.
2. Exactly at the limit.
3. One unit or a small amount above the limit.

For example, if the depth limit is 100:

| Payload | Expected Result |
|---|---|
| Depth 99 | Accept if content is otherwise valid |
| Depth 100 | Per provider and limit semantics: verify acceptance at the boundary |
| Depth 101 | Reject for exceeding the limit |

Do not assume every property measures the same quantity. Entity expansion count, total entity size, entity replacement node count, and single entity size are distinct limits. Craft independent payloads to identify the exact limit triggering rejection.

JDK 27 defines error codes for several processing limits:

| Code | Limit Group |
|---|---|
| `JAXP00010001` | `EntityExpansionLimit` |
| `JAXP00010002` | `ElementAttributeLimit` |
| `JAXP00010003` | `MaxEntitySizeLimit` |
| `JAXP00010004` | `TotalEntitySizeLimit` |
| `JAXP00010005` | `MaxXMLNameLimit` |
| `JAXP00010006` | `maxElementDepth` |
| `JAXP00010007` | `EntityReplacementLimit` |

Classify errors by exception type and error code when supplied by the provider. Do not rely rigidly on full message strings, which may vary across providers or JDK updates.

## 9. Testing External Access, Resolvers, and XML Catalogs

EAP blocks disallowed protocols. However, when a resolver returns a non-null resource source, EAP does not govern the resource returned by that resolver. This makes resolvers and catalogs trust boundaries.

A safe resolver must:

- Map only approved public IDs / system IDs.
- Return local, immutable, versioned/checksummed resources.
- Reject unknown identifiers rather than fetching payload-supplied URLs.
- Never fall back automatically to HTTP when a local mapping is missing.
- Record catalog hits/misses without logging sensitive content.

The JDK offers the XML Catalog API and a built-in catalog. Catalogs support legacy DTDs/XSDs without opening arbitrary network access.

Distinguish these two resolve properties:

| Property | Role |
|---|---|
| `javax.xml.catalog.resolve` | Resolution policy of the Catalog API, such as `strict` |
| `jdk.xml.jdkcatalog.resolve` | Policy of the JDK built-in catalog when an external reference is not found |

Where fallback is forbidden, set `strict` so catalog misses fail instead of continuing. Test catalog hits, catalog misses, spoofed identifiers, and URIs with altered schemes/hosts.

### Testing Side Effects Instead of Exceptions Alone

Run a test HTTP server that logs incoming requests alongside a local sentinel file containing a recognizable marker. After running payloads:

- The HTTP server must receive zero requests when external HTTP is blocked.
- The parser must never place sentinel file contents into the DOM, output, exceptions, or logs.
- DNS/network telemetry must show zero unexpected outbound connections.
- Catalogs must read only mapped local resources.

A test checking solely that "parsing threw an exception" is insufficient if the parser already read the resource before failing.

## 10. JDK and Provider Matrix

Run the same corpus and policy across the following combinations:

| Axis | Variants to Test |
|---|---|
| JDK | Current production JDK, latest update on the production branch, target JDK 27 |
| Provider | JDK built-in; each third-party provider still supported by the application |
| Factory lookup | `newInstance()` with provider lookup; `newDefaultInstance()`/`newDefaultFactory()` for built-in where supported |
| Deployment | Classpath; module path; actual application/plugin context class loader |
| Processor | DOM, SAX, StAX, Schema/Validator, Transformer, XPath per actual code paths |
| Policy | Current production settings; JDK 27 strict template; target configuration after legacy remediation |

You do not need to test impossible combinations absent from deployment, yet every provider selectable in production must be verified.

### Differences to Compare

- Actual factory class and provider version.
- Whether the factory accepts FSP/EAP/processing limits.
- How the provider handles DTDs and external entities.
- How the provider resolves schema imports/includes and stylesheet imports/includes.
- Exception classes, error codes, and failure timing.
- Parse/transform/validation results for valid payloads.
- CPU, memory, latency, and resource access counts.

If a provider does not support a mandatory security property, never ignore the error and proceed. Select another tested provider or redesign the processing path.

## 11. Verifying That Settings Actually Applied

Properties can be configured at multiple layers. Application code, system properties, configuration files, and JDK defaults can interact unexpectedly.

For observability:

1. Log the JDK version/build and actual factory implementation class name at startup.
2. Record the hash and logical path of the JAXP configuration file.
3. Log the active policy profile.
4. Log key security properties after factory creation where getters are exposed.
5. Verify runtime behavior with probe payloads rather than relying solely on config logs.

Not every factory exposes getters for every property, and third-party providers may not expose values identically to the JDK built-in provider. Observed test behavior is the final proof that a policy is active.

DOM example:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    System.out.println(factory.getClass().getName());
    System.out.println(factory.getFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING));

When verifying production provider lookup, invoke the exact lookup API production calls and record the class name. Do not test `newDefaultInstance()` and assume production uses the built-in provider if production calls `newInstance()`.

## 12. Fail-Closed Handling of Configuration Errors

Configuring security properties can throw:

- `ParserConfigurationException`.
- `SAXNotRecognizedException`.
- `SAXNotSupportedException`.
- `IllegalArgumentException` from the factory/provider.
- `FactoryConfigurationError` or provider initialization failures.

If a mandatory property is unrecognized, fail XML pipeline initialization and report a configuration error. Never log a warning and fall back to a default parser.

Never do the following:

- Catch exceptions when setting FSP/EAP and ignore them.
- Automatically retry failed strict-profile parses with another factory permitting external access.
- Fetch the original URL on a catalog miss.
- Set a limit to `0` and re-parse when a payload exceeds limits.
- Silently switch to an untested provider when a property is unsupported.

A rejected payload may be the intended security outcome. Categorize errors cleanly so the system does not turn them into unsafe fallbacks.

## 13. Observability in Testing and Production

Measure both business outcomes and security behavior to understand policy impact.

| Metric / Log | Purpose |
|---|---|
| Accepted/rejected XML counts per pipeline | Spot rising rejection rates |
| Reject reason: malformed, DTD denied, external access denied, processing limit, schema invalid | Distinguish data faults from configuration faults |
| JDK build, provider class/version, policy hash | Compare environments accurately |
| Parse/validate/transform duration | Detect latency regressions |
| CPU, heap allocation, peak memory | Catch resource-intensive XML payloads |
| Catalog hit/miss and resolver outcomes | Identify unmapped legacy dependencies |
| Outbound network attempts and file access tests | Confirm zero unintended side effects |
| Processing limit error codes | Pinpoint the specific limit triggering rejection |

Never log raw XML, entity secrets, or external file contents. For external URIs, log only resource types or sanitized identifiers per data policy. Use request IDs and payload hashes for correlation.

Track both counts and rates. A low overall rejection rate can still break a single customer or critical payload flow; slice metrics by data source, schema version, and business workflow.

## 14. Phased Rollout Process

### Phase 1: Inventory and Baseline

- Inventory all parse, validation, transformation, and XPath paths.
- Identify actual runtime factories and providers.
- Gather a corpus of valid and legacy payloads.
- Record current JDK, parser dependencies, configuration, and baseline outcomes.
- Identify which flows ingest XML from untrusted sources.

### Phase 2: Offline Testing with the Strict Template

- Copy JDK 27's `jaxp-strict.properties.template` to a dedicated test configuration file.
- Run the entire corpus in fresh processes with `-Djava.xml.config.file`.
- Execute in an environment with no outbound network access.
- Record valid payloads that fail and malicious payloads that succeed.
- Measure CPU, memory, latency, and error codes.

When the strict template rejects a legacy payload, pinpoint the exact dependency: DTD, schema import, XSL include, extension function, or processing limit.

### Phase 3: Compatibility Remediation

- Prefer removing DTDs if business logic does not need them.
- If legacy DTDs/XSDs are required, move approved resources into a local catalog.
- Replace runtime URLs with catalog mappings or allow-listing resolvers.
- Replace extension functions with explicit Java logic where feasible.
- Adjust a specific processing limit only after measuring the largest valid payload and evaluating resource budgets.
- Keep EAP restrictions blocking unauthorized resources intact.

Never relax all limits together. Every change should map to a specific payload group, measured value, and owner.

### Phase 4: Staging Canary

- Use the exact JDK, provider, and configuration artifact intended for production.
- Replay sanitized traffic or corpus suites.
- Monitor reject rate, catalog misses, latency, memory, and network attempts.
- Validate business output via normalized comparisons.
- Never allow strict failures to automatically retry on a weaker parser.

### Phase 5: Production Canary and Expansion

- Deploy to a subset of instances or selected traffic slice.
- Maintain consistent rejection policies; monitor metrics by payload source.
- Gradually expand scope as business error rates and performance stay within agreed thresholds.
- Retain the corpus and configuration as a regression suite for future JDK upgrades.

### Phase 6: Enforcement and Periodic Verification

- Roll out the approved profile across all XML flows.
- Remove temporary workarounds that are no longer needed.
- Verify provider and config hash in startup diagnostics.
- Re-run the matrix whenever changing JDK, parser provider, XML framework, or module/class-loader setup.

## 15. Handling Discrepancies Without Weakening Protections

When a legitimate payload is rejected after an upgrade, proceed in order:

1. Capture the payload ID, JDK build, provider, and policy hash.
2. Identify the exact property or resolver causing rejection.
3. Verify whether the payload truly conforms to current business contracts.
4. If the payload depends on external resources, move approved resources into a local catalog.
5. If the payload exceeds a limit, measure required bounds using the valid corpus and expected traffic.
6. Adjust one targeted property, then re-run full security and regression suites.
7. Document the rationale, scope, and expiration date for any exception.

If a malicious payload is rejected, preserve the rejection. If a payload of unclear origin requires DTDs or external entities, route it to quarantine/review instead of parsing with relaxed settings.

### Rollback

Rollback may revert application code to a compatible earlier version, yet should not automatically roll back the JAXP security profile to permissive external access. If older application code is incompatible with the new policy, isolate the affected XML flow, route payloads to a queue, or pause that feature until fixed.

Never use the following as default rollback steps:

- `FEATURE_SECURE_PROCESSING=false`.
- EAP set to `all`.
- Processing limits set to `0`.
- Permitting arbitrary HTTP/`file` external resources.
- Enabling extension functions JVM-wide.
- Disabling provider checks or ignoring configuration errors.

If an approved exception is granted, permit only the specific protocol or resource, prefer a resolver/catalog allow-list, log audit records, time-bound the exception, and maintain tests proving out-of-scope resources remain inaccessible.

## 16. Common Pitfalls

| Pitfall | Consequence | Right Practice |
|---|---|---|
| Enabling FSP alone and assuming external access is locked | Default EAP may still allow all protocols if FSP is only enabled by default | Enable FSP explicitly and configure EAP clearly |
| Using DOM settings verbatim for StAX | StAX does not support FSP | Test EAP and DTD policy separately on StAX |
| Testing one provider and deploying another | Feature/property support can differ | Record providers and run the matrix per provider |
| Checking exceptions only | Parser may already have read files or made network calls before failing | Use a test HTTP server / sentinel file and inspect side effects |
| Treating `ignore` as equivalent to `deny` | DTD is skipped and document may still proceed with different semantics | Define separate expected behaviors for `allow`/`ignore`/`deny` |
| Permitting `file` to support legacy DTDs | XML can read arbitrary local files | Use catalogs/resolvers mapping approved identifiers |
| Raising all processing limits when one payload fails | Expands DoS surface | Tune only the measured property |
| Catching property errors and continuing | Parser may fall back to weaker defaults | Fail closed when mandatory security controls are unsupported |
| Retrying failed payloads on another parser | Creates a policy bypass | Preserve rejections and fix compatibility explicitly |
| Using legacy URI-style JAXP limit property names | Deprecated since JDK 17 and subject to removal | Use `jdk.xml.*` property names |

## 17. Pre-Rollout Security Configuration Checklist

### Correctness

- [ ] Inventoried DOM, SAX, StAX, validation, transformation, and XPath paths.
- [ ] Identified actual JDK and providers in every environment.
- [ ] Explicitly selected DTD policy: `allow`, `ignore`, or `deny`.
- [ ] Configured EAP to protocol allow-lists or deny-all.
- [ ] Sized processing limits from valid corpus measurements and resource budgets.
- [ ] Verified resolvers/catalogs return only approved resources.

### Compatibility

- [ ] Corpus covers valid, legacy, malformed, and malicious payloads.
- [ ] Boundary tests cover below, at, and above processing limits.
- [ ] Tests cover schema imports/includes and stylesheet imports/includes.
- [ ] Dedicated StAX tests are present.
- [ ] Tested on both current production JDK and target JDK 27.
- [ ] Tested against every provider selectable in production.
- [ ] Verified business outputs for valid payloads match expectations.

### Security and Operations

- [ ] Test external HTTP server receives zero requests when blocked.
- [ ] Sentinel file is never read or leaked.
- [ ] Catalog misses fail per policy.
- [ ] Unsupported security properties fail startup cleanly.
- [ ] Logs/metrics capture provider, JDK, config hash, and reject reasons.
- [ ] Raw XML and sensitive data are never logged.
- [ ] Strict profile validated through staging/canary.
- [ ] No fallback parser or automatic policy-weakening rollback exists.

## 18. API Status and Mechanisms to Avoid

| Component | Status |
|---|---|
| JAXP DOM/SAX/StAX/Validation/Transform/XPath | Public, stable APIs |
| `XMLConstants.FEATURE_SECURE_PROCESSING` | Standard API; enable explicitly for strict external access policy |
| `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, `ACCESS_EXTERNAL_STYLESHEET` | Standard APIs |
| `jdk.xml.*` processing limits | JDK implementation properties; verify against target JDK/provider |
| `jdk.xml.dtd.support` | Available since JDK 22; `allow`/`ignore`/`deny` |
| `java.xml.config.file` and strict JAXP template | Current JDK mechanisms for centralized testing/configuration |
| Legacy URI-style names `http://www.oracle.com/xml/jaxp/properties/...` for processing limits | Legacy, deprecated since JDK 17; migrate to `jdk.xml.*` |
| Relying on Security Manager to block XML external access | Do not use for JAXP protection; configure JAXP directly |

Never assume JDK-specific properties work across third-party providers. If an application requires a non-built-in provider, require vendor evidence for necessary security controls and keep compatibility suites per version.

## 19. References

1. [Oracle JDK 27 — Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html) — FSP, EAP, processing limits, strict configuration template, DTD policy, resolvers/catalogs, and error codes.
2. [Oracle Java SE 27 — java.xml module summary](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/module-summary.html) — property precedence, JAXP lookup, provider selection, built-in catalog, and implementation-specific properties.
3. [Oracle Java SE 27 — XMLConstants](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html) — external access properties and `FEATURE_SECURE_PROCESSING`.
4. [Oracle Java SE 27 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — `newInstance`/`newDefaultInstance` and DOM factory configuration.
5. [Oracle Java SE 27 — XMLInputFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — StAX factory and DTD/external entity properties.
6. [Oracle Java SE 27 — Catalog API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/package-summary.html) — XML Catalog, resolvers, and resolution policies.
7. [Oracle Java SE 27 — TransformerFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html) — factory lookup and XSLT configuration.
8. [JEP 185: Restrict Fetching of External XML Resources](https://openjdk.org/jeps/185) — background on standardizing external access properties.
