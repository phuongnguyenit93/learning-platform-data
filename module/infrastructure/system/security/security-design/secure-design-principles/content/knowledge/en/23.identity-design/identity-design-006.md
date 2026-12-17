# Identity Propagation Across Services

In a multi-service system, authenticating at the API Gateway only answers **who sent the request into the system**. When the request travels onward from service A to service B, the system must still prove **which service is calling**, **on whose behalf it is acting**, **what it is authorized to do**, and **whether that evidence is intended for service B**. Identity propagation design solves these questions at each trust boundary.

This is a core part of **Identity design** in secure engineering: applying least privilege, deny by default, defense in depth, and explicit trust boundaries. A token or header forwarded for convenience without proper verification can turn an intermediate service into a privilege escalation pivot.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **user identity**, **workload/service identity**, and **trace context** within a cross-service request.
- Select appropriate authentication-evidence propagation approaches: audience-bound access tokens, OAuth 2.0 Token Exchange, machine identities via mTLS or client credentials; and recognize each approach's limits.
- Design authentication and authorization checks at every service, including verifying which tenant or user owns the target resource.
- Spot common flaws such as trusting client-declared headers, forwarding ID tokens, accepting wrong-`audience` tokens, and granting user permissions solely because the calling service authenticated.
- Handle asynchronous flows, authentication failures, and logging without leaking tokens or sensitive data.

## 1. One Request Carries Multiple Identity Layers

Suppose user **Lan** of tenant `acme` places an order through a web application:

1. The application sends a request to the API Gateway/BFF.
2. `orders-api` receives the create-order request.
3. `orders-api` calls `inventory-api` to check stock.
4. `inventory-api` must verify whether this request is truly permitted to view inventory for tenant `acme`.

Step 3 involves at least three independent kinds of information:

| Kind | Example | Question Answered | Trusted Source |
|---|---|---|---|
| User identity (*subject*) | `user:lan-42`, tenant `acme` | On whose behalf is this action taken? | Access token/session verified by IdP or Authorization Server |
| Service identity (*actor/workload*) | `orders-api` | Which service is calling `inventory-api`? | Verified mTLS, workload identity, or client authentication |
| Operational context | `traceparent`, `request_id` | Which steps belong to the same execution flow? | Tracing system; **never** a substitute for authentication proof |

**Identity does not automatically equal permission.** Even though Lan logged in and `orders-api` is a legitimate service, `inventory-api` must still verify `inventory.read` permission and access to records belonging to tenant `acme`. Saying "service A is trusted" does not mean service A may do anything on behalf of any user.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant G as Gateway / BFF
    participant A as orders-api
    participant AS as Authorization Server
    participant B as inventory-api
    U->>G: Sign in, request order creation
    G->>G: Validate session or access token
    G->>A: Access token targeted at orders-api
    A->>A: Validate token, scope, tenant, and business logic
    A->>AS: Exchange token for inventory-api; authenticate actor
    AS->>AS: Verify delegation authority and policy
    AS-->>A: Short-lived access token, aud=inventory-api
    A->>B: Bearer token for B over TLS
    B->>B: Verify issuer, audience, expiry, scope, tenant
    B-->>A: Authorized data
    A-->>G: Order creation result
    G-->>U: Response
