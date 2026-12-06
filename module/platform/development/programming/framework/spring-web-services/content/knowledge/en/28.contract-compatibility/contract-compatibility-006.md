# Supporting Old and New Contracts in Parallel with Explicit Routing

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, contract-first SOAP services use WSDL/XSD as the wire contract, JAXB to map XML, and Spring Web Services (Spring-WS) to dispatch requests to endpoints. When multiple partner systems upgrade at different times, modifying an XSD in place can break old clients. This lesson teaches how to keep an old contract running, release a new contract, and route each request unambiguously.

After this lesson, you will be able to distinguish backward, forward, wire, and semantic compatibility; version namespaces, WSDLs, URIs, and SOAPActions; use QNames in Spring-WS; implement v1/v2 adapters; design a migration/deprecation roadmap; and run compatibility tests.

## 1. Integration Scenario

An Order service has been serving v1 to multiple clients. Requests contain `orderId`, `customerCode`, `orderDate`, and `items`. A new project needs `currency`, `unitPrice`, `deliveryWindow`, and attachments. Several old clients generated JAXB classes from WSDL v1 and cannot upgrade immediately.

Editing XSD v1 to add required fields would prevent old clients from sending valid data. Changing the namespace or response shape could break old JAXB client parsing. Changing `SOAPAction`, signed parts, or SOAP version could break security or bindings.

The goal is to keep v1 operating under its published contract, open v2 under its own identifier, allow both versions to coexist during the transition window, and retire v1 only after proving consumers have migrated.

## 2. Compatibility Dimensions

| Type | Question | Example |
| --- | --- | --- |
| Backward compatibility | Does the new server accept requests from old clients? | V1 adapter keeps accepting v1 XML. |
| Forward compatibility | Do old clients understand new responses? | Parsers allow ignoring unknown optional fields. |
| Wire compatibility | Are QNames, namespaces, headers, and media types preserved? | V1 namespace remains unchanged. |
| Schema compatibility | Is XML valid against the consumer's schema? | Adding an optional element can still break strict validators. |
| Semantic compatibility | Does data preserve its meaning? | Meaning of `quantity=0` stays constant. |
| Security compatibility | Do signatures, encryption, tokens, and policies still match? | V1 clients still sign SOAP Body per v1 policy. |
| Operational compatibility | Are Faults, timeouts, size limits, and SLAs preserved? | V2 MTOM exceeds legacy gateway size limits. |

You cannot declare a change safe merely because it is additive. Consumers may validate strictly against an old schema snapshot or reject unknown elements. Semantic changes are even more dangerous than XML structural changes.

## 3. Versioning Mechanisms

| Mechanism | Example | Role |
| --- | --- | --- |
| Namespace | `urn:example:orders:v1` / `urn:example:orders:v2` | Creates distinct QNames inside SOAP Body. |
| WSDL artifact | `orders-v1.wsdl` / `orders-v2.wsdl` | Distributes versioned contracts for code generation. |
| XSD artifact | `orders-v1.xsd` / `orders-v2.xsd` | Keeps schemas and imports stable per version. |
| Endpoint URI | `/ws/orders/v1` / `/ws/orders/v2` | Gateway policies, deployments, and rollouts. |
| SOAPAction | `urn:example:orders:v1/SubmitOrder` | Additional binding/routing metadata. |
| Security profile | Policy v1/v2 | Controlled evolution of tokens, signed parts, and algorithms. |

It is recommended to pair namespace versioning with WSDL artifact versioning. URIs can help isolate gateways/deployments. `SOAPAction` is only an auxiliary signal, never identity or authorization.

### 3.1. Namespace Versioning

```xml
<!-- Contract v1 -->
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1">
    ...
</ord:SubmitOrderRequest>

<!-- Contract v2 -->
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v2">
    ...
</ord:SubmitOrderRequest>
```

Both elements share the local name but have different QNames because their namespace URIs differ. An XML prefix is just an alias; changing the prefix while keeping the namespace URI does not change the QName. A namespace URI is a wire identifier, not necessarily a URL meant to load in a browser.

### 3.2. Endpoint URIs Do Not Automatically Route in Spring-WS

