# Well-Formed XML, XSD-Valid XML, and Business-Valid Data Are Different Levels

## 1. Three Levels of "Correctness" for a SOAP Message

In a **Spring Web Services (Spring-WS)** service developed with a **contract-first** approach, the client sends XML according to the XSD/WSDL contract, and the server receives and processes it using a Java endpoint. However, a message can be **valid at a lower level while invalid at a higher level**:

1. **Well-formed XML**: The XML parser can read the XML tree according to XML syntax rules (matching opening/closing tags, quoted attributes, namespace bindings, valid characters, etc.).
2. **Schema-valid XML (*XSD-valid*)**: The XML is parsed successfully and satisfies the XSD data model: element names and namespaces, element order, occurrence counts, datatypes, enums, facets, required attributes, `xsi:nil`, etc.
3. **Business-valid data**: The XML passes structural checks, and its content must also comply with enterprise rules: total amount equals the sum of line items, the account is allowed to transact, no duplicate orders, valid state transitions, sufficient stock in inventory, etc.

These three levels form a chain of **necessary conditions**, not three different names for the same check. For example:

- `<order><id>1</order>` is syntactically invalid; neither the schema nor a Java service can be used to infer its content.
- XML with matching opening/closing tags containing `<quantity>0</quantity>` when the XSD requires `xs:positiveInteger`: **well-formed but XSD-invalid**.
- XML with `quantity=2`, `unitPrice=15000.00`, `declaredTotal=35000.00`: may be **well-formed and XSD-valid**, yet **business-invalid** because the true total must be `30000.00`.

**Key point:** a SOAP request is also subject to **other** check layers such as SOAP Envelope/version, authentication, authorization, WS-Security, X.509 signatures, replay protection, and TLS. These security layers are not a "fourth level" that replaces the three data levels. They are separate conditions required for the system to trust and process the message.

### Lesson Objectives

You should be able to:

- Classify errors into XML syntax errors, XSD errors, business errors, or security/protocol errors.
- Design contract-first XSDs with clear structure and datatypes.
- Identify what XSD can and cannot guarantee, including cross-field constraints.
- Configure `PayloadValidatingInterceptor` so Spring-WS validates requests and responses.
- Combine JAXB, schema validation, and domain validation without conflating their responsibilities.
- Map each error category to a stable SOAP Fault without leaking internal information.
- Write negative tests across all three levels and run interoperability tests with external clients.

This lesson uses a demo **`SubmitOrder`** service in the namespace `https://example.org/orders/v1`, submitting an order with line items, unit price, quantity, and a declared total. This namespace is an **XML identifier**, not a real HTTP endpoint.

## 2. Request Flow: Which Check Happens at Which Layer?

A SOAP request in Spring-WS can pass through the following components:

```mermaid
flowchart TD
    A["SOAP HTTP request"] --> T["TLS / transport / gateway"]
    T --> X{"Can XML + SOAP Envelope be parsed?"}
    X -->|No| E1["Syntax / protocol error"]
    X -->|Yes| SEC["Authentication, WS-Security, signature, policy-based authorization"]
    SEC -->|Failed| ESEC["Security error"]
    SEC -->|Passed| V{"Is SOAP Body valid per XSD?"}
    V -->|No| E2["Contract / schema validation error"]
    V -->|Yes| J["JAXB unmarshalling or XML reading"]
    J --> D{"Are business rules valid?"}
    D -->|No| E3["Business error"]
    D -->|Yes| OP["Execute business logic, persist data under control"]
    OP --> OUT["Marshal response + validate response"]
    OUT --> R["SOAP response"]
```

This diagram is a **responsibility model**, not a claim that every application uses this exact interceptor order. For example, infrastructure may validate TLS before parsing XML; certain WS-Security checks need access to the SOAP Header after parsing the Envelope; schema validation may sit in an interceptor before the endpoint or in the binding layer. **The mandatory rule** is never to execute sensitive business operations on a request that has not passed the required checks.

| Layer | Common Components | Expected Result on Error |
|---|---|---|
| Transport / HTTP | Gateway, TLS connector, `MessageDispatcherServlet` | Reject requests with wrong transport, wrong media type, or missing authentication |
| XML parsing | XML parser / SOAP message factory | Reject non-well-formed XML |
| SOAP protocol | SOAP Envelope, Header, Body, and binding | Detect wrong Envelope version, SOAP structure, or header processing errors |
| XSD | `PayloadValidatingInterceptor`, JAXP `Validator` | Reject XML Body not conforming to schema |
| OXM/JAXB | `Jaxb2Marshaller` or JAXB endpoint method processing | Detect Java type binding, root QName, or converter errors |
| Domain | `OrdersService` and business logic | Check amounts, status, limits, inventory, idempotency |
| Outbound | Response marshalling and schema validation | Prevent emitting contract-violating responses |
| Security | WS-Security interceptor, certificate/TLS, authorization | Reject untrusted messages or identities |

**Do not lump everything into a single `catch (Exception)` and return "Invalid XML".** Proper classification helps the client know whether to fix the payload, address a business rule, or report a server error.

## 3. Level 1: What Does Well-Formed XML Mean?

A well-formed XML document or fragment adheres to XML syntax rules. Basic requirements include:

- Every element has a matching closing tag or is an empty-element tag.
- Elements are properly nested, with no two root elements in a complete XML document.
- Attribute values are enclosed in quotes.
- Special characters such as `&` and `<` are properly escaped when appearing in text or attributes.
- Every prefix used in an element or attribute QName must be bound to a valid namespace URI.
- Characters, encoding, and the XML declaration (if present) conform to XML rules.

### 3.1. Syntactically Invalid XML

**Missing matching closing tag:**

```xml
<ord:SubmitOrderRequest xmlns:ord="https://example.org/orders/v1">
  <ord:clientOrderId>ORD-000123</ord:clientOrderId>
  <ord:customerId>CUST-01</ord:customerId>
  <ord:items>
</ord:SubmitOrderRequest>
```

The `ord:items` element is not closed before `SubmitOrderRequest` closes, so the XML parser cannot build a valid tree.

**Unescaped `&` character:**

```xml
<ord:customerId xmlns:ord="https://example.org/orders/v1">
  R&D
</ord:customerId>
```

In XML text, you must write `R&amp;D` if the string literally needs to contain the `&` character.

**Undeclared prefix:**

```xml
<ord:SubmitOrderRequest>
  <ord:clientOrderId>ORD-000123</ord:clientOrderId>
</ord:SubmitOrderRequest>
```

