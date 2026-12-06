# Versioning Strategies by Namespace, Endpoint, or Published Contract

A SOAP service often outlives any single application release. Clients may be deployed across multiple partners on different platforms and upgrade schedules. When adding a field to a request, changing response structure, altering the meaning of an operation, or removing an XSD data type, **old clients and new servers may stop understanding each other**. Simply changing Java code and overwriting the old WSDL can cause failures in JAXB unmarshalling, endpoint mapping, SOAP Action, validation, or business semantics.

This lesson **"Versioning Strategies by Namespace, Endpoint, or Published Contract"** belongs to the **Contract Compatibility** chapter of the `SPRING_WEB_SERVICES` module. The module focuses on **contract-first** SOAP development: designing XSD/WSDL, JAXB mapping, building `@Endpoint` and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for stable enterprise integrations.

The goal of this lesson is to help designers pick a sustainable versioning strategy and distinguish three scopes that are often conflated:

- **Versioning in the XML namespace:** identifies the contract version at the XML vocabulary and QName level.
- **Versioning in the endpoint/address:** separates the service's access path or deployment location, typically via URL.
- **Versioning of the published contract:** identifies a concrete WSDL/XSD/policy bundle stored and distributed as an immutable artifact.

The three can be combined. For example, endpoint `/soap/orders/v2` may publish a WSDL using target namespace `urn:example:orders:v2`; yet they answer three distinct questions. **Namespace states which XML vocabulary is used; endpoint states where requests are sent; WSDL/XSD states which contract the client is built against.**

Examples use Spring-WS 4.x annotation-style endpoints, WSDL 1.1, and SOAP 1.1/1.2. Domains, operations, URLs, and packages in this lesson are illustrative. When implementing, verify your actual Spring-WS version, SOAP binding, published WSDL, XSD imports, and WS-Policy. `SPECIAL_NOTE` for this lesson is empty.

> **Core rule:** Choose versioning along the contract boundary clients must identify and operate against, then ensure the namespace, endpoint, WSDL/XSD, actions, and security policy describe the exact same version.

## 1. Why SOAP Contracts Need a Versioning Strategy

In contract-first architecture, the WSDL and imported XSDs form the interface clients use to generate or write code. When a server changes the contract while keeping the same address and namespace, old clients may:

- Fail to parse new elements or receive changed data types.
- Fail to recognize request/response QNames after a namespace change.
- Send an old SOAP Action that the server no longer maps.
- Fail to unmarshal responses due to incompatible structures or types.
- Parse cleanly yet misinterpret business meaning—for example, `amount` changing from pre-tax total to post-tax total.
- Fail to handle a new SOAP Fault or changed WS-Addressing/WS-Security policy.

**A syntactically valid XML change is not necessarily contract-compatible.** For example, changing the meaning of `status` from `APPROVED` to `ACCEPTED` lets clients unmarshal cleanly while breaking business logic.

### 1.1. Example of a Contract Change

Initial contract:

~~~xml
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v1">
  <ord:clientOrderId>WEB-42</ord:clientOrderId>
  <ord:amount>1200.00</ord:amount>
</ord:CreateOrderRequest>
~~~

The new contract wants to add currency and rounding rules. There are several options:

- Add an optional `currency` element while keeping old `amount` semantics.
- Create a new operation with a new request type.
- Create a v2 namespace and v2 endpoint.
- Publish a separate v2 WSDL/XSD bundle while keeping v1 running.
- Centralize shared logic in an application service and maintain two contract adapters (v1/v2).

Changing `amount` to a new meaning without changing its name, namespace, or documentation hides the difference from clients. That is a **semantic breaking change**, even if the XSD barely changes.

### 1.2. A Contract Is a Multi-Part Agreement

A real SOAP contract typically encompasses:

| Component | Role in compatibility |
| --- | --- |
| WSDL `definitions`, `portType`, `binding`, `service`, `port` | Operations, messages, bindings, and addresses. |
| XSD `targetNamespace`, elements, types, occurrences | Data structures of requests, responses, and Faults. |
| SOAP version and binding | Envelope namespace, HTTP media type, SOAP Fault model. |
| SOAPAction / WS-Addressing Action | Action identifier in binding and addressing metadata. |
| WS-Policy / WS-Security | Token, signature, encryption, timestamp, and security rules. |
| Endpoint URL / service discovery | Where clients send requests and access lifecycle. |
| Semantic documentation | Units, null/omission rules, idempotency, error model, side effects. |
| JAXB mapping / generator settings | How XML contracts become Java types and vice versa. |

Versioning only one piece without checking the rest easily creates a **hybrid contract**: v2 Body with v1 SOAP Action, v1 WSDL importing a mutated XSD, or a v2 endpoint enforcing an incompatible v1 security policy.

### 1.3. Goals of a Versioning Strategy

A sound strategy should:

1. Let clients unambiguously identify which contract they are using.
2. Allow v1 and v2 to coexist during migration when partners cannot upgrade simultaneously.
3. Prevent requests of one version from being accidentally processed under another version's schema or semantics.
4. Maintain a single published, governed source of contract truth.
5. Clarify who owns migration, support windows, and sunset criteria.
6. Test requests, responses, Faults, addressing, and security together.
7. Provide a rollback or traffic rerouting path if rollout fails.

## 2. Three Distinct Versioning Axes

### 2.1. Versioning by XML Namespace

Example:

~~~text
urn:example:orders:v1
urn:example:orders:v2
~~~

In XML, the namespace URI is part of an element's or type's **QName**. The prefix is only shorthand; renaming `ord` to `o` does not create a new version if the namespace URI stays identical.

~~~xml
<!-- v1 -->
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v1"/>

<!-- v2 -->
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v2"/>
~~~

The QNames of the two root elements are respectively:

~~~text
{urn:example:orders:v1}CreateOrderRequest
{urn:example:orders:v2}CreateOrderRequest
~~~

They are two distinct XML names and can therefore map to separate endpoint methods and types. This distinguishes the **XML vocabulary version** directly inside the message.

### 2.2. Versioning by Endpoint/Address

Example:

~~~text
https://api.example.test/soap/orders/v1
https://api.example.test/soap/orders/v2
~~~

Endpoint versioning allows routing and operating two contracts on two different URLs. You may keep the same namespace or use different ones, though **keeping namespace v1 on endpoint v2** makes it hard for readers to tell whether the XML vocabulary changed. If the new endpoint serves the exact same v1 contract and only changes infrastructure or hostnames, keeping namespace v1 can make sense.

Endpoint path versioning is convenient for:

- Deploying parallel servlet/service instances.
- Routing via API gateway or reverse proxy.
- Applying separate TLS, rate limits, authentication, and monitoring per version.
- Providing separate WSDL addresses.
- Shifting traffic by partner or environment.

However, an endpoint path **does not replace QNames**: a `/v2` URL could still accept a v1 XML QName if the server is configured to allow it.

### 2.3. Versioning by Published Contract

For example, the application distributes artifacts:

~~~text
contracts/
  orders/
    v1/
      orders-v1.wsdl
      orders-types-v1.xsd
      common-v1.xsd
      security-policy-v1.xml
    v2/
      orders-v2.wsdl
      orders-types-v2.xsd
      common-v2.xsd
      security-policy-v2.xml
~~~

Each directory is a **contract release** that is packaged, reviewed, and distributable to partners. A contract release can also store metadata outside the WSDL such as changelogs, `supported-until` dates, environment endpoint addresses, and artifact checksums.

A WSDL served at `/ws/orders.wsdl` whose contents change over time does not by itself constitute a versioned contract. An old client fetching the same URL could receive a new XSD. Distribute immutable versioned URLs or ensure the old contract stays untouched at its old address throughout the support window.