Spring-WS typically dispatches via an `EndpointMapping` such as `PayloadRoot` mapping rather than path-based `@PostMapping` like Spring MVC. If two URIs enter the same `MessageDispatcherServlet`, identical QNames can still hit the same handler. To make a URI a true boundary, use separate servlets/contexts, a tested custom `EndpointMapping`, or separate deployments/backends. Within a shared servlet, versioned QNames are the simplest way to distinguish payloads.

## 4. Two Contracts, One Application Core Architecture

```mermaid
flowchart TD
    C1["Legacy client v1"] --> W1["WSDL / XSD v1"]
    C2["New client v2"] --> W2["WSDL / XSD v2"]
    W1 --> D["Spring-WS MessageDispatcher"]
    W2 --> D
    D --> E1["@Endpoint QName v1"]
    D --> E2["@Endpoint QName v2"]
    E1 --> A1["V1 mapper"]
    E2 --> A2["V2 mapper"]
    A1 --> CMD["Canonical application command"]
    A2 --> CMD
    CMD --> S["Application service / domain"]
    S --> M1["V1 response mapper"]
    S --> M2["V2 response mapper"]
    M1 --> E1
    M2 --> E2
```

Each version has its own JAXB DTOs. Adapters translate DTOs into internal commands/queries. The domain holds shared business rules when semantics truly match; separate response mappers convert results back into each version's XML shape. Never use JAXB DTOs directly as database entities/models.

## 5. Naming Conventions and Governance

| Component | v1 | v2 |
| --- | --- | --- |
| Namespace | `urn:example:orders:v1` | `urn:example:orders:v2` |
| XSD | `orders-v1.xsd` | `orders-v2.xsd` |
| WSDL | `orders-v1.wsdl` | `orders-v2.wsdl` |
| JAXB package | `com.example.orders.contract.v1` | `com.example.orders.contract.v2` |
| SOAPAction | `...:v1/SubmitOrder` | `...:v2/SubmitOrder` |
| Telemetry | `contract_version=v1` | `contract_version=v2` |

Never use `latest`/`current` as stable wire versions. Every change needs a changelog and clear rules: patches do not alter wire behavior; additive/minor changes keep namespaces only when consumer tests prove compatibility; breaking changes create a new major contract. This is an organizational convention, not an automatic feature of WSDL.

## 6. XSD v1/v2 and Breaking Fields

V1 may define `orderId`, `customerCode`, `orderDate`, and `items`. V2 uses a different namespace and adds required `currency`, per-item `unitPrice`, and optional `deliveryWindow`.

Abbreviated v2 declaration example:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v2"
    elementFormDefault="qualified">
  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="customerCode" type="xs:string"/>
        <xs:element name="orderDate" type="xs:date"/>
        <xs:element name="currency" type="xs:string"/>
        <xs:element name="deliveryWindow" minOccurs="0">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="from" type="xs:dateTime"/>
              <xs:element name="to" type="xs:dateTime"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Do not add a required `currency` directly to v1 when old clients do not send it. The v1 adapter may supply a default only from an approved partner/business profile; never guess currency from address or locale, and never default monetary values to `0`. If required data is missing, return a business Fault without creating an order.

## 7. Publishing Two WSDLs/XSDs with Spring-WS

Spring-WS can publish multiple `WsdlDefinition` beans in the same context. Configuration example:

```java
@Configuration
public class ContractConfiguration {

    @Bean
    XsdSchema ordersV1Schema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));
    }

    @Bean
    XsdSchema ordersV2Schema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v2.xsd"));
    }

    @Bean(name = "orders-v1")
    DefaultWsdl11Definition ordersV1(XsdSchema ordersV1Schema) {
        var wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersV1Port");
        wsdl.setLocationUri("/ws/orders/v1");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setSchema(ordersV1Schema);
        return wsdl;
    }

    @Bean(name = "orders-v2")
    DefaultWsdl11Definition ordersV2(XsdSchema ordersV2Schema) {
        var wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersV2Port");
        wsdl.setLocationUri("/ws/orders/v2");
        wsdl.setTargetNamespace("urn:example:orders:v2");
        wsdl.setSchema(ordersV2Schema);
        return wsdl;
    }
}
```

With `MessageDispatcherServlet` mapped to `/ws/*`, bean names typically expose `/ws/orders-v1.wsdl` and `/ws/orders-v2.wsdl`. Inspect the actual published WSDL: messages, `portType`, bindings, SOAP version, actions, schema imports, and `soap:address`. Simple generators do not emit every MIME/WS-Policy profile automatically; complex contracts may need static WSDLs.

