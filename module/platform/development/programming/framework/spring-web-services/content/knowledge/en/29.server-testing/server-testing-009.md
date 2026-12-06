# Testing Authentication, Authorization, and Rejection Paths

## 1. Why test rejection paths as well?

In the **SPRING_WEB_SERVICES** module, SOAP services are built contract-first using XSD/WSDL, JAXB, Spring-WS endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. An endpoint that handles valid requests correctly can still be insecure if it accepts unauthenticated callers, allows cross-tenant access, or processes XML violating policy.

Server testing must prove two classes of behavior:

- **Allowed:** callers with valid identity, proper permissions, matching resource scope, and contract-compliant payloads.
- **Rejected:** missing/invalid credentials, untrusted signers, insufficient permissions, mismatched tenants, wrong operations, messages violating security policy, or unsafe XML.

Do not assert only HTTP status codes or exceptions. Verify rejection at the right layer, proper SOAP Fault/HTTP mapping, zero side effects from the endpoint, and that responses and logs leak no sensitive data.

### Learning objectives

1. Distinguish authentication, authorization, message integrity, and schema validation.
2. Identify enforcement points in the Spring-WS server pipeline.
3. Test `UsernameToken`, X.509 signatures, TLS/mTLS, and trust policies.
4. Test permissions by operation, role, partner, tenant, and resource.
5. Verify rejected requests produce zero side effects.
6. Use `MockWebServiceClient` and integration tests within their proper scopes.
7. Test SOAP Faults, HTTP mappings, SOAP versions, and action dispatch.
8. Test XXE, signature wrapping, replay, and error leakage.
9. Build a security test matrix and CI gates.

## 2. Authentication, authorization, and validation are separate questions

| Layer | Question | Example | On failure |
|---|---|---|---|
| Authentication | Who is the caller? | `UsernameToken`, certificate, mTLS | Unauthenticated |
| Authorization | What may the caller do on which resource? | Role, partner scope, tenant | Forbidden |
| Message security | Is the message properly protected? | Signature, Timestamp, Encryption | Security validation failure |
| Schema validation | Does the XML conform to contract? | XSD, QName, required fields | Schema/client fault |
| Business validation | Is the data valid in the domain? | Order state, limit | Business fault |

A valid signature does not grant permission to invoke every operation. A valid password does not prove the Body wasn't tampered with if policy requires an XML Signature. XSD-valid XML does not mean the caller may read another tenant's order.

### 2.1. Example error classification

For the `GetOrder` operation:

- Missing credentials: authentication failure.
- Valid credentials yet untrusted signer certificate: security/trust failure.
- Valid principal lacking `orders:read` authority: authorization failure.
- Has read permission yet the order belongs to another tenant: resource-level authorization failure.
- Has permission yet `orderId` is malformed: schema/business validation failure.
- Message tampered with after signing: integrity failure prior to domain handling.

Keep error categories distinct for auditing and operations; public Faults must still adhere to disclosure policy.

## 3. Spring-WS request pipeline and where to test

~~~mermaid
flowchart TD
    A["HTTP/JMS transport"] --> B["TLS / mTLS"]
    B --> C["SOAP message factory / XML parser"]
    C --> D["Endpoint mapping and dispatch"]
    D --> E["Endpoint interceptors"]
    E --> F["WS-Security validation"]
    F --> G["Principal resolution"]
    G --> H["Authorization"]
    H --> I["XSD/JAXB/business validation"]
    I --> J["Endpoint method"]
    J --> K["DB/JMS/remote side effects"]
    K --> L["SOAP response or Fault"]
~~~

This is a conceptual breakdown. Actual runtime order depends on Spring-WS, WSS4J, Spring Security, and how interceptors are registered. Tests must verify the live application pipeline rather than treating this diagram as a guaranteed default order.

### 3.1. Rejection points can precede the endpoint

WSS4J can reject messages before the endpoint method. SOAP dispatch can fail before operation-level interceptors. The XML parser can reject payloads before JAXB. For requests that must be rejected before business logic, assert that the endpoint/business service invocation count is `0`.

### 3.2. Fail closed

