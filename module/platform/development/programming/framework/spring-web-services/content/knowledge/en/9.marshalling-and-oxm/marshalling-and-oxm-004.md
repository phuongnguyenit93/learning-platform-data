# Choosing Scan Scope and Avoiding Missing Classes in JAXB Context

## 1. Why Is Choosing the JAXB Context Scope a Critical Decision?

In a **contract-first** **Spring Web Services (Spring-WS)** project, the XSD and WSDL define the exact XML elements exchanged between client and server. The JAXB code generator (commonly called XJC) turns the XSD model into Java classes, and **Spring OXM** (*Object/XML Mapping*) supports converting between Java objects and XML:

- **Marshalling:** Java object → XML.
- **Unmarshalling:** XML → Java object.

To accomplish this, JAXB requires a **`JAXBContext`** containing metadata about the relevant Java types, root elements, and mapping descriptors. In Spring, `org.springframework.oxm.jaxb.Jaxb2Marshaller` builds and uses this context; a single bean can act as both `Marshaller` and `Unmarshaller`.

A common mistake is choosing a scan scope that is too narrow or omitting required classes:

```text
jakarta.xml.bind.JAXBException:
  class org.example.orders.contract.v1.GetOrderRequestType
  nor any of its super class is known to this context
```

Or the XML reaches the server yet fails to be recognized:

```text
jakarta.xml.bind.UnmarshalException:
  unexpected element (uri:"https://example.org/orders/v1",
                      local:"GetOrderRequest").
  Expected elements are ...
```

These two errors may be related, yet they are **not identical**: one means the JAXB context does not know about the **Java class**; the other can occur because the context does not know about the **global XML element** or the XML carries the wrong QName.

In an enterprise SOAP service, picking the wrong context does more than trigger exceptions. It can slow startup, mix contract versions, emit XML with wrong namespaces, prevent clients from reading responses, or work locally while failing after packaging/deployment. This lesson focuses on defining the right context scope, testing thoroughly, and handling multiple XSDs/packages.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain the exact roles of `JAXBContext`, `Jaxb2Marshaller`, `ObjectFactory`, `jaxb.index`, and `package-info.java`.
2. Choose appropriately among `contextPath`, `classesToBeBound`, and `packagesToScan`.
3. Avoid missing global elements, shared types, subtypes, enums, or packages outside the scan scope.
4. Configure a Spring-WS SOAP client and verify actual XML output, including `JAXBElement`.
5. Diagnose `class is not known to this context`, `unexpected element`, `IllegalAnnotationsException`, and `javax`/`jakarta` conflicts.
6. Design automated tests to catch misconfigured contexts before release.

**Running example:** a SOAP operation `GetOrder`. Request/response use namespace `https://example.org/orders/v1`; the XSD separates order business types from shared address types, and JAXB generates Java models into two corresponding packages.

## 2. What Does a JAXB Context Know and Not Know?

### 2.1. Context as a Collection of XML Binding Metadata

A `JAXBContext` is initialized from a set of **classes** or **packages**. It inspects JAXB annotations to recognize:

- XML types and Java field/property mappings.
- Element names, namespaces, and structure.
- Enums, inheritance hierarchies, and types referenced per JAXB rules.
- Global element declarations via `@XmlRootElement` or `@XmlElementDecl` in `ObjectFactory`.
- Type-mapping adapters, such as `@XmlJavaTypeAdapter`, when properly configured.

**Merely having a class on the classpath does not mean `JAXBContext` knows about it automatically.** Similarly, knowing `GetOrderRequestType` does not guarantee the context knows the root element `{https://example.org/orders/v1}GetOrderRequest` if that root is declared in `ObjectFactory` and the factory is absent from the context.

```mermaid
flowchart LR
    X["Contract XSD/WSDL"] --> G["XJC generates JAXB classes"]
    G --> P["Java packages"]
    P --> C["Jaxb2Marshaller creates JAXBContext"]
    C --> M["marshal: object → XML"]
    C --> U["unmarshal: XML → object"]
    M --> T["SOAP client/server"]
    U --> T
    C -. "Missing class / root declaration" .-> E["JAXBException, UnmarshalException"]
```

A properly configured JAXB context must **cover the full XML model being exchanged** without mixing incompatible contract types. It does not need to contain every class in the entire application.

### 2.2. Root Elements vs. Java Types

Suppose an XSD defines a named complex type and a separate global element:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">

  <xs:complexType name="GetOrderRequestType">
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="GetOrderRequest"
              type="tns:GetOrderRequestType"/>
