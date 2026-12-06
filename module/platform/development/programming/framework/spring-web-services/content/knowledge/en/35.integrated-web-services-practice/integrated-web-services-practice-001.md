# Integrated Practice: Designing XSD and WSDL for Slot Search and Appointment Creation Services

In this lesson, you will design a **contract-first SOAP contract** for an appointment booking system: a partner application searches for available time slots and then creates an appointment. The focus is on defining data with **XML Schema (XSD)**, publishing operations with **WSDL 1.1**, implementing with **Spring Web Services (Spring-WS)**, and verifying interoperability between systems.

This is an integrated practice lesson in the `SPRING_WEB_SERVICES` module. Beyond XSD/WSDL design, the lesson walks through JAXB mapping, endpoints, a SOAP client, SOAP Faults, interceptors, XML/WS-Security message protection, and compatibility testing. The contract example uses SOAP 1.1 with the `document/literal` convention; the Java examples assume Spring Boot 3+, Spring-WS 4+, and the `jakarta.xml.bind` ecosystem. When applying to other versions, verify the corresponding APIs and libraries.

## 1. Problem Statement and Completion Criteria

A clinic management system exposes two operations to partner systems:

1. **`SearchAvailableSlots`**: finds available time slots by service, date, and optional provider.
2. **`CreateAppointment`**: books an appointment for a patient in a discovered time slot.

The booking system must handle cases where two partners select the same slot concurrently, requests are retried due to connection drops, and input data is invalid. The contract must be clear enough for another team to generate a SOAP client solely from the WSDL/XSD without reading the server source code.

| Requirement | Design Rule |
|---|---|
| Search | Return a list of `slot` elements; an empty list means no matching slots are available. |
| Booking | Require `requestId`, `patientRef`, and `slotId`. |
| Double-booking prevention | A slot can have at most one active confirmed appointment; the system enforces this using transactions and data constraints. |
| Request retries | For the same `requestId` and identical payload, return the previous result; the same `requestId` with a different payload is a conflict. |
| Time representation | Search date uses `xs:date`; start/end timestamps use `xs:dateTime` with a time zone (UTC is recommended on the wire). |
| Contract versioning | The `https://example.org/appointments/v1` namespace is fixed for version v1. |
| Business errors | Use SOAP Faults with a `detail` element containing a structured error code. |
| Security | Protect transport with TLS; use authentication, XML signatures, or WS-Security when required by integration policy. |

### Distinguishing Search from Reservation

Search results are a **snapshot of state at lookup time**. When `CreateAppointment` is sent, the slot may have just been booked by another party. Therefore, search results cannot be treated as a guarantee of availability. The appointment creation operation always re-verifies slot availability inside an atomic transaction.

```mermaid
sequenceDiagram
    participant Client as Partner SOAP client
    participant WS as Spring-WS endpoint
    participant App as Appointment service
    participant DB as Database
    Client->>WS: SearchAvailableSlotsRequest
    WS->>App: Find available slots
    App->>DB: Read slots
    DB-->>App: Slot list
    WS-->>Client: SearchAvailableSlotsResponse
    Client->>WS: CreateAppointmentRequest(requestId, slotId)
    WS->>App: Verify and book appointment
    App->>DB: Transaction + unique slot check
    alt Booking succeeds
        DB-->>App: appointmentId
        WS-->>Client: CreateAppointmentResponse
    else Slot already taken
        DB-->>App: Conflict
        WS-->>Client: SOAP Fault: SLOT_TAKEN
    end
```

## 2. Designing Messages Before Writing Java

Apply the rule of **one global XML element per request, response, and fault**. The element name is what `@PayloadRoot` in Spring-WS matches on.

