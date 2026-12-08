# Internal Services and Third Parties as Attack Paths

An API can be well protected at its public gateway and still be breached through an internal service, a webhook, or an external provider. When a system is split into multiple services, every call between components introduces another trust boundary, an identity to authenticate, a permission to check, and a data path to control.

In the `SECURITY_API_SECURITY` module, API security is designed per endpoint, data object, and business flow. Therefore, internal networks cannot be treated as safe by default, nor can an authenticated service be assumed permitted to perform every operation. Every service must verify who is calling, on whose behalf the call is being made, which data is being accessed, and whether the action is valid in the business context.

## Learning Objectives

After this lesson, learners will be able to:

- Identify internal services, third-party systems, webhooks, queues, and shared platforms as components of the API attack surface.
- Distinguish service identity authentication from operation authorization on endpoints, tenants, and data objects.
- Analyze attack paths such as SSRF, privilege escalation through intermediary services, webhook spoofing, credential exposure, and resource exhaustion from chained calls.
- Design service-to-service and external integration flows following least privilege, receiver-side verification, and blast-radius containment when a component is compromised.
- Build tests and monitoring to detect anomalous behavior between services and with external providers.

## 1. Why Are Internal Services and Third Parties Attack Surfaces?

An API system usually has more components than users see. For example, a request to view an order may traverse an API Gateway, Order Service, Customer Service, and Inventory Service. During checkout or notifications, the system also calls a Payment Provider, Email Provider, or analytics platform.

```mermaid
flowchart LR
    U[Client Application] --> G[API Gateway]
    G --> O[Order Service]
    O --> C[Customer Service]
    O --> I[Inventory Service]
    O --> P[Payment Provider]
    O --> N[Notification Provider]
    P -->|Webhook| W[Webhook Endpoint]
    W --> O
```

These connections create several types of trust boundaries:

| Component | Why It Carries Risk | Example Data or Permissions to Protect |
|---|---|---|
| Internal service | May be overly trusted simply for residing in a private network; a compromised service can probe and call other services | Customer profiles, inventory, orders, admin privileges |
| API Gateway or intermediary backend | May forward identity improperly, hold overly broad tokens, or act as a confused deputy | User identity, tenant, endpoint call permissions |
| Third-party system | Lies outside direct control; vendor credentials, configurations, staff, or software can be compromised | Payment data, contact info, transaction status |
| Webhook | Inbound request from another system; sender can be spoofed or old events replayed | Payment, refund, shipping events |
| Message broker and worker | Messages can be forged, replayed, processed twice, or consumed with excessive permissions | Business commands, event data, background jobs |
| Service discovery, secrets, and control plane | Can leak topology, credentials, or allow routing configuration changes | Service addresses, certificates, API keys, policies |

A private network only describes network placement. It does not prove the calling service is legitimate, that the user is authorized to view the object, or that returned data is allowed to be sent to a vendor. HTTPS or mTLS protects the transport channel and helps identify the peer, but does not automatically decide business permissions.

## 2. Threat Modeling Inter-System Connections

Before choosing solutions, map data flows and identify trust boundaries. For each connection, answer:

1. **Who is calling?** A user, a service's workload identity, operations staff, a vendor, or a webhook?
2. **On whose behalf?** Is the service executing a system task on its own, or acting on a specific user's and tenant's request?
3. **Which endpoint and action?** Read, create, update, refund, export data, or administer?
4. **Which object is affected?** Which tenant owns the object, who is the owner, and how sensitive is the data?
5. **Where does the data go?** Is it sent to a third party, written to logs, placed on a message broker, or stored in another region?
6. **If a component is compromised, what is the blast radius?** Which services can an attacker call with that credential, how much data can they read, or how many resources can they consume?

A useful threat model records at least assets, identities, trust boundaries, data paths, granted permissions, and detection measures. Do not just list service names; specify the permitted actions and data across each connection.

### Identities That Must Be Distinguished

Within an inter-service request, three contexts can coexist simultaneously:

- **Workload identity:** which service is opening the connection, e.g., `order-service`.
- **User identity:** who initiated the business action, if the request originated from a user.
- **Tenant and object context:** which tenant the request operates in and which order, account, or resource it targets.

Do not collapse these three contexts into arbitrary headers like `X-User-Id` or `X-Tenant-Id` and blindly trust their values. Client-controlled headers can be forged. The receiving service must extract workload identity from the established authentication mechanism, obtain user context from a verified token or delegation mechanism, and then check tenant and permissions on the actual object.

