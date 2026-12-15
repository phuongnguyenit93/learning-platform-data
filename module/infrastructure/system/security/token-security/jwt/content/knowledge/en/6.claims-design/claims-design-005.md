# Choosing Information to Embed vs. Information to Look Up Externally

## 1. A JWT Is Not a Copy of the Database

A **JSON Web Token (JWT)** carries claims asserted by an *issuer* at the time of issuance. When the token is signed, the recipient can verify integrity and signing origin using a trusted key. Those claims are **assertions at a point in time**, not an always-up-to-date replica of the user profile, access rights, or business state.

For instance, a token is issued while a user is still a member of store `store_17`. Ten minutes later, the user's membership is revoked. The token's signature remains valid and the `store_id` claim remains unchanged; the token itself does not know about the change that just occurred.

Therefore, when designing JWTs, clearly decide:

- Which information must be directly inside the token so the consumer can identify the subject, purpose, and context of the request?
- Which information is stable enough to serve as a snapshot during the token's lifetime?
- Which information must be retrieved from the data-owning system at request processing time?
- When information changes, how much latency can the system tolerate before access decisions reflect that change?

**The goal is to carry just enough information for defined decisions, while data requiring high freshness must be checked at an authoritative source.** Self-contained JWTs reduce some lookups, but they do not eliminate the need to read business data.

## 2. Two Ways to Supply Information to Consumers

### 2.1. Carrying Claims Inside the Token

The issuer places information into the JWT Claims Set. The consumer verifies the token and then reads the required claims without calling the issuer to retrieve those same values again.

Example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "iat": 1893456000,
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read orders:create"
}
```

In the illustrative contract:

- `iss`, `sub`, `aud`, `iat`, and `exp` are registered claims per RFC 7519.
- `tenant_id` is a system-defined tenant context.
- `scope` is a common convention in OAuth profiles; JWT itself does not mandate every naming convention or scope semantics.

Tokens can be verified locally across multiple APIs if they hold the trusted keys and apply the same verification profile. This reduces reliance on a lookup service in the path of every request.

In return, claim values are snapshots taken at issuance time. If permissions, state, or business relationships change, the consumer may continue using the stale snapshot until the token expires or an additional revocation/check mechanism intervenes.

### 2.2. Carrying Only Identifiers/Context and Looking Up Externally

A token may carry only stable identifiers and minimal information so the consumer knows what to look up. The API uses those identifiers to query the data-owning system, entitlement service, policy decision point, or business data store.

For example, a token carries `sub = "user_42"` and `tenant_id = "tenant_17"`. When the user requests to read an order, the API queries the authorization service to check:

- Is the user still a member of that tenant?
- Does the user currently hold the `orders:read` permission?
- Does the user have an authorized relationship with the specific order?
- Are the account, tenant, and order currently in an allowed state?

Lookup results reflect state closer to processing time, depending on the consistency level of the data source. However, the API incurs extra network latency, dependency on service availability, operational cost, and lookup failure scenarios.

### 2.3. The Hybrid Model

Many systems adopt a **hybrid model**: the JWT carries identity, audience, expiration, context, and coarse-grained access scope; the API looks up rapidly changing permissions or state.

```text
Client
  |
  | Access token
  v
Receiving API
  |
  +--> Verify signature, iss, aud, exp, token type
  |
  +--> Read sub, tenant_id, scope
  |
  +--> Check whether scope permits calling the operation
  |
  +--> Look up current state/permissions when needed
  |       |
  |       +--> Identity / Membership / Entitlement / Policy
  |       +--> Resource data and business state
  |
  +--> Combine results with access policy
          |
          +--> Allow or deny
