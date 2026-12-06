# Routing Multiple Contract Versions in the Same Application

## 1. The problem: one application must serve multiple generations of SOAP clients

An enterprise operates a SOAP service for looking up shipment status. Long-standing partners still call the **v1** contract; newer partners require checkpoint details and history filtering in **v2**. You cannot force every partner to upgrade at the exact same time, yet the operations team also does not want to duplicate the entire system just to maintain two XML formats.

With **Spring Web Services (Spring-WS)**, a single application can serve multiple contracts by publishing the corresponding XSD/WSDLs and routing SOAP requests to the appropriate endpoint handler. The critical requirement is understanding the **routing criterion**: not just the Java operation name, URL, or library version, but typically the **QName of the root element inside the SOAP Body**.

This lesson belongs to the **Message Routing** chapter of the **SPRING_WEB_SERVICES** module, within the context of **contract-first** SOAP development: designing XSD/WSDL, generating/mapping JAXB, building endpoints and SOAP clients, handling Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

After this lesson, you will be able to:

1. Explain why a single Spring-WS application can publish multiple WSDLs and multiple endpoints for different contract versions.
2. Use `@PayloadRoot` to route v1/v2 based on **namespace URI and localPart**, independent of XML prefixes.
3. Design separate XSD/WSDLs, JAXB packages, and mappers per version while sharing an application service.
4. Detect **duplicate QName** cases where routing cannot distinguish versions.
5. Compare routing strategies by QName, `SOAPAction`, URI, and custom headers, identifying limitations and required configurations.
6. Organize versioned Faults, schema validation, security, observability, migration, and contract testing.
7. Execute a deprecation process for old versions without introducing silent breaking changes for SOAP clients.

## 2. First, which layer does "version" live in?

Not every version in a SOAP system means the same thing.

| Version Type | Example | Meaning |
| --- | --- | --- |
| **Business contract** | `shipment:v1` and `shipment:v2` | Published XML shape, status/error codes, and operation semantics. |
| **WSDL contract** | `shipment-v1.wsdl`, `shipment-v2.wsdl` | Inputs/outputs, Faults, bindings, service, and versioned XML elements. |
| **XSD/schema** | `shipment-v1.xsd`, `shipment-v2.xsd` | Namespaces, data types, cardinality, and element ordering. |
| **SOAP protocol** | SOAP 1.1 or SOAP 1.2 | Envelope, Fault format, HTTP media type, and SOAP binding; independent of business version. |
| **Java/JAXB implementation** | Packages `contract.v1`, `contract.v2` | How Java represents XML; not the public contract. |
| **Application release** | Build 3.4.0 | Deployed software release, capable of supporting v1 and v2 concurrently. |
| **Endpoint transport URL** | `/ws`, `/ws/v1` | HTTP path; does not determine schema if Spring-WS routes by QName. |

For example, the same application deployment can accept:

- SOAP 1.1 + contract v1.
- SOAP 1.1 + contract v2.
- If additionally configured, a SOAP 1.2 binding for one or both contracts.

Adding v2 **does not necessarily** require upgrading SOAP 1.1 to SOAP 1.2, and changing the URL **does not alter the QName** inside the payload.

### 2.1. When is a new contract version needed?

A change can break existing clients when:

- Changing `targetNamespace` or global element names alters the QName.
- Adding a required field inside `xs:sequence`.
- Changing element order, data types, or a field's meaning.
- Changing enum codes to values older JAXB/C# clients do not understand.
- Changing output/Fault structures or security policies unsupported by partners.
- Changing an operation's business semantics even if the XML stays valid.

Adding an optional `minOccurs="0"` field **is not automatically bidirectional-compatible**: an older client's schema validator can reject the new element in a response. A new version explicitly declares when two formats are allowed to coexist.

## 3. Spring-WS routing basis: the payload root QName

In standard endpoint annotation configurations, Spring-WS supports `@Endpoint` and `@PayloadRoot`. The annotation specifies two parts:

- `namespace`: the namespace URI of the root element inside the SOAP Body.
- `localPart`: the local name of that element.

A QName can be written as `{urn:example:shipment:v1}GetShipmentStatusRequest`.

The following two messages belong to **two different versions** even though they share the same `localPart`:

```xml
<!-- v1 -->
<s1:GetShipmentStatusRequest
    xmlns:s1="urn:example:shipment:v1">
  <s1:shipmentId>SHP-1042</s1:shipmentId>
</s1:GetShipmentStatusRequest>
```

```xml
<!-- v2 -->
<s2:GetShipmentStatusRequest
    xmlns:s2="urn:example:shipment:v2">
  <s2:shipmentId>SHP-1042</s2:shipmentId>
  <s2:includeHistory>true</s2:includeHistory>
</s2:GetShipmentStatusRequest>
```

Spring-WS can route them via two distinct keys:

```text
{urn:example:shipment:v1}GetShipmentStatusRequest
    -> ShipmentV1Endpoint.getStatus(...)

{urn:example:shipment:v2}GetShipmentStatusRequest
    -> ShipmentV2Endpoint.getStatus(...)
```

Changing prefix `s1` to `abc` while keeping the v1 URI **does not switch to v2**. Likewise, a `/ws/v2` URL does not turn a `urn:example:shipment:v1` element into v2 if the adapter still uses standard payload QName mapping.

### 3.1. `@PayloadRoot` does not inspect SOAPAction or version headers

Suppose:

```java
@PayloadRoot(
    namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
```

This annotation has no built-in condition for `SOAPAction`, HTTP path, WSDL filename, a `version` header, or `xsi:schemaLocation`. Routing by other signals requires a dedicated `EndpointMapping` or custom configuration.

**Never use `xsi:schemaLocation` from a request as a version router.** It is an XML schema location hint that may be ignored or point to an untrusted path; contract versions must be identified by a published, verified mechanism.

## 4. Multiple contracts, one business core architecture

An often effective structure:

