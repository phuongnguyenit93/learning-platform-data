# APIs are the trust boundary between clients, services, and data

In an API-driven system, a client sends requests to a service to read or modify data. Every request crosses a *trust boundary*: data, identity, and intent originating from one security domain must be verified before the receiving domain allows them to affect its resources.

API Security must therefore be designed per endpoint, data object, and business flow. Successful login only tells you that the system has identified the caller's principal. HTTPS only protects data in transit. Neither proves that the principal is allowed to invoke a specific function, access a specific record, or perform a valid state change.

## 1. What is a trust boundary?

A trust boundary is the point where data or authority crosses from a domain of one trust level into a domain of another trust level. On the receiving side, the system must verify what is required before relying on the information that just crossed the boundary.

For example, a shopping application may have the following domains:

```mermaid
flowchart LR
    C[Client / browser / mobile app] -->|HTTPS, token, request| G[API Gateway / Edge]
    G -->|Request verified at the edge layer| S[Order Service]
    S -->|Query scoped to principal permissions| D[(Order Database)]
    S -->|Controlled outbound request| X[Payment Provider]
```

The arrows represent points where information crosses a boundary. They do not mean that downstream components are implicitly trusted. The gateway may filter traffic and verify tokens, but the service still has to enforce authorization on orders. The service may be permitted to access the database, but queries still have to be scoped to the right tenant and the right record. When the service calls an external system, both the target URL and the response data must also be controlled.

Trust is not a binary label of "logged in" or "internal". A request can be authenticated yet still untrusted in other respects:

- Who the caller is may have been verified, but whether they are allowed to perform this action still needs to be checked.
- An ID in the path may be well-formed, but whether the corresponding record falls within the caller's access scope still needs to be checked.
- JSON may parse successfully, but whether the values satisfy business rules still needs to be checked.
- An internal service may be authenticated, but the data it sends to another service still needs to be validated against the contract and granted permissions.

## 2. Why is the API a critical security boundary?

The API is typically where a system exposes its business capabilities and data to clients or other systems. The backend service may hold database credentials, permission to call internal services, or authority to execute transactions. If an API trusts requests too readily, a minor flaw at the boundary can lead to reading other users' data, unauthorized state changes, or resource exhaustion.

Parts of a request that must be treated as caller-controlled input include:

- Path and query parameters, such as `orderId`, `page`, `sort`, or search filters.
- Headers, including tokens, tenant hints, `Origin`, `Forwarded`, and proxy-forwarded headers.
- JSON bodies, form data, uploaded files, and webhook payloads.
- URLs or hostnames that the client asks the service to access.
- Call rate, payload size, number of items in a batch, and endpoint invocation order.

Even when requests come from an official application, users can still modify requests using browser developer tools, proxies, or scripts. The user interface must never be treated as an authorization mechanism. Hiding a "Delete" button does not stop a user from sending `DELETE /api/orders/{id}` directly.

Similarly, a request should not be trusted merely because it originates from an internal network. A service may be called by another workload, a compromised service account, or a breached component. Each service needs to verify the caller's identity and grant only the permissions required for each operation.

## 3. Analyzing a request through four questions

Before implementing an endpoint, define at least four elements:

| Element | Question to answer | Example with `GET /api/orders/{orderId}` |
|---|---|---|
| Actor | Who is calling? | User with subject `user-123` in a verified access token |
| Action | What do they want to do? | Read order details |
| Object | Which resource is affected? | The order with the ID in the path |
| Scope/context | Within what scope are they allowed to do it? | An order belonging to the user or tenant they are authorized to access |

For write operations, you also need to check which attributes are allowed to change and whether the current business state permits the operation. For example, a buyer may be allowed to view their own order, but must not be able to change `customerId`, `totalAmount`, or payment status themselves.

An access-control decision typically needs to satisfy all of the following conditions simultaneously:

1. The caller's identity has been authenticated.
2. The caller is authorized to invoke the corresponding function.
3. The caller is authorized on the specific object and tenant.
4. The submitted data fields fall within the allowed updatable scope.
5. The current state and context allow performing the action.

Checking only a coarse role such as `USER` or `ADMIN` can cause the system to miss object-level permissions. This is a common root cause of *Broken Object Level Authorization* (BOLA), often referred to as IDOR: a user swaps an ID in the URL and reads or modifies someone else's record.

## 4. Authentication does not replace authorization

**Authentication** answers "who is the caller?". With JWT-based access tokens, the resource server must verify the signature using trusted keys and validate claims against the token issuance contract, such as `iss`, `aud`, `exp`, and `nbf`. Merely decoding a JWT payload is not authentication. The system also needs key lifecycle management, revocation, or token lifetime limits according to security requirements.

**Authorization** answers "what is the caller allowed to do on which resource?". Authorization should be enforced where sufficient business context exists. It can be broken down into layers:

- **Function-level authorization:** is the caller allowed to invoke read, create, refund, or delete functionality?
- **Object-level authorization:** does the record belong to the caller or lie within the scope the caller is assigned to manage?
- **Property-level authorization:** is the caller allowed to modify specific fields such as shipping address or payment amount?
- **Business-state authorization:** can an order that is already paid or delivered still be canceled?

Do not take `userId`, `ownerId`, `role`, or `tenantId` from the request body as proof of identity or authority. Those values may be business data to validate, but the caller's identity must come from a verified security context. If the application supports administrators or delegation, enforce administrative/delegated access using an explicit, auditable rule.

### Example: enforcing order read access in Spring

The following example illustrates two layers of checks: function-level permission and access to the specific record. Assume Spring Security Resource Server has verified the JWT, method security is enabled, and the `sub` claim maps to the internal customer ID by convention.

```java
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
class OrderController {
    private final OrderService orderService;

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    OrderResponse getOrder(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {
        UUID customerId = UUID.fromString(jwt.getSubject());
        return orderService.getOrderForCustomer(orderId, customerId);
    }
}
```

The service scopes the query by both order ID and customer ID:

```java
@Service
@RequiredArgsConstructor
class OrderService {
    private final OrderRepository orderRepository;
    private final OrderMapper orderMapper;

    @Transactional(readOnly = true)
    OrderResponse getOrderForCustomer(UUID orderId, UUID customerId) {
        Order order = orderRepository
                .findByIdAndCustomerId(orderId, customerId)
                .orElseThrow(OrderNotFoundException::new);

        return orderMapper.toResponse(order);
    }
}
```

The repository method can be derived by Spring Data JPA from its name:

```java
Optional<Order> findByIdAndCustomerId(UUID id, UUID customerId);
```

The scope check blocks callers without permission to read orders. The `id` and `customerId` predicates in the query prevent a user with a valid scope from reading another customer's order. Production applications need to handle cases where `sub` is not a UUID or not directly the customer ID by mapping the principal to an internal account. If delegated access exists, the query condition must reflect that delegation relationship.

Depending on product policy, the service may return `404 Not Found` for both non-existent records and unauthorized records to avoid disclosing resource existence. If returning `403 Forbidden`, consider whether disclosing that the resource exists is appropriate. Either way, record data must never be returned before authorization checks complete.

## 5. Validating data at ingress and egress boundaries

Validation verifies that data is structurally sound and conforms to the rules accepted by the endpoint. It should be enforced at multiple levels:

- **Type and format:** can the UUID be parsed, is the date formatted properly, and does the enum belong to the supported value set?
- **Bounds:** what are the maximum string length, maximum element count, and maximum request and file upload sizes?
- **Semantics:** must order quantity be greater than 0, must the end date not precede the start date, and is the state transition valid?
- **Data relationships:** does the product exist and remain available for ordering, and does the address belong to the current account?

Prefer input DTOs with an explicit allowlist of fields. Do not bind requests directly to entities containing internal fields such as `ownerId`, `tenantId`, `role`, `approved`, `balance`, or `paymentStatus`. This mitigates *mass assignment* vulnerabilities, where a caller adds unintended fields to JSON and overwrites properties they are not allowed to control.

For example, a shipping address update endpoint should accept only address fields:

```java
public record UpdateShippingAddressRequest(
        @NotBlank @Size(max = 120) String recipientName,
        @NotBlank @Size(max = 200) String street,
        @NotBlank @Size(max = 80) String city,
        @NotBlank @Size(max = 20) String postalCode) {
}
```

After validation, the service still must verify that the caller is authorized to update the order's address and that the order status permits the change. Validation does not replace authorization.

When querying the database, use parameterized queries or ORM binding mechanisms instead of concatenating SQL strings from input. When returning responses, map to a response DTO containing only the fields the caller needs. Do not serialize entire entities if they contain internal fields or personal data that should not be exposed.

## 6. Controlling outbound calls and SSRF risk

An endpoint may accept a URL from a user to fetch an image, verify a webhook, or retrieve data from another source. If the service fetches arbitrary URLs using its own network privileges, an attacker can force the service to access internal resources or infrastructure metadata endpoints. This is the risk of *Server-Side Request Forgery* (SSRF).

Key controls include:

- Allow only necessary schemes, typically HTTPS, and prefer an allowlist of approved hostnames/services over accepting arbitrary URLs.
- Inspect IP addresses after DNS resolution; block loopback, private, link-local, and sensitive infrastructure address ranges unless there is a legitimate requirement.
- Handle redirects strictly; never allow an allowlisted URL to redirect to a prohibited destination.
- Set timeouts, response size limits, and redirect count limits; never read unbounded responses into memory.
- Use egress policies or outbound proxies to restrict connections and limit impact if application-level checks are bypassed.

Checking only the initial hostname string is insufficient in many situations, because DNS can resolve to a different address and redirects can alter the destination. Validation rules must apply to the actual address being connected to.