There is no `xmlns:ord="..."` in XML scope; this is a namespace well-formedness error.

### 3.2. Well-Formed XML Is Not Necessarily Valid SOAP

An XML payload with root `SubmitOrderRequest` may be well-formed, yet an HTTP request declared as SOAP might lack a SOAP Envelope or use the SOAP 1.2 Envelope namespace when the server only accepts SOAP 1.1. That is a **SOAP protocol error**, not necessarily a business XSD error.

SOAP 1.1 Envelope example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Header/>
  <soap:Body>
    <ord:SubmitOrderRequest>
      <!-- Data elements according to XSD -->
    </ord:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

SOAP 1.2 uses a different Envelope namespace, `http://www.w3.org/2003/05/soap-envelope`; its media type and fault model also differ. Do not try to fix a version mismatch by relaxing the request XSD.

### 3.3. Limits of Parser Responsibility

An XML parser checks syntax, but it **does not know** whether `quantity` must be positive, whether `currency` is required, or whether the total amount is accurate. As long as the XML is well-formed, the parser can return a DOM tree or SAX/StAX events successfully even when the message completely violates the XSD.

Moreover, being parseable does not mean safe: XML containing a DTD or external entities can cause XXE or resource exhaustion if the parser is not hardened. XML security must be configured at the appropriate ingestion layers rather than waiting for domain validation.

## 4. Level 2: What Does Schema-Valid Mean?

An **XML Schema Definition (XSD)** defines the types and structure of elements and attributes that a valid message must follow. It is a core part of a contract-first SOAP contract. The WSDL describes operations and messages; `wsdl:part@element` typically points to global XML elements in an XSD for the document/literal style.

An XML document is considered valid against a **specific XSD** when:

1. The XML has been parsed successfully and has a root QName matching a global element declaration.
2. Child elements and attributes have the right names, namespaces, order, and cardinality per the content model.
3. Lexical/value representations conform to built-in XSD types or custom `simpleType` definitions.
4. Facets such as `pattern`, `enumeration`, `minInclusive`, and `fractionDigits` are satisfied.
5. Constraints like `minOccurs`, `maxOccurs`, `nillable`, and `use="required"` are honored.

### 4.1. Sample XSD for SOAP `SubmitOrder`

The following self-contained example uses XML Schema 1.0, defining currency, quantity, order ID, line item details, and two global elements for request and response.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified"
           attributeFormDefault="unqualified">

  <!-- Order ID: ORD- followed by exactly 6 digits -->
  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="ORD-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Positive quantity, up to one million -->
  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="1000000"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Non-negative monetary amount, up to 12 digits, 2 decimal places -->
  <xs:simpleType name="MoneyAmountType">
    <xs:restriction base="xs:decimal">
      <xs:totalDigits value="12"/>
      <xs:fractionDigits value="2"/>
      <xs:minInclusive value="0"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="VND"/>
      <xs:enumeration value="USD"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Decimal text value and a currency attribute -->
  <xs:complexType name="MoneyType">
    <xs:simpleContent>
      <xs:extension base="tns:MoneyAmountType">
        <xs:attribute name="currency"
                      type="tns:CurrencyType"
                      use="required"/>
      </xs:extension>
    </xs:simpleContent>
  </xs:complexType>

  <xs:complexType name="OrderLineType">
    <xs:sequence>
      <xs:element name="sku" type="xs:token"/>
      <xs:element name="quantity" type="tns:QuantityType"/>
      <xs:element name="unitPrice" type="tns:MoneyType"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientOrderId"
                    type="tns:OrderIdType"/>
        <xs:element name="customerId" type="xs:token"/>
        <xs:element name="items">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="item"
                          type="tns:OrderLineType"
                          minOccurs="1"
                          maxOccurs="unbounded"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
        <xs:element name="declaredTotal"
                    type="tns:MoneyType"/>
        <xs:element name="note"
                    type="xs:string"
                    minOccurs="0"
                    nillable="true"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="acceptedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Detailed explanation of constraints:

| Construct in XSD | XML Requirement |
|---|---|
| `OrderIdType` with `pattern` | `ORD-000123` is valid, `ORD-123` is invalid |
| `QuantityType` from `xs:positiveInteger` | `quantity=1` is valid, `quantity=0` or negative is invalid |
| `MoneyAmountType` | `unitPrice=15000.00` is valid, `-1.00` is invalid |
| `MoneyType` and required attribute | `<unitPrice currency="VND">...` is valid, missing `currency` is invalid |
| `CurrencyType` enum | `VND`, `USD` are valid, `EUR` is not in the contract |
| `items/item minOccurs="1"` | The `items` wrapper cannot be empty |
| `item maxOccurs="unbounded"` | Multiple line items allowed while preserving order/schema |
| `note minOccurs="0"` | Omitting the `note` element is permitted |
| `note nillable="true"` | `<note xsi:nil="true"/>` may be sent with the proper prefix/namespace |
| `xs:sequence` | `clientOrderId` precedes `customerId`, followed by `items`, `declaredTotal`, `note` |
| `elementFormDefault="qualified"` | Local elements belong to the target namespace |
| `attributeFormDefault="unqualified"` | Local attribute `currency` is **unprefixed** |

**Intentional limitation:** the example specifies two currencies but does not automatically verify that all line items use **the same currency** as the total; nor does it prove that the total equals the sum of the line items. These are business/cross-field rules that require separate checks in this Spring-WS example.

### 4.2. An XSD-Valid SOAP Body

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <ord:clientOrderId>ORD-000123</ord:clientOrderId>
  <ord:customerId>CUST-01</ord:customerId>
  <ord:items>
    <ord:item>
      <ord:sku>BOOK-101</ord:sku>
      <ord:quantity>2</ord:quantity>
      <ord:unitPrice currency="VND">15000.00</ord:unitPrice>
    </ord:item>
  </ord:items>
  <ord:declaredTotal currency="VND">30000.00</ord:declaredTotal>
  <ord:note xsi:nil="true"/>
