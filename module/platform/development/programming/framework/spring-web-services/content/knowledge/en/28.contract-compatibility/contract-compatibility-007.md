# Transforming with XSLT and Defining Bidirectional Transformation Limits

When a SOAP service releases a new contract version, legacy partners cannot immediately swap out their clients, JAXB models, and WSDLs. An **XML transformation layer** lets the server accept old payloads, convert them to the new internal structure, and transform new responses back into a shape old clients understand. In Spring Web Services (Spring-WS), `PayloadTransformingInterceptor` uses separate XSLT stylesheets for requests and responses to support multiple message versions.

However, **being able to transform in both directions does not mean the transformation is invertible**. If the new schema has required fields that the old schema cannot represent, or the old schema contains information with no place in the new schema, one direction must inject defaults, drop data, or store sidecar metadata. Once information is lost, the reverse stylesheet cannot automatically reconstruct the exact original values.

This lesson belongs to the **Contract Compatibility** chapter of the **SPRING_WEB_SERVICES** module: contract-first SOAP development with XSD/WSDL, JAXB/OXM, endpoints and SOAP clients, along with SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise compatibility testing. The focus is designing controlled **XSLT transformations**, integrating them into the request/response pipeline, and clearly defining **the data domain over which bidirectional transformation preserves information**.

## 1. Why Contract Transformation Is Needed

The first version of the Orders service uses namespace `urn:example:orders:v1`:

~~~xml
<v1:CreateOrderRequest xmlns:v1="urn:example:orders:v1">
    <v1:customerId>C-42</v1:customerId>
    <v1:amount>125.00</v1:amount>
</v1:CreateOrderRequest>
~~~

The new version uses namespace `urn:example:orders:v2`, splits monetary value and currency, and adds order creation channel:

~~~xml
<v2:CreateOrderRequest xmlns:v2="urn:example:orders:v2">
    <v2:customer>
        <v2:id>C-42</v2:id>
    </v2:customer>
    <v2:total>
        <v2:value>125.00</v2:value>
        <v2:currency>VND</v2:currency>
    </v2:total>
    <v2:channel>LEGACY_API</v2:channel>
</v2:CreateOrderRequest>
~~~

Compatibility flow:

~~~text
V1 request  --request XSLT-->   V2 request
V2 response --response XSLT--> V1 response
~~~

Spring-WS provides `PayloadTransformingInterceptor` to support **multiple versions of the same web service**: configure `requestXslt` to convert old requests to the new shape and `responseXslt` to convert new responses back to the old shape. [Spring-WS Reference 4.1.4 — Using PayloadTransformingInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)

### 1.1. Layers That Should Not Be Mixed

| Layer | Responsibility | Example |
| --- | --- | --- |
| **WSDL/XSD contract** | Publishes messages, operations, namespaces, types, bindings | Request V1 |
| **XSLT compatibility mapping** | Converts XML structure between two contracts | `customerId` → `customer/id` |
| **JAXB/OXM** | Maps the active XML into Java objects | V2 XML → V2 DTO |
| **Domain/application** | Business rules and authorization | Customer checks, order creation |
| **Transport/security** | SOAP version, HTTP/JMS, TLS, WS-Security | Signatures, Faults, timeouts |

XSLT does not upgrade WSDLs on its own, replace schema validation, or enforce business rules. It transforms **XML payloads** per stylesheet; contract/version selection and mapping ownership must still be designed separately.

## 2. Mathematical Model: Bidirectional Does Not Mean Inverse

Let $A$ be the set of payloads valid under schema V1, $B$ be the set of payloads valid under schema V2, $F: A \to B$ be the stylesheet converting V1 to V2, and $G: B \to A$ be the stylesheet converting V2 to V1.

Having two stylesheets only proves **two directional transformations exist**. It does not prove:

\[
G(F(x)) = x \quad \forall x \in A
\]

or:

\[
F(G(y)) = y \quad \forall y \in B
\]

For $G$ to recover every $x$ exactly, $F$ must **not collapse two distinct inputs into the same output** (it must be injective on the preserved domain), or it must carry extra metadata to tell them apart.

### 2.1. Example of Information Loss

V1 has `amount` without `currency`:

~~~xml
<v1:amount>125.00</v1:amount>
~~~

V2 requires `currency`. If $F$ assigns `VND`:

~~~xml
<v2:total>
    <v2:value>125.00</v2:value>
    <v2:currency>VND</v2:currency>
</v2:total>
~~~

When $G$ drops `currency` to return to V1, it cannot tell whether `VND` was **inferred** or explicitly sent by a V2 client. If V1 cannot represent currency, both cases collapse to the same `amount`.

The reverse also happens: V1 has `legacyCustomerCode`, which V2 drops. Two V1 payloads differing only by that legacy code become identical V2 payloads. $G$ cannot recover the original code.

**Mathematical conclusion:** when $F$ is not injective, no $G$ can exist that recovers every input exactly. No cleverer reverse XSLT can overcome this limit.

