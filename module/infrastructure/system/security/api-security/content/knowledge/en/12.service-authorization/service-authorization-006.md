# End-User-to-Resource Authorization Still Must Be Checked

In microservices systems, a service may successfully authenticate the calling service using OAuth 2.0 Client Credentials, mTLS, or workload identity. That proves the request arrived from a trusted service. It does not prove that the end user who initiated the request is permitted to access the requested resource.

For example, customer A logs into the application and requests to view order `ORD-200`. The API Gateway calls `order-service` using the `gateway-service` identity. That service in turn calls `document-service` using the `order-service` identity to retrieve the invoice. All service-to-service connections are valid, yet if `document-service` checks only whether `order-service` has general permission to read documents without checking whether invoice `ORD-200` belongs to customer A's scope, another customer's data can still be exposed.

This is why **end-user-to-resource authorization must still be checked** at the service that owns or protects the resource. Service identity and end-user permissions are two separate layers. A service may be authorized to call an API, while the specific request must still be evaluated against the user, action, object, and business context.

After this lesson, readers will be able to:

- Distinguish service-to-service authentication from end-user authorization on resources.
- Identify confused deputy risks when an over-privileged service acts on behalf of a user.
- Propagate user context and delegation permissions reliably across multiple services.
- Choose token relay, token exchange, or service identity appropriately for a call flow.
- Enforce authorization at the data-owning service, even when requests come from internal services.
- Design tests for cases where the calling service is allowed but the end user is not permitted to access the object.

## 1. Two Different Security Questions in a Single Request

When a service receives a request from another service, it must answer at least two questions:

1. **Who is connecting to me?** This is caller service/workload authentication. For example, is `api-gateway` truly the workload issued that identity?
2. **Is the end user or ultimate subject permitted to perform this action on this resource?** This is end-user-to-resource authorization. For example, is customer A allowed to read order `ORD-200`?

The two questions can be represented as follows:

| Layer | Verified Principal | What Is Proven | What Is Not Proven |
|---|---|---|---|
| Service authentication | `api-gateway` or `order-service` | Caller is a trusted workload | End user has permission on every object |
| Service authorization | Service principal | Which API/capability the service may invoke | Which resources a user may access |
| End-user authentication | User A | User identity has been verified | User A is allowed to perform every operation |
| End-user-to-resource authorization | User A + action + object | User A is permitted to perform a specific action on a specific object | Other permissions or other objects |

For example, `document-service` may allow `order-service` to call the document download endpoint. That service permission is a prerequisite for internal communication. When a request asks for `invoiceId=INV-200`, the service must still verify that the end user has permission to view that invoice, or that an explicit authorization policy allows the service to act on the user's behalf.

**Never infer user permissions from the fact that the calling service was authenticated.** Internal traffic, private networks, mTLS, or an API Gateway do not eliminate the need to verify permissions on every resource.

## 2. Microservices Flow Example and Common Oversight

Consider a retail application with the following flow:

```mermaid
flowchart LR
    U[Customer A] --> G[API Gateway]
    G --> O[Order Service]
    O --> D[Document Service]
    D --> S[(Document Storage)]
```

Customer A sends a request to view an order's invoice. The gateway authenticates the user and calls `order-service`; `order-service` authenticates the gateway and calls `document-service`; the document service reads the file from storage.

A flawed implementation can unfold like this:

1. The gateway authenticates user A.
2. The gateway calls order service using the gateway's service token.
3. Order service calls document service using a service token permitted to read all invoices.
4. Document service receives `invoiceId` and checks only the service token.
5. If a caller changes the invoice ID to user B's invoice, document service still returns the file.

In this chain, every service authenticated its caller properly. The flaw is that service permissions were substituted for end-user permissions. `document-service` became a **confused deputy**: it holds broad authority and is steered into exercising that authority for a request the end user was not authorized to make.

### 2.1. Confused Deputy in Internal Services

Confused deputy happens when a highly privileged component performs an action using its own authority without verifying that the requester holds corresponding permission. An internal service may hold permission to read all documents to fulfill system tasks. If an endpoint accepts an arbitrary object ID and trusts that the calling service is authorized, an attacker can abuse that service as an intermediary to access data.