## 3. Common Attack Scenarios

### 3.1. Compromising One Service and Moving Laterally

Suppose a public endpoint has an injection flaw or unsafe file handling. An attacker compromises one workload. If every service in the private network can call every other service and shares an overly privileged credential, the compromised workload can probe service discovery, call admin APIs, read data, or create new service accounts.

The attack path may unfold as follows:

```mermaid
flowchart TD
    A[Vulnerable public endpoint] --> B[Workload A compromised]
    B --> C[Read credentials or probe internal services]
    C --> D[Call Service B with broad privileges]
    D --> E[Read data or perform unauthorized actions]
    E --> F[Move laterally to next service]
```

Root causes typically include network-location-based trust, shared service accounts, overly broad inter-service call permissions, and missing authorization checks at the receiving service. Network segmentation reduces reachable paths but does not replace per-API authentication and authorization.

**Mitigation:** issue distinct identities per workload; permit only necessary caller-callee pairs; use short-lived credentials; verify identity at the receiving service; scope permissions by action; restrict egress; monitor newly appearing service-to-service call relationships.

### 3.2. Intermediary Service Becomes a Confused Deputy

A backend with permission to read all orders calls Order Service on a user's behalf. If the backend only passes `orderId` without forwarding or verifying user context, Order Service may see only a valid service account and return any order. An attacker swaps `orderId` in the request to read orders from another tenant.

This is Broken Object Level Authorization (BOLA/IDOR) crossing a service boundary. The intermediary service holds valid privileges, yet uses its own authority to fulfill a request the user is not allowed to make.

**Mitigation:** Order Service must check permissions on each object. Policy may require simultaneously that the workload is allowed to call the endpoint, the user is allowed to perform the action, and the object belongs to a tenant the user may access. If the task is genuinely a system-initiated background job, use a dedicated system principal and narrow scope rather than impersonating a user.

### 3.3. SSRF Entering the Internal Network

An API lets users supply a URL to fetch images, test webhooks, or pull partner data. If the backend calls that URL directly, an attacker can aim the request at loopback addresses, private networks, link-local addresses, admin ports, or cloud infrastructure metadata services. A public endpoint thus becomes a bridge to internal resources.

Example of an abusable design:

```text
POST /image/import
{
  "url": "https://user-controlled-host.example/image.png"
}
```

Even if the initial URL string is checked, validation can be bypassed via DNS rebinding, IPv6 addresses, redirects to another host, differing URL normalization, or an overly permissive proxy.

**Mitigation:** prefer selecting partners from a pre-configured identifier list instead of accepting arbitrary URLs; allow only necessary schemes and ports; resolve DNS and inspect all IPv4/IPv6 addresses; block loopback, private, link-local, multicast, and reserved addresses; re-validate after redirects or disable redirects; limit timeouts, response size, and redirect count; enforce egress policies at the network or proxy layer. For internal calls, use clients pre-configured by service name rather than letting users control the destination.

### 3.4. Spoofing or Replaying Webhooks

A webhook is an inbound API from a provider. If an endpoint only checks a field like `status=paid`, anyone who knows the URL can send a fake request to mark an order paid. Even a validly signed request can be replayed if there is no timestamp, nonce, or duplicate-processing check.

**Mitigation:** verify signatures over the raw request body per the provider's exact specification; compare signatures in constant time; check timestamps within an allowed window; use event IDs or idempotency keys to prevent replay; verify transaction status with the provider's API before taking financially consequential actions; process webhooks asynchronously and persist event audit trails. Never rely on source IP address as the sole authentication mechanism.

### 3.5. Exposure or Misuse of Third-Party Credentials

A provider's API key can leak through source code, logs, container images, config files, support tickets, or developer machines. If one key is shared across environments and holds admin rights, key exposure can cause widespread data leaks.

**Mitigation:** store secrets in a secret manager; issue distinct keys per app, environment, and provider; restrict permissions, IPs, or resources if the provider supports it; schedule rotation and revocation; avoid putting secrets in URLs; redact sensitive data in logs; monitor anomalous key usage. When key exposure is suspected, revoke or rotate the credential and audit activity during the affected window.

### 3.6. Tokens with Improper Audience or Scope

An access token issued for `order-service` being accepted by `admin-service` indicates lax audience validation. Similarly, a token that only needs inventory read access yet contains admin scopes can be abused if a service is compromised.