### 2.2. Three Levels of Round-Trip

| Level | Requirement | Example |
| --- | --- | --- |
| **Structural round-trip** | XML stays schema-valid after converting back | $G(F(x))$ validates against XSD V1 |
| **Semantic round-trip** | Business meaning is preserved | Total, currency, customer, status unchanged |
| **Lexical/byte round-trip** | Identical XML/byte string | Preserves whitespace, prefixes, quotes, serialization |

XSLT usually targets **semantic/structural mapping**, not byte-for-byte identity. Equivalent XML Infosets do not guarantee identical serializations for prefixes, whitespace, or attribute order.

Claim reversibility only over a **well-defined subset**, stating explicit invariants. For example: a V2 payload is reversible to V1 only when `currency` is `VND`, `channel` is the default value, and no extension fields are present.

## 3. Designing the V1/V2 Contracts

### 3.1. V1 Request/Response (XSD Excerpt)

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">
  <xs:element name="CreateOrderRequest">
    <xs:complexType><xs:sequence>
      <xs:element name="customerId" type="xs:string"/>
      <xs:element name="amount" type="xs:decimal"/>
    </xs:sequence></xs:complexType>
  </xs:element>
  <xs:element name="CreateOrderResponse">
    <xs:complexType><xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="accepted" type="xs:boolean"/>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>
~~~

### 3.2. V2 Request/Response (XSD Excerpt)

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v2"
           elementFormDefault="qualified">
  <xs:element name="CreateOrderRequest">
    <xs:complexType><xs:sequence>
      <xs:element name="customer">
        <xs:complexType><xs:sequence>
          <xs:element name="id" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="total">
        <xs:complexType><xs:sequence>
          <xs:element name="value" type="xs:decimal"/>
          <xs:element name="currency" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="channel" type="xs:string"/>
    </xs:sequence></xs:complexType>
  </xs:element>
  <xs:element name="CreateOrderResponse">
    <xs:complexType><xs:sequence>
      <xs:element name="order">
        <xs:complexType><xs:sequence>
          <xs:element name="id" type="xs:string"/>
          <xs:element name="status" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>
~~~

This is an abbreviated example schema. Real implementations should define patterns/lengths for IDs, currency codes, decimal scale, and status enumerations, then generate JAXB classes from those exact schemas.

### 3.3. Mapping Table

| V1 | V2 | Rule |
| --- | --- | --- |
| `customerId` | `customer/id` | Copy after validation |
| `amount` | `total/value` | Decimal transfer; never use float |
| No currency | `total/currency` | Default `VND` per legacy agreement, or reject |
| No channel | `channel` | Default `LEGACY_API` per policy |
| `orderId` | `order/id` | Copy identifier |
| `accepted` | `order/status` | Map boolean ↔ enum only over a defined subset |

Every default is an **owned business decision**, not merely an XSLT detail. Document clearly why legacy clients receive a given currency, channel, or status.

## 4. Request XSLT: Converting V1 to V2

Example using XSLT 1.0 syntax to match default Java JAXP `TransformerFactory` implementations:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:v1="urn:example:orders:v1"
    xmlns:v2="urn:example:orders:v2"
    exclude-result-prefixes="v1">
  <xsl:output method="xml" encoding="UTF-8"
              omit-xml-declaration="yes"/>
  <xsl:template match="/">
    <v2:CreateOrderRequest>
      <v2:customer>
        <v2:id>
          <xsl:value-of select="/v1:CreateOrderRequest/v1:customerId"/>
        </v2:id>
      </v2:customer>
      <v2:total>
        <v2:value>
          <xsl:value-of select="/v1:CreateOrderRequest/v1:amount"/>
        </v2:value>
        <v2:currency>VND</v2:currency>
      </v2:total>
      <v2:channel>LEGACY_API</v2:channel>
    </v2:CreateOrderRequest>
  </xsl:template>
</xsl:stylesheet>
~~~

Key points:

- Prefixes in source XML and stylesheets must map to the right namespace URIs. **Prefixes are not identity**; `old` and `v1` can share the same namespace.
- XPath selects by **QName**, not by the wire prefix string.
- `xsl:value-of` emits a text node; it does not validate decimal lexical values or currency codes.
- The stylesheet hardcodes currency and channel, so the output fits only the agreed legacy policy.
- XSLT does not enforce XSD on its own. Validate source and result payloads against schemas/policies at the designed pipeline stages.

### 4.1. Never Abuse `local-name()`

A dangerous shortcut:

~~~xml
<xsl:value-of select="//*[local-name()='customerId']"/>
~~~

It can accidentally match a `customerId` element in a different namespace or a deeply nested node. For contract versioning, use explicit namespace-aware QNames. If supporting multiple source namespaces, declare explicit mappings and test for collisions.

## 5. Response XSLT: Converting V2 Back to V1