Risk indicators:

- A service uses one broadly privileged service account for all requests from all end users.
- Downstream receives only `userId` or `tenantId` in headers set by upstream without verifying provenance.
- A service checks `scope=document:read` without checking permissions on the specific document.
- The gateway checked permissions on the initial endpoint, but downstream allows accessing another object via a different ID.
- Workers or internal APIs are trusted solely because they sit in a private network.

## 3. Distinguishing Identity Types Across the Call Chain

A multi-hop request can involve multiple identities simultaneously. The design should keep these roles distinct:

- **End user / subject:** the end user whom the action serves or affects, e.g., `user-A`.
- **Actor / calling service:** the workload directly sending the request, e.g., `order-service`.
- **Client application:** the application or gateway initiating the OAuth flow, e.g., `web-bff`.
- **Resource server / audience:** the service receiving the token and deciding whether to accept it for its API, e.g., `document-service`.
- **Resource:** the specific object, e.g., invoice `INV-200` belonging to tenant `T-1`.

In a delegated flow, document service may need to know both user A and that order service is acting on behalf of user A. Retaining only the user ID loses actor information; retaining only the service ID loses the ultimate subject. Both pieces of information may be required for authorization and auditing.

An authorization decision can be expressed as:

```text
subject = user-A
actor   = order-service
action  = invoice:read
resource = invoice INV-200
context = tenant T-1, request-id R-123

ALLOW when:
  actor is permitted to call document-service for this delegated action
  AND subject has invoice:read permission
  AND invoice INV-200 belongs to the subject's accessible scope
  AND current business conditions are valid
```

Policies can allow a service to act on behalf of a user, but must constrain the service, action, audience, and data scope. Do not turn a service account into a universal stand-in for all users.

## 4. Reliably Propagating User Context Across Services

Downstream services need trustworthy proof of the ultimate subject and delegated scope. Several common implementation patterns exist; the choice depends on architecture, IdP, and permission model.

### 4.1. Token Relay — Forwarding the User's Access Token

The gateway or BFF forwards the user's access token downstream. Downstream independently verifies signature, issuer, audience, expiration, and required scopes/claims, then enforces object policies.

The advantage is that downstream can evaluate permissions by user without trusting a self-declared user ID header. However:

- The token must carry an audience matching the receiving resource server. A token meant only for the gateway cannot implicitly be used at document service.
- Scopes must be narrow enough for the target API and action.
- Do not forward tokens to services outside the trust flow or that do not need that data.
- Do not write tokens into logs, URLs, or unprotected messages.
- Downstream must still check permissions on the object; a valid token does not grant access to every ID.

Do not use an ID token intended for client login as an access token to call APIs. Resource servers require an access token issued for the appropriate audience.

### 4.2. Token Exchange / Delegated Tokens

When the initial access token lacks the audience or scopes needed downstream, an authorized component can ask the authorization server to issue a new token for that resource server. The new token represents the ultimate subject and delegated permission scope, and may record the actor/caller per the system's model.

With OAuth 2.0 Token Exchange (RFC 8693), a service can exchange an incoming token for one carrying downstream audience/scopes. Configure the authorization server to constrain which clients may perform exchanges, subject tokens, actor tokens, target resources/audiences, and granted scopes. Not every OAuth system supports token exchange; never fabricate tokens by copying claims or re-signing user tokens inside a service.

Conceptual flow intent:

```text
Initial access token:
  subject = user-A
  audience = order-api
  scope = order:read

Order service exchanges token:
  requested audience = document-api
  requested scope = invoice:read

Issued delegated token:
  subject = user-A
  actor/client = order-service (per system token profile)
  audience = document-api
  scope = invoice:read
```

This example illustrates logical intent only; claim names and actor representation depend on the token profile and authorization server. Document service must verify the token and still validate the specific invoice.

### 4.3. Service Token Combined with Verified User Context

Some architectures use a service access token to authenticate the workload while passing user context separately. This is safe only when user context provenance is verified cryptographically or via a strict trust boundary.

