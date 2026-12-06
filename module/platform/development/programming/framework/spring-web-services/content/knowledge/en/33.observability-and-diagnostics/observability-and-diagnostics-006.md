# JAXB Errors: Unexpected Elements, Missing Context, and Namespace Mismatches

## 1. Scenario: Valid XML That JAXB Still Cannot Read

A Spring-WS client calls the `GetOrder` SOAP operation. The SOAP response is well-formed XML, Envelope/Body parse cleanly, yet the request fails with an exception:

```text
jakarta.xml.bind.UnmarshalException:
  unexpected element (uri:"urn:example:orders:v2",
  local:"GetOrderResponse").
  Expected elements are
  <{urn:example:orders:v1}GetOrderResponse>
```

Or the log looks like:

```text
unexpected element (uri:"urn:example:documents:v1",
local:"UploadDocumentResponse").
Expected elements are (none)
```

These two errors may look similar, but their root causes differ. The first case usually means the QName in the XML does not match the QName JAXB expects. The second case usually indicates that the JAXB context does not know about a matching root element/class, the model does not declare a root element, or it must be handled via `JAXBElement` from `ObjectFactory`.

In contract-first SOAP integrations with Spring Web Services, JAXB diagnostics must span all layers: SOAP Body, root QName, XSD, generated models, `JAXBContext`, marshaller/unmarshaller, schema validation, and the provider's contract version.

### Learning Objectives

After this lesson, you will be able to:

1. Read `UnmarshalException` and distinguish XML, QName, JAXB binding, and schema validation errors.
2. Explain how QName consists of namespace URI and local name; understand that a prefix is not an element's identity.
3. Diagnose unknown root elements, classes missing from `JAXBContext`, and wrong package namespaces.
4. Distinguish `@XmlRootElement`, `@XmlElementDecl`, `JAXBElement<T>`, and `ObjectFactory`.
5. Fix `elementFormDefault`, `@XmlSchema`, and package-level namespace mappings.
6. Verify generated JAXB classes were produced from the right XSD/WSDL and toolchain.
7. Configure Spring-WS `Jaxb2Marshaller` consistently across client and server.
8. Write tests to reproduce and prevent namespace/context regressions.

## 2. Read the Exception Before Editing Code

### 2.1. Common Error Patterns

| Symptom | Likely Failing Layer | First Question |
| --- | --- | --- |
| unexpected element (uri, local) | JAXB root/child element mapping | Which XML QName arrived? Which QName did JAXB expect? |
| Expected elements are (none) | JAXB context/root registration | Does the context have a root element declaration? |
| class is not known to this context | JAXBContext | Was the class/package containing the type added to the context? |
| unable to marshal type as an element | Marshal root mapping | Does the object have `@XmlRootElement` or is it wrapped in `JAXBElement`? |
| class nor any superclass is known | JAXBContext | Are generated classes included in context path/packages/classes? |
| unexpected child element | Nested field mapping | Do child namespace, element order, type, and cardinality match XSD? |
| cvc-... schema validation error | XSD validator | Does the payload violate the loaded schema? |
| SAXParseException | XML parser | Is the XML malformed, or is there an encoding/parser configuration issue? |

Do not change namespaces immediately upon seeing the word `unexpected`. Read the full exception, nested causes, and failure point: during SOAP parsing, payload validation, JAXB unmarshalling, or the application mapper.

### 2.2. What Does `unexpected element` Tell You?

The message usually reports:

- `uri`: the namespace URI of the received element.
- `local`: the local name of the received element.
- `Expected elements`: root/element declarations JAXB can accept at that position.

Example:

```text
Received:
  {urn:example:orders:v2}GetOrderResponse

Expected:
  {urn:example:orders:v1}GetOrderResponse
```

Identical local names do not mean the same element. Different namespace URIs yield different QNames, so JAXB treats them as two different elements.

### 2.3. `Expected elements are (none)` Is Usually Not "XML Has No Namespace"

The `(none)` message can appear when the context has no valid element declaration at the root. A generated class may exist without `@XmlRootElement`; it is used via `JAXBElement<T>` from `ObjectFactory`.

Therefore, check all of these together:

1. Was the class compiled and loaded at runtime?
2. Does `JAXBContext` know about that class/type?
3. Does the context know the global root element QName?
4. Is the caller unmarshalling into `JAXBElement<T>`, a concrete class, or `Object`?

## 3. QName and Namespace: Root Cause Number One

### 3.1. QName Is Namespace URI + Local Name

XML:

```xml
<ord:GetOrderResponse
    xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderResponse>
```

The root QName is:

```text
{urn:example:orders:v1}GetOrderResponse
```

The prefix `ord` is only an alias within the document. These XML snippets have the exact same QName:

```xml
<a:GetOrderResponse xmlns:a="urn:example:orders:v1"/>

<GetOrderResponse xmlns="urn:example:orders:v1"/>

<x:GetOrderResponse xmlns:x="urn:example:orders:v1"/>
```

Do not change code simply because the XML prefix differs from an example. Compare the URI and local name.

### 3.2. Different Namespaces Mean Different Contracts

```xml
<ord:GetOrderResponse
    xmlns:ord="urn:example:orders:v2"/>
```

This element has QName `{urn:example:orders:v2}GetOrderResponse`, distinct from v1. If the generated model came from XSD v1, the unmarshaller will not automatically accept v2 even though the class name and local name match.

Do not manually rename packages/classes to "fix" a namespace. Determine whether the provider upgraded the contract, the client is using the wrong schema, or the endpoint routed to another service/version.

### 3.3. Default Namespaces Affect Unprefixed Elements

```xml
<GetOrderResponse
    xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderResponse>
```

The unprefixed root and child still belong to the default namespace. Conversely:

```xml
<GetOrderResponse>
    <orderId>ORD-100</orderId>
</GetOrderResponse>
```

Having no default namespace places both elements in the empty namespace. The XML remains well-formed, yet may fail to match a contract expecting qualified elements.

### 3.4. A Parent's Namespace Does Not Automatically Apply to All Attributes

In XML Namespaces, unprefixed attributes do not inherit an element's default namespace. For example:

```xml
<ord:Document
    xmlns:ord="urn:example:documents:v1"
    id="DOC-100"/>
```

The element is in namespace `urn:example:documents:v1`, while the `id` attribute has no namespace. This matters when XSD specifies `attributeFormDefault` or a namespaced attribute reference.

### 3.5. Inspecting QName Without Guessing Prefixes

A DOM/StAX helper can log the root QName:

```java
import javax.xml.namespace.QName;
import javax.xml.stream.XMLStreamReader;

public final class XmlNames {

    private XmlNames() {}

    public static QName currentName(XMLStreamReader reader) {
        return reader.hasName()
            ? reader.getName()
            : null;
    }
}
```

With a DOM `Element`, use `getNamespaceURI()` and `getLocalName()`. Avoid logging real XML bodies if they contain PII/tokens; log only the filtered QName, operation, and correlation ID.

## 4. JAXB Root Mapping: @XmlRootElement and JAXBElement

### 4.1. Classes with @XmlRootElement

A JAXB class can declare a root element directly:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "GetOrderResponse",
    namespace = "urn:example:orders:v1"
)
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"orderId"})
public class GetOrderResponse {

    private String orderId;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
}
```

With this model, JAXB can use the class directly as a root element when marshalling/unmarshalling, provided the class belongs to `JAXBContext`.

### 4.2. Classes Without @XmlRootElement

XJC often generates a type class and places a global element factory method in `ObjectFactory`. When a class lacks `@XmlRootElement`, wrap it with `JAXBElement<T>`:

```java
import jakarta.xml.bind.JAXBElement;

ObjectFactory factory = new ObjectFactory();
GetOrderResponse value = new GetOrderResponse();
value.setOrderId("ORD-100");

JAXBElement<GetOrderResponse> root =
    factory.createGetOrderResponse(value);

marshaller.marshal(root, result);
```

Actual method names depend on the schema and generated package; inspect the `ObjectFactory` generated by XJC. Do not invent arbitrary QNames when XSD already defines a global element.

### 4.3. @XmlElementDecl Describes a Global Element

A generated `ObjectFactory` typically has a method like:

```java
@XmlElementDecl(
    namespace = "urn:example:orders:v1",
    name = "GetOrderResponse"
)
public JAXBElement<GetOrderResponse> createGetOrderResponse(
        GetOrderResponse value) {
    return new JAXBElement<>(
        _GetOrderResponse_QNAME,
        GetOrderResponse.class,
        null,
        value
    );
}
```

This is an illustrative pattern. `@XmlElementDecl` registers the global element mapping and the factory creates `JAXBElement`. If code only adds `GetOrderResponse.class` to the context without a corresponding root declaration, unmarshalling the root can still fail.

### 4.4. Unmarshalling into JAXBElement

When the root model is described by an element declaration:

```java
JAXBElement<GetOrderResponse> root =
    unmarshaller.unmarshal(
        source,
        GetOrderResponse.class
    );

