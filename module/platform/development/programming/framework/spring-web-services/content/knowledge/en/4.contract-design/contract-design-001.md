# Identifying Business Operations and Service Boundaries

## 1. Why Define Boundaries Before Writing XSD/WSDL?

In enterprise SOAP integration, an easy question to ask is: *"How many operations does the system need in the WSDL?"* If answered by listing Java methods, database tables, or internal APIs, the development team can produce a hard-to-understand contract and force partners to depend on implementation details.

For example, a partner wants to place an order into an ERP system. To fulfill the request, the internal system may have to verify the customer, check inventory, save the order, send a payment request, and forward information to the warehouse. If you expose `checkCustomer`, `reserveInventory`, `insertOrder`, `updateStatus`, and `createShipment` one by one to the partner, the partner has to orchestrate the steps themselves and handle cases where a step fails. Every change in internal workflow risks breaking the integration.

Good contract design usually starts with the **business intent and outcome the consumer needs**, and only then defines **responsibility boundaries**, **public operations**, **XML data**, **errors**, and **implementation**.

In the **SPRING_WEB_SERVICES** module, this approach is the foundation of **contract-first**: designing XSD/WSDL from the interaction needs between systems, then using Spring Web Services to build SOAP endpoints, SOAP clients, and JAXB mappings. Concerns such as SOAP Faults, interceptors, WS-Security, certificates, and interoperability testing must be considered right when defining the contract, because they directly affect the service's promise to partners.

**After this lesson, you will be able to:**

- Identify the business capabilities a SOAP service provides, along with the data and systems it is responsible for.
- Translate a business process into an appropriate set of WSDL operations, distinguishing commands from queries.
- Specify preconditions, postconditions, outcome states, errors, idempotency, and consistency requirements for each operation.
- Map the operation model to XSD/WSDL and Spring-WS without exposing database models or internal methods.
- Evaluate boundary choices through examples and a contract testing criteria suite.

## 2. Distinguishing Business Capability, Service Boundary, and SOAP Operation

The following three layers of concepts are related, though not synonymous:

| Concept | Core Question | Example |
|---|---|---|
| **Business capability** | What business outcome is the system responsible for? | Receiving and tracking orders from partners. |
| **Service boundary** | Which part belongs to this service's responsibility, decision authority, and data? | Order Service manages the order lifecycle; coordinates internally with inventory and payment. |
| **Public operation** | Which behaviors are external callers allowed to invoke or query? | `SubmitOrder`, `GetOrderStatus`, `RequestOrderCancellation`. |

A **service boundary** can be understood as the scope within which a service promises to deliver an outcome and takes responsibility when that outcome changes or fails. A good boundary enables consumers to use a stable "business language" even when backing applications or database tables are replaced.

A **SOAP operation** is an operation published in the WSDL; it has a name, input/output messages, a binding, and optionally fault messages. A single service can publish multiple operations related to the same capability; *there is no need to create one service/microservice per operation*.

In WSDL 1.1, `portType` groups operations at the logical interface level; `binding` describes how those operations are transmitted/represented using SOAP and a transport protocol; `service/port` publishes the concrete endpoint address. XSD describes the structure, types, and namespace of the XML payload. These components describe the **integration contract**, and do not dictate the internal deployment architecture.

## 3. Running Example: Partner Ordering into an ERP

Suppose a company has:

- **B2B Partner:** submits order requests, retrieves status, and requests order cancellations.
- **Order Management:** owns orders and their lifecycle states.
- **Inventory:** owns stock availability data and stock reservation capability.
- **Payment:** processes authorization/payment according to policy.
- **Fulfillment:** coordinates packing and shipping.

The partner only cares about: "Was my request received?", "What state is the order in?", "Can I request a cancellation?". The partner should not have to know which database stores the order, how many tables the inventory system has, or when Order Management switches from synchronous processing to a message queue.

### 3.1. Boundaries Should Orient Around Business Outcomes

```mermaid
flowchart LR
    P["B2B Partner"] -->|SOAP: SubmitOrder / GetOrderStatus / RequestOrderCancellation| S["PartnerOrderService<br/>Integration Boundary"]
    S --> A["Order Management<br/>Owner of Order Lifecycle"]
    A --> I["Inventory<br/>Stock Management"]
    A --> T["Payment<br/>Payment"]
    A --> F["Fulfillment<br/>Delivery Processing"]
```

In the diagram, `PartnerOrderService` is the **public contract**; internally it can be a Spring-WS adapter, an orchestration application, or a façade layer in front of legacy systems. The diagram does not claim that each box must be a separate microservice.

An alternative design that lets the partner call `ValidateCustomer` → `ReserveStock` → `AuthorizePayment` → `CreateOrder` sequentially forces the partner to absorb intermediate risks: stock is reserved successfully but order creation fails, or the order is created but the response connection drops. Those risks should be handled at the **boundary that owns the process**, via internal transactions when feasible or via workflow/compensation when the process spans multiple systems.

### 3.2. Boundaries Must Identify the System with Decision Authority

A SOAP adapter does not automatically become the owner of all the data it forwards. For example:

| Data/Decision | Authoritative Source | Partner Contract Promise |
|---|---|---|
| Order ID and order state | Order Management | Provides `orderId` and stable states per published rules. |
| Available inventory quantity | Inventory | Order Service confirms orders per policy; does not expose raw internal inventory if that is not its capability. |
| Payment status | Payment | If exposed, must clearly define the business meaning of the status and the authoritative source. |
| Order access rights per partner | Organizational access policy and data owner | Does not allow reading/canceling orders belonging to other partners. |
| Resubmission request ID (`clientRequestId`) | PartnerOrderService or delegated idempotency handler | A request is identified consistently when the client retries. |