### 2.4. Quick Comparison

| Criterion | Namespace version | Endpoint version | Published contract version |
| --- | --- | --- | --- |
| Distinguishes XML QName | **Yes, directly.** | Not automatically. | Only when artifacts use distinct namespaces. |
| Separates network routing | Not automatically. | **Yes.** | Not automatically. |
| Preserves immutable WSDL/XSD | Not automatically. | Not automatically. | **Primary goal.** |
| Requires changing client URL | Not required. | Usually yes. | Depends on endpoints declared in WSDL. |
| Supports v1/v2 coexistence | Yes if server mapping supports it. | Yes via separate routes. | Yes via separate contract artifact sets. |
| Common pitfall | Bumping namespace too often or keeping it across breaking changes. | Multiple URLs with ambiguous payloads. | Immutable artifact out of sync with live endpoint/policy. |
| Best suited when | XML vocabulary changes meaningfully. | Route, rollout, or access isolation is needed. | Partner compatibility and contract history must be governed. |

**No single option solves everything on its own.** Enterprise systems commonly use namespaces to identify payload versions, endpoints to manage routing, and immutable WSDL/XSD packages to publish contracts.

## 3. Classify Changes Before Choosing a Version

Do not change namespaces or URLs just for a routine commit. Evaluate **client impact**: can old clients still send valid requests, read responses, and observe unchanged business semantics?

### 3.1. Additive Changes Are Not Always Backward-Compatible

The following changes **tend to have higher compatibility**, depending on schema and client generation:

| Change | Possible impact | How to evaluate |
| --- | --- | --- |
| Add new element with `minOccurs="0"` to request/response | Old clients may omit or ignore it; strict parsers may reject it. | Test old JAXB clients and bidirectional schema validation. |
| Add new operation to WSDL | Clients generated from old WSDL won't call it; strict generators/stacks may react to WSDL diffs. | Check code generation and client runtime. |
| Add optional response field | Permissive clients may ignore it; strict JAXB/event handlers may fail. | Test with official client fixtures. |
| Extend enum / XSD enumeration | Clients with closed Java enums may fail to parse new values. | Evaluate unknown enum handling; may be breaking. |
| Add new SOAP Fault detail code | Clients with exhaustive switches or old mappings may fail. | Check error handling and fallbacks. |
| Add optional SOAP header | Intermediaries/clients can ignore it if role/`mustUnderstand` match. | Verify `mustUnderstand`, SOAP role, and WS-Policy. |

**Optional in XSD does not guarantee old clients remain compatible.** Applications can use strict parsers, generated enums, or full-field validation; only integration tests prove compatibility.

### 3.2. Changes That Are Typically Breaking

Treat the following as breaking until proven otherwise:

- Changing the namespace URI of a published request/response element or type.
- Changing the QName or data type of an existing element.
- Changing `minOccurs` from `0` to `1`, or adding a required field.
- Changing `maxOccurs`, `nillable`, choice/sequence, base type, or restrictions in ways old clients cannot handle.
- Changing units, formatting, or semantics of a field even if the XSD type stays the same.
- Removing or renaming an operation, message, binding, SOAPAction, or WS-Addressing Action.
- Switching SOAP 1.1 to SOAP 1.2, or changing endpoints, security policies, or required algorithms without a transition window.
- Changing authentication rules, certificate trust, signed parts, encryption recipients, or timestamp policies.
- Changing business Fault semantics so clients misclassify retry or compensation logic.

### 3.3. Set a Change Budget per Major Version

One governance approach classifies changes into:

| Level | Example | Decision |
| --- | --- | --- |
| Patch / documentation | Fixing descriptions, examples, or WSDL annotations without changing wire behavior. | Keep contract version; publish controlled doc/artifact revision. |
| Minor / additive | Verified optional fields/operations. | May keep current major namespace if policy allows; publish artifact revision with changelog. |
| Major / breaking | Changing required fields, QNames, semantics, or security behavior. | Create a new contract version and run parallel migration. |

This is a **governance convention**, not a mandatory SOAP/WSDL versioning standard. There is no universal `version="2"` WSDL attribute that makes all SOAP stacks understand major/minor automatically. Teams must publish their own rules and apply them consistently.

**Do not publish a new version for every build.** If namespaces or endpoints bump constantly due to internal refactors, clients face constant upgrades despite unchanged contracts. Conversely, do not keep v1 just to avoid changing a URL when semantics already broke.

## 4. Rules for Stable Namespace Versioning

A namespace URI is an identifier, not a URL required to resolve over HTTP. It can use a URN or HTTP(S) URI; what matters most is stability and ownership.

### 4.1. Common Namespace Styles

~~~text
urn:example:orders:v1
urn:example:orders:2026
https://schemas.example.test/orders/v1
http://example.test/contracts/orders/1
~~~

Each style has trade-offs:

- `urn` is concise and requires no web server at that URI, though it does not natively point to documentation pages.
- An HTTPS namespace can point to schema/docs by convention, yet the URI remains an XML **identifier**—parsers are not meant to fetch it dynamically.
- Major-versioned namespaces (`v1`, `v2`) are easier for compatibility governance than patch-date versions.
- Date-based versions can work for schema snapshots, but clients should not have to upgrade just because a release date changed while semantics stayed identical.

### 4.2. Namespaces Should Not Change for Prefixes or Implementations

These changes **do not create a new version**:

~~~xml
<a:CreateOrderRequest xmlns:a="urn:example:orders:v1"/>
<ord:CreateOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

Both elements share the same QName. Refactoring Java package `com.example.orders.v1` to `com.example.orders.api` also does not require changing the XML namespace. Conversely, keeping class name `CreateOrderRequest` while changing the namespace URI creates a different QName and may require different JAXB mappings.

### 4.3. Namespace Scope: One Namespace per Service or Multiple Schemas?

Two common patterns exist:

**One namespace per contract/service major:**

~~~text
urn:example:orders:v1
  CreateOrderRequest
  CreateOrderResponse
  CancelOrderRequest
  OrderFault
  OrderType
~~~

Easy to understand when types share one release lifecycle. However, shared types can be duplicated across bounded contexts.

**Separate namespaces per domain/shared vocabulary:**

~~~text
urn:example:orders:v1
urn:example:money:v1
urn:example:common-identifiers:v1
~~~

Allows reusing types across services, but shared schemas become contract dependencies requiring dedicated governance. Changing `Money` or `Identifier` in a shared namespace can impact many partners and services.

Do not create a shared namespace just to avoid copying a few XSD types. Split only when **ownership, semantics, version policies, and release cadences** are clearly defined.

### 4.4. Never Reuse a QName with Different Semantics

Suppose v1 has:

~~~xml
<ord:amount currency="VND">1200.00</ord:amount>
~~~

and v2 wants `amount` to represent post-tax instead of pre-tax totals. Keeping the QName and type while changing semantics breaks the contract at the business level. Introduce elements/operations/namespaces that reflect the change clearly—such as `netAmount`/`grossAmount`, or a new major namespace with explicit mapping documentation.

**A QName names an XML structure; it does not describe business meaning on its own.** Documentation and semantics must be versioned alongside the contract.

## 5. Versioning by Endpoint: When to Split URLs

Endpoint versioning is a strong choice when you need deployment or security isolation. Example:

~~~text
/ws/orders/v1
/ws/orders/v2
~~~

A single `MessageDispatcherServlet` can map a shared servlet path like `/ws/*`, while Spring-WS endpoints or a reverse proxy route specific URLs. Alternatively, you can deploy two separate applications or servlets. A versioned URL path **does not require** a dedicated process or server.

### 5.1. Benefits of Endpoint Versioning