</xs:schema>
```

Depending on XJC configuration, the Java model may include:

```text
org.example.orders.contract.v1.GetOrderRequestType
org.example.orders.contract.v1.ObjectFactory
org.example.orders.contract.v1.package-info
```

`GetOrderRequestType` represents the **type**; `ObjectFactory` may contain a `createGetOrderRequest(...)` method annotated with `@XmlElementDecl`, representing the **global element** with QName `{https://example.org/orders/v1}GetOrderRequest`.

Example using the XJC-generated wrapper:

```java
GetOrderRequestType value = new GetOrderRequestType();
value.setOrderId("ORD-000123");

ObjectFactory factory = new ObjectFactory();
JAXBElement<GetOrderRequestType> root =
    factory.createGetOrderRequest(value);

ordersMarshaller.marshal(root, new StreamResult(System.out));
```

Valid output may look like:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1">
  <ord:orderId>ORD-000123</ord:orderId>
</ord:GetOrderRequest>
```

If XJC generates a class annotated with `@XmlRootElement`, you can usually marshal that class directly. If the generator uses `JAXBElement`, you need the proper wrapper. **Do not assume every JAXB class has `@XmlRootElement`**.

### 2.3. `package-info.java` and Namespaces

A JAXB package generated from an XSD may contain:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/orders/v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package org.example.orders.contract.v1;
```

The `@XmlSchema` annotation declares the default namespace for types/elements in the package. However, **`package-info.java` does not replace `ObjectFactory` or root element declarations**. Nor does it automatically register arbitrary classes in that package if the context is built from a different class list.

A QName depends on **namespace URI + local name**, not prefix spelling. XML tests should compare QNames, not a specific hardcoded prefix like `ord` or `ns2`.

## 3. Three Primary Options on `Jaxb2Marshaller`

Spring OXM offers three standard ways to define the binding scope:

1. `setContextPath(...)` — specifies **JAXB packages** using JAXB bootstrap metadata.
2. `setClassesToBeBound(...)` — specifies an **explicit set of Java classes**.
3. `setPackagesToScan(...)` — instructs Spring to scan **packages** for classes with JAXB annotations.

These are **three mutually exclusive strategies for a single bean**; do not call all three setters expecting a union of scopes. `Jaxb2Marshaller` validates its strategy configuration at initialization, and mixing strategies can trigger configuration errors.

| Criterion | `contextPath` | `classesToBeBound` | `packagesToScan` |
|---|---|---|---|
| Input | List of packages per JAXB conventions | Explicit `Class<?>` list | List of packages to scan |
| Best suited for | XJC-generated JAXB models with full `ObjectFactory`/`jaxb.index` | Small models or exact class-level control | Many annotated JAXB classes when avoiding manual listing |
| Coverage | Package context registered via JAXB | Explicit classes and reachable JAXB references | Classes found by the scanner within the packages |
| Reliance on `ObjectFactory`/`jaxb.index` | Usually **requires** at least one of the two in each context package | Does not require `jaxb.index` when classes are listed directly; still needs root declarations when using `JAXBElement` | Scanner can pick up `@XmlRegistry`/`ObjectFactory` if within scan scope |
| Risks | Wrong package, missing bootstrap metadata, forgotten shared package | Missing root declarations, subtypes, or standalone types | Scan too narrow or too broad, picking up the wrong contract version |
| Cost/Clarity | Initialized via JAXB provider | Explicit, easy to code-review | Carries classpath scan overhead and annotation/packaging sensitivity |

**Starting recommendation:** when XJC generates complete `ObjectFactory` classes in contract packages, `contextPath` is direct and readable. When models are small and tightly controlled, use `classesToBeBound`. When annotated JAXB models span multiple packages that are tedious to enumerate, use `packagesToScan` with a tightly bounded scope.

## 4. Option 1: `contextPath` — Relying on JAXB Packages

### 4.1. A Single XJC-Generated Package

Suppose the contract model is generated into `org.example.orders.contract.v1` and contains an `ObjectFactory`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrdersOxMConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract.v1");
        return marshaller;
    }
}
```

When creating a context via `contextPath`, JAXB looks for package-level class declarations—typically **`ObjectFactory.class` or `jaxb.index`** inside the package. Passing an arbitrary Java package unprepared for JAXB into `contextPath` can produce an error like:

```text
jakarta.xml.bind.JAXBException:
  "org.example.orders.contract.v1" doesnt contain
  ObjectFactory.class or jaxb.index
```

The proper fix is ensuring the **XSD-generated package** and its JAXB bootstrap artifacts are present in the runtime output, rather than blindly switching to a parent package name.

### 4.2. Using Multiple JAXB Packages

Suppose an orders XSD uses an address type defined in a shared schema, and XJC generates:

```text
org.example.orders.contract.v1/
  ObjectFactory.class
  GetOrderRequestType.class
  GetOrderResponseType.class

org.example.shared.contract.v1/
  ObjectFactory.class
  AddressType.class
  CountryCodeType.class