</ord:SubmitOrderRequest>
```

The request above is:

- Well-formed: element opening/closing tags, namespace bindings, and attribute syntax are correct.
- XSD-valid: QNames, element order, required fields, datatypes, and currency enum are satisfied.
- Business-valid **in this simplified example** if the customer is valid, the product is sellable, stock is available, the order has not been processed before, and the total is 30000.00 VND.

This XML example shows the **payload**, not the full SOAP Envelope. When sending SOAP over HTTP, the client must wrap the payload in an Envelope matching the version published by the WSDL binding.

### 4.3. Well-Formed but XSD-Invalid

**Invalid quantity:**

```xml
<ord:quantity xmlns:ord="https://example.org/orders/v1">0</ord:quantity>
```

This snippet is a well-formed element. When it appears at the `quantity` position inside `OrderLineType`, it does not conform to `QuantityType`, which requires a positive integer. *Do not treat a standalone fragment as proof for testing a full request if the schema does not declare it as a global root.*

**Missing required attribute:**

```xml
<ord:unitPrice xmlns:ord="https://example.org/orders/v1">
  15000.00
</ord:unitPrice>
```

The value `15000.00` is valid for `xs:decimal`, but **`currency` is missing**, so it is invalid against `MoneyType`.

**Wrong attribute QName:**

```xml
<ord:unitPrice
    xmlns:ord="https://example.org/orders/v1"
    ord:currency="VND">15000.00</ord:unitPrice>
```

The attribute `ord:currency` is not the **namespace-unqualified** `currency` attribute required by the XSD. The XML is well-formed, yet missing the required attribute with the proper QName.

**Wrong element order per `xs:sequence`:** within an item, placing `unitPrice` before `quantity` is invalid even if all three values have valid types.

**Invalid `xsi:nil`:** `<ord:clientOrderId xsi:nil="true"/>` is invalid because `clientOrderId` is not declared `nillable="true"`.

**Confusing missing element with empty element:** `<ord:items/>` is invalid because the `items` wrapper must contain at least one `item`. Unlike a schema that allows `items` to be omitted entirely — in this example `items` itself is also required.

### 4.4. XSD Validation Is Not a Form of "Intelligence"

XSD primarily verifies the **data contract**. With XML Schema 1.0, many cross-field rules, sum calculations, and conditions depending on external state cannot be expressed directly using standard facets.

XML Schema 1.1 adds stronger mechanisms like `xs:assert` for some cross-field constraints, but **do not assume** every JAXB/XSD validator or SOAP toolchain in Spring-WS supports XSD 1.1. Furthermore, conditions depending on a database, inventory, and access rights still belong in the domain/security layer.

For multi-partner SOAP integrations, XSD 1.0 combined with explicit business validation in Java is usually the pragmatic choice that is easiest to interoperability-test.

## 5. Level 3: What Does Business-Valid Mean?

Business validation answers: **"Is this data acceptable to execute the business operation at this moment?"** After data matches the XSD shape, the system still needs to verify relationships between values and the real-world state of the business.

Example request:

```xml
<ord:SubmitOrderRequest xmlns:ord="https://example.org/orders/v1">
  <ord:clientOrderId>ORD-000123</ord:clientOrderId>
  <ord:customerId>CUST-01</ord:customerId>
  <ord:items>
    <ord:item>
      <ord:sku>BOOK-101</ord:sku>
      <ord:quantity>2</ord:quantity>
      <ord:unitPrice currency="VND">15000.00</ord:unitPrice>
    </ord:item>
  </ord:items>
  <ord:declaredTotal currency="VND">35000.00</ord:declaredTotal>
</ord:SubmitOrderRequest>
```

**This XML is well-formed and valid according to the example XSD.** However, computing `2 × 15000.00 = 30000.00` while `declaredTotal=35000.00` fails. If the business contract requires both values to match, the request must be rejected at the **domain validation** layer.

### 5.1. Examples of Business Rules

| Rule | Why XSD Is Not Enough | Where to Check |
|---|---|---|
| Total equals sum of `quantity × unitPrice` | Mathematical relationship across child elements | Domain service |
| All lines and total share the same currency | Comparing values across multiple XML locations | Domain service |
| SKU actually exists | Depends on catalog/database | Product/domain service |
| Customer is active | Depends on account status | Customer/domain service |
| Sender is allowed to order for `customerId` | Depends on authenticated identity and permissions | Security + domain authorization |
| Sufficient inventory stock | Depends on time-varying data | Inventory service / transaction |
| Duplicate `clientOrderId` | Depends on processing history and idempotency | Domain + persistence uniqueness |
| Unit price is not tampered with | Prices must come from a trusted source, not just client input | Pricing service |
| Payment limit | Depends on credit limits, regulations, and policy | Business policy |
| Allowed order status transition | Depends on current status and workflow | Domain state machine |

**Schema-valid does not mean authorized to execute the transaction.** Business validation must rely on **trusted data sources**, especially for pricing, permissions, and state. Do not merely check that internal amounts add up and assume client-supplied prices are authoritative.

### 5.2. Business Validation Can Change Over Time

A request that was completely valid yesterday may be rejected today because inventory ran out or the customer account was locked. That is not necessarily an XSD change, but a **business state change**. The SOAP interface should return business errors with stable codes so the client can distinguish:

- Structurally invalid XML: the client needs to fix the payload.
- Structurally valid order but out of stock: the client can display the reason or pick an alternative action.
- Temporary system error: the client needs to distinguish it from a business error before deciding to retry.

Inventing a new schema error to express out-of-stock or access-denied conditions is discouraged.

## 6. Four Examples on the Same Operation: Classifying Errors by Level

| Case | Well-formed XML? | XSD-valid? | Business-valid? | Where Is the Error Handled? |
|---|---|---|---|---|
| A. Unclosed `items` tag | **No** | Cannot evaluate | Cannot evaluate | XML parser / SOAP message factory |
| B. `quantity=0` | Yes | **No** | Not executed | Schema validator |
| C. `quantity=2`, `unitPrice=15000.00`, `total=35000.00` | Yes | Yes | **No** | Domain service |
| D. `quantity=2`, `unitPrice=15000.00`, `total=30000.00`, valid stock/permissions | Yes | Yes | Yes | Endpoint succeeds |

In the `Business-valid?` column, "Cannot evaluate" or "Not executed" reflects proper design: never invoke a business service to decide on a request that already failed XML or schema checks.

### 6.1. Classifying Errors from Real Messages

Follow this sequence:

1. Did the HTTP request reach the right `MessageDispatcherServlet`?
2. Was the SOAP Envelope parsed with the expected version?
3. Did WS-Security/TLS/authorization pass policy?
4. Does the SOAP Body root QName match the WSDL/XSD?
5. What did the schema validator report? Missing field, wrong type, enum, cardinality, or namespace?
6. Did JAXB/DOM mapping succeed?
7. Which rule caused the domain service to reject it?
8. Does the response or SOAP Fault match the contract and serialize cleanly?

Do not rely solely on HTTP `500` to conclude "Java error" or HTTP `400` to conclude "schema error"; behavior depends on SOAP version, transport, exception resolvers, and gateways.

## 7. The Exact Role of JAXB and Spring OXM

JAXB maps between XML and Java. With `@RequestPayload` and `@ResponsePayload`, Spring-WS can use processors that support JAXB-generated classes; Spring OXM also provides `Jaxb2Marshaller` for SOAP clients and certain processing paths.

**Successful JAXB unmarshalling does not prove the XML is schema-valid.** Certain facets, such as `xs:pattern`, `fractionDigits`, and `minInclusive`, may not be fully enforced unless schema validation is explicitly enabled and configured.

For example, consider a Java class with fields:

```java
private String clientOrderId;
private BigInteger quantity;
private BigDecimal unitPrice;
```

From the Java fields receiving values alone, you cannot conclude that:

- `clientOrderId` matches the pattern `ORD-[0-9]{6}`.
- `quantity` is greater than 0 and within the XSD upper bound.
- `unitPrice` has the required currency attribute.
- `declaredTotal` matches the sum of the lines.
- The client is authorized to place the order.

**Schema validation** handles the structural part; **business validation** handles the domain rules. Configuring `Jaxb2Marshaller#setSchema(...)` in OXM is one option for validating XML at the binding layer, but you must verify **that the Spring-WS endpoint request path actually uses that marshaller**. Do not assume a `Jaxb2Marshaller` bean created for `WebServiceTemplate` automatically validates every server endpoint.

