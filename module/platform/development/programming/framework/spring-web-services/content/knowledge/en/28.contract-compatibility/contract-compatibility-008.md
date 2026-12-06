# Managing Static WSDLs, Shared XSDs, and Contract Artifact Bundles

In **contract-first** SOAP systems built with **Spring Web Services (Spring-WS)**, the WSDL, XSDs, and security policies form the public interface across services and consumers. A schema edit can affect JAXB classes, endpoint mappings, `SOAPAction`, SOAP Faults, and WS-Security. When individual services copy schemas or auto-generate WSDLs with uncontrolled runtime settings, teams easily end up running incompatible contract versions.

A stable approach treats **WSDL, XSDs, policies, catalogs, and codegen settings as a versioned contract artifact bundle**:

- **Static WSDLs** are stored, reviewed, versioned, and published as deterministic artifacts.
- **Shared XSDs** are organized by clear namespaces and dependency graphs.
- **Contract bundles** package the WSDL, all referenced XSDs, any WS-Policy, an XML Catalog, a manifest, and checksums.
- **JAXB/client stubs** are generated reproducibly from the exact artifact/version using a pinned toolchain.
- **CI compatibility checks** catch contract-breaking changes before servers or clients release.

This lesson belongs to the **Contract Compatibility** chapter of the `SPRING_WEB_SERVICES` module. The goal is keeping SOAP interfaces consistent across multiple services, Java/.NET clients, environments, and versioning cycles.

> **Principle:** a published contract must be a deterministic, re-downloadable, checksum-verifiable version. The runtime server, code generation, and consumer tests must reference the exact same WSDL/XSD bundle. A single WSDL file is insufficient if external imported schemas or policies can drift.

## 1. Why Manage the Entire Contract Bundle?

WSDL 1.1 can embed schemas in `wsdl:types` or reference external XSDs via `import`/`include`. An XSD can import further schemas. WS-Policy may attach at service, binding, operation, or message levels. Saving only the root WSDL while ignoring dependencies prevents consumers from reproducing the contract reliably.

```mermaid
flowchart TD
    A["orders.wsdl"] --> B["orders-v2.xsd"]
    A --> C["WS-SecurityPolicy"]
    B --> D["common-types-v1.xsd"]
    B --> E["money-types-v1.xsd"]
    D --> F["address-types-v1.xsd"]
    G["XML Catalog"] -. resolves .-> B
    G -. resolves .-> D
    G -. resolves .-> E
    G -. resolves .-> F
    H["Manifest + checksums"] --> A
    H --> B
    H --> C
    H --> D
    H --> E
    H --> F
```

| Component | Responsibility |
| --- | --- |
| WSDL | Service/port, binding, operations, messages, SOAP version/action, and endpoint contract |
| XSD | Payload structure, namespaces, elements, types, occurrences, and restrictions |
| WS-Policy | Security assertions that runtime and clients must support and enforce |
| XML Catalog | Maps logical import URIs to managed local schema artifacts |
| Manifest | Version, file inventory, dependencies, codegen settings, and checksums |
| Compatibility report | Evidence of compatible or breaking changes |

Not every service needs every file. However, whenever a WSDL references shared policies or XSDs, those dependencies must be governed and resolved independently.

## 2. Static WSDLs vs. Dynamic WSDLs in Spring-WS

Spring-WS publishes WSDLs in two ways:

- **Static WSDL:** publishes an authored, reviewed WSDL file, e.g., via `SimpleWsdl11Definition`.
- **Dynamic WSDL:** Spring-WS generates a WSDL from schemas and definition config, e.g., `DefaultWsdl11Definition` with `XsdSchema`.

| Criterion | Static WSDL | Dynamic WSDL |
| --- | --- | --- |
| Source of contract | WSDL file managed in repo/artifact | WSDL generated from schemas and configuration |
| Binding/operation control | Direct section-by-section review | Depends on naming conventions and generator |
| Contract diff | Diff the WSDL file | Requires snapshotting generated output |
| Schema change risk | Changes only when artifact updates intentionally | Schema or config edits can alter output |
| Best suited for | Multiple consumers requiring tight control | Simple services where schema is primary source |
| Operations | Keep files and dependencies synchronized | Pin generator and settings |