**Mitigation:** verify signature, issuer, audience, expiration, algorithm, and required claims; reject expired or wrong-audience tokens; issue minimal scopes per service and action; follow a formal signing-key rotation process; never decode a JWT and trust its claims without verifying the signature. User tokens and workload tokens need clear purposes, audiences, and policies.

### 3.7. Resource Exhaustion via Chained Calls

One request to the API Gateway can fan out into many calls across services and providers. If each layer retries on its own, slowness at a third party can multiply request counts many times over, saturating connection pools, threads, queues, or partner quotas. Attackers can deliberately trigger this expensive path.

**Mitigation:** set timeouts and an overall deadline across the entire flow; cap concurrency, fan-out, payload sizes, and page counts; enforce quotas per user, tenant, and workload; use bounded retries with exponential backoff and jitter; retry only safe or idempotent operations; apply circuit breakers and bulkheads; fail gracefully when external dependencies are unavailable.

## 4. Service-to-Service Protection Design Principles

### 4.1. Authenticate Workload Identity at the Receiver

Each workload should have its own identity, provisioned via a workload identity platform, short-lived certificates, or service tokens. mTLS enables mutual certificate verification and channel encryption. When using OAuth 2.0 client credentials or token exchange, tokens must carry the proper issuer, audience, lifetime, and scope.

The receiving service should verify at a minimum:

- Is the caller's identity permitted to invoke this service?
- Is the token or certificate valid, unexpired, and issued by a trusted issuer?
- Does the audience match this receiving service?
- Do the scopes or permissions cover the current endpoint and action?
- Has the credential been revoked or is it violating current policy?

Do not use a single static API key across all services. Do not treat successful mTLS as proof that the caller may read every resource. Transport/peer authentication and business authorization are two separate steps.

### 4.2. Authorize per Endpoint and per Object

The receiving service must enforce the final decision for the data it owns. For example, Order Service must check the `order:read` permission and the principal's relationship to the requested order. The API Gateway can filter requests early, but should not be the sole layer deciding object access.

An access decision typically combines:

| Component | Verification Question |
|---|---|
| Workload principal | Is the calling service allowed to use this endpoint? |
| User/delegated principal | Is the initiating user permitted to perform the action? |
| Tenant | Does the object belong to the authenticated tenant? |
| Resource | Does the user have ownership, role, or sharing rights to the object? |
| Action | Is read, update, delete, pay, or admin permitted? |
| Context | Do business state, time, and additional conditions allow the action? |

Pseudocode example for reading an order:

```text
function getOrder(request, orderId):
    workload = authenticateWorkload(request)
    require(workload.canCall("orders.read"))

    user = validateDelegatedUserContext(request)
    order = orderRepository.find(orderId)
    require(order exists)
    require(user.tenantId == order.tenantId)
    require(policy.allows(user, "order:read", order))

    return minimizeResponseFields(order, user)
```

This pseudocode illustrates check ordering, not a complete authentication library. In real implementations, handle missing principals, malformed tokens, non-existent objects, and policy errors consistently; deny by default whenever a safe decision cannot be made.

### 4.3. Controlled User Context Propagation

When one service calls another on a user's behalf, choose an explicit model:

- **Delegation/token exchange:** the service receives a token scoped to the target service's audience and scopes, preserving traceability to the original user.
- **Signed context:** use only when services share conventions for verifying signatures, issuers, lifetimes, and trusted authorities.
- **System principal:** use for genuinely system-owned background tasks, with separate credentials and narrow scopes.

Do not forward the user's access token to every service by default. That exposes the token to components that do not need it and broadens the audience unexpectedly. Nor should you treat client-sent headers as delegation proof. Strip or overwrite untrusted identity headers at the public boundary before constructing internal context.

### 4.4. Restrict Service Connectivity and Privileges

Enforce caller-callee allowlists, network policies, and egress controls to limit paths. A service should reach only the endpoints, ports, and hosts required for its role. Separate accounts, secrets, and permissions by environment; avoid sharing identities across production, staging, and development. Protect service discovery with authentication and proper read permissions, and control and audit routing configuration changes.

Network segmentation is a blast-radius reduction layer. Every API still needs independent authentication and authorization because a legitimate workload can be compromised.

## 5. Protecting Third-Party Integrations and Webhooks

### 5.1. Controlling Outbound Data