- Easy routing of v1 and v2 via gateways, load balancers, or service discovery.
- Separate rate limits, partner allowlists, mTLS, and authentication policies per version.
- Allows v1 to retain old WSDLs while v2 upgrades dependencies or runtimes.
- Supports canary/traffic shifting per endpoint.
- Simplifies version-level traffic metrics without parsing every SOAP Body.

### 5.2. Drawbacks and Costs

- Multiple URLs, WSDL addresses, and TLS/authentication configs to maintain.
- Clients must update endpoints, and certificate pinning/firewalls/allowlists may need updates.
- An endpoint version can accidentally accept the wrong schema/action if adapters do not validate it.
- May duplicate deployments and monitoring, increasing resource overhead.
- Reverse proxy path rewrites, context paths, or servlet mappings can cause runtime endpoint behavior to diverge from published WSDLs.

### 5.3. Endpoint Version Does Not Replace Contract Version

A `/v2` endpoint might still publish `targetNamespace="urn:example:orders:v1"`. That is sometimes valid for an infrastructure-only address move, yet misleading if XML structures and business semantics changed.

Document the relationship explicitly:

| Endpoint | Namespace | WSDL package | Meaning |
| --- | --- | --- | --- |
| `/soap/orders` | `urn:example:orders:v1` | `orders-v1.wsdl` | Legacy route keeping contract v1. |
| `/soap/orders/v2` | `urn:example:orders:v2` | `orders-v2.wsdl` | Contract v2 with new structure/semantics. |
| `/soap/orders/blue` | `urn:example:orders:v1` | `orders-v1.wsdl` | Merely a deployment/traffic alias for v1, not schema v2. |

A route name like `blue` is a deployment alias, not a contract version. Never infer contract version solely from the URL when namespace/WSDL/policy state otherwise.

### 5.4. Versioning via Query Parameter or HTTP Header?

Patterns such as:

~~~text
POST /ws?version=2
X-Contract-Version: 2
Accept: application/vnd.example.orders-v2+xml
~~~

can work in custom gateway/protocol designs, but **they are not universal automatic SOAP versioning mechanisms**. SOAP stacks may not support such negotiation; intermediaries may strip headers; proxy caches and routers must implement matching rules.

In particular, using a custom HTTP header to select schemas while WSDL/namespace/Action remain identical makes logged/replayed requests non-self-describing. If used, document it explicitly in the contract, reject unsupported versions, and align routing/monitoring rules everywhere. Never silently fall back to v2 when the header is missing.

## 6. Versioning by Published WSDL/XSD Contract

In enterprise integration, **a WSDL is not just an IDE reference file**. It is the contract artifact partners use to generate stubs and determine endpoints, SOAP bindings, operations, faults, and policies. Therefore, publish WSDL/XSD releases with the same discipline as API packages.

### 6.1. Contract Releases Should Be Immutable

A published contract version should keep identical contents at its versioned distribution path:

~~~text
/contracts/orders/v1/orders.wsdl
/contracts/orders/v1/xsd/orders-types.xsd
/contracts/orders/v1/xsd/common-types.xsd

/contracts/orders/v2/orders.wsdl
/contracts/orders/v2/xsd/orders-types.xsd
/contracts/orders/v2/xsd/common-types.xsd
~~~

If you need to fix documentation without altering wire behavior, publish a documented revision with a clear changelog or fix it before release. **Never silently overwrite a published XSD** at the same URL, or newly built clients will generate different types than running clients.

Each release should record:

- The WSDL entry point and full import/include closure.
- XSD files with target namespaces, versions, and dependencies.
- WS-Policy/security profiles or security contract documents.
- Environment endpoint addresses (dev/test/prod) or discovery rules.
- SHA-256 checksums, version labels, release date, and owner.
- Compatibility notes, changelog, deprecation, and `supported-until` date.
- Sanitized request/response/Fault test fixtures.

### 6.2. WSDL 1.1 Does Not Provide Automatic Semantic Versioning

WSDL 1.1 defines `definitions`, `types`, `message`, `portType`, `binding`, `service`, and `port`; it **provides no universal mechanism** for SOAP tools to negotiate major/minor versions from a single version attribute. Use metadata/documentation, namespaces, URLs, and release registries to govern versions; client generators still must read the right WSDL/XSD.

Example WSDL `targetNamespace`:

~~~xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="urn:example:orders:wsdl:v2"
    xmlns:ord="urn:example:orders:v2"
    targetNamespace="urn:example:orders:wsdl:v2">

  <!-- types, messages, portType, binding, service ... -->

</wsdl:definitions>
~~~

In this example, the WSDL definitions namespace and payload schema namespace are distinct. That is a design choice; some projects share one URI for both WSDL definitions and XSD target namespaces. **What matters is that `wsdl:message` references the exact element QName** and published documents never mix v1 and v2.

### 6.3. XSD Imports/Includes Need an Explicit Version Closure

A WSDL may import XSDs via relative URIs:

~~~xml
<xs:import
    namespace="urn:example:common:v2"
    schemaLocation="xsd/common-v2.xsd"/>
~~~

A contract release is incomplete if `orders.wsdl` is v2 while `common-v2.xsd` gets overwritten by an incompatible shared v3 schema. Version and pin the dependency closure, or explicitly govern which shared schemas may evolve without breaking clients.

For external imports, pin approved schema snapshots and distribute them offline per policy; never let a v2 WSDL depend on a `latest/common.xsd` URI that can mutate after release. Pinning also keeps JAXB code generation reproducible.

### 6.4. WSDL Service Address May Differ from WSDL Distribution URL

A WSDL may be hosted in a contract registry or static repository while `soap:address` points to the runtime service endpoint. A v2 WSDL might be published at:

~~~text
https://contracts.example.test/orders/v2/orders.wsdl
~~~

and declare the endpoint:

~~~xml
<soap:address
    location="https://api.example.test/soap/orders/v2"/>
~~~

The two URLs serve different roles: one fetches the **contract**, the other receives **SOAP messages**. If the WSDL embeds an internal or dev hostname when partners download it, client generators may hardcode the wrong endpoint. Publish environment-specific WSDLs, rewrite addresses cleanly at the gateway, or configure runtime endpoints on clients; **never let address rewriting alter schemas or QNames**.

### 6.5. Review WSDL/XSD Diffs Like Source Code

Every pull request changing a contract should display and classify diffs:

- Which QNames and namespace URIs were added, removed, or changed?
- Which elements/attributes changed type, occurrence, nillability, or order?
- Did enumerations, facets, patterns, or min/max constraints change?
- Did operations, inputs/outputs, Faults, or SOAPActions change?
- Did SOAP version, binding, or addresses change?
- Did WS-Addressing, WS-Policy, or WS-Security assertions change?
- Do any imports/includes point to a different version?
- Did Java/JAXB generated sources change noticeably?
- Can old clients still serialize requests and parse new responses?

**Plain XML diffs can miss semantic breaking changes.** Review business documentation and compatibility tests alongside schema diffs.

## 7. Organizing Spring-WS Code to Serve Multiple Contract Versions

Spring-WS endpoint mapping relies on message/payload metadata. A safe architecture usually maintains **separate adapters per contract version**, delegating to a shared application service/domain model when semantics align.

### 7.1. `@PayloadRoot` by Namespace Is a Natural Routing Boundary

Suppose v1 and v2 have two root QNames:

~~~xml
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v1">
  <ord:clientOrderId>WEB-42</ord:clientOrderId>
</ord:CreateOrderRequest>
~~~

~~~xml
<ord:CreateOrderRequest
    xmlns:ord="urn:example:orders:v2">
  <ord:clientOrderId>WEB-42</ord:clientOrderId>
  <ord:currency>VND</ord:currency>
</ord:CreateOrderRequest>
~~~