If an operation combines data from multiple systems, it must state clearly **who is responsible for orchestration**, when data is read, and to what extent consistency is guaranteed. Do not label data "real-time" when results can lag due to replication or queues.

## 4. How to Discover Business Operations

Do not start from a list of methods in code. Start from consumer needs:

1. **Identify actors and goals.** Who calls the service? What outcome does the partner want to achieve?
2. **List business events and scenarios.** Submitting a new order, checking progress, requesting cancellation, receiving a rejection, retrying after a timeout.
3. **Separate state-changing commands from read-only queries.** Which requests have side effects? Which requests only return information?
4. **Choose responsibility boundaries.** Which system has decision authority for the outcome and maintains business invariants?
5. **Group technical steps into business actions.** For example, `SubmitOrder` may include validation, persisting the request, and initiating an internal workflow.
6. **Define success/failure semantics before designing fields.** Does success mean the request was received, stock was confirmed, or goods were delivered?
7. **Review with contract consumers.** Is the request expressed clearly enough for another engineering team to write a client without asking about internal details?

### 4.1. From User Story to Operation

| Partner Need | Suitable Operation | Why |
|---|---|---|
| "I want to submit an order and get a tracking ID." | `SubmitOrder` | A single business request, hiding internal steps. |
| "I want to know the processing outcome of a submitted order." | `GetOrderStatus` | Clear-purpose query, safe to call repeatedly. |
| "I want to request cancellation of an unshipped order." | `RequestOrderCancellation` | Reflects cancellation intent; response must distinguish *request received* from *successfully canceled*. |
| "I want to directly edit the order's `status` column." | Do not expose `UpdateOrderStatus` to partners | Status is a business invariant owned by Order Management, not an arbitrary writable attribute. |
| "I want to delete all old order records." | Do not automatically expose `DeleteOrder` | Requests must go through retention/compliance policies; DB deletion is not an integration equivalent of order cancellation. |

Operation names should follow **business verb + noun**: `SubmitOrder`, `ConfirmShipment`, `GetInvoiceStatus`. A name like `ExecuteProcess` or `UpdateRecord` does not tell the client what is actually committed.

### 4.2. Operations as Commands vs. Queries

A **Command** asks the system to perform a change or start a process that may change state. `SubmitOrder` and `RequestOrderCancellation` are commands.

A **Query** reads data without intentionally modifying business state. `GetOrderStatus` is a query. Querying may still produce internal logs, metrics, or cache entries, but should not alter order state.

This distinction helps determine retry, authorization, timeout, and idempotency policies:

- Queries can usually be retried after transport errors, though load limits and authorization still apply.
- Commands must have rules to detect duplicate requests, because the client cannot know whether the server executed them after a timeout.
- A command returning `RECEIVED` does not mean the entire workflow completed synchronously.

Do not interpret command/query as a requirement to implement CQRS with two separate systems or two databases. First and foremost, this is a way to classify **contract semantics**.

## 5. Establishing an Operation Catalogue Before Writing Schemas

For `PartnerOrderService`, we can finalize three operations:

| Operation | Kind | Key Business Input | Promised Output | Side Effects | Idempotency/Retry |
|---|---|---|---|---|---|
| `SubmitOrder` | Command | Partner's unique request ID, order reference, line items | Order ID and receipt status | Creates or accepts order; starts processing | Must define idempotency by partner + request ID. |
| `GetOrderStatus` | Query | Order ID | Current status and update timestamp | No intentional business state change | Can be retried with rate/backoff control. |
| `RequestOrderCancellation` | Command | Order ID, cancellation request ID, optional reason | Cancellation request status | Initiates/records cancellation process | Must define behavior for duplicate requests. |

This is a **preliminary contract catalogue**. To turn it into a usable XSD/WSDL, the design team must write concrete semantics for each operation, including preconditions, postconditions, and errors.

### 5.1. Operation Specification Template

Each operation should have a minimal specification:

| Field | Question to Answer |
|---|---|
| Business intent | What outcome does the caller want to achieve? |
| Actor and permissions | Who is allowed to call it and on which data scope? |
| Input and invariants | Which fields are required; which conditions must hold? |
| Success outcome | What does the response confirm, and as of what point in time? |
| Side effects | Does it create/modify state or call other systems? |
| Idempotency | What happens when the exact same request is sent again? |
| Business outcome vs. Fault | Which conditions are returned as status values vs. protocol/business faults? |
| Consistency and processing time | Where is status read from, and can it be stale? Immediate answer or accepted task? |
| Versioning and limits | Compatibility rules, request size, rate/timeout, SOAP version, security policy. |

Resolving these questions upfront makes the schema far clearer than immediately creating `String status`, `String error`, and `boolean success` without rules.

## 6. Locking Down the Semantics of the Three Operations

### 6.1. `SubmitOrder` — "Receiving an Order" Is Not "Completing an Order"

**Intent:** the partner submits a new order and receives an ID for tracking.

**Input:** `clientRequestId`, `externalOrderRef`, and at least one line item containing an SKU and a positive quantity.

**Preconditions:** the partner is authenticated/authorized; the payload conforms to the XSD; SKU and quantity are evaluated according to business rules. Do not rely on a self-declared partner ID in the body as sole proof of identity.