| Global Element | Key Fields | Meaning |
|---|---|---|
| `SearchAvailableSlotsRequest` | `serviceCode`, `date`, `providerId?` | Search slots by service, date, and optional provider. |
| `SearchAvailableSlotsResponse` | `slot*` | List of `slot` elements, which may be empty. |
| `CreateAppointmentRequest` | `requestId`, `patientRef`, `slotId`, `note?` | Create an appointment with an idempotency key against duplicate submissions. |
| `CreateAppointmentResponse` | `appointmentId`, `status`, `slotId`, `createdAt` | Confirmed appointment booking result. |
| `ServiceFault` | `code`, `message`, `correlationId?` | Structured error details carried inside a SOAP Fault. |

The `?` marker means an optional element (`minOccurs="0"`), and `*` means zero or more occurrences. Identifiers `slotId` and `patientRef` are system reference IDs and do not contain medical records or patient names.

### 2.1. File `src/main/resources/xsd/appointments.xsd`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/appointments/v1"
    targetNamespace="https://example.org/appointments/v1"
    elementFormDefault="qualified">

    <xs:simpleType name="CodeType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="AppointmentStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CONFIRMED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="FaultCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="INVALID_REQUEST"/>
            <xs:enumeration value="SLOT_NOT_FOUND"/>
            <xs:enumeration value="SLOT_TAKEN"/>
            <xs:enumeration value="REQUEST_ID_CONFLICT"/>
            <xs:enumeration value="UNAUTHORIZED"/>
            <xs:enumeration value="INTERNAL_ERROR"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="SlotType">
        <xs:sequence>
            <xs:element name="slotId" type="tns:CodeType"/>
            <xs:element name="providerId" type="tns:CodeType"/>
            <xs:element name="startTime" type="xs:dateTime"/>
            <xs:element name="endTime" type="xs:dateTime"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="SearchAvailableSlotsRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="serviceCode" type="tns:CodeType"/>
                <xs:element name="date" type="xs:date"/>
                <xs:element name="providerId" type="tns:CodeType"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SearchAvailableSlotsResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="slot" type="tns:SlotType"
                            minOccurs="0" maxOccurs="unbounded"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateAppointmentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="tns:CodeType"/>
                <xs:element name="patientRef" type="tns:CodeType"/>
                <xs:element name="slotId" type="tns:CodeType"/>
                <xs:element name="note" minOccurs="0">
                    <xs:simpleType>
                        <xs:restriction base="xs:string">
                            <xs:maxLength value="300"/>
                        </xs:restriction>
                    </xs:simpleType>
                </xs:element>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateAppointmentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="appointmentId" type="tns:CodeType"/>
                <xs:element name="status"
                            type="tns:AppointmentStatusType"/>
                <xs:element name="slotId" type="tns:CodeType"/>
                <xs:element name="createdAt" type="xs:dateTime"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="ServiceFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="tns:FaultCodeType"/>
                <xs:element name="message" type="xs:string"/>
                <xs:element name="correlationId" type="tns:CodeType"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

**Why use this structure?**

- `elementFormDefault="qualified"` forces child elements to belong to the same namespace, avoiding name collisions during integration.
- `xs:sequence` locks the order of elements in XML. Changing the order can make a payload invalid even if all fields are present.
- `minOccurs="0"` indicates an optional element; `maxOccurs="unbounded"` represents a list. When `minOccurs` is omitted, it defaults to 1.
- `CodeType` constrains the format of an identifier, but **does not** verify whether a provider or patient ID actually exists. That check belongs to business logic.
- XSD 1.0 cannot express cross-field checks such as `startTime < endTime`, whether a slot is still open, the relationship between `slotId` and `serviceCode`, or booking authorization; those rules belong to the application layer.
- `xs:dateTime` permits values without an explicit time zone; therefore, the communication convention must additionally require **always sending `Z` or an offset**, such as `2027-01-15T02:00:00Z`.

## 3. Designing WSDL 1.1 with Document/Literal Style

XSD answers **what valid XML data looks like**. WSDL answers **which operations exist, which messages they accept and return, which protocol they use, and where to send requests**.