```

With context path bootstrapping, pass a **colon-separated** string per JAXB syntax:

```java
marshaller.setContextPath(
    "org.example.orders.contract.v1" +
    ":org.example.shared.contract.v1"
);
```

Do not use semicolons or commas to join packages in `contextPath`. Colons separate JAXB context packages and are **unrelated** to colons in namespace URIs.

Key notes:

- Every package in `contextPath` must satisfy the JAXB provider's bootstrap rules.
- Context path is not a physical filesystem directory like `src/main/java/...`; it is **Java package names** present on the runtime classpath.
- A package sharing a similar name to the namespace is not automatically valid; inspect the actual XJC-generated package.
- If the JAXB provider detects colliding XML type/element declarations across two packages, widening the scan scope will **not** fix it. You must resolve duplicate definitions and design context partitioning.

### 4.3. When Is `contextPath` Not Suitable?

If a handwritten JAXB model consists solely of an `@XmlRootElement` class with no `ObjectFactory`/`jaxb.index`, `setContextPath(...)` may fail to initialize the context as JAXB expects. In such cases, `setClassesToBeBound(MyRoot.class)` or `setPackagesToScan(...)` is usually simpler.

Do not hand-author an untested `jaxb.index` file just to silence a startup error. If you genuinely use `jaxb.index`, each line must accurately reference classes in that package following JAXB formatting rules, backed by marshalling and unmarshalling tests.

## 5. Option 2: `classesToBeBound` — Controlling an Explicit Class Set

### 5.1. Explicit Configuration

For a moderately sized model, you can pass the exact classes to bind:

```java
@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setClassesToBeBound(
        org.example.orders.contract.v1.ObjectFactory.class,
        org.example.orders.contract.v1.GetOrderRequestType.class,
        org.example.orders.contract.v1.GetOrderResponseType.class,
        org.example.shared.contract.v1.AddressType.class
    );
    return marshaller;
}
```

This is an **alternative** to the configuration in section 4.1—do not register two `ordersMarshaller` beans with the same name. Spring passes this class list to JAXB context initialization; referenced types reachable via JAXB metadata may be discovered automatically per JAXB rules, but **do not assume every standalone class or subtype will be discovered automatically**.

In the example:

- The orders package's `ObjectFactory` registers global element declarations like `GetOrderRequest` if XJC emits roots via `@XmlElementDecl`.
- `GetOrderRequestType` and `GetOrderResponseType` are the payload types.
- `AddressType` is explicitly included to control shared types and avoid relying on indirect inference.

If the shared package also declares global elements that clients must marshal/unmarshal **as standalone roots**, you may need to register `org.example.shared.contract.v1.ObjectFactory.class` or the corresponding root classes as well. **Include both the Java types and the root declarations actually used**, rather than looking solely at request fields.

### 5.2. Classes Commonly Overlooked

| Category | Example | Symptom When Missing |
|---|---|---|
| **Global element declarations** | `ObjectFactory` with `@XmlElementDecl` | XML root is unrecognized or `JAXBElement` cannot be marshalled |
| **Request/response root types** | `GetOrderRequestType`, `GetOrderResponseType` | `class ... is not known to this context` |
| **Shared types** | `AddressType`, `MoneyType` | Binding errors when the context encounters an out-of-scope type |
| **Enums** | `OrderStatusType`, `CurrencyCodeType` | Values fail to map or enum metadata is missing when used standalone |
| **Polymorphic subtypes** | `DomesticAddressType`, `InternationalAddressType` | `xsi:type` errors or JAXB fails to recognize the subtype |
| **Fault-only types** | `BusinessFaultType` | Client fails to decode contract-defined fault details |
| **Separately schema'd XML headers** | `CorrelationHeaderType` | Custom SOAP headers lack binding types |

Not every row in this table **must** always be listed manually: JAXB can discover types referenced through annotations. The table serves as a list of **verification checkpoints**. Types used standalone or appearing only as runtime subtypes are easy to miss if you only test the happy path.

### 5.3. Trade-Off When Extending the Model

The greatest strength of `classesToBeBound` is **explicitness**: adding a new global root or subtype makes the change immediately obvious in code review. The downside is having to update the list as schemas evolve; forgetting a new class may allow the application to start up while failing only when an infrequently used operation receives a request.

To stay safe, turn every global request, response, fault, and header published in the WSDL into **marshalling and unmarshalling test cases**, rather than guessing the list is complete.

## 6. Option 3: `packagesToScan` — Scanning for Annotated JAXB Classes

### 6.1. Configuring Specific Packages to Scan

If JAXB models live in packages with proper annotations:

```java
@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setPackagesToScan(
        "org.example.orders.contract.v1",
        "org.example.shared.contract.v1"
    );
    return marshaller;
}
```

Spring-WS/Spring OXM uses classpath scanning to locate types carrying JAXB annotations. `Jaxb2Marshaller`'s scanner recognizes binding-relevant annotations such as `@XmlRootElement`, `@XmlType`, `@XmlSeeAlso`, `@XmlEnum`, and `@XmlRegistry` (depending on the Spring version). For XJC-generated classes, `ObjectFactory` is typically annotated with `@XmlRegistry`.

Key requirements:

1. Classes **must be compiled and present on the runtime classpath** when the scanner executes.
2. Configured packages must match the actual generated model packages and scan scope.
3. Generated classes must use the **`jakarta.xml.bind`** or **`javax.xml.bind`** annotation family matching your Spring version.
4. Global elements represented via `ObjectFactory`/`@XmlElementDecl` must also fall within the scanned packages and be picked up by the scanner.
5. Practical tests must verify every required root QName and subtype, even after context initialization succeeds.

**Do not equate package scanning with XML namespace scanning.** The scanner reads Java classes; it does not inspect the WSDL to discover operations and fill in missing types.

### 6.2. Scope Too Narrow

Example:

```java
marshaller.setPackagesToScan("org.example.orders.contract.v1");
```

while a standalone header or fault DTO resides in `org.example.shared.contract.v1`. Without a JAXB reference path from the scanned classes, the context may remain unaware of that type. Happy-path `GetOrder` tests pass, yet requests with extended headers or fault details fail.

Fix: identify **all packages generated from the XSDs comprising the contract**, then include every required package in `packagesToScan` or switch to a more explicit strategy. Test with XML covering the previously missed cases.

### 6.3. Scope Too Broad

Example to avoid when a repository hosts multiple contract versions:

```java
marshaller.setPackagesToScan("org.example");
```

Inside `org.example` there might be:

```text
org.example.orders.contract.v1
org.example.orders.contract.v2
org.example.payments.contract.v1
org.example.audit.contract
org.example.rest.dto
```

Scanning too broadly slows context startup, hampers code review, and increases the risk of **conflicts between XML types or elements sharing a QName**. Different versions may use different namespaces with identical Java class names—or worse, keep the same QName while introducing incompatible content changes.

**Safe practice:** scan narrowly by *contract and version*; for example, only `org.example.orders.contract.v1` plus actually required shared packages. Never use `setPackagesToScan("org")` or `setPackagesToScan("com")` as a quick hack for a missing class error.

### 6.4. When Should You Use the Scanner?

`packagesToScan` is useful when:

- JAXB classes are written or generated in a clean package layout without a convenient `contextPath`.
- Many JAXB-annotated types exist, making explicit class lists unwieldy.
- Test coverage spans all requests, responses, and faults to guarantee the scan scope is sufficient.

If a partner or build provides a stable XJC package with `ObjectFactory`, `contextPath` is usually clearer. If you need exact control over every type, `classesToBeBound` fits better.

## 7. Multi-XSD Models: How to Scope the Context

Suppose the `OrdersService` WSDL imports two schemas:

```text
orders.xsd       targetNamespace=https://example.org/orders/v1
common.xsd       targetNamespace=https://example.org/common/v1
```

The orders XSD defines `GetOrderRequest` and `GetOrderResponse`, referencing `AddressType` from common. JAXB generation yields:

```text
org.example.orders.contract.v1/
  ObjectFactory.java
  GetOrderRequestType.java
  GetOrderResponseType.java
  OrderStatusType.java
  package-info.java