Static does not automatically mean immutable; stability comes from versioning, reviews, compatibility checks, and immutable publishing. Dynamic WSDLs still fit simple contracts, provided CI snapshots the generated WSDL output to catch shifts in bindings, actions, wrapper elements, and addresses.

## 3. Publishing Static WSDLs in Spring-WS

A typical Spring-WS configuration exposes a bean named `orders`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
public class OrdersWsdlConfiguration {

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        return new SimpleWsdl11Definition(
                new ClassPathResource("contracts/orders/v2/orders.wsdl"));
    }
}
```

With a servlet mapping such as `/ws/*`, the WSDL is typically published under the bean name, e.g., `/ws/orders.wsdl`. The actual URL depends on context path, servlet mapping, reverse proxies, and deployment; verify via HTTP integration tests.

Notes:

1. Place the WSDL at a fixed classpath/resource or artifact location.
2. Ensure relative XSD imports still resolve after packaging into a JAR/WAR.
3. Never leave `soap:address` pointing to `localhost` or dev hostnames in production.
4. Publish/resolve policy imports under governed URIs and versions.
5. Never edit WSDLs inside a running container or rely on mutable shared folders.

### Verifying the Published WSDL

HTTP integration tests should confirm the URL returns valid XML; the root element uses the WSDL namespace; `service`, `port`, `binding`, `operation`, and Faults exist; SOAP version, transport URI, and `SOAPAction` match; all schema/policy imports resolve; and endpoint addresses expose no internal hostnames.

**The WSDL publishing endpoint is not the SOAP POST endpoint.** The URL serving the WSDL often differs from the service URL inside `soap:address`.

## 4. Organizing XSDs by Namespace and Domain

Do not lump every type into one `common.xsd` just because multiple services share it. Split by vocabulary and stable lifecycle.

```text
contracts/
  orders/v2/
    orders.wsdl
    orders-v2.xsd
    ws-security-policy.xml
  shared/
    common/v1/common-types-v1.xsd
    address/v1/address-types-v1.xsd
    money/v1/money-types-v1.xsd
catalog/catalog.xml
manifest/orders-v2-contract.json
```

| Schema | Target namespace | Contents |
| --- | --- | --- |
| `orders-v2.xsd` | `https://example.com/orders/v2` | Orders requests, responses, Faults |
| `common-types-v1.xsd` | `https://example.com/common/v1` | Identifiers, pagination, metadata |
| `address-types-v1.xsd` | `https://example.com/address/v1` | Postal addresses |
| `money-types-v1.xsd` | `https://example.com/money/v1` | Amounts and currencies |

Namespaces identify XML vocabularies, not directories. Never share one namespace across two incompatible structures, and never bump namespaces for comment-only edits that leave wire contracts untouched.

### Import and Include

- `xsd:include` pulls schema components sharing the same `targetNamespace` into the current schema (or chameleon schemas per XML Schema).
- `xsd:import` references a schema in a different namespace; the `namespace` attribute specifies the target namespace.
- Never use `include` instead of `import` when target namespaces differ.
- Govern dependency graphs and avoid hard-to-resolve circular imports.
- Never allow competing definitions for the same QName.

## 5. Shared XSD and Import Example

Shared schema defining `RequestId`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.com/common/v1"
           xmlns:com="https://example.com/common/v1"
           elementFormDefault="qualified">
  <xs:simpleType name="RequestId">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9._-]+"/>
    </xs:restriction>
  </xs:simpleType>
</xs:schema>
```

Orders schema importing the common namespace:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v2"
           xmlns:com="https://example.com/common/v1"
           targetNamespace="https://example.com/orders/v2"
           elementFormDefault="qualified">
  <xs:import namespace="https://example.com/common/v1"
             schemaLocation="../../shared/common/v1/common-types-v1.xsd"/>
  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="com:RequestId"/>
        <xs:element name="orderId" type="xs:positiveInteger"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The relative `schemaLocation` is illustrative. In production, use stable import URIs paired with a controlled XML Catalog or resource resolver; never depend on developer working directories.

## 6. XML Catalog and Dependency Resolution

If a schema imports a public URL, code generators or parsers may reach out to the Internet at build time. The contract then depends on mutable content, network availability, and unexpected external resource access.

An XML Catalog maps logical URIs to managed local artifacts:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
  <uri name="https://schemas.example.com/common/v1/common-types.xsd"
       uri="../shared/common/v1/common-types-v1.xsd"/>
  <uri name="https://schemas.example.com/address/v1/address-types.xsd"
       uri="../shared/address/v1/address-types-v1.xsd"/>
</catalog>
```

The catalog must be wired into the resolving tools: XJC, schema compilers, XML parsers, or resolvers. Simply dropping a catalog file into a repository does not make tools use it automatically.

Measures:

- Builds use local, versioned schema artifacts and can run offline.
- Missing catalog mappings must fail the build, never silently fall back to the network.
- Restrict external DTD/schema access on parsers that do not need external resolution.
- Never treat client-supplied `xsi:schemaLocation` as a trusted schema source.
- Validate URI normalization, redirects, and path traversal inside resolvers.
- Review imports and includes as part of the contract.

## 7. WSDLs Referencing Shared XSDs

A WSDL may embed schemas inside `wsdl:types` or import external schemas:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="https://example.com/orders/v2/wsdl">
  <wsdl:types>
    <xs:schema>
      <xs:import
          namespace="https://example.com/orders/v2"
          schemaLocation="https://schemas.example.com/orders/v2/orders-v2.xsd"/>
    </xs:schema>
  </wsdl:types>
  <!-- messages, portType, binding, and service omitted -->
</wsdl:definitions>
```

This is a fragment, not a complete WSDL. When publishing a static WSDL, consumers must be able to resolve `schemaLocation` from the published URL. Common mistake: WSDL `GET` succeeds while XSD imports point to unpublished files or internal URIs.

| Location | Advantage | Risk |
| --- | --- | --- |
| Relative `schemaLocation` | Easy to package inside a bundle | Breaks if individual files are copied or base URI shifts |
| Absolute versioned URL | Stable, easily shared URI | Requires registry/catalog and immutable hosting |
| Catalog alias | Decouples public URIs from internal storage | Tools must load the catalog properly |

Test the WSDL from its public URL after deployment, not only by parsing source files in the repository.

## 8. Packaging Contract Artifacts and Manifests

A release bundle can look like:

```text
contract-bundles/
  orders/2.3.0/
    orders.wsdl
    schemas/
      orders-v2.xsd
      common-types-v1.xsd
      address-types-v1.xsd
    policy/orders-security-policy.xml
    catalog/catalog.xml
    manifest.json
    checksums.sha256
```

Release bundles must be **immutable**. Once version `2.3.0` is published, its contents must never change under that version. If schemas change, publish a new artifact/version.

Illustrative manifest:

```json
{
  "contract": "orders",
  "version": "2.3.0",
  "wsdl": "orders.wsdl",
  "namespaces": {
    "service": "https://example.com/orders/v2",
    "common": "https://example.com/common/v1"
  },
  "files": [
    "orders.wsdl",
    "schemas/orders-v2.xsd",
    "schemas/common-types-v1.xsd",
    "policy/orders-security-policy.xml",
    "catalog/catalog.xml"
  ],
  "codegen": {
    "tool": "JAXB XJC",
    "bindingFile": "bindings/orders-bindings.xjb"
  }
}
```

Production manifests can add checksums, tool versions, source revisions, and ownership. Never include secrets or passwords in manifests.

SHA-256 checksums verify contents match the released artifact when compared over a trusted channel; they do not replace artifact signing, access control, or provenance.

## 9. JAXB Code Generation Must Be Reproducible

JAXB classes should be **build outputs from contract artifacts**, not hand-edited source. Pin:

- JAXB/XJC plugin and runtime versions.
- JDK/toolchain.
- XSD set and XML Catalog.
- Binding files (`.xjb`) and package mappings.
- Encoding, namespace-to-package mappings, and compiler options.
- Episode files when multiple modules generate schemas together.
- Output directories and clean/regenerate rules.

Example Maven plugin fragment (replace the version placeholder with a pinned version in your build):

```xml
<plugin>
  <groupId>org.jvnet.jaxb</groupId>
  <artifactId>jaxb-maven-plugin</artifactId>
  <version>PINNED_PLUGIN_VERSION</version>
  <executions>
    <execution>
      <id>generate-orders-contract</id>
      <goals><goal>generate</goal></goals>
      <configuration>
        <schemaDirectory>src/main/resources/contracts/orders/v2</schemaDirectory>
        <schemaIncludes>
          <include>orders-v2.xsd</include>
        </schemaIncludes>
        <catalog>src/main/resources/contracts/catalog/catalog.xml</catalog>
        <generateDirectory>target/generated-sources/xjc</generateDirectory>
      </configuration>
    </execution>
  </executions>
</plugin>
```

This is an illustrative example; plugin coordinates, goals, and catalog configuration vary by plugin/JAXB version. With Jakarta XML Binding 3/4, the API package differs from JAXB 2.x (`javax.xml.bind`), so dependencies, generated imports, and runtime must align.

Never hand-edit generated source. If you need to customize Java names, collection properties, or adapters, use managed binding customizations or adapters. Identical inputs + toolchain + config must produce equivalent outputs.

## 10. Shared Schemas Across Multiple Modules

When multiple SOAP services share a common XSD, publish that schema as an **independent versioned artifact**:

```text
orders-contracts 2.3.0
  ├── common-contracts 1.6.0
  ├── address-contracts 2.1.0
  └── money-contracts 1.3.0
```

Never let the Orders build automatically pull "latest common schema." That can alter JAXB output outside the release plan.

Namespace version and artifact version do not have to match. You can republish an artifact with metadata fixes while keeping the XML schema identical. Conversely, changing a namespace changes QNames and can define a new contract version. Do not bump namespaces just for artifact metadata fixes, and never reuse namespaces for breaking changes.

## 11. Versioning and Compatibility

Distinguish artifact updates, compatible schema evolution, breaking changes, and operational contract changes.

| Change | Compatibility likelihood | Notes |
| --- | --- | --- |
| Documentation/comment edit | Usually does not affect wire contract | Check generator annotations |
| Add optional element at end of sequence | Potentially compatible | Strict generated clients still need testing |
| Add required element | Usually breaking | Old clients omit the field |
| Remove element | Breaking for consumers using it | Responses may lose data |
| Change element/type/namespace | Usually breaking | QNames/types change |
| Tighten `minLength`/pattern | Potentially breaking | Previously valid data may be rejected |
| Extend enum | Can break strict consumers | Consumers do not recognize new values |
| Change `SOAPAction`/binding | Integration or breaking change | Routing and client callbacks depend on it |
| Add WS-Security requirement | Potentially operationally breaking | Old clients lack tokens/signatures |
| Change `soap:address` | Operational change | Clients/deployments must update |

Backward compatibility is not merely whether XSD compiles. Verify semantics, generated client behavior, SOAP version, bindings, actions, Faults, WS-Policy, and security.

## 12. Schema Evolution Rules

Example request schema:

```xml
<xs:complexType name="CreateOrderRequestType">
  <xs:sequence>
    <xs:element name="requestId" type="com:RequestId"/>
    <xs:element name="customerId" type="xs:string"/>
    <xs:element name="items" type="ord:OrderItems"/>
  </xs:sequence>
</xs:complexType>
```

Principles:

1. Never change public QNames in a compatible release.
2. Never change `minOccurs`, `maxOccurs`, `nillable`, or sequence order without evaluating consumers.
3. Never tighten patterns or min/max constraints on live traffic without a migration.
4. Extending enums can break strict clients.
5. New optional elements must never silently become mandatory business requirements.
6. Verify how old JAXB consumers handle unknown response elements.
7. When using `xs:any`/wildcards, explicitly constrain `namespace` and `processContents`.
8. Never use `default`/`fixed` to silently alter the meaning of old requests.
9. Breaking changes need a new namespace/operation version or a published migration.
10. Inspect both request and response schemas; directional impacts differ.

Inserting an element mid-`xs:sequence` can render old payloads out of order. Appending an optional element at the end of a sequence is generally lower risk, yet real clients must still be tested.

## 13. WSDL Compatibility: Bindings Are Contracts Too

Identical payload XSDs can still fail to interoperate if bindings change. Check:

- `wsdl:service` and `wsdl:port`.
- `wsdl:portType` operations and input/output/fault messages.
- SOAP 1.1/1.2 bindings and transport.
- `soap:operation` `SOAPAction` and document/literal use.
- Wrapper QNames matching `@PayloadRoot` mappings.
- `soap:address` per environment/proxy.
- WS-Addressing Actions when present.
- WS-SecurityPolicy tokens, signed parts, encryption, and algorithm suites.
- All WSDL/XSD/policy imports resolving without ad-hoc network fetches.

CI can fetch the WSDL from the artifact or test server, resolve dependencies, and compare against snapshots. Do not rely solely on plain string diffs because XML prefixes can change while QName semantics stay equivalent; use XML/WSDL-aware comparison and retain raw checksums for audits.

## 14. Repository and Artifact Strategies

| Strategy | Advantage | Trade-off |
| --- | --- | --- |
| Contract + service monorepo | Synchronized reviews | Coupled releases |
| Dedicated contract repository | Consumers fetch artifacts independently | Requires ownership and publish workflows |
| Maven/Gradle artifact registry | Clear versioned dependencies | Requires packaging and import-path design |
| Git tag release bundles | Strong audit history | Consumers must fetch/package bundles |
| Dedicated schema registry | Catalog, metadata, and governance | Must fit XML/WSDL workflows |

Regardless of tooling, artifacts need an owner, unique versions, immutable publishing, complete dependencies, checksums/provenance, compatibility reports, and migration/retention policies.

## 15. CI Pipeline

```mermaid
flowchart TD
    A["Pull request: contract change"] --> B["Validate XML"]
    B --> C["Resolve imports using XML Catalog"]
    C --> D["Compile schemas and validate WSDL"]
    D --> E["Generate JAXB with pinned toolchain"]
    E --> F["Diff API and generated output"]
    F --> G["Backward/forward compatibility checks"]
    G --> H["Compile server and old-client fixtures"]
    H --> I["SOAP integration/interoperability tests"]
    I --> J["Package immutable bundle"]
    J --> K["Manifest + checksums + provenance"]
    K --> L["Publish versioned artifact"]
```

The pipeline can run XML well-formedness checks, schema compilation, WSDL validation, XJC, generated API diffs, old-client fixtures, SOAP request/response/Fault tests, security policy tests, manifest/checksum packaging, and immutable bundle publishing.

Never let CI silently download schemas from the Internet. Pin plugins, JDK, JAXB runtime, binding configs, and catalogs; unmanaged dependencies must fail clearly.

## 16. Testing Compatibility Against Old Clients

Suppose the server adds an optional `deliveryNote` field to `CreateOrderRequest`:

- Marshal requests using JAXB classes generated from the old contract.
- Send old requests to the new server.
- The new server must parse, validate, and process them properly if backward compatibility is required.
- Verify responses using the new client/schema.
- Test old consumers reading responses with new fields if responses changed too.
- Test unknown/optional fields, namespaces, and sequence order.
- Test `SOAPAction`, operation mappings, Faults, and WS-Security requirements.

Illustrative old payload:

```xml
<ord:CreateOrderRequest xmlns:ord="https://example.com/orders/v2">
  <ord:requestId>req-1001</ord:requestId>
  <ord:customerId>C-42</ord:customerId>
  <ord:items>
    <!-- existing item structure -->
  </ord:items>
</ord:CreateOrderRequest>
```

If the new schema appends the optional element at the end of the sequence, old payloads may remain valid. Verify JAXB unmarshalling, XSD validation, and missing-field semantics.

## 17. Managing Endpoint Addresses per Environment

Static WSDLs contain `soap:address location`. If dev or staging hostnames are committed into artifacts, production consumers may hit the wrong environment.

Approaches:

- Publish environment-specific WSDLs with controlled address rewriting.
- Use placeholders and inject the endpoint URI during deployment.
- Expose a stable public address via an API gateway.
- Have clients load endpoint URIs from environment config/registries rather than hardcoding generated sources.

If rewriting WSDLs at deploy time, snapshot-test the output for each environment. Avoid XML-unaware global string replacements. Never expose internal hostnames, private IPs, or admin endpoints.

## 18. Security When Publishing Contracts

WSDLs/XSDs may be public for partner codegen, yet require controls:

- Publish only partner-facing contracts; never expose internal admin operations.
- Never embed credentials, tokens, or real-data examples.
- Ensure WS-Policy accurately reflects runtime-enforced security requirements.
- Ensure imports never force parsers to fetch arbitrary external entities.
- Configure XML Catalogs/parsers to fail closed on unmanaged URIs.
- Block XXE/DTD/entity expansion in runtime SOAP parsers independently of codegen.
- Never let request `xsi:schemaLocation` dictate which schemas the server loads.
- Retain old versions as long as consumers actively use them per retention policy.
- Enforce authorization on WSDL retrieval if contracts cover internal operations.

Publishing a WSDL does not mean exposing internal implementation details.

## 19. Observing Contract/Runtime Drift

Contracts can drift from the running server if runtime deploys a stale JAR, manually copied XSDs differ in checksum, gateways rewrite addresses wrongly, JAXB was generated from another version, endpoint mappings hold old QNames, or WSS4J enforces stale policies.

| Metadata | Purpose |
| --- | --- |
| Contract name/version | Identifies the served API |
| WSDL/XSD checksum | Verifies runtime artifacts |
| Build/release revision | Traces source and provenance |
| Public WSDL URL | Identifies the contract consumers download |
| SOAP namespace/action | Detects version mismatches |
| JAXB codegen version | Traces generated classes |
| Security policy revision | Detects auth/signature drift |

Diagnostic metadata can be exposed if it leaks no sensitive details. Logs and metrics should carry normalized versions rather than raw SOAP Bodies or tokens.

## 20. Interoperability Testing Across Multiple SOAP Stacks

Clean XJC compilation does not guarantee Java, .NET, and partner stacks interpret the contract identically. Check:

- QNames, namespaces, and qualified elements.
- `elementFormDefault` and `attributeFormDefault`.
- `sequence`, `choice`, `all`, `minOccurs`, `maxOccurs`, and `nillable`.
- Decimal precision, date/time timezones, and binary/MTOM.
- Enums, patterns, and restrictions.
- Optional elements, absent elements, and `xsi:nil`.
- SOAP 1.1/1.2 `Content-Type` and actions.
- WS-Addressing `Action`/`ReplyTo`/`MessageID`.
- SOAP Fault codes/details.
- `UsernameToken`, signatures/encryption, and signed parts.
- HTTP/JMS transport metadata per binding.

**Prefixes are not QName identity**; namespace URI and local name define the QName. Serializers and parsers must still emit namespace declarations and qualified elements compliant with the XSD.

## 21. Process for Updating a Shared Schema

When editing a common XSD imported by multiple services:

1. Identify all dependent services and consumers from manifests and dependency graphs.
2. Classify the change as compatible, conditional, or breaking.
3. Publish a new artifact version if needed; never overwrite published artifacts.
4. Run codegen with the pinned toolchain and updated catalog.
5. Diff generated APIs and WSDL/XSD snapshots.
6. Run client fixtures from older contract versions.
7. Verify new servers handle old payloads if compatibility is required.
8. Update imports, manifests, and checksums.
9. Publish artifacts and migration notes.
10. Roll out with overlap when consumers cannot upgrade simultaneously.
11. Monitor validation failures by contract and client version.
12. Sunset old versions once consumer migration is confirmed.

## 22. Matrix of 40 Contract Management Test Cases

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| C01 | Static WSDL classpath resource exists | Publishes exact WSDL |
| C02 | `GET` public WSDL URL | Valid XML response |
| C03 | Missing `wsdl:service`/`port` | Rejected by CI |
| C04 | SOAP address contains `localhost`/dev host | Caught by release check |
| C05 | WSDL imports relative XSD | Resolves from deployed URL |
| C06 | Import uses versioned URI | Resolved accurately by catalog/runtime |
| C07 | XSD imports shared namespace | QNames/types resolve |
| C08 | Include schema with different namespace | Rejected by validation |
| C09 | Circular schema imports | Detected by CI |
| C10 | Missing catalog mapping | Build fails closed without network fetch |
| C11 | Schema URL redirects to external host | Blocked by resolver/network policy |
| C12 | Checksum mismatches manifest | Artifact verification fails |
| C13 | Overwriting published artifact | Rejected by registry/pipeline |
| C14 | XJC/JAXB version changes | Generated diff reviewed |
| C15 | JDK/JAXB namespace mismatch | Caught by build |
| C16 | Binding file not applied | Caught by generated API diff |
| C17 | Shared XSD changed, consumer un-rebuilt | Caught by compatibility check |
| C18 | Optional element appended to sequence | Old-client fixture tests run |
| C19 | Required element added | Flagged as breaking |
| C20 | Sequence order changed | Compatibility test runs |
| C21 | QName/`targetNamespace` changed | Flagged as breaking change |
| C22 | Pattern/`minLength` tightened | Old payloads tested |
| C23 | Enum extended | Strict consumers tested |
| C24 | `minOccurs`/`nillable` changed | Request/response compatibility verified |
| C25 | `SOAPAction` changed | Mapping/client callback tests run |
| C26 | SOAP 1.1 to 1.2 | Interoperability test runs |
| C27 | Endpoint QName mismatches XSD | Rejected by integration test |
| C28 | Dynamic WSDL output changes | Caught by snapshot diff |
| C29 | Static WSDL differs from snapshot | Artifact diff fails |
| C30 | WS-Security policy changes | WSS enforcement test runs |
| C31 | WSDL advertises policy runtime skips | Drift alert triggered |
| C32 | SOAP Fault detail changes | Consumer fault compatibility verified |
| C33 | Catalog paths after JAR/WAR packaging | Resolves cleanly |
| C34 | External DTD in schema/request | Blocked by parser hardening |
| C35 | Client supplies `schemaLocation` | Server never fetches arbitrarily |
| C36 | WSDL/XSD leaks internal host | Caught by publishing policy |
| C37 | Runtime checksum mismatches build | Caught by drift monitoring |
| C38 | Java client v1 calls server v2 | Backward test passes |
| C39 | .NET/partner stack consumes bundle | Cross-stack interoperability passes |
| C40 | Rollout while old consumers remain active | Overlap/version migration works |

Verdicts must rest on **wire behavior and consumer compatibility**, not merely passing codegen.

## 23. Diagnosing Drift and Codegen Failures

| Symptom | Common cause | Investigation |
| --- | --- | --- |
| WSDL downloads yet codegen fails | Unresolved XSD import or auth redirect | Fetch each import, check catalog and content type |
| Local build passes, CI fails | Different toolchain or network access | Pin versions; use offline catalog |
| JAXB classes differ across builds | Different XJC, JDK, or bindings | Compare tool versions and configs |
| Server rejects old requests | Breaking schema or drifted runtime schema | Check namespaces, order, occurrences, hashes |
| `@PayloadRoot` fails to match | Wrong QName or namespace | Compare request root and endpoint mapping |
| `SOAPAction` invokes wrong operation | Binding/action drift | Inspect WSDL binding and callbacks |
| .NET fails while Java passes | Interop differences | Check nillable, ordering, enums, dates, SOAP version |
| WSDL address points to staging | Broken address rewrite | Inspect published WSDL snapshot |
| Security Fault after rollout | WS-Policy/WSS drift | Check tokens, signed parts, algorithms, certs |
| Parser hits Internet during build | Catalog not loaded | Check resolvers and network policies |
| Old consumers fail reading responses | New elements, enums, or namespaces | Test old-client fixtures |
| Runtime WSDL differs from artifact | Stale JAR deployed, cache, or proxy | Check hash/version metadata |

### Investigation Steps

1. Fetch the live WSDL from the public URL consumers call.
2. Record its version/checksum and endpoint address.
3. Resolve every XSD/WSDL/Policy import using the exact catalog.
4. Compare the runtime WSDL against the released artifact.
5. Inspect `targetNamespace`, QNames, imports/includes, and constraints.
6. Inspect the XJC/JAXB toolchain and binding files.
7. Compare `@PayloadRoot`, `SOAPAction`, SOAP version, and bindings.
8. Cross-check WS-Policy against the WSS4J runtime.
9. Run old and new consumer fixtures against the endpoint.
10. Document compatibility outcomes and rollout versions.

## 24. Exercise: Shared XSD Across Three SOAP Services

**Context:** Orders, Payments, and Customer all import `common-types.xsd`. A team tightens `RequestId` `maxLength` from 64 down to 32. JAXB classes still generate cleanly, yet old clients send 48-character request IDs.

**Question:** Can the modified schema be published at the same URI? What must be tested before deployment?

**Solution approach:**

1. Tightening `maxLength` is a compatibility risk even though the Java property stays `String`; previously valid requests get rejected.
2. Never overwrite the published schema artifact/version; create a new version or migration plan.
3. Map the dependency graph across all three services and consumers; identify who imports common v1 vs. v2.
4. Run old-client fixtures with 48-character IDs through the new server.
5. For zero-downtime rollout, keep supporting v1 during an overlap/migration window.
6. Regenerate JAXB with pinned XJC; diff outputs/APIs.
7. Update catalogs, WSDL imports, manifests, and checksums.
8. Test Java/.NET clients, XSD validation, QNames, actions, and SOAP Faults.
9. Deploy with overlap and monitor validation errors by contract version.
10. Sunset v1 once consumer migration is confirmed.

**Acceptance criteria:** v1 contents were never mutated silently; old-client wire tests produce recorded results; service dependencies and migration versions are published.

## 25. Checklist for Releasing WSDL/XSD and Contract Artifacts

1. **Assign a contract owner** for each WSDL and shared namespace.
2. **Store WSDLs/XSDs/policies in a repo or artifact registry** with review history.
3. **Publish static WSDLs** when tight control is required; snapshot dynamic WSDLs if generated.
4. **Split shared schemas by namespace/domain lifecycle**, avoiding overly broad common schemas.
5. **Choose `import` vs. `include` properly** by `targetNamespace`.
6. **Maintain an XML Catalog** and fail closed on missing mappings.
7. **Never fetch schemas arbitrarily from the network** in codegen or runtime parsers.
8. **Package transitive dependencies**: WSDL, XSDs, policies, catalog, manifest.
9. **Assign immutable versions**; never overwrite published artifacts.
10. **Compute checksums/provenance** for files and bundles.
11. **Pin JDK, XJC/JAXB plugin/runtime, and binding files**.
12. **Never hand-edit generated JAXB source**.
13. **Check QNames, order, cardinality, nillable, restrictions, and enums**.
14. **Classify changes** as compatible, conditional, or breaking.
15. **Test old and new clients**, including Java/.NET/partner stacks where in scope.
16. **Verify SOAP 1.1/1.2 bindings, actions, Faults, and WS-Addressing**.
17. **Cross-check WS-SecurityPolicy with the WSS4J runtime**.
18. **Test the WSDL via its public URL after deploy**, including imports and addresses.
19. **Never expose internal endpoints or secrets**.
20. **Monitor runtime contract versions/checksums** to detect drift.
21. **Plan overlap/migration/sunset** for shared XSDs.
22. **Verify caches, proxies, and CDNs** never serve the wrong bundle version.
23. **Include compatibility reports and test results** in release artifacts.
24. **State version support limits clearly** in partner integration docs.

**Conclusion:** Stable SOAP contract management requires treating WSDLs, XSDs, policies, catalogs, and codegen settings as **a single versioned, dependency-complete, checksum-verified artifact bundle**. Static WSDLs enable exact reviews and publishing; shared XSDs require clear namespaces, imports, and versions; JAXB must generate from a pinned toolchain; CI checks schema/WSDL compatibility and executes client fixtures. In Spring-WS, endpoint code is only one slice of the contract: consumers interact through published QNames, bindings, actions, Faults, security policies, and endpoint addresses. When every component references the exact same immutable contract release, multiple services and consumers can upgrade systematically without accidental drift or broken integrations.