Response mapping is a separate stylesheet, not an automatic inverse of the request stylesheet:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:v1="urn:example:orders:v1"
    xmlns:v2="urn:example:orders:v2"
    exclude-result-prefixes="v2">
  <xsl:output method="xml" encoding="UTF-8"
              omit-xml-declaration="yes"/>
  <xsl:template match="/">
    <v1:CreateOrderResponse>
      <v1:orderId>
        <xsl:value-of select="/v2:CreateOrderResponse/v2:order/v2:id"/>
      </v1:orderId>
      <v1:accepted>
        <xsl:choose>
          <xsl:when
              test="/v2:CreateOrderResponse/v2:order/v2:status = 'ACCEPTED'
                    or /v2:CreateOrderResponse/v2:order/v2:status = 'COMPLETED'">
            <xsl:text>true</xsl:text>
          </xsl:when>
          <xsl:otherwise><xsl:text>false</xsl:text></xsl:otherwise>
        </xsl:choose>
      </v1:accepted>
    </v1:CreateOrderResponse>
  </xsl:template>
</xsl:stylesheet>
~~~

This mapping sets `accepted=true` for two specific statuses and `false` otherwise. It **cannot preserve** the distinction among `REJECTED`, `FAILED`, `CANCELLED`, and `PENDING_REVIEW` when V1 only has a boolean. If V1 clients need detailed statuses, extend the V1 contract or return a clear compatibility fault; never pretend a boolean conveys full semantics.

## 6. Integrating `PayloadTransformingInterceptor`

The class lives in package:

~~~java
org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor
~~~

Its API provides `setRequestXslt(Resource)` for requests, `setResponseXslt(Resource)` for responses, `handleRequest(...)`, and `handleResponse(...)`. Each stylesheet is individually optional, though **at least one must be configured**. The interceptor belongs to an endpoint mapping chain; attach it only to the mapping serving the legacy endpoint so V2 traffic is never transformed by mistake. [PayloadTransformingInterceptor API 4.1.1](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/server/endpoint/interceptor/PayloadTransformingInterceptor.html)

### 6.1. Declaring the Interceptor in Java

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.server.endpoint.interceptor.PayloadTransformingInterceptor;

@Configuration
public class LegacyOrderTransformationConfiguration {
    @Bean
    public PayloadTransformingInterceptor legacyOrderTransformer() {
        PayloadTransformingInterceptor interceptor =
                new PayloadTransformingInterceptor();
        interceptor.setRequestXslt(
                new ClassPathResource("xslt/v1-to-v2.xsl"));
        interceptor.setResponseXslt(
                new ClassPathResource("xslt/v2-to-v1.xsl"));
        return interceptor;
    }
}
~~~

This bean creates the interceptor; **it does not yet attach it to any endpoint mapping**. Register it in the right `EndpointMapping`/`WsConfigurer` chain dedicated to V1.

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@EnableWs
@Configuration
public class LegacyEndpointMappingConfiguration implements WsConfigurer {
    private final PayloadTransformingInterceptor transformer;

    public LegacyEndpointMappingConfiguration(
            PayloadTransformingInterceptor transformer) {
        this.transformer = transformer;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(transformer);
    }
}
~~~

The `WsConfigurer` snippet illustrates registering with shared Spring-WS infrastructure. If the application serves both V1 and V2 concurrently, **do not apply the interceptor globally to every mapping**; create a scoped mapping or configure per your Spring-WS version. Spring-WS documentation explains creating a dedicated mapping for the legacy message format and attaching the transformer to that mapping.