org.example.common.contract.v1/
  ObjectFactory.java
  AddressType.java
  CurrencyType.java
  package-info.java
```

This example uses `org.example.common.contract.v1` (rather than `shared` in earlier examples) because package names depend on codegen configuration. **Always check the generated package names in actual build output rather than guessing from namespaces.**

### 7.1. Two Complete Configurations Equivalent in Goal

**Option A — via context path:**

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath(
    "org.example.orders.contract.v1" +
    ":org.example.common.contract.v1"
);
```

**Option B — via package scanner:**

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setPackagesToScan(
    "org.example.orders.contract.v1",
    "org.example.common.contract.v1"
);
```

These two snippets are **separate alternatives**—never configure both on the same bean. You cannot assume they always yield identical metadata across every JAXB class set, because one uses **JAXB package bootstrapping** while the other uses **Spring classpath scanning**. Verify equivalence with tests.

### 7.2. What If Operations Use Different Schema Versions?

For example:

- `OrdersV1Client` uses `orders-v1.wsdl` and package `org.example.orders.contract.v1`.
- `OrdersV2Client` uses `orders-v2.wsdl` and package `org.example.orders.contract.v2`.

Consider declaring **two distinct `Jaxb2Marshaller` beans**, one per contract version:

```java
@Bean("ordersV1Marshaller")
public Jaxb2Marshaller ordersV1Marshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("org.example.orders.contract.v1");
    return m;
}

@Bean("ordersV2Marshaller")
public Jaxb2Marshaller ordersV2Marshaller() {
    Jaxb2Marshaller m = new Jaxb2Marshaller();
    m.setContextPath("org.example.orders.contract.v2");
    return m;
}
```

Each `WebServiceTemplate` must inject the matching bean via name/`@Qualifier` and target the matching endpoint version. Separating contexts reduces the risk of mixing JAXB classes or XML QNames across versions, especially on breaking schema changes.

Never spin up a fresh `JAXBContext` per call to "avoid collisions." Context creation is resource-intensive; Spring manages `Jaxb2Marshaller` as a **singleton bean** to reuse configuration and cache `JAXBContext`.

## 8. Connecting `Jaxb2Marshaller` to a Spring-WS SOAP Client

### 8.1. Configuring `WebServiceTemplate`

Assuming `ordersMarshaller` is registered using **one** of the three strategies above:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfig {

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("https://partner.example.org/ws/orders");
        return template;
    }
}
```

The endpoint URI is **environment configuration** and should be externalized via `@ConfigurationProperties` in a real application. It is **not** a JAXB `contextPath` or XML namespace. Timeouts, TLS, and SOAP version belong to the message sender/message factory and are not resolved automatically by the marshaller.

### 8.2. Sending a Root via `JAXBElement`

For classes generated from an XSD separating named complex types and global elements:

```java
GetOrderRequestType request = new GetOrderRequestType();
request.setOrderId("ORD-000123");

ObjectFactory objectFactory = new ObjectFactory();
JAXBElement<GetOrderRequestType> payload =
    objectFactory.createGetOrderRequest(request);

Object result = ordersWebServiceTemplate.marshalSendAndReceive(
    payload,
    new SoapActionCallback("urn:example:orders:GetOrder")
);

GetOrderResponseType response;
if (result instanceof JAXBElement<?> element
        && element.getValue() instanceof GetOrderResponseType value) {
    response = value;
} else {
    throw new IllegalStateException(
        "Unexpected JAXB response type: " +
        (result == null ? "null" : result.getClass().getName()));
}
```