For instance, a gateway can create a signed assertion containing subject, tenant, audience, short expiry, and request ID; downstream verifies the signature with a trusted key and binds the assertion to the calling service. Simply sending `X-User-Id: user-A`, `X-Tenant-Id: T-1` over HTTP without ensuring headers came from a trusted gateway allows any caller to spoof them.

If using internal headers:

- The gateway must strip same-named headers sent by external clients before generating trusted headers.
- Accept headers only over authenticated connections and service identities.
- Bind assertions to audience, expiration, request, or nonce as appropriate to reduce replay.
- Ensure all downstream access paths pass through the trusted context-creation layer.
- Never treat user ID as proof of permission; the service must still perform policy checks.

Token delegation is usually easier to standardize when multiple services and teams are involved. Header context can work inside a narrow boundary, but requires an explicit contract and strict verification.

### 4.4. When to Use Client Credentials?

OAuth 2.0 Client Credentials is appropriate when a service performs work using its own workload privileges without a specific end user to delegate for. Examples include scheduled system aggregation jobs or service health checks.

When a user initiates an action on their own data, pure client credentials does not carry user permissions. In those cases, use delegated tokens or a verified user context mechanism with equivalent policy enforcement. Never obtain a broadly scoped service token and pass `userId` in the request body to simulate user permissions.

## 5. Enforcing Authorization at the Resource-Owning Service

The data-owning service or final resource server responsible for data access must enforce the appropriate policies. A gateway may validate tokens, routes, and coarse functional permissions, but should not be the sole decider of whether a user is authorized for every downstream object.

A typical processing order:

1. Verify the calling service/workload via mTLS, access token, or workload identity mechanism.
2. Verify user context/delegated token: issuer, signature, audience, expiration, and required claims.
3. Extract subject, actor, tenant, and action from the verified data.
4. Verify that the service actor is allowed to make this type of delegated call.
5. Query the object within the accessible tenant/owner/relationship scope.
6. Check end-user permissions on the object and action, along with business state.
7. Return only permitted properties; audit with the appropriate subject and actor.

Illustrative Spring Boot example:

```java
@GetMapping("/invoices/{id}")
@PreAuthorize("hasAuthority('invoice:read')")
public InvoiceResponse getInvoice(
        @PathVariable UUID id,
        @AuthenticationPrincipal DelegatedUserPrincipal principal) {

    Invoice invoice = invoiceRepository
            .findByIdAndTenantId(id, principal.tenantId())
            .orElseThrow(InvoiceNotFoundException::new);

    authorizationService.requireCanReadInvoice(
            principal.subject(),
            principal.actor(),
            invoice);

    return invoiceMapper.toResponse(invoice);
}
```

`DelegatedUserPrincipal` is an illustrative principal type constructed after tokens/assertions are verified. `subject()` represents the end user; `actor()` records the calling service. `@PreAuthorize` enforces functional permission; `requireCanReadInvoice` checks permission on the specific invoice and current relationship. If the system uses a separate service token alongside a signed user assertion, the principal must be built from both verified proofs.

Never check only `principal.actor() == "order-service"` and return every invoice. The fact that a service is allowed to call the API does not mean every subject or object is valid.

## 6. Preventing Confused Deputy and Overly Broad Service Privileges

A service may require broad technical capabilities to serve many users, yet those privileges must be bounded per request context. Key safeguards:

- Grant minimal service scopes per API and action; avoid `admin:*` or read-all permissions unless necessary.
- Separate internal operational endpoints from user-facing endpoints; enforce distinct policies and workload identities.
- Verify that the service actor is permitted to represent this subject/action.
- Constrain delegated tokens by audience, scope, lifetime, and resource where supported.
- Never accept arbitrary `userId`, `tenantId`, `ownerId`, or roles from external bodies/headers.
- Never let downstream infer user permissions from service names, network zones, or service accounts.
- Maintain an audit trail identifying both who requested and which service executed.

For example, `report-service` may be permitted to generate reports for a user, but must not arbitrarily export all tenants. Requests must contain a verified subject; queries must restrict data to the subject's permissions; export may be a separate action from dashboard viewing.

## 7. Multi-Hop Calls and Delegation Chains

A request may traverse `web-bff → order-service → document-service → storage-adapter`. Decide explicitly which services hold user tokens, which services are allowed to exchange tokens, and which services only receive system tasks.

