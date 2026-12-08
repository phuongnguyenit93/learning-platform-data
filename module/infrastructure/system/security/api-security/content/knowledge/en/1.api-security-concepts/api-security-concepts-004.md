# Being stateless does not eliminate security state

> An API can process each request independently and still need to know whether a user remains active, which objects they are allowed to access, what state an order is in, and how much usage quota remains. **Statelessness is how communication between requests is structured; it does not mean the system has no security state.**

In API Security, equating "stateless" with "no state needs to be stored" makes it easy for a system to trust stale information inside tokens, miss object-level access controls, allow sensitive operations to be replayed, or enforce resource limits inconsistently across servers.

## 1. Understanding statelessness accurately

HTTP is designed around a stateless model: one request does not inherently depend on the previous request. The server receives a request, processes it, and returns a response; the protocol does not require the server to remember a client's entire conversation.

An API typically leverages this property by requiring each request to carry enough information to establish context, such as:

```http
GET /api/orders/ord-782 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Accept: application/json
```

An access token lets the API identify the principal and certain attributes granted at issuance time. The server can verify the token's signature without maintaining a per-client HTTP session.

However, three concepts must be distinguished:

| Concept | Meaning | What cannot be inferred |
|---|---|---|
| Stateless HTTP | Requests are processed independently at the protocol level | That the application has no data changing over time |
| No server-side session | The server does not need to store a conversational session per client | That there is no need to look up accounts, permissions, or business data |
| Self-contained JWT | The token carries claims verifiable via a signature | That every claim is always up to date or that the token cannot be revoked |

A system that is stateless at the communication layer can still rely on databases, Redis, identity services, policy engines, and event stores. These components hold the state needed to make security decisions.

## 2. Security state that still exists

Security state is data that can change over time and affects whether a request should be accepted. Common categories include:

| State category | Examples | Decision affected |
|---|---|---|
| Identity lifecycle | Account active, locked, or disabled; password recently reset | Whether to accept the identity and credentials |
| Current permissions | Roles, scopes, organization permissions, delegated permissions | Whether the principal may call the function or perform the action |
| Data relationships | Record owner, tenant member, document share recipient | Whether the principal may read or modify the specific object |
| Business state | Order pending approval, payment completed, request canceled | Whether the action is valid at this point in time |
| Sessions and tokens | Revoked token, used refresh token, terminated login session | Whether the credentials remain valid |
| Anti-abuse | Request count in a time window, failed login attempts, remaining quota | Whether the request exceeds thresholds or requires extra verification |
| Operation integrity | Processed idempotency key, previously seen nonce | Whether the request is a duplicate or replayed operation |

Not every request needs to read all state categories. The API must determine which categories apply to each endpoint and fetch data from the corresponding authoritative source.

For example, `GET /orders/{id}` needs to verify the token, account status, read permission, and the caller's relationship to the order. `POST /payments/{id}/capture` must additionally verify payment status, authority to perform the capture, quota/limits, and whether the request has already been processed.

## 3. Self-contained tokens do not mean permissions are always current

JWTs often carry claims such as `sub`, `iss`, `aud`, `exp`, `jti`, `scope`, or `tenant_id`. The signature lets the API detect tampering; the claims tell the API who the token was issued for, by whom, where it should be used, and within what time window.

Crucially, claims reflect information at the moment the token was issued. Suppose an administrator receives a token with `role=ADMIN` at 09:00. At 09:05, the administrator's privileges are revoked or their account is locked. If the API only verifies the token signature and `exp` timestamp, the token may still be accepted until it expires.

This is the **state freshness** problem. A valid signature proves the token has not been tampered with; it does not prove that the permissions inside the token still match current data.

### Choosing how to manage token validity

Systems can combine one or more of the following approaches:

| Approach | How it works | Primary trade-off |
|---|---|---|
| Short-lived access tokens | Reduces the window during which stale tokens remain accepted | Clients/users may need to refresh tokens more frequently |
| Token introspection | The API asks the identity server whether the token is still active | Increases network dependency and latency toward the identity service |
| Revocation list by `jti` | Stores revoked token IDs and checks them on incoming requests | Requires a shared state store and expiration cleanup policies |
| Token version or security stamp | Compares a version in the token against the account's current version | Requires querying or caching the current version |
| Live permission check at action time | Reads permissions from an authoritative data source before sensitive operations | Adds query overhead and requires handling data-source failures |

No option is free. Long-lived tokens verified solely locally offer low latency, yet immediate revocation is harder. Direct state checks yield fresher decisions, yet increase cost and dependency on state stores. Designs must reflect the risk level of each endpoint.

For sensitive actions such as changing payout details, granting admin privileges, exporting bulk data, or approving transactions, do not rely solely on a potentially stale permission claim. Enforce live permission checks, re-authentication, or step-up confirmation per system policy.

## 4. Per-request authentication is not enough: enforce per-object authorization