This snippet uses Java 17+ `instanceof` pattern matching and assumes XJC generated `ObjectFactory#createGetOrderRequest(...)` and a `JAXBElement` response. When the response class carries `@XmlRootElement`, unmarshalling may return `GetOrderResponseType` directly. Verify both shapes **against your actual generated classes** rather than assuming this return shape universally.

**Important:** `SoapActionCallback` sets the SOAP action from the WSDL binding; it does not register JAXB classes or fix contexts. On a `class ... is not known to this context` error, fix context scope/root declarations before adjusting `SOAPAction`.

### 8.3. SOAP Endpoints Do Not Automatically Share the Same OXM Bean

A Spring-WS `@Endpoint` using `@RequestPayload`/`@ResponsePayload` may be handled by JAXB-aware method argument resolvers/return value handlers, whereas `WebServiceTemplate` uses the explicitly wired `Jaxb2Marshaller`.

Therefore:

- **Creating a `Jaxb2Marshaller` bean for the SOAP client does not mean every server endpoint automatically uses that bean.**
- When endpoints rely on JAXB annotations directly, verify which handler/adapter Spring-WS actually selects.
- If you need endpoints to go through a specific OXM marshaller, configure the corresponding adapter (such as the marshalling endpoint adapter mechanism for your Spring-WS version) and test dispatch.
- You can run into cases where **the client marshals fine, yet the endpoint fails to unmarshal** (or vice versa) because the two paths use different contexts/bindings.

Thorough testing must cover **direct client OXM**, **Spring-WS endpoints**, and **wire-level SOAP integration**.

## 9. Diagnosing Missing Classes, Missing Roots, or Wrong Namespaces

When an error occurs, first identify **which layer failed**:

```mermaid
flowchart TD
    A["Runtime SOAP/JAXB failure"] --> B{"Context created successfully?"}
    B -->|No| C["Check strategy, packages, ObjectFactory/jaxb.index, type conflicts"]
    B -->|Yes| D{"Can marshal Java object?"}
    D -->|No| E["Check bound classes and @XmlRootElement/JAXBElement"]
    D -->|Yes| F{"Can unmarshal XML?"}
    F -->|No| G["Check root QName, @XmlElementDecl, namespace, schema"]
    F -->|Yes| H["Check schema validation, SOAP dispatch, and real client"]
```

### 9.1. Common Error Reference

| Message / Symptom | Possible Cause | Resolution |
|---|---|---|
| `class X nor any of its super class is known to this context` | Java class or runtime subclass is outside the binding scope | Verify class, `@XmlSeeAlso`/referenced types; add to scope if needed |
| `doesnt contain ObjectFactory.class or jaxb.index` | `contextPath` points to a package without JAXB bootstrap metadata | Verify XJC-generated package; use `classesToBeBound` or `packagesToScan` if appropriate |
| `unable to marshal type ... as an element because it is missing @XmlRootElement` | Only a JAXB **type** exists without a root element when marshalling directly | Use `ObjectFactory` to build a `JAXBElement`, or a root class with `@XmlRootElement` |
| `unexpected element (uri:"...", local:"...")` | Root QName differs from schema or global root declaration is missing from context | Verify XML namespace/local name, `ObjectFactory/@XmlElementDecl`, and context |
| `IllegalAnnotationsException` | Conflicting or invalid JAXB annotations | Inspect all nested causes; fix generated bindings or class model |
| Multiple elements/types with the same QName | Mixing two incompatible schemas/versions in one context | Split contexts and resolve mappings/namespaces cleanly |
| Fails only on production server | Generated classes missing from packaged JAR, profile, or scan scope difference | Inspect build artifacts and target environment's runtime classpath |
| Fails only on newer Spring Boot | Mixing `javax.xml.bind` annotations with `jakarta.xml.bind` | Regenerate models using XJC/runtime matching the BOM |
| XML output uses prefix `ns2` instead of `ord` | JAXB picked another prefix for the same namespace URI | Compare QNames, not hardcoded prefix strings |
| XML omits optional fields | Java field is null or JAXB annotation/schema permits absence | Inspect `minOccurs`/`nillable`/`JAXBElement` and business semantics |
| Startup slows down after changing context scope | Scanning too many packages or creating multiple contexts | Narrow scan scope, use singleton beans, measure startup and test |
| XML parses fine despite invalid XSD facets | JAXB unmarshalling does not enforce full schema validation by default | Enable schema validation explicitly and test negative XML cases |

### 9.2. Practical Investigation Workflow

1. **Read the authoritative WSDL/XSD:** list the QNames of all requests, responses, faults, and business headers.
2. **Inspect XJC output:** check the exact packages, root classes, `ObjectFactory`, `@XmlElementDecl`, `package-info`, and shared types.
3. **Trace active beans:** check which marshaller is injected into which client template, and how endpoint handlers/adapters resolve JAXB/OXM.
4. **Verify a single configuration strategy:** `contextPath`, `classesToBeBound`, or `packagesToScan`; avoid mixing approaches.
5. **Initialize the context in tests:** catch package/bootstrap/annotation errors immediately at startup.
6. **Marshal and unmarshal every root:** including faults and headers where present.
7. **Validate XML against the XSD:** verify QNames, attributes, `xsi:nil`, element order, and enums.
8. **Test SOAP over servlet/HTTP:** separate OXM failures from `SOAPAction`, endpoint mapping, SOAP version, or TLS issues.