## 7. Preventing resource abuse and business flow bypass

A syntactically valid request can still cause harm if it consumes excessive resources or calls business steps out of order. APIs must enforce limits aligned with processing capacity and the business value of each endpoint.

Examples of resource controls:

- Limit page size, pagination depth, number of IDs in a batch, and body size.
- Restrict file types, file sizes, processing time, and concurrent tasks.
- Apply rate limits or quotas by account, API key, tenant, and operation type; expensive endpoints may require dedicated limits.
- Configure timeouts for database queries and downstream service calls; avoid letting one request hold connections or workers too long.
- Return `429 Too Many Requests` when callers exceed limits appropriately, optionally providing safe retry information.

For business flows, the server must determine price, owner, and current state from trusted data sources. For instance, do not accept `totalAmount` from the client as the amount to charge. When creating payments or performing operations that may be retried due to network failures, consider idempotency keys and database uniqueness constraints to prevent duplicate transactions.

Model state transitions explicitly. An order may transition from `PENDING` to `PAID` after payment outcome verification, but the client should never be allowed to send `status: "PAID"` directly to skip confirmation. Every state transition must verify the actor, permissions, current state, and business conditions.

## 8. Protecting data across the entire request lifecycle

As data flows through an API, controls are needed in transit, at rest, in processing, and in logs:

- Use TLS for external connections and appropriate authentication between services; do not treat transport encryption as a substitute for authorization.
- Apply least-privilege database permissions per service and scope queries to the required tenant or data boundary.
- Return only the fields the caller needs. Mask or strip sensitive data from responses, error messages, and logs.
- Never log access tokens, passwords, secrets, card data, or payloads containing full personal data.
- Store secrets in a secret management system; maintain processes for rotating and revoking credentials.
- Encrypt sensitive data at rest according to system requirements and manage keys separately from data.

Error messages returned to clients should be informative enough to handle without leaking stack traces, SQL queries, internal paths, or infrastructure configurations. Investigative details belong in internal logs with restricted access.

## 9. Testing and monitoring along trust boundaries

API Security testing must cover both allowed cases and denied cases. For each endpoint, test at least the following scenarios:

| Scenario | Outcome to verify |
|---|---|
| Missing token or invalid signature/expired token | Request is rejected before accessing data |
| Valid token but missing functional permission | Action is not executed; appropriate status code returned |
| User A alters ID to access User B's data | Cannot read, modify, or delete User B's data |
| Caller sends extra `ownerId`, `role`, or `status` outside the DTO | Fields are rejected or ignored per contract; no unauthorized privilege or state change |
| Caller sends malformed or out-of-bounds data | Request is cleanly rejected without overloading the service |
| Caller asks the service to access an internal URL | Connection is blocked per SSRF policy |
| Caller repeats payment action or sends concurrent requests | No duplicate transaction or invalid state transition occurs |
| Caller accesses another tenant | Cannot read or modify data outside the granted tenant |

Maintain dedicated tests for each endpoint and object type, rather than only verifying that authentication middleware runs. Integration tests should confirm that authorization conditions are actually enforced in the service or data query. For critical flows, add concurrency and retry tests.

Production monitoring should record the verified actor, endpoint, action, resource reference identifier, allow/deny decision, correlation ID, and processing outcome at an appropriate level. Do not log secrets or sensitive payloads. Track signals such as unusual spikes in `401`/`403` responses, repeated attempts to access different IDs, elevated `429` rates, unusually large requests, slow queries, and errors when calling external systems. Logs must be protected from tampering and accessible only to authorized personnel.

## 10. Design checklist for each endpoint

Before releasing an endpoint into production, answer the following questions:

- [ ] Who is a legitimate caller and how does the system verify their identity?
- [ ] What functional permissions does the caller need to perform the operation?
- [ ] Where are object-level and tenant-level permissions checked?
- [ ] Which fields is the caller allowed to send or update?
- [ ] What format, bounds, and business rules are enforced on input?
- [ ] Does the response expose data beyond what the caller needs?
- [ ] Does the endpoint call external URLs or services; how are destinations restricted?
- [ ] Are there limits on size, rate, processing time, and concurrent operations?
- [ ] Can retries or concurrent calls create duplicate transactions or corrupt state?
- [ ] Are there tests for unauthorized access, cross-tenant access, malicious input, and resource abuse?
- [ ] Are logs and metrics sufficient to detect anomalous behavior without exposing sensitive data?

## Conclusion

Treat every API endpoint as a security policy enforcement gate between the caller and the service's capabilities. The system must verify identity, functional permissions, object permissions, modifiable fields, and business conditions before reading or updating data. Gateways, services, databases, and outbound connections all need to enforce controls appropriate to the boundary they govern. This approach ensures API Security protects the actual resources and business flows, rather than relying solely on whether a user is logged in or the connection is encrypted.