Spring-WS `@PayloadRoot` selects endpoints by namespace URI and local part. You can maintain two handlers:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersV1Endpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderApplicationService application;

    public OrdersV1Endpoint(OrderApplicationService application) {
        this.application = application;
    }

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderV1Response create(
            @RequestPayload CreateOrderV1Request request) {
        CreateOrderCommand command = OrderV1Mapper.toCommand(request);
        return OrderV1Mapper.fromResult(application.create(command));
    }
}
~~~

~~~java
@Endpoint
public class OrdersV2Endpoint {

    private static final String NS = "urn:example:orders:v2";
    private final OrderApplicationService application;

    public OrdersV2Endpoint(OrderApplicationService application) {
        this.application = application;
    }

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderV2Response create(
            @RequestPayload CreateOrderV2Request request) {
        CreateOrderCommand command = OrderV2Mapper.toCommand(request);
        return OrderV2Mapper.fromResult(application.create(command));
    }
}
~~~

`CreateOrderV1Request`, `CreateOrderV2Request`, responses, and mappers are **DTOs assumed generated from two separate XSDs**. `OrderApplicationService` accepts a SOAP-agnostic domain command. The example omits full JAXB/configuration setup; configure marshallers able to recognize packages/object factories of both contract versions.

### 7.2. Never Leak Version-Specific DTOs into the Domain Model

One way to organize code:

~~~text
soap/
  v1/
    endpoint/OrdersV1Endpoint.java
    dto/                 (JAXB from XSD v1)
    mapping/OrderV1Mapper.java
  v2/
    endpoint/OrdersV2Endpoint.java
    dto/                 (JAXB from XSD v2)
    mapping/OrderV2Mapper.java

application/
  CreateOrderCommand.java
  CreateOrderResult.java
  OrderApplicationService.java

domain/
  Order.java
  Money.java
  OrderStatus.java
~~~

The goal is for version adapters to handle XML/contract differences while domain/application holds shared business rules. However, **do not force v1 and v2 into the same model if their semantics truly diverge**; use explicit transformations, separate use cases, or distinct domain services instead. Mappers must detect data loss rather than silently inventing defaults that alter transaction meaning.

### 7.3. Serving Multiple Namespace Versions on the Same URL

A single `/ws` URL can serve multiple QName versions. When doing so, ensure:

- Payload root mappings for v1/v2 are unambiguous.
- The JAXB marshaller/unmarshaller knows both packages or is scoped per endpoint/version.
- WSDL metadata matches the endpoint and action mappings.
- Validation applies the schema matching the request version.
- Output QNames, SOAP Faults, and WS-Addressing Actions match the corresponding version.
- Whether WS-Security policies are shared or distinct is explicitly tied to the route/contract.

A single endpoint URL does not force all messages to share a namespace, yet it can make **security policies and contract discovery harder**. If gateways or partners prefer managing one contract per endpoint, path versioning is often simpler.

### 7.4. Endpoint Routing and Payload Mapping Can Coexist

Example:

~~~text
POST /soap/orders/v1 → servlet/gateway route v1 → v1 payload namespace
POST /soap/orders/v2 → servlet/gateway route v2 → v2 payload namespace
~~~

Here the endpoint route selects the service boundary while QName mapping checks the payload version. This provides **defense-in-depth against contract confusion**: a client sending a v1 payload to a v2 URL is rejected or handled by explicit policy, never silently falling back to v1.

You can implement this via two servlet mappings/applications, two endpoint URLs behind a proxy, or one dispatcher with interceptors checking path/version. Exact implementation depends on servlet mappings and Spring configuration; never assume `@PayloadRoot` inspects the HTTP path automatically.

### 7.5. SOAPAction and WS-Addressing Action Must Also Be Versioned Consistently

Example:

~~~text
v1: urn:example:orders:v1/CreateOrder
v2: urn:example:orders:v2/CreateOrder
~~~

If the Body QName is v2 while SOAPAction/WS-A Action is v1, mappings or policies may pick the wrong operation or reject the message. Depending on the stack, actions may live in the transport binding, WS-Addressing headers, or both. Compare against WSDL bindings and metadata; **never assume SOAPAction, WS-A Action, operation name, and Body QName are identical**.

### 7.6. Endpoint Adapters Are Not Two Independent Business Implementations

Both endpoint classes should call well-defined application use cases instead of copy-pasting transaction logic. This lets you:

- Fix business bugs once without drift between v1 and v2.
- Isolate compatibility mapping in adapters.
- Evaluate whether an old version is still needed without maintaining duplicate domain code.
- Unit-test mappings independently of the SOAP stack.
- Record metrics by version and client identity.

If behavior differs because v2 introduces new semantics, represent that difference explicitly in commands, use cases, or application policies rather than hiding undocumented defaults inside mappers.

## 8. JAXB and Code Generation in Versioning Strategies

JAXB turns schema-defined XML into Java objects. With multiple contract versions, **each namespace/type set can generate its own Java model**. That is normal; do not try to force one Java DTO across diverging XML contracts.

### 8.1. Separate JAXB Packages by Namespace/Version

One codegen layout:

~~~text
generated/
  orders/
    v1/
      ObjectFactory.java
      CreateOrderRequest.java
      CreateOrderResponse.java
    v2/
      ObjectFactory.java
      CreateOrderRequest.java
      CreateOrderResponse.java
~~~

Separate packages prevent class-name collisions and let both schema versions load together. Use binding customizations to fix stable package names instead of relying on JAXB's default namespace-to-package heuristic across multiple schemas.

### 8.2. `JAXBContext` Must Know the Right Models

With JAXB 2 or Jakarta JAXB, applications can build contexts by package list or explicit classes. Package context path example (choose the API namespace matching your dependency):

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBException;

public final class OrdersJaxbContexts {

    private OrdersJaxbContexts() {}

    public static JAXBContext create() throws JAXBException {
        return JAXBContext.newInstance(
            "com.example.orders.v1:com.example.orders.v2");
    }
}
~~~

This example uses `jakarta.xml.bind` for a Jakarta JAXB runtime. Legacy Spring-WS/JAXB projects may still use `javax.xml.bind`; **never mix `javax` and `jakarta` generated classes in the same context**. Check your dependency graph and generated source imports before copying.

In Spring-WS, `Jaxb2Marshaller` can configure `contextPath` or `classesToBeBound`. When handling multiple versions, test unmarshalling for each root QName and verify endpoint methods receive the right DTO. You can also use separate marshallers per boundary for stricter schema/validation isolation.

### 8.3. JAXB Package Is Not an XML Namespace Version Policy

Renaming a Java package from `com.example.orders.v1` to `com.example.orders.v2` does not alter `targetNamespace`; conversely, two packages can bind to the same namespace if configured that way. **The source of truth for the XML contract remains the published XSD/WSDL.**

Do not select endpoint versions by Java package name, and do not let a v1 `ObjectFactory` emit v2 element QNames merely for code reuse. Inspect `@XmlElementDecl`, `@XmlType(namespace=...)`, `@XmlRootElement`, or `JAXBElement` QNames when debugging.

### 8.4. Do Not Reuse One Generated Class for Two Semantics

If v1 `amount` is pre-tax decimal and v2 `amount` is post-tax decimal, a Java class with the same `BigDecimal amount` field still compiles yet carries different meanings. Mappers must translate semantics explicitly, for example:

~~~java
CreateOrderCommand toCommand(CreateOrderV2Request request) {
    return new CreateOrderCommand(
        request.getClientOrderId(),
        request.getGrossAmount(),
        request.getCurrency());
}
~~~

The code above illustrates mapping only; DTO and domain constructors are illustrative. **Never assign v2 `amount` to domain `netAmount` by guesswork.** Every field needs documented and tested mapping rules covering units, rounding, nullability, defaults, and compatibility.