Avoid patching annotations in generated classes just to hide a context bug; the next XJC run will wipe them out. When customizations are needed, use a proper binding file managed alongside the contract.

## 10. Fail-Fast Testing: Building the Context Before Production

### 10.1. Initializing `Jaxb2Marshaller` in the Spring Context

In standard bean configuration, `Jaxb2Marshaller`'s Spring lifecycle initializes the JAXB context at startup unless lazy initialization is enabled. Prefer eager startup checks so rarely invoked operations do not fail only in production.

Configuration test example:

```java
@SpringBootTest
class OrdersMarshallerContextTest {

    @Autowired
    private Jaxb2Marshaller ordersMarshaller;

    @Test
    void marshallerBeanIsAvailable() {
        assertNotNull(ordersMarshaller);
    }
}
```

This is only a **smoke test** confirming the Spring context creates the bean; it does not prove every JAXB root works. Supplement it with real marshalling/unmarshalling tests.

### 10.2. Verifying the Root QName on Marshalling

Example verifying that a marshalled request carries the expected namespace and local name:

```java
@Test
void requestMarshallingKeepsExpectedRootQName() throws Exception {
    GetOrderRequestType value = new GetOrderRequestType();
    value.setOrderId("ORD-000123");

    JAXBElement<GetOrderRequestType> root =
        new ObjectFactory().createGetOrderRequest(value);

    StringResult result = new StringResult();
    ordersMarshaller.marshal(root, result);

    DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature(
        "http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities", false);

    Document document = factory.newDocumentBuilder()
        .parse(new InputSource(new StringReader(result.toString())));

    assertEquals("GetOrderRequest",
                 document.getDocumentElement().getLocalName());
    assertEquals("https://example.org/orders/v1",
                 document.getDocumentElement().getNamespaceURI());
}
```

This example uses JUnit 5, `javax.xml.parsers.DocumentBuilderFactory`, `org.w3c.dom.Document`, `org.xml.sax.InputSource`, `java.io.StringReader`, and `org.springframework.xml.transform.StringResult`. **DOM parsers must be fully hardened in real applications** (restricting DTDs/external entities and external resource access); the snippet shows baseline settings, not comprehensive hardening for every parser/provider.

Do not assert a hardcoded prefix like `ord`: JAXB may emit `ns2` while the QName remains identical. Assert structurally using namespace-aware DOM/XPath or XMLUnit.

### 10.3. Testing Unmarshalling with Contract-Compliant XML

```java
@Test
void responseUnmarshallingRecognizesGlobalElement() {
    String xml = """
        <ord:GetOrderResponse
          xmlns:ord="https://example.org/orders/v1">
          <ord:orderId>ORD-000123</ord:orderId>
          <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
        """;

    Object result = ordersMarshaller.unmarshal(
        new StreamSource(new StringReader(xml)));

    assertNotNull(result);
    // Verify the returned type (JAXBElement or root class),
    // QName, and fields against the actual schema/XJC output.
}
```

This is a **test skeleton** to be completed for your specific WSDL/XSD. If the response class has `@XmlRootElement`, the result may be that class; if the global element is declared via `ObjectFactory`, the result is usually `JAXBElement<GetOrderResponseType>`. The goal is verifying the **exact XML root and data**, not merely `result != null`.

### 10.4. Testing the Full Set of Roots and Subtypes

Your test suite should cover at least:

| Test Data | What It Proves |
|---|---|
| `GetOrderRequest` | Context recognizes the global request element and marshals the right QName |
| `GetOrderResponse` | Context reads responses, enums, and fields per the XSD |
| Business fault detail | Dedicated fault types are bound as well |
| JAXB-typed SOAP Headers | Header elements fall within scope if JAXB handles headers |
| Shared types from other XSDs | No missing classes/packages outside the orders package |
| Subtypes with `xsi:type` | Runtime recognizes permitted subtypes |
| Request with wrong namespace | Rejected or detected rather than silently misbound |
| Out-of-contract enum value | Schema validation/client surfaces the error clearly |
| v2 object sent through v1 marshaller | Prevented from serializing into an invalid v1 message |

A round-trip test (Java → XML → Java) is necessary yet **insufficient**: both directions can share the exact same deviation when using the same JAXB model. Use XML fixtures from the contract or an independent client and validate against the XSD.

## 11. Schema Validation and XML Security After Fixing the Context

`JAXBContext` supplies mapping metadata; **it is not equivalent to a full schema validator**. For instance, an `xs:string` constrained by `xs:pattern` in the XSD may map to `String` in JAXB, without JAXB enforcing the pattern unless schema validation is enabled.

With Spring OXM, you can instruct `Jaxb2Marshaller` to validate against a schema during marshalling/unmarshalling:

```java
@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath(
        "org.example.orders.contract.v1" +
        ":org.example.common.contract.v1");

    marshaller.setSchema(
        new ClassPathResource("xsd/orders.xsd"));
    return marshaller;
}
```

When an XSD uses `xs:import`/`xs:include`, ensure dependent resources resolve in a controlled way. Some contracts require registering multiple schemas or a custom `LSResourceResolver`. Setting a schema will not fix a **Java class missing from the context**; resolve context scope first, then validate XML contents.