```

This diagram illustrates an architecture using **token exchange**. The key point is that each service receives evidence tailored to itself and remains responsible for verifying it. Token issuance steps depend on which grant types the Authorization Server supports.

## 2. Trust Boundaries: What Information Crosses Over?

A trust boundary exists when data crosses from the browser into the Gateway, from the Gateway to `orders-api`, or from `orders-api` to `inventory-api`. Internal network ports, service meshes, or familiar headers **do not make data trustworthy on their own**.

Principles to uphold:

1. **Authenticate at the receiver:** Each API validates authentication evidence against its own issuer and exact `audience`. A gateway may validate ingress, yet never replaces verification at the target service.
2. **Bind identity to the recipient:** A token issued for `orders-api` is not automatically valid at `inventory-api`. This limits how widely a leaked token can be misused.
3. **Authorize at the resource:** Depending on policy, `scope` or `role` is a necessary condition, never enough to skip ownership, tenant, order-state, or data-relationship checks.
4. **Least privilege:** A task receives only the required permissions, lifetime, and scope. Target services do not mint new privileges solely on an intermediary service's word.
5. **Fail securely:** Missing tokens, bad signatures, wrong audiences, or indeterminate permissions → deny; never degrade into "trusting headers" to proceed.

### Do Not Use Self-Declared Headers as Identity

A spoofed request can send:

```http
GET /inventory/items/sku-12 HTTP/1.1
Host: inventory.internal
X-User-Id: admin
X-Tenant-Id: other-tenant
X-User-Roles: inventory-admin
```

If `inventory-api` simply trusts `X-User-Id`, `X-Tenant-Id`, or `X-User-Roles`, callers can elevate their own privileges. Having the Gateway strip and re-inject headers in some systems is safe only when **every ingress path** is controlled, requests are authenticated, the Gateway → service link is identity-bound, and the service cannot be reached via bypass routes. That model depends tightly on infrastructure enforcement and easily breaks when new endpoints open.

Prefer evidence verifiable directly at the receiving service, such as an audience-bound access token paired with workload authentication via mTLS. If an architecture must rely on proxy-injected headers, restrict acceptance strictly to an authenticated proxy, strip external client headers, and lock down all routes; **headers are never independent proof**.

## 3. Common Identity Propagation Approaches

| Approach | Best Suited When | Controls Required |
|---|---|---|
| Forward original access token | Token is validly issued for the receiving API itself or explicitly scoped for multiple resources | Check `audience` at every API; overly broad tokens magnify leak damage |
| **OAuth 2.0 Token Exchange** (RFC 8693) | Service A must call B on a user's behalf while scoping the token strictly for B | Authorization Server authenticates actor, permits delegation, and mints a fresh token with right `audience`/scope |
| **Client credentials / workload identity** | Service-to-service work with no end user, e.g., scheduled sync | Restrict workload rights; never fabricate a user to legitimize calls |
| **mTLS / SPIFFE-based workload identity** | Need to authenticate workload identity on connections or via service mesh | Verify peers, workload identities, and per-service policies; mTLS never proves end-user rights |
| Proxy-provided trusted context headers | Infrastructure enforces very strict proxy boundaries | Block bypass paths, strip external headers, authenticate proxy; never trust headers without provenance guarantees |

### 3.1. Access Tokens, ID Tokens, and Refresh Tokens Differ

- **Access tokens** are for calling designated APIs. APIs check constraints such as `issuer`, `audience`, expiry, and granted permissions. They may be self-contained JWTs or opaque tokens requiring introspection.
- **ID tokens** in OpenID Connect primarily provide login authentication info **to the client**. Their `aud` targets the client, so they must never be used in place of access tokens to call microservices.
- **Refresh tokens** let authorized clients obtain new access tokens. Never pass refresh tokens down microservice chains or write them into logs, message queues, or URLs.

Never trust a JWT merely because it decodes into valid JSON. Before reading any claim, the service must verify the signature using trusted keys and full acceptance policy; "decode" is not "verify."

### 3.2. Token Exchange for On-Behalf-Of Calls

OAuth 2.0 Token Exchange (RFC 8693) lets a client submit a security token to an Authorization Server and request a new token tailored to a specific target. For example, `orders-api` requests a token with `audience=inventory-api` and `scope=inventory.read` based on Lan's access token.

Abbreviated HTTP example (values replaced with placeholders, transmitted strictly over HTTPS):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Authorization: Basic <client-authentication-for-orders-api>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<access-token-for-orders-api>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory.read
```

The Authorization Server must simultaneously validate the input token, `orders-api`'s identity, policy permitting `orders-api` to exchange tokens on Lan's behalf, and the maximum grantable scope. Actual parameters and client-authentication methods depend on the provider; the example shows the standard flow, not a universal endpoint.

Illustrative response:

```json
{
  "access_token": "<short-lived-token-for-inventory-api>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

If the new token is a JWT, the payload below is **an example issued by the Authorization Server**, not JSON fabricated by a service to grant itself rights:

```json
{
  "iss": "https://auth.example.internal/",
  "sub": "user:lan-42",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "tenant_id": "acme",
  "act": { "sub": "service:orders-api" },
  "iat": 1796271000,
  "exp": 1796271300
}
```

Here `sub` is the represented user; `act` identifies the acting party if supported and issued by the Authorization Server. Not every token-exchange system returns the same claim set, and the receiving service may rely only on claims defined by its trusted issuer, token contract, and policy. Service B must not treat `act` as standalone workload authentication without checking token provenance and related bindings.

**Key rule:** token exchange must **downscope or stay within authorized delegation limits**, never turning a low-privilege token into a high-privilege one. Constrain which services may exchange tokens, which source tokens qualify, and which target resources, tenants, and scopes may be requested.

### 3.3. Service Identity Without an End User

For background tasks like `reconciliation-worker` syncing inventory overnight, there is no request from Lan. The worker uses workload identity or OAuth client credentials to obtain a token specifically for `inventory-api` under service policy. `sub` or `client_id` denotes the service per the issuance contract; never forge `sub=user:admin`.

Some sensitive operations require **both conditions**: a connection from an authorized workload *and* valid end-user delegation context. These are complementary controls—one cannot substitute for the other.

## 4. Verification Sequence at Each Service

Suppose `inventory-api` receives `GET /items/sku-12?tenant=acme`. Validate in order:

1. **Source and format:** Token appears in the specified header/location—never accept tokens from query strings; determine JWT vs. opaque per contract.
2. **Cryptographic validity and issuer:** For JWTs, check signature, allowlisted algorithms, signing keys from the configured issuer, and `iss` claim. Reject `alg=none`, and never follow arbitrary `jku`/`kid` pointers controlled by the token. For opaque tokens, introspect against the trusted Authorization Server and check active status.
3. **Time and recipient constraints:** Check `exp`, `nbf` if present, bounded clock skew, and `aud=inventory-api`. Where token profiles distinguish token types, validate the exact token type.
4. **Action permissions:** Verify `scope=inventory.read` or matching permission; where actor/service policies exist, check the calling service is allowed to perform this action.
5. **Resource permissions:** Match the verified tenant from the token/trusted context against the record's tenant; check ownership, order state, customer relationships, or ABAC/RBAC policies as required.
6. **Channel bindings:** If using mTLS or sender-constrained tokens, verify peer certificates or key-possession proofs per policy.
7. **Construct internal principal:** After verification, build an immutable principal object for authorization and auditing; never let external `X-User-Id` headers overwrite it.

TypeScript pseudocode emphasizing trust order:

```typescript
// Pseudocode: verifyAccessToken, exchangeToken, and authorizeResource
// are security components that must be properly implemented/configured.
async function getInventoryItem(request) {
  const bearer = requireBearerToken(request.headers.authorization);
  const principal = await verifyAccessToken(bearer, {
    trustedIssuer: "https://auth.example.internal/",
    expectedAudience: "inventory-api",
    requiredScope: "inventory.read"
  });

  const item = await inventoryRepository.find(request.params.sku);
  if (!item) return http404();

  // Take tenant from the verified token, never as proof
  // from request query params or caller-supplied headers.
  if (principal.tenantId !== item.tenantId) {
    return http403();
  }

  await authorizeResource(principal, "read", item);
  audit("inventory.read", {
    subjectId: principal.subjectId,
    actorId: principal.actorId,
    itemId: item.id,
    decision: "allowed"
  });
  return http200(item);
}
```

Taking `tenant` from the query string serves only to select candidate data; matching a query parameter never grants permission. In practice, push the tenant filter into the data query itself—for example, querying only records whose `tenant_id` equals the verified principal's tenant—to reduce application-layer check bugs.

On the `orders-api` side, the caller passes only the newly minted token for `inventory-api`:

```typescript
async function callInventory(userAccessToken, sku) {
  // Authorization Server authenticates orders-api and checks policy
  // before issuing a delegated user token for inventory-api.
  const delegatedToken = await authorizationServer.exchangeToken({
    subjectToken: userAccessToken,
    audience: "inventory-api",
    scope: ["inventory.read"]
  });

  return httpClient.get("https://inventory.internal/items/" + encodeURIComponent(sku), {
    headers: {
      Authorization: "Bearer " + delegatedToken.accessToken,
      traceparent: currentTraceContext()
    },
    tls: trustedServiceConnection
  });
}
```

This snippet is **architectural pseudocode**, not copy-paste production library code. Real implementations must enforce call timeouts, connection/certificate validation, secret handling, retries, `orders-api` authentication to the Authorization Server, and zero token logging. `traceparent` links logs but confers zero access rights.

## 5. Common Pitfalls in Distributed Systems

### 5.1. Confused Deputy: Over-Privileged Service Exploited

`orders-api` may have broad technical access to inventory data. If `orders-api` lets users pass an arbitrary `tenant_id` and calls B using a high-privilege service token, a user in tenant A can coerce the service into fetching tenant B's data.

Mitigations:

- Constrain tenant and permissions to the verified principal before calling downstream.
- Prefer delegated tokens bounded in audience, scope, and tenant when supported by the Authorization Server/policy.
- Service B checks permissions against the **actual resource**, rather than blindly trusting service A or coarse scopes.
- Never let internal endpoints skip authentication by default just because "only other services call them."

### 5.2. Chains A → B → C

A token meant for B must not automatically be forwarded to C. When B must call C, B should obtain a token suited for C under approved policy. A delegation chain must track where the subject originated, which actor is calling, and cap permissions at each hop—avoiding "borrowing" stronger service tokens to exceed the user's authority.

### 5.3. Asynchronous Calls via Queues or Event Buses

A message may execute after the original token expires or after the user's permissions are revoked. **Do not store user access tokens or refresh tokens in queues for later reuse.** Instead:

- Store minimal audit/context fields: `subject_id`, `tenant_id`, `initiated_at`, `correlation_id`, and business identifiers; minimize PII.
- Explicitly define whether the operation runs under **creation-time permissions** or **execution-time permissions**. Sensitive actions generally require rechecking permission and resource state at execution.
- Workers authenticate with their own workload identity. When acting on a user's behalf, use a purpose-built background authorization mechanism (scoped, expiring, replay-protected grants/job tokens per policy) rather than synthesizing user tokens from message fields.
- Sign/authenticate message origin if required by the threat model; lock down publish/consume permissions and handle idempotency.

### 5.4. Caching, Retries, and Permission Revocation

Short-lived tokens shrink the window of abuse on leak, yet an already-issued JWT can stay valid until expiration depending on revocation design. Decide when introspection, account status checks, or alternative revocation mechanisms are needed. When caching exchanged tokens or authorization decisions, cache keys must include subject, tenant, audience, scope, and validity window—never share tokens across two users.

Never automatically retry state-mutating requests without accounting for idempotency. If the Authorization Server is unavailable and cannot verify or mint a valid token, return a safe failure rather than silently bypassing checks.

## 6. Error Handling and Observability

| Scenario | Common Response | Safe Handling |
|---|---|---|
| Missing, invalid, or expired token | `401 Unauthorized` | Reject; include appropriate `WWW-Authenticate` challenge if using Bearer |
| Valid token lacking scope or resource permission | `403 Forbidden` | Reject; never auto-escalate permissions |
| Authorization Server / token exchange unavailable | `502/503` at integration boundary depending on architecture | Never fall back to trusting headers or minting fake tokens |
| Resource missing or existence must be hidden | `404 Not Found` per policy | Keep error shapes consistent without leaking other tenants' info |

Logs and traces should record **who** (`subject_id`), **which service** (`actor/workload ID`), **what decision**, **which resource**, **which tenant**, **which correlation/trace ID**, and a safe denial reason. Never log access tokens, refresh tokens, session cookies, `Authorization` headers, client secrets, or full JWTs; control log access and retention.

An incident investigation can join `trace_id` from Gateway → A → B while keeping `trace_id` (execution linkage) strictly separate from `sub`/`act` (verified identities) and authorization decisions (resource permissions).

## 7. Design Exercise and Test Cases

**Problem:** Tenants `acme` and `globex` share a platform. User Lan in `acme` holds `orders.create` but not `inventory.admin`. `orders-api` needs to check inventory to finalize orders. A request from Lan includes `X-Tenant-Id: globex` and `X-User-Roles: admin`. What design fits?

A secure approach:

1. Gateway validates Lan's session; `orders-api` validates the access token issued for it and order-creation permissions. Self-declared headers are never used as the principal.
2. `orders-api` uses an authorized delegation relationship to obtain a short-lived access token for `inventory-api` with `inventory.read` and Lan's verified tenant.
3. `inventory-api` validates the token for itself, checks read permission and the record's tenant; any attempt to read `globex` records is denied.
4. Service-to-service links enforce TLS and workload authentication per policy; decisions are logged by subject, actor, and trace ID without logging tokens.

Design test cases should cover:

| Case | Stimulus | Expected |
|---|---|---|
| Wrong recipient | Token with `aud=orders-api` sent directly to `inventory-api` | B rejects |
| Spoofed header | `X-User-Roles: admin` when token only grants read | No privilege elevation |
| Cross-tenant | `acme` tenant token queries `globex` record | B rejects despite unexpired token |
| Missing scope | Valid token lacking `inventory.read` | B rejects |
| Expired/bad signature | Expired token or tampered JWT payload | B rejects |
| Wrong workload | Unknown service requests token exchange for a user | Authorization Server rejects |
| Leaked token | Token issued for B attempted against C | C rejects due to wrong audience |
| Delayed queue | Job runs after login token expires | Job uses dedicated background authorization mechanism instead of reusing old token |

### Pre-Deployment Checklist

- [ ] Diagrammed who calls whom and trust boundaries at every step.
- [ ] Separated subject (user), actor/workload (service), and trace context.
- [ ] Every API accepts only tokens from configured issuers with exact audience, expiry, and permissions.
- [ ] Token exchange or client credentials policies grant strictly necessary permissions.
- [ ] Record/tenant authorization is enforced at the resource-owning service.
- [ ] Self-declared client headers are rejected; ID tokens and refresh tokens are never used to call APIs.
- [ ] Policies exist for expired tokens, permission revocation, caches, token-issuance failures, and async jobs.
- [ ] Audits trace actions end to end without leaking tokens, credentials, or sensitive data.

## Key Takeaways

Identity propagation means **passing verifiable identity evidence while preserving authorization bounds** across services—not copying `user_id` or forwarding tokens indiscriminately. For an on-behalf-of call, the target service must independently answer four questions: *is the token valid and meant for me; who are the subject and actor; is this action permitted; and does the specific resource fall within allowed scope?* Enforcing those checks at every boundary shrinks the attack surface and prevents intermediate services from becoming accidental privilege-escalation sources.