GetOrderResponse response = root.getValue();
QName actualRootName = root.getName();
```

This typed overload returns `JAXBElement<T>` and lets you inspect the actual root QName. It does not bypass namespace validation; the XML root must still match the declaration/model and schema configuration.

### 4.5. Do Not Use @XmlRootElement to Mask Contract Errors

Manually adding annotations to generated classes may make local tests pass, but causes drift from the XSD and will be overwritten on the next code generation run. If the global element truly belongs in the XSD, fix the schema/binding and regenerate; if using a rootless type is intended, use `ObjectFactory`/`JAXBElement` properly.

## 5. JAXBContext Missing Classes or Packages

### 5.1. JAXBContext Is the Set of Known Models

`JAXBContext` does not automatically scan every class on the classpath. It is created from:

- An explicit list of classes.
- A package context path with `ObjectFactory` or `jaxb.index`.
- A discovery mechanism supported by the provider.

If the response type or a referenced type is not in the context, JAXB can report an unknown class/type.

### 5.2. Creating Context from Specific Classes

```java
JAXBContext context = JAXBContext.newInstance(
    GetOrderRequest.class,
    GetOrderResponse.class,
    OrderLine.class
);
```

Advantage: it is explicit which classes are registered. Disadvantage: it is easy to forget new types when the schema adds elements/references. `ObjectFactory` helps register global elements/types in a package.

### 5.3. Creating Context by Package

```java
JAXBContext context = JAXBContext.newInstance(
    "com.example.orders.v1"
);
```

The context path must point to a package with proper JAXB metadata discovery. For generated JAXB packages, `ObjectFactory` is normally generated by XJC; `jaxb.index` can be used in certain setups. Inspect the actual generated package rather than assuming the package name from a source folder.

### 5.4. Spring Jaxb2Marshaller

Spring `Jaxb2Marshaller` can configure its context using packages or classes. Example by package:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.orders.v1");
marshaller.afterPropertiesSet();
```

Or using a class list:

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setClassesToBeBound(
    GetOrderRequest.class,
    GetOrderResponse.class,
    ObjectFactory.class
);
marshaller.afterPropertiesSet();
```

The examples show two ways to specify models. Typically choose one consistent strategy; avoid copying `contextPath`, `packagesToScan`, and `classesToBeBound` into every marshaller. Including `ObjectFactory` in `classesToBeBound` is helpful when element declarations live in the factory.

### 5.5. Multiple JAXBContexts for Multiple Contract Versions

If a service supports `orders.v1` and `orders.v2`, do not carelessly mix generated packages. Use separate contexts:

```java
Jaxb2Marshaller v1 = new Jaxb2Marshaller();
v1.setContextPath("com.example.orders.v1");

Jaxb2Marshaller v2 = new Jaxb2Marshaller();
v2.setContextPath("com.example.orders.v2");
```

Route operations/endpoints to the right marshaller by contract version. QNames with the same local name but different namespaces must be treated as distinct contracts.

### 5.6. ClassLoaders and Duplicate Generated Classes

In Spring Boot apps, plugin containers, application servers, or test runtimes, classes may be loaded from different classloaders. Situations include:

- Two modules contain generated classes with the same FQCN but different versions.
- An older dependency pulls in an outdated XSD-generated artifact.
- `JAXBContext` is created before a classloader/plugin module is ready.
- Package scanning misses classes because packages were relocated/shaded.

When in doubt, log the class name and code source location (never sensitive data), and inspect the dependency tree/build artifacts and classloader identity.

## 6. XSD Element Qualification and Generated Namespaces

### 6.1. `elementFormDefault` Determines Local Element Namespaces

XSD:

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">
    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

With `elementFormDefault="qualified"`, the local element `orderId` also belongs to the target namespace. If the schema uses `unqualified`, local elements belong to the empty namespace even though the global root belongs to `targetNamespace`. Read the XSD before adding/removing namespaces on child elements.

### 6.2. `@XmlSchema` in `package-info.java`

XJC usually generates a package-level annotation:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.orders.v1;
```

This annotation defines the default namespace for mappings in the package. XML from a v2 namespace will not automatically be treated as the v1 model.

### 6.3. A Type's Namespace Differs from an Element's Namespace

An XSD can import types from another namespace. Do not infer a child's namespace solely from its parent's namespace; inspect XSD `import`/`include` directives and each element/type's QName.

### 6.4. Schema Catalogs and `import`/`include`

Generated classes or runtime validation can drift if XSD `import`/`include` resolves to an older file, local schemas differ from remote schemas, or an XML catalog maps namespaces incorrectly. Pin schema artifacts/checksums, use explicit catalog/resource resolvers, and test schemas packaged inside the application artifact.

## 7. Generated JAXB Models Drifting from Contract

### 7.1. Common Causes

1. Code was not regenerated after the XSD changed.
2. Generated sources were committed, yet the build did not update them.
3. A dependency containing an older generated artifact wins on the classpath.
4. Two WSDLs share local operation names while having different `targetNamespace` values.
5. An XJC episode/binding file or catalog points to the wrong schema.
6. The runtime classloader loads classes from an unexpected JAR.

### 7.2. Checklist Comparing Contract and Generated Model