### 7.1. What If JAXB Classes Have Bean Validation Annotations?

You can use `jakarta.validation` (e.g., `@NotBlank`, `@Size`, custom constraints) on Java objects. However:

- Bean Validation **does not replace XML schema validation**, because Java annotations do not cover QNames, XML element order, `xsi:nil`, and the full SOAP wire contract.
- Bean Validation also **does not run automatically** just because annotations exist on a class. You must invoke a validator or integrate an appropriate validation mechanism in the execution path.
- Avoid putting complex business logic directly onto **generated JAXB classes**, as they can be overwritten when regenerating from XSD. Map to domain DTOs and validate in the domain layer instead.

A clean design separates the **contract model** (SOAP/JAXB) from the **domain model** (business logic), with adapter conversions and boundary tests.

## 8. Setting Up XSD Validation in Spring-WS

A Spring Boot application exposing a SOAP endpoint can configure `XsdSchema` and `PayloadValidatingInterceptor`. Below is a Java configuration example.

### 8.1. Declaring the Schema

Assume the XSD is stored at `src/main/resources/xsd/orders.xsd`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersSchemaConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }
}
```

This bean defines how the server loads the XSD. Having an XSD bean in the context **does not mean every request is validated**. You must attach the schema to a validator used in the SOAP processing pipeline.

### 8.2. Registering `PayloadValidatingInterceptor`

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurerAdapter;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class OrdersValidationConfiguration
        extends WsConfigurerAdapter {

    private final XsdSchema ordersSchema;

    public OrdersValidationConfiguration(XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
```

What this means:

- `setValidateRequest(true)`: validates the SOAP **payload inside the Body** when the request passes through the interceptor.
- `setValidateResponse(true)`: validates the SOAP response payload when the response passes through the processing path and corresponding interceptor.
- The schema used must match the **global root elements of both request and response**.
- `@EnableWs`, interceptor registration, and endpoint mappings must reside in the correct Spring ApplicationContext, especially in WAR parent–child setups.
- This interceptor does not automatically verify WS-Security signatures, authorization, business rules, or arbitrary SOAP Headers.

**Note:** where the validation interceptor runs depends on how endpoint mappings and the interceptor chain are configured. Do not treat bean declaration as proof that validation ran. Send a schema-invalid request and verify that the endpoint/service is **not invoked**.

### 8.3. Spring-WS Servlet

If the project does not use Spring Boot's auto-registration, you can register the servlet explicitly:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class OrdersServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

With this example configuration, SOAP POST requests typically go to `/ws` and the WSDL can be published at `/ws/orders.wsdl` if an `orders` WSDL definition bean is configured. Registering the servlet does not automatically generate WSDL or enable validation. If a starter already auto-registers `MessageDispatcherServlet`, do not register a second servlet with the same mapping without checking auto-configuration behavior.

### 8.4. Endpoint Handling Business Logic

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        SubmittedOrder result =
            orderService.submit(toDomainCommand(request));

        SubmitOrderResponse response = new SubmitOrderResponse();
        response.setOrderId(result.orderId());
        response.setAcceptedAt(
            toXmlDateTime(result.acceptedAt()));

        return response;
    }
}
```

This is an **endpoint structural template**, not a standalone compilable Java file: `SubmitOrderRequest`/`SubmitOrderResponse` are generated from the XSD; `toDomainCommand` and `toXmlDateTime` are mapping adapters to implement according to the JAXB model; `OrderApplicationService` and `SubmittedOrder` are application domain types. If XJC generates roots wrapped in `JAXBElement` instead of `@XmlRootElement`, use `ObjectFactory` and matching method signatures.

Key takeaway: **XSD validation can run before the method is invoked**, while domain validation happens inside `orderService.submit(...)`. If the interceptor does not run or is misconfigured, the Java domain should still retain core safety checks, but never treat re-checking a few fields as a substitute for XSD.

## 9. Implementing Business Validation in the Domain Layer

Assuming the XML has been schema-validated and mapped to a domain command:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.List;

public record Money(String currency, BigDecimal amount) {}

public record OrderLine(
    String sku,
    BigInteger quantity,
    Money unitPrice
) {}

public record SubmitOrderCommand(
    String clientOrderId,
    String customerId,
    List<OrderLine> lines,
    Money declaredTotal
) {}
```

### 9.1. Validating Currency and Total Amount