Below is the complete WSDL for the example. Each `wsdl:message` references a **global element** in the XSD (`element="tns:..."`), matching the document/literal wrapped style. Both operations share the `ServiceFault` error type.

### 3.1. File `src/main/resources/wsdl/appointments.wsdl`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/appointments/v1"
    name="AppointmentsService"
    targetNamespace="https://example.org/appointments/v1">

    <wsdl:types>
        <xs:schema targetNamespace="https://example.org/appointments/v1">
            <xs:include schemaLocation="appointmentsXsd.xsd"/>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="SearchAvailableSlotsInput">
        <wsdl:part name="parameters"
                   element="tns:SearchAvailableSlotsRequest"/>
    </wsdl:message>
    <wsdl:message name="SearchAvailableSlotsOutput">
        <wsdl:part name="parameters"
                   element="tns:SearchAvailableSlotsResponse"/>
    </wsdl:message>
    <wsdl:message name="CreateAppointmentInput">
        <wsdl:part name="parameters"
                   element="tns:CreateAppointmentRequest"/>
    </wsdl:message>
    <wsdl:message name="CreateAppointmentOutput">
        <wsdl:part name="parameters"
                   element="tns:CreateAppointmentResponse"/>
    </wsdl:message>
    <wsdl:message name="ServiceFaultMessage">
        <wsdl:part name="fault" element="tns:ServiceFault"/>
    </wsdl:message>

    <wsdl:portType name="AppointmentsPortType">
        <wsdl:operation name="SearchAvailableSlots">
            <wsdl:input message="tns:SearchAvailableSlotsInput"/>
            <wsdl:output message="tns:SearchAvailableSlotsOutput"/>
            <wsdl:fault name="ServiceFault"
                        message="tns:ServiceFaultMessage"/>
        </wsdl:operation>
        <wsdl:operation name="CreateAppointment">
            <wsdl:input message="tns:CreateAppointmentInput"/>
            <wsdl:output message="tns:CreateAppointmentOutput"/>
            <wsdl:fault name="ServiceFault"
                        message="tns:ServiceFaultMessage"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="AppointmentsSoap11Binding"
                  type="tns:AppointmentsPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="SearchAvailableSlots">
            <soap:operation
                soapAction="https://example.org/appointments/v1/SearchAvailableSlots"/>
            <wsdl:input><soap:body use="literal"/></wsdl:input>
            <wsdl:output><soap:body use="literal"/></wsdl:output>
            <wsdl:fault name="ServiceFault">
                <soap:fault name="ServiceFault" use="literal"/>
            </wsdl:fault>
        </wsdl:operation>
        <wsdl:operation name="CreateAppointment">
            <soap:operation
                soapAction="https://example.org/appointments/v1/CreateAppointment"/>
            <wsdl:input><soap:body use="literal"/></wsdl:input>
            <wsdl:output><soap:body use="literal"/></wsdl:output>
            <wsdl:fault name="ServiceFault">
                <soap:fault name="ServiceFault" use="literal"/>
            </wsdl:fault>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="AppointmentsService">
        <wsdl:port name="AppointmentsSoap11Port"
                   binding="tns:AppointmentsSoap11Binding">
            <soap:address location="http://localhost:8080/ws"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

| WSDL Component | Role | What to Verify |
|---|---|---|
| `types` | Loads message schemas | The relative URL `appointmentsXsd.xsd` must be reachable from the WSDL location. |
| `message` | Wraps request, response, and fault | Each `part` references an existing `xs:element`. |
| `portType` | Defines the two protocol-independent operations | Operation and message names are consistent. |
| `binding` | SOAP 1.1, HTTP, document/literal | Contains `soap:body use="literal"` and the matching `soap:fault`. |
| `service/port` | Endpoint where clients send requests | `soap:address` is accurate for each environment. |