| Component | What to Verify |
| --- | --- |
| WSDL service/port/binding | Endpoint, SOAP version, operations, and imported schemas |
| XSD global element | Request/response root QNames |
| XSD complexType/simpleType | Field names, QNames, occurrences, and facets |
| package-info.java | Namespace and `elementFormDefault` |
| ObjectFactory.java | QName constants and `@XmlElementDecl` |
| Generated classes | Annotations, field types, presence of `@XmlRootElement` |
| JAXB plugin/toolchain | XJC/JAXB version and binding files |
| Runtime dependencies | Aligned JAXB API/runtime versions |
| Resource resolution | Actual XSD/WSDL loaded at runtime |

### 7.3. Controlled Regeneration

1. Lock WSDL/XSD versions and checksums.
2. Review schema diffs before code generation.
3. Run XJC/codegen with a pinned toolchain.
4. Review `package-info.java`, `ObjectFactory.java`, annotations, and package changes.
5. Compile consumers/producers using the updated model.
6. Run contract fixtures for both old and new versions.
7. Remove old generated dependencies only after confirming callers have migrated.

Do not edit generated code directly if you can fix the XSD or external binding customization. Place custom behavior in adapters/extension points and maintain regeneration tests.

### 7.4. Never Mix `javax` and `jakarta` JAXB

JAXB 2.x uses `javax.xml.bind`; Jakarta XML Binding 3.x/4.x uses `jakarta.xml.bind`. If generated classes use a different API from the runtime, you may encounter `ClassNotFoundException`, `NoSuchMethodError`, ignored annotations, or context creation failures. Keep API/runtime/codegen on the same generation; migrate synchronously and regenerate models.

## 8. Diagnostics in Spring-WS Client/Server

### 8.1. Distinguish Payload Mapping from Schema Validation

A typical pipeline:

```text
HTTP request/response
      |
      v
SOAP message factory parses Envelope
      |
      v
SOAP header/security/interceptors
      |
      v
Endpoint mapping / operation selection
      |
      v
Payload validation (if configured)
      |
      v
JAXB marshaller/unmarshaller
      |
      v
Endpoint method / client application
```

The exact order and layers depend on client/server configuration. A schema validator can reject a payload before JAXB runs. If you only look at the final exception, you might mistake an XSD validation failure for a JAXB mapping error.

### 8.2. Checking `Jaxb2Marshaller` Context on the Client

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.v1");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri(
            "https://partner.example.org/services/orders"
        );
        return template;
    }
}
```

The context path must point to the generated package for the right version. If the context lacks root element declarations, verify the package contains `ObjectFactory`/`jaxb.index` or configure `classesToBeBound` with the factory.

### 8.3. Server Endpoint Parameter Types Must Match the Generated Model

```java
@Endpoint
public class OrdersEndpoint {

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest"
    )
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return new GetOrderResponse();
    }
}
```

`@PayloadRoot` routes based on the payload root QName. It does not fix namespaces for JAXB and does not replace schema validation. If a payload root belongs to v2 while the endpoint mapping declares v1, the endpoint may not be selected or may dispatch unexpectedly.

### 8.4. Verify Operation and Marshaller Share the Same Version

A common mistake is endpoint mapping selecting a v1 operation while the marshaller uses a v2 JAXB package (or vice versa). Verify the triad:

- Request/response QName.
- Endpoint mapping/WSDL operation.
- JAXBContext/package version.

All three must belong to the same contract boundary, or have explicit adapter conversions between versions.

### 8.5. Do Not Disable Schema Validation to Fix JAXB Errors

If a payload fails XSD validation, disabling the validator can let malformed/contract-incompatible XML penetrate deeper into the application. If the validator passes yet JAXB still fails, inspect model binding/root context. Isolate the failing layer before changing configuration.

### 8.6. Controlled Logging

In a diagnostic environment, you can log:

```text
operation=GetOrder
expectedRoot={urn:example:orders:v1}GetOrderResponse
receivedRoot={urn:example:orders:v2}GetOrderResponse
jaxbContextPackage=com.example.orders.v1
schemaVersion=orders-v1
providerContract=orders-v2
correlationId=req-100
failureLayer=JAXB_UNMARSHAL
```

Do not log the full SOAP Body if it contains personal data, account details, tokens, certificates, or binary data. Use masked fixtures in controlled test environments.

## 9. Writing Tests to Reproduce JAXB Errors

### 9.1. Test Correct Root QName

```java
@Test
void unmarshalsResponseWithExpectedNamespace() throws Exception {
    String xml = """
        <ord:GetOrderResponse
            xmlns:ord="urn:example:orders:v1">
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderResponse>
        """;

    JAXBContext context = JAXBContext.newInstance(
        GetOrderResponse.class
    );
    Unmarshaller unmarshaller = context.createUnmarshaller();

    GetOrderResponse result = (GetOrderResponse)
        unmarshaller.unmarshal(new StringReader(xml));

    assertEquals("ORD-100", result.getOrderId());
}
```

This example assumes the class carries `@XmlRootElement` with the right namespace. If the generated type is only declared via `ObjectFactory`, use typed unmarshal or `JAXBElement` rather than casting `Object` directly.

### 9.2. Test That Wrong Namespace Must Fail

```java
@Test
void rejectsResponseFromDifferentContractNamespace() {
    String xml = """
        <ord:GetOrderResponse
            xmlns:ord="urn:example:orders:v2">
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderResponse>
        """;

    assertThrows(JAXBException.class, () -> {
        JAXBContext context = JAXBContext.newInstance(
            GetOrderResponse.class
        );
        context.createUnmarshaller().unmarshal(
            new StringReader(xml)
        );
    });
}
```

This test assumes the JAXB model uses strict v1 root mapping. If the context has wildcard/lax mapping or a permissive event handler, verify the expected behavior of your specific model.

### 9.3. Test Root Element Declaration via `JAXBElement`

```java
@Test
void unmarshalsGlobalElementThroughObjectFactoryContext()
        throws Exception {
    JAXBContext context = JAXBContext.newInstance(
        ObjectFactory.class
    );

    JAXBElement<GetOrderResponse> root =
        context.createUnmarshaller().unmarshal(
            new StreamSource(new StringReader(xml)),
            GetOrderResponse.class
        );

    assertEquals(
        new QName("urn:example:orders:v1", "GetOrderResponse"),
        root.getName()
    );
    assertEquals("ORD-100", root.getValue().getOrderId());
}
```

The XML fixture must contain the exact root QName declared by `ObjectFactory`. The test verifies both that the context knows the factory/global element and returns the actual root QName.

### 9.4. Test Spring `Jaxb2Marshaller` Context Initialization

Initialize the marshaller in a test and invoke `afterPropertiesSet`. This catches context path, package, or JAXB provider issues before the integration suite runs. Then marshal/unmarshal pinned contract fixtures.

### 9.5. Contract Fixture Regression

```text
src/test/resources/contracts/orders/
  v1/
    get-order-response.xml
    orders.xsd
  v2/
    get-order-response.xml
    orders.xsd