```java
import java.math.BigDecimal;

public final class OrderBusinessValidator {

    public void validate(SubmitOrderCommand cmd) {
        if (cmd.lines() == null || cmd.lines().isEmpty()) {
            throw new OrderRuleViolation(
                "ORDER_EMPTY", "Order must have at least one item");
        }

        String totalCurrency = cmd.declaredTotal().currency();
        BigDecimal computedTotal = BigDecimal.ZERO;

        for (OrderLine line : cmd.lines()) {
            if (line.quantity() == null
                    || line.quantity().signum() <= 0) {
                throw new OrderRuleViolation(
                    "INVALID_QUANTITY", "Quantity must be positive");
            }
            if (!totalCurrency.equals(line.unitPrice().currency())) {
                throw new OrderRuleViolation(
                    "CURRENCY_MISMATCH", "Currencies do not match");
            }
            computedTotal = computedTotal.add(
                line.unitPrice().amount()
                    .multiply(new BigDecimal(line.quantity())));
        }

        if (computedTotal.compareTo(cmd.declaredTotal().amount()) != 0) {
            throw new OrderRuleViolation(
                "TOTAL_MISMATCH", "Declared total differs from items");
        }
    }
}
```

The example assumes `OrderRuleViolation` is a custom domain runtime exception taking `code` and `message`. Production usage requires non-null and size-limit validation for all fields, currency/scale policies, and error mapping. The snippet above only illustrates **cross-field rules**; it must not be treated as a complete monetary calculation library.

Why use `BigDecimal`?

- `xs:decimal` typically maps to `BigDecimal` to preserve exact decimal values.
- `double`/`float` suffer from binary representation errors and are unsuitable as the sole basis for monetary amounts.
- `compareTo(...) == 0` compares **numeric value** without requiring identical scale. If the domain enforces precision/rounding rules, check them explicitly per currency.
- Never auto-round to mask bad input: rounding must follow the contract and accounting policies.

In practice, unit prices must also be verified against the server's **trusted price list** along with discounts and taxes, rather than accepting arbitrary client-supplied unit prices simply because the internal sum matches.

### 9.2. Checks Dependent on System State

```java
public SubmittedOrder submit(SubmitOrderCommand command) {
    businessValidator.validate(command);

    customerPolicy.assertCustomerCanOrder(command.customerId());
    inventoryPolicy.reserveItems(command.lines());
    idempotencyPolicy.assertNotProcessed(command.clientOrderId());

    // Persist and publish events within the designed transaction/flow.
    return persistOrder(command);
}
```

This is **domain flow pseudocode**, not a guarantee that this ordering is safe for every system. Production implementations must handle race conditions, transaction boundaries, concurrent inventory updates, idempotency key uniqueness, and rollback/compensation. For example, "check not duplicate then save" without a database unique constraint or appropriate transaction can still create duplicate orders when two requests arrive concurrently.

Domain validation must also work properly for **non-SOAP entry points**, such as batch jobs or REST APIs sharing the same service. XSD only protects a specific XML interface; domain invariants belong wherever write paths converge.

## 10. XSD Validation and SOAP Faults

Spring-WS can return SOAP Faults for many error types. Fault classification is part of the integration contract: clients need to know whether to fix the XML, adjust business data, replace credentials, or retry.

### 10.1. Differences Between the Three Error Levels

| Error Type | Example | Nature | Response Guidance |
|---|---|---|---|
| Malformed XML | Mismatched closing tag, undeclared prefix | Unparseable | Request/protocol error; do not run endpoint |
| XSD-invalid | `quantity=0`, missing `currency` | Violates XML contract | SOAP Fault for invalid request |
| Business-invalid | `TOTAL_MISMATCH`, `OUT_OF_STOCK` | Valid XML, rejected transaction | Business SOAP Fault or error response per WSDL |
| System error | Database timeout, internal mapping error | Server failed to process | Server SOAP Fault, do not expose stack trace |
| Security-invalid | Invalid signature, expired certificate | Untrusted / unauthorized | Block per transport/security policy |

### 10.2. SOAP 1.1 and SOAP 1.2 Differ

In SOAP 1.1, common standard fault codes are:

- `Client`: the incoming message has a client-side error, depending on resolver configuration.
- `Server`: server-side processing failed.
- `VersionMismatch`: inappropriate Envelope namespace/version.
- `MustUnderstand`: a mandatory header was not processed.

SOAP 1.2 uses a different fault code system, such as `Sender` and `Receiver` instead of `Client`/`Server`, and has a different Fault structure. **Do not hardcode SOAP 1.1 fault XML when the service uses SOAP 1.2.**

Specific HTTP status codes are influenced by the SOAP binding, SOAP fault mapping, servlet/container, gateway, and integration conventions. Do not enforce a blanket rule like "all business validation errors always return HTTP 400" without checking the SOAP specification and active contract.

### 10.3. Contract-First Typed Faults

If the WSDL publishes a `wsdl:fault` with an XML detail defined in XSD, construct the SOAP fault detail with the **exact element QName and schema**. For example, a business error might use:

```xml
<ord:BusinessFault xmlns:ord="https://example.org/orders/v1">
  <ord:code>TOTAL_MISMATCH</ord:code>
  <ord:message>Declared total does not match the order lines</ord:message>
</ord:BusinessFault>
```

This is only an **illustrative fault detail fragment**. To use it as a real contract, you must declare `BusinessFault` in the XSD along with the corresponding `wsdl:fault`/SOAP fault binding, and configure an exception resolver that produces the matching detail. **Do not** embed this fragment into an approved WSDL without going through contract change control.

Spring-WS provides exception resolvers such as `SoapFaultAnnotationExceptionResolver`, `SoapFaultMappingExceptionResolver`, or custom resolvers to map exceptions to SOAP Faults. The choice and configuration must be verified against the Spring-WS version in use. A validation interceptor can generate faults for XSD errors before the endpoint runs; a domain exception mapper handles business errors after the endpoint is invoked.

### 10.4. Do Not Leak Sensitive Data

Never return to the client:

- Java stack traces or internal XSD file paths.
- SQL statements, credentials, database hosts, or keys/certificates.
- Full SOAP requests containing personal information.
- Authentication details of other customers.
- Internal authorization details or security check results that help an attacker probe the system.

Responses should include a stable business error code, a safe message, and an approved correlation ID if applicable. Internal logs may record more detail but must still be redacted and access-controlled.

## 11. Testing XSD Independently of the Server

Before running Spring-WS, test the XSD and XML fixtures using JAXP `SchemaFactory`/`Validator`. This isolates **XML contract errors** from servlet, endpoint mapping, or business service issues.