When deploying Spring-WS endpoints, `PayloadValidatingInterceptor` is an option for validating the **SOAP payload** at the server boundary. It differs from OXM marshaller schema validation; verify which execution path actually runs so you do not assume validation is active while requests flow through another adapter.

### 11.1. Hardening Parsers and Bounding Inputs

SOAP carries XML from external sources, so you must control:

- DTDs/external entities, XXE, and external resource fetches.
- XML size, nesting depth, element counts, and processing resources.
- Schema imports/includes from untrusted locations or arbitrary network URLs.
- Payload logging containing sensitive data, SOAP Security Headers, and signatures.

Spring OXM exposes related properties such as `setSupportDtd(...)` and `setProcessExternalEntities(...)` on `Jaxb2Marshaller`. In applications accepting untrusted XML, **do not enable DTDs/external entities** unless justified and accompanied by corresponding safeguards. Because some application-constructed XML `Source` objects use their own parsers, apply security settings **at the parser source**, not solely on the JAXB marshaller.

For WS-Security requirements such as digital signatures, X.509 certificates, or SOAP encryption, configure dedicated security interceptors and safeguards. A JAXB context knows how to map XML; it **does not authenticate callers** and does not replace TLS/WS-Security.

## 12. Performance, Packaging, and Context Maintenance

### 12.1. Context Initialization Is Expensive

`JAXBContext` inspects class metadata and builds binding models. Re-creating it on every SOAP request spikes CPU, latency, and allocations. In Spring:

- Create `Jaxb2Marshaller` once as a **singleton bean** per contract scope.
- Let beans/contexts initialize and validate at startup where appropriate.
- Avoid creating `new Jaxb2Marshaller()` or `JAXBContext.newInstance(...)` inside per-request handler methods.
- Never share a stateful `jakarta.xml.bind.Marshaller` or `Unmarshaller` directly across threads; `JAXBContext` is designed for reuse, while marshaller/unmarshaller instances require proper lifecycle and concurrency management. Spring OXM supports a shared-bean usage model safely.

Across multiple WSDLs/versions, splitting contexts along contract boundaries increases the number of contexts while preventing metadata collisions. Balance startup resources against isolation, and profile when facing real bottlenecks.

### 12.2. Verifying Generated Classes in Runtime Artifacts

A common issue is **IDE builds succeed while the packaged JAR/container misses classes**. For example, an XJC plugin generates classes under `target/generated-sources` or `build/generated`, yet they are not wired into the source set/compile path properly.

Checklist:

1. XJC/plugin runs before compilation and targets the right JAXB version.
2. Generated classes are compiled into `.class` files and packaged into the JAR or dependency.
3. `ObjectFactory.class`, `package-info.class`, and required enums/types exist on the runtime classpath.
4. If using `jaxb.index`, the resource is packaged at the exact path and format expected.
5. No two artifacts on the classpath ship incompatible versions of the generated model.
6. Spring Boot fat JAR classloaders and container images still let the scanner locate annotated classes as configured; confirm with a smoke test on the built artifact.

Do not add an unmanaged manual file-copy step to deployment. Fix the generator/build configuration so CI produces reproducible artifacts.

### 12.3. `javax.xml.bind` vs. `jakarta.xml.bind`

Spring Boot 3/Spring Framework 6 and Spring-WS 4 use the **`jakarta.xml.bind`** JAXB stack. Legacy projects may use **`javax.xml.bind`**. When upgrading:

- Choose an XJC/generator emitting annotations matching the target runtime.
- Upgrade the JAXB API, runtime provider, and related OXM/client/endpoint libraries together.
- Avoid mixing `@javax.xml.bind.annotation.XmlRootElement` with a scanner expecting `jakarta.xml.bind.annotation.XmlRootElement`: annotations in different packages are **completely distinct types**.
- Add context initialization and marshalling/unmarshalling tests after upgrading.

Never try to work around mismatches by importing both APIs simultaneously and hoping a single `JAXBContext` understands both. Standardize on a consistent stack.

## 13. Decisions to Document in Contract-First Design

Before writing JAXB configuration, establish a checklist table:

| Decision | What to Record |
|---|---|
| Contract version | Approved WSDL/XSD version, namespaces, and specification docs |
| Context scope | Relevant Java packages and JAXB classes |
| Strategy | `contextPath`, `classesToBeBound`, or `packagesToScan` |
| Root mechanism | `@XmlRootElement` vs. `@XmlElementDecl`/`JAXBElement` |
| Cross-package types | Shared XSDs, faults, SOAP headers, subtypes |
| Generator setup | XJC version, Java package mappings, binding files, `javax`/`jakarta` |
| Validation | XSD enforced via OXM, Spring-WS interceptor, or both per execution path |
| Version isolation | Whether separate `Jaxb2Marshaller` beans and client templates are required |
| XML security | Parser hardening, external entity restrictions, schema resolution |
| Test evidence | Root QNames, XML fixtures, negative cases, interoperability clients |

### Verification Roadmap by Milestone

```text
M0. Inspect WSDL/XSD and list all global XML elements
  ↓
M1. Run JAXB codegen; verify packages + ObjectFactory + @XmlRootElement
  ↓
M2. Pick one JAXB context strategy and define singleton marshaller
  ↓
M3. Test marshalling/unmarshalling for every request, response, fault, header
  ↓
M4. Run schema validation against independent XML fixtures
  ↓
M5. Wire WebServiceTemplate / Spring-WS endpoints
  ↓
M6. Test real HTTP/SOAP, security, and cross-platform interoperability
  ↓
M7. CI snapshots WSDL/XSD and catches scope regressions
```