```

The hybrid model typically balances performance and data freshness. There is no fixed ratio between embedded claims and external lookups; the boundary must be based on business requirements and risk level.

## 3. Criteria for Deciding What Should Live Inside a JWT

### 3.1. Volatility of Information

Information that changes infrequently during a token's lifetime is generally better suited to be carried inside it. Examples include stable subject identifiers, issuer, audience, and certain context confirmed at token issuance.

Frequently changing information such as balances, remaining limits, order status, or risk scores should usually be retrieved from an authoritative source when needed. Putting them into a token risks consumers acting on stale values.

Ask: **If this value changes immediately after the token is issued, what happens?** If the system can tolerate the stale value for a defined window, a snapshot may be acceptable. If a stale value causes harm or violates policy, a lookup or faster refresh/revocation mechanism is needed.

### 3.2. Revocation Latency Requirements

Revocation latency is the time elapsed from when a change takes effect at the data source until all access decisions reflect that change.

Examples:

- An employee switching stores might be allowed to use the old context for a few minutes in a low-risk system.
- An account disabled due to a security incident may need to lose access almost immediately.
- A transaction exceeding limits must be checked against the current balance/limit, not a previously issued snapshot.

Long-lived, locally verified JWTs create a window for using stale claims. If fast revocation is required, consider short-lived tokens, state lookups, revocation lists, token introspection, or an equivalent permission-update mechanism. Each option carries its own costs and limitations.

### 3.3. Authoritative Source

Every piece of information needs a **source of truth**:

| Information | Typical Authoritative Source |
| --- | --- |
| Issued subject identifier | Identity system |
| Tenant membership | Organization/membership management service |
| Current role-based permissions | Permission management or policy service |
| Order owner | Order management service |
| Order status | Order processing system |
| Balance and limits | Authoritative financial/ledger system |
| Real-time risk posture | Fraud detection or risk management system |

An issuer should place an assertion into a token only if it has authority to attest to that assertion and the consumer clearly understands its semantics. Avoid using a claim issued from replicated data or a stale cache as the final authority for data requiring high freshness.

### 3.4. Token Size and Transmission Overhead

Every claim enlarges the payload. When tokens are sent with every HTTP request, increased size can raise:

- Header or cookie size.
- Bandwidth between clients, proxies, gateways, and APIs.
- Base64URL encoding/decoding, cryptographic signing/verification, and JSON parsing costs.
- Risk of exceeding header size limits of intermediate components.
- Exposure risk if tokens with more data are written into logs or observability tools.

An array of hundreds of permissions, large group lists, or complete personal profiles generally does not belong in an access token. Carry only the information truly needed on the request path; detailed data should be queried when a feature needs it.

### 3.5. Privacy and Data Minimization

A JWS-signed JWT does not encrypt its payload by default. Token holders can typically decode the payload and read the claims. Tokens can also appear in client memory, logs, traces, misconfigured URLs, or intermediate systems.

Do not place unnecessary data into a JWT, such as:

- Passwords, authentication secrets, private keys, or reusable credentials.
- Financial balances, detailed payment data, or sensitive records when the API does not need them.
- Full personal profiles, addresses, phone numbers, or identifying data not serving access decisions.
- Long lists of resources or internal details that could reveal system structure.

If token content confidentiality is needed, JWE can protect secrecy under an appropriate key model, but encryption does not replace data minimization. Recipients must still verify access rights and handle data according to policy.

### 3.6. Lookup System Latency and Availability

External lookups introduce a dependency in the request path. If an entitlement service is slow or down, the API may fail to make timely decisions.

Evaluate:

- Lookup p95/p99 latency and the API's latency budget.
- Availability of the source service.
- Concurrency volume and risk of cascading load.
- Feasibility of caching, batching, or coalescing queries.
- Behavior during timeouts, network errors, or inconsistent source data.

For security decisions, do not default to allowing access when required data cannot be looked up. If policy permits using a cache during temporary source outages, define upfront which data may be cached, maximum age, and risk limits.

## 4. Decision Matrix: Embed in Token or Look Up?

| Information Type | Typically Suitable Choice | Rationale and Notes |
| --- | --- | --- |
| Issuer, subject, audience, expiration | Claims in JWT | Core fields identifying source, subject, recipient, and token lifetime |
| Selected tenant identifier | Can embed in JWT | Token context; still check resource tenant and membership when policy requires |
| Coarse-grained API scope | Can embed in JWT | Helps check endpoint scope; understand this reflects grants at issuance time |
| Low-churn roles, snapshot acceptable | Can embed in JWT | Reduces lookups; must bound the window of stale claims |
| Tenant membership revocable immediately | Lookup or hybrid | Must reflect membership changes rapidly |
| Per-order / per-document permissions | Look up data and policy | Depends on ownership, state, and relationship to specific resource |
| Balance, limits, inventory | Look up authoritative source | Values change frequently and impact financial/business decisions |
| Account lock status, real-time risk | Look up or additional state check | Must reflect recent security events |
| Full user profile | Look up as needed | Avoids large tokens, data exposure, and stale data |
| Feature flags or frequently changing config | Usually separate lookup/cache | Do not reissue tokens every time configuration changes |

This is a selection guide, not an absolute rule. For instance, one system may embed entitlements in a token if the business accepts a 5-minute snapshot and has a suitable revocation mechanism. Another system may require a lookup every time because the impact of stale privileges is too severe.

## 5. Example: Multi-Tenant Orders API

### 5.1. Carrying Only Necessary Information in the Token

Suppose a sales platform supports multiple tenants. An access token may contain:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "iat": 1893456000,
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read orders:create"
}
```