```

Include fixture version/checksum/source in test metadata. Do not automatically download the latest WSDL/XSD from the provider on every build, as generated models could drift without review.

### 9.6. Tests Separating Validator from Unmarshaller

Write separate tests for:

1. XML well-formedness/parser.
2. XSD validation against the pinned schema version.
3. JAXB root/context unmarshalling without the validator enabled.
4. Spring-WS end-to-end with production-like configuration.

Whichever test fails first identifies the responsible layer. Avoid bundling everything into a single integration test that yields only a deeply wrapped exception.

## 10. Quick Diagnostic Table

| Symptom | Likely Cause | Verification Action |
| --- | --- | --- |
| Received URI is v2, expected v1 | Provider/client contract version mismatch | Check endpoint WSDL/XSD and provider release |
| Received URI is empty | XML element lacks namespace or missing default namespace | Inspect `xmlns` on root/child, check `elementFormDefault` |
| Different prefix, same URI | Different prefix alias | Do not change; compare QName |
| Root QName correct but Expected elements none | Root declaration unregistered or wrong context | Check `@XmlRootElement`, `ObjectFactory`, `jaxb.index`, and context path |
| Class exists yet not known to context | Class omitted from `JAXBContext` | Check `newInstance` classes/packages and classloader |
| Marshal fails with unable to marshal type as element | Object lacks root mapping | Use `ObjectFactory`/`JAXBElement` or model with global root |
| Child element unexpected | Local element qualification/order/cardinality mismatch | Check XSD sequence, choice, `minOccurs`, and `elementFormDefault` |
| Root passes yet fields are null | Field annotation/namespace/access strategy mismatch | Check `@XmlElement`, `@XmlAccessorType`, `propOrder`, and child QName |
| One operation fails, another passes | Wrong package/context version for one operation | Check operation mapping and corresponding marshaller |
| Tests pass, production fails | Runtime schema/classpath differs from tests | Inspect packaged resources, dependencies/classloaders, config profiles |
| Errors appear after regeneration | Generated model changed namespace/root API | Review `package-info`, `ObjectFactory`, generated diff |
| Context startup failure after upgrade | `javax`/`jakarta` API or runtime generation mismatch | Check dependency convergence, generated annotation packages |
| Schema validation reports `cvc-*` before JAXB | Payload violates XSD | Run validator standalone, check line/column and schema version |
| `SAXParseException` | Malformed XML/encoding/parser issue | Masked raw fixture, encoding declaration, parser cause |
| Wrong operation selected | `@PayloadRoot` QName does not match payload root | Check namespace + `localPart` and endpoint mapping |
| SOAP Body right yet response JAXB fails | Client unmarshaller uses different contract/version | Check response root QName and client context |
| Class loaded from old JAR | Dependency conflict/shading/application classloader | Check class code source location, dependency tree, classloader |
| One child has namespace, another does not | Different `elementFormDefault` or local form | Check XSD declarations and package-level `XmlSchema` |
| Attribute fails namespace match | Unprefixed attribute does not inherit default namespace | Check `attributeFormDefault`, `ref`/`name`, and QName |
| Cannot resolve XSD `import`/`include` | Wrong catalog/resource path or schema version | Check resource URLs, checksums, resolver mappings |

### 10.1. Layer-by-Layer Investigation Order

```text
1. Did the SOAP Envelope parse successfully?
   -> check SOAP version, XML parser, and transport.