If a test at M3 fails to recognize a root element, revisit M1/M2 instead of changing SOAP URLs or `SOAPAction`. If M3 passes but M4 fails, check the **schema/contract**; if M4 passes but M5 fails, check **endpoint adapters, SOAP bindings, and application wiring**.

## 14. Hands-On Exercise: From Missing Classes to Proper Configuration

Suppose a WSDL defines `GetOrder`, and the JAXB model is generated into two packages:

```text
org.example.orders.contract.v1
org.example.common.contract.v1
```

`GetOrderResponseType` references `AddressType` from the common package. Complete these steps:

1. **Create a deliberately broken setup:** configure a `Jaxb2Marshaller` using only `setClassesToBeBound(GetOrderRequestType.class)`. Attempt to marshal a global root via `ObjectFactory` and record the actual failure; note whether it triggers during initialization or marshalling depending on XJC annotations.
2. **Fix with context path:** verify both packages have `ObjectFactory` and configure an `orders:common` context path string using actual package names. Test marshalling requests and unmarshalling responses.
3. **Fix with `classesToBeBound`:** define a **separate** bean listing explicit classes and root factories, testing faults/headers as well if defined in the contract.
4. **Fix with `packagesToScan`:** restrict scanning to those exact two packages; do not scan the entire application.
5. **Verify QNames:** marshalled XML must carry namespace `https://example.org/orders/v1` and local name `GetOrderRequest` regardless of prefix.
6. **Verify schema validation:** construct a response with an invalid status or missing required element and confirm XSD validation rejects it.
7. **Test subtypes and standalone XML roots:** add tests for types appearing only in faults or headers, not just the `GetOrder` happy path.
8. **Verify packaging:** run tests against a production-like build artifact to confirm generated models are on the classpath.
9. **Isolate versions:** define a dedicated marshaller for `v2` and prove code does not accidentally mix v1 and v2.

### Self-Check Questions

1. Why can `JAXBContext` report "not known to this context" even when `GetOrderRequestType.class` is already on the classpath?
2. When is `JAXBElement<GetOrderRequestType>` required instead of marshalling the request class directly?
3. Why can a `contextPath` pointing to a package without `ObjectFactory` or `jaxb.index` fail to initialize?
4. How does `packagesToScan` differ from `contextPath` in its class discovery mechanism?
5. When an XSD imports a shared schema, must every shared class be listed manually? How would you test how JAXB resolves them?
6. Why should you avoid scanning `org.example` if the application hosts both v1 and v2 contracts?
7. Why can XML using prefix `ns2` still conform to the contract if the QName matches?
8. Why does successful context initialization not prove all XSD facets are enforced?
9. Why does a `Jaxb2Marshaller` bean wired into `WebServiceTemplate` not automatically guarantee the server endpoint uses that same context?

## 15. Definition of Done and References

Before signing off on the OXM/JAXB layer of an enterprise SOAP service, confirm:

- [ ] XSD/WSDL and the set of global requests/responses/faults/headers are clearly versioned.
- [ ] Generated JAXB models include complete `ObjectFactory`, `package-info`, classes, and required dependencies.
- [ ] Each `Jaxb2Marshaller` uses **one** scope strategy; scan scope covers the contract without mixing versions.
- [ ] Root elements are handled cleanly via `@XmlRootElement` or `JAXBElement`/`ObjectFactory`.
- [ ] Marshalling/unmarshalling tests cover all required roots, shared types, enums, headers/faults, and subtypes.
- [ ] XML fixtures validate against the XSD; tests check QNames/namespaces and structure without depending on prefixes.
- [ ] SOAP client and server endpoints are tested along real execution paths with their active binding configs.
- [ ] Runtime builds include all generated classes and use a consistent `javax` or `jakarta` stack.
- [ ] XML parsers are hardened; JAXB context is not mistaken for schema validation or WS-Security protection.
- [ ] CI detects context errors, schema/version changes, and codegen drift.

### References

- [Spring Framework — Marshalling XML using O/X Mappers](https://docs.spring.io/spring-framework/reference/data-access/oxm.html): OXM concepts, marshallers, and unmarshallers.
- [Spring Framework — `Jaxb2Marshaller` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setContextPath`, `setClassesToBeBound`, `setPackagesToScan`, schema validation, and XML security.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/): `JAXBContext`, `JAXBElement`, `ObjectFactory`, and XML Schema/Java mapping rules.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): JAXB, SOAP clients, endpoints, contract-first, and validation.
- [W3C — XML Schema Part 1](https://www.w3.org/TR/xmlschema-1/) and [Part 2](https://www.w3.org/TR/xmlschema-2/): data types, global elements, namespaces, and validation.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): how `message`/`part` elements reference XSD global elements in SOAP contracts.

**Key takeaway:** `JAXBContext` must contain **the exact scope of Java types and XML root declarations defined by the contract**, not merely a single class that happens to pass the happy path. Choose `contextPath`, `classesToBeBound`, or `packagesToScan` to match your actual model structure, then use QName, schema, and SOAP integration tests to prove every message is handled correctly.
