# Do Not Trust Internal Requests Just Because They Traverse the Network

A request sent from one service to another is still a request that requires authentication and authorization. The fact that two services reside in the same VPC, Kubernetes cluster, subnet, or data center does not prove that the caller is trustworthy. A workload can be compromised, credentials can be stolen, network configurations can drift, and an internal endpoint can be invoked via SSRF or an intermediary service.

For API Security, service-to-service communication must be treated as a real security boundary. Each service must have its own identity, accept requests only from authenticated callers, enforce permissions by action and resource, constrain token scopes, protect data in transit, and record sufficient activity for investigation. Network segmentation and private networks are layers that reduce the attack surface; they do not replace application-level identity and authorization.

## 1. Why Can Internal Requests Still Be Dangerous?

In a multi-service architecture, a request can traverse many components:

```text
Mobile/Web Client
       |
       v
  API Gateway
       |
       v
  Order Service ------> Inventory Service
       |                       |
       v                       v
 Payment Service          Product Service
       |
       v
 External Payment Provider
```

Services commonly call each other over HTTP, gRPC, message brokers, or other internal protocols. If a system implicitly trusts every request originating from the internal network, compromising just one workload allows an attacker to probe other internal endpoints, read data, or perform unauthorized actions.

Common scenarios include:

- A pod is exploited through an application vulnerability. The attacker uses that pod to enumerate internal DNS and call other services directly.
- An endpoint accepting a URL to fetch images or webhooks is exploited via SSRF, causing the server to send requests to administrative addresses or internal APIs.
- An overly privileged service is compromised. The attacker uses the service's credentials to read unrelated data or call unrelated functions.
- A gateway authenticates users, but the backend trusts headers such as `X-User-Id` or `X-Role` that a caller can set arbitrarily.
- A valid token issued for `inventory-service` is accepted at `payment-service` because the resource server does not validate audience.
- A message placed into a queue can be forged or replayed if the consumer does not verify the producer, signature, or processing permissions.

Therefore, the security question is not merely "did the request come from the internal network?" but rather "which workload is calling, whom does it represent, what action is it allowed to perform, on which resource, and in what context?".

## 2. Distinguishing Network Trust, Authentication, and Authorization

These three layers solve different problems:

| Layer | Question | Control Examples |
|---|---|---|
| Network security | Is the connection allowed to reach the service? | Firewalls, security groups, network policies, private subnets |
| Authentication | Who or which workload is connecting? | mTLS, workload identity, OAuth 2.0 client authentication |
| Authorization | What is the caller allowed to do on which resources? | Scopes, roles, policies by service, tenant, object, and action |

A network policy can block an unrelated workload from connecting to a database. However, if a service is allowed to connect to `payment-service`, that does not mean it is permitted to issue refunds or view card details. Authentication identifies the caller; authorization determines the caller's permissions.

TLS protects the confidentiality and integrity of data on the wire. mTLS adds certificate authentication for both client and server. Even so, a valid certificate only proves the identity bound to that certificate under the trust configuration; it does not automatically grant all permissions inside the application.

## 3. Each Workload Needs a Distinct Identity

Service identity is the identity representing an application or workload, such as `order-service`, `inventory-service`, or `report-worker`. Each workload should have its own identity so the server can distinguish callers and enforce appropriate policies.

Do not share a single credential across an entire cluster or across unrelated services. If all workloads share the same API key, client secret, or certificate, compromising one service makes it difficult to contain the blast radius and attribute request origins.

A service identity can be represented by:

- A service account or workload identity issued by the platform.
- A subject in an mTLS certificate.
- An OAuth 2.0 client ID and tokens issued for that client.
- A SPIFFE ID or standardized infrastructure workload identifier.
- A verified producer/consumer identity when communicating via a message broker.

For example, two workloads can have distinct identities:

```text
spiffe://company.example/ns/orders/sa/order-service
spiffe://company.example/ns/inventory/sa/inventory-service
```

Identifiers should remain stable per workload and environment, independent of volatile IPs or pod names. IPs aid routing and can support network policies, but they should not serve as a service's sole identity.

### Service Identity Differs from User Identity

`order-service` is the workload sending the request. User `user-42` may be the person who initiated the order action. These two identities answer different questions:

- Service identity: which service is responsible for sending the request to the target service?
- User identity: on whose behalf is the operation being performed, if any?

Do not merge both identities into a self-declared header string. The resource server must verify the service principal and, when business logic requires, verify the delegated user context.