The token states the issuer, subject, target API, timestamps, selected tenant, and granted scopes. It does not contain a list of all orders, account status, detailed membership relationships, or per-order ownership rights.

Upon receiving `GET /orders/order_777`, the API can:

1. Verify signature, issuer, audience, timestamps, and token type.
2. Check whether `scope` allows invoking the order-reading capability.
3. Read `sub` and `tenant_id` from the verified claims.
4. Load the order from the data-owning service.
5. Check whether the order belongs to `tenant_17`.
6. Check membership, resource-level permissions, and account status if required by policy.
7. Return data only if all mandatory conditions pass.

### 5.2. Why Not Embed All Permissions in the Token?

Suppose a user has permission to read 2,000 orders. If the issuer embeds all 2,000 order IDs into the token, the token becomes huge, hard to transmit, prone to exceeding header limits, and quickly stale whenever ownership changes.

Instead, the token carries the subject identifier and tenant. The API queries the relationship between the user and the requested order. Where possible, the order service should check permissions within the same query or transaction as the read operation, avoiding loading data only to apply a stale decision.

### 5.3. When Can Lookup Results Be Cached?

If membership is queried frequently, the API can cache results briefly to reduce latency. However, caching creates a staleness window. With a 30-second TTL, membership changes may not be reflected for up to that duration, plus synchronization and invalidation delays.

For high-risk permissions, shorter TTLs, event-driven invalidation, or direct queries may be necessary. Do not cache revocable permissions indefinitely.

## 6. Trade-offs in External State Lookups

### 6.1. Direct Per-Request Lookup

The API calls the authoritative source whenever a decision is required. This fits data that changes frequently or needs rapid revocation. In return, the source's latency and availability become part of the API's latency and availability.

Configure appropriate timeouts, retry limits, circuit breakers, and latency budgets. Uncontrolled retries can worsen an outage at the source service.

### 6.2. Time-Bounded Caching

Caching reduces load and latency, but must clearly define:

- Which identifiers form the cache key, e.g., issuer, subject, tenant, and permission type.
- Maximum TTL for each type of data.
- How invalidation works when permissions change or are revoked.
- Behavior when cached data expires and the source is unreachable.
- Whether stale values may be served on errors and within what bounds.

Do not cache solely by `sub` if permissions also depend on tenant or audience; doing so risks reusing results from the wrong context. Cache keys must be partitioned by every factor affecting the decision.

### 6.3. Event-Driven Invalidation