Design principles:

1. Preserve the ultimate subject throughout the delegated flow; do not replace user A with a service account at a later hop if the action is still performed on A's behalf.
2. Each downstream service receives a token with an audience tailored to itself, rather than one broad-audience token across all services.
3. Actor/caller must be recorded so auditing and policies can restrict which services may act.
4. Never widen scopes when exchanging tokens; downstream receives only the minimum required permissions.
5. If a hop transitions into independent system work, clearly mark the boundary from delegated action to system action and record the origin.
6. When user context or the delegation chain cannot be proven, deny sensitive access per deny by default.

Not every hop needs to carry full personal user details. Propagate only the claims needed for authorization decisions and auditing; avoid spreading unnecessary sensitive data.

## 8. Asynchronous Tasks and Message Queues

A request may emit a message for deferred processing. In that case, the original HTTP request ends before a worker accesses resources. If the message stores only a service account or `orderId`, the worker may execute with overly broad privileges and lose requester context.

Messages must carry sufficient verifiable provenance:

- Initiating actor/user and associated tenant.
- Message-producing service and correlation/request identifier.
- Requested action, object, or object scope.
- Verifiable delegation proof or reference to an authorization context.
- Creation time, expiration, and policy for handling permission changes.

Do not put raw bearer tokens into queues by default. Tokens can expire before the worker runs, linger in brokers, or appear in admin tooling. Use time-bounded signed messages/assertions, execution-time token exchange, or a protected reference to an authorization grant.

Before a worker performs a sensitive operation, verify message provenance and re-check mutable authorization conditions such as owner, membership, assignment, resource state, or whether the user was locked. If business rules lock permissions at submission time, store decision evidence, policy version, and approved scope; never assume old permissions stay valid indefinitely.

For purely system tasks such as purging expired data, use a dedicated system principal and policy. Do not assign an arbitrary user or generic service account to make the operation look like a delegated request.

## 9. Caching and Returned Data in Delegated Flows

Responses that depend on user/tenant must be scoped properly when cached. Cache keys containing only URLs or object IDs can cause user A to receive responses generated for user B. Caches must vary by subject, tenant, scope, or policy context whenever those factors change the output; for sensitive data, choose `private, no-store`.

If caching authorization decisions, define lifetime, invalidation, and behavior when roles, assignments, memberships, or ownership change. Never reuse stale allow decisions indefinitely. A safer option is caching underlying data while re-evaluating permissions before returning responses.

Downstream must also filter properties based on the subject's permissions. For example, order service may be allowed to read full invoices for calculation, while responses returned to the user include only fields the user is permitted to view. A service's permission to read data for internal processing does not automatically allow exposing all that data externally.

## 10. Auditing and Monitoring End-User-to-Resource Authorization

Audit logs must preserve both identity dimensions:

| Field | Example | Purpose |
|---|---|---|
| `subject_id` | `user-A` | Who is the represented end user |
| `actor_service` | `order-service` | Which service directly sent the request |
| `client_id` | `web-bff` | Application/client initiating the flow |
| `action` | `invoice:read` | Requested action |
| `resource_type`, `resource_id` | `invoice`, `INV-200` | Accessed object |
| `tenant_id` | `T-1` | Verified tenant scope |
| `decision` | `ALLOW` or `DENY` | Policy outcome |
| `request_id` | `R-123` | Links hops within the same request |

Do not log access tokens, refresh tokens, secrets, or full sensitive payloads. Logs across services should share correlation IDs to reconstruct call chains, while ensuring log data is protected with appropriate read access controls.

Monitor signals such as a service account accessing an unusual number of tenants, an authorized calling service experiencing frequent end-user denials, spikes in token exchanges, wrong audiences/scopes, or an actor querying many unrelated object IDs. Analyze both subject and actor to detect confused deputy patterns and service privilege abuse.

## 11. Testing Service Authorization and End-User Authorization

Tests must separate both permission layers to avoid false confidence. A valid calling service and a user authorized on an object are independent requirements.