### 7.1. Schema Imports

Inventory all WSDL imports and XSD imports/includes/redefines, and test downloading them from external environments. Auth policies, URL rewriting, and caching must be consistent across the entire dependency closure. Never publish a WSDL while imported XSDs unexpectedly return 403.

### 7.2. Never Overwrite WSDL v1

Never update the contents at `orders-v1.wsdl` to v2. Client codegen and caches may rely on the v1 snapshot. Publish new versions at a distinct artifact/namespace.

## 8. Routing by QName with `@PayloadRoot`

Spring-WS uses `PayloadRootAnnotationMethodEndpointMapping` to map payloads by namespace URI and `localPart`.

```java
@Endpoint
public class OrderEndpoint {

    @PayloadRoot(namespace = "urn:example:orders:v1",
                 localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderV1Response submitV1(
            @RequestPayload SubmitOrderV1Request request) {
        CanonicalSubmitOrder command = v1Mapper.toCommand(request);
        return v1Mapper.toResponse(service.submit(command));
    }

    @PayloadRoot(namespace = "urn:example:orders:v2",
                 localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderV2Response submitV2(
            @RequestPayload SubmitOrderV2Request request) {
        CanonicalSubmitOrder command = v2Mapper.toCommand(request);
        return v2Mapper.toResponse(service.submit(command));
    }
}
```

JAXB types and mappers are generated/application abstractions. The v1 QName is `{urn:example:orders:v1}SubmitOrderRequest`; the v2 QName is `{urn:example:orders:v2}SubmitOrderRequest`. Identical `localPart`s still route distinctly thanks to namespaces.

Never compare raw XML prefixes or `localPart` alone. If a custom `EndpointMapping` ignores namespaces, v2 requests can accidentally route into v1.

### 8.1. Mapping Order

Spring-WS can register multiple `EndpointMapping` beans. A higher-priority custom action/path mapping can intercept requests ahead of payload-root mapping. Set explicit ordering and test every QName/Action combination; unknown QNames must be rejected rather than falling back to a default.

## 9. `SOAPAction` as an Additional Constraint

SOAP 1.1 commonly uses the HTTP `SOAPAction` header; SOAP 1.2 typically places action in the `application/soap+xml` media type or binding. `SOAPAction` can be absent, wrong, or rewritten by proxies. When a contract requires action, check the exact value and consistency with QName. Never use action as identity, authorization, or a downgrade mechanism.

Spring-WS provides `SoapActionEndpointMapping` when action-based mapping is genuinely required. When combining it with `PayloadRoot` mapping, control precedence and test missing/wrong actions. A v2 Body with a v1 action should be rejected per policy, not rerouted to the v1 handler.

## 10. URI Routing and Message Routing

You can expose `/ws/orders/v1` and `/ws/orders/v2`. However, URI routing is real only if servlets, contexts, custom mappings, or gateway deployments enforce it. A shared servlet can receive both URIs and still dispatch purely by QName.

| Model | Routing | Best suited for |
| --- | --- | --- |
| One servlet, versioned QNames | Dispatcher selects by namespace. | Shared application and policies. |
| Separate servlets/contexts | Each context keeps separate endpoint mappings. | Separate lifecycles or filters needed. |
| Separate deployments | Gateway routes to version-specific backends. | Independent rollback or legacy runtimes. |

Never build routers using substring matching on `SOAPAction`; use exact QName/URI allowlists, default deny, and tests for URL/payload mismatches.

## 11. Adapter Layer and Canonical Model

Adapters translate versioned DTOs into internal commands/queries. Dedicated response mappers translate domain results back to v1/v2 responses.

```java
public final class SubmitOrderV1Mapper {

    public CanonicalSubmitOrder toCommand(
            SubmitOrderV1Request request,
            ApprovedPartnerProfile profile) {

        return new CanonicalSubmitOrder(
            request.getOrderId(),
            request.getCustomerCode(),
            profile.getDefaultCurrency(),
            mapItems(request.getItems()));
    }
}
```

This example assumes `profile` is authenticated and `defaultCurrency` is approved. Never trust tenant or currency values asserted unverified inside a SOAP body, and never invent values unless business rules specify them.

Adapters must explicitly handle fields, enums, dates/timezones, decimal precision, defaults, Fault mappings, and attachment rules. Never swallow unknown values and report success.