2. Did endpoint mapping select the right operation?
   -> check payload root QName.

3. Did the schema validator run and pass?
   -> check schema URL/version and cvc errors.

4. What is the actual XML root QName?
   -> log filtered namespace URI + local name.

5. Does JAXBContext know the type and global element declaration?
   -> check classes, context path, ObjectFactory.

6. Do generated mappings share the schema's namespace?
   -> check package-info, annotations, XJC output.

7. Where is runtime loading models/schemas from?
   -> check class code sources and packaged resources.

8. Did the business layer receive the right complete object?
   -> check field mappings; never alter XML outside the contract.
```

## 11. Safe Fixing Rules

### 11.1. Fix the Source of Truth

If the XML provider genuinely changed the contract, update the XSD/WSDL artifacts and regenerate the model. If the XML simply violates the agreed contract, ask the provider to fix the payload or route to the right versioned endpoint.

### 11.2. Do Not Strip Namespaces "So JAXB Accepts It"

Stripping default namespaces/prefixes turns QNames into the empty namespace, creating payloads outside the contract. Do not use XSLT to rewrite namespaces in production unless there is a clearly contract-versioned adapter with thorough tests.

### 11.3. Do Not Enable Lax/Skip Validation as a Default Fix

Wildcard/lax processing can help extensibility when explicitly designed into the XSD/JAXB model. It is not a remedy for wrong namespaces, outdated schema versions, or missing context. Separate unknown extensions from required business payloads.

### 11.4. Do Not Manually Edit Generated Classes

Changing namespace constants, adding `@XmlRootElement`, or editing `@XmlElement` inside generated sources will be overwritten during codegen. Update XSD/binding customizations or write adapters/mappings outside the generated package.

### 11.5. Separate Contract Versions

If v1 and v2 coexist, use separate packages/contexts or boundary adapter conversions. Never select a marshaller based solely on local element names, as identical names do not prove identical contracts.

### 11.6. Avoid Catch-All Handlers Returning Empty Objects

Never catch `JAXBException` and return a default/null DTO "to keep the flow going." That can turn contract failures into corrupted business data. Classify the error, produce an appropriate Fault/application error, and block side effects.

## 12. Practice Exercises with Answers

### Exercise 1. Different Prefix, Same Namespace

The provider sends prefix `ns2` instead of `ord`, while the URI remains `urn:example:orders:v1`.

**Answer:** The QName is identical. JAXB should not fail merely because the prefix changed.

### Exercise 2. Same Local Name, Different Namespace

The provider returns `GetOrderResponse` in namespace v2, while the client context is v1.

**Answer:** These are different QNames and likely a contract version mismatch. Verify WSDL/XSD/endpoint version, then choose to upgrade the consumer or introduce a versioned adapter.

### Exercise 3. Expected Elements Are None

The generated class `GetOrderResponse` exists but has no `@XmlRootElement`.

**Answer:** Check `ObjectFactory`/`@XmlElementDecl`; use typed unmarshalling or `JAXBElement` rather than assuming the class itself is a global root.

### Exercise 4. Class Not Known to This Context

Type `OrderLine` was generated, yet the context only includes `GetOrderResponse`.

**Answer:** Register the type via the class list or appropriate package context path; inspect `ObjectFactory` and model dependencies.

### Exercise 5. Root Passes, Child Unexpected

The root QName is correct, yet the `orderId` child has no namespace while XSD local elements are qualified.

**Answer:** Check `elementFormDefault` and the XML default namespace/prefix on children. Fix according to the XSD rather than changing only the root.

### Exercise 6. Missing Default Namespace

The response omits `xmlns` on root and child while remaining well-formed.

**Answer:** The QName moves to the empty namespace. Well-formed XML does not imply XSD/JAXB compatibility.

### Exercise 7. `id` Attribute Has No Namespace

The element has a namespace, yet the `id` attribute is unprefixed.

**Answer:** This is normal XML Namespaces behavior; unprefixed attributes do not inherit the default namespace. Check `attributeFormDefault`/`ref`.

### Exercise 8. `@PayloadRoot` Matches Yet JAXB Fails

The endpoint routes properly by payload root, yet the unmarshaller reports an unexpected element.

**Answer:** `@PayloadRoot` only selects the endpoint; JAXB mapping/context is a separate step. Check the generated model/context and child/root annotations.

### Exercise 9. XSD Validation Fails Before JAXB

The log shows `cvc-complex-type.2.4.a`.

**Answer:** This is a schema validation failure; verify the schema version and check expected child/order/occurrence. Do not misclassify this as a JAXB root mapping failure.

### Exercise 10. Validator Passes Yet JAXB Fails

The payload passes XSD validation, yet the context does not recognize the root.

**Answer:** The validator and JAXB context are separate mechanisms. Check `@XmlRootElement`, `ObjectFactory`, and context path/classes.

### Exercise 11. Only One Endpoint Fails After Codegen

Operations use two packages v1/v2 with identical local names.

**Answer:** Inspect endpoint mappings, QNames, and marshaller selection; keep separate contexts for each contract version.

### Exercise 12. Source XSD Is Right Yet Runtime Uses Old Namespace

**Answer:** An old generated artifact/dependency/resource may be loaded. Verify class code source, schema resource URL/checksum, and the dependency tree.

### Exercise 13. `ObjectFactory` Missing from Context

The type class was added, yet the global element declaration is unknown.

**Answer:** Add `ObjectFactory` or use the appropriate package context path. With typed unmarshalling, verify the root QName.

### Exercise 14. Should `@XmlRootElement` Be Added to Generated Classes?

**Answer:** Never edit generated code manually as a default fix. Fix the XSD/binding and regenerate, or use `JAXBElement` per the global declaration.

### Exercise 15. Why Not Change the XML Prefix to Fix the Error?

**Answer:** Prefix is not QName identity. Changing only the prefix while keeping the URI does not change the contract; changing the URI changes the QName.

### Exercise 16. Running JAXB 2.x Models with Jakarta JAXB 4.x?

**Answer:** Do not treat them as directly compatible. API/annotation namespaces differ. Migrate codegen, generated sources, and runtime dependencies together.

### Exercise 17. Should `PayloadValidatingInterceptor` Be Disabled?

**Answer:** Never just to work around a JAXB error. First determine whether the validator is the failing layer; keep schema validation enabled unless a reviewed contract/policy change requires otherwise.

### Exercise 18. Context Path Points to Wrong Package

**Answer:** Check the generated package, `ObjectFactory`/`jaxb.index`, classpath, and context creation at startup. Use a test calling `afterPropertiesSet`.

### Exercise 19. Two XSDs Share a Namespace Yet Differ in Version

**Answer:** Namespace alone is insufficient to version a schema artifact. Pin checksums/versions and avoid having two resources with the same `targetNamespace` but different structures without a rollout plan.

### Exercise 20. How to Prevent Recurrence?

**Answer:** Pin provider fixtures, test QName/XSD/JAXB at each layer separately, pin schema/generated toolchains, verify resource/class origins, and run end-to-end contract tests in CI.

## 13. Observability When JAXB Fails

### 13.1. Structured Diagnostic Event

A useful diagnostic event may include:

```text
event=SOAP_JAXB_UNMARSHAL_FAILED
operation=GetOrder
direction=CLIENT_RESPONSE
expectedQName={urn:example:orders:v1}GetOrderResponse
receivedQName={urn:example:orders:v2}GetOrderResponse
jaxbContext=com.example.orders.v1
schemaArtifact=orders-v1
schemaChecksum=...
providerVersion=...
failureLayer=JAXB_ROOT_MAPPING
exceptionType=UnmarshalException
correlationId=req-100
```

Record only filtered metadata. Never log full SOAP payloads, usernames/passwords, WS-Security tokens, certificate private material, PII, or binary data.

### 13.2. Low-Cardinality Metrics

You can track:

```text
soap_jaxb_failures_total{operation,failure_layer}
soap_schema_validation_failures_total{operation}
soap_contract_version_mismatch_total{operation}
soap_unmarshal_duration_seconds{operation}
soap_client_faults_total{operation,fault_category}
```

Do not use arbitrary raw QNames, exception messages, document IDs, or externally supplied namespaces as metric labels; cardinality can grow unbounded.

### 13.3. Alerts and Dashboards

Monitor:

- Spikes in JAXB unmarshal failure rates after a provider release.
- Schema validation failures by operation.
- Count of v1/v2 QName namespace mismatches.
- Client/server SOAP Fault categories.
- JAXB context startup failures after deployment.
- Running generated artifact/schema checksums.
- Failures isolated to a single partner or endpoint.

Alerts should include deployment/provider versions and correlation IDs for rapid investigation; never put sensitive payloads into alerts.

## 14. Production Acceptance Checklist

| Group | Verification Question |
| --- | --- |
| XML | Is the payload well-formed with the right encoding? |
| QName | Do root/child namespace URI + local name match the contract? |
| Prefix | Are tests independent of prefix aliases? |
| Default namespace | Are root/child qualified/unqualified per XSD? |
| Attributes | Are `attributeFormDefault` and unprefixed attributes handled properly? |
| XSD | Are target namespace, imports/includes, sequence, choice, and occurrences on the right version? |
| Root mapping | Does the class have `@XmlRootElement`, or is `JAXBElement`/`ObjectFactory` needed? |
| JAXBContext | Does the context contain all required types and global element declarations? |
| Package | Are `package-info.java`/`@XmlSchema` and `ObjectFactory` generated properly? |
| Code generation | Are XJC/JAXB plugin, binding files, and schema inputs pinned? |
| Dependencies | Are JAXB API/runtime and generated annotations on the same `javax` or `jakarta` generation? |
| Runtime classpath | Which artifact/resource are classes/schemas loading from? |
| Client | Does `Jaxb2Marshaller` context version match the response contract? |
| Server | Does `@PayloadRoot` namespace/localPart match the payload root? |
| Validation | Are XSD validator failures distinguished from JAXB unmarshalling failures? |
| Fixtures | Are v1/v2 response fixtures pinned and reviewed? |
| Regression | Do tests cover valid/invalid namespaces, root mappings, context, and child qualification? |
| Diagnostics | Are QName, operation, context/schema version, and correlation ID logged? |
| Privacy | Are SOAP bodies, credentials, tokens, and PII excluded from logs? |
| Rollout | Were provider/client contract versions rolled out synchronously or bridged by an explicit adapter? |

### 14.1. Minimum Release Gate

```text
Before release:
  [ ] schema and WSDL artifact pinned
  [ ] generated sources diff reviewed
  [ ] JAXBContext created successfully at startup
  [ ] root QName positive and negative tests pass
  [ ] ObjectFactory/JAXBElement tests pass where required
  [ ] child namespace/elementFormDefault fixtures pass
  [ ] validator and unmarshaller tested separately
  [ ] Spring-WS client/server contract tests pass
  [ ] v1/v2 consumer-provider matrix reviewed
  [ ] logs contain correlation metadata and no raw secrets