Authentication answers "who is sending the request?". Authorization answers "what is this principal allowed to do on which specific resource?". These two steps are related, not interchangeable.

A valid token proves the caller is `user-17`. It does not automatically prove that user may read every order in the system. If an API only checks `isAuthenticated()` and loads a record by a client-supplied ID, the endpoint can suffer from Broken Object Level Authorization (BOLA).

For example, an order read endpoint must bind the query to the caller's tenant or access scope:

```java
@GetMapping("/orders/{id}")
public OrderDto getOrder(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt) {

    String tenantId = jwt.getClaimAsString("tenant_id");
    String subject = jwt.getSubject();

    Order order = orderRepository
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND));

    authorizationService.requireCanReadOrder(subject, order);
    return orderMapper.toDto(order);
}
```

This is an illustrative example. In production applications, how tenant context is resolved and how permissions are enforced must match your data model, resource-hiding policy, and authorization mechanism.

Principles to uphold:

- Never treat client-supplied resource IDs, `tenant_id`, or `user_id` as proof of ownership.
- Enforce object-level authorization on every endpoint that reads, updates, deletes, downloads files, or performs actions on a resource.
- In multi-tenant systems, tenant constraints must apply consistently across queries and writes—not just in the UI or a single endpoint.
- Return only the data fields the principal is permitted to view. Access to an object does not automatically grant permission to read all of its properties.
- Re-verify permissions at execution time for high-risk actions, especially when permissions could change while a request is in flight.

Having `tenant_id` in a token can aid routing or establish initial context. The actual relationship among principal, tenant, and resource still must be verified against authoritative data.

## 5. Business state determines whether an action is valid

A request may come from an authenticated user with functional permission, yet the action may still be invalid because the object has moved to a different state.

For example, an employee has permission to approve orders. Order `ord-782` is currently `PENDING`, so approval may be valid. However, if another employee already approved or canceled the order moments earlier, a subsequent request must not proceed based on stale state seen by the client.

Model allowed state transitions explicitly:

```text
PENDING  --approve-->  APPROVED
PENDING  --reject-->   REJECTED
PENDING  --cancel-->   CANCELLED
APPROVED --ship---->   SHIPPED
```

Every state transition must verify all of the following together:

1. Does the principal have permission to perform the action on this object?
2. Does the object's current state permit the transition?
3. Do related business conditions—such as limits, deadlines, or secondary approvals—still hold?
4. Has another request just modified the object or executed the same operation?

Checking and updating in two separate steps creates a race condition. Two requests can both read `PENDING`, both pass validation, and both execute the operation. Protect state transitions with transactions, appropriate locking, or conditional updates.

Example SQL using a state condition:

```sql
UPDATE orders
SET status = 'APPROVED', approved_by = :actor_id
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'PENDING';
```

The application must check the affected row count. If it is `0`, either the object does not exist within the caller's scope or its state has already changed; the API must respond according to the system's information-disclosure policy. Authorization checks and updates must also sit within a consistent transaction boundary so data cannot change between validation and persistence.

## 6. Replay protection and ensuring operations are not duplicated

A stateless API can receive the same request multiple times. This happens when clients retry after timeouts, proxies retransmit requests, or attackers replay captured requests.

For read-only operations, repetition usually carries lower risk. For creating orders, transferring funds, processing payments, or granting permissions, duplicate execution can cause severe consequences.

An **idempotency key** is a state-management pattern to recognize retries of the same operation. The client sends a key unique to the scope of the operation; the server stores the key alongside its processing outcome. Upon receiving an already-processed key, the server returns the stored result or an in-progress status per the API contract instead of applying side effects again.

```http
POST /api/payments
Authorization: Bearer eyJ...
Idempotency-Key: 9d3a8b0e-7d1c-4f1a-ae54-2f5c6d9f1a22
Content-Type: application/json

{"orderId":"ord-782","amount":1250000}
```

The idempotency store must define key scope, retention duration, handling of concurrent duplicate requests, and binding of the key to both the principal and request payload. If the same key is reused with a different payload, the API should reject the request rather than treating it as the same operation.

For protocols requiring message-level replay protection, timestamps, nonces, request signatures, or client-bound tokens may be required. Used nonces must be recorded over an appropriate window so the server can detect duplicates. Checking timestamps alone is insufficient if the exact same request can still be replayed multiple times within the accepted window.

## 7. Resource limits also require shared state

Rate limiting, failed-login lockouts, and limits on newly created resources' size or count all rely on state accumulated across multiple requests.

If each API instance counts in local memory, callers can gain extra quota whenever requests are routed to different instances. Instance restarts also wipe local counters. In multi-server systems, counters must be shared or managed by a dedicated layer such as Redis or an API gateway.

Rate-limit keys must reflect actual policy: by IP, account, API key, tenant, endpoint, or a combination of dimensions. Limiting solely by IP can penalize legitimate users sharing a network; limiting solely by account can miss distributed abuse across many accounts.