### 11.1. Java Example Using JAXP

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class XmlSchemaChecker {

    public static void validate(File schemaFile, File xmlFile)
            throws Exception {

        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Schema schema = factory.newSchema(schemaFile);
        Validator validator = schema.newValidator();

        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new StreamSource(xmlFile));
    }
}
```

Here, `schemaFile` is the approved XSD, and `xmlFile` should be an **XML payload whose global root is declared by the XSD** (e.g., `SubmitOrderRequest`), not the entire SOAP Envelope if the schema does not define the Envelope.

When `Validator#validate(...)` encounters invalid data, it can throw `SAXParseException` or an appropriate validation exception. In tests, assert that *invalid test cases are rejected*, avoiding brittle assertions tied to the exact wording of a particular parser's error message.

### 11.2. Schema Import/Include and Resource Resolution

The sample uses a single self-contained XSD. Real contracts may include:

```xml
<xs:import namespace="https://example.org/common/v1"
           schemaLocation="common.xsd"/>
```

When external schema access is disabled via `ACCESS_EXTERNAL_SCHEMA=""`, resolve imports/includes using a **trusted resource resolver or XML catalog**. Do not enable arbitrary schema fetching from the internet just to make tests pass quickly; doing so introduces network dependencies and risks reading unintended resources.

If the WSDL is already signed off, imported XSDs are also part of the contract bundle requiring version and checksum management. Uncontrolled XSD changes on the classpath can also make the server accept payloads different from what clients expect.

### 11.3. A Single Well-Formed XML File Is Not an Adequate Fixture

Good test suites need at least three kinds of fixtures:

- **Malformed XML:** the parser must reject it; the schema validator need not be called.
- **Well-formed, XSD-invalid:** the parser accepts it; the validator rejects it.
- **Well-formed, XSD-valid, business-invalid:** the validator accepts it; the domain validator rejects it.

If tests only cover valid XML, it is difficult to prove that the validation interceptor is actually enabled.

## 12. Testing with MockWebServiceClient

Spring-WS provides `MockWebServiceClient` to send requests through the Spring-WS pipeline inside an ApplicationContext test without starting an HTTP server. It is useful for proving that **XSD-invalid requests are blocked before reaching the domain service**.

### 12.1. Testing the Happy Path

This illustrative example uses Spring Boot/JUnit 5 and `spring-ws-test`. To avoid depending on a dynamically generated `acceptedAt` timestamp, the example only verifies that a valid request **does not produce a SOAP Fault**; add dedicated assertions for the response payload against the XSD and business fields.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

@SpringBootTest
class SubmitOrderEndpointTest {

    @Autowired
    ApplicationContext context;