**Postconditions on success:** the system has durably recorded the request per the integration commitment and returns `orderId` along with state `RECEIVED`. This **does not yet promise** that stock has been reserved, payment has succeeded, or goods have shipped. Subsequent steps may transition to `CONFIRMED` or `REJECTED`.

**Resubmission rules:** the idempotency key is the pair **authenticated partner identity + `clientRequestId`**. When receiving the same key with the same business content, the service returns the original request's receipt; when receiving the same key with different content, it returns a stable contract error such as `REQUEST_ID_CONFLICT`. The system must persist sufficient details and resolve concurrent race conditions for this rule to hold.

**Note:** if an error occurs before durable persistence, there may be no `orderId`. If the server persisted the request but the response was lost, a client retry must be able to retrieve the same `orderId`, avoiding duplicate orders.

### 6.2. `GetOrderStatus` — Status Query with Authorization and Staleness

**Intent:** inspect the status of a submitted order using `orderId`.

**Outcome:** `orderId`, `state`, and `updatedAt` so the partner can distinguish newer from older states. A system using a read model or cache must clearly state that data may lag; a timestamp alone does not prove "globally latest across the entire system."

**Authorization:** only the partner who owns the order or an authorized actor may read it. The service must decide whether unauthorized access returns "not found" to avoid leaking order existence or returns an access error; the policy must be applied consistently.

**Retry:** safe to retry after a timeout, but should use backoff and polling limits. If many clients poll every few milliseconds, consider publishing a callback/event mechanism in another contract instead of overloading the ERP.

### 6.3. `RequestOrderCancellation` — A Request That May Be Processed Asynchronously

**Intent:** request order cancellation, rather than directly editing the `status` column.

**Input:** `orderId`, a dedicated `clientRequestId` for the cancellation request, and an optional `reason`.

**Outcome:** may be `CANCELLATION_REQUESTED` if the request was recorded for further processing, or `CANCELLED` if cancellation actually completed before responding. Cases where the order has already shipped and cannot be canceled must follow a clear policy, such as a business Fault `ORDER_NOT_CANCELLABLE`.

**Repeatability:** resending the same cancellation request ID must not spawn multiple cancellation tasks. Requesting cancellation when the order is already `CANCELLED` also needs a stable rule agreed upon with the client.

Example simplified state diagram:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: SubmitOrder
    RECEIVED --> CONFIRMED: Validation succeeded
    RECEIVED --> REJECTED: Cannot accept
    CONFIRMED --> FULFILLED: Fulfillment completed
    RECEIVED --> CANCELLATION_REQUESTED: Request cancellation
    CONFIRMED --> CANCELLATION_REQUESTED: Request cancellation
    CANCELLATION_REQUESTED --> CANCELLED: Cancellation succeeded
    CANCELLATION_REQUESTED --> CONFIRMED: Cannot cancel, per policy
    REJECTED --> [*]
    CANCELLED --> [*]
    FULFILLED --> [*]