If a trust service, policy store, or authorization provider is unavailable, protected operations must never default to allowing access. Test timeouts/unavailability and the defined error mapping. Never fall back to allow on dependency failure.

### 3.3. TLS is not WS-Security

TLS/mTLS protects the transport connection; WS-Security protects identities and XML parts end-to-end. A successful HTTPS connection does not prove a SOAP Signature is valid.

## 4. Threat model

| Asset | Threat | Control to test |
|---|---|---|
| SOAP payload | Tampering / unauthorized read | Signature, encryption, authorization |
| Credentials | Theft / replay | TLS, secret handling, nonce/TTL |
| Partner identity | Certificate spoofing | Trust and identity mapping |
| Tenant data | Cross-tenant access | Resource authorization |
| Operation | Unauthorized invocation | Authentication + operation policy |
| XML parser | XXE / entity expansion | Hardened parser, limits |
| Audit trail | Missing / forged identity | Trusted principal, audit integrity |
| Error response | Information disclosure | Fault mapping, redaction |

Never use sensitive production payloads for tests; create synthetic fixtures and dedicated test identities.

## 5. Testing UsernameToken

If a service uses WS-Security `UsernameToken`, policy may require `PasswordText`/`PasswordDigest`, nonce, `Created`, TTL, callback validation, and replay detection. Test against the exact configured policy.

### 5.1. Happy path

- Username belongs to a registered principal.
- Credential validates properly.
- `Created`/Nonce satisfies timestamp and replay policies.
- Principal is populated into the security/request context if required by the application.
- Endpoint is invoked only after validation.
- Audit records the normalized identity, never passwords or tokens.

### 5.2. Negative cases

| Case | Input | Expected outcome |
|---|---|---|
| U1 | Missing Security header | Reject if mandated by policy |
| U2 | Missing `UsernameToken` | Authentication failure |
| U3 | Non-existent username | Authentication failure |
| U4 | Wrong password | Authentication failure |
| U5 | Unsupported password type | Policy failure |
| U6 | Expired `Created` timestamp | Reject per TTL |
| U7 | Clock skew beyond threshold | Reject per policy |
| U8 | Reused nonce | Replay rejection if replay cache enabled |
| U9 | Disabled/locked user | Reject |
| U10 | Callback/credential store failure | Fail closed |

### 5.3. PasswordDigest does not replace TLS

`PasswordDigest` does not replace HTTPS. `Nonce` and `Created` must be verified; merely seeing a `PasswordDigest` string in XML does not prove secure authentication.

## 6. Testing X.509 signatures and trust

Separate the conditions that must be verified:

1. Is the signature cryptographically valid?
2. Is the certificate trusted?
3. Is the certificate within validity dates with proper `KeyUsage`/EKU?
4. Which partner/principal does the signer identity map to?
5. Is the signer authorized to call the operation and access the resource?
6. Are the Body, Timestamp, and required headers included in the signed references?

### 6.1. Valid signature but untrusted signer

Create test signer C and sign with private key C while the server only trusts identities A and B. The signature mathematically verifies with public key C, yet trust validation must reject it.

### 6.2. Expired certificate or wrong usage

Use expired certificate fixtures or certificates with mismatched `KeyUsage`/EKU. Never mutate the system clock for a shared test process; use fixtures or a clock abstraction if supported by the implementation.

### 6.3. Valid certificate chain but unauthorized identity

One CA can issue multiple certificates. A valid chain does not prove a certificate represents the right partner. Test a certificate from the same CA issued to a different partner identity.

### 6.4. Missing signed parts

Construct a message signing the Body while omitting Timestamp or WS-Addressing `Action` when policy requires signing them. The server must reject it. Never assert only that a `ds:Signature` element is present.

## 7. TLS/mTLS authentication

mTLS authenticates client certificates at the transport layer; identity mapping and authorization remain separate steps.

| Test | Scenario | Outcome |
|---|---|---|
| T1 | Trusted client cert | TLS handshake succeeds |
| T2 | No cert when listener requires mTLS | Handshake rejected |
| T3 | Self-signed / untrusted cert | Rejected |
| T4 | Expired cert | Rejected per trust policy |
| T5 | Revoked cert | Rejected if revocation checking configured |
| T6 | Trusted TLS cert lacking operation role | TLS passes, application authorization rejects |
| T7 | Client rejects untrusted server cert/hostname | Client aborts before SOAP |
| T8 | TLS cert differs from WS-Security signer cert | Verify each identity and mapping |