## 4. Service-to-Service Authentication with mTLS

Mutual TLS (mTLS) is TLS in which both server and client verify certificates. When `order-service` connects to `inventory-service`, the server checks the client's certificate against a configured CA or trust bundle. The client simultaneously verifies the server's certificate to avoid connecting to spoofed endpoints.

High-level flow:

1. The client opens a TLS connection to the target service.
2. The server sends its certificate so the client can verify the server's identity.
3. The server requests a client certificate.
4. The client sends its certificate and proves possession of the private key during the handshake.
5. Both sides verify the certificate chain, validity period, key usage, and trust policy.
6. The target service maps the certificate identity to a service principal.
7. The application checks whether that principal has permission to call the endpoint and perform the corresponding action.

For example, a certificate can carry a Subject Alternative Name (SAN) identifying the workload. Policies must bind the SAN or SPIFFE ID to a specific service, rather than only checking that the certificate was signed by a shared CA and allowing all workloads.

### mTLS Does Not Replace Authorization

Suppose `report-service` holds a valid certificate and can connect to `payment-service`. That does not mean `report-service` is allowed to call `POST /refunds`. `payment-service` must still check whether the service identity holds `payments:read` or `refunds:create`, as well as verify object scope and business conditions.

### Certificate Management

Workload certificates should have an appropriately short lifetime, be automatically provisioned and renewed, and support rotation and revocation. Private keys must be protected using platform mechanisms or a secret manager; never bundle production private keys in source code or shared container images.

When a certificate expires or is revoked, the service must reject connections per policy. Monitor renewal failures and time remaining before expiry to prevent operational outages that break all internal communication.

## 5. Service Authentication with OAuth 2.0 Client Credentials

For machine-to-machine communication without a direct end user, the OAuth 2.0 Client Credentials Grant is a common choice. The client authenticates with the authorization server, requests an access token for the resource server, and sends the token in the `Authorization` header.

Basic flow:

```mermaid
sequenceDiagram
    participant O as Order Service
    participant A as Authorization Server
    participant I as Inventory Service
    O->>A: Client authentication + token request
    A-->>O: Access token (aud=inventory-api, scope=stock.read)
    O->>I: GET /stock + Bearer token
    I->>I: Verify token, audience, scope and policy
    I-->>O: Stock response or authorization error
```

Tokens should be constrained by:

- `client_id` or service subject identifying the calling workload.
- `aud` identifying the resource server permitted to accept the token.
- `scope` limiting granted actions.
- `exp` limiting how long the token remains valid.
- Additional claims needed for policy enforcement, such as tenant, environment, or delegation context.