```

This is only a model for discussion. In actual design, you must decide whether orders in `RECEIVED` can be canceled, whether there are pending/refund states, whether failed cancellations are retried, and whether transitioning from `CONFIRMED` to `FULFILLED` is allowed while a cancellation is pending. If cancellation ultimately fails, the client must have a way to observe that outcome; a `CANCELLATION_REQUESTED` response is not a confirmation that cancellation succeeded.

## 7. Choosing Operation Granularity: Too Fine or Too Coarse Both Cause Problems

### 7.1. Avoiding a "Chatty Interface"

A service with too many technical operations forces partners into a long call sequence:

```text
ValidateCustomer → CheckStock → ReserveStock → CreateOrder
→ AuthorizePayment → UpdateOrderStatus → SendConfirmation
```

Problems that arise:

- Each step increases network round-trips, failure points, and ordering dependencies.
- The consumer must know how to roll back/compensate if an earlier step succeeds and a later step fails.
- Changing the internal flow forces updates across many clients.
- Operations like `UpdateOrderStatus` can break state invariants that Order Management needs to preserve.

If those steps belong to a single "accept order" capability, consider exposing a single `SubmitOrder` command and letting the capability owner perform internal orchestration.

### 7.2. Avoiding a "God Operation"

Conversely, a `ProcessAnything` operation accepting a giant XML payload with an `actionCode` and dozens of optional fields also fails to express a clear contract. It makes validation, authorization, versioning, and testing difficult.

Operations should be split when:

- **Business intent differs significantly:** submitting an order, querying an order, and requesting cancellation have different semantics and permissions.
- **Invariants and data scopes differ:** payment operations may belong to a domain with separate policies.
- **Evolution pace or consumers differ:** a "sales partner" contract and a "carrier" contract may have independent needs.
- **Consistency models and risks differ:** lookups can tolerate staleness, while authorizing funds requires strict constraints.

Do not split solely because the method count crosses an arbitrary threshold. Base decisions on business cohesion, data ownership, and operational responsibility.

### 7.3. When Do You Need Another Service Boundary?

Ask:

1. Does the new operation share the same business vocabulary and the same owner?
2. Is it governed by the same authorization policy and authoritative data model?
3. Do business changes in this operation frequently trigger changes in the remaining operations?
4. Does it require a distinctly different SLA, reliability target, or version lifecycle?
5. Do consumers have a legitimate reason to adopt this group of operations independently?

For example, `SubmitOrder` and `GetOrderStatus` can usually belong to `PartnerOrderService`. `AuthorizePayment`, with PCI compliance, security conditions, and financial decision authority, may warrant a separate boundary; however, how code and deployments are split still depends on architecture, not on operation names.

## 8. Turning the Business Catalogue into a Contract-First XSD

Only after agreeing on intent, states, and errors should you design XML payloads. Each operation needs global request/response elements with clear **QNames**. The example uses a hypothetical namespace `urn:example:partner-order:v1`.

A concise yet consistent XSD example for the three operations (additional rules such as ID lengths, currency codes, line-item limits, and business faults will be designed separately):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:partner-order:v1"
           targetNamespace="urn:example:partner-order:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderState">
    <xs:restriction base="xs:string">
      <xs:enumeration value="RECEIVED"/>
      <xs:enumeration value="CONFIRMED"/>
      <xs:enumeration value="REJECTED"/>
      <xs:enumeration value="CANCELLATION_REQUESTED"/>
      <xs:enumeration value="CANCELLED"/>
      <xs:enumeration value="FULFILLED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="OrderLine">
    <xs:sequence>
      <xs:element name="sku" type="xs:string"/>
      <xs:element name="quantity" type="xs:positiveInteger"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientRequestId" type="xs:string"/>
        <xs:element name="externalOrderRef" type="xs:string"/>
        <xs:element name="line" type="tns:OrderLine"
                    minOccurs="1" maxOccurs="unbounded"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="tns:OrderState"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="tns:OrderState"/>
        <xs:element name="updatedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="RequestOrderCancellationRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="clientRequestId" type="xs:string"/>
        <xs:element name="reason" type="xs:string" minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="RequestOrderCancellationResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="tns:OrderState"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

### 8.1. XSD Choices Express Business Rules

- `SubmitOrderRequest` carries a **client-generated request ID** for idempotency and an **external reference** for reconciliation. The two fields serve different purposes and should not be merged if their uniqueness or lifecycles differ.
- `line` must appear at least once; `quantity` is `xs:positiveInteger`. However, "whether the SKU is sellable" remains a business check.
- `OrderState` is an enumeration, constraining the published set of states. Adding an enum value later can break older JAXB clients or validators; version management must be handled carefully.
- `updatedAt` is `xs:dateTime`, requiring timezone/UTC conventions and a clear meaning for "status updated" across all environments.
- Making `reason` optional does not mean any arbitrary value is valid; business validation can still enforce length or content rules.
- `elementFormDefault="qualified"` ensures child elements belong to the contract namespace, so tests should compare QNames rather than XML prefixes.

**Important:** XSD describes structure and part of data-type constraints; XSD does not fully describe **idempotency**, caller permissions, consistency, timeouts, or the meaning of "received but not yet completed." Those aspects must live in accompanying contract documentation and behavioral tests.

### 8.2. Sample SOAP Request/Response for `SubmitOrder`

A SOAP 1.1 request conforming to the XSD above:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:p="urn:example:partner-order:v1">
  <soap:Header/>
  <soap:Body>
    <p:SubmitOrderRequest>
      <p:clientRequestId>PARTNER-REQ-001</p:clientRequestId>
      <p:externalOrderRef>EXT-ORDER-55</p:externalOrderRef>
      <p:line>
        <p:sku>SKU-001</p:sku>
        <p:quantity>2</p:quantity>
      </p:line>
    </p:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

A response confirming **received**, not yet confirming stock availability:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:p="urn:example:partner-order:v1">
  <soap:Body>
    <p:SubmitOrderResponse>
      <p:orderId>ORD-2026-001</p:orderId>
      <p:state>RECEIVED</p:state>
    </p:SubmitOrderResponse>
  </soap:Body>
</soap:Envelope>
```

If the partner retries with the same `PARTNER-REQ-001` and exact same business payload, the service should return the same `ORD-2026-001` per the agreed commitment. SOAP and XSD do not provide this mechanism automatically; the application must implement it.

## 9. How Does WSDL Publish Operations and Bindings?

In WSDL 1.1, each operation declares its message structure via `wsdl:message` elements and groups them in `wsdl:portType`. Alongside that, `wsdl:binding` binds operations to SOAP, specifying style/use and `SOAPAction` when applicable; `wsdl:service` provides the actual endpoint address.

The snippet below only **illustrates the logical part of the WSDL** corresponding to the XSD above; a usable WSDL requires a `types`/schema-reference section, `binding`, and `service` in full:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="urn:example:partner-order:v1"
    targetNamespace="urn:example:partner-order:v1">

  <wsdl:message name="SubmitOrderInput">
    <wsdl:part name="parameters" element="tns:SubmitOrderRequest"/>
  </wsdl:message>
  <wsdl:message name="SubmitOrderOutput">
    <wsdl:part name="parameters" element="tns:SubmitOrderResponse"/>
  </wsdl:message>

  <wsdl:message name="GetOrderStatusInput">
    <wsdl:part name="parameters" element="tns:GetOrderStatusRequest"/>
  </wsdl:message>
  <wsdl:message name="GetOrderStatusOutput">
    <wsdl:part name="parameters" element="tns:GetOrderStatusResponse"/>
  </wsdl:message>

  <wsdl:message name="RequestOrderCancellationInput">
    <wsdl:part name="parameters"
               element="tns:RequestOrderCancellationRequest"/>
  </wsdl:message>
  <wsdl:message name="RequestOrderCancellationOutput">
    <wsdl:part name="parameters"
               element="tns:RequestOrderCancellationResponse"/>
  </wsdl:message>

  <wsdl:portType name="PartnerOrdersPort">
    <wsdl:operation name="SubmitOrder">
      <wsdl:input message="tns:SubmitOrderInput"/>
      <wsdl:output message="tns:SubmitOrderOutput"/>
    </wsdl:operation>
    <wsdl:operation name="GetOrderStatus">
      <wsdl:input message="tns:GetOrderStatusInput"/>
      <wsdl:output message="tns:GetOrderStatusOutput"/>
    </wsdl:operation>
    <wsdl:operation name="RequestOrderCancellation">
      <wsdl:input message="tns:RequestOrderCancellationInput"/>
      <wsdl:output message="tns:RequestOrderCancellationOutput"/>
    </wsdl:operation>
  </wsdl:portType>