## 12. Additive vs. Breaking Changes

| Change | Potentially compatible? | What to check |
| --- | --- | --- |
| Add optional element | Possibly | Strict validators, JAXB, ordering, unknown elements. |
| Add operation | Usually low impact | Codegen and dispatch. |
| Add enum value | Uncertain | Consumer enum bindings. |
| Add required element | Usually breaking | Old clients omit it. |
| Change string to date | Breaking | Lexical format and generated types. |
| Change namespace | Breaking wire change | QNames and signature references. |
| Change element order | Potentially breaking | `xs:sequence`. |
| Change business meaning | Semantic breaking | Business calculations and defaults. |
| Change Fault shape | Potentially breaking | Client switches and retry behavior. |
| Change security profile | Security breaking | WSS4J algorithms, keys, signed parts. |

## 13. Separating Contract Version, SOAP Version, and Security Profile

Three independent concepts:
- Contract version: namespaces, XSD/WSDL, and business payloads.
- SOAP version: Envelope namespace, HTTP media type, and 1.1/1.2 bindings.
- Security profile: tokens, signatures, encryption, certificates, and algorithms.

V2 does not have to use SOAP 1.2. If v2 changes WS-Security policies, version policies/endpoints/provisioning separately without altering shared config in a way that breaks v1 verification.

## 14. Versioned SOAP Faults

Each version needs a Fault mapper with the right namespace/detail. Never return v2 details from a v1 endpoint. Distinguish contract mismatches, schema validation errors, WSS4J failures, business rejections, timeouts, and infrastructure errors. Public Faults must never expose stack traces, keystore paths, tokens, or tenant data.

Never turn an unknown QName into `OrderNotFound`. Unsupported contract and business error are different categories requiring different retry behavior and telemetry.

## 15. Security When Serving Versions in Parallel

Define which partners may invoke which versions, along with scopes/roles, WS-Security signatures/encryption/Timestamps, certificate rotation, rate/size limits, and attachment integrity. Check mismatches across URL, QName, `SOAPAction`, and security profile. Never let an unauthenticated request header select a weaker profile. Legacy algorithms may remain only with a documented owner, risk acceptance, and deprecation date.

## 16. Idempotency and Side Effects During Dual Run

Never send the same write command through both v1 and v2 just to compare responses if both can commit. Use protected business request IDs/idempotency keys, transaction boundaries, unique constraints, and reconciliation. Shadow validation should be side-effect-free, using test data or approved environments with a kill switch. Never mirror credentials or sensitive data to unauthorized environments.

## 17. Migration Roadmap

```mermaid
flowchart TD
    A["Inventory v1 consumers"] --> B["Freeze and archive v1 contract"]
    B --> C["Design v2 schema, WSDL and policy"]
    C --> D["Deploy v1 and v2 mappings"]
    D --> E["Contract and partner tests"]
    E --> F["Pilot selected consumers"]
    F --> G["Observe usage, faults and latency"]
    G --> H{"Consumers migrated?"}
    H -->|No| F
    H -->|Yes| I["Announce deprecation window"]
    I --> J["Stop new v1 onboarding"]
    J --> K["Retire v1 after approval"]
```

1. **Inventory:** record partners, owners, WSDL snapshots, SOAP versions, actions, security profiles, operations, and traffic. Never rely solely on `User-Agent` or self-reported headers.
2. **Freeze v1:** archive WSDLs/XSDs, checksums, fixtures, and changelogs.
3. **Publish v2:** new namespace/WSDL/XSD, separate JAXB classes, endpoint/security mappings.
4. **Pilot:** select partners and test real clients, faults, security, attachments, and throughput.
5. **Observe:** metrics by version/partner/operation; watch periodic batch jobs.
6. **Deprecate:** announce replacement, sunset date, test endpoint, migration guide, and exception process.
7. **Retire:** only after owner/partner/operations sign-off, sufficient observation, and a rollback/reconciliation plan.

## 18. Deprecation and Sunset

Clearly communicate the retiring version/namespace/URL, announcement and cutoff dates, affected partners, replacement WSDL/XSD/SDK, security changes, and contacts. HTTP `Deprecation`/`Sunset` headers can supplement notices if infrastructure/clients support them; they do not replace B2B communications. Never delete v1 just because 7-day metrics hit zero if consumers run monthly or quarterly batches.