```mermaid
flowchart TD
    A[SOAP client v1] --> B[Spring-WS MessageDispatcher]
    C[SOAP client v2] --> B
    B --> D{Payload root QName}
    D -->|shipment:v1| E[ShipmentV1Endpoint]
    D -->|shipment:v2| F[ShipmentV2Endpoint]
    E --> G[V1 contract mapper]
    F --> H[V2 contract mapper]
    G --> I[ShipmentStatusQuery]
    H --> I
    I --> J[Domain + Repository]
    G --> K[JAXB response v1]
    H --> L[JAXB response v2]
```

Here:

1. **Contract adapter v1** understands v1 JAXB classes and namespaces.
2. **Contract adapter v2** understands v2 JAXB classes and namespaces.
3. Both call the **same application service** when business semantics are genuinely equivalent.
4. The domain service never imports v1/v2 JAXB classes, `SoapMessage`, or `HttpServletRequest`.
5. If v2 introduces new logic, the application service exposes an explicit capability; the v1 adapter can request a projection suited to the older version.

The biggest risk is duplicating the entire application service for v2, causing state policies, permissions, and transactions to drift. Conversely, avoid cramming both versions into one method with endless `if (version == ...)` branches when semantics diverge. The adapter boundary exists precisely for that translation.

## 5. End-to-end example: same operation, two XSDs

Our hypothetical service supports:

- **v1**: client sends `shipmentId`; server returns `shipmentId` and `status`.
- **v2**: client sends `shipmentId` and optional `includeHistory`; server returns `status` and optionally a list of checkpoints.
- Both versions share the **SOAP operation name** `GetShipmentStatus` while differing in payload QName.
- The domain holds a `ShipmentSnapshot` with status and checkpoint history; each mapper projects only what its version is allowed to expose.

### 5.1. XSD v1

Illustrative file `shipment-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:s1="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="ShipmentIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetShipmentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="s1:ShipmentIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetShipmentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="s1:ShipmentIdType"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

### 5.2. XSD v2

Illustrative file `shipment-v2.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:s2="urn:example:shipment:v2"
    targetNamespace="urn:example:shipment:v2"
    elementFormDefault="qualified">

  <xs:simpleType name="ShipmentIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="CheckpointType">
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="occurredAt" type="xs:dateTime"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="GetShipmentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="s2:ShipmentIdType"/>
        <xs:element name="includeHistory"
                    type="xs:boolean"
                    minOccurs="0"
                    default="false"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetShipmentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId" type="s2:ShipmentIdType"/>
        <xs:element name="status" type="xs:string"/>
        <xs:element name="checkpoints" minOccurs="0">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="checkpoint"
                          type="s2:CheckpointType"
                          minOccurs="0"
                          maxOccurs="unbounded"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

**Schema and semantic notes:**

- v1 and v2 share local names, yet their namespaces differ so they route independently.
- `includeHistory` is optional. The application must agree that both "absent" and `false` mean "history not requested." Do not depend on whichever primitive/nullable Java type XJC happens to emit.
- `xs:dateTime` in this example permits timezone-less values under XSD 1.0; require offset/UTC timestamps in integration guidelines and tests.
- `checkpoints` can be omitted or present as an empty container. Define exact semantics: e.g., "omitted when history is not requested; empty when requested with no checkpoints yet."
- Do not use `xs:double` for monetary values if shipping fees are added later; use `xs:decimal` and explicit currency.
- These two schemas are **independent contracts**. Never edit v1 into v2 and overwrite `shipment-v1.xsd` in partner artifacts.

### 5.3. SOAP request v1

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:s1="urn:example:shipment:v1">
  <soapenv:Body>
    <s1:GetShipmentStatusRequest>
      <s1:shipmentId>SHP-1042</s1:shipmentId>
    </s1:GetShipmentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

### 5.4. SOAP request v2

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:s2="urn:example:shipment:v2">
  <soapenv:Body>
    <s2:GetShipmentStatusRequest>
      <s2:shipmentId>SHP-1042</s2:shipmentId>
      <s2:includeHistory>true</s2:includeHistory>
    </s2:GetShipmentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Both XMLs use SOAP 1.1, and you cannot determine version from the HTTP endpoint URL alone. Proper routing must inspect the Body element's QName. Never compare prefixes `s1`/`s2` as strings.

## 6. WSDL 1.1: each version must be published clearly

XSD describes data only; WSDL describes **operations, messages, bindings, Faults, and service endpoints**.

For v1, `portType` references global elements in namespace `urn:example:shipment:v1`:

```xml
<wsdl:message name="GetShipmentStatusInput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusRequest"/>
</wsdl:message>
<wsdl:message name="GetShipmentStatusOutput">
  <wsdl:part name="parameters"
             element="tns:GetShipmentStatusResponse"/>
</wsdl:message>

<wsdl:portType name="ShipmentPortType">
  <wsdl:operation name="GetShipmentStatus">
    <wsdl:input message="tns:GetShipmentStatusInput"/>
    <wsdl:output message="tns:GetShipmentStatusOutput"/>
  </wsdl:operation>
</wsdl:portType>
```

This is an **excerpt**, assuming `tns` maps to the v1 target namespace and `wsdl` maps to `http://schemas.xmlsoap.org/wsdl/`. A complete WSDL also includes `wsdl:definitions`, `wsdl:types` importing the XSD, a document/literal `wsdl:binding`, and `wsdl:service`.

For v2, the structure is similar except `tns` must be `urn:example:shipment:v2` and import `shipment-v2.xsd`. Java/domain operations may share meaning, while clients generate different JAXB/proxy types from the WSDL.

### 6.1. Artifacts to maintain in parallel

| Artifact | v1 | v2 |
| --- | --- | --- |
| XSD | `shipment-v1.xsd` | `shipment-v2.xsd` |
| Namespace | `urn:example:shipment:v1` | `urn:example:shipment:v2` |
| WSDL | `shipment-v1.wsdl` | `shipment-v2.wsdl` |
| Endpoint handler | `ShipmentV1Endpoint` | `ShipmentV2Endpoint` |
| JAXB package | `com.example.shipment.contract.v1` | `com.example.shipment.contract.v2` |
| Mapper | `ShipmentV1Mapper` | `ShipmentV2Mapper` |
| Domain/application | Can be shared | Can be shared |
| Contract tests | v1 fixture suite | v2 fixture suite |