</wsdl:definitions>
```

At design time, we need to finalize:

| Contract Component | Review Question |
|---|---|
| XSD namespace | Which contract version is this? Do clients rely on this QName? |
| Global request/response elements | Does each operation have a clear payload without overlapping semantics? |
| WSDL operation | Does the operation express the right business intent? |
| Binding | SOAP 1.1 or SOAP 1.2? Document/literal? What `SOAPAction` value is needed? |
| Endpoint location | Is the public URL behind a reverse proxy/API gateway accurate? |
| Faults and policy | Where are errors, authentication, signatures, and certificate requirements published/agreed? |

**Spring-WS and WSDL generation:** `DefaultWsdl11Definition` can generate WSDL 1.1 from an XSD based on the `Request`/`Response` element suffix convention. In the example, `SubmitOrderRequest` and `SubmitOrderResponse` derive the `SubmitOrder` operation. However, convention does not replace contract governance: if partner systems require specific bindings, `SOAPAction` values, policies, or WSDL structure, review the final WSDL or use an explicitly managed static WSDL.

### 9.1. Do Not Design Contracts Around Java Methods

Suppose the implementation has a `submit()` method today and renames it to `submitPartnerOrder()` tomorrow; the contract can keep the `SubmitOrder` operation unchanged if payload QNames, WSDL operations, and published semantics remain intact.

Conversely, changing the global element from `SubmitOrderRequest` to `PlaceOrderRequest` or changing the namespace from `urn:example:partner-order:v1` to `...:v2` is a public change that clients may not understand. Therefore, treat WSDL/XSD as the design baseline, not Java methods/classes as the protocol source of truth.

## 10. Mapping Operations into Spring-WS While Preserving Boundaries

When implementing contract-first:

1. Write and review the XSD/WSDL.
2. Generate JAXB classes from the schema using tooling compatible with the JDK/Spring-WS version in use.
3. Declare a Spring-WS endpoint with `@Endpoint` and `@PayloadRoot` matching the request QName.
4. Map the JAXB request to an **application command/query**, invoke business logic, and map the result to a JAXB response.
5. Use interceptors, validation, exception resolvers, and security configuration to enforce contract conditions.

Example endpoint for `SubmitOrder`:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

// SubmitOrderRequest/Response: JAXB classes generated from XSD.
// OrderApplicationService/OrderContractMapper: application components.
@Endpoint
public class PartnerOrderEndpoint {
    private static final String NS = "urn:example:partner-order:v1";

    private final OrderApplicationService service;
    private final OrderContractMapper mapper;

    public PartnerOrderEndpoint(
            OrderApplicationService service,
            OrderContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        // Mapper converts XML contract to internal command.
        // Service enforces idempotency, authorization, and business logic.
        var command = mapper.toSubmitCommand(request);
        var receipt = service.submitOrder(command);
        return mapper.toSubmitResponse(receipt);
    }
}
```

This is an **integration skeleton**, assuming application/mapper and JAXB classes already exist; it is not a standalone runnable program. Extracting the **authenticated partner identity** from the security context must be designed in the security layer or application service, rather than trusting a self-reported partner field sent by the client.

Why use a mapper instead of letting the domain use `SubmitOrderRequest` directly?

- JAXB models reflect the public XML structure and can change across WSDL/XSD versions.
- Domain models reflect internal invariants and business terminology.
- The mapper is the place for conversion, additional validation, and compatibility across multiple contract versions.

If the endpoint calls repositories directly, lets clients update status columns, or orchestrates multiple domain services without an application boundary, we blur the very business boundary we just designed.

### 10.1. The SOAP Client Also Follows the Contract

The partner's application can use `WebServiceTemplate` with `Jaxb2Marshaller` to send `SubmitOrderRequest`. The client needs to:

- Use the schema and SOAP version published by the server.
- Generate JAXB classes matching the version, using `JAXBElement` when generated classes require it.
- Configure endpoint URL, `SOAPAction` per binding, TLS/truststore, and WS-Security if applicable.
- Distinguish Faults from business statuses; retry commands with the previously sent `clientRequestId`.
- Never assume an HTTP timeout means the server did not receive the request.

Consistent operation design helps both server and client share the same understanding of what a "successful call" means, especially under unstable network conditions.

## 11. Designing Errors and Outcomes: When to Use a SOAP Fault?

Not every adverse outcome is a SOAP execution error.

**Valid business outcomes:** `SubmitOrder` returns `RECEIVED`, then `GetOrderStatus` returns `REJECTED` because of insufficient stock under asynchronous processing rules. This is a result within the published lifecycle; you do not necessarily raise a SOAP Fault for every negative state.