## 19. Telemetry per Version

Track request counts, operations, authenticated partners, Fault categories, validation/mapping failures, latency, attachment bytes, WSS4J failures, retries/idempotency conflicts, and last-seen timestamps. Labels must have low cardinality; never use `orderId`, tokens, raw `Content-ID`, or payloads. Derive partner/version labels only from authenticated principals.

## 20. Contract Publication and URLs

WSDLs/XSDs may be public, partner-only, or offline depending on policy. Inspect v1/v2 WSDL `service`/`port`/`binding`/`address`, XSD imports, `schemaLocation`, URL rewriting, auth, caching, and hostnames. Never leave `soap:address` pointing to `localhost` or internal DNS. Separate authorization for `GET` contracts from `POST` SOAP calls. Keep v1 artifacts archived for audits even after production endpoints retire.

## 21. Selecting the Right Contract on the SOAP Client

Each client should generate JAXB classes from its respective WSDL into separate packages:

```text
client-v1:
  orders-v1.wsdl
  com.example.orders.contract.v1

client-v2:
  orders-v2.wsdl
  com.example.orders.contract.v2
```

Keep `JAXBContext`, `ObjectFactory`, marshallers, and unmarshallers matched per version. If SOAP version, MTOM, TLS, WSS4J policy, or endpoints differ, configuring separate `WebServiceTemplate` beans is usually easier to review. Never alter global senders/interceptors for v2 in ways that break v1 clients.

## 22. Detecting Payload/Version Mismatches

Mismatches include v1 URI with v2 QName, v2 URI with v1 QName, v2 QName with v1 `SOAPAction`, and v1 WSDL with unsupported media types/bindings. Reject per policy before business logic and record a metric. Never try parsing as v1 and falling back to v2 on error: behavior becomes parser-dependent and introduces downgrade/ambiguity risks.

## 23. Testing Routing with Spring-WS Test

```java
@SpringJUnitConfig(SoapTestConfiguration.class)
class ContractVersionRoutingTest {

    @Autowired
    ApplicationContext context;

    @Test
    void routesV1ByPayloadQName() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        String envelope = """
            <soap:Envelope
              xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
              xmlns:v1="urn:example:orders:v1">
              <soap:Body>
                <v1:SubmitOrderRequest>
                  <!-- Required fields omitted in this abbreviated example -->
                </v1:SubmitOrderRequest>
              </soap:Body>
            </soap:Envelope>
            """;

        client.sendRequest(
            withSoapEnvelope(new StringSource(envelope)))
            .andExpect(payload(
                new StringSource("<v1:SubmitOrderResponse/>")));
    }
}
```

This is a skeleton requiring imports, test configuration, generated JAXB classes, and appropriate matchers. Real tests must supply XSD-valid request fields. Add tests for v2, unknown namespaces, and action mismatches, and verify the application service triggers zero side effects when contracts are invalid.

### 23.1. Testing WSDL Output

`GET` the v1/v2 WSDLs and verify `targetNamespace`, `portType`, SOAP binding, action, `soap:address`, and schema imports. HTTP 200 alone does not prove the WSDL is valid.

## 24. Contract Compatibility Test Matrix

| ID | Case | Expected outcome |
| --- | --- | --- |
| C01 | Valid v1 request | V1 mapper/handler. |
| C02 | Valid v2 request | V2 mapper/handler. |
| C03 | Same `localPart`, different namespace | Routed by exact QName. |
| C04 | Different prefix, same namespace | Still routes accurately. |
| C05 | Unknown namespace | Reject, no fallback. |
| C06 | V1 URI, v2 QName | Reject or handle per published rule, no downgrade. |
| C07 | V2 QName, v1 `SOAPAction` | Reject mismatch. |
| C08 | WSDL v1 | V1 contract stays stable. |
| C09 | WSDL v2 | V2 contract is accurate. |
| C10 | Imported XSDs | Full dependency closure downloadable. |
| C11 | Client v1 response | Validates under v1. |
| C12 | V2 required `currency` missing | Rejected before side effects. |
| C13 | V1 without `currency` | Approved rule or clear rejection. |
| C14 | Fault v1/v2 | Detail namespace matches version. |
| C15 | WS-Security v1 | Signed parts/keys/trust accurate. |
| C16 | WS-Security v2 | V2 policy does not break v1. |
| C17 | MTOM v2 | CID, size, and integrity accurate. |
| C18 | SOAP 1.1/1.2 | Binding/media type unambiguous. |
| C19 | Retry with same idempotency key | No duplicate side effects. |
| C20 | V1 sunset | Controlled rejection; v2 keeps running. |