### 8.5. JAXB Code Generation Must Be Reproducible

When releasing v1/v2:

- Pin JAXB/XJC plugin versions and binding files.
- Generate from the exact released WSDL/XSD artifacts, never from a `latest` URI.
- Commit generated code or guarantee builds reproduce identical output.
- Review generated diffs whenever schemas change.
- Test marshal/unmarshal round-trips and partner XML fixtures.
- Control catalogs/resolvers for XSD imports; builds must never fetch unapproved schemas from the network.
- Watch for namespace/package shifts after upgrading JAXB generators.

A JAXB model change does not automatically mean the contract changed, but **a contract change can impact the generated model**. Pull requests should review both directions.

## 9. Which Strategy to Choose? Situational Decision Matrix

### 9.1. Practical Decision Tree

~~~mermaid
flowchart TD
    A["Is there a SOAP contract change?"] --> B{"Breaking change in XML, semantics, or security?"}
    B -- "No" --> C["Keep major contract version; publish revision/changelog"]
    B -- "Yes" --> D{"Must clients run v1 and v2 in parallel?"}
    D -- "Yes" --> E["Namespace v2 + WSDL/XSD release v2"]
    E --> F{"Need routing, deployment, or security isolation?"}
    F -- "Yes" --> G["Add /v2 endpoint or separate gateway route"]
    F -- "No" --> H["Can share endpoint, routing by QName and policy"]
    D -- "No" --> I["Coordinated cutover possible, still publish immutable v2 contract"]
    G --> J["Test interoperability + rollout/sunset"]
    H --> J
    I --> J
    C --> J
~~~

This decision tree is a guide, not a rigid formula. If the security boundary changes independently of the XML body, a separate endpoint may be warranted even when the namespace stays constant. If a new namespace is introduced but traffic cannot run concurrently, the old endpoint can be replaced via coordinated cutover.

### 9.2. Selection Table by Need

| Context | Typical suitable strategy | Rationale |
| --- | --- | --- |
| Adding an optional field without semantic changes | Keep major namespace and endpoint; publish contract revision with changelog. | Avoids unnecessary migration; still test strict clients. |
| Changing QNames, required structure, or semantics | New major namespace + new WSDL/XSD release. | Messages self-identify their version. |
| Concurrent v1/v2 across multiple partners | Namespace version + immutable contract release; add endpoint version if needed. | Separates payloads and contract distribution cleanly. |
| Infrastructure/hostname change only, payload unchanged | Keep namespace/contract; update endpoints or planned discovery aliases. | Avoids artificial XML major versions. |
| Different security, rate limit, or tenant isolation | Separate endpoint/gateway route; namespace depends on contract changes. | Decouples access policies from schemas. |
| Shared XSD used by multiple services | Govern shared vocabulary with its own versioning and compatibility policy. | Prevents one change from surprising multiple consumers. |
| Legacy partners upgrading slowly | Maintain parallel v1 and v2 adapters. | Lets each partner migrate on schedule, avoiding big-bang cutovers. |
| Single partner able to cut over synchronously | Deploy v2 contract and switch in an agreed window. | Saves cost of running two versions, though rollback is still needed. |

### 9.3. Recommended B2B SOAP Architecture Example

~~~text
                       Contract Registry
                  ┌─────────────────────────┐
                  │ orders/v1 WSDL + XSD   │
                  │ orders/v2 WSDL + XSD   │
                  └────────────┬────────────┘
                               │
Partner A (v1) ── HTTPS ──> /soap/orders/v1
                               │
                         OrdersV1Endpoint
                               │
                         OrderV1Mapper
                               │
Partner B (v2) ── HTTPS ──> /soap/orders/v2
                               │
                         OrdersV2Endpoint
                               │
                         OrderV2Mapper
                               │
                       Application Service
                               │
                         Domain / Database
~~~

This model provides three properties: separately versioned contract artifacts, clearly isolated endpoints, and controlled sharing of business/application logic. Endpoints can run inside one application or separate deployments depending on traffic, isolation/security requirements, and partner lifecycles.

**Each contract version does not necessarily need its own database schema.** SOAP contract versioning is an integration boundary; database evolution must be managed separately via backward-compatible migrations, especially when v1 and v2 modify shared data during overlap.

## 10. Rolling Out v2 While v1 Remains Live

Upgrading a contract does not end when XSD merges. A safe B2B rollout follows clear gated stages.

### 10.1. Phase 1 — Design and Publish

1. Document which changes are breaking and why v1 cannot absorb them compatibly.
2. Design the v2 namespace, XSD types/elements, and semantics.
3. Design WSDL messages, bindings, SOAPAction/WS-A Action, Faults, and WS-Policy.
4. Choose a v2 endpoint or shared-endpoint QName routing strategy.
5. Publish immutable contract artifacts with a complete import closure and changelog.
6. Generate the v2 JAXB model/package.
7. Review security requirements, certificate identities, algorithms, and partner capabilities.

At this point clients can generate stubs and test integration in sandbox before production switches on.

### 10.2. Phase 2 — Parallel Server Support

- Deploy the v2 endpoint/handler without migrating production partners yet.
- Keep v1 WSDL/XSD and v1 behavior intact.
- Route requests by endpoint + namespace + action.
- Reject v1 payloads sent to v2 or vice versa unless explicitly permitted by policy.
- Apply each version's validation and security policies.
- Monitor metrics by version, endpoint, and partner identity.

If v1 and v2 share an application service, run v1 regression tests before opening v2. A v2 mapper change must never alter v1 semantics.

### 10.3. Phase 3 — Partner Certification and Canary

Each partner should have verification evidence:

- Downloaded WSDL/XSD version and checksum.
- Client runtime/generator version.
- Tested SOAP request/response fixtures.
- WS-Security certificates/fingerprints and mTLS chain if used.
- Negative test results: wrong QName, wrong Action, expired cert, invalid schema.
- Operation/Fault behavior and retry/idempotency checks.
- Allowlisted endpoint addresses and target environments.

Enable production partner by partner or on small traffic slices; monitor fault rates, latency, payload validation errors, authentication failures, and business outcomes. Never migrate all partners just because one internal client succeeded.

### 10.4. Phase 4 — Shift Traffic and Preserve Rollback

- Confirm partner v2 readiness before changing endpoints/configs.
- Route the right identity/tenant to v2.
- Keep the v1 route running throughout the committed overlap window.
- Maintain the ability to route a partner back to v1 if regressions appear and data semantics permit.
- Do not roll back if v2 already produced irreversible side effects without a reconciliation plan.
- Retain logs/metrics tagged by contract version for investigation.

**Rolling back code does not automatically undo business data.** If v2 changed currency rules, order states, or side effects, design compatibility/reconciliation before rollout.

### 10.5. Phase 5 — Deprecation and Sunset of v1

As v1 traffic drops, notify partners through contract governance channels with:

- Deprecation start date.
- Planned sunset date and extension criteria.
- V2 endpoint/WSDL/XSD links and migration guide.
- Semantic and security changes.
- Support channels and certification testing instructions.
- Proof that partners have migrated.
- Exception process for partners not yet finished.

Never delete v1 just because metrics show zero calls for one week; partners may run quarterly, seasonal, or DR/failover jobs. Verify with contract owners and contractual retention periods.

## 11. Testing Contract Version Compatibility

A contract version is ready only with evidence from **both client and server**. A compiling WSDL, a booting endpoint, or a single v2 request returning HTTP 200 does not prove v1 still works or partner stacks interoperate.

### 11.1. Request/Response Test Matrix