**Note on SOAP Faults:** Declaring `wsdl:fault` only establishes the contract. At runtime, the server must explicitly translate exceptions into a SOAP Fault and write the `ServiceFault` element into `detail` according to the XSD. Returning only `faultstring` does not fulfill the structured error contract.

### 3.2. Versioning Rules

Within version v1, do not arbitrarily rename elements, change namespaces, reorder `xs:sequence`, alter data types, or change field semantics. Breaking changes should use a new namespace (`/v2`) and publish a separate WSDL v2. Appending an optional field at the end of `xs:sequence` may be compatible with some clients, but must still be tested against clients generated from the older WSDL.

## 4. Publishing WSDL/XSD with Spring-WS

Illustrative project structure:

```text
src/main/java/com/example/appointments/
    SoapWebServiceConfig.java
    AppointmentsEndpoint.java
    AppointmentUseCase.java
    SoapClientConfig.java
src/main/resources/
    xsd/appointments.xsd
    wsdl/appointments.wsdl
```

The application requires `spring-boot-starter-web-services`, a Jakarta-compatible JAXB library, and code generation from XSD. With Maven, you can configure `org.codehaus.mojo:jaxb2-maven-plugin` (goal `xjc`) to generate classes in package `com.example.appointments.contract` from `src/main/resources/xsd/appointments.xsd`. Pin the plugin version compatible with your project's Java/Jakarta JAXB stack and run code generation before compiling endpoints; never edit generated classes manually.

Example Maven configuration for code generation (placed under `build/plugins`):

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>jaxb2-maven-plugin</artifactId>
    <version>3.2.0</version>
    <executions>
        <execution>
            <goals><goal>xjc</goal></goals>
        </execution>
    </executions>
    <configuration>
        <sources>
            <source>src/main/resources/xsd/appointments.xsd</source>
        </sources>
        <packageName>com.example.appointments.contract</packageName>
    </configuration>
</plugin>
```

### 4.1. Registering the Servlet, WSDL, and Schema

```java
package com.example.appointments;