## 25. Shadow Traffic and Dual Run

Shadow pipelines should only transform/validate or compare read-only outputs—never commit write commands. If mirroring production traffic, obtain data approval, apply masking, and isolate credentials and environments. Include a kill switch, load limits, correlation IDs, and canonical output comparison. Never execute duplicate payments, order creations, or cancellations.

## 26. Troubleshooting

| Symptom | Cause | What to check |
| --- | --- | --- |
| V2 payload enters v1 handler | Matching `localPart` alone or wrong namespace. | QNames and mapping order. |
| Endpoint not found | Wrong namespace/`localPart` or bean not scanned. | Payload root and component scan. |
| WSDL v2 returns schema v1 | Wrong bean wiring or target namespace. | Inspect WSDL output. |
| URL v2 dispatches v1 | URI unused by `EndpointMapping`. | QName and deployment routing. |
| Action mismatch still executes | Action not validated. | Binding profile and matchers. |
| Client v1 fails to parse response | V1 handler emitted v2 namespace/fields. | Wire capture and XSD. |
| V2 missing XSD import | Wrong `schemaLocation`, auth, or URL rewrite. | `GET` every import. |
| WSS4J v1 fails after rollout | Global policy/interceptor altered. | Version-specific security chain. |
| SOAP 1.2 returns 415 | Media type/binding unsupported. | WSDL, `MessageFactory`, gateway. |
| Duplicate orders | Non-idempotent dual-run or retry. | Business request key. |
| V1 traffic persists past sunset | Incomplete inventory, notice, or telemetry. | Partner usage and batch schedules. |

## 27. Anti-Patterns

- Editing XSD v1 in place and forcing old clients to upgrade simultaneously.
- Renaming a WSDL without clear namespace/version identifiers.
- Assuming URL paths route automatically inside a single `MessageDispatcherServlet`.
- Matching `localPart` while ignoring namespaces.
- Using `SOAPAction` as identity or authorization.
- Falling back to another version's parser/handler on errors.
- Using JAXB DTOs as domain entities.
- Guessing currency, prices, or timezones to fill missing fields.
- Dual-writing without idempotency.
- Changing global WSS4J settings in ways that break old client verification.
- Opening all WSDLs/XSDs publicly just because codegen tools skip credentials.
- Retiring v1 without checking batch cycles and partner inventories.
- Logging raw SOAP Bodies, tokens, private keys, or attachments for debugging.
- Treating HTTP 200 on WSDL as proof that all bindings, imports, and addresses are valid.

## 28. Practical Exercises and Answers

1. **Same local name, different namespace?** Route separately using QName namespace + `localPart`.
2. **Prefix changed while URI stays same?** QName does not change.
3. **Namespace changed from v1 to v2?** This is a wire breaking change.
4. **Adding required `currency` to v1?** Old clients omit it; use a new major version or a tested additive design.
5. **URL v2 with QName v1?** Handle per published rule or reject; never assume URL routes automatically.
6. **`SOAPAction` v1 with Body v2?** Reject the mismatch; do not downgrade.
7. **V1 missing `currency`?** Use only an approved partner/business rule; otherwise reject.
8. **WSDL 200 yet XSD 403?** Check imports, auth, and `schemaLocation`.
9. **One JAXB class for both v1/v2?** Use separate versioned DTOs and map to canonical commands.
10. **V2 changes WS-Security?** Version policies and keep the v1 chain operational.
11. **Dual-run `SubmitOrder`?** Never commit both; use shadow/side-effect-free checks or idempotency.
12. **Are optional elements always backward-compatible?** No; test real clients with strict validation and parsers.
13. **Does v2 force SOAP 1.2?** No; contract version and SOAP version are independent.
14. **Unknown QName?** Deny; never default to v1.
15. **One month of zero v1 traffic?** Check batch cycles, consumer inventories, and exceptions before retiring.
16. **V1 fault detail in a v2 response?** Contract violation; use the version-matched mapper.
17. **Raw `orderId`/token as metric labels?** No; use authenticated partner/version labels with low cardinality.
18. **WSDL `soap:address` leaks internal DNS?** Configure canonical external URLs or trusted proxy rewrites and test externally.