| Test | Client | Server | Question to answer |
| --- | --- | --- | --- |
| v1 baseline | Client v1 | Server v1 | Does legacy behavior still match the published contract? |
| v1 after v2 deploy | Client v1 | Server with v1+v2 | Any regressions from shared code or new mappings? |
| v2 baseline | Client v2 | Server v2 | Do request/response/Fault match the new WSDL/XSD? |
| Wrong namespace | Client sends v1 QName to v2 route | Server v2 | Rejected or handled by explicit policy without misrouting? |
| Wrong endpoint | Client sends v2 payload to v1 route | Server v1 | Avoids silently falling back to v2? |
| Wrong SOAPAction | Action v1 with Body v2 | Server | Does mapping/action policy detect the mismatch? |
| Unknown enum/value | Client sends unknown value | Server/client | Do parser and business logic follow explicit policy? |
| Missing required field | Payload omits required element | Server | Does validation reject before business side effects? |
| Optional extension | Payload with/without optional v2 field | Server | Are default/omission semantics handled properly? |
| Response parsing | Server v2 response | Client v1 and v2 | Can old clients read it; if not, does version boundary prevent misrouting? |
| SOAP Fault | Fault v1/v2 | Version-matched client | Are Fault codes/details/actions classified accurately? |
| WS-Addressing | Action/To/RelatesTo per v1/v2 policy | Server/client | Do header versions and URI mappings align? |
| WS-Security | Signature/encryption policy per version | Server/client | Are signed parts, certs, algorithms, and trust accurate? |
| mTLS | Client certificate per route | Gateway/server | Are trust, identity mapping, and access policies accurate? |
| Retry/timeout | Old/new clients | Server | Are side effects idempotent per contract? |
| Concurrent versions | Multiple v1/v2 partners | Server | No cross-talk in JAXB contexts, tenants, aliases, endpoints, or metrics? |

### 11.2. Positive and Negative Tests Serve Different Goals

**Positive tests** prove valid requests are accepted and responses match the contract:

- Exact WSDL/XSD version with full import closure.
- SOAP Envelope version matching binding.
- Correct Body root QName.
- SOAPAction/WS-A Action matching operation.
- WS-Security/mTLS accepted per policy.
- Lossless JAXB round-trips.
- Responses and SOAP Faults serialized in the right version.

**Negative tests** prove the server rejects wrong versions or invalid policies:

- Unsupported namespaces.
- Body QName v1 sent to v2 route.
- Action mismatching operation or WSDL.
- Missing or malformed required fields.
- Untrusted certificates/signatures or wrong recipient keys.
- Disallowed WS-Addressing version.
- SOAP 1.1 request sent to a SOAP 1.2-only binding.
- Unknown version headers or nonexistent URLs.
- Requests with side effects not executed when validation or security fails.

Do not assert HTTP status alone: verify **the business service is never invoked** on rejected requests and no partial transaction data is written.

### 11.3. Test Contract v1 After Adding v2 Code

A common mistake is testing v2 thoroughly while skipping v1 regression tests. Preserve immutable fixtures:

~~~text
src/test/resources/contracts/orders/v1/
  create-order-request.xml
  create-order-response.xml
  create-order-invalid.xml
  create-order-fault.xml

src/test/resources/contracts/orders/v2/
  create-order-request.xml
  create-order-response.xml
  create-order-invalid.xml
  create-order-fault.xml
~~~

Sanitize sensitive data from fixtures and state expected outcomes clearly. Whenever XSDs change, test server serializers/unmarshallers, generated client code, and version-specific errors. If a v1 fixture fails after a v2 commit, investigate before releasing.

### 11.4. Testing Spring-WS Endpoints with `MockWebServiceClient`

`MockWebServiceClient` verifies payload dispatch and responses within the `ApplicationContext`. Example skeleton:

~~~java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

String request = """
    <ord:CreateOrderRequest
        xmlns:ord="urn:example:orders:v2">
      <ord:clientOrderId>WEB-42</ord:clientOrderId>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
    """;

client.sendRequest(withPayload(new StringSource(request)))
      .andExpect(noFault());
~~~

This is a **test skeleton** assuming `applicationContext` has the v2 endpoint, marshallers, and test doubles configured. `noFault()` checks only the absence of a Fault; complete tests need matchers/assertions for response QNames, values, actions/headers, and confirming the right endpoint executed. Use spies/fakes to ensure a v1 namespace never invokes a v2 handler.

`MockWebServiceClient` does not test reverse proxies, TLS/mTLS, HTTP security chains, actual URL routing, or WSDL GET endpoints. Pair it with tests at those layers.

### 11.5. Testing SOAP Clients with `MockWebServiceServer` and Response Fixtures

On the client side, `MockWebServiceServer` verifies `WebServiceTemplate` sends the expected payload and handles mock responses/Faults. The test suite should:

- Assert SOAP Body QNames by namespace version.
- Assert SOAPAction/WS-Addressing Action if used.
- Assert WS-Security headers/key references in permitted test configurations.
- Return v1/v2 response fixtures and verify JAXB unmarshalling.
- Return SOAP Faults and verify version-appropriate error mapping.
- Check that timeouts/retries never alter payload versions or correlation semantics.

Mock senders do not prove interoperability with real Java/.NET/Axis/CXF stacks or gateways. Run partner integration tests using real message captures and controlled compatible endpoints.

### 11.6. WSDL/XSD Compatibility Gate in CI

A pipeline can verify:

~~~text
1. Resolve WSDL and full import/include closure offline.
2. Validate all XSD files with an XML Schema processor.
3. Generate JAXB sources with pinned tool versions.
4. Diff WSDL/XSD against the previous release and classify breaking changes.
5. Compile v1 and v2 client fixtures.
6. Run v1/v2 endpoint positive/negative tests.
7. Run request/response/Fault wire compatibility tests.
8. Run WS-Security/TLS test profiles in a safe environment.
9. Fail the pipeline on v1 regressions or silent dependency contract changes.
~~~

Step 4 needs a schema-aware diff tool or manual review process; raw `git diff` alone cannot catch all breaking changes. Step 8 uses test keys/certificates—never place production private keys in CI fixtures.

## 12. WS-Security, WS-Addressing, and SOAP Faults Must Follow Contract Versions Too

Versioning only the Body XSD while forgetting SOAP Headers is a frequent source of mismatches.

### 12.1. WS-Addressing Action

If v1/v2 use separate action URIs:

~~~text
v1 request: urn:example:orders:v1/CreateOrder
v2 request: urn:example:orders:v2/CreateOrder
~~~

WSDL and clients must declare and send matching values. With WS-Addressing 1.0, the `wsa:Action` SOAP Header QName uses namespace `http://www.w3.org/2005/08/addressing`; do not confuse the header namespace with the payload namespace. If a service supports WS-Addressing August 2004 simultaneously, document accepted addressing versions clearly. **Payload contract version and WS-Addressing version are two independent axes.**

### 12.2. WS-Security Policy

v1 and v2 may require different policies, such as:

- v1 accepts an older certificate during migration; v2 mandates a new certificate.
- v2 requires signing additional SOAP Header/Body parts.
- v2 upgrades algorithm suites or mandates timestamps/replay protection.
- Recipient encryption certificates change during key rotation.
- mTLS trust/identity mappings change when partners rotate organizations or certs.

Never let clients pick a security profile via an unauthenticated arbitrary header. Bind policies to endpoints, partner identities, or contract configurations, and test policy enforcement thoroughly.

### 12.3. SOAP Faults Are Part of the Contract

Success responses are not the only thing needing versioning. Each version must specify:

- Fault codes/QNames and sender/receiver semantics.
- Detail schemas and possible fields.
- Which errors are retryable and which are not.
- Mapping from validation/security/business exceptions to SOAP Faults.
- SOAP 1.1 `faultcode`/`faultstring`/`detail` vs. SOAP 1.2 `Code`/`Reason`/`Detail`.
- Fault Action if WS-Addressing is required.