`MockWebServiceClient` does not perform TLS handshakes. Use a real HTTPS server/container or matching deployment test to verify mTLS.

## 8. Authorization by operation, role, and resource

| Principal | `GetOrder` | `SubmitOrder` | `CancelOrder` |
|---|---:|---:|---:|
| `partner-reader` | Allow within own tenant | Deny | Deny |
| `partner-writer` | Allow within own tenant | Allow within own tenant | Per scope |
| `partner-admin` | Allow within scope | Allow | Per policy |
| `unknown-partner` | Deny | Deny | Deny |

### 8.1. Operation-level authorization

An authenticated principal may be permitted to call `GetOrder` but not `CancelOrder`. Test every operation/role pair; one representative test does not prove the entire service policy works.

### 8.2. Resource-level authorization

Holding `orders:read` authority does not grant access to all orders. Test same tenant, other tenant, other owner, missing resource, and deleted resource. Prevent IDOR/BOLA via `orderId`.

### 8.3. Tenant isolation

Caller A might alter `tenantId` in the payload to try reading B. The server must derive the authorized tenant from the authenticated principal/claims/policy and check the payload against it. Never use a caller-supplied `tenantId` as the sole authorization source.

### 8.4. Deny by default

Any principal, role, or operation lacking an explicit policy must be rejected. Test unknown roles, missing rules, and policy provider unavailability. Never allow access when a policy is missing.

## 9. Checking object ownership and BOLA/IDOR

For instance, an endpoint looking up solely by ID is insufficient:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    Order order = orderService.getById(request.getOrderId());
    return mapper.toResponse(order);
}
~~~

Without checking owner/tenant, callers can read out-of-scope resources.

### 9.1. Enforce at the service boundary

~~~java
public Order getReadableOrder(
        AuthenticatedPartner principal,
        String orderId) {

    Order order = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    authorization.requireCanRead(
        principal, order.getTenantId(), order.getOwnerId()
    );
    return order;
}
~~~

This is pseudocode; projects can use Spring Security method authorization, a policy service, or tenant-scoped repository queries.

### 9.2. Cross-tenant tests

- A reads tenant A order: allow.
- A reads tenant B order: deny.
- B reads tenant B order: allow.
- Principal with no tenant mapping: deny.
- Payload declares tenant B while principal is A: deny.
- Response/Fault leaks zero cross-tenant data.

## 10. SOAP dispatch, QNames, and actions

SOAP dispatching depends on SOAP version, payload root QName, endpoint mapping, Action, and configuration.

### 10.1. QName is namespace plus local name

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderRequest>
~~~

Test the right namespace, a different version namespace, a different prefix with the same namespace, a wrong local name, and an unnamespaced element. Changing prefix while preserving URI and local name leaves the QName unchanged.

### 10.2. SOAPAction and WS-Addressing Action

Test valid `SOAPAction`, missing/empty `SOAPAction`, mismatch with Body QName; WS-Addressing `Action` mismatching operation; `Action` tampered after signing; and SOAP 1.1 headers sent to a SOAP 1.2 endpoint.

Expected behavior must align with WSDL/binding and contract. Never dispatch on a spoofed `Action` when policy requires Action matching or signing.

### 10.3. Unknown operations

Requests mapping to no endpoint must be rejected. Never fall back to a generic handler or a broader-privileged endpoint.

## 11. Rejection paths must produce zero side effects

~~~mermaid
flowchart TD
    A["Invalid or unauthorized SOAP request"] --> B["Security / authorization checks"]
    B --> C{"Allowed?"}
    C -->|"No"| D["Controlled SOAP Fault"]
    D --> E["Endpoint invocation = 0"]
    E --> F["No DB write / JMS publish / remote SOAP call"]
    C -->|"Yes"| G["Endpoint and business service"]
~~~

### 11.1. Assertions

For every negative test, check:

- SOAP Fault/HTTP result matches contract.
- Endpoint/business service never runs if rejected upstream.
- Repository performs zero inserts, updates, or deletes.
- `JmsTemplate` publishes nothing.
- Partner SOAP clients are never invoked.
- No email, payment, or file side effects occur.
- Audit/security events are recorded per policy.
- Faults and logs contain no credentials, tokens, or raw sensitive payloads.

### 11.2. Spies and integration assertions

Use mocks/spies for business services, repositories, `JmsTemplate`, and partner clients in component tests. Integration tests inspect DB and broker state after the request. Asserting an exception alone is insufficient because side effects might occur before the exception is thrown.

### 11.3. Authorize before side effects

If an endpoint writes to the DB before checking authorization, tests will catch it. Place authorization at the boundary before operation side effects. Transaction rollback does not undo external effects like JMS publishes or remote SOAP calls once they leave the DB transaction.

## 12. SOAP Faults and HTTP mapping

| Error | Possible mapping | What to verify |
|---|---|---|
| Unauthenticated | Security/auth fault per policy | Leaks no credential details |
| Insufficient permissions | Authorization/client fault per contract | Returns no resource data |
| Invalid signature | Security fault | Endpoint never executes |
| Timestamp/replay | Security fault | Stale message rejected |
| XSD invalid | Schema/client fault | Safe field/QName reporting |
| Unknown operation | Dispatch fault | No fallback |
| Internal failure | Server fault | No stack trace |
| Dependency unavailable | Retryable fault/status per policy | Client classifies retry properly |

Exact mappings depend on SOAP version, exception resolvers, interceptors, and contract. Never mechanically return the same HTTP status for every error.

### 12.1. SOAP 1.1 and SOAP 1.2

Test Envelope namespaces, Fault structures, content types, and HTTP responses per binding: SOAP 1.1 uses `faultcode`/`faultstring`/`detail`; SOAP 1.2 uses `Code`/`Reason`/`Detail`.

### 12.2. Fault details contain no secrets

Never return passwords, `UsernameToken`s, private keys, keystore paths, SQL, stack traces, or internal hostnames. Return public error codes/messages and a correlation ID; keep root causes in access-controlled internal logs.

### 12.3. Security faults vs business faults

An authenticated, authorized caller can still receive a business rejection because an order cannot be cancelled. Never return a security fault for a business rule, or clients will retry or investigate the wrong layer.

## 13. Choosing the right testing tool

| Tool | Scope | Best for |
|---|---|---|
| `MockWebServiceClient` | Spring-WS server in test context | Endpoint mappings, interceptors, SOAP responses/Faults |
| `MockWebServiceServer` | `WebServiceTemplate` client | Outbound SOAP requests/responses |
| Spring Security test support | `SecurityContext`/method authorization | Principals, roles, policies |
| WSS4J crypto fixtures | XML security | Signatures, trust, tokens, Timestamps |
| Embedded HTTPS server | Transport | TLS/mTLS |
| Broker/provider integration | Messaging transport | SOAP over JMS/async |
| End-to-end environment | Full live stack | Identity, routing, certs, partner behavior |

### 13.1. MockWebServiceClient skeleton

~~~java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = SoapServerTestConfig.class)
class OrdersEndpointTest {