```

## 15. Summary

JAXB errors are not merely XML reading errors. They typically sit at the boundary between contract, QName, generated models, and runtime context:

- Well-formed XML does not guarantee XSD/JAXB QName compatibility.
- QName is namespace URI + local name; a prefix is only an alias.
- Unknown root elements usually relate to `@XmlRootElement` or global element declarations in `ObjectFactory`/`@XmlElementDecl`.
- A class existing on disk does not mean `JAXBContext` knows the class/type/root element.
- `elementFormDefault`, `@XmlSchema`, and field annotations control namespace qualification of child elements.
- Spring-WS endpoint mapping by QName differs from XSD validation and JAXB unmarshalling; test each layer independently.
- Generated sources, schema imports/resources, context paths, and the classpath must share the same contract version.
- `javax` JAXB and `jakarta` JAXB are two distinct API generations; never mix incompatible generated models and runtimes.
- Fix the source of truth: XSD/WSDL/bindings, regenerate models, or route to the right versioned context; never patch generated code or disable validation arbitrarily.
- Observability needs filtered QName/version/correlation IDs, not raw SOAP bodies.

### Diagnostic Model

```text
SOAP Body XML
     |
     v
Parse XML / identify QName
     |
     v
Endpoint operation mapping
     |
     v
XSD validation?
  | fail -> schema/namespace/element-order issue
  v pass
     |
     v
JAXBContext knows Java type?
  | no -> class/package/context issue
  v yes
     |
     v
JAXB knows root element QName?
  | no -> @XmlRootElement / ObjectFactory / JAXBElement
  v yes
     |
     v
Child elements match namespace/form/order?
  | no -> XSD/generated annotation drift
  v yes
     |
     v
Business mapping and validation
```

**Practical rule:** never guess namespaces from prefixes or class names. Place the received XML QName, XSD QName, generated annotations, and active `JAXBContext` side by side; find the first mismatched layer and fix the right source of truth.

### References

- [Jakarta XML Binding 4.0 Specification](https://jakarta.ee/specifications/xml-binding/4.0/).
- [Jakarta XML Binding API — JAXBContext](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/jaxbcontext).
- [Jakarta XML Binding API — XmlRootElement](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/annotation/xmlrootelement).
- [Jakarta XML Binding API — JAXBElement](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/jaxbelement).
- [Eclipse JAXB RI — JAXB/XJC](https://eclipse-ee4j.github.io/jaxb-ri/).
- [Spring Framework — Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [W3C — XML Namespaces](https://www.w3.org/TR/xml-names/).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/).