    @Test
    void validOrderIsAccepted() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        String request = """
            <ord:SubmitOrderRequest xmlns:ord="https://example.org/orders/v1">
              <ord:clientOrderId>ORD-000123</ord:clientOrderId>
              <ord:customerId>CUST-01</ord:customerId>
              <ord:items>
                <ord:item>
                  <ord:sku>BOOK-101</ord:sku>
                  <ord:quantity>2</ord:quantity>
                  <ord:unitPrice currency="VND">15000.00</ord:unitPrice>
                </ord:item>
              </ord:items>
              <ord:declaredTotal currency="VND">30000.00</ord:declaredTotal>
            </ord:SubmitOrderRequest>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
              .andExpect(noFault());
    }
}
```

This is only a **smoke test**: add a service fixture, matchers/assertions verifying the QName and contents of `SubmitOrderResponse`, and response XSD validation. `noFault()` alone does not prove the response conforms to the contract.

### 12.2. More Meaningful Negative Tests

Configure a fake/mocked `OrdersService` with an invocation counter. Send `quantity=0` while keeping the rest of the XML payload valid. Verify:

1. The SOAP request is rejected by the interceptor/schema validation.
2. The business service is **not invoked**.
3. A SOAP Fault is returned without exposing a stack trace.
4. Correlation IDs and diagnostics align with logging policy.

Similarly, send an XSD-valid request with a total mismatch:

1. The schema validator **accepts** the XML.
2. The endpoint and domain validator are invoked.
3. The domain throws `OrderRuleViolation("TOTAL_MISMATCH", ...)`.
4. The SOAP fault mapper produces a stable business error code.

Thus, the two negative tests verify not only the final outcome, but also distinguish the **execution paths** of XSD errors versus business errors.

### 12.3. HTTP Tests Are Still Needed Outside the Application

`MockWebServiceClient` does not replace testing HTTP/servlet/proxy behavior, `SOAPAction`, SOAP 1.1/1.2 media types, TLS/mTLS, and real WS-Security. Publicly exposed services need tests against real URLs and at least one client from a different stack for cross-system integration.

## 13. Response Validation Matters Too

Most examples emphasize request validation, yet **schema-invalid responses also break clients**:

- The server returns `SubmitOrderResponse` missing the required `orderId`.
- `acceptedAt` has a date format that does not conform to `xs:dateTime`.
- JAXB serializes a different namespace than the WSDL specifies.
- The response returns a new enum value unknown to older client schemas.
- The response SOAP Body has elements in the wrong order.

`PayloadValidatingInterceptor#setValidateResponse(true)` helps catch invalid responses when they pass through the corresponding interceptor. However:

- The XSD must include the **response root** element.
- Validation in production incurs overhead that must be evaluated; never disable test validation for performance and let bugs escape.
- Do not rely on response validation as the sole safeguard of business correctness: a response can be structurally valid while containing wrong state data.
- If a response is invalid, monitor it and return a safe error response rather than emitting an XSD-invalid response to partners.

### 13.1. Client-Side Validation

A Spring-WS SOAP client using `WebServiceTemplate` can use `Jaxb2Marshaller` configured with schema validation at the OXM layer. This helps detect schema-invalid responses from partners, especially when integrating with legacy systems.

However, client-side JAXB schema validation only works if the **active marshaller/unmarshaller is properly configured** and all schema dependencies resolve. Never assume that successfully instantiating a Java object means the SOAP response passed XSD validation.

## 14. XML Security: Even Before Talking About Schemas

### 14.1. Parser Hardening

An XML document can be **well-formed and parser-valid** yet dangerous if DTDs or external entities are processed unchecked. When creating a JAXP parser directly for untrusted input, block XXE:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Which specific features are supported depends on the XML parser/JDK/provider. In systems handling untrusted data, configuration should **fail closed** if a required security setting is unsupported, rather than ignoring the exception and falling back to an insecure parser.

In addition, you should:

- Limit SOAP request size, XML depth, element count, and processing time.
- Manage the approved set of XSDs/WSDLs; never accept client-supplied `xsi:schemaLocation` as an arbitrary schema source.
- Avoid redundant XML parsing passes over the same large payload.
- Do not write unrestricted XML payloads containing live data to logs.
- Handle XML Signature Wrapping properly in WS-Security: do not merely verify that a signature exists, ensure **the content processed by the business endpoint is the signed content protected by policy**.

### 14.2. WS-Security Is Not Schema Validation

An XML request can be schema-valid while having an invalid WS-Security signature, an expired timestamp, a missing token, or an invalid client certificate. Conversely, a validly signed SOAP message does not prove that `quantity` is positive or that the total amount is correct.

Keep responsibilities distinct:

- **Data contract:** XSD.
- **Business logic:** domain rules.
- **Authentication/authorization:** identity, security policies, trusted credentials.
- **Message integrity/confidentiality:** WS-Security signing/encryption, TLS/mTLS.

For real-world ingestion flows, ensure appropriate security checks execute **before** business logic runs and before trusting any value used for authorization decisions.

### 14.3. Preventing Validation Bypass via Incomplete Configuration

Declaring a `PayloadValidatingInterceptor` bean in a Spring context is insufficient if it is not registered with the endpoint mappings handling requests. Especially in WAR deployments with parent/child ApplicationContexts or multiple servlets, inspect the actual pipeline. Placing an XSD file on the classpath does not apply it automatically either.

Use negative tests to detect bypass paths: XSD-invalid requests must never reach the service, and security-invalid requests must never reach sensitive business methods.

## 15. Special Notes on Contract-First SOAP and Schema Evolution

Schema changes can break existing clients even while server code keeps running.

| Change | Risk |
|---|---|
| Adding a required element | Existing clients omitting the field fail validation |
| Changing `minOccurs="0"` to `1` | Turns an optional field into a required one |
| Changing an element to an attribute | Alters wire format and QName |
| Changing `targetNamespace` | Changes root QName; JAXB clients may fail to map |
| Narrowing a pattern or range | Previously valid XML becomes invalid |
| Adding an enum value | Clients with statically generated enums may not understand new responses |
| Removing `nillable="true"` | XML sending `xsi:nil` is no longer valid |
| Changing `soap:address` | Does not alter XSD, but can break connectivity |
| Switching SOAP 1.1 to SOAP 1.2 | Changes Envelope, media type, fault, and action |
| Changing a business rule | Can alter request acceptance even when XSD is unchanged |

A change can only be deemed **compatible** after testing with existing clients and integration profiles. Do not look at "adding an optional field" and assume every client accepts the new XML.

In systems using approved XSDs/WSDLs, manage versions, checksums, test fixtures, and sign-offs for every change. If a business rule changes while the XML contract stays the same, still communicate behavioral changes, error codes, and retry/idempotency expectations if partners are affected.

## 16. Three-Level Test Matrix

| # | Data or Scenario | XML Parser | XSD Validator | Domain/Security |
|---|---|---|---|---|
| 1 | Standard request: 2 × 15000.00 = 30000.00 | PASS | PASS | PASS if authorized/in stock |
| 2 | Missing closing tag | FAIL | Not evaluated | Not called |
| 3 | Unescaped `&` character | FAIL | Not evaluated | Not called |
| 4 | Undeclared `ord` prefix | FAIL | Not evaluated | Not called |
| 5 | Wrong SOAP Envelope version | XML parse may PASS | Payload may match XSD | Rejected by SOAP protocol |
| 6 | Wrong business root namespace | PASS | FAIL | Not called |
| 7 | Missing `clientOrderId` | PASS | FAIL | Not called |
| 8 | `clientOrderId=ORD-123` | PASS | FAIL pattern | Not called |
| 9 | `quantity=0` | PASS | FAIL positiveInteger | Not called |
| 10 | `quantity=-1` | PASS | FAIL positiveInteger | Not called |
| 11 | `quantity=1000001` | PASS | FAIL maxInclusive | Not called |
| 12 | `unitPrice=-1.00` | PASS | FAIL minInclusive | Not called |
| 13 | `unitPrice=1.234` | PASS | FAIL fractionDigits | Not called |
| 14 | `currency=EUR` | PASS | FAIL enumeration | Not called |
| 15 | Missing `currency` attribute | PASS | FAIL required attribute | Not called |
| 16 | `ord:currency` instead of `currency` | PASS | FAIL attribute QName | Not called |
| 17 | Empty `items` wrapper | PASS | FAIL required item | Not called |
| 18 | Swapped order of `quantity` and `unitPrice` | PASS | FAIL sequence | Not called |
| 19 | `note` completely absent | PASS | PASS | Depends on business rules |
| 20 | `note xsi:nil="true"` | PASS | PASS | Depends on business rules |
| 21 | `clientOrderId xsi:nil="true"` | PASS | FAIL nillable | Not called |
| 22 | Declared total 35000.00 instead of 30000.00 | PASS | PASS | FAIL TOTAL_MISMATCH |
| 23 | Line currency differs from `declaredTotal` | PASS | PASS | FAIL CURRENCY_MISMATCH |
| 24 | SKU does not exist in catalog | PASS | PASS | Business FAIL |
| 25 | Customer is locked | PASS | PASS | Business FAIL |
| 26 | Duplicate already-processed `clientOrderId` | PASS | PASS | Decided by idempotency/domain |
| 27 | Invalid WS-Security signature | XML may PASS | XSD may PASS | Security FAIL |
| 28 | Unauthorized for `customerId` | PASS | PASS | Authorization FAIL |
| 29 | Response missing `acceptedAt` | PASS | FAIL response XSD | Do not emit invalid response |
| 30 | WSDL/XSD version mismatch with client | XML may PASS | May FAIL | Interoperability test must detect |

### 16.1. Three Negative Tests Must Be Three Distinct Tests

Instead of writing a single `assertThrows(Exception.class)` for all failures, implement:

1. **Parser negative test:** malformed request; assert it does not enter schema/domain layers.
2. **Schema negative test:** `quantity=0`, XML still parses; assert the schema validator rejects it and the service is not invoked.
3. **Business negative test:** wrong total, XSD validator accepts; assert the domain throws business code `TOTAL_MISMATCH` and it maps to the appropriate contract error.

You can add a security negative test proving unauthenticated requests do not reach the domain service regardless of XML validity.

### 16.2. Testing Responses and Faults

Do not test requests alone. Also:

- Validate successful SOAP responses against the `SubmitOrderResponse` global element.
- Validate business fault details against XSD/WSDL if the contract publishes typed faults.
- Verify that SOAP 1.1/1.2 fault codes match the binding.
- Ensure localization/messages do not alter stable error codes.
- Confirm sensitive data is not leaked.
- Verify schema validation reacts properly if a serializer breaks element order or QNames in a response.

## 17. Practice: Designing the Validation Pipeline for `SubmitOrder`

This exercise can be carried out in order:

1. **Create the XSD:** use the schema in section 4; keep the file and sample XML snapshots in version control.
2. **Create sample XMLs:** one valid request, one malformed, one XSD-invalid, and one business-invalid.
3. **Verify with JAXP:** use `SchemaFactory`/`Validator` against the XSD to confirm the outcome of each sample.
4. **Generate JAXB:** generate request/response classes from the XSD; verify root QNames, `ObjectFactory`, and JAXB package.
5. **Create Spring-WS servlet and endpoint:** `@EnableWs`, `@Endpoint`, `@PayloadRoot`, `@RequestPayload`, `@ResponsePayload` in a real context.
6. **Register `PayloadValidatingInterceptor`:** validate requests and responses against the approved schema.
7. **Write `OrderBusinessValidator`:** check matching currencies and total amount, placing pricing/customer/inventory rules into appropriate domain policies.
8. **Configure SOAP Faults:** define codes for schema errors, business errors, and server errors; ensure alignment with typed faults if declared in WSDL.
9. **Test pipeline with MockWebServiceClient:** use a service spy/mock to prove schema-invalid requests never call the domain, while business-invalid requests reach the domain and are rejected.
10. **Test transport:** send binding-compliant SOAP 1.1/1.2 over HTTP, verifying WSDL, SOAPAction, TLS, and gateway behavior.
11. **Test security:** verify invalid signatures/timestamps, invalid certificates, and authorization failures never execute business logic.
12. **Test interoperability:** generate at least one SOAP client on another platform from the WSDL and run the sample XML and fault test suite.

### Self-Check Questions

1. Can well-formed XML missing `quantity` be accepted by the parser? Will the XSD accept it?
2. Why can `quantity=2` and `unitPrice=15000.00` with `declaredTotal=35000.00` be XSD-valid?
3. What validation level does a `Jaxb2Marshaller` successfully unmarshalling a request prove?
4. Do `@Valid` and Jakarta Bean Validation replace XML Schema validation?
5. Why does matching a QName with `@PayloadRoot` not prove the request is valid against the entire XSD?
6. If a `PayloadValidatingInterceptor` bean exists but is not attached to the mapping, which test will catch it?
7. Do a SOAP 1.1 `Client` fault and a SOAP 1.2 `Sender` fault share the same XML representation?
8. Why do duplicate-order errors require idempotency/uniqueness rather than just checking an ID pattern?
9. When is schema validation needed on an external SOAP client, not only on the server?
10. At which layer should a request with a valid signature but a wrong total be rejected?
11. Why does adding assertions in XSD 1.1 still not replace inventory and authorization checks?
12. Why should a verbatim `SAXParseException` or stack trace never be returned to a SOAP consumer?

## 18. Checklist for Production Enterprise Validation

- [ ] Clearly separate **XML parsing**, **XSD validation**, **business validation**, and **security validation**.
- [ ] XSD/WSDL are approved and versioned; global request/response/fault QNames are consistent.
- [ ] XML parser blocks DTD/XXE, enforces payload limits, and never fetches schemas/entities from untrusted sources.
- [ ] Server enables schema validation on the **actual request pipeline in use**, with negative tests proving the interceptor runs.
- [ ] SOAP responses and faults are also validated or tested against XSD/WSDL, not only requests.
- [ ] JAXB context/`ObjectFactory`/`JAXBElement` match root types and the `javax`/`jakarta` version.
- [ ] Domain validation uses trusted sources; never rely solely on client-declared prices or permissions.
- [ ] Monetary calculations use `BigDecimal` with clear currency, scale, and rounding rules.
- [ ] Idempotency, transactions, and race-condition controls are enforced at persistence/infrastructure layers where needed.
- [ ] SOAP Faults classify contract/business/server/security errors per SOAP binding without leaking sensitive data.
- [ ] Test suite covers malformed, XSD-invalid, business-invalid, security-invalid, and happy-path fixtures; the service is not invoked on early-rejected requests.
- [ ] HTTP integration and interoperability tests cover cross-stack clients, WSDL/XSD imports, and certificates.
- [ ] CI detects unexpected changes in XSD/WSDL, schema validation, and published business behavior.

**Remember:** *Well-formed XML* answers **"Can the parser read it?"**; *XSD-valid XML* answers **"Do the structure and datatypes match the contract?"**; *business-valid data* answers **"Is this message allowed to become a valid transaction right now?"**. A robust Spring-WS service verifies all three while enforcing security and returning consistent SOAP Faults.

## 19. References

- [W3C — Extensible Markup Language (XML) 1.0](https://www.w3.org/TR/xml/): well-formedness rules, syntax, entities, and XML structure.
- [W3C — XML Namespaces 1.0](https://www.w3.org/TR/xml-names/): QNames, namespace URIs, and prefix bindings.
- [W3C — XML Schema Part 1: Structures, Second Edition](https://www.w3.org/TR/xmlschema-1/): elements/attributes, sequences, cardinality, nillable, and schema validity.
- [W3C — XML Schema Part 2: Datatypes, Second Edition](https://www.w3.org/TR/xmlschema-2/): simple types, positiveInteger, decimal, enums, regex, and facets.
- [W3C — XML Schema 1.1 Part 1: Structures](https://www.w3.org/TR/xmlschema11-1/): advanced assertions; use only when supported by the validator/toolchain.
- [W3C — Web Services Description Language 1.1](https://www.w3.org/TR/wsdl.html): SOAP message, operation, and binding contracts.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): contract-first, SOAP endpoints, validation, interceptors, faults, and security.
- [Spring Web Services — PayloadValidatingInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html): validation configuration for SOAP requests/responses.
- [Java SE — SchemaFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) and [Validator API](https://docs.oracle.com/en/java/javase/21/docs/api/java.xml/javax/xml/validation/Validator.html): standalone schema validation.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/): XML Schema to Java mapping and marshalling/unmarshalling.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XXE, external entities, and XML parser vulnerabilities.