A v1 WSDL can point to the same HTTP service address `/ws` as v2 if Spring-WS routes by QName and both bindings share the transport. Still, **each WSDL must accurately publish its own elements, Faults, `SOAPAction`, and security policies**; never assume sharing a URL merges two contracts into one.

### 6.2. Should `SOAPAction` differ across versions?

You can assign distinct `SOAPAction` values per binding:

```text
urn:example:shipment:v1/GetShipmentStatus
urn:example:shipment:v2/GetShipmentStatus
```

This helps when clients/proxies require `SOAPAction`, for auditing, or when an action-routing policy applies. However, **`@PayloadRoot` does not inspect `SOAPAction`**. If a client sends a v2 `SOAPAction` with a v1 Body QName, payload-root mapping can still pick the v1 handler unless another policy layer blocks the mismatch.

Include tests catching action/body version mismatches whenever bindings and security policies require them to agree.

## 7. Declaring two endpoints with `@PayloadRoot`

### 7.1. Endpoint v1

To avoid class name collisions between v1/v2 JAXB classes, the example uses **fully qualified type names** in signatures, assuming JAXB code was generated by XJC from the two XSDs.

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class ShipmentV1Endpoint {
    private static final String NS = "urn:example:shipment:v1";

    private final ShipmentStatusQuery query;
    private final ShipmentV1Mapper mapper;

    public ShipmentV1Endpoint(
            ShipmentStatusQuery query,
            ShipmentV1Mapper mapper) {
        this.query = query;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public com.example.shipment.contract.v1.GetShipmentStatusResponse
    getStatus(
        @RequestPayload
        com.example.shipment.contract.v1.GetShipmentStatusRequest request) {

        ShipmentSnapshot snapshot =
                query.findAuthorized(request.getShipmentId());

        return mapper.toResponse(snapshot);
    }
}
```

### 7.2. Endpoint v2

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class ShipmentV2Endpoint {
    private static final String NS = "urn:example:shipment:v2";

    private final ShipmentStatusQuery query;
    private final ShipmentV2Mapper mapper;

    public ShipmentV2Endpoint(
            ShipmentStatusQuery query,
            ShipmentV2Mapper mapper) {
        this.query = query;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public com.example.shipment.contract.v2.GetShipmentStatusResponse
    getStatus(
        @RequestPayload
        com.example.shipment.contract.v2.GetShipmentStatusRequest request) {

        ShipmentStatusOptions options =
                mapper.toOptions(request);

        ShipmentSnapshot snapshot =
                query.findAuthorized(request.getShipmentId());

        return mapper.toResponse(snapshot, options);
    }
}
```

Here `ShipmentStatusQuery`, `ShipmentSnapshot`, `ShipmentStatusOptions`, `ShipmentV1Mapper`, and `ShipmentV2Mapper` are **hypothetical domain/adapter abstractions**, not built-in Spring-WS classes. `findAuthorized(...)` illustrates an application-layer API that must verify authenticated caller identity/access context rather than trusting `shipmentId` alone; design how caller identity is passed appropriately.

Both endpoints can live in the same Spring application context and be discovered by annotation endpoint mapping. Their annotations do not collide because their namespaces differ.

### 7.3. One endpoint class or two classes?

You can also place both `@PayloadRoot` methods (with different namespaces) inside **one** `@Endpoint` class: the first takes/returns v1 JAXB types and calls the v1 mapper, and the second handles v2. Spring-WS selects the method by QName as in section 3; **Java method names or sharing a class are not version selectors**. In production code, each method must still return the generated JAXB response for its version.

Grouping into one class fits small operations sharing operational policies. When there are many operations, distinct WSDL Faults, or independent deprecation schedules, **splitting classes per version** like sections 7.1–7.2 is usually easier to review, configure, and test.

## 8. Organizing JAXB models and mappers per version

### 8.1. Do not mix both models into the same package

When both XSDs declare `GetShipmentStatusRequest` and `GetShipmentStatusResponse`, generating into one Java package causes **class name collisions** or confused JAXB contexts.

A clean layout:

```text
build/generated/...
    com/example/shipment/contract/v1/
      GetShipmentStatusRequest.java
      GetShipmentStatusResponse.java
      ObjectFactory.java
    com/example/shipment/contract/v2/
      GetShipmentStatusRequest.java
      GetShipmentStatusResponse.java
      ObjectFactory.java

src/main/java/com/example/shipment/
    soap/v1/ShipmentV1Endpoint.java
    soap/v1/ShipmentV1Mapper.java
    soap/v2/ShipmentV2Endpoint.java
    soap/v2/ShipmentV2Mapper.java
    application/ShipmentStatusQuery.java
    domain/ShipmentSnapshot.java
```

Generate JAXB from XSD in your Maven/Gradle build into `target/generated-sources` or `build/generated/sources`. Use an XJC bindings file to map packages by namespace, or separate build executions/tasks. Each task needs its own output directory and managed imports/binding files.

### 8.2. Mapper v1 preserves the old contract

Domain model example:

```java
public record ShipmentCheckpoint(String code, java.time.Instant at) {}

public record ShipmentSnapshot(
        String shipmentId,
        String status,
        java.util.List<ShipmentCheckpoint> checkpoints) {}

public record ShipmentStatusOptions(boolean includeHistory) {}
```

Mapper v1 exposes only v1 fields:

```java
public final class ShipmentV1Mapper {

    public com.example.shipment.contract.v1.GetShipmentStatusResponse
    toResponse(ShipmentSnapshot snapshot) {
        var response =
            new com.example.shipment.contract.v1.GetShipmentStatusResponse();

        response.setShipmentId(snapshot.shipmentId());
        response.setStatus(snapshot.status());
        return response;
    }
}
```

Never add `checkpoints` to v1 XML even though the domain holds that data. The v1 contract still exposes only its two published fields.

### 8.3. Mapper v2 adds the new projection

```java
public final class ShipmentV2Mapper {

    public ShipmentStatusOptions toOptions(
        com.example.shipment.contract.v2.GetShipmentStatusRequest request) {

        Boolean includeHistory = request.isIncludeHistory();
        return new ShipmentStatusOptions(
                Boolean.TRUE.equals(includeHistory));
    }

    public com.example.shipment.contract.v2.GetShipmentStatusResponse
    toResponse(
            ShipmentSnapshot snapshot,
            ShipmentStatusOptions options) {

        var response =
            new com.example.shipment.contract.v2.GetShipmentStatusResponse();

        response.setShipmentId(snapshot.shipmentId());
        response.setStatus(snapshot.status());

        if (options.includeHistory()) {
            // Map domain checkpoints into the JAXB v2 list.
            // Implement against the actual XSD v2-generated JAXB classes.
        }
        return response;
    }
}
```

This is a **mapping blueprint**. The `isIncludeHistory()` getter name may vary across XJC versions/bindings (`getIncludeHistory()` or another type). Inspect the actual generated Java code. The `checkpoints` mapping is intentionally left at responsibility level rather than guessing XJC nested class names without running generation.

Design note: if a v2 client does not request history, the mapper can omit `checkpoints` per XSD rules. The domain query can also be optimized to skip reading history when unneeded by passing `ShipmentStatusOptions` into `ShipmentStatusQuery` instead of always loading the full snapshot.

### 8.4. JAXB root and `JAXBElement`

If generated classes carry `@XmlRootElement`, Spring-WS can accept/return them directly with a suitable adapter configuration. If XJC creates named types and `ObjectFactory` produces `JAXBElement<T>`, endpoints/mappers must wrap the root QName properly.

Never take a v1 JAXB object and swap namespaces via `replace("v1", "v2")` string manipulation. Schema changes also affect element order, optionality, types, and semantics; convert through verified models and mappers.

## 9. Publishing WSDL v1 and v2 concurrently

A Spring-WS application can declare two WSDL definition beans. When using **static WSDLs**, for example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
public class VersionedWsdlConfig {

    @Bean(name = "shipmentV1")
    public SimpleWsdl11Definition shipmentV1Wsdl() {
        return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/shipment-v1.wsdl"));
    }

    @Bean(name = "shipmentV2")
    public SimpleWsdl11Definition shipmentV2Wsdl() {
        return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/shipment-v2.wsdl"));
    }
}
```

In a Spring-WS servlet configured to serve WSDL definitions, bean names typically correspond to paths like `/ws/shipmentV1.wsdl` and `/ws/shipmentV2.wsdl`; exact URLs depend on servlet mapping and application context. **Verify the actual published paths**, rather than inferring solely from bean names.

A static WSDL must be accompanied by all imported XSDs and match:

- The right version's namespace and global elements.
- SOAP 1.1/1.2 bindings and `SOAPAction`.
- `wsdl:fault` and detail schemas if the contract declares typed faults.
- `soap:address` appropriate for the environment and publishing setup.
- Required security policies and compatibility declarations.

Spring-WS also provides `DefaultWsdl11Definition` to derive WSDLs from XSDs by convention. If using it across multiple versions, inspect the generated WSDLs to confirm operations, faults, and bindings are accurate and do not accidentally alter partner contracts. For signed interfaces or custom faults/policies, publishing reviewed static WSDLs is usually easier to control.

### 9.1. One SOAP URI can still handle both namespaces

Both WSDLs can share one SOAP transport address, e.g., `https://api.example.invalid/ws`. In that case, the QName inside the Body determines which endpoint Spring-WS picks.

If you want separate URLs like `/ws/v1` and `/ws/v2`, configure servlet mappings, application contexts, endpoint mappings, or gateway routing to **genuinely isolate and enforce** them. Putting different path strings in WSDL without changing runtime routing creates no real isolation.

## 10. When is `@PayloadRoot` not enough?

### 10.1. Two versions share the same QName

Suppose partners keep:

```text
{urn:example:shipment}GetShipmentStatusRequest
```

for both v1 and v2, only adding fields and wanting selection by HTTP path or `SOAPAction`. Then both methods share the **same mapping key**:

```java
@PayloadRoot(
    namespace = "urn:example:shipment",
    localPart = "GetShipmentStatusRequest")
```

You cannot simply write two identical `@PayloadRoot` annotations expecting Spring-WS to choose based on a version number absent from the key. Depending on framework configuration/version, duplicate mappings may be rejected, ambiguous, or let one handler shadow another; that is **not a reliable routing contract**.

Options to consider:

1. **Prefer distinct versioned namespaces** for breaking contract changes, e.g., `urn:example:shipment:v1` and `urn:example:shipment:v2`.
2. **Rename global root elements** if the namespace cannot change, e.g., `GetShipmentStatusV1Request`/`GetShipmentStatusV2Request`.
3. **Separate endpoints by URL/servlet/application context** with routing configurations that truly isolate both handler sets.
4. **Choose `@SoapAction`** or another `EndpointMapping` when WSDL/binding agrees action is the routing signal; evaluate mapping order and missing/mismatch action cases.
5. **Custom `EndpointMapping`** using a defined, validated Header/metadata when requirements are complex, complete with conflict, security, and missing-version tests.

Avoid options 4–5 when clear QNames solve the goal: Body-element routing is much easier to verify against XSD/WSDL and JAXB.

### 10.2. Strategy comparison

| Criterion | Versioned QName Namespace | SOAPAction | HTTP Path | SOAP Header Version |
| --- | --- | --- | --- | --- |
| Reflected in XSD | Explicit in QName | No; belongs to binding/WSDL | No; belongs to transport | Can be declared in header/schema/policy |
| Basic Spring-WS support | `@PayloadRoot` | `@SoapAction` / matching mapping | Servlet/gateway/custom mapping | Custom mapping/interceptor |
| Client/proxy dependency | Low when XML is right | Must send/preserve action | Must call right URL | Must construct/understand header |
| Duplicate QName risk | None if version namespaces differ | Action missing or duplicated | Single servlet may still share mappings | Header unauthenticated / easily omitted |
| What to test | QName, namespace, XML | Action–Body consistency | Actual URL routing | `mustUnderstand`, WS-Security, header QName |
| Recommendation | Strong default for breaking schemas | Use when contract/binding requires | Useful to isolate deployments/versions | Use only with a clear integration profile |

### 10.3. `@SoapAction` does not automatically replace `@PayloadRoot`

Spring-WS supports `SOAPAction`-based mapping in some setups, yet adding `@SoapAction` alongside `@PayloadRoot` on handlers does not automatically enforce "v2 `SOAPAction` + v2 Body QName" as a combined condition.

Multiple endpoint mappings may exist with different priorities. **Test actual precedence, routing, and missing/duplicate action behavior.** If policy requires action and body version to match, check that rule explicitly and return a controlled error.

## 11. Versioned schema validation

Each version must be validated against its own schema—never blindly use v2 XSD to validate v1 messages.

An implementation can use:

- Spring-WS `PayloadValidatingInterceptor` configured with the appropriate XSD.
- Namespace-aware interceptors/`EndpointMapping` to apply the right schema version when specialized validation is needed.
- A combined multi-namespace schema set without conflicts if the validator and config support and test it.
- Independent contract tests for v1 and v2 at both XML payload and SOAP envelope levels.

### 11.1. Why not rely solely on JAXB unmarshalling?

Successfully instantiating a JAXB object does not guarantee all XSD constraints passed. For example, an oversized `shipmentId` or wrong `xs:sequence` order may only be caught when schema validation is properly enabled.

Scenarios to test:

| Test | Expectation |
| --- | --- |
| v1 request with v1 namespace | Routes to v1, validates against v1 XSD. |
| v2 request with v2 namespace | Routes to v2, validates against v2 XSD. |
| v1 request carrying v2's `includeHistory` | Blocked when v1 XSD disallows that field. |
| v2 request missing `shipmentId` | Rejected before application service runs. |
| Root with no namespace | Does not accidentally route to v1 or v2. |
| v1 prefix changed from `s1` to `x`, URI unchanged | Still routes to v1. |
| Unknown namespace `v3` | No silent fallback to v2. |
| v2 response with misordered `checkpoints` | Contract test catches XSD violation. |

When running schema validation in an interceptor, verify **which interceptors actually execute** when no endpoint matches. An unknown QName may fail at endpoint mapping before a specific endpoint's validation logic runs. Error monitoring should distinguish "no endpoint found" from "schema-invalid payload."

## 12. Version-specific SOAP Faults and error codes

When v1/v2 contracts declare typed SOAP Faults, treat them like any other public interface:

- v1 Fault details live in the v1 namespace per v1 XSD/WSDL.
- v2 Fault details live in the v2 namespace per v2 XSD/WSDL.
- Error names/codes can remain stable when semantics match, while the **XML QName/shape must match the version**.
- Internal Java exceptions must never leak to clients as class names or stack traces.
- A shared resolver must not emit `v2:FaultDetail` for every request just because new code defaults to v2.

Example SOAP 1.1 Fault for v1:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:s1="urn:example:shipment:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid shipment request</faultstring>
      <detail>
        <s1:ShipmentFaultDetail>
          <s1:code>SHIPMENT_ID_INVALID</s1:code>
          <s1:message>Invalid shipment identifier</s1:message>
        </s1:ShipmentFaultDetail>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This is a **Fault structure example**, not XML automatically allowed by the two minimal XSDs in section 5: to use this typed detail, add `ShipmentFaultDetail` and error types to the v1 XSD and declare `wsdl:fault` in the v1 WSDL. Do the same for v2 typed Faults.

### 12.1. Routing errors are protocol/contract errors, not business codes

An application should never guess that an unknown QName is v2 and process it; it may be a wrong namespace, unsupported version, or attack. Return the configured SOAP/transport error and log safe metadata.

Never return messages revealing unpublished internal routes or operations. Use public error codes and correlation IDs if specified by the contract, without exposing class names, SQL, or security credentials.

### 12.2. When SOAP 1.1 and SOAP 1.2 coexist

If both SOAP versions must be supported:

- SOAP 1.1 Envelope namespace: `http://schemas.xmlsoap.org/soap/envelope/`.
- SOAP 1.2 Envelope namespace: `http://www.w3.org/2003/05/soap-envelope`.
- HTTP media types, `SOAPAction`/Action, and Fault structures differ.
- Message factory, transport, and bindings must handle each version properly.

This is a compatibility axis **orthogonal to business contract v1/v2**. Never replace a SOAP 1.1 Fault with SOAP 1.2 XML merely because the domain contract moved to v2.

## 13. WS-Security, TLS, and multi-version routing

An application supporting v1/v2 long-term often has evolving security policies:

| Layer | Questions When Supporting Multiple Versions |
| --- | --- |
| HTTPS/TLS | Do both client groups share the same trust chain, TLS version, and cipher policy? |
| mTLS | Are client certificates/identities distinct per partner? How does rotation work? |
| SOAP WS-Security | Do both contracts share token profiles, signature/encryption/timestamp rules, and policies? |
| SOAP headers | Do v1/v2 headers have different QNames? Is `mustUnderstand` used? |
| Authorization | Does the domain check account/shipment permissions on the authenticated identity? |
| XML parser | Are DTD/external entities, payload size, and XML depth bounded? |
| Logs/tracing | Is contract version recorded without logging sensitive data? |

### 13.1. Do not route by unauthenticated headers if headers carry security impact

If choosing a SOAP Header as a version selector, determine:

1. Which namespace the header belongs to and whether it is published in WSDL/policy.
2. Whether the version field can be spoofed or altered in transit.
3. Its relationship with WS-Security signatures: which headers are signed and verified before being trusted.
4. How missing, unsupported, duplicate, or Body-QName-conflicting headers are handled.
5. Whether there is any risk of XML wrapping where one XML element is signed while the application processes another.

Ideally, **route by contract-defined payload QName**, then apply the right security policies for that version/partner. Either way, security validation must run before any use case accepts data and be designed against message tampering.

### 13.2. One policy may not fit every version

If v1 uses a legacy WS-Security profile slated for retirement, never "disable signature checks for everyone so v1 keeps working." Instead, consider separate policies and gateways, migration schedules, certificate rotation, controlled parallel windows, and rejecting clients below minimum security standards.

For security/operational isolation, **two separate service deployments or gateway routes** are sometimes better than one application context sharing all security interceptors. Single-app convenience must never be traded for policy-partitioning risks.

## 14. Organizing the SOAP client side

Clients must also know which contract version they call:

- v1 JAXB models and namespaces paired with v1 WSDL.
- v2 JAXB models and namespaces paired with v2 WSDL.
- `SOAPAction` matching each binding.
- Endpoint URI, truststore/certificates, and security profile per environment/partner.
- Version-appropriate response types and Fault handlers.

Clean adapter boundaries can define dedicated gateways:

```java
public interface ShipmentStatusGateway {
    ShipmentSnapshot findStatus(String shipmentId);
}

public final class ShipmentV1SoapGateway
        implements ShipmentStatusGateway {
    // WebServiceTemplate + JAXB v1 + SOAPAction v1.
}

public final class ShipmentV2SoapGateway
        implements ShipmentStatusGateway {
    // WebServiceTemplate + JAXB v2 + SOAPAction v2.
}
```

This is an **architectural sketch**, not standalone runnable classes. Clients must never rely on "try v2, and on error auto-resend v1" for write operations: failures can stem from authorization, timeout, or partial commit rather than version.

### 14.1. Should you share one `WebServiceTemplate`?

You can if the JAXB context, message factory, interceptors, and transport actually support both models and policies. Yet with two distinct JAXB namespaces, separate marshallers per version are usually clearer and easier to test.

Example versioned OXM bean config:

```java
@Bean("shipmentV1Marshaller")
Jaxb2Marshaller v1Marshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("com.example.shipment.contract.v1");
    return m;
}

@Bean("shipmentV2Marshaller")
Jaxb2Marshaller v2Marshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("com.example.shipment.contract.v2");
    return m;
}
```

When multiple `Marshaller`/`Unmarshaller` beans exist, wire them explicitly with `@Qualifier`. On the Spring-WS client, `WebServiceTemplate` exposes `setMarshaller` and `setUnmarshaller`; on the server, endpoint method adapters/argument resolvers must support the generated JAXB types in your setup.

Never generate JAXB from v2 and force it to handle v1 XML by arbitrarily changing the context path.

## 15. Operations and observability by contract version

During parallel runs, declining v1 usage is critical evidence for deciding end-of-life (EOL).

Useful metrics and tags:

| Metric | Purpose |
| --- | --- |
| `soap_requests_total{contract="v1", operation="GetShipmentStatus"}` | v1 request rate by operation. |
| `soap_requests_total{contract="v2", operation="GetShipmentStatus"}` | v2 request rate. |
| `soap_faults_total{contract="v1", code="..."}` | v1 Faults tracked separately from v2. |
| `soap_unmatched_qname_total` | Detects clients sending unsupported namespaces or operations. |
| `soap_validation_failures_total{contract="v2"}` | v2 clients sending schema-invalid XML. |
| `soap_request_duration_seconds{contract="v2"}` | p95/p99 latency per version. |
| `soap_security_rejections_total{policy="..."}` | Signature/token/certificate failures within the relevant policy. |

Metric names are illustrative, not Spring-WS defaults. Never put high-cardinality request IDs or shipment IDs into metric labels; store correlation IDs in traces/logs per data-protection policy.

### 15.1. Do not rely solely on request counts to decide EOL

A partner calling v1 infrequently for a critical workflow can still suffer severely if support is cut off. Track:

- Which clients/partners still call v1.
- Which operations affect transactions or billing.
- Whether legacy client contract tests still pass.
- SLAs and monthly/quarterly peak windows.
- Certificate/security policies and contracted support dates.
- Rollback plans when upgrading gateways or endpoints.

## 16. Migration strategy from v1 to v2

A safe upgrade schedule typically spans several stages:

```mermaid
flowchart TD
    A[Freeze v1 contract] --> B[Design + test v2 XSD/WSDL]
    B --> C[Deploy v1 and v2 in parallel]
    C --> D[Publish v2 WSDL + migration guide]
    D --> E[Partners test v2 in sandbox]
    E --> F[Canary / monitor errors]
    F --> G[Migrate partners in waves]
    G --> H[Measure v1 traffic and confirm EOL]
    H --> I[Retire v1 per agreement]
```

### 16.1. Stage checklists

**Before releasing v2:**

- Keep v1 XSD/WSDL immutable, along with golden fixtures.
- Finalize new QNames, schema, operation semantics, and Fault mappings.
- Separate generated JAXB packages and endpoint handlers.
- Write tests proving v1 requests still route to v1 with unchanged v1 responses.
- Prepare tests for SOAP 1.1/1.2, WS-Security, certificate trust, and all headers if applicable.

**During parallel operation:**

- Publish clear v1/v2 WSDL URLs and versioned artifacts.
- Test Java SOAP clients and at least one partner stack like .NET/ESB if required.
- Ensure v1 errors serialize using the v1 Fault schema.
- Monitor unmatched QNames, security failures, latency, and traffic share per version.
- Provide field mapping guides: v1 `status` → v2 `status`/`checkpoints`, defaults, new enums, and Fault structure.

**Before retiring v1:**

- Confirm partner readiness and contractual obligations rather than short-term traffic dips alone.
- Provide advance notice and a migration window.
- Test rollback/security as needed.
- Ensure legacy clients receive a policy-compliant version-retired error instead of silently routing them into v2.

### 16.2. Never swap versions behind an old QName

An anti-pattern is keeping QName `urn:example:shipment:v1` while deploying breaking v2 changes and claiming "the server uses the same URL so it's compatible."

Legacy partners may:

- Fail JAXB unmarshalling due to added or changed elements.
- Misunderstand new enums or Fault codes.
- Fail security rules or schema validation.
- Invoke an operation whose business semantics changed silently.

If v1 cannot be maintained, announce a breaking change / version EOL per agreement instead of mutating the schema silently.

## 17. Testing routing in Spring-WS

### 17.1. Unit tests for mappers and application services

Without starting SOAP, verify that:

- The v1 mapper populates only `shipmentId` and `status`.
- The v2 mapper handles absent/`false`/`true` `includeHistory` properly.
- The v2 mapper produces valid `checkpoints` types and XML order.
- The domain service enforces authorization independent of WSDL version.
- Internal exceptions map to business error codes per policy.

### 17.2. Endpoint tests with `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` to dispatch XML payloads into the application context and assert SOAP responses without opening an HTTP port. Skeleton example:

```java
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(v1RequestXml)))
      .andExpect(noFault())
      .andExpect(
        payload(new StringSource(v1ResponseXml)));

client.sendRequest(
        withPayload(new StringSource(v2RequestXml)))
      .andExpect(noFault())
      .andExpect(
        payload(new StringSource(v2ResponseXml)));
```

`v1RequestXml`/`v2RequestXml` and corresponding responses are **root XML payloads**, not full Envelopes; real tests need the appropriate Spring-WS Test static imports. This is a sketch depending on your actual Spring context and JAXB classes.

Add spies/verifications proving v1 routes **only** to `ShipmentV1Endpoint` and v2 routes **only** to `ShipmentV2Endpoint`; comparing response XML alone is insufficient if both handlers happen to return similar data.

### 17.3. Contract/interop matrix

| Scenario | Expected Outcome |
| --- | --- |
| v1 Body QName + valid v1 XSD | v1 handler, v1 response/Fault. |
| v2 Body QName + valid v2 XSD | v2 handler, v2 response/Fault. |
| v1 QName + v2's `includeHistory` field | Rejected by v1 XSD; no business execution. |
| v2 QName + missing `shipmentId` | Validation fails; domain never called. |
| v1 QName + different prefix | Still routes to v1. |
| v2 HTTP URL + v1 QName on shared dispatcher | Does not auto-upgrade to v2; obeys routing policy. |
| v1 Body QName + v2 `SOAPAction` | Mismatch caught per binding/policy; never runs v2 by mistake. |
| QName `urn:example:shipment:v3` | No silent fallback; explicit contract/routing error. |
| Both endpoints declare duplicate QName | Caught at startup/test; no random routing. |
| v1 JAXB context marshals v2 response | Caught as error; models stay isolated. |
| SOAP Fault v1/2 | Version-accurate typed detail QName if declared in contract. |
| Invalid WS-Security signature/timestamp | Blocked by policy; domain never called. |
| Java/JAXB and .NET/ESB clients | Both agree on WSDL, namespaces, `SOAPAction`, Faults, and optional fields. |

### 17.4. HTTP integration tests remain necessary

`MockWebServiceClient` covers endpoint and payload tests, while verifying servlet paths, TLS/mTLS, proxies, real HTTP `SOAPAction` headers, SOAP 1.1/1.2 media types, and WSDL URL publication requires transport-level integration tests.

For static WSDLs, test that `shipmentV1.wsdl` and `shipmentV2.wsdl` are reachable, XSD imports resolve, and real client codegen succeeds. Having `shipment-v2.wsdl` on disk does not prove the servlet published it properly.

## 18. Handling cases where data or domain differs between v1 and v2

Sharing an application service is a good goal, yet not all semantics must be identical.

### 18.1. v2 adds fields without changing v1 semantics

Easy to handle in mappers: v1 returns the old projection, v2 adds the new fields. The domain holds richer data and the old mapper ignores new fields.

### 18.2. v2 changes calculations or workflows

If v2 introduces a **true semantic change**—for example, `status=DELIVERED` in v2 requires reconciliation confirmation absent in v1—never silently apply the new policy to v1 and call it a serialization tweak.

Options:

- Separate use cases with explicit versioned policies/strategies.
- Adapt outputs per v1 compatibility rules when valid.
- Create a dedicated v2 operation/domain capability.
- Document the behavioral difference and test business behavior per version.

Remember never to branch business logic by HTTP path when version lives in QName and the path is unvalidated: a client could send the v2 path with a v1 Body.

### 18.3. Sharing repositories and transactions

Even when two versions use separate mappers, you rarely need two databases. One application service can share repositories and transactions with proper business constraints. However, when v2 introduces new statuses, verify v1 clients still receive a valid projection—never let a new state break v1 enums or XSDs.

## 19. Anti-patterns to avoid

### 19.1. One `@PayloadRoot` for all versions and guessing version from inner data

For instance, inspecting raw XML for `includeHistory` to infer v2. Schema-invalid requests can be misclassified, namespaces get mixed up, and compatibility bugs emerge.

**Fix:** use versioned QNames or a version selector defined in WSDL/policy, then validate against the matching schema.

### 19.2. Swapping namespaces only when marshalling the response

A v1 request is handled with v2 JAXB classes, then code runs `replace("v2","v1")` on the XML string. Uncontrolled text surgery breaks QNames, WS-Security signatures, element ordering, and types.

**Fix:** separate mappers and schema-generated JAXB classes.

### 19.3. WSDL v1 pointing to XSD v2

Changing `schemaLocation` so v1 WSDL imports the v2 schema without reviewing QNames/contracts. Client codegen builds an XML model incompatible with the service endpoint.

**Fix:** package artifacts per version and test `xs:import` and QName references.

### 19.4. Duplicate mappings relying on bean order

Two endpoints claiming the same QName must never be arbitrated by scan-order luck or unverified endpoint mapping precedence.

**Fix:** one unique routing key per contract or deliberate isolation.

### 19.5. Returning the latest schema for all Faults

A shared resolver emitting v2-namespaced `ShipmentFaultDetail` for a v1 request can break legacy proxies.

**Fix:** map internal errors to typed Faults matching each contract version and its WSDL.

### 19.6. Failing to measure per-version traffic

Assuming v1 is unused because no support tickets arrived, then deleting the endpoint.

**Fix:** collect metrics, establish clear EOL agreements, and track clients/partners before removal.

### 19.7. Applying one security policy across all versions without review

v1 requires legacy certificates while v2 uses newer algorithms; an overly broad shared configuration can allow weak algorithms on v2 or accidentally block v1.

**Fix:** manage support/retirement policies per partner, version, and route; run end-to-end WS-Security/mTLS tests.

## 20. Recommended rollout workflow

1. **Audit current contract**: document v1 XSD/WSDL, namespaces, operations/QNames, SOAP bindings, Faults, and security policies.
2. **Assess v2 changes**: identify breaking schema, semantic, Fault, enum, and security changes.
3. **Choose a version selector**: prefer distinct namespace URIs or root elements. If forced to use `SOAPAction`/path/header, design mappings and conflict tests.
4. **Create independent v2 artifacts**: versioned XSD/WSDL with resolvable imports and complete document/literal bindings.
5. **Generate separate JAXB models**: `contract.v1`/`contract.v2` packages, separate build outputs, never edit generated code.
6. **Build v2 endpoint and mapper**: share application services when semantics permit; keep JAXB out of the domain.
7. **Configure versioned validation and Faults**: never apply v2 schemas/Faults to v1 requests.
8. **Configure security**: TLS/mTLS, WS-Security, signatures, timestamps, certificates, and authorization per agreed policy.
9. **Test routing**: v1/v2 QNames, prefix variations, missing namespaces, action mismatches, unknown v3, duplicate mappings.
10. **Run contract/interop tests**: XML schema, JAXB, `SOAPAction`, SOAP 1.1/1.2, multi-platform clients, and WSDL publication.
11. **Deploy in parallel**: monitor traffic and errors per version; support partner-by-partner migration.
12. **Retire v1 in a controlled manner**: send notices, verify legacy clients, confirm EOL, and keep a rollback plan.

## 21. Practice exercises

### Exercise 1 — Dispatch by QName

Create two SOAP XML messages sharing `localPart` `GetShipmentStatusRequest` with `v1` and `v2` namespaces. Write two `@Endpoint` handlers and use `MockWebServiceClient` to verify each message reaches its respective handler. Then change XML prefixes while keeping namespaces and prove routing stays identical.

### Exercise 2 — Catch duplicate mapping errors

Intentionally declare two handlers with `@PayloadRoot(namespace="urn:example:shipment", localPart="GetShipmentStatusRequest")` in one dispatcher. Observe startup/test behavior in your Spring-WS version. Design a fix that does not depend on bean scan order.

### Exercise 3 — Translate JAXB via domain mappers

Generate JAXB from both sample XSDs. Create a shared `ShipmentSnapshot`, a v1 mapper returning only `shipmentId/status`, and a v2 mapper adding `checkpoints` when `includeHistory=true`. Validate output XML against each matching schema.

### Exercise 4 — WSDL and `SOAPAction`

Publish two WSDLs with distinct `SOAPAction` bindings. Test with a Java client and a .NET or other SOAP tool. Send a v1 Body QName with a v2 action; observe which key the framework routes by and propose a mismatch-blocking policy.

### Exercise 5 — Versioned Faults and security

Add typed `ShipmentFaultDetail` to v1/v2 XSD/WSDLs. Simulate an invalid shipment ID, schema-invalid XML, invalid WS-Security signature, and untrusted certificate. Verify published Fault details match the version namespace, trigger no side effects, and leak no sensitive data.

### Exercise 6 — EOL plan

Suppose v1 still carries 15% of traffic, including one partner using it for month-end batch runs. Draft a phased migration plan covering contract tests, metrics, support windows, EOL notices, rollback, and handling clients sending unknown QNames after retirement.

## 22. Pre-release review checklist

- [ ] Every version has independent XSD/WSDL artifacts with accurate, versioned namespaces/QNames.
- [ ] Every `@PayloadRoot` mapping has a unique QName key within its dispatcher scope.
- [ ] If the same QName must route differently, explicit `EndpointMapping` rules or real isolation are configured—never luck.
- [ ] v1/v2 JAXB models generate into distinct packages with no class collisions or stale sources.
- [ ] Domain/application services never import generated JAXB classes or SOAP transport classes.
- [ ] Mapper v1 preserves v1 XML; mapper v2 emits v2 XML compliant with v2 schema.
- [ ] Static/dynamic v1/v2 WSDLs are published at the right URLs and all imports resolve.
- [ ] `SOAPAction`, Envelope version, namespace, and Body QName are checked consistently.
- [ ] Validation blocks schema-invalid payloads before use cases execute.
- [ ] Typed SOAP Faults use the version's namespace/WSDL when published.
- [ ] WS-Security, TLS/mTLS, truststores, certificate rotation, and authorization follow policy.
- [ ] Logs never contain sensitive data, and high-cardinality IDs stay out of metric labels.
- [ ] Integration tests cover prefix changes, action mismatches, unknown namespaces, and duplicate mappings.
- [ ] Interop tests cover Java/JAXB and real partner stacks if required by contract.
- [ ] Per-version usage metrics, migration schedule, and v1 retirement plan are in place.

## 23. Summary

**Routing multiple contract versions in a single Spring-WS application** is an XML boundary and message-mapping problem, not a matter of sprinkling `if (version)` into business logic. Under the standard strategy, each version has an **explicit namespace QName**, dedicated XSD/WSDL, and separate JAXB model; `@PayloadRoot` directs v1/v2 requests to their respective endpoint adapters, which translate into a shared application/domain service when semantics allow.

A production-ready enterprise system also requires accurate WSDL publication, version-matched validation and Faults, governed `SOAPAction`/security policies, real XML testing across diverse clients, traffic observability, and planned migrations. When QNames cannot distinguish versions, explicitly choose action/path/header routing or deployment isolation and test every conflict case—never rely on implicit endpoint mapper assumptions.