**Invocation errors:** invalid XML against the schema, missing permissions, `clientRequestId` reused with different content, or an operation rejected because preconditions are not met. These situations can be represented with a SOAP Fault and a fault detail carrying a stable business code, per the agreed contract.

**Infrastructure errors:** database, queue, or downstream disconnections. The server should map an appropriate Fault without leaking stack traces and without promising that the request was not processed when that fact is uncertain.

Example rule table:

| Scenario | Recommended Behavior | Reason |
|---|---|---|
| XML missing `clientRequestId` | Invalid request Fault | Does not satisfy request structure/contract. |
| Resubmission with same key, same payload | Return same `orderId`/receipt | Preserves idempotency. |
| Same key, different payload | Fault `REQUEST_ID_CONFLICT` | Cannot be interpreted as the same prior request. |
| Order still processing, final outcome unavailable | Response `RECEIVED` or intermediate state | Avoids promising business completion. |
| Final processing outcome is out of stock | `GetOrderStatus` returns `REJECTED` | Valid outcome within the designed lifecycle. |
| Order already shipped, cancellation forbidden | Fault `ORDER_NOT_CANCELLABLE` or equivalent outcome per policy | Representation must be agreed before implementation. |
| Partner lacks permission to read order | Access Fault or not-found error per policy | Avoids leaking data via messages or timing. |
| Server fails after accepting order but before responding | Fault/timeout; client reuses idempotency key to reconcile | Processing state may be unknown to the client. |

For SOAP 1.1, `Client` and `Server` are common fault codes; SOAP 1.2 uses structures and codes such as `Sender` and `Receiver`. Spring-WS `SoapFaultMappingExceptionResolver` supports exception mapping; errors with specialized fault details require XSD/WSDL design and an appropriate resolver mechanism. **Do not assume** a nicely named Java exception automatically becomes a fault detail with a stable contract.

If partners need to generate clients from WSDL and handle typed faults, you must publish `wsdl:fault` along with typed message/detail elements supported by the binding; adding an arbitrary `<faultstring>` at runtime is not a substitute for a typed fault contract.

## 12. Transaction Boundaries, Consistency, and Retries

### 12.1. Do Not Turn One SOAP Call into an Implicit Distributed Transaction

For instance, `SubmitOrder` touches Order, Inventory, and Payment. If these systems do not share a single ACID transaction, the service cannot simply guarantee "everything succeeds atomically" in one SOAP call. You must clearly decide:

- Which outcomes must be committed before returning `SubmitOrderResponse`?
- If Inventory fails after Order is saved, does the system transition the order to `REJECTED` or retry?
- Who handles compensation when Payment authorized funds but Inventory rejects?
- Does the client track status via query or receive callback notifications?

A common option is **durably accept request → return tracking ID → process business workflow internally → publish status**. Orchestration/saga/outbox patterns can be used depending on the architecture. These techniques assist coordination, but do not automatically replace contract semantic design.

### 12.2. Idempotency Is a Business Promise, Not a Default SOAP Property

SOAP over HTTP does not guarantee *exactly-once* delivery on its own. When a request times out, the client cannot tell whether the server never received it, received it without processing it, or finished processing while the response was lost.

Solution at the boundary:

1. The client generates a `clientRequestId` sufficiently unique within the contract scope.
2. The server identifies the client via actual authentication, using the pair `partnerIdentity + clientRequestId` for duplicate checks.
3. The server binds the key to the payload or a canonicalized business fingerprint (do not compare raw XML bytes if equivalent XML can vary in prefixes or whitespace).
4. The server handles concurrent contention and persists results/receipts durably according to a retention policy.
5. The client retries with the **same key**; never generate a new key for the same intent after a timeout.

Key retention must be published. If keys are purged too early, a late retry could be treated as a new request. For non-idempotent commands, automatic retries should be restricted and backed by a separate reconciliation plan.

### 12.3. Sync vs. Async Is a Business Decision

| Decision | Synchronous | Accept First, Process Asynchronously |
|---|---|---|
| Suitable when | Work can finish within the promised response time; a definitive answer is available | Process spans multiple systems, waits on queues, has long SLAs, or results have latency |
| Response | Final outcome or Fault | Receipt and initial status, plus a tracking ID |
| Timeout consequence | Must clarify whether side effects occurred | Requires idempotency and query/callback mechanisms to reconcile |
| Contract pitfall | Avoid promising unrealistic response times | Distinguish `ACCEPTED/RECEIVED` from `COMPLETED/CONFIRMED` |

SOAP supports one-way message patterns and request-response patterns, yet "SOAP one-way" does not mean the system automatically provides durable queues or callbacks. When designing long-running tasks, explicitly specify **acknowledgement, correlation ID, timeout, states, retry, and retention**.

## 13. Including Security and Operations in Boundary Specifications

An operation cannot be considered complete without defining access permissions and corresponding operational policies.

### 13.1. Security Is Part of the Integration Contract

| Concern | Design Decision |
|---|---|
| **TLS / mTLS** | Does the service require transport-layer certificate authentication? Who manages CA, certificate rotation, and truststores? |
| **WS-Security** | Are UsernameToken, timestamps, XML signatures/encryption, X.509, signed elements, and replay protection required? |
| **Authorization** | Which orders may a partner create/read/cancel? Are permissions scoped by partner, tenant, role, or agreement? |
| **XML security** | Does the parser forbid external entities/DTDs? Are size/depth limits and trusted XSD sources enforced? |
| **Sensitive data** | Do payloads, Faults, or logs contain addresses, monetary amounts, tokens, or personal data? |
| **Audit** | Can actor, operation, correlation ID, outcome, and timestamp be recorded without leaking secrets? |