### 6.2. Endpoint Receiving V2 After Request Transformation

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderV2Endpoint {
    private static final String V2_NS = "urn:example:orders:v2";
    private final OrderApplicationService orders;

    public OrderV2Endpoint(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = V2_NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponseV2 create(
            @RequestPayload CreateOrderRequestV2 request) {
        return orders.create(request);
    }
}
~~~

**Important note:** endpoint mapping selects the endpoint and interceptor chain based on the incoming message. For a legacy request carrying the V1 root QName, the architecture must have a **V1-aware mapping** that applies the transformer and routes to V2 handling; simply adding a `@PayloadRoot` V2 endpoint will not automatically dispatch V1 requests there. Depending on mapping setup, use a dedicated endpoint mapping/interceptor or an adapter. Integration-test actual dispatching, not just stylesheets in isolation.

### 6.3. Request/Response Flow

~~~mermaid
sequenceDiagram
    participant C as Legacy SOAP client V1
    participant M as Endpoint mapping V1
    participant X as PayloadTransformingInterceptor
    participant E as V2 endpoint
    participant D as Domain service
    C->>M: SOAP Body QName V1
    M->>X: Select legacy mapping
    X->>X: requestXslt V1 → V2
    X->>E: Dispatch via compatibility flow
    E->>D: JAXB V2 request
    D-->>E: V2 response
    E-->>X: V2 SOAP response payload
    X->>X: responseXslt V2 → V1
    X-->>C: Response V1
~~~

This diagram illustrates the architectural goal and does not replace verifying endpoint mapping and interceptor lifecycles. `PayloadTransformingInterceptor` transforms the **payload**, not SOAP Headers, HTTP headers, `SOAPAction`, WS-Addressing Actions, or security tokens.

## 7. Not Every Part of a SOAP Contract Lives Inside Payload XSLT

~~~text
HTTP headers / transport metadata
  └── SOAP Envelope
       ├── SOAP Header
       │    ├── WS-Addressing Action / To / MessageID
       │    ├── WS-Security Timestamp / Signature / tokens
       │    └── Custom partner headers
       └── SOAP Body (payload XML)
            └── Request/Response element transformed by XSLT
~~~

| Component | Changed automatically by payload XSLT? | How to handle |
| --- | --- | --- |
| SOAP Body payload | **Yes** | `requestXslt`/`responseXslt` |
| Custom SOAP Header | No | Dedicated header interceptor/mapper; test QNames |
| WS-Addressing Action | No | Action mapping/callback or header interceptor |
| HTTP SOAPAction / Content-Type | No | Transport/binding configuration |
| WS-Security Signature | Cannot be mutated arbitrarily | Verify source before transform; sign final message after transform |
| MTOM attachments | Should not be assumed | Dedicated attachment-aware processing; test MIME/wire |
| SOAP Fault detail | Not auto-transformed by `responseXslt` | Separate Fault mapping/resolver |

### 7.1. XSLT and WS-Security Signatures

If the XML payload is signed and a stylesheet modifies nodes, signature references and digests become invalid. The pipeline must enforce:

1. Parse SOAP/XML safely.
2. **Verify WS-Security** per policy on the exact incoming message.
3. Transform the XML payload via XSLT after source content is verified.
4. Validate the transformed payload against the target contract.
5. Execute endpoint/domain logic.
6. Transform the response and then apply outbound WS-Security protection to the final data per outbound policy.

This is a design principle, not a guaranteed default interceptor order in every Spring-WS configuration. Register and integration-test the actual order. Never transform a signed Body before verifying if policy protects the original XML, and never alter signed Headers without proper verification and re-signing.

## 8. Assessing Invertibility

| Question | If the answer is "no" | Consequence |
| --- | --- | --- |
| Does every source field have a place in the target? | Dropped or needs extension metadata | Cannot fully recover source |
| Does each source value map uniquely to a target value? | Multiple values collapse to one | Loss of injectivity |
| Are datatype ranges equivalent? | Destination is narrower | Overflow, truncation, or rejection |
| Is cardinality compatible? | One-to-many / many-to-one | Needs aggregation or splitting |
| Are optional/nil/default states distinguished? | Multiple states collapse into one | Loss of distinction |
| Are enums fully covered? | New values unrepresentable in old schema | Rejection or lossy fallback |
| Are namespaces/extensions preserved? | Flattened or stripped | Loss of provenance/version |
| Do dates/times/decimals keep precision/zone? | Rounded or timezone shifted | Semantic drift |

### 8.1. Optional, Absent, Empty, and Nil

~~~xml
<!-- Missing element -->
<v1:Customer/>

<!-- Empty element -->
<v1:middleName></v1:middleName>

<!-- Nil element when XSD sets nillable -->
<v1:middleName xsi:nil="true"
               xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>
~~~

If XSLT uses `xsl:value-of` and emits an empty element for all three cases, it can **erase the distinction** between "not provided", "intentionally empty", and "nil". This affects PATCH-like semantics, defaults, and validation.

### 8.2. Decimals, Precision, and Rounding

`xs:decimal` should never pass through binary floating point when monetary accuracy matters:

~~~xml
<v1:amount>12.3400</v1:amount>
~~~

The numeric value equals `12.34`, yet the lexical scale `12.3400` may carry accounting/reporting meaning. If V2 uses decimal scale 2, specify whether to round or reject; never let serializers drop scale silently without a policy.

### 8.3. Date/Time and Timezones

`xs:dateTime` can appear with or without a timezone. If a transform normalizes all values to UTC, round-trips may lose the original lexical offset. When semantics represent a global instant, normalization can be right; when semantics represent a local appointment time, keeping the offset/timezone matters.

### 8.4. Enumeration Evolution

V1 has `NEW`, `ACCEPTED`, `REJECTED`; V2 adds `ON_HOLD`, `CANCELLED`, `PARTIALLY_FULFILLED`. V1 clients do not know the new values. Options include:

- Map a new status subset to the closest legacy status, accepting loss of granularity.
- Reject with a compatibility fault if unrepresentable.
- Extend V1 via an optional extension before emitting new statuses.
- Expose detailed statuses through a new operation or version.

Never map every unknown status to `REJECTED`; that turns a pending-review state into a false business rejection.

## 9. Preserving Information with Extensions or Sidecars

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Reject unsupported input** | Refuse values that cannot be represented | Safe and unambiguous; reduces compatibility |
| **Extension element** | Store data inside an extension/versioned bag namespace | Requires contract extensibility, validation, and trust |
| **Sidecar metadata** | Persist raw legacy fields/version/source payload beside canonical model | Requires storage, provenance, retention, and access control |

Extension example:

~~~xml
<v2:CreateOrderRequest
    xmlns:v2="urn:example:orders:v2"
    xmlns:legacy="urn:example:orders:legacy-extension">
    <v2:customer>...</v2:customer>
    <v2:total>...</v2:total>
    <v2:extensions>
        <legacy:originalCustomerCode>OLD-42</legacy:originalCustomerCode>
    </v2:extensions>
</v2:CreateOrderRequest>
~~~

This illustrates the contract concept; XSD V2 must declare the corresponding extension structure. When retaining raw XML/extension content, enforce namespace allowlists, size bounds, schema validation, data protection, and prevent untrusted config/command injection.

A sidecar supports round-tripping only if metadata survives persistence, queueing, and retries, stays tied to the exact request/version/caller without overwriting, has adequate retention, and is protected by integrity and authorization checks. If sidecars are lost or responses originate from a different context, recovery of legacy values is not guaranteed.

## 10. Meaningful Round-Trip Testing

Do not merely run `V1 → V2 → V1` and compare XML strings. Separate tests into:

1. **Schema validation:** input passes XSD V1, output $F(x)$ passes XSD V2, output $G(y)$ passes XSD V1.
2. **Field-level mapping:** every QName/value maps according to the mapping table.
3. **Semantic invariants:** customer, amount/currency, status, and identifiers keep their meaning across the subset.
4. **Loss-boundary tests:** unrepresentable values are explicitly rejected or intentionally handled, never dropped silently.

### 10.1. Round-Trip Within the Reversible Subset

Define domain $A_r \subseteq A$ as V1 inputs satisfying:

- `amount` is a valid decimal.
- Currency policy is always `VND`.
- No legacy extension fields must be preserved outside V2.
- `customerId` maps intact.

Only then check:

\[
G(F(x)) \equiv x \quad \forall x \in A_r
\]

Here equivalence means **semantic equivalence over the contract-guaranteed fields**, not identical XML bytes. Document which fields belong to the equivalence relation.

### 10.2. Tests Proving Non-Invertibility

~~~text
x1 = (customerId=C42, amount=100, legacyCode=L-A)
x2 = (customerId=C42, amount=100, legacyCode=L-B)

F(x1) = (customerId=C42, amount=100, currency=VND)
F(x2) = (customerId=C42, amount=100, currency=VND)

F(x1) = F(x2), while x1 != x2
=> F is not injective on this domain
=> no inverse can restore both x1 and x2 exactly
~~~

This is an **information-loss proof test**, not an XSLT engine bug. Include it as a boundary/acceptance test whenever the architecture claims round-tripping only over a subset.

## 11. Testing XSLT in Java and Spring

| Test | What it proves |
| --- | --- |
| **XSLT unit test** | XPath/QNames, field mappings, defaults, and XML output |
| **XSD validation test** | Stylesheet output conforms to the target schema |
| **Round-trip semantic test** | Invariants hold across the reversible subset |
| **Loss-boundary test** | Unrepresentable fields are handled explicitly |
| **Spring endpoint integration** | Right mapping/interceptor selected; request and response transformed |
| **Cross-version compatibility** | Real legacy clients parse responses and V2 handlers accept requests |

### 11.1. XSLT Unit Test with JAXP

~~~java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.Source;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

static String transform(Source stylesheet, String xml)
        throws Exception {
    TransformerFactory factory = TransformerFactory.newInstance();
    Templates templates = factory.newTemplates(stylesheet);
    Transformer transformer = templates.newTransformer();

    StringWriter output = new StringWriter();
    transformer.transform(
            new StreamSource(new StringReader(xml)),
            new StreamResult(output));
    return output.toString();
}
~~~

This is an illustrative test helper; real tests should manage `Source` lifecycles properly and use a namespace-aware XML parser for assertions. Do not assert prefix substrings; parse the output and assert namespace URIs and local names.

### 11.2. Validating Output Against Schema

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

static void validateXml(String xml, Schema schema) throws Exception {
    var validator = schema.newValidator();
    validator.validate(new StreamSource(new StringReader(xml)));
}

SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

This example covers basic schema validation. If schemas use `xs:include`/`xs:import`, configure an `LSResourceResolver`/catalog to resolve **trusted local schemas** instead of allowing arbitrary URL fetching. Verify these properties against your actual XML provider.

### 11.3. Spring-WS Integration Test

`MockWebServiceClient` can send SOAP requests into the server application context. To test the transformer:

1. Send a V1 Body with the legacy QName.
2. Verify the V2 endpoint receives the V2 structure or the domain service receives the right V2 DTO.
3. Have the endpoint return a V2 response.
4. Verify the SOAP Body returned to the client has the V1 QName and structure.
5. Send an unsupported request and verify Fault/validation policies.

Tests must confirm the request flows through the exact endpoint mapping holding the interceptor. `MockWebServiceClient` tests the Spring-WS message pipeline; cross-platform validation still requires real legacy clients or fixtures from partner toolchains.

## 12. Namespaces, QNames, and Routing

~~~text
V1: {urn:example:orders:v1}CreateOrderRequest
V2: {urn:example:orders:v2}CreateOrderRequest
~~~

Both elements share a local name yet have **different QNames**. When mappings select versions by QName, never merely rewrite `xmlns` in a serializer and skip contract checks.

### 12.1. Namespace Collisions

~~~xml
<a:CreateOrderRequest xmlns:a="urn:example:orders:v1">
    <b:customerId xmlns:b="urn:example:identity:v1">C-42</b:customerId>
</a:CreateOrderRequest>
~~~

An XPath selecting `v1:customerId` under `orders:v1` will not match `identity:v1`, even with the same local name. That is the right behavior. Always specify the QName of every mapped field.

### 12.2. Routing Must Determine the Version Before Transformation

You can select version via root payload QName, `SOAPAction`/WS-Addressing Action, dedicated endpoint URI, or a published/authenticated version header. Never let a client send `Version=2` in a header with a V1 payload while the server silently picks a V2 mapping. Define clear precedence rules when QName, Action, and version headers conflict; test that mismatches fail cleanly rather than picking a mapping arbitrarily.

## 13. Ordering Validation and Transformation

~~~mermaid
flowchart TD
    A["SOAP request V1"] --> B["Safe XML/SOAP parsing"]
    B --> C["Transport + WS-Security validation"]
    C --> D["Validate source schema/policy V1"]
    D --> E["Select V1 mapping"]
    E --> F["XSLT request: V1 → V2"]
    F --> G["Validate destination schema/policy V2"]
    G --> H["V2 JAXB / @Endpoint"]
    H --> I["Domain service"]
    I --> J["V2 response"]
    J --> K["Validate V2 response"]
    K --> L["XSLT response: V2 → V1"]
    L --> M["Validate V1 response"]
    M --> N["Outbound WS-Security / SOAP response"]
~~~

This represents the logical control flow—Spring-WS does not enable all three validation stages by default. You can use `PayloadValidatingInterceptor`, custom validation, or a dedicated pipeline; scope and ordering must be verified. `PayloadTransformingInterceptor` does not automatically validate schemas before or after transforming.

### 13.1. Fault Mapping

If a V1 request cannot transform to V2 due to an unsupported currency or status:

- Never emit a half-formed V2 payload and let it fail deep inside the service.
- Never silently coerce unrecognized values into arbitrary valid statuses.
- Return a SOAP Fault code/detail matching the V1 contract without leaking stack traces or stylesheet paths.
- Log version, QName, mapping ID, correlation ID, and sanitized error category.

`PayloadTransformingInterceptor.handleFault` does not mean every SOAP Fault detail is automatically transformed from V2 to V1. If V1 and V2 Fault contracts differ, build and test a dedicated Fault mapper/resolver.

## 14. XSLT Performance and Stylesheet Management

XSLT may build large DOM/result trees depending on transformer and provider. For small payloads this is usually acceptable; for SOAP payloads tens of megabytes in size, benchmark memory/time and check whether the entire payload is materialized in memory.

### 14.1. Compiling and Reusing Stylesheets

In JAXP, `Templates` is the precompiled representation used to create `Transformer` instances; `Transformer` is stateful per invocation and must not be shared concurrently across threads. `PayloadTransformingInterceptor` manages transformation via the Spring-WS API; custom transformers should compile `Templates` once and instantiate a `Transformer` per invocation.

### 14.2. XSLT Version and `TransformerFactory`

XSLT 1.0 is widely supported in default JAXP runtimes; **never assume the JVM's default `TransformerFactory` supports XSLT 2.0/3.0**. XSLT 3.0 is a W3C Recommendation offering streaming capabilities, yet requires a compatible processor. [W3C XSLT 3.0 Recommendation](https://www.w3.org/TR/xslt-30/)

If stylesheets use `xsl:for-each-group`, maps/arrays, or streaming constructs, select and pin the processor and test it at runtime. Never author in XSLT 3.0 and deploy onto an XSLT 1.0-only runtime.

### 14.3. Managing Stylesheets

Stylesheets should be trusted resources packaged and versioned with the deployment or delivered through an artifact pipeline. Never accept a stylesheet URI/path from a client to load local files or URLs; that opens local file disclosure and SSRF vulnerabilities.

## 15. XML and XSLT Security

Because XSLT processes client XML, risks include:

- **XXE/DTD:** unhardened parsers can access external entities.
- **External document access:** XSLT `document()` can read local files or fetch URLs if permitted by the processor.
- **External stylesheet import/include:** `xsl:include`/`xsl:import` can load untrusted resources.
- **Resource exhaustion:** recursive templates, huge inputs, large intermediate trees, or pathological XPaths.
- **Data leakage:** stylesheets copying sensitive fields into legacy responses or logs.
- **Signature invalidation:** altering signed payload nodes invalidates digests/signatures.

Countermeasures:

1. Harden parsers and `TransformerFactory` per provider: disable external DTDs, external stylesheets, external schemas, and `document()` when unneeded.
2. Use classpath or allowlisted local resources for stylesheets and schema imports.
3. Enforce payload size/depth limits, execution timeouts, and concurrency bounds.
4. Validate source and target schemas; reject unknown fields/values per policy.
5. Keep stylesheet/transform configuration strictly separate from request data.
6. Never log raw XML containing PII or credentials; audit version/mapping IDs and outcome categories.
7. Enforce ordering: WS-Security verification → transformation → outbound signing per policy.

JAXP security attributes vary across implementations. Test against your exact `TransformerFactory` provider/class/version in integration tests; never assume every provider supports the same property.

## 16. When to Use XSLT vs. Adapter Code

| Signal | XSLT fits well | Java adapter / domain mapper fits well |
| --- | --- | --- |
| Clear XML tree mapping with many field renames/moves | Yes | Possible, though verbose |
| Only namespace/nesting changes with identical semantics | Very suitable | Suitable |
| Requires database lookups or external service calls | Should not live in stylesheets | Suitable via application service |
| Complex business rules or authorization | No | Mandatory in domain/application layer |
| Mappings needing independent review/versioning | Suitable | Suitable if mappers are modular |
| Huge payloads / streaming | Must verify processor/memory | Can use streaming XML APIs |
| Preserving source provenance / unknown extensions | Needs explicit mapping | Models + metadata are usually clearer |

Never embed business decisions in XSLT just because it supports XPath and conditionals. Currency defaults, risk classification, and authorization belong in **domain policies / application services**; stylesheets should focus purely on structure and mapping.

## 17. Versioning Strategy and Compatibility Lifecycle

| Component | What to version |
| --- | --- |
| WSDL/XSD | Namespace/version, schema artifacts, compatibility notes |
| Request XSLT | Source version → canonical target version |
| Response XSLT | Canonical version → client version |
| Mapping rules | Mapping ID, owner, defaults, lossy fields |
| Test fixtures | Valid, boundary, malformed, and unknown-enum payloads |
| Metrics | Request counts by contract/mapping version |
| Deprecation | Retirement date for old client versions and migration guide |

### 17.1. Mapping Graph

~~~mermaid
flowchart LR
    V1["Client V1"] --> A["V1 → Canonical V3"]
    V2["Client V2"] --> B["V2 → Canonical V3"]
    A --> C["Canonical V3 endpoint/domain"]
    B --> C
    C --> D["V1 response mapper"]
    C --> E["V2 response mapper"]
    D --> V1
    E --> V2
~~~

A canonical model reduces the number of mapping pairs compared to writing `V1↔V2`, `V2↔V3`, `V1↔V3`. However, it can also degrade into a lowest-common-denominator schema that loses independent semantics. Canonical models need ownership, invariants, and extension policies just like public contracts.

### 17.2. Deprecation and Telemetry

Track request counts by V1/V2, partner, operation, and mapping ID. When retiring V1:

1. Announce deprecation and timelines.
2. Provide new WSDLs/XSDs and fixtures.
3. Monitor real traffic to identify remaining V1 clients.
4. Migrate clients partner by partner with rollback readiness.
5. Retire V1 mappings once usage and partner agreements allow.

Never delete stylesheets based solely on a calendar date without traffic verification.

## 18. Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| No endpoint found for V1 request | Mapping does not recognize legacy QName | Endpoint mapping selection / interceptor scope |
| XSLT runs yet V2 endpoint not reached | Chain/dispatch fails to route to handler | Mapping/adapter ordering |
| `customerId` becomes empty | Wrong XPath namespace/prefix | Source namespace URI and QName |
| Wrong field picked with same local name | Using `local-name()` without namespace filter | Namespace-aware XPath |
| Response stays V2 | `responseXslt` missing or outside active chain | Interceptor response phase |
| V1 client receives V2 SOAP Fault | Fault mapping omitted | Dedicated Fault resolver/contract |
| Wrong currency assigned | Default hardcoded inside XSLT | Versioned business policy |
| New status turns into `false` | V2 enum unrepresentable in V1 boolean | Unknown-enum policy / rejection |
| Round-trip test fails | Lossy mapping or lost precision/time/status distinctions | Semantic invariants |
| Round-trip string differs despite same meaning | Different prefixes, whitespace, or serialization | Compare parsed XML / semantic values |
| Signature invalid after transform | Signed nodes were altered | Verify first; re-sign afterward |
| Schema validation fails | Output violates target XSD | Validate target payload |
| Runtime error on XSLT feature | Runtime lacks stylesheet XSLT version support | `TransformerFactory` / processor |
| CPU/RAM spikes with payload size | Large DOM/XSLT trees or recursion | Bounds, profiler, processor |
| External URL accessed | `document()` or resolver permits network access | Disable external access; use catalog |

## 19. Practical Exercises

1. Author `v1-to-v2.xsl` mapping `customerId` to `customer/id`, `amount` to `total/value`, and adding `currency`/`channel` per policy. Validate output against XSD V2.
2. Author a response stylesheet mapping order ID and status back to V1; list V2 statuses that a boolean cannot represent faithfully.
3. Create two V1 documents differing only in a dropped legacy code; verify they produce the exact same V2 output and explain why no general inverse exists.
4. Define a V1 subset (`currency=VND`, no extensions, explicit status subset). Test semantic equivalence $G(F(x)) \equiv x$ across fixtures and edge values.
5. Create two child elements with the same local name and different namespace URIs; prove namespace-aware XPath picks the exact node.
6. Transform absent, empty, and `xsi:nil` values; define mappings that do not violate contract distinctions.
7. Add V2 status `ON_HOLD`; choose rejection, extension, or intentional lossy mapping and write tests.
8. Wire the interceptor into a legacy mapping; send a V1 request and verify the V2 endpoint handles it and returns a V1 response.
9. Send a signed V1 SOAP Body; verify before transforming and sign the final V1 response payload; verify tampered sources are rejected.
10. Attempt an external entity, `document()` URL, and non-allowlisted stylesheet import in a lab; verify all are blocked.
11. Load a stylesheet using XSLT 2.0/3.0 features into an XSLT 1.0-only runtime; select the appropriate processor.
12. Instrument metrics by namespace/mapping ID and draft a V1 retirement plan.

## 20. Pre-Release Stylesheet Checklist

| Item | Acceptance criteria |
| --- | --- |
| **Source/target contracts** | WSDL/XSD, namespaces, QNames, and schema versions identified |
| **Mapping directions** | Separate stylesheets and rules for requests and responses |
| **Mapping ownership** | Every rename, drop, default, or derived field has rationale and owner |
| **Loss analysis** | Optional/nil/enum/precision/timezone edge cases and dropped fields documented |
| **Reversibility** | Reversible subset and semantic invariants stated; no full-invertibility claim if non-injective |
| **Schema validation** | Source and target validated at the right pipeline stages |
| **Endpoint routing** | V1 mapping selects legacy chain; V2 traffic is never mis-transformed |
| **Fault handling** | V1/V2 Fault contracts and transform paths tested |
| **WS-Security** | Signed payloads verified before transform; outbound security applied to final message |
| **Headers/transport** | Action, `SOAPAction`, custom headers, MTOM, and HTTP metadata mapped separately if needed |
| **Namespace handling** | XPaths select by QName, not prefixes or unguarded `local-name()` |
| **XSLT processor** | Version and `TransformerFactory` pinned and runtime-tested |
| **Resource/security** | XXE, `document()`, include/import, payload size/depth/time bounded |
| **Round-trip** | Structural/semantic tests, loss-boundary tests, and edge-case fixtures |
| **Operations** | Mapping-version metrics, redacted logs, deprecation/rollback plans |

## 21. References

- [Spring Web Services Reference 4.1.4 — Using PayloadTransformingInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): transforming request/response XML with XSLT and scoping to legacy endpoint mappings.
- [Spring-WS PayloadTransformingInterceptor API 4.1.1](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/server/endpoint/interceptor/PayloadTransformingInterceptor.html): `setRequestXslt`, `setResponseXslt`, `handleRequest`, and `handleResponse`.
- [W3C XSL Transformations (XSLT) Version 3.0](https://www.w3.org/TR/xslt-30/): XSLT, streaming, and modular stylesheets; requires a compatible processor for XSLT 3.0.
- [W3C XPath 3.1](https://www.w3.org/TR/xpath-31/): node selection expressions and XML data model.
- [W3C XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/): structure, datatypes, and validation for XML contracts.
- [Java JAXP — TransformerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/transform/TransformerFactory.html): creating `Templates`/`Transformer` instances and external resource access properties.

**Conclusion:** `PayloadTransformingInterceptor` helps **SPRING_WEB_SERVICES** preserve compatibility across SOAP contract versions by translating request and response XML through two XSLT stylesheets. Yet having V1 → V2 and V2 → V1 only proves two directional mappings exist; transformations are accurately invertible only over a data domain where they **do not erase distinctions** or retain enough metadata to restore them. Safe releases require QName-based mapping tables, analysis of optional/nil/enum/precision/timezone cases, source and target schema validation, verified endpoint mappings, dedicated SOAP Header/security handling, semantic round-trip tests over the supported subset, and negative tests for unrepresentable data. When limits are documented explicitly, XSLT becomes a versionable, measurable, and safely retirable compatibility layer rather than a place that silently drops data.