If v2 changes a Fault code while a v1 client calls the wrong endpoint, retry logic may misbehave or duplicate transactions. Test error paths per contract version, not just happy paths.

### 12.4. WS-Policy Does Not Replace a Version Registry

A policy assertion describes addressing/security requirements, but it does not manage WSDL/XSD history or deprecation schedules. Distribute policies alongside their matching WSDL release and never silently mutate them at the same URL. If partners fetch policies separately, tie each policy to its contract release/checksum.

## 13. Troubleshooting: Detecting Contract Version Mismatches

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| HTTP 404 on v2 endpoint | URL not deployed, wrong proxy route, or wrong WSDL address. | Compare public URL, servlet mapping, gateway route, and `soap:address`. |
| SOAP Fault: endpoint not found | Payload root QName/namespace has no mapping. | Inspect full QName `{namespace}localPart`; compare `@PayloadRoot` v1/v2. |
| Body matches yet `ActionNotSupported` | Wrong SOAPAction/WS-A Action or mapping expects another version's action. | Compare WSDL binding, action URI, and Header namespace. |
| JAXB `UnmarshalException` | Client/server using different models/schemas, wrong root QName, or missing required field. | Capture redacted fixture, check schema version and `JAXBContext`. |
| `unexpected element` in response | Server returned v2 namespace to a v1-only client. | Check response QName, `ObjectFactory`, and endpoint route. |
| Client v1 suddenly fails after v2 deploy | Shared XSD/import altered, shared mapper regression, or misrouted endpoint. | Run v1 fixtures, diff WSDL/XSD closure, and verify deployment routing. |
| WSDL v2 imports XSD v1 | `schemaLocation` or catalog mapping was not updated. | Resolve all imports/includes and check each schema's `targetNamespace`. |
| WSDL downloads yet client calls wrong host | `soap:address` has dev/internal hostname or proxy rewrite bug. | Inspect published WSDL from partner network and runtime URL. |
| JAXB generated packages collide on class names | Binding customization failed to separate v1/v2 packages. | Inspect XJC output, `ObjectFactory`, and context path. |
| v1 request handled by v2 handler | Endpoint mapping lacks namespace guard or ambiguous fallback route. | Test exact QName, servlet routes, and mapping precedence. |
| v2 request to v1 route succeeds | v1 endpoint accepts too broadly or schema/namespace stayed identical unintentionally. | Check root QName/validation; reject version mismatches explicitly. |
| WS-Security v1 passes, v2 fails | Policy, key identifier, certificate, signed parts, or algorithms differ. | Compare WS-Policy, WSS4J config, cert trust, and message captures. |
| mTLS v2 fails while v1 passes | v2 gateway has different trust/issuer/hostname policy or endpoint cert changed. | Inspect TLS handshake logs, chain/SAN, client cert identity, and trust anchors. |
| WS-Addressing response does not correlate | `RelatesTo`/output Action belongs to another version or request `MessageID` dropped. | Capture request/response Headers and compare namespaces and relationships. |
| Client parses response yet business result is wrong | Semantic version mismatch: field kept type/QName but changed meaning. | Check units, rounding, currency, defaults, and mapping semantics. |
| Fault v2 triggers infinite client retries | New Fault code/detail unmapped in retry categories. | Review error contract, retryability, and idempotency. |
| Client caches stale contract | Unversioned contract URL or unclear cache policy. | Check URLs, ETag/checksums, cache-control headers, and release registry. |
| XSD import relies on Internet | Contract release missing dependency closure or uses `latest` URI. | Bundle approved schemas, pin versions, and test offline. |
| v1 endpoint removed prematurely | Sunset based only on short-term traffic. | Check partner inventory, batch/DR schedules, and owner sign-off. |
| v2 rolled back while DB already wrote v2 semantics | No migration/reconciliation plan. | Inspect writes, idempotency, compensation, and persisted records. |

### 13.1. Ordered Investigation Steps

~~~text
1. Identify which WSDL/XSD release the client uses (version + checksum).
2. Identify the actual HTTP URL, context path, servlet mapping, and gateway route.
3. Capture the redacted SOAP Envelope: SOAP version, Body QName, Action, headers.
4. Compare namespace URI and localPart against endpoint mappings.
5. Check SOAPAction/WS-Addressing Action and WSDL binding.
6. Verify XSD import/include closure and JAXB generated packages/contexts.
7. Check WS-Security, certificates/trust, mTLS, and WS-Policy for that version.
8. Separate HTTP errors, SOAP Faults, JAXB validation errors, and business errors.
9. Run v1/v2 regression fixtures and check for unintended side effects.
10. Adjust only the mismatched contract boundary.
~~~

Never tweak namespace, URL, SOAPAction, XSD, JAXB packages, and security policy all at once "just to make it work." Change one axis at a time, capture real requests/responses, and re-test the affected client.

## 14. Scenario Exercises with Suggested Answers

### Scenario A — Adding Only Optional `currency`

v1 has decimal `amount`; v2 wants to add `currency` without changing `amount` semantics. Most clients ignore unknown elements, while one partner uses a strict parser.

**Answer:** You cannot conclude an additive change is compatible solely from `minOccurs="0"`. Test the strict partner's parser. You may keep the major namespace if contract policy permits, publishing a revision/changelog and confirming with affected clients. Without proof of compatibility, offer a parallel v2 contract.

### Scenario B — Changing URL Without Changing XML

The system moves from an old hostname to a new API gateway. XSD, QNames, SOAPAction, Faults, and security profile stay identical.

**Answer:** Keep the namespace and contract release; update endpoints/discovery or publish environment-specific addresses. This is a transport/deployment change, not an XML major version change. Verify DNS, TLS SANs, mTLS, firewalls/allowlists, and WSDL `soap:address`.

### Scenario C — Keeping URL, Changing Namespace

The server wants to keep `/ws` while adding namespace v2 and a v2 `@PayloadRoot` mapping.

**Answer:** Feasible if gateways and partners accept one endpoint serving multiple payload versions. Route QNames, JAXB contexts, schemas, actions, Faults, and security policies accurately per version, and test v1/v2 concurrently. If intermediaries cannot distinguish messages/contracts at one URL, separate endpoints are clearer.

### Scenario D — Endpoint `/v2` Still Uses Namespace v1

A team adds `/soap/orders/v2` while copying v1 WSDL/XSD verbatim, calling it a new contract version.

**Answer:** Not necessarily a v2 contract. If only the route changed, it is merely a deployment alias for v1. If semantics or XML changed, introduce a new major namespace/schema or document explicitly why the namespace stayed and how partners identify the contract. Never let URL names substitute for real contract metadata.

### Scenario E — New Namespace but Stale WSDL

WSDL v1 remains published at the old URL, while the imported XSD file of the same name is overwritten with schema v2.

**Answer:** This violates contract release immutability. Clients re-fetching WSDL v1 receive schema v2. Restore schema v1 at the old location, publish a versioned dependency path for v2, and audit checksums, import closures, and cache policies.

### Scenario F — JAXB `CreateOrderRequest` Class Name Collision

v1 and v2 both generate `CreateOrderRequest.java` in the same package because no binding customization exists. Builds fail or marshallers confuse versions.

**Answer:** Separate generated packages by namespace/contract, and configure matching `JAXBContext`s or separate marshallers. Never change XML namespaces just to fix a Java package clash; namespace versions are governed by the contract.

### Scenario G — Adding an Enum Value Breaks Old Clients

Server v2 adds `ON_HOLD` to the status enum. A v1 client uses a closed Java enum and throws on unrecognized values.