Data sources can emit events when a user is locked, leaves a tenant, or changes roles. APIs consume those events and evict relevant cache entries. This shrinks the staleness window, though it depends on event emission, delivery, ordering, and retry handling.

Events can be delayed or lost. For critical decisions, include reconciliation or a maximum cache age; never assume event-driven invalidation is always instantaneous.

### 6.4. Introspection or Centralized Token State

In some architectures, an API can query the authorization server for token status or related metadata rather than verifying JWTs purely locally. OAuth Token Introspection (RFC 7662) defines how a resource server queries an authorization server about token state, typically returning active status and authorized metadata.

Introspection is useful when centralized state is needed or tokens may be revoked early. It adds a network call and requires authentication controls between the resource server and the authorization server. Not every JWT requires introspection; the choice depends on revocation requirements and architecture.

## 7. Caching, Consistency, and Usage Time Limits

### 7.1. Define Acceptable Latency

Before choosing TTLs or JWT lifetimes, establish business requirements:

| Data / Decision | Example Requirement | Considerations |
| --- | --- | --- |
| Low-risk UI context | Tolerates a few minutes' delay | Snapshot or short cache may suffice |
| Tenant membership | Revoke within tens of seconds | Short cache plus invalidation; consider direct check |
| Account locked due to incident | Near-instant revocation | Centralized state check or rapid revocation mechanism |
| Transaction balance / limit | Must reflect current value | Read authoritative financial source with concurrency control |
| Resource ownership | Must be accurate at operation time | Check within the same query/transaction when possible |

These timeframes are illustrative requirements, not defaults for every system. Business and security owners must agree on acceptable risk levels.

### 7.2. JWT Expiration Is Not Immediate Revocation

`exp` bounds the time after which a token is no longer accepted. It does not invalidate the token the instant a permission is revoked. If an access token has 15 minutes remaining and the API checks only signature and `exp`, snapshot claims can be used for the rest of that window.

Measures that can be combined:

- Short-lived access tokens aligned with risk level.
- Lookups of current account status or entitlements.
- Revocation lists keyed by `jti` or an appropriate session/token identifier.
- Introspection or centralized state-checking mechanisms.
- Key rotation when invalidating tokens signed by a compromised key, with impact assessment.

No single measure fits every situation. Choose based on revocation latency, system scale, fault tolerance, and operational cost.

### 7.3. Avoiding TOCTOU Bugs

TOCTOU (*time-of-check to time-of-use*) occurs when a permission is checked at one moment, but the resource state changes before the operation actually executes.

Example:

1. The API verifies the user is the order owner.
2. The order is transferred to another account.
3. The API still performs the operation based on the earlier check.

For sensitive actions, bind the permission check to the resource operation within the same transaction, conditional query, or appropriate locking/concurrency control. Caching or token claims cannot close a TOCTOU window on fast-changing data.

## 8. Policy When Lookup Services Fail

If a decision requires current data and the source service times out, the API needs pre-designed behavior:

| Situation | Generally Safe Handling |
| --- | --- |
| Cannot look up required permission | Temporarily deny or return an appropriate service error; do not grant access by default |
| Cache still within allowed TTL | Use according to published cache policy |
| Cache has expired | Do not serve stale data unless explicitly allowed by policy |
| Source returns "unauthorized" | Deny access |
| Source returns wrong type / incomplete data | Treat as data error; do not infer permissions |
| Invalidation event is delayed | Enforce maximum TTL and reconciliation mechanism |

**Fail closed** is the right principle for authorization decisions: without sufficient trustworthy information proving authorization, do not allow the action. That does not mean every error must return HTTP 403; service dependency failures may require HTTP 503 or an appropriate error code to distinguish them from cases where the user genuinely lacks permission.

Serve stale cache entries only when business owners explicitly accept the risk and specify which operations are permitted. Do not apply a single fallback policy across both low-sensitivity reads and financial transactions.

## 9. Process for Choosing Claim vs. Lookup

For each piece of information considered for inclusion in a JWT, follow these steps:

1. **Identify the decision needing the data.** Is it for identity, context selection, scope checks, or per-resource authorization?
2. **Identify the source of truth.** Which component has authority to attest to and update the data?
3. **Evaluate volatility.** Can the value change within the token's lifetime? If it changes, what is the consequence of using a stale value?
4. **Set the revocation target.** Must the system reflect changes within seconds, minutes, or can it wait until token expiration?
5. **Evaluate costs.** Compare token size, privacy, latency, availability, and lookup cost.
6. **Select the delivery mechanism.** Embed as claim, direct lookup, bounded cache, or hybrid.
7. **Define fallbacks.** When the source fails or data is invalid, allow, deny, or use cache within what bounds?
8. **Test state changes.** Test permission revocation, tenant switching, account locking, ownership changes, and lookup service outages.

A helpful question to finalize the design: **If this data changes immediately after the JWT is issued, is the API permitted to keep trusting the old value?** If the answer is no, that information must be checked at an authoritative source or backed by a sufficiently fast revocation/update mechanism.

## 10. Common Design Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting full user profile in token | Large tokens, data exposure, rapid staleness | Carry only identifiers and data needed by consumer |
| Embedding very long permission/resource lists | Large headers, hard to update when relationships change | Look up per-resource permissions or use policy service |
| Assuming valid signature means fresh data | Revoked permissions remain usable | Limit token age or check current state |
| External lookups without timeouts | API hangs when source service slows down | Configure timeouts, latency budgets, and retry limits |
| Allowing access when authz service fails | May grant privileges without verification | Fail closed for mandatory security decisions |
| Caching permissions without TTL/invalidation | Stale permissions persist indefinitely | Enforce maximum age, invalidation, and reconciliation |
| Caching solely by subject | Reuses permissions across wrong tenant or audience | Include all decision-affecting factors in cache key |
| Decoupling permission check from resource action | Can introduce TOCTOU vulnerabilities | Bind checks to query/transaction where possible |
| Putting sensitive data in signed JWT | Token holders can read the payload | Minimize data; use JWE when confidentiality is genuinely required |

## 11. Self-Check Scenario

An employee receives an access token at 09:00. The token contains `sub`, `tenant_id`, and `scope = "orders:read"`, and expires at 09:15. At 09:05, an administrator revokes the employee's membership in the tenant. The API only validates signature, `iss`, `aud`, `exp`, and scope locally; it does not look up membership or token status.

**Question:** Can the API continue accepting order-read requests at 09:06?

**Answer:** Under the described implementation, the token may still pass local checks because its signature and expiration remain valid. That demonstrates the decision is still relying on an old snapshot. If the business requires immediate membership revocation, the API must add current-state checks or a revocation mechanism meeting the latency requirement. If the business accepts the window until 09:15, document that risk and ensure the token lifetime actually bounds that window.

**Follow-up question:** If the membership service is unreachable at 09:06, should the API allow access by default?

**Answer:** No, if membership is a mandatory condition proving authorization. The API should temporarily deny or use a cache within approved limits; never assume the permission still exists.

## 12. Takeaways

JWTs are suited to carrying concise assertions with clear semantics that remain sufficiently stable over the token's lifetime. Information that changes rapidly, requires immediate revocation, depends on resource state, or carries severe consequences when stale should be fetched from an authoritative source at the time it is needed.

In practice, the hybrid model works well: the token carries identifiers, audience, expiration, context, and coarse scopes; the API looks up membership, entitlements, state, and per-resource permissions when business requirements demand. Clearly define revocation latency, caching policy, failure behavior, and keep permission checks close to resource operations.

**Choosing between embedding claims and looking them up is a decision about freshness, trust boundaries, and operational cost.** Good design helps APIs avoid unnecessary dependencies on lookup services while avoiding stale snapshots for decisions requiring current data.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set, registered claims, and NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices when verifying and using JWTs.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): mechanism for resource servers to query authorization servers on token state.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile in OAuth 2.0.