In Spring-WS, these policies are typically enforced through transport configuration, `EndpointInterceptor`, `Wss4jSecurityInterceptor` integration (when using WS-Security), schema validation, and the application authorization layer. Adding an interceptor does not automatically replace the decision of "who is permitted to cancel an order."

**Distinguish identity from data:** an `externalOrderRef` or `partnerId` field in the payload may help with reconciliation, but it does not prove who is calling. The authorization principal must be derived from verified authentication results and then associated with the request.

### 13.2. Non-Functional Limits Must Be Explicitly Stated

For each operation, specify or agree upon:

- Expected load, maximum request size, maximum line items, and concurrency limits.
- Client, server, and downstream timeouts; how to distinguish transient errors from non-retryable errors.
- Polling frequency for queries, backoff, and handling when the service is overloaded.
- Consistency model of `GetOrderStatus` and the exact meaning of `updatedAt`.
- Retention periods for idempotency keys, status history, logs, and audit records.
- TLS/SOAP versions, WSDL/XSD namespaces, `SOAPAction`, and proxy configuration.
- Incident support mechanisms, correlation IDs, and reconciliation when responses are lost.

These are "promises" that affect clients just as much as data types do. Do not put arbitrary numbers into the contract without operational evidence; document requirements and run benchmarks to establish thresholds.

## 14. Version Management When Boundaries or Operations Change

A SOAP contract from which clients generate code via XSD/WSDL can be hard to change. Evaluate each category of modification:

| Change | Potential Impact |
|---|---|
| Changing request/response local names or namespace | Changes the QName; endpoint mappings, JAXB, and older clients may fail to recognize it. |
| Changing operations in `wsdl:portType` | Generated client stubs and dispatch logic may be affected. |
| Adding a required field to a request | Older clients omitting the field become invalid under the new XSD. |
| Adding an optional field to a response | Can still break compatibility if older clients validate strictly or parsers reject unknown elements. |
| Adding an `OrderState` value | Enum classes generated from older schemas may fail to deserialize the new value. |
| Changing `RECEIVED` from "recorded" to "completed" | Severe semantic breaking change even though the XML looks identical. |
| Changing SOAP version, `SOAPAction`, or security policy | Can prevent older clients from calling even if the XSD is unchanged. |

Principles:

1. Store XSD/WSDL alongside semantics documentation and sample messages in version control.
2. Treat both schemas and operation semantics as part of the contract.
3. For breaking changes, consider a new namespace/endpoint/portType version and a deprecation window for the old version.
4. Test with generated clients and realistic partner XML samples, not only Java unit tests.
5. Do not assume "adding a field is safe" without checking how strict consumers are.

If a service boundary must be split, a stable SOAP façade can be maintained during the transition period. Changing internal implementation does not necessarily require changing the WSDL partners consume.

## 15. Testing Boundaries and Operations: Test What Was Promised

In Spring-WS, `spring-ws-test` provides `MockWebServiceClient` for testing endpoints and `MockWebServiceServer` for testing SOAP clients. Combined with XSD validation and interoperability tests using clients from other tech stacks, teams can verify not just that code runs, but that **the contract is honored**.

### 15.1. Contract Test Suite for `PartnerOrderService`

| Test Case | What to Verify |
|---|---|
| Valid submit | Response has `orderId` and `RECEIVED` state; request/response match QName and XSD. |
| Retry with same `clientRequestId`, same payload | Does not create an extra order; returns the same receipt per idempotency policy. |
| Duplicate key, different payload | Business Fault `REQUEST_ID_CONFLICT` with a stable code. |
| Submit missing `line` or quantity equals 0 | Fails XSD validation or returns validation error per contract. |
| Query order owned by another partner | Does not leak state or existence outside authorization policy. |
| Get status after async processing | Valid state transition; `updatedAt` and lag behave consistently. |
| Cancellation before shipment | Returns `CANCELLATION_REQUESTED` or `CANCELLED` per semantics; progress is queryable. |
| Cancellation after delivery | Rejected consistently per policy without arbitrarily mutating state. |
| Response lost after server commit | Client retries with same key and retrieves previous result. |
| Schema/namespace/SOAP version error | Endpoint does not misroute operation; Fault/transport behavior matches contract. |
| Invalid signature or certificate | Rejected before business side effects; logs/audit do not expose keys or tokens. |
| Partner using .NET/other Java client | Reads WSDL, generates stub, and exchanges requests/responses/Faults under the same contract. |

### 15.2. Golden XML and Contract Review

Prepare a set of sample XML payloads:

1. Valid `SubmitOrderRequest` with multiple line items.
2. `SubmitOrderResponse` with `RECEIVED` state.
3. `GetOrderStatusResponse` across different states.
4. `RequestOrderCancellationResponse` for both pending and completed cancellations.
5. SOAP Fault with an identifying code and fault detail when required by the contract.

For XML, compare **namespace URI, local name, XSD element order, and values**, without depending on prefixes like `p` or `ns2`. Inspect the actual WSDL published by Spring-WS behind a reverse proxy, because the endpoint URL and SOAP binding may differ from local development settings.

## 16. Problematic Design Patterns