Example Client Credentials token request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=stock.read
```

The client secret in the example is just one client authentication method. Where supported, use `private_key_jwt`, mTLS client authentication, or workload identity to reduce static secret storage. Never embed client secrets in frontends or applications distributed to end users.

When calling the API:

```http
GET /api/v1/stock/SKU-100 HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <access-token>
Accept: application/json
```

`inventory-service` must verify the token, issuer, audience, expiration, token type, and scope. A token issued for `inventory-api` must not be automatically accepted at `payment-api`.

## 6. Constraining Audience and Scope per Service

Audience answers which resource server a token was issued for. Scope answers which functional actions the token is allowed to perform. Both constraints should be enforced together.

Example policy:

| Caller | Resource Server | Granted Scope | Example Action |
|---|---|---|---|
| `order-service` | `inventory-api` | `stock.read`, `reservation.create` | Read stock and reserve items |
| `order-service` | `payment-api` | `payment.intent.create` | Create payment intent |
| `report-service` | `orders-api` | `orders.summary.read` | Read aggregated order data |
| `report-service` | `payment-api` | None | No access to payment data |
| `notification-worker` | `notification-api` | `message.send` | Send notifications via notification service |

Do not grant an `internal:full_access` token to every service simply to ease integration. When a service needs new functionality, grant specific scopes and review the justification, target resource server, and blast radius if credentials leak.

Scopes alone are still insufficient to determine permissions on individual objects. `order-service` may be permitted to call `reservation.create`, yet only for orders belonging to an authorized tenant or project. The target service must verify resource constraints and business state.

## 7. Authorization at the Target Service

The target service is the final executor of the action and is responsible for enforcing policies over the resources it owns. A gateway or caller may perform preliminary checks to reject invalid requests early, but should not be the sole authority deciding permissions.

An authorization decision typically evaluates:

1. **Principal:** which service identity is calling?
2. **Action:** is it reading, creating, updating, deleting, approving, or executing a command?
3. **Resource:** which object or dataset is affected?
4. **Context:** what are the tenant, environment, business state, time, and call purpose?
5. **Delegation:** is the request acting on behalf of a user or another service, and is that delegation valid?

For example, `inventory-service` may allow `order-service` to create reservations while forbidding `report-service` from modifying inventory. `report-service` may read filtered summary data while being barred from reading individual records containing personal data.

Apply deny by default. Grant access only when policy explicitly permits the caller, action, and resource. If identity cannot be verified, a token lacks required claims, or the policy engine is unavailable, fail closed for sensitive actions.

## 8. Never Trust Self-Asserted Identity Headers from Callers

A common mistake occurs when a gateway authenticates a user and attaches headers:

```http
X-User-Id: user-42
X-Role: ADMIN
X-Tenant-Id: tenant-a
```

The backend reads these headers assuming the gateway created them. If the backend can be reached directly, or if the gateway fails to strip client-supplied headers before inserting trusted values, a caller can inject `X-Role: ADMIN` or switch tenants.

Required safeguards:

- Backends must not trust identity headers from arbitrary connections. Only trust metadata generated by an authenticated proxy/gateway across a protected trust boundary.
- Gateways must strip or overwrite client-supplied identity headers before adding verified attributes.
- Restrict direct backend access with network policies and also require service authentication at the backend.
- When propagating user identity across multiple services, use signed tokens with explicit audience, expiry, and claims, or use a token exchange mechanism.
- Never use `X-Request-Id`, `X-Forwarded-For`, or custom headers as proof of authentication.

A private network does not make headers trustworthy. A compromised internal workload can craft requests with spoofed headers just as easily.

## 9. Propagating User Context Across Services

Many flows start from a user and traverse multiple services. Example:

```text
User -> API Gateway -> Order Service -> Inventory Service
                                  \-> Payment Service
```

`order-service` needs to call `inventory-service` and `payment-service` to complete the order. Two identities must be kept distinct: `order-service` is the technical caller, while the user is the initiator of the action.

### Service Calling Under Its Own Identity

With Client Credentials, `order-service` obtains an access token representing itself. The target service knows the caller is `order-service`. If the business flow is purely service-to-service, this model can be appropriate.

### Service Calling on Behalf of a User

If user permissions must be preserved at the target service, the system must pass user context in a verifiable way. Token exchange or an appropriate authorization server delegation flow can exchange the incoming token for a token targeted at the downstream resource server with constrained audience and scopes.

Do not send an arbitrary access token to every service. A token with audience `orders-api` is not implicitly valid at `inventory-api`. Nor should a raw user token be forwarded when the target service is not its intended audience.

### Avoiding Confused Deputy

Confused deputy occurs when a service with broad privileges exercises its own permissions to fulfill a request on behalf of a caller that lacks corresponding permission. For instance, `report-service` has permission to read company-wide data; a regular user requests a report for another tenant; the service uses its broad privileges without checking user permissions or report scope.

To reduce risk:

- Verify the calling service and the user/delegation context separately.
- Scope service tokens or permissions strictly to required functionality.
- Check tenant/object against both service permissions and user permissions when acting on behalf of a user.
- Never accept self-asserted `userId`, `tenantId`, or `role` as sole proof.
- Audit both the actor (user), client/caller (service), and actual action.

## 10. Spring Security Resource Server Configuration Example

A Spring Boot service can verify JWT access tokens using Spring Security Resource Server. Basic configuration example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com
```

Then configure audience and HTTP-level authorization:

```java
@Bean
JwtDecoder jwtDecoder(
        @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer) {

    NimbusJwtDecoder decoder = NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("inventory-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
    return decoder;
}
```

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/v1/stock/**")
                .hasAuthority("SCOPE_stock.read")
            .requestMatchers(HttpMethod.POST, "/api/v1/reservations")
                .hasAuthority("SCOPE_reservation.create")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

This illustrative example requires the Spring Security OAuth2 Resource Server imports and dependencies matching your project version. `issuer-uri` must point to a trusted authorization server; the decoder must validate signature, issuer, expiration, and audience. Configuring `denyAll()` for remaining routes helps avoid accidentally exposing new endpoints without policies.

Scope checks in the filter chain are only functional checks. The service must still verify object and tenant permissions:

```java
@PreAuthorize("hasAuthority('SCOPE_reservation.create')")
public Reservation createReservation(
        UUID orderId,
        UUID tenantId,
        List<ReservationItem> items) {

    Order order = orderRepository.findByIdAndTenantId(orderId, tenantId)
        .orElseThrow(() -> new AccessDeniedException("Order is not accessible"));

    if (!order.canReserveInventory()) {
        throw new IllegalStateException("Order cannot reserve inventory");
    }

    return reservationRepository.save(Reservation.from(order, items));
}
```

In production code, `tenantId` must come from a verified principal or context, not an arbitrary parameter supplied by the client. If this is a service-to-service call on behalf of a user, the service must verify the delegation context against the corresponding token or policy.

When using `@PreAuthorize` on service methods, enable method security with `@EnableMethodSecurity` in the Spring configuration. Never add annotations and assume every method is protected; write tests confirming that method security proxies are active in the real configuration.

## 11. Service Meshes and Network Policies Are Complementary Layers

A service mesh can provide mTLS between workloads, issue identities, manage certificates, encrypt traffic, and enforce policies at sidecar or node proxies. Network policies, firewalls, and security groups restrict which workloads can connect to which ports.

These layers are helpful, but their limitations must be understood:

- mTLS authenticates peers and secures connections; application authorization must still govern actions, resources, and objects.
- Mesh policies can restrict service A calling service B, but are usually insufficient to distinguish `GET /orders` from `POST /refunds` or permissions on individual order IDs.
- If sidecars, nodes, the control plane, or trust bundles are misconfigured, security boundaries can weaken.
- If a service is reachable via another network path bypassing the mesh, mesh policies will not protect that path.
- Network segmentation reduces lateral movement but does not stop an authorized caller from abusing application permissions.

Combine network policies, mTLS/workload identity, tokens with audience/scope, and authorization at the target service. Ensure every entry path into a service passes through equivalent controls.

## 12. Securing Communication via Message Brokers

Not all internal communication is HTTP. Services may send commands or events via Kafka, RabbitMQ, cloud queues, or streaming platforms. Placing a message in a private broker does not automatically prove the producer is trustworthy.

Consumers must verify:

- Which producers are permitted to publish to this topic/queue?
- Which consumer/service accounts are permitted to read and process messages?
- Does the message match expected schema, size, and supported version?
- Does the message carry a signature or trusted provenance when business rules require?
- Can messages be replayed, and how does the consumer handle idempotency?
- Are tenant, object ID, and actor in the payload validated against server-side data?

Broker ACLs restrict producers/consumers at the topic level. However, object and business permissions must still be verified inside the consumer. Never trust self-declared `userId`, `tenantId`, `approvedBy`, or status fields in the payload unless the producer is authenticated and policy permits it.

For critical events, record producer identity, event ID, correlation ID, actor/delegation context, and timestamp. Defend against replay using event IDs/idempotency and stored processing state, rather than relying solely on message-supplied timestamps.

## 13. SSRF and Internal Call Paths

An endpoint allowing the server to fetch URLs, invoke webhooks, generate previews, or import data from external addresses can become a bridge to internal services. If the application does not restrict destinations, an attacker can force the server to send requests to metadata endpoints, control planes, or internal APIs.

SSRF mitigations:

1. Prefer an allowlist of known destination hostnames/services.
2. Allow only required schemes and reject malformed URLs.
3. Resolve DNS and inspect destination IPs; block loopback, private, link-local, and sensitive infrastructure ranges per policy.
4. Re-validate destinations after redirects and defend against DNS changes/rebinding.
5. Set timeouts, response size limits, and redirect limits.
6. Restrict workload outbound networking via network policies or an egress gateway.
7. Even when calling internal services legitimately, still enforce workload identity and authorization at the target service.

Do not assume an endpoint reachable only from a private network is safe. SSRF triggered from an internal workload can cross that network boundary.

## 14. Credential Management, Rotation, and Revocation

Service-to-service credentials need lifecycle management comparable to user credentials, typically automated per workload:

- Prefer workload identities or short-lived certificates over long-lived static secrets.
- When using client secrets, store them in a secret manager, restrict read access, and rotate them periodically.
- Issue short-lived tokens scoped by audience/scope; never store tokens in container images, source code, or logs.
- Revoke credentials when a service is compromised, ownership changes, or an integration is no longer needed.
- Monitor upcoming certificate/token expirations and refresh errors so rotation does not cause outages.
- Separate identities across development, staging, and production.
- Have procedures to re-provision identities when workloads are recreated, scaled, or migrated.

When revoking a service identity, verify that all instances, gateways, caches, and consumers stop accepting the old credential. For self-validating JWTs, consider short lifetimes, introspection, denylists, or session/workload revocation mechanisms as required.

## 15. Testing Authorization Between Services

Testing must cover service identity, tokens, objects, and network paths:

| Test Category | Scenario |
|---|---|
| Service identity | Service without credentials, wrong certificate, invalid workload identity |
| Audience | Token for `inventory-api` sent to `payment-api` |
| Scope | `report-service` attempts to call `reservation.create` or `refunds.create` |
| Object/tenant | Service holds valid scope but accesses an order or tenant out of bounds |
| Header spoofing | Caller sends `X-User-Id`, `X-Role`, `X-Tenant-Id`, or `X-Forwarded-For` |
| Delegation | User token with wrong audience, token exchange lacking scope, over-privileged service acting for unprivileged user |
| Network | Non-allowlisted pod attempts direct service connection; testing paths bypassing gateway/mesh |
| SSRF | URL pointing to loopback, private IP, metadata endpoint, redirect, or DNS rebinding |
| Message broker | Unauthorized producer publishes, consumer lacks ACL, replayed message, or spoofed actor |
| Rotation/revocation | Old token/certificate still accepted after revocation or stale cache |
| Failure mode | Authorization server or policy engine unavailable; verify sensitive actions fail closed |

Integration tests should use at least two service identities with differing permissions and data across multiple tenants. Inspect status codes, response bodies, database state, and side effects. A request returning `403` that still creates a reservation or emits a message is a severe bug.

## 16. Monitoring and Auditing Internal Communication

Logs and telemetry should indicate which service called which service, using which identity, performing which action, and with what outcome. Useful fields include:

- Caller service identity and resource server identity.
- User subject/actor when delegation is present.
- Audience, mapped scopes, and policy decision.
- Route template, HTTP method, or RPC/topic name.
- Tenant/resource identifiers in log-safe form.
- Request/correlation ID, event ID, and timestamp.
- Status code, latency, retry count, and standardized denial reason.

Never log raw access tokens, client secrets, private keys, certificate private material, or full sensitive data. Protect audit logs from tampering and restrict read permissions. For actions such as payments, refunds, permission changes, or data exports, audits must link actor, calling service, and affected resource.

Alertworthy signals may include a service calling endpoints outside its baseline, rising `401`/`403` counts, wrong-audience tokens, a workload connecting to a previously uncalled service, sudden spikes in read volume, or repeated cross-tenant object access attempts. Evaluate deployment context and legitimate traffic shifts before concluding an intrusion occurred.

## 17. Service Authorization Design Checklist

- [ ] Each workload has a distinct service identity; no cluster-wide shared credentials.
- [ ] Every service-to-service connection is authenticated; private networks are never treated as proof of trust.
- [ ] TLS is properly configured; mTLS is used where mutual authentication and workload identity protection are needed.
- [ ] OAuth tokens or credentials carry explicit audience, scope, lifetime, and issuer.
- [ ] Resource servers verify identity, token, audience, and scope before processing.
- [ ] Target services check permissions by action, object, tenant, and business state.
- [ ] Service identity and user identity are kept distinct; delegation is verified via tokens or trusted mechanisms.
- [ ] Backends do not trust self-asserted caller identity headers; gateways strip/overwrite untrusted headers.
- [ ] Network policies, service mesh, and egress controls serve as complementary defense layers.
- [ ] Message producers/consumers have identities and ACLs; consumers validate schema, objects, replay, and business logic.
- [ ] Endpoints making external URL calls enforce SSRF protections and outbound network restrictions.
- [ ] Credentials are stored securely, and rotation/expiry/revocation are controlled and monitored.
- [ ] Tests cover unauthorized callers, wrong-audience tokens, cross-tenant objects, header spoofing, and gateway-bypass paths.
- [ ] Logs/audits record caller, actor, resource, and authorization decisions without storing secrets.

## Conclusion

Internal requests can still originate from compromised workloads, stolen credentials, or exploited call paths. Every service must verify the caller's identity, constrain tokens by audience and scope, and independently check permissions on the actions, objects, and business context it handles. mTLS, workload identity, OAuth 2.0, service meshes, and network policies form complementary defense layers; none replaces the target service's authorization responsibility. By clearly separating service identity from user identity, controlling delegation, and monitoring internal traffic, systems contain lateral movement and limit damage if a component is compromised.