## 29. New Contract Release Checklist

- [ ] Inventory v1 consumers, owners, WSDL snapshots, and security profiles.
- [ ] Archive immutable v1 XSD/WSDL with compatibility fixtures.
- [ ] Give v2 explicit namespace, schema, WSDL, JAXB package, and action.
- [ ] Have business stakeholders review breaking semantics and defaults.
- [ ] Keep URI routing separate from message QName mapping.
- [ ] Use full namespace + `localPart` in `@PayloadRoot`.
- [ ] Validate `SOAPAction` when bindings require it; never use as auth.
- [ ] Verify v1/v2 WSDL output bindings, addresses, and imports.
- [ ] Ensure XSD dependency closure downloads cleanly per policy.
- [ ] Maintain separate adapters and response mappers per version.
- [ ] Ensure business defaults have approved sources; never guess.
- [ ] Emit SOAP Fault details in the matching namespace/version.
- [ ] Version and test WS-Security, TLS, and MTOM policies.
- [ ] Ensure dual-runs never trigger duplicate side effects.
- [ ] Design retry, idempotency, and reconciliation mechanisms.
- [ ] Break down metrics by version, partner, and operation.
- [ ] Prepare pilots, migration guides, sunset windows, and rollback plans.
- [ ] Observe batch consumers over full cycles before retirement.
- [ ] Ensure authorization is not weakened when publishing v2.
- [ ] Keep logs free of raw SOAP payloads, tokens, private keys, and files.
- [ ] Run interoperability tests against partner client stacks.
- [ ] Explicitly reject unknown namespaces, actions, and version mismatches.

## 30. Official References

1. [Spring Web Services 4.1.4 Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — contract-first, WSDL/XSD, endpoint mappings, and testing.
2. [Spring-WS 4.1.4 MessageDispatcher API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/MessageDispatcher.html) — dispatching via `EndpointMapping`s.
3. [PayloadRootAnnotationMethodEndpointMapping](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/mapping/PayloadRootAnnotationMethodEndpointMapping.html) — QNames from `@PayloadRoot`.
4. [SoapActionEndpointMapping](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/mapping/SoapActionEndpointMapping.html) — routing by `SOAPAction`.
5. [DefaultWsdl11Definition](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html) — generating WSDL from schemas.
6. [MessageDispatcherServlet](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html) — SOAP servlet and contract publication.
7. [MockWebServiceClient](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing dispatchers.
8. [WSDL 1.1](https://www.w3.org/TR/wsdl11/) — messages, `portType`, bindings, services, and imports.
9. [XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/) — QNames and schema composition.
10. [SOAP 1.1](https://www.w3.org/TR/SOAP/) and [SOAP 1.2](https://www.w3.org/TR/soap12-part1/) — Envelope, bindings, and Faults.
11. [OASIS WS-SecurityPolicy 1.3](https://docs.oasis-open.org/ws-sx/ws-securitypolicy/200702/ws-securitypolicy-1.3-spec-os.html) — security policy assertions.
12. [OASIS WS-Security SOAP Message Security](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html) — message security.
13. [Martin Fowler — Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) — incremental system migration.
14. [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — authentication, authorization, and misconfiguration.

**Example scope:** Java/XSD snippets serve as architectural guidance and have not been run against your project's Maven/Gradle build or SOAP runtime. JAXB DTOs, mappers, services, and test fixtures must be generated and implemented in a real project. Before production, verify WSDL output, endpoint mapping order, SOAP version, WSS4J policies, and partner interoperability.

## Summary

**Supporting old and new contracts in parallel requires clear version identification on the wire and clean mapping inside the application.** Namespaces/QNames let Spring-WS distinguish payloads; versioned WSDLs/XSDs let clients generate compatible models; `EndpointMapping` selects handlers; and adapters map each version's DTOs to application commands/queries. URIs and `SOAPAction` can supplement routing, yet never guarantee on their own that payloads are processed under the right version.

Keep v1 stable throughout the migration window, publish v2 with its own schema and policy, test both old and new consumers, track traffic by partner/version, prevent duplicate side effects, and retire v1 only with evidence and approvals. This allows contract-first SOAP services to **evolve cleanly while preserving compatibility, security, and operational stability across enterprise integrations**.