Before sending data to a provider, define the business purpose, mandatory fields, retention period, and sharing conditions. Send only minimal data; strip unnecessary tokens, secrets, identifiers, or sensitive fields. Encrypt in transit, verify TLS certificates, and manage credentials per integration.

For outbound HTTP, use a dedicated adapter per provider. The adapter enforces a fixed base URL, authentication, timeouts, response limits, schema validation, and error mapping. Never concatenate URLs from untrusted data and send them with backend network privileges. If business logic requires user-supplied URLs, follow the SSRF prevention workflow in Section 3.3.

### 5.2. Verifying Webhooks Safely

A webhook flow should execute in this order:

1. Limit request size and accept only the required HTTP method and content type.
2. Read the raw body exactly once in a way compatible with the provider's signature specification.
3. Verify the signature and timestamp before trusting any business field.
4. Check that the event ID has not been processed; record idempotency to prevent duplicates.
5. Verify transaction or resource status with the provider's API when business logic requires independent proof.
6. Enqueue the valid event or process it inside an appropriate transaction; update state cleanly.
7. Log event IDs and processing outcomes, never secrets or full sensitive payloads.

A valid signature proves the request was created with a key the system trusts, but does not by itself prove the business state is still valid at processing time. Therefore, for payments, refunds, or privilege grants, verify transaction state and consistency before finalizing.

### 5.3. Credential Lifecycle Management

Every integration needs an owner, purpose, permission list, secret storage location, expiration, rotation schedule, and revocation procedure. Provision separate credentials per environment and per application. Restrict which humans and services can read secrets. During rotation, support a controlled overlap period if the provider allows it, then revoke the old key and verify the new key works.

## 6. Reliability and Fault-Tolerance Controls

Both internal services and providers can fail, slow down, or return malformed data. These measures bound the impact:

| Control | Purpose | Key Considerations |
|---|---|---|
| Timeout/deadline | Prevent requests from hanging indefinitely | Propagate overall deadlines downstream; do not let each layer set a timeout longer than the whole flow |
| Quota/rate limit | Limit rate per principal, tenant, and integration | Protect both public APIs and internal endpoints subject to chained calls |
| Bounded retry | Recover from transient errors | Use backoff and jitter; avoid retrying non-idempotent operations |
| Idempotency | Prevent duplicate side effects on resends | Store key with result or status within the right business scope |
| Circuit breaker | Temporarily pause calls to a failing dependency | Define clear fallback behavior and recovery probe timing |
| Bulkhead/concurrency limit | Prevent one dependency from exhausting all resources | Isolate pools or cap concurrency per integration |
| Payload and response limits | Block oversized or malformed data | Check sizes before deep parsing; cap record counts and nesting depth |
| Schema validation | Detect contract violations | Validate types, ranges, and business invariants, not just valid JSON |

Never automatically fall back to broader permissions or skip authorization checks when a dependent service fails. If identity or permissions cannot be verified, the request must fail closed.

## 7. Security Testing for Inter-Service Flows

Testing must cover both normal call paths and scenarios where a component is compromised. Use the following as a baseline for integration, contract, and security tests:

| Test Group | Scenario to Verify | Expected Result |
|---|---|---|
| Workload identity | Unlisted service calls an internal endpoint | Rejected with logs identifying the caller |
| Token validation | Expired token, wrong issuer, wrong audience, bad signature, or missing scope | Rejected at the receiving service |
| Delegation | Tenant A user requests Tenant B data via an intermediary backend | Tenant B data is not returned |
| Object authorization | Swap `orderId`, `accountId`, or resource ID to another object | Permissions checked on target object; does not rely merely on being logged in |
| SSRF | URL pointing to loopback, private, link-local, internal IPv6, redirects, or DNS rebinding | Request blocked per policy; restricted resources unreachable |
| Webhook | Bad signature, stale timestamp, duplicate event ID, tampered payload | No business side effects; valid events handled idempotently |
| Credential | Revoked key or missing permissions at provider | Integration fails cleanly; no secret leaked in logs |
| Resilience | Slow third party, timeouts, oversized responses, or continuous errors | Timeouts, quotas, circuit breakers, and resource limits engage properly |
| Message processing | Forged message, invalid schema, replay, or concurrent processing | Source, schema, and idempotency verified; no duplicate effects |
| Logging | Request containing tokens, API keys, or sensitive data | Logs mask or omit sensitive values |

Include negative tests for every trust boundary. A test proving only that valid requests succeed is insufficient to demonstrate an API is secure.