**Answer:** This can be a breaking change even though XSD only added an enumeration value. Keep v1 status semantics/sets stable or introduce a v2 contract for clients ready for the new value; test real generated clients, not just XML validators.

### Scenario H — WSDL v2 Uses SOAPAction v1

Payload namespaces and XSDs are v2, yet the SOAP binding copied v1's `soapAction`. Client v2 receives `ActionNotSupported`.

**Answer:** Synchronize input/output/fault actions in WSDL with endpoint mappings and clients. Distinguish HTTP `SOAPAction` from WS-Addressing `wsa:Action`; fix the right layer and add fixture tests for requests and responses.

### Scenario I — WS-Security Policy Changes Without Namespace Changes

v2 requires signing an additional header and a new certificate, yet the team keeps the same endpoint and namespace because the Body did not change.

**Answer:** The XML payload can keep its namespace if the vocabulary did not change, yet the security contract changed. Version and publish the policy explicitly, consider a separate endpoint to isolate trust/certificate rollout, and test partner capabilities. Never silently force all clients on one endpoint to upgrade security simultaneously.

### Scenario J — Client v1 Mistakenly Calls Endpoint v2

A client configures the v2 URL while still serializing v1 payloads. The v2 endpoint tries falling back to the v1 mapper "for compatibility."

**Answer:** Silent fallbacks hide misconfigurations and make version routing hard to audit. Reject route/payload mismatches with clear contract errors by default. Allow aliases or compatibility adapters only when intentionally designed, published, and tested—never by guessing versions.

### Scenario K — Sunsetting v1 When Traffic Hits Zero

Metrics show zero v1 requests for 10 days. One partner runs month-end batches and a DR endpoint used only during failovers.

**Answer:** Never retire based on a brief quiet window. Confirm partner inventories, batch/DR schedules, owners, and retention windows; issue sunset notices per agreement and obtain sign-off.

### Scenario L — Rolling Back Server to v1 After Database Wrote v2

v2 introduced new order states unknown to v1 code; rolling back the application to v1 prevents old clients from parsing those states.

**Answer:** Binary rollback does not revert contracts or data. Before rollout, define database/domain value compatibility policies, translations, or feature gating for v2 until migrations are safely reversible. Design reconciliation/compensation if side effects already occurred.

## 15. Contract Version Review and Release Checklist

| Item | Acceptance criteria |
| --- | --- |
| Change classification | Classified as patch/additive or breaking across XML, semantics, and security—not just code diffs. |
| Namespace | Request/response/type/Fault QNames reflect the contract major version; prefixes are not treated as versions. |
| Endpoint | v1/v2 URLs, servlet mappings, proxy routes, addresses, and service discovery align. |
| WSDL artifact | Contract release includes entry WSDL, checksums, changelog, owner, and distribution URL. |
| XSD closure | All imports/includes pinned; no `latest` references or silent file overwrites. |
| SOAP binding | SOAP 1.1/1.2, `Content-Type`, `SOAPAction`, and bindings match each version. |
| WS-Addressing | `Action`/`To`/`RelatesTo`/`ReplyTo` and addressing version stay consistent when required. |
| WS-Policy / WS-Security | Tokens, signatures, encryption, algorithms, certificates, and timestamp policies match the version. |
| JAXB | Packages/context paths cleanly separated; generated code reproducible from exact XSD releases. |
| Spring-WS mapping | `@PayloadRoot`, action mappings, endpoint URLs, and validation schemas never misroute. |
| Application mapping | Version-specific DTOs map cleanly to use cases/domain without semantic loss. |
| Fault contract | Fault codes/details/actions and retryability defined and tested per version. |
| Positive tests | Valid v1/v2 fixtures pass; request/response round-trips succeed. |
| Negative tests | Wrong namespace/action/endpoint, invalid schema, and invalid security rejected before side effects. |
| Regression | Client v1 continues working after server v2 deploys. |
| Partner certification | Client runtime, certificates, endpoints, WSDL checksums, and test evidence confirmed by partners. |
| Rollout | Canary per partner/traffic, versioned metrics, and conditional rollback ready. |
| Deprecation | v1 sunset has dates, notices, owner, partner sign-off, and batch/DR traffic verification. |
| Operations | Logs/metrics redact secrets; alerts exist for fault rates, validation errors, and version mismatches. |

### 15.1. Final Go/No-Go Questions Before Release

Before merging/releasing, the team should answer in writing:

1. Which breaking changes prevent the old contract from continuing unchanged?
2. Must clients run v1 and v2 concurrently?
3. Do the namespace, endpoint, and published WSDL/XSD all state the same version?
4. Is the contract's import/include closure pinned and buildable offline?
5. Do v1 clients have passing regression tests against the new server?
6. Have v2 clients passed partner certification under real SOAP bindings and security?
7. If failures happen after shifting traffic, are both technical and data rollbacks safe?
8. Who owns partner migration, deprecation, and sunset?

If any production-impacting question cannot be answered, the new version is not ready merely because the build passes.

## 16. References and Guiding Principles

The following official specifications and documentation help verify contract structures and APIs:

- **W3C — [Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/wsdl.html)**: definitions, types, messages, `portType`, binding, service, and port.
- **W3C — [XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/)**: schema composition, element/type declarations, and validation structure.
- **W3C — [XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/)**: built-in types, facets, and datatype semantics.
- **W3C — [Namespaces in XML](https://www.w3.org/TR/xml-names/)**: namespace URIs, prefixes, and expanded names/QNames.
- **W3C — [SOAP 1.1](https://www.w3.org/TR/SOAP/)** and **[SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/)**: Envelope, processing model, binding, and Fault.
- **W3C — [WS-Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/)** and **[SOAP Binding](https://www.w3.org/TR/ws-addr-soap/)**: addressing properties, Action, and SOAP Header processing.
- **Spring Web Services — [Reference Documentation 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: contract-first, endpoint mapping, WSDL publication, JAXB, and testing.
- **Spring Web Services — [@PayloadRoot API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/annotation/PayloadRoot.html)**: namespace/localPart mapping.
- **Spring Web Services — [DefaultWsdl11Definition API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html)**: WSDL 1.1 generation configuration.
- **Spring Web Services — [Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html)**: JAXB context path/classes configuration and marshalling.

API names, artifact versions, and `javax`/`jakarta` packages vary across Spring-WS/JAXB generations. Pin dependencies and consult Javadoc for your exact runtime version. Major/minor rules in this lesson are **organizational governance conventions**, not a built-in SOAP version negotiation protocol.

### Takeaways

- **Namespace versioning** identifies XML vocabularies/QNames; **endpoint versioning** controls routing/deployment paths; **published contract versioning** preserves WSDL/XSD/policies as verifiable artifacts. The three can work together without substituting for one another.
- Classify changes by **wire compatibility and semantics**, not only by whether XSD still validates. Adding enums, changing units, or changing Fault semantics can still break clients.
- On breaking changes, publish a new major namespace/WSDL/XSD; consider a separate endpoint when isolation, routing, or security boundaries demand it. Keep old contracts immutable throughout their support window.
- Spring-WS can map multiple namespaces with `@PayloadRoot`; use separate adapters/JAXB DTOs per version and map into the application service when semantics align.
- SOAPAction, WS-Addressing Action, SOAP bindings, WS-Security policies, and Fault models are all part of the contract version—never version only the Body.
- Safe rollouts need **parallel server support, partner certification, canaries, metrics, rollback, and sunset**. Never retire v1 based on short-term traffic dips or assume all partners upgrade together.
- **Compatibility tests must be bidirectional and include negative cases**: request/response/Fault, wrong QName/action/endpoint, certificates/security, and v1 regressions on the new server.