For quota-consuming actions, update counters atomically so two concurrent requests do not observe the same remaining balance and both get admitted. Systems must also define fallback behavior when the counter store fails: temporary rejection, fallback quotas, or stricter throttling, depending on endpoint risk.

## 8. Integrating security state into the request flow

A typical processing flow can be structured as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant I as Identity / Token Store
    participant P as Policy / Data Store
    participant R as Rate Limit Store
    C->>A: Request + access token
    A->>A: Verify signature, issuer, audience, exp
    A->>I: Check token/account status if policy requires
    I-->>A: Current status
    A->>R: Check and update quota
    R-->>A: Quota result
    A->>P: Check object permissions and business state
    P-->>A: Policy and data result
    A->>P: Persist changes in transaction if permitted
    P-->>A: Update result
    A-->>C: Response
```

Not every API needs to call every service shown in the diagram. Steps may live inside a single application or run across middleware, gateways, and dedicated services. What matters is that every decision draws from the appropriate data source with explicit rules for data freshness.

### Defining the source of truth and required freshness

For each category of state, the development team should answer:

- Which source is authoritative? For instance, the accounts database, identity service, policy store, or domain system.
- Is data read directly or via cache? How stale can the cache safely be?
- What events mutate the data, and what mechanism updates or invalidates the cache?
- If the state source is unreachable, is the endpoint allowed to proceed?
- Do multiple instances or services observe consistent state?

Not all data requires immediate consistency. An analytics dashboard can tolerate delayed data. Revoking admin permissions, checking ownership before loading private data, or confirming payment status typically demands higher freshness. Caching decisions must weigh the consequences of accepting stale state.

For critical security checks, if a mandatory condition cannot be verified, fail closed or require a retry per policy. Never treat a connection failure to an identity service or policy store as proof that the user is authorized.

### Separating decision state from audit data

Audit logs record who did what, to which object, when, and with what outcome. They are crucial for investigations and anomaly detection, yet routine logs should not substitute for an authoritative state store when making live authorization decisions.

Security event logging should avoid storing access tokens, refresh tokens, passwords, secret keys, or excessive personal data. Instead, log the processed `jti`, internal principal ID, action type, controlled object identifier, and decision outcome. Read access to logs must itself be restricted and monitored.

## 9. Testing state changes and concurrency scenarios

API Security testing must go beyond valid-token versus invalid-token cases. For each endpoint, test scenarios involving current state and state changes across requests:

| Scenario | Outcome to verify |
|---|---|
| Account locked after access token issuance | Subsequent requests are rejected within the revocation policy window |
| Admin privileges recently removed | Old token does not retain privileges beyond the accepted staleness bound |
| User swaps order ID to another user's ID | Cannot read or modify objects outside granted scope |
| Tenant in token mismatches resource tenant | Both queries and writes are strictly scoped to the correct tenant |
| Two requests simultaneously approve one order | Only one valid state transition is recorded |
| Client resends payment request with same idempotency key | No additional transaction or side effect is created |
| Same idempotency key with a different payload | Request is rejected per the API contract |
| Requests distributed across multiple API instances | Rate limits remain consistently enforced per policy |
| State store or identity service temporarily unreachable | API handles failures per defined error policy without failing open |
| Permission cache not yet updated after revocation | Observed lag stays within the accepted risk threshold |

Write integration tests for privilege revocation, business state transitions, and concurrent request handling. Unit tests for a single JWT verification function cannot prove that the whole API honors current permissions and state.

## 10. Common misconceptions

**"Using JWTs means no session storage is needed."** You may avoid traditional conversational sessions, yet still need revocation state, security versions, refresh tokens, live permissions, and business data.

**"If a token has a valid signature, the request is safe."** A signature only verifies integrity and issuer against trusted keys. The API still must check conditions such as `iss`, `aud`, `exp`, account status, permissions, and resource scope.

**"Having a role in the token is enough for authorization."** Roles typically express only function-level permissions. APIs still must verify permissions per object, per tenant, and per field as required.

**"A stateless API does not need Redis or a database for security."** Rate-limit counters, revocation lists, nonces, idempotency keys, and account status may all require shared storage.

**"Each request is independent, so prior requests do not matter."** Multiple requests can mutate the same resource or draw down the same quota. Current state and operation atomicity still determine the outcome.

## 11. Design principles

When designing an endpoint, start from the action and the data it affects. Identify the identity to authenticate, function-level permissions, object-level permissions, business state, and relevant resource limits. Then specify authoritative data sources, required freshness, cross-instance synchronization, and failure behavior when verification is unavailable.

Statelessness helps APIs scale and avoids per-server session affinity. Security still requires managing state in the right places, checking the right state for every decision, and safely handling concurrent requests. **A secure stateless API does not rely on memory of a previous request, yet always checks the exact current state needed to decide whether the current request is permitted.**