    @Autowired
    private ApplicationContext applicationContext;

    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void returnsOrderForAuthorizedCaller() {
        Source request = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-100</ord:orderId>
            </ord:GetOrderRequest>
            """);

        client.sendRequest(withPayload(request))
            .andExpect(payload(new StringSource("""
                <ord:GetOrderResponse
                    xmlns:ord="urn:example:orders:v1">
                  <ord:orderId>ORD-100</ord:orderId>
                  <ord:status>PROCESSING</ord:status>
                </ord:GetOrderResponse>
                """)));
    }
}
~~~

Illustrative skeleton; imports, matchers, security context, and setup depend on your Spring-WS version and test configuration.

### 13.2. Mocks do not replace TLS

`MockWebServiceClient` creates no HTTPS sockets or TLS handshakes. Use an embedded/container HTTPS server with dedicated test client certificates.

### 13.3. MockWebServiceServer is client-side

Never use `MockWebServiceServer` to conclude the server enforces authorization; it primarily checks that `WebServiceTemplate` sends expected requests and parses responses.

## 14. Test identities and fixtures

Create clearly named test identities:

~~~text
partner-a-reader
partner-a-writer
partner-b-admin
unknown-partner
revoked-partner
expired-partner
untrusted-signer
wrong-tenant-principal
~~~

Document each fixture's mechanism, expected principal/partner, roles/tenant, certificate dates/issuer/key usage, and test owner. Never use production credentials or real private keys.

### 14.1. Identity mapping

Do not map solely by CN if collisions are possible. Use Subject/SAN/fingerprint/issuer/serial or a partner registry per policy. Test certificates with identical CNs but different issuers or keys.

### 14.2. Rotation

Keep v1/v2 certs to test transitions: the old signer is accepted during the policy overlap window and rejected after retirement. Never bundle private keys into fixtures shared with consumers.

## 15. Authentication/authorization matrix

| ID | Authentication | Authorization | Resource | Expected |
|---|---|---|---|---|
| A01 | Valid A | Read allowed | Tenant A order | Success |
| A02 | Missing | N/A | Valid request | Reject before endpoint |
| A03 | Wrong password | N/A | Valid request | Reject |
| A04 | Expired token | N/A | Valid request | Reject |
| A05 | Trusted signer A | Read allowed | Tenant A order | Success |
| A06 | Untrusted signer C | N/A | Signed message | Security reject |
| A07 | Valid A | Read denied | Tenant A | Authorization reject |
| A08 | Valid reader A | Submit denied | Submit | Authorization reject |
| A09 | Valid A | Read allowed | Tenant B order | Cross-tenant reject |
| A10 | Valid A | Read allowed | Missing resource | Safe not-found |
| A11 | Valid A | Policy unavailable | Valid request | Fail closed |
| A12 | Valid A | Read allowed | Tampered signed Body | Signature reject |
| A13 | Valid A | Read allowed | Unsigned required Action | Security reject |
| A14 | Valid A | Read allowed | Expired Timestamp | Reject |
| A15 | Valid A | Read allowed | Replayed nonce/message | Replay reject |
| A16 | Valid A | Read allowed | Wrong SOAPAction | Dispatch reject |
| A17 | Valid A | Read allowed | Unknown QName | Dispatch reject |
| A18 | mTLS absent | N/A | Valid SOAP | TLS handshake reject |
| A19 | mTLS trusted | Read denied | Valid SOAP | TLS pass, app reject |
| A20 | Valid A | Read allowed | XXE/DTD | Parser reject |

For every case, record the layer, expected Fault/HTTP result, endpoint invocation count, side effects, and audit evidence.

## 16. XML parser, XXE, and resource exhaustion

WS-Security alone does not make an XML parser safe. A SOAP server must process untrusted XML with hardened parser settings.

### 16.1. XXE negative fixture

~~~xml
<?xml version="1.0"?>
<!DOCTYPE foo [
  <!ENTITY xxe SYSTEM "file:///not-a-real-secret">
]>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>&xxe;</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Never target real sensitive files. Use a sentinel file or a controlled external endpoint to verify the parser never accesses external resources and rejects the request per policy.

### 16.2. Entity expansion and payload limits

Test deeply nested XML, oversized text, excessive elements, and large attachments if supported. Bound message size, nesting depth, parser work, and processing time.

### 16.3. Never DoS production

Resource-exhaustion tests must be bounded and run in isolated environments. Measure rejection, CPU/memory bounds, and recovery.

## 17. XML Signature Wrapping and verified node binding

A signature protects only specific references. Attackers may inject duplicate Bodies/headers or relocate signed nodes so business code reads a different unsigned node.

Test:

- The right Body is signed and the endpoint reads the exact verified element.
- Duplicate Body or duplicate IDs: reject.
- Signed element moved elsewhere while endpoint picks unsigned node: reject.
- `wsa:Action` tampered after signing: signature fails if policy requires signing it.
- Ambiguous/invalid Reference IDs: reject.
- Valid signature yet business QName does not match dispatched operation: reject.

Never verify the DOM and then look up elements by unnamespaced local name. Security validation and JAXB/business binding must agree on SOAP structure, QNames, and verified nodes.

## 18. Replay, Timestamp, and idempotency

A validly signed message can still be replayed. Timestamp TTL, nonce caches, and message replay detection mitigate replays; business idempotency is still required separately.

### 18.1. Replay tests

1. Send a validly signed request the first time.
2. Resend the identical message within TTL.
3. Resend it after TTL expires.
4. Reuse a nonce with a fresh Timestamp.
5. Send the same business idempotency key in a newly signed message.
6. Send the same message ID with an altered payload.

Expected behavior depends on policy. WS-Security replay protection does not replace business duplicate handling when a client generates a newly signed request for the same operation.

### 18.2. Read-only vs side-effecting operations

`GetOrder` is generally safer to retry than `SubmitOrder` or `ChargePayment`, yet reads can still trigger audit or usage side effects. Idempotency policies must align with business semantics.

## 19. SOAP Faults and information disclosure

Faults must help clients handle errors without exposing passwords, `UsernameToken`s, authorization headers, private keys, keystore paths, SQL, stack traces, internal hostnames, or another tenant's payload.

Public Faults may include a stable error code, safe message, and correlation ID. Internal causes belong in protected, access-controlled, redacted logs.

### 19.1. Authentication enumeration

Callers should not easily distinguish "valid account with wrong password" from "non-existent account" if that creates an account enumeration risk. Internal audits may record finer classifications; public Faults must follow disclosure policy.

### 19.2. Audit event

~~~json
{
  "eventType": "SOAP_AUTHORIZATION_DENIED",
  "service": "orders",
  "operation": "GetOrder",
  "principal": "partner-a",
  "resourceTenant": "tenant-b",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "correlationId": "test-correlation-100",
  "decision": "DENY"
}
~~~

JSON is illustrative only. Log only permitted fields; never store raw payloads, credentials, unnecessary PII, or key material.

### 19.3. Metrics

Track counters by service, operation, and fault category. Avoid high-cardinality metric labels like raw user IDs, order IDs, or correlation IDs.

## 20. Spring Security method authorization

If the application uses Spring Security, policies can be enforced at the service layer:

~~~java
@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('orders:read')")
    public OrderView getOrder(String orderId) {
        return repository.findViewById(orderId)
            .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

The authority above does not enforce tenant ownership yet. Add a policy taking the principal and resource tenant, or tenant-scoped repository predicates.

### 20.1. Method security must be enabled

The test context must enable method security per your Spring Security version. A unit test instantiating `new Service()` bypasses the Spring proxy and does not test annotation enforcement.

### 20.2. Self-invocation

One method inside the same class calling an annotated method can bypass the proxy in proxy-based setups. Test the real path from SOAP endpoint to Spring-managed service bean.

### 20.3. Policy at the right boundary

If a service is also invoked from a JMS listener, REST controller, or scheduler, authorizing solely at the SOAP endpoint leaves other entry points exposed. Enforce policies at the appropriate service boundary and test every caller path.

## 21. Endpoint interceptors and chain ordering

### 21.1. WSS4J validation

Test that the interceptor rejects invalid signatures/tokens before the endpoint runs. Verify actions, Crypto/truststore, Timestamp TTL, replay cache, and signed parts.

### 21.2. Custom EndpointInterceptor

Verify:

- `handleRequest` returns `true` to continue and `false` to stop per interceptor contract.
- Exceptions route through the intended fault resolver.
- Security context is cleared between requests.
- `ThreadLocal`/request context never leaks principals.
- `handleResponse`/`handleFault` never logs sensitive payloads.

### 21.3. Interceptor order

A logging interceptor placed before WS-Security can record unvalidated payloads; authorization after endpoint side effects is too late. Test chain order inside the application context rather than inferring it from bean names.

## 22. Response authorization and data minimization

- A reader may view status while being barred from payment details.
- Partners see only fields within their tenant/scope.
- Fault details contain no sensitive resource data.
- List/search operations apply tenant scope to every row.
- Bulk requests mixing allowed and denied resources must enforce a clear all-or-nothing or partial-result policy.

Test response DTO mapping and actual SOAP XML; never marshal internal entities directly if they contain unexposed fields.

## 23. Negative-test anti-patterns

| Anti-pattern | Why insufficient | Improvement |
|---|---|---|
| Asserting only HTTP 500 | Does not prove Fault or layer | Assert SOAP Fault and zero side effects |
| Testing only wrong password | Skips authorization and tenants | Role/resource matrix |
| Mocking all of WSS4J | Does not test cryptography | Signed SOAP fixtures + real validation |
| Mocking TLS handshakes | Does not test mTLS | HTTPS integration |
| Asserting exception without endpoint count | Endpoint may still have run | Verify zero invocations |
| Using production credentials | Secret exposure | Dedicated test identities |
| Trust-all test store | Meaningless test | Truststore containing only expected issuers |
| Testing only Body signature | Headers/routing can be tampered | Test signed parts |
| Skipping replay tests | Valid messages can be replayed | TTL/nonce/duplicate tests |
| Testing only one tenant | Misses BOLA | Cross-tenant matrix |
| Fault containing stack trace | Information disclosure | Safe fault mapper |

## 24. CI and release gates

| Layer | Tests | When to run |
|---|---|---|
| Unit | Policy, principal mapping, business rules | Every commit |
| Component | Endpoint mappings, interceptors, Faults, zero side effects | Every PR |
| Crypto integration | WSS4J signatures, trust, tokens, Timestamps | PR / security pipeline |
| TLS integration | mTLS, certificate chains, expiry | Before release |
| DB/broker integration | Audit/outbox effects suppressed on deny | Integration pipeline |
| End-to-end | Identity, WSDL, WS-Security, TLS, partner behavior | Staging |
| Adversarial regression | XXE, wrapping, replay, tenant isolation | Security cadence |

### 24.1. Fail the gate when

- An unauthorized request causes a side effect.
- An untrusted signer is accepted.
- Cross-tenant resources leak.
- Required signed parts are skipped.
- Replay policy is bypassed.
- The parser resolves external entities against policy.
- Faults expose secrets or internal details.
- An mTLS-required endpoint accepts clients without certificates.
- A critical security test is skipped without an exception owner.

### 24.2. Test fixture hygiene

Use dedicated test certificates, controlled expirations, deterministic clock/nonce fixtures where appropriate, and sanitized payloads. Never commit production private keys to source control or CI artifacts. Track fixture owners and rotation policies for any active test credentials.

## 25. Hands-on lab: securing the Orders SOAP server

Contract test environment:

~~~text
SOAP 1.1 over HTTPS
Namespace: urn:example:orders:v1

Authentication:
  X.509 WS-Security signature or UsernameToken
Authorization:
  orders:read, orders:submit
Tenant:
  derived from authenticated partner identity
Signed parts:
  SOAP Body + Timestamp + WS-Addressing Action
~~~

### Tasks

1. Design WSDL/XSD for `GetOrder`, `SubmitOrder`, and Faults.
2. Configure endpoint mappings and the WSS4J validation interceptor.
3. Create test identities for partner A/B, reader/writer, and untrusted signer.
4. Build a truststore containing only expected certificates.
5. Map validated identities to application principals.
6. Implement operation-level authorization.
7. Implement resource/tenant-level authorization.
8. Test that `GetOrder` within own tenant is allowed.
9. Test that `GetOrder` for another tenant is denied.
10. Test that a reader calling `SubmitOrder` is denied.
11. Test missing/wrong/expired tokens and invalid signatures.
12. Test unsigned required WS-Addressing `Action`.
13. Test `SOAPAction`/QName mismatches and unknown operations.
14. Test XXE, duplicate IDs/signature wrapping, and replay.
15. Assert denied requests trigger zero DB writes, JMS publishes, or partner client calls.
16. Assert Faults leak no passwords, tokens, stack traces, or tenant data.
17. Test TLS/mTLS via HTTPS integration.
18. Log audit events with principal, operation, reason, and correlation.
19. Test concurrent principal contexts to detect context leakage.
20. Wire the suite into CI and define release gates.

**Acceptance criteria:** Principal is resolved accurately; role/tenant scope is enforced before side effects; denied paths return safe Faults; zero unauthorized DB/JMS/remote SOAP operations occur; crypto and TLS tests run at their proper layers.

### 25.1. Scenarios

**A:** Partner A holds a trusted certificate and `orders:read` permission yet requests an order belonging to tenant B. Where does the server reject it, and what must be proved?

**B:** `MockWebServiceClient` returns a Fault when `UsernameToken` is missing. Why is an mTLS integration test still required?

**C:** The Body is validly signed, yet WS-Addressing `Action` is unsigned despite policy. Why is checking for a `Signature` element insufficient?

**D:** The Fault is `Forbidden`, yet the repository wrote a business row and `JmsTemplate` published a message. Which test catches this bug, and at which boundary should authorization sit?

## 26. Pre-release checklist

- [ ] Authentication and authorization tested independently.
- [ ] `UsernameToken`: missing, invalid, expired, nonce/replay.
- [ ] X.509 signature: valid, untrusted, expired, wrong identity/key usage.
- [ ] TLS/mTLS tested via HTTPS integration.
- [ ] Operation roles/scopes covered.
- [ ] Resource/tenant ownership and IDOR/BOLA tested.
- [ ] Deny-by-default and policy failures fail closed.
- [ ] SOAP version, QName, `SOAPAction`, and WS-Addressing `Action` verified.
- [ ] Signed parts, Timestamp, and anti-replay verified.
- [ ] XML parser hardened against XXE/entity expansion with resource limits.
- [ ] Duplicate ID / Signature Wrapping scenarios tested.
- [ ] Negative requests cause zero DB/JMS/remote side effects.
- [ ] Fault/HTTP mappings match contract and leak no secrets.
- [ ] Audit records identity, operation, decision, and correlation.
- [ ] Security context never leaks across requests or threads.
- [ ] Response mapping leaks no out-of-scope tenant data.
- [ ] Unit/component/crypto/TLS/E2E tests properly layered.
- [ ] Test fixtures contain zero production credentials.
- [ ] CI blocks unauthorized successes and regressions.

## 27. Key takeaways

- **Authentication identifies the caller; authorization decides what the caller may do on which resource.**
- A valid WS-Security Signature does not grant permissions; HTTPS alone does not protect the SOAP Body at the message level.
- Tests must cover `UsernameToken`, X.509 trust, mTLS, roles, tenants, operations, and resources.
- Denied paths must assert the Fault, endpoint invocation count, DB/JMS/remote effects, and audit logs.
- `MockWebServiceClient` fits server component tests, not TLS/mTLS or provider integration.
- `SOAPAction`, WS-Addressing `Action`, and QName dispatch are security-relevant surfaces to test.
- XML Signature Wrapping, XXE, replay, and resource exhaustion require safe negative fixtures.
- Faults and logs must never leak credentials, internal details, or cross-tenant data.
- Security tests must act as release gates with named owners for any exceptions.

**Self-check question:** A client presents a trusted certificate and valid Signature, yet its principal only holds `orders:read`, while the request invokes `SubmitOrder` and declares another tenant. Distinguish authentication, message validation, and authorization; specify the contract Fault; list assertions proving the endpoint never ran, DB/JMS/partners saw zero side effects, and audit logged the right decision; and explain why `MockWebServiceClient` is insufficient to test mTLS.

## 28. Reference documentation

- Spring Web Services Reference: server-side testing, endpoint interceptors, dispatch, and SOAP Faults.
- Spring Security Reference: authentication, authorization, method security, and test support.
- Apache WSS4J documentation: `UsernameToken`, X.509, XML Signature/Encryption, replay/Timestamp.
- OASIS Web Services Security specifications and profiles.
- W3C SOAP 1.1/1.2, WS-Addressing, and XML Signature specifications.
- OWASP Web Service Security guidance: authorization, parser hardening, XXE, and XML Signature Wrapping.
- Jakarta XML Binding/Servlet and TLS provider documentation matching your project dependencies.

APIs, packages, Fault mappings, and security defaults vary across Spring-WS, Spring Security, WSS4J, and servlet-container versions. Pin dependencies and verify with integration tests on your real deployment stack.