| Service Caller | End User | Object | Expected Result |
|---|---|---|---|
| Invalid | Authorized user | User's object | Denied at service authentication/authorization layer |
| Valid | Unauthenticated user or invalid delegated context | Any object | Denied |
| Valid | Valid, authorized user | Object within user scope | Allowed |
| Valid | Valid, unauthorized user | Another user's object | Denied even if service caller has API read permission |
| Valid | User has functional scope without object permission | Object outside tenant/assignment | Denied |
| Valid | User has read permission | Calls approve/refund action | Denied for missing action permission |
| Valid | User context spoofed via header | Any object | Denied; external headers are untrusted |
| Valid | Wrong-audience/issuer/expired token | Any object | Denied |
| Valid | User membership revoked before worker runs | Object scope changed | Handled per execution-time policy; never auto-allowed |
| Valid | User authorized in tenant A | Object in tenant B | Denied, no data leakage |

Specific test cases should include:

- Calling downstream directly with an invalid service identity.
- Calling downstream with a valid service identity but missing or invalid user context.
- Sending user A with user B's object through the same service account; verify denial.
- Tampering with `userId`, `tenantId`, and `ownerId` in request bodies and client-controlled headers.
- Using validly signed tokens with wrong audience or scope.
- Verifying token exchange cannot request scopes broader than granted permissions.
- Verifying actor services cannot perform delegated actions outside the allowlist.
- Verifying every hop preserves subject, actor, and request ID.
- Testing batch operations, file downloads, exports, GraphQL, and async workers.
- Verifying responses, caches, and audits do not leak data across users/tenants.

In integration tests, use dedicated service credentials and user fixtures. The most critical test is: **valid calling service but unauthorized end user for the object** must be denied, and neither the database nor the response may exhibit unauthorized side effects.

## 12. Status Codes and Error Handling

Depending on architecture, distinguish errors as follows:

- `401 Unauthorized`: missing, invalid, expired, or unverifiable service/user token.
- `403 Forbidden`: service or end user is authenticated but lacks permission to perform the action.
- `404 Not Found`: used when policy requires hiding the existence of objects outside the caller's scope.
- `409 Conflict`: operation is incompatible with the resource's current state.
- `429 Too Many Requests`: caller or subject exceeded quota/rate limit.
- `5xx`: internal error or authentication/authorization dependency unavailable; never auto-allow access when policy services fail.

If the authorization service or token exchange endpoint is temporarily unavailable, sensitive operations should fail closed. Never fall back to trusting `X-User-Id` or skipping object checks. Error messages returned to clients should be informative enough without disclosing tokens, internal claims, or sensitive policy details.

## 13. Pre-Release Design Checklist

- [ ] End user/subject and service actor are clearly defined in every call flow.
- [ ] Service authentication is performed independently of end-user authorization.
- [ ] Tokens/assertions are verified for signature, issuer, audience, expiration, and appropriate scope.
- [ ] ID tokens are never used instead of access tokens to call APIs.
- [ ] Arbitrary user IDs/tenant IDs in client bodies or headers are never trusted.
- [ ] Token relay or token exchange enforces minimal audience and scope per downstream service.
- [ ] Service actors are permitted to perform only explicitly defined delegated actions.
- [ ] Resource-owning services verify permissions on object, tenant, relationship, and properties.
- [ ] User permissions are never inferred from mTLS, private networks, or service accounts.
- [ ] Multi-hop chains preserve subject, actor, request ID, and appropriate provenance.
- [ ] Async workers verify message origin and handle permission changes per policy.
- [ ] Caches never share responses between users/tenants with differing permission scopes.
- [ ] Audit logs record both subject and actor without storing tokens/secrets.
- [ ] Tests cover valid service + unauthorized user on object and context-spoofing scenarios.
- [ ] When delegation or policy cannot be verified, the system denies sensitive operations.

## Conclusion

Service-to-service authentication proves which workload is connecting; it does not prove which resources the end user is permitted to access. When a service acts on behalf of a user, the system must preserve trustworthy subject and actor identities, constrain delegation by audience/scope/action, and verify per-object permissions at the resource-owning service. Enforcing both layers separately prevents confused deputy attacks, cross-user data access, and abuse of over-privileged service accounts through internal APIs.