import java.util.List;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class SoapWebServiceConfig implements WsConfigurer {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
            ApplicationContext context) {
        var servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean(name = "appointments")
    public SimpleWsdl11Definition appointmentsWsdl() {
        return new SimpleWsdl11Definition(
                new ClassPathResource("wsdl/appointments.wsdl"));
    }

    @Bean(name = "appointmentsXsd")
    public XsdSchema appointmentsXsd() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/appointments.xsd"));
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        var validator = new PayloadValidatingInterceptor();
        validator.setXsdSchema(appointmentsXsd());
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
```

With the bean names above, the verification endpoints when the application is running are:

- `GET http://localhost:8080/ws/appointments.wsdl` to fetch the WSDL.
- `GET http://localhost:8080/ws/appointmentsXsd.xsd` to fetch the XSD via the servlet.
- `POST http://localhost:8080/ws` to send SOAP messages.

The WSDL references `appointmentsXsd.xsd` relative to the WSDL URL so the client does not need filesystem paths. `setTransformWsdlLocations(true)` rewrites `soap:address` according to the incoming request when serving the WSDL; you still must verify reverse proxy, HTTPS, and forwarded header configurations in deployment environments.

An alternative is generating the WSDL via `DefaultWsdl11Definition` from the XSD. That approach is convenient for simple contracts; this lesson uses a **static WSDL** for explicit control over `soapAction`, `binding`, and `wsdl:fault` declarations. Do not register an auto-generated WSDL bean with the same bean name `appointments`.

### 4.2. Endpoint Routed by Root Element

After JAXB code generation, the code below uses `SearchAvailableSlotsRequest`, `SearchAvailableSlotsResponse`, `CreateAppointmentRequest`, and `CreateAppointmentResponse` from the `contract` package.

```java
package com.example.appointments;

import com.example.appointments.contract.CreateAppointmentRequest;
import com.example.appointments.contract.CreateAppointmentResponse;
import com.example.appointments.contract.SearchAvailableSlotsRequest;
import com.example.appointments.contract.SearchAvailableSlotsResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class AppointmentsEndpoint {
    private static final String NS = "https://example.org/appointments/v1";
    private final AppointmentUseCase useCase;

    public AppointmentsEndpoint(AppointmentUseCase useCase) {
        this.useCase = useCase;
    }

    @PayloadRoot(namespace = NS, localPart = "SearchAvailableSlotsRequest")
    @ResponsePayload
    public SearchAvailableSlotsResponse search(
            @RequestPayload SearchAvailableSlotsRequest request) {
        return useCase.search(request);
    }

    @PayloadRoot(namespace = NS, localPart = "CreateAppointmentRequest")
    @ResponsePayload
    public CreateAppointmentResponse create(
            @RequestPayload CreateAppointmentRequest request) {
        return useCase.create(request);
    }
}
```

Illustrative application service interface:

```java
package com.example.appointments;

import com.example.appointments.contract.*;

public interface AppointmentUseCase {
    SearchAvailableSlotsResponse search(SearchAvailableSlotsRequest request);
    CreateAppointmentResponse create(CreateAppointmentRequest request);
}
```

`AppointmentUseCase` requires an implementing bean (for example `@Service`) for the server to start. The endpoint only handles SOAP mapping; the implementation must convert JAXB types into domain models, query data, and build the response. With this XSD, `xs:date` and `xs:dateTime` are typically mapped by XJC to `XMLGregorianCalendar`: use a consistent converter to `LocalDate`/`Instant`, and write an explicit offset/UTC when returning responses. Avoid coupling repository classes directly to JAXB.

### 4.3. Concurrency-Safe Appointment Creation Logic

This is the required algorithm for `AppointmentUseCase.create`, which must be implemented using a real database and transaction:

```text
BEGIN TRANSACTION
  1. Check if requestId already exists?
     - Yes, equivalent payload: return stored response.
     - Yes, different payload: SOAP Fault REQUEST_ID_CONFLICT.
  2. Validate patientRef and booking authorization.
  3. Look up slotId; if missing: SOAP Fault SLOT_NOT_FOUND.
  4. Claim the slot with locking or INSERT with a UNIQUE constraint
     on slot_id for active appointments.
     - Already taken: SOAP Fault SLOT_TAKEN.
  5. Persist appointment, requestId, payload fingerprint, and response.
COMMIT
Return CreateAppointmentResponse(status=CONFIRMED).
```

Do not rely solely on checking `slot.available == true` in Java because two transactions can read `true` concurrently. You need a **unique constraint in the database**, or an atomic conditional update; catch constraint violations and map them to `SLOT_TAKEN`. Place a `UNIQUE(request_id)` constraint on the idempotency key, accounting for two identical `requestId` requests arriving simultaneously. When cancellations are supported, clearly define what constitutes an active slot reservation so the data constraint models it accurately.

## 5. Sample SOAP Messages

The SOAP Envelope belongs to the SOAP 1.1 namespace; the business payload belongs to the `https://example.org/appointments/v1` namespace. The namespace prefix (`a`) can be renamed without changing semantics.

### 5.1. Searching Available Slots

Request:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:a="https://example.org/appointments/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <a:SearchAvailableSlotsRequest>
            <a:serviceCode>GENERAL_CHECKUP</a:serviceCode>
            <a:date>2027-01-15</a:date>
            <a:providerId>doctor-12</a:providerId>
        </a:SearchAvailableSlotsRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:a="https://example.org/appointments/v1">
    <soapenv:Body>
        <a:SearchAvailableSlotsResponse>
            <a:slot>
                <a:slotId>slot-20270115-0900-12</a:slotId>
                <a:providerId>doctor-12</a:providerId>
                <a:startTime>2027-01-15T02:00:00Z</a:startTime>
                <a:endTime>2027-01-15T02:30:00Z</a:endTime>
            </a:slot>
        </a:SearchAvailableSlotsResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

The example above corresponds to 09:00–09:30 in UTC+07. When no slots match, return `<a:SearchAvailableSlotsResponse/>`; do not synthesize a SOAP Fault for an empty search result.

### 5.2. Creating an Appointment

Request:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:a="https://example.org/appointments/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <a:CreateAppointmentRequest>
            <a:requestId>f7f5c504-43b4-46c9-886c-66e79b44a1aa</a:requestId>
            <a:patientRef>patient-208</a:patientRef>
            <a:slotId>slot-20270115-0900-12</a:slotId>
            <a:note>Routine checkup</a:note>
        </a:CreateAppointmentRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:a="https://example.org/appointments/v1">
    <soapenv:Body>
        <a:CreateAppointmentResponse>
            <a:appointmentId>appt-90021</a:appointmentId>
            <a:status>CONFIRMED</a:status>
            <a:slotId>slot-20270115-0900-12</a:slotId>
            <a:createdAt>2027-01-14T10:20:00Z</a:createdAt>
        </a:CreateAppointmentResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

On a development machine, you can save the search request as `search-request.xml` and send it:

```bash
curl -i http://localhost:8080/ws \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "https://example.org/appointments/v1/SearchAvailableSlots"' \
  --data-binary @search-request.xml
```

For `CreateAppointment`, swap `SOAPAction` and the XML file accordingly. If the environment requires authentication or WS-Security signatures, the HTTP message must also satisfy that policy.

## 6. Java SOAP Client with WebServiceTemplate

`WebServiceTemplate` sends a JAXB element as the SOAP payload. In Spring-WS, `Jaxb2Marshaller` handles Java ⇄ XML conversion.

```java
package com.example.appointments;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfig {

    @Bean
    public Jaxb2Marshaller appointmentMarshaller() {
        var marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.appointments.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate appointmentsTemplate(
            Jaxb2Marshaller appointmentMarshaller) {
        var template = new WebServiceTemplate();
        template.setMarshaller(appointmentMarshaller);
        template.setUnmarshaller(appointmentMarshaller);
        template.setDefaultUri("http://localhost:8080/ws");
        return template;
    }
}
```

Example invocation:

```java
var request = new CreateAppointmentRequest();
request.setRequestId("f7f5c504-43b4-46c9-886c-66e79b44a1aa");
request.setPatientRef("patient-208");
request.setSlotId("slot-20270115-0900-12");

var response = (CreateAppointmentResponse) appointmentsTemplate
    .marshalSendAndReceive(
        request,
        new SoapActionCallback(
            "https://example.org/appointments/v1/CreateAppointment"));
```

This snippet assumes `appointmentsTemplate` is injected into the client class and `CreateAppointmentRequest`, `CreateAppointmentResponse`, and `SoapActionCallback` are imported. If XJC generates `JAXBElement` instead of a class annotated with `@XmlRootElement`, use the XJC-generated `ObjectFactory` to wrap the root element before marshalling.

When configuring retries at the HTTP/client layer, **keep the same `requestId` for the same booking attempt**. Generating a new `requestId` on each retry could create two separate appointments, defeating idempotency. Configure connect/read timeouts, log a correlation ID, and handle `SoapFaultClientException` separately from connection errors.

## 7. SOAP Faults, Validation, and Security

### 7.1. Standardizing Error Codes

| Scenario | Business Code in `ServiceFault` | Client Action |
|---|---|---|
| Missing field, invalid format, or wrong XML order | `INVALID_REQUEST` | Fix the payload before retrying. |
| Unknown `slotId` | `SLOT_NOT_FOUND` | Search again. |
| Slot was just booked | `SLOT_TAKEN` | Search for another slot. |
| Same `requestId` with different data | `REQUEST_ID_CONFLICT` | Inspect idempotency key management. |
| Insufficient permissions | `UNAUTHORIZED` | Check identity/policy. |
| Unexpected server error | `INTERNAL_ERROR` | Record correlation ID; retry in a controlled manner. |

Example SOAP 1.1 Fault when two parties select the same slot:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:a="https://example.org/appointments/v1">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Slot is no longer available</faultstring>
            <detail>
                <a:ServiceFault>
                    <a:code>SLOT_TAKEN</a:code>
                    <a:message>Please search for another time slot</a:message>
                    <a:correlationId>corr-7d331b2a</a:correlationId>
                </a:ServiceFault>
            </detail>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
```

In Spring-WS, you can implement `AbstractSoapFaultDefinitionExceptionResolver` or a suitable resolver to map business exceptions to SOAP Faults and add the `ServiceFault` element to `SoapFaultDetail` using the namespace-qualified QName. Test **the `faultcode`, `faultstring`, `detail`, and actual HTTP status code**; simply annotating exceptions with `@SoapFault` is usually insufficient to produce the structured `detail` declared in the WSDL. For schema errors, `PayloadValidatingInterceptor` may return validation errors using its own mechanism; if all errors must share `ServiceFault`, standardize payload validation error handling and test against your active SOAP stack.

Never include stack traces, SQL queries, secret keys, medical record contents, or detailed personal data in `faultstring` or logs. Use `correlationId` to look up internal logs.

### 7.2. Defense Layers to Consider in Enterprise Integration

- **TLS/HTTPS**: protects the transport channel; if the partner requires mutual authentication, configure mTLS and certificate trust policies.
- **WS-Security**: use `Wss4jSecurityInterceptor` or a compatible solution to verify UsernameToken/signatures, timestamps, and message encryption when required by the contract; agree on and publish the policy with partners before interoperability testing.
- **Certificates**: manage keystores/truststores, certificate chains, expiration dates, key rotation, and signing algorithms. Never commit private keys to the repository or examples.
- **Replay protection**: validate timestamps/nonces per WS-Security policy; the `requestId` key prevents duplicate appointment creation at the business layer, but does not replace security-layer authentication or replay protection.
- **XML safety**: disable DTDs/external entities (XXE), restrict XInclude, and bound payload size, XML depth, and processing time; verify XML Signature Wrapping defenses when signatures are used.
- **Validation**: perform XSD validation on requests/responses, enforce authorization on `patientRef`, and guarantee idempotency and transactions in the service/repository layers.

Specific WS-Security options and algorithms depend on client policy, WSS4J version, and compatibility requirements. Do not assume legacy SOAP clients accept the exact same signature configuration.

## 8. Contract and Interoperability Test Plan

Set up an environment with minimal seed data: one service `GENERAL_CHECKUP`, provider `doctor-12`, two slots on `2027-01-15`, and patient `patient-208`. Execute tests from a real client or standalone SOAP tool in addition to server-side unit tests.

| Test ID | Input / Scenario | Expected Result |
|---|---|---|
| CT-01 | Fetch `/ws/appointments.wsdl` and `/ws/appointmentsXsd.xsd` | HTTP succeeds; WSDL references a valid schema and exposes both operations. |
| CT-02 | Search a date with slots | XML matches XSD, returns slots, and `startTime < endTime`. |
| CT-03 | Search a date without slots | Valid empty `SearchAvailableSlotsResponse`, no Fault produced. |
| CT-04 | Request missing `serviceCode` or with reordered elements | Rejected by schema validation. |
| CT-05 | Valid booking creation | `CONFIRMED`, unique `appointmentId`, persisted in DB. |
| CT-06 | Resend identical request with the same `requestId` | Same appointment result; no second record created. |
| CT-07 | Same `requestId` with a different `slotId` | `REQUEST_ID_CONFLICT` Fault. |
| CT-08 | Two concurrent clients booking the same `slotId` | Exactly one succeeds; the other receives `SLOT_TAKEN`. |
| CT-09 | Non-existent slot or insufficient permissions | Corresponding Fault; no sensitive data leaked. |
| CT-10 | Expired certificate, tampered signature, stale timestamp | Rejected according to the published security policy. |
| CT-11 | Client auto-generated from WSDL on a second tool | Invokes both operations and decodes SOAP Fault `detail`. |

### 8.1. Practical Verification Order

1. Use an XML Schema validator to verify payloads **inside the SOAP Body**. Do not validate the entire SOAP Envelope directly against `appointments.xsd` because the Envelope belongs to a different namespace.
2. Download the WSDL and follow the `appointmentsXsd.xsd` URL to confirm `xs:include` resolves; validate the WSDL with a SOAP/WSDL tool.
3. Generate a client from the WSDL (`wsimport` or a compatible Jakarta/JAX-WS tool; newer Java environments may require extra tooling) and test calling the server.
4. Run endpoint integration tests with `MockWebServiceClient`/`spring-ws-test` to check payloads, validation errors, and SOAP Fault structure.
5. Run concurrency tests against a real database and verify slot/requestId constraints inside transactions.
6. Run HTTPS/mTLS/WS-Security tests with the actual partner or their toolset; archive redacted sample messages and interoperability results.

A schema-valid XML response is **not enough** to declare the system correct: you must specifically test concurrent transactions, idempotency consistency, fault mapping, and security policies.

## 9. Implementation Exercise and Acceptance Criteria

Implement the following steps sequentially in a dedicated Spring Boot project:

1. **Freeze the v1 contract**: store the XSD/WSDL in `src/main/resources`, and verify namespaces, element names, `wsdl:message` definitions, and `soapAction` values.
2. **Generate JAXB classes and build the endpoint**: implement the two `@PayloadRoot` methods and enable `PayloadValidatingInterceptor` for requests and responses.
3. **Start with stub data, then switch to a database**: create slots with explicit time zones, and implement `SearchAvailableSlots` along with transactions and unique constraints for `CreateAppointment`.
4. **Standardize errors**: add a resolver that returns SOAP Faults with `ServiceFault` using the proper namespace and fault type; sanitize error messages and logs.
5. **Write a partner SOAP client**: marshal/unmarshal via `WebServiceTemplate`, set timeouts, and implement retries using a stable `requestId`.
6. **Contract and interoperability testing**: complete at least CT-01 through CT-09; add CT-10/11 in an integration environment with matching security policies and client tools.

**Deliverables:** XSD, WSDL, Spring-WS configuration, endpoint/service, sample SOAP client, sample request/response/Fault messages, and a test report (especially for concurrent requests targeting the same slot). An evaluator should be able to read the WSDL/XSD, generate a client, and invoke the service without inspecting server source code.

### Self-Check Questions

1. Why must the local part in `@PayloadRoot` match the XML request element, even though it does not necessarily have to match the `wsdl:operation` name?
2. Why does `SearchAvailableSlotsResponse` allow zero `slot` elements, whereas `CreateAppointmentResponse` requires `appointmentId`?
3. Why are both `UNIQUE(slot_id)`/transactions and `requestId` needed, and how do these two mechanisms prevent different classes of errors?
4. When the WSDL loads but a client fails code generation, in what order would you inspect namespaces, `xs:include`, and the XSD URL?
5. If a client only reads `faultstring` and ignores `ServiceFault/code`, what issues arise when handling `SLOT_TAKEN` and `INVALID_REQUEST`?
6. Why can changing `xs:sequence` or the namespace break already-released clients even when business data remains unchanged?

**Acceptance outcome:** a SOAP contract with well-defined data, resolvable WSDL/XSD, two working operations, structured Faults, database-level double-booking prevention, and interoperability test evidence. This forms the foundation for extending SOAP integrations with interceptors, XML security, WS-Security, and certificates in enterprise systems.