## 8. Monitoring and Responding to Intrusion Indicators

Inter-service logs and traces should answer which caller invoked which callee, using which workload identity, on behalf of which user or tenant, to which endpoint, with what outcome, and how long it took. Propagate a correlation ID or trace ID across the request to link events; never use this ID in place of authentication.

Signals to monitor include:

- A service calling a sensitive service or endpoint for the first time.
- Spikes in rejected requests, wrong-audience tokens, or invalid scopes.
- A workload accessing tenants, data types, or time windows outside its normal baseline.
- Outbound connections to hosts, ports, or network ranges outside policy.
- Rising third-party authentication errors, repeated webhooks, duplicate event IDs, or invalid signatures.
- Abnormal spikes in retries, timeouts, queue lag, concurrency, or quota usage.
- Credentials used from unexpected environments or locations.

Logs must carry enough context for investigation while redacting access tokens, API keys, secrets, payment data, and personal information. Restrict log read access and set retention windows per data policy.

When a service or credential is suspected compromised, the response workflow should identify affected workloads and credentials, restrict or isolate call paths, revoke/rotate credentials, audit which services and data may have been accessed, inspect replayed messages or webhooks, and then restore permissions under a minimal allowlist. Record a timeline and update the threat model after the incident.

## 9. Design Example: Order Service Calling Payment Provider

Suppose a user creates an order. Order Service must ask Payment Adapter to create a transaction, then receive a webhook reporting the outcome.

```mermaid
sequenceDiagram
    participant U as User
    participant O as Order Service
    participant A as Payment Adapter
    participant P as Payment Provider
    participant W as Webhook Endpoint

    U->>O: Create order
    O->>O: Authenticate user, tenant, and order creation permission
    O->>A: Request payment creation with order context
    A->>A: Authenticate workload and check scope
    A->>P: Call API with dedicated credential
    P-->>A: Payment reference
    A-->>O: Return validated reference
    P->>W: Webhook with signature and event ID
    W->>W: Verify signature, timestamp, idempotency
    W->>P: Verify status when needed
    W->>O: Send verified event
    O->>O: Check order, amount, currency, and state
```

Key control points:

1. Order Service authenticates the user, tenant, and order-creation permission before initiating a transaction.
2. Payment Adapter has its own workload identity and is allowed to call only the necessary operations of Order Service; provider credentials are accessible only to the adapter.
3. The adapter pins the provider's endpoint and enforces response schema validation, timeouts, and payload size limits.
4. Webhooks are verified independently. Do not update the order merely because the payload says `status=success`.
5. When updating state, Order Service verifies that the payment reference matches the right order, amount, currency, and current state; duplicate events cause no second effect.
6. Logs use event IDs and correlation IDs for traceability while masking credentials and payment data.

This example illustrates that secure integrations require coordinating workload authentication, business authorization, data verification, replay protection, and resource controls. Encrypting the connection to the provider alone is not enough.

## 10. Review Checklist

- [ ] Call flows across public APIs, internal services, message brokers, webhooks, and third parties are mapped.
- [ ] Every workload has a distinct identity; credentials have lifetimes, scopes, and revocation procedures.
- [ ] Receiving services verify issuer, audience, expiration, and scope of tokens or workload identities.
- [ ] Permissions are checked per endpoint and on each object, tenant, and business action.
- [ ] User context is delegated safely; client-sent headers are never trusted.
- [ ] Network policies and egress policies open only required connections.
- [ ] Outbound URLs and destinations cannot be controlled by untrusted data without full SSRF checks.
- [ ] Webhooks verify signatures, timestamps, and idempotency; sensitive flows verify transaction state.
- [ ] Secrets are securely stored, access-restricted, rotated, and redacted from logs.
- [ ] Timeouts, quotas, retries, circuit breakers, concurrency, and payload sizes are bounded.
- [ ] Negative tests exist for bad tokens, cross-tenant access, SSRF, forged webhooks, and retry storms.
- [ ] Logs and alerts can trace caller-callee interactions without exposing sensitive data.

## Conclusion

Internal services and third parties are part of the API attack surface because they exchange identities, permissions, and data across multiple trust boundaries. Secure design requires authenticating every workload, enforcing authorization at the service owning the data, propagating user context safely, restricting connectivity, verifying webhooks and credentials, and bounding resources across the entire flow. When one service or provider is compromised, these control layers help prevent the incident from spreading to other data and business operations.