| Smell | Consequence | Improvement |
|---|---|---|
| Operations mirroring DB tables: `InsertOrderRow`, `UpdateOrderRow` | Exposes storage model; clients can break invariants | Use business operations like `SubmitOrder`, `RequestOrderCancellation`. |
| Generic `Execute` + `actionCode` operation | Hard to validate schema; ambiguous authorization and versioning | Split into operations with explicit intent and request/response types. |
| Response `success=true` for both "received" and "completed" | Consumer cannot tell how far processing progressed | Define outcomes/states, tracking IDs, and effective timestamps. |
| Missing idempotency for side-effecting commands | Timeouts and retries create duplicate work | Use client request IDs and actor-scoped idempotency keys. |
| Client calls multiple internal operations to run its own workflow | Cross-domain coupling, partial failures | Move orchestration responsibility to the boundary that owns the capability. |
| Accepting `partnerId` from XML and treating it as authentication | Risk of reading/modifying another partner's orders | Authenticate via TLS/WS-Security and enforce server-side authorization. |
| Each Java exception returns a different `faultstring` | Hard for clients to automate handling; couples to implementation | Maintain a stable catalogue of fault codes and fault details. |
| Changing state enums without updating clients | JAXB/schema validation failures | Manage versions and test interoperability with older consumers. |
| No boundary owner | Disputes over authoritative data, cancellation rules, retries, SLAs | Assign ownership, invariants, and error-handling workflows. |

## 17. Practical Contract Design Workflow You Can Apply Right Away

For a new SOAP integration requirement, business analysts, architects, server, and client engineers can proceed in this order:

1. **Write the consumer's goal in business language.** Example: "Partner submits orders and tracks them until completion."
2. **Draw the system context and owner for each piece of data/decision.** Do not let multiple public services claim to be the source of truth for the same state.
3. **List operations by intent, separated into commands and queries.** Group technical steps belonging to one business process; split behaviors with genuinely different policies.
4. **Write a semantics table for each operation.** Actor, pre/postconditions, outcome, states, errors, idempotency, consistency, authorization.
5. **Choose sync/async and post-timeout reconciliation.** Every side-effecting command needs a clear answer on retries.
6. **Design XSD and WSDL contract-first.** Lock down QNames, request/response names, binding, SOAP version, namespace, and policies.
7. **Generate JAXB classes and implement Spring-WS endpoints/clients.** Use mappers to protect the domain model; apply validation, interceptors, SOAP Fault mapping, and security.
8. **Review with consumers and run interoperability tests.** Use golden XML, negative cases, idempotency, SOAP Faults, certificates, and versioning checks.
9. **Publish operational documentation.** Timeouts, size limits, retry/backoff, states, key retention, and reconciliation support.

### Pre-Freeze WSDL Review Checklist

- [ ] Each operation has **one clear business intent**, with a name reflecting the expected outcome.
- [ ] **Owners** of data, states, and business invariants are identified.
- [ ] **Accepted/received** is clearly distinguished from **completed/confirmed**.
- [ ] Commands define **idempotency**, retry rules, and handling for unknown state after timeout.
- [ ] Queries define **authorization**, data staleness, and polling limits.
- [ ] XSD specifies namespaces, global elements, types, and cardinalities matching business rules.
- [ ] WSDL accurately describes operations, SOAP binding/version, and public endpoint.
- [ ] Fault codes/details, TLS/WS-Security, and certificate rules are agreed upon.
- [ ] Tests cover generated clients, SOAP Faults, invalid XML, and older contract versions.

## 18. Hands-On Exercises

### Exercise A — Choosing Boundaries

A logistics partner wants to "track shipments, confirm parcel receipt, change delivery address, report lost items, and submit shipping charges." Do the following:

1. Identify the business capabilities: tracking, shipment execution, address modification, incident reporting, billing.
2. Propose SOAP operation groups and who owns the decision for each operation.
3. Point out which actions must not allow partners to directly modify DB records.
4. Explain whether all operations should live in one `portType` or be split by boundary/policy.

There is no single microservice diagram right for every enterprise; evaluation must be based on data ownership, business behavior, authorization, and consumer needs.

### Exercise B — Writing a Specification for `SubmitOrder`

From the sample XSD, write a one-page specification covering:

- Uniqueness rules for `clientRequestId` and idempotency retention duration.
- Exact definition of the `RECEIVED` state.
- Duplicate key behavior with identical vs. different payloads.
- Error codes for invalid XML, unauthorized caller, and downstream service failure.
- Conditions for the client to retry, query status, and stop retrying.

Then write two SOAP requests sharing the same `clientRequestId`: one pair with identical payloads, one pair with different payloads; predict the expected response/Fault for each case.

### Exercise C — Contract-First with Spring-WS

Generate JAXB classes from the designed XSD, create an `@Endpoint` mapping the three request QNames, use a mock application service to manage state transitions, and test:

1. First `SubmitOrder` call and a retry with the same request ID.
2. `GetOrderStatus` for an order belonging to the calling partner vs. another partner.
3. `RequestOrderCancellation` before delivery and after delivery completion.
4. Wrong namespace/schema requests, SOAP Faults with stable codes, and a WSDL containing the exact three operations.

In your write-up, explain when keeping a unified SOAP façade prevents clients from depending on an organization replacing its ERP or splitting internal services.

---

**Key takeaway:** Contract-first design starts with **business capabilities and responsibility boundaries**, followed by **operations with clear semantics**, and only then **XSD/WSDL and Spring-WS code**. A stable SOAP contract defines not only valid XML, but also who may call it, when a request counts as successful, and how errors, retries, states, and version changes are handled. These commitments enable endpoints, SOAP clients, and enterprise systems to collaborate reliably even as internal implementations evolve.
