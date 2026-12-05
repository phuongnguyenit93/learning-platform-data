# Migrating Resource Servers

## 1. The Resource Server Migration Problem in an Opaque Token System

A **Resource Server (RS)** is the API/service that protects resources and decides whether a request is allowed access after authenticating the access token. In OAuth 2.0, the Authorization Server (AS) issues tokens and provides verification information; an opaque-token RS typically calls the **introspection endpoint** (RFC 7662) to verify whether the token is active and retrieve required metadata such as issuer, subject, audience, scope, and expiry.

**Migrating a resource server** means moving an API/resource workload in a controlled way from an old RS to a new RS, or changing how an RS authenticates tokens (for example, from JWT self-validation to opaque introspection), while preserving resource boundaries, access permissions, tenant isolation, and revocation behavior. This is a change to the **data plane** (where requests arrive and APIs are served) as well as the **security contract** between clients, AS, gateway, and RS.

A migration is not just deploying a new service and flipping DNS. If the new RS uses a different audience, clients may send old tokens no longer intended for that resource. If the new AS client registration lacks introspection permission, the RS cannot verify tokens. If the new cache is too long, revoked tokens may still be accepted. If the old route remains open, an attacker may bypass the new policy via the old endpoint.

### 1.1. Lesson scope

This lesson belongs to the **Migration** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is moving a resource/API workload between RSs or switching authentication implementation to opaque-token introspection. The lesson also addresses migrating from a legacy JWT Resource Server to an opaque-token Resource Server, while keeping both verification modes strictly separate.

### 1.2. Learning objectives

After this lesson, learners can:

1. Distinguish AS, old RS, new RS, API gateway, OAuth client, and resource/audience identity.
2. Inventory clients, issuers, token formats, audiences, scopes, endpoints, and trust dependencies.
3. Design blue-green, strangler, canary, or dual-run migrations according to risk.
4. Determine whether existing tokens still work at the new RS or whether the AS must issue new tokens.
5. Configure the introspection endpoint, RS caller credentials, TLS/mTLS, and policies for the new RS.
6. Control cache freshness, revocation, error semantics, and rollback.
7. Measure traffic, authentication/authorization decisions, side effects, and coverage during cutover.
8. Execute a verifiable migration with integration tests, probes, runbooks, and acceptance criteria.

### 1.3. A before-and-after architecture

~~~mermaid
flowchart LR
    C[OAuth clients] --> G[API Gateway]
    G --> OLD[Legacy Resource Server]
    OLD --> AS[Authorization Server]
    G -. target after migration .-> NEW[New Opaque Resource Server]
    NEW -->|RFC 7662 introspection| AS
    AS --> DB[(Token and grant state)]
~~~

The diagram illustrates only one logical API moving from the old RS to the new RS. During migration, both RSs may coexist; that **does not** mean either is allowed to enforce arbitrary policies. Both must verify resource identity, audience, scope, and tenant authorization under the approved contract.

## 2. Distinguishing Types of Migration

Not every change with the words "resource server" is the same migration. Before picking a strategy, identify exactly what is changing.

| Migration type | Example | Primary impact |
|---|---|---|
| **Deployment migration** | Moving Orders API from cluster A to cluster B | Network, TLS, service identity, routing, availability |
| **Implementation migration** | RS JWT validation to opaque introspection | Token verification, AS dependency, cache/revocation |
| **Resource identity migration** | Changing resource identifier/audience | AS issuance, client token requests, authorization |
| **Issuer migration** | Moving to a new AS/issuer | Trust, client registration, token state, introspection |
| **API ownership migration** | Moving an API from service A to service B | Data ownership, authorization policy, audit |
| **Tenant topology migration** | Moving tenants to another RS/region | Tenant routing, audience, data residency, isolation |
| **Endpoint migration** | Changing DNS/base path/gateway route | Client compatibility, redirects, network policies |
| **Token format migration** | JWT to opaque or vice versa | Verifier, token issuance, coexistence and rollback |

A project may change deployment and token format simultaneously. In that case, split the migration into small, verifiable changes; combining issuer, audience, route, database, and token format in one cutover makes root-cause identification hard when failures occur.

### 2.1. Components that must not be conflated

- **AS** issues tokens, maintains token/grant state, and answers introspection/revocation per caller permissions.
- **Old RS** is the current enforcement point; it may be self-verifying JWTs or calling AS introspection.
- **New RS** must implement the right security contract and have its own identity.
- **API gateway** routes requests and may terminate TLS, enforce policies, or act purely as a reverse proxy. Its exact responsibilities must be defined.
- **OAuth client** requests tokens and sends them to resources; it does not decide for itself which audience a token is accepted under at the RS.
- **Resource/audience** is the identifier of the resource a token is issued for. It is not necessarily a hostname, IP, or deployment name.
- **Token** is a credential; it is not a business data record or resource instance that can be copied to a new server.

### 2.2. Asking the right questions before starting

Migration must answer four questions:

1. **Same logical resource or a new resource?** If only moving clusters while the API remains Orders with the same security boundary, the logical audience may stay the same. If Payments API becomes a distinct resource, evaluate a new audience.
2. **Same issuer or a new issuer?** If keeping the AS, token state and introspection authority may stay at the old AS. If changing AS, a separate issuer/trust/token-state migration is needed.
3. **Same token format or different?** JWT self-validation and opaque introspection have different dependencies, caches, and error semantics.
4. **Is there an overlap?** If old and new RSs both serve traffic during transition, both need compatible policies and separate auditing.

### 2.3. Scope and things you must not infer

- Moving DNS does not automatically move audience.
- Moving pods does not automatically move token issuer.
- Copying the user/session database does not automatically make opaque tokens active in the AS.
- Token `active:true` does not guarantee scope/audience/tenant ACL allows the action.
- A new RS having valid introspection credentials does not mean it has permission to introspect every token.
- Successfully deploying the new RS does not prove the old route has been closed.

## 3. Inventory and Baseline Before Migration

### 3.1. Inventory of the current system

Collect data from approved owners/configurations/observability:

| Group | Information to record |
|---|---|
| Current RS | Service ID, deployment, owner, region, endpoints |
| API | Paths/methods, data ownership, critical actions |
| AS | Issuer, introspection/revocation endpoints, availability contract |
| Clients | Client ID, grant type, token request behavior |
| Token | Format, issuer, audience, scope, exp, sender binding |
| Verification | JWT verifier or introspector, cache TTL, failure policy |
| Caller identity | RS client registration, Basic/mTLS credentials, privileges |
| Network | DNS, ingress, service mesh, egress, firewall, TLS trust |
| Authorization | Scope mapping, roles, tenant/object ACLs |
| Revocation | Logout, grant revoke, event/cache invalidation |
| Observability | Request rates, error rates, p95/p99, traces, audit |
| Dependencies | DB, queues, downstream services, secrets, scheduled jobs |
| Compliance | Data residency, retention, audit and approval constraints |

Do not store raw access tokens, refresh tokens, private keys, client secrets, or Authorization headers in the inventory. Use authorized references and synthetic fixtures.

### 3.2. Baseline traffic and business behavior

Measure before cutover:

- Request volume by endpoint, client class, region, and tenant class.
- Success/error/latency, p95/p99, and saturation.
- Token authentication results: active/inactive/verification unavailable.
- Authorization results: insufficient scope, wrong audience, tenant/object denials.
- Introspection calls, cache hits/misses, upstream errors, and AS latency.
- Revocation propagation lag and stale positive cache incidents.
- Side effects: orders, payments, exports, events, notifications.
- Which credentials scheduled/background jobs and asynchronous consumers use.

A baseline counting only HTTP 2xx/4xx can hide the difference between authentication failures, business authorization denials, and dependency outages.

### 3.3. Capturing a policy snapshot

Before migrating, save a **controlled version** of policies that must stay equivalent:

~~~text
issuer allowlist
resource/audience identifiers
accepted token profiles/formats
required scopes per route and method
tenant/object authorization rules
sender-constraining requirements
introspection caller permissions
cache freshness and fail-closed policy
error mapping and audit event contract
~~~

Snapshots help compare old/new behavior and review intentional changes. Never copy secret values into snapshots.

### 3.4. Selecting owners and migration boundaries

Each API route needs:

- Owner of business/data.
- Owner of token/resource authorization.
- Owner of gateway/routing.
- Owner of AS registration/introspection.
- Owner of observability/incident response.
- Approver for rollback/traffic cutover.

If a path is still served by the old RS while data mutation belongs to the new RS, clarify who is the enforcement point and prevent double execution.

## 4. Security Contract Between Client, AS, and New Resource Server

### 4.1. Issuer

The new RS must accept only configured trusted issuers. Never take issuer/introspection URLs from untrusted token inputs or request headers to make arbitrary outbound calls. If supporting multiple ASs, map issuer → endpoint, trust material, caller identity, and expected resource from a trusted registry.

### 4.2. Audience/resource

Tokens must be intended for the resource identity the new RS protects. Audience can be a logical identifier such as:

~~~text
https://api.example.com/orders
~~~

This is an illustrative value only. If the new RS is just a new deployment of the same Orders resource, keeping the old logical audience may work after contract review. If the new RS protects a different resource or separates security boundaries, a new audience is required and the AS must issue matching tokens. Never add an audience at the RS just to "let old tokens pass."

### 4.3. Scope

Scope mapping must preserve semantics:

| Action | Illustrative scope | Enforcement |
|---|---|---|
| Read order | orders.read | GET/read-only |
| Create order | orders.write | POST/create |
| Cancel order | orders.cancel | Cancel policy |
| Admin export | orders.export | Privileged route + additional ACL |

The new RS must verify scopes at the right route/method and business object. Never check only that a token has any scope. If renaming scopes, approved mapping/versioning and client migration are needed; never silently grant broader permissions.

### 4.4. Tenant and object authorization

Tokens may carry tenant context, yet the RS must still verify whether the user/client has permission on the actual tenant/object. Never trust a Client-sent `X-Tenant-ID` without authorization. When migrating RSs, preserve ownership checks, row-level restrictions, data filtering, and audit identity.

### 4.5. Sender constraints

If tokens are bound to mTLS certificates or DPoP keys, the new RS must keep the exact proof enforcement. Never turn certificate-bound tokens into plain Bearer tokens during migration. Gateway TLS termination requires a trusted delegated-proof contract, not unauthenticated forwarded headers.

### 4.6. Contract tests between AS and new RS

With synthetic test tokens, check:

- Valid issuer and audience return `active:true` with valid metadata.
- Unknown/inactive/expired tokens create no principal.
- Wrong audience is rejected for the new resource.
- Missing scope denies the corresponding action.
- Unauthorized AS caller attempting introspection is rejected.
- AS timeout/TLS/401/403 are distinguished from `active:false`.
- Certificate/DPoP proofs are still checked if tokens are bound.
- Missing/malformed `active` in response is never treated as active.

## 5. Designing the Target Resource Server Before Shifting Traffic

### 5.1. Target architecture

~~~text
API Gateway / trusted ingress
  -> Request authentication
       -> Bearer token extraction
       -> OpaqueTokenIntrospector
            -> approved AS introspection endpoint
            -> RS caller authentication (client credential or mTLS)
            -> bounded cache (if enabled)
       -> Authentication principal
  -> Authorization
       -> issuer/audience/time
       -> scope
       -> tenant/object ACL
       -> sender proof (if bound)
  -> Business service and data owner
  -> Audit/metrics/traces
~~~

Do not put all logic inside controllers. Authentication must be enforced before business actions, and authorization needs route/object/tenant context. If the gateway already enforces tokens, the RS needs an explicit trusted delegation contract and protection for direct-access paths; never assume all traffic arrives via the gateway.

### 5.2. Durable resource identity

Decouple logical resource IDs from physical deployments:
 
~~~text
Logical resource: orders-api
Audience:         https://api.example.com/orders
Old deployment:   orders-v1.cluster-a.internal
New deployment:   orders-v2.cluster-b.internal
Public route:     https://api.example.com/orders
~~~

If the security boundary and resource semantics are unchanged, keeping the audience can avoid forcing clients to fetch new tokens just because backend hostnames changed. However, confirm that AS, clients, and RS all use the same logical resource identifier. Never keep the old audience if the new RS actually protects a different resource.

### 5.3. Separating authentication and authorization

The new RS should have clear outcomes:

~~~text
AUTHENTICATED:
  token active, issuer/time valid, required token profile satisfied

AUTHORIZED:
  audience/resource matches, scope permits action,
  tenant/object ACL and business policy pass

DENIED:
  invalid/inactive token, wrong audience, missing scope,
  invalid sender proof or business ACL failure

UNAVAILABLE:
  cannot obtain a trusted authentication decision from AS
~~~

A token with active:true only supports authentication; it is not permission to access every route. An AS outage is an unverifiable state and must never become active:true.

### 5.4. Clarifying data ownership

When moving APIs between services, determine:

- Which RS is the authoritative writer for the data.
- Whether the old RS becomes read-only or still exposes mutation routes.
- Which principal/service credentials background jobs use.
- Whether events/outboxes are emitted from both RSs.
- Whether idempotency keys prevent duplicate side effects.
- Whether database permissions restrict the old service after cutover.

Two RSs accepting requests does not mean both may write the same business transaction.

## 6. Choosing a Migration Strategy

### 6.1. Blue-green

Deploy the new RS (green) alongside the old RS (blue). Test green via internal routes/canary, then shift traffic incrementally while maintaining a controlled rollback window.

Fits when API contracts are compatible, the new RS is independent, traffic splitting exists, and data ownership avoids double-writes. Both blue and green can accept tokens during overlap; therefore security policies and cache freshness must be equivalent.

### 6.2. Strangler / route-by-route

Move one API path or small resource group at a time to the new RS, leaving the rest on the old RS. Fits large monoliths/APIs, provided gateway route tables and authorization ownership are clear. A route must never be enforced at the old gateway while bypassed at the new RS.

### 6.3. Canary by client/tenant/region

Start with internal clients, synthetic tenants, or a small traffic slice. Expand only when:
 
- Authn/authorization outcomes match baseline.
- Introspection latency/errors and cache metrics stay within SLO.
- Zero cross-tenant access or unexpected business side effects.
- Revocation behavior is verified during overlap.
- The rollback path has been tested.

Do not pick canaries solely by random percentage if tenants/clients have distinct data residency or compliance constraints.

### 6.4. In-place replacement

Replace the RS process/service behind the same endpoint. Easier routing, but harder rollback if schema/data contracts change simultaneously. Use when the service is stateless, deployments are reversible, API/security contracts are unchanged, and health gates are clear.

### 6.5. Dual-run / shadow traffic

Shadow requests can compare responses or policy decisions without returning the new response to the client. **Never execute business side effects twice.** Require:
 
- No DB/queue/email/payment writes.
- Use synthetic/read-only data or dry-run policies.
- Never send raw production tokens to unauthorized systems.
- Limit PII in shadow logs.
- Never let the shadow RS execute privileged actions.
- Define how to compare 401/403/5xx without treating every difference as a bug.

### 6.6. Dual token formats during transition

If the old RS verifies JWTs while the new RS uses opaque tokens, both profiles may be needed for a period. Support dual formats only under a clear contract:

| Token profile | How verified | Where applied |
|---|---|---|
| Legacy JWT | Signature, issuer, audience, time, key trust | Explicit legacy path/policy |
| New opaque | AS introspection, active, issuer/aud/scope/time | New opaque path/policy |

Never fall back from a failed JWT verification to opaque introspection (or vice versa) just to "let it through." Never route security policy by untrusted prefixes/token shapes. Prefer separate endpoint/client profiles or explicit issuer/profile allowlists; every verifier must fail closed. Once dual support ends, remove the legacy verifier and credentials.

### 6.7. Choosing strategy by conditions

| Condition | Usually suitable strategy |
|---|---|
| Stateless service, compatible routes | Blue-green |
| Many APIs/paths and many owners | Strangler |
| Multi-tenant/region needing cohort rollout | Canary |
| Only internal implementation changes in one service | In-place staged release |
| Need behavior comparison without impacting clients | Shadow/dry-run |
| JWT→opaque needing gradual client/AS changes | Dual-profile by policy, then retire legacy |
| Resource/audience changes | Token re-issuance and phased client migration |

## 7. Are Tokens "Moved" from the Old RS to the New RS?

### 7.1. Tokens do not belong to a pod

Access tokens are issued by the AS for a specific resource/audience and policy. Moving deployments does not mean copying tokens from the old RS to the new RS. With opaque tokens, authoritative state lives at the AS; the RS simply takes the token string from the request and queries the AS via introspection.

If using the same AS, same issuer, same logical audience, and the token is still active with valid scope and sender constraints, the new RS **can** accept old tokens per contract. There is no need to mint new tokens solely because hostnames/pods/clusters changed.

### 7.2. When are new tokens needed?

| Change | Can old tokens continue working? |
|---|---|
| Cluster/pod changes, logical resource unchanged | Possibly, if issuer/audience/policy/route are compatible |
| DNS/base URL changes while logical audience unchanged | Possibly, if AS/clients/RS contract aligns |
| Audience/resource identifier changes | Usually needs new tokens issued for the new audience |
| Issuer/AS changes | Needs tokens from the new issuer or trusted migration contract; never copy state blindly |
| Scope semantics change | May need new tokens or clear policy/version mapping |
| Sender-bound certificate/DPoP key changes | Usually needs new tokens bound to the new key/cert |
| Token expired/revoked | Must not be kept alive by migration |
| Client registration/caller credentials change | RS introspection caller auth may rotate; user tokens do not change automatically |
| AS token store not migrated | New RS cannot assume opaque tokens are active |

### 7.3. Audience is a resource identity, not a route string

For example, the same Orders API moves from cluster A to B while its logical audience remains https://api.example.com/orders. Old tokens can remain valid if all resource policies stay intact.

If `/orders` becomes a new `/fulfillment` API with different permissions/data boundaries, do not keep the old audience just to spare clients from requesting new tokens. Issue tokens with the new audience via the AS and have clients request the right resource.

### 7.4. Never modify opaque tokens at the RS

The RS must never decode or rewrite opaque tokens to add audience/scope/issuer. Nor may it fabricate `active:true` introspection responses for unknown tokens. Token metadata changes must be issued by the AS per grant/client authorization.

### 7.5. Changing AS/issuer is a separate migration

If the new RS moves to a different AS:
 
- Configure the new issuer allowlist and endpoint per trust registry.
- Set up new client registrations and introspection authorization.
- Decide old/new token overlap, token lifetimes, and revocation handling.
- If state migration is supported, require authoritative import/export, identifier mapping, and audit; never copy raw opaque strings and assume state is synchronized.
- Clients request tokens from the new issuer per contract.
- Retire the old issuer only after token/refresh/grant overlap ends or is revoked per policy.

An opaque token from the old AS is not automatically recognized by the new AS. Do not send old tokens to the new introspection endpoint without a designed and protected migration contract.

## 8. Introspection Contract and RS Caller Identity

### 8.1. New AS client registration

Each RS should have its own caller identity, e.g., orders-rs-v2. Grant introspection permissions strictly for the needed issuer/resource/token profile; never reuse one all-powerful credential across every RS. Revocation endpoint permissions are separate; an RS normally does not need permission to revoke user tokens merely to authenticate requests.

### 8.2. Fixed and authenticated introspection endpoint

The new RS must:
 
- Call only the configured/allowlisted AS endpoint.
- Use TLS with CA chain and hostname verification.
- Authenticate the caller using the AS-registered method (client secret, private_key_jwt, mTLS, or appropriate profile).
- Send tokens in the POST form body per RFC 7662, never in URLs/queries.
- Enforce connect/read/overall timeouts and bounded retries.
- Never forward tokens/credentials across redirects to another origin.
- Parse responses strictly against schema, failing closed on malformed payloads.
- Redact tokens, client secrets, and sensitive metadata from logs/traces.

### 8.3. AS 401/403 vs. inactive token

- AS returns HTTP 200 with active:false: token is inactive in caller context; RS rejects.
- AS returns 401 due to wrong RS caller credentials: RS cannot verify tokens; fix caller registration/secret/cert.
- AS returns 403 because RS is unauthorized to introspect that resource: policy/config issue.
- AS timeout/5xx/TLS error: verification unavailable.
- AS returns active:true but wrong audience/scope: RS rejects per policy.

Do not map all upstream errors to invalid_token; if clients receive the wrong status, they may trigger refresh/login storms when the real issue is an RS–AS dependency outage.

### 8.4. Introspection response is a security contract

The new RS must check:

- active exists and is a Boolean.
- Issuer/resource metadata matches the profile.
- Audience has a valid type/value.
- Scope parsing is exact and never escalates permissions.
- Expiry/not-before are enforced per contract.
- cnf/sender binding is enforced if the token is bound.
- Unknown attributes do not bypass authorization.
- Sensitive metadata is exposed only to authorized callers.

### 8.5. Testing with AS staging and synthetic tokens

Create test tokens per profile:
 
- Active with valid audience/scope.
- Active with wrong audience.
- Active missing scope.
- Inactive/revoked.
- Expired.
- Sender-bound with matching and mismatched certificates/keys.
- Token issued by another issuer.
- RS caller lacking permission to introspect.
- AS outage/timeout/malformed response.

Never use raw production access tokens to test the new route.

## 9. Cache, Revocation, and Freshness While Old and New RSs Coexist

### 9.1. Both RSs can see different states

During overlap, old and new RSs maintain separate caches:

~~~text
t0 AS commits T1 = REVOKED.
t1 RS-old cache still contains active=true.
t2 RS-new cache miss -> fresh introspection -> active=false.
t3 RS-old may still accept T1 until its freshness boundary.
~~~

You cannot conclude migration is safe merely because the new RS rejects a token. The old RS remains an enforcement point for routes still pointing to it.

### 9.2. Cache keys must include security context

Cache keys/entries must separate at least by issuer and token identity, while ensuring results are never reused across resource/caller contexts if AS introspection visibility depends on caller. Consider:
 
- Issuer/AS identity.
- Token reference/key (never log raw tokens).
- Resource/audience context when policy requires.
- RS caller/client context if responses vary by caller.
- Policy/config generation.
- Expiration and absolute hard TTL.
- Sender-binding confirmation if present in token profile.

Never share positive cache entries across different RSs simply because the token string matches. An introspection result visible to an Orders caller may not be valid for a Payments caller.

### 9.3. Hard TTL must not exceed token lifetime

Positive cache expiry must be the minimum of configured TTL and remaining token time:

\[
t_{\mathrm{cache-expiry}}=
\min(t_{\mathrm{now}}+\mathrm{positiveTTL},
t_{\mathrm{token-exp}}-\mathrm{safetyMargin})
\]

If the AS response omits exp in the profile, the RS needs a clear bounded TTL policy; never extend indefinitely. Never use sliding expiration that keeps an old token active forever across continuous cache hits.

### 9.4. Revocation during dual-run

When the AS revokes a token:
 
- New RS must see inactive via fresh introspection or a trusted invalidation signal.
- Old RS must also have an equivalent cache invalidation/freshness policy.
- Gateway may have its own session/token cache to check.
- Downstream services may cache authentication context independently.
- In-flight requests started before revoke need an explicit policy.
- Enqueued background jobs/export jobs must reauthorize per domain policy.

Audits must separate AS commit, event publish, cache apply, and first observed deny; an ACK from the new RS does not prove the old RS updated.

### 9.5. Cache migration must not carry over stale decisions

Do not export/import positive cache entries from old RS to new RS if:
 
- Entries lack issuer/audience/client context.
- Introspection/freshness timestamps are unknown.
- Policy versions differ.
- Cache keys contain raw tokens in an unauthorized store.
- Revocation events during the transfer could be missed.

If warm-up is needed, the new RS should re-introspect or import entries with version/freshness/issuer bindings and reconcile with the AS per contract.

### 9.6. AS outages and failure policy

- Cache miss + AS unavailable: fail closed.
- Cache hit within hard TTL: use only if outage policy/risk class permits.
- Cached inactive result: continue denying per policy.
- AS HTTP 401 due to RS caller credentials: dependency/configuration error, not invalid user token.
- AS HTTP 200 active:false: token inactive in caller context.
- Malformed response: verification unavailable/fail closed.
- Never fall back to a legacy JWT verifier just because opaque introspection timed out, unless token profiles/issuers are routed separately in advance with no downgrade on verification failures.

### 9.7. Defining the migration freshness SLO

Establish clear markers:
 
- Start: authoritative AS commit or revoke response per contract.
- End: RS enforcement point has applied invalidation or fresh check denies.
- Scope: all expected RS instances/regions/routes.
- Exceptions: requests already past authn before commit, if policy permits.
- Coverage: expected consumers vs observed acknowledgments.
- Missing evidence: UNKNOWN/OVERDUE, never zero lag.

A good p99 on the new RS does not hide an old RS or another region still accepting revoked tokens.

## 10. Migrating Clients and Token Issuance to the New Resource

### 10.1. When endpoints change but audience stays the same

If logical resource identity does not change, clients may only need to update API base URLs/DNS per rollout. The AS continues issuing tokens for the same audience; the new RS introspects through the same AS and enforces the same scopes. Verify that gateway/RS routes cannot turn the token into a credential for a different resource.

### 10.2. When audience changes

If the new RS is a distinct resource, the AS must issue tokens with the new audience/resource. Clients must update token requests (e.g., resource indicators if supported by the AS), obtain new tokens, and handle overlap:

~~~text
Client obtains T_old for aud=orders-api-v1.
Client obtains T_new for aud=orders-api-v2 after AS authorization.
Client canary sends T_new to new RS.
New RS verifies aud=orders-api-v2 and required scope.
Old route stops accepting T_old after migration window.
AS revokes T_old or lets it expire according to policy.
~~~

Never make the new RS accept T_old by removing audience checks. Never assume clients can request any audience; the AS must authorize the client/grant for that resource.

### 10.3. Client rollout by cohort

Segment clients by owner/criticality:
 
- Internal services.
- Mobile/web applications.
- Partner integrations.
- Batch jobs/worker workloads.
- Admin/privileged clients.
- Unmaintained legacy clients.

For each cohort document token request profiles, deploy lead times, rollback behavior, owner, and old-endpoint retirement deadlines. Never turn on the new RS for all clients at once without telemetry/rollback capacity.

### 10.4. Access tokens and refresh tokens differ

New access tokens can be issued for new audiences/scopes; refresh tokens/grants have their own policies. Never copy refresh tokens into another client's store or reuse another client's refresh credential. The AS decides whether an existing grant can request tokens for a new resource or needs new consent/reauthorization.

### 10.5. Token format migration JWT→opaque

1. AS issues opaque tokens for migrated client cohorts.
2. New RS uses introspection for the opaque profile.
3. Legacy RS continues verifying JWTs under legacy issuer/key/audience policy during overlap.
4. Clients gradually stop requesting/using JWTs.
5. Monitor JWT traffic dropping to 0 by cohort/region.
6. Revoke or wait for legacy tokens to expire per policy.
7. Remove JWT verifiers, signing-key dependencies, and legacy routes after acceptance.

Never parse opaque tokens as JWTs, never assume JWTs can be introspected if the AS does not support that profile, and never use a format switch as an excuse to accept unverified tokens.

### 10.6. Token format migration opaque→JWT

If the target uses JWT self-validation, prepare JWKS/key rotation/issuer/audience/signature policies and a different revocation trade-off. Do not carry over opaque introspection assumptions to JWTs. Offline JWT validation may not reflect immediate revocation; adopt an appropriate TTL/revocation strategy.

### 10.7. API contract compatibility

If clients change URLs/paths/versions, check:
 
- HTTP methods/statuses/error response contracts.
- Bearer challenges and insufficient_scope semantics.
- Pagination/idempotency/rate limits.
- Correlation/request IDs and audit identity.
- CORS/cookies if browser clients exist.
- Retry behavior, timeouts, and duplicate mutation protection.
- Versioning/deprecation headers and support windows.

A security migration must not silently alter business API responses in ways that cause clients to retry mutations and create duplicate records.

## 11. Gateway, DNS, and Network Cutover

### 11.1. Route migration is a security boundary

Gateways can shift traffic, enforce authentication, terminate TLS, strip/forward headers, apply rate limits, and route by path/host/tenant/canary cohort. If the new RS is designed to introspect itself, the gateway must not strip the Authorization header or replace it with unauthenticated identity headers. If the gateway is the sole enforcement point, protect direct-access paths to the new RS and downstream; never assume all requests go through the gateway.

### 11.2. Route deployment order

~~~text
1. Deploy new RS with route not publicly reachable.
2. Establish network policy and AS egress/TLS trust.
3. Configure new AS caller registration and credentials.
4. Validate new RS with synthetic tokens and direct protected tests.
5. Configure gateway route for internal/canary cohort.
6. Verify headers, peer identity, audience, scope and tenant ACL.
7. Expand traffic gradually.
8. Drain old route and monitor remaining calls.
9. Close old direct endpoint/network path.
~~~

Never expose the new RS publicly before authentication/authorization are ready. Never close the old route before clients/background jobs finish migrating unless an approved fallback exists.

### 11.3. DNS TTL is not a cutover guarantee

DNS caches, connection pools, mobile clients, proxies, and service discovery can retain old endpoints past TTL. Track route telemetry by backend identity, not just DNS propagation status. Clients with hardcoded IPs or pooled connections may keep calling the old RS.

### 11.4. Header forwarding

If the gateway terminates TLS, verify:
 
- Does the gateway verify the original client certificate?
- Are forwarded headers stripped/overwritten?
- Does the RS trust gateway identity only via authenticated internal mTLS?
- Can clients bypass the gateway to send forged headers?
- Do assertions have integrity, audience, and freshness?

Never trust X-Forwarded-User/X-Client-Cert/X-Tenant-ID unless the request comes from a configured trusted proxy.

### 11.5. Egress and firewalls

The new RS needs egress to the right AS introspection endpoint, DNS, and CA/secret managers as required. Overly broad egress can send tokens to wrong endpoints. Allowlist only approved AS origins; never accept introspection URLs from tokens/client inputs.

### 11.6. Closing the old route at the right time

After migrating:
 
- Disable or deprecate the old gateway route per policy.
- Block direct access to the old RS at the network layer.
- Retire old RS caller credentials/introspection registrations once no workloads remain.
- Retire legacy JWT verifiers/token endpoint policies when cohorts complete.
- Logs/metrics confirm zero old traffic over a sufficient observation window.
- Revoke old pods/data access per change plan.

Do not leave the old endpoint "temporarily" open indefinitely; it is a bypass path that may preserve weaker legacy policies.

## 12. Phased Rollout Plan

### 12.1. Phase 0 — Discovery and approval

Deliverables:
 
- Inventory of clients/RS/AS/routes/token profiles.
- Logical resource/audience and scope contract.
- Data ownership and side-effect map.
- Threat model, failure policy, SLO.
- Owners, change approvals, rollback authority.
- Synthetic test tokens and test environment.

### 12.2. Phase 1 — Build target RS

- Configure fixed AS issuer/introspection endpoint.
- Create dedicated RS caller registration with least privilege.
- Configure TLS/mTLS and secret handling.
- Implement authentication, audience/scope, tenant/object ACLs.
- Configure hard-TTL caching/fail-closed.
- Add metrics, log/trace redaction, and auditing.
- Build integration tests for AS errors and revocation.

### 12.3. Phase 2 — Validate without production traffic

- Unit/security tests.
- AS staging introspection with synthetic tokens.
- HTTPS/mTLS integration tests.
- Gateway/network bypass tests.
- Multi-tenant and wrong-audience tests.
- Load tests for introspection latency/cache hit behavior.
- Revocation tests across old/new RS.
- Rollback rehearsal.

### 12.4. Phase 3 — Shadow/canary

- Shadow/dry-run first if safe; zero duplicate side effects.
- Canary internal client/tenant/region.
- Compare authn/authorization decisions.
- Check p95/p99, AS saturation, caches, and errors.
- Verify revocation/expiry and sender binding.
- Halt expansion automatically if hard security signals breach.

### 12.5. Phase 4 — Traffic expansion

Illustrative rollout percentages (system-dependent):

~~~text
1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

At each step require a sufficient observation window and acceptance gates. Never auto-advance percentages on a timer when metrics/security signals look bad.

### 12.6. Phase 5 — Drain and retire old RS

- Stop new requests to old RS.
- Allow in-flight requests to finish within a bounded drain period.
- Stop old background consumers/cron jobs.
- Verify zero remaining traffic/side effects.
- Revoke old RS caller credentials when safe.
- Remove old gateway/direct routes.
- Remove old token verifiers and stale configs.
- Close data access and decommission deployment.
- Retain approved audit/change evidence.

### 12.7. Rollout gates

Each phase advances only when:
 
- No unexplained authentication/authorization divergence.
- No cross-tenant or audience bypasses.
- No revoked/expired token acceptance beyond policy.
- AS introspection errors/latency within budget.
- No unauthorized business side effects or duplicate writes.
- Expected RS/region coverage and healthy observability.
- Rollback remains feasible for the next stage.

## 13. Rollback Plan: Shifting Traffic Back Without Lowering Security

### 13.1. Rollback triggers

Predefine stop/rollback conditions:
 
- Unexpected allow: wrong-audience/scope or revoked tokens accepted.
- Cross-tenant/object access or severe authorization divergence.
- AS introspection errors/latency breach SLO and cache misses cannot be verified.
- New RS causes duplicate/incorrect business side effects.
- Gateway routes or direct access bypass authentication.
- mTLS/sender-binding enforcement fails.
- Audit/metrics are insufficient to determine blast radius.
- Data consistency or availability breaches business SLO.

A 401 spike from a misconfigured client rollout also needs triage; never roll back security controls merely to cut error counts.

### 13.2. Rollback sequence

~~~text
1. Stop expanding new-RS traffic.
2. Preserve audit/trace evidence and operation IDs.
3. Verify old RS is still secure, healthy and authorized.
4. Route affected cohort back only if old policy is acceptable.
5. Keep issuer/audience/scope/time and sender constraints enabled.
6. Drain new-RS in-flight requests safely.
7. Reconcile DB writes, queues, payments and exports for duplicates.
8. Restore old routing/config, not old compromised credentials.
9. Observe old RS revocation/cache behavior.
10. Record root cause, affected tokens/clients/tenants and next gate.
~~~

If the old RS has a known vulnerability or token policy changed due to an incident, rolling traffic back to the old RS can **increase risk**. In that case, halt the protected route/fail closed or forward-fix the new RS per incident policy.

### 13.3. Token format rollback

If the new opaque path fails, never accept opaque tokens as JWTs or run the legacy verifier on tokens with mismatched issuer/profile. Route legacy JWT traffic back only if tokens were issued/registered for the legacy profile and the old verifier remains trusted/valid. If clients already received opaque tokens, fallback requires a specific AS/client migration contract; never parse token strings to guess.

### 13.4. Database/schema rollback

If the new RS changed the data model:
 
- Prefer expand-contract schema migrations.
- Keep the old RS able to read the schema during overlap.
- Avoid dual-writes without idempotency/outboxes.
- Reconcile business mutations before rerouting.
- Never roll back schema once the new RS wrote data the old RS cannot understand.
- Separate data-plane rollback from schema rollback; they do not always happen together.

### 13.5. Token revocation during rollback

If a token was revoked during migration, never "unrevoke" it just so the old RS accepts it again. If permissions must be reissued, the AS issues a fresh grant/token per policy. Old positive caches at the old RS must invalidate/expire per contract; rollback must never restore stale cache entries.

### 13.6. Rollback completion evidence

Confirm:
 
- Routes point to the right RS and direct endpoints cannot bypass the gateway.
- Active RS path checks issuer/audience/scope/time properly.
- AS caller registrations/credentials remain valid.
- Revocation freshness and cache TTL meet policy.
- Zero duplicate or lost side effects.
- Traffic/latency/errors returned to baseline.
- New RS remains isolated or disabled per change control.
- Audit records and incident actions are saved.

## 14. Spring Boot: Configuring the New Opaque Resource Server

### 14.1. Basic introspection configuration

Example Spring Boot properties for a new RS using OAuth client authentication with client ID/secret per AS registration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-v2
          client-secret: ${ORDERS_RS_V2_INTROSPECTION_SECRET}
~~~

This example uses a client-credential method supported by the AS. Never commit real secrets to Git. Secrets should come from a secret manager/environment injection with rotation and access auditing.

### 14.2. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
~~~

This snippet illustrates the Servlet stack. Verify method/path matcher order, API-appropriate CSRF/CORS, tenant/object authorization at the business layer, and your Spring Security version. Scope authority mapping must match actual AS introspection responses.

### 14.3. Custom introspector to add controlled policy

A wrapper can validate additional claims or instrument results:

~~~java
@Bean
OpaqueTokenIntrospector observedIntrospector(
        OpaqueTokenIntrospector delegate,
        MeterRegistry registry) {
    return token -> {
        Timer.Sample sample = Timer.start(registry);
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            // Validate required metadata under this RS profile.
            Object issuer = principal.getAttribute("iss");
            if (!"https://auth.example.com".equals(issuer)) {
                throw new BadOpaqueTokenException("Unexpected issuer");
            }
            return principal;
        } finally {
            sample.stop(Timer.builder("orders.introspection")
                .register(registry));
        }
    };
}
~~~

This code is a skeleton; supply imports/exception types for your version. Never log the token parameter. If the delegate caches, wrapper metrics measure delegate results rather than proving fresh AS calls per request. Add separate metrics at the HTTP client/cache boundary when needed.

### 14.4. mTLS for RS→AS introspection

Basic properties do not automatically make the HTTP client present an mTLS certificate. If the AS requires RFC 8705 client auth, configure a custom HTTP client/RestOperations with:
 
- KeyManager using the exact RS client certificate/private key.
- TrustManager trusting only the approved AS CA chain.
- Hostname verification and SNI kept enabled.
- Connection pool/SSLContext reload on certificate rotation.
- AS client registration matching SAN/subject.
- Bounded timeouts and no following untrusted redirects.

Spring Security/Spring Boot API wiring differs by version and HTTP stack (JDK, Apache, Reactor Netty). Custom introspection transport config must be integration-tested with real HTTPS/mTLS in a test realm.

### 14.5. Cache configuration

Do not enable caching merely because AS latency is high. When using a cache:
 
- Positive TTL is short and never exceeds token expiry.
- Cache keys distinguish issuer/resource/caller context.
- Cache never bypasses sender proof or scope/tenant ACLs.
- Invalidation/revocation paths are tested.
- AS outage + cache miss fails closed.
- Cache clears/rollouts use generation/version with no stale resurrection.
- Metrics separate fresh introspection from cache hits.

### 14.6. Separate security chains/issuer profiles

If the same app supports multiple issuers or legacy JWT + new opaque, use trusted route/client configuration or an AuthenticationManagerResolver by registered issuer/profile. Never let untrusted tokens pick introspection URLs, key sources, or verifiers. Verification failure in one profile must never fall back to another profile.

### 14.7. Safe deployment configuration

Separate config layers:
 
~~~text
application.yml            -> non-secret defaults
environment/secret store   -> client secret / key references
deployment config          -> endpoint identity and resource profile
trust bundle               -> approved CA anchors
migration config           -> old/new route cohort and feature flags
~~~

Never use feature flags to disable authentication/scope/audience checks. Flags control only routes/rollouts while both old and new paths uphold all security invariants.

## 15. Data Plane, Control Plane, and Ownership When Moving APIs

### 15.1. Control plane

The control plane includes:
 
- AS client registrations and allowed resources.
- Issuer/audience/scope policies.
- Token issuance profiles and grants/consents.
- Gateway route configurations.
- Service identities/network policies.
- Secrets, certificates, truststores.
- Migration cohorts/feature flags.
- Observability/audit schemas and SLOs.

Control plane changes need approval/versioning/rollback. A new RS may be running, yet must not receive traffic until the control plane grants proper authority.

### 15.2. Data plane

The data plane includes:
 
- Incoming request routing.
- Bearer extraction and introspection.
- Authentication/authorization enforcement.
- Business service/database mutations.
- Event/queue/job execution.
- Cache/revocation decisions.
- Responses and auditing.

A cutover is complete only when control plane and data plane are in sync. A gateway route pointing to the new RS while AS registration lacks caller permissions means migration is not ready.

### 15.3. Database ownership

When transferring data ownership, clarify:
 
- Shared database or migrating to a new database?
- Does the old RS retain write permissions after cutover?
- Can the new RS read consistent data?
- Schema compatibility during overlap?
- Can outboxes/event consumers duplicate?
- Is idempotency present for retries?
- Does rollback need reverse replication or just rerouting?
- Does audit log actor/client/issuer for request traceability?

Do not let two RSs perform authoritative writes to the same resource just because migration uses blue-green.

### 15.4. Background jobs and asynchronous operations

An API request may enqueue a job before cutover that a worker executes afterward. Decide:
 
- Under which service principal does the worker run?
- Is the user token propagated or is a delegated credential needed?
- Does the job revalidate permissions before side effects?
- Which resource audience/scope applies to the worker?
- Are job retries idempotent?
- When a user/grant is revoked, what policy governs pending jobs?

Do not store raw access tokens long-term in queues just so jobs can run after migration. Use delegation/credential patterns designed for asynchronous processing.

### 15.5. Audit continuity

Preserve correlation across old/new RSs:
 
- Keep request/correlation IDs unchanged through the gateway where possible.
- Keep issuer/client identity namespaces clear.
- Record RS deployment/version and policy version.
- Record authn decision, authz decision, and side-effect result separately.
- Never log raw tokens; use restricted token references if needed.
- Separate old/new metrics to see how much traffic migrated.

An AUTHN_ALLOWED event on the old RS and AUTHN_DENIED on the new RS may be policy divergence or differing context; cross-check issuer/audience/scope/route instead of jumping to conclusions from raw counts.

## 16. Observability and Acceptance Gates During Migration

### 16.1. Minimum metrics

| Suggested metric | Meaning |
|---|---|
| rs_requests_total{rs,route,result} | Old/new traffic |
| rs_authentication_decisions_total{rs,result} | Authn allow/deny/unavailable |
| rs_authorization_denials_total{rs,reason} | Scope/audience/tenant/object denials |
| rs_introspection_requests_total{rs,result} | Fresh AS calls |
| rs_introspection_latency_seconds{rs} | AS round-trip |
| rs_introspection_cache_hits_total{rs,result} | Cache behavior |
| rs_introspection_failures_total{rs,reason} | Timeout/TLS/401/5xx/schema |
| rs_revocation_propagation_seconds{rs,region} | AS commit to RS apply/deny |
| rs_active_instances{rs,region} | Expected enforcement population |
| rs_route_traffic_ratio{route,backend} | Gateway cutover |
| rs_business_side_effects_total{rs,operation,result} | Mutation outcomes |
| rs_duplicate_idempotency_total{rs} | Duplicate attempts/blocked writes |

Metric names are suggestions and must be instrumented. Use low-cardinality labels: never raw tokens, tokenRefs, user emails, per-request tenants, or request IDs.

### 16.2. Comparing old/new decisions

Compare by cohort:
 
- Token profile/issuer.
- Resource/audience.
- Route/method.
- Scope requirements.
- Sender-binding requirements.
- Tenant policy version.
- Region/RS version.
- Fresh introspection vs cache results.

Do not compare total 401/403 counts without separating reasons. The new RS may reject more accurately because the old RS lacked audience checks; that is not a reason to relax policy to match the old baseline.

### 16.3. Tracing

Traces should include:
 
- Gateway route/backend and deployment version.
- RS name/version.
- Authn outcome and verifier profile.
- Introspection result class/latency (no raw tokens/responses).
- Authorization decision class.
- Business operation/idempotency result.
- Correlation IDs and policy version.

Never put Authorization headers, opaque tokens, refresh tokens, client secrets, or full principal claims into spans/baggage. Trace sampling does not replace durable security audits.

### 16.4. Cutover gates

Example gates (thresholds determined by service SLO):
 
- Authentication divergence explained.
- Zero unexpected allows for wrong-audience/expired/revoked tokens.
- Zero cross-tenant/object authorization regressions.
- AS introspection latency/errors within budget.
- Revocation freshness within security SLO on both old and new RSs.
- New RS healthy across expected regions.
- Zero duplicate business side effects.
- Rollback route and owner verified.
- Zero remaining unapproved direct access to old/new RS.
- Audit and alert coverage sufficient for investigation.

### 16.5. Missing telemetry is not zero failures

If the new RS fails to emit metrics due to instrumentation errors, you cannot conclude zero auth failures. Dashboards should distinguish:

~~~text
observed_zero_failures
no_traffic
telemetry_missing
unknown_due_to_dependency
~~~

Mark a gate passed only with valid traffic/probe evidence and healthy telemetry.

## 17. Case Study: Migrating Orders API from Old RS to New Opaque-Token RS

### 17.1. Context

A simulated Commerce system has:
 
~~~text
Authorization Server:
  issuer = https://auth.example.com
  token store = authoritative
  introspection = /oauth2/introspect
  revoke = /oauth2/revoke

Old Orders RS:
  deployment = orders-v1
  token profile = legacy JWT
  audience = https://api.example.com/orders
  scope = orders.read, orders.write
  gateway route = /orders -> orders-v1

New Orders RS:
  deployment = orders-v2
  token profile = opaque introspection
  same logical resource initially
  new AS caller registration = orders-rs-v2
  gateway route = canary /orders -> orders-v2
~~~

The goal is migrating implementation to opaque-token verification and subsequently retiring orders-v1. Token/URL/client names are synthetic.

### A. New RS deployed without egress to AS

Orders-v2 runs healthy, yet introspection times out. Cache misses must fail closed. Do not open production routes until network policy/DNS/TLS/AS endpoints work.

### B. RS caller registration lacks introspection permission

TLS to AS succeeds, yet AS returns 403. That is orders-rs-v2's authorization, not an inactive user token. Grant exact caller permissions per resource; never reuse admin credentials.

### C. New RS receives wrong audience

AS returns active=true for a Payments token. Orders-v2 must reject the token due to audience mismatch. Never modify the RS to accept any aud just to reduce canary 401s.

### D. Same logical Orders audience across cluster move

Orders-v2 moves to cluster B while remaining the exact same Orders resource/security boundary. If the AS issuance contract keeps the old audience, old tokens can continue working after introspection and scope/ACL verify. Do not force clients to reissue tokens just because pods/clusters changed.

### E. New resource identifier requires a new audience

Orders-v2 actually splits into a separate Fulfillment resource with its own permissions. AS must issue tokens for Fulfillment and clients must request the new audience/resource. Never retain the old Orders audience just to avoid updating clients.

### F. New RS accepts active tokens without checking scopes

A token with only orders.read calls POST /orders. Orders-v2 must deny. Canary tests checking only 200 GET are insufficient; add route/method authorization tests.

### G. Forged tenant header

Client sends X-Tenant-ID of another tenant. RS-v2 must derive/authorize tenant context from the verified principal and business ACLs, never trusting arbitrary headers. Compare old/new policies to catch regressions.

### H. JWT verifier fails and falls back to opaque

Legacy JWT signature is invalid, and code tries introspecting it as an opaque token. That is an unsafe fallback; profile selection must be explicit, and verification failures never switch verifiers. Reject the token and audit the exact reason.

### I. Opaque token parsed as JWT

New RS tries splitting the token on dots and decoding claims. Opaque tokens have no public structure contract; use introspection. Never infer subject/scope from the token string.

### J. New RS caches active too long

AS revokes T1 while Orders-v2's positive cache has a long TTL; the token continues to be accepted past the freshness SLO. Shorten TTL/invalidate and test propagation; never treat a cache hit as a fresh AS result.

### K. Old and new RSs have different caches

Orders-v2 receives revoke events, orders-v1 does not. 10% traffic still routes to v1 and accepts T1. Migration is incomplete; measure expected RS/route coverage and handle old caches.

### L. Gateway canary sends the same mutation to both RSs

Shadow POST creates two orders. Shadow traffic must be read-only/dry-run or use an idempotency sandbox; never duplicate payment/order side effects.

### M. New RS returns 503 during AS outage

Clients retry POST and create duplicates if mutations are not idempotent. APIs need an error/retry contract, idempotency keys, and business reconciliation. 503 must not be mapped to revoked user token.

### N. Client refresh storm after AS caller 401

Orders-v2 has a wrong client secret/mTLS certificate yet returns invalid_token. Clients refresh continuously. Fix RS caller credentials/error mapping; distinguish upstream dependencies from user tokens.

### O. New issuer does not know old opaque tokens

RS-v2 points to AS-B while token T1 was issued by AS-A. AS-B returns inactive/unknown. Never treat token strings as portable; clients need tokens from the new issuer or a formal migration contract.

### P. Client not yet authorized to request new audience

Client tries the new resource indicator, yet AS denies the grant. That is an expected policy denial; never grant broad scopes/audiences at the AS to "turn migration green." Update valid authorization/consent.

### Q. New gateway route while old direct RS remains public

Attacker calls orders-v1 directly, bypassing the new gateway policy. Close the direct ingress/network path, or ensure the old RS still enforces full policies until retired.

### R. Background worker keeps using old RS

A cron/export worker bypasses the gateway and keeps calling orders-v1 with the old token profile. Inventory jobs/service principals and migrate workers as their own cohort.

### S. Non-backward-compatible data schema

Orders-v2 writes schema that orders-v1 cannot read; route rollback becomes unsafe. Use expand-contract, test compatibility, and decouple schema rollout from traffic cutover.

### T. New RS and old RS both perform authoritative writes

Under blue-green, both receive POSTs and update the database simultaneously. Enforce a single-writer boundary, route ownership, or idempotency/outbox; never rely solely on load balancers to prevent duplicates.

### U. Revoked token finishes inside an in-flight request

T1 passes authn before AS revocation and the transaction commits afterward. Distinguish in-flight policy; for refund/admin mutations, revalidate before commit. Never conclude solely from HTTP response timestamps.

### V. New RS drops mTLS sender proof

T1 is bound to certificate C1 while RS-v2 only checks active:true. Stolen tokens can be replayed. Preserve request-aware certificate/DPoP enforcement.

### W. Warm-up imports old cache entries

Orders-v2 imports positive cache entries from v1 lacking issuer/audience/time metadata. Re-introspect or import under a versioned trusted contract; never accept stale decisions.

### X. New RS lacks observability

Traffic shifted with no metrics/traces. Authn/authorization/revocation behavior cannot be proven. Halt rollout and instrument before expanding.

### Y. Canary passes while small tenant is missed

Random canary misses a tenant with special policies/data residency. Pick cohorts with explicit coverage, test representative tenant classes, and maintain expected inventories.

### Z. Retiring old RS too early

A batch job or partner client still calls orders-v1 after endpoints/credentials are deleted. Drain per observed traffic, communicate deprecation, verify zero callers, then disable and retire. Never leave old endpoints open indefinitely.

### 17.2. Lessons from the case study

- A logical resource can keep its audience across deployment moves; a new security boundary requires a new audience/policy.
- AS caller permissions and user token permissions are two distinct layers.
- Dual-run token formats must never have downgrade fallbacks.
- Caches/revocation must be verified across old RS, new RS, and gateway.
- Data-plane migration must account for background jobs, queues, and side effects.
- Rollback is safe only while the old RS remains a trustworthy enforcement point.
- Missing observability is a reason to stop rollout, not proof of zero bugs.

## 18. Resource Server Migration Test Matrix

All tokens/tenants/clients in tests should be synthetic. Every test must specify expected security outcomes and side-effect behavior; an HTTP status alone is insufficient.

| ID | Group | Scenario | Expectation |
|---|---|---|---|
| M001 | Inventory | Old RS owner/route missing | Discovery gate fails |
| M002 | Inventory | Client has no owner | Migration not approved |
| M003 | Inventory | Logical audience ID unclear | Never infer from hostname |
| M004 | Inventory | Token format unspecified | Do not enable dual mode |
| M005 | Inventory | Background jobs missed | Inventory gate fails |
| M006 | Inventory | Old direct endpoint still public | Cutover gate fails |
| M007 | Contract | Valid issuer, audience, scope | New RS accepts |
| M008 | Contract | Wrong issuer | Reject |
| M009 | Contract | Wrong audience | Reject |
| M010 | Contract | Missing scope | Deny action |
| M011 | Contract | Expired token | Reject |
| M012 | Contract | Revoked token | Reject after freshness boundary |
| M013 | Contract | AS caller forbidden | Verification unavailable |
| M014 | Contract | AS active=false | Reject token |
| M015 | Contract | Malformed active response | Fail closed |
| M016 | Contract | Missing required cnf | Reject bound profile |
| M017 | Contract | Wrong DPoP/mTLS proof | Reject |
| M018 | Contract | Tenant header spoof | Reject unauthorized tenant |
| M019 | Contract | Object owner mismatch | Deny |
| M020 | Contract | Legacy route lacks equivalent policy | No overlap |
| M021 | Introspection | AS HTTP 401 caller auth | Classify RS caller failure |
| M022 | Introspection | AS HTTP 403 caller scope | Classify caller authorization |
| M023 | Introspection | AS timeout | Fail closed on cache miss |
| M024 | Introspection | AS 429 | Bounded retry/backoff |
| M025 | Introspection | AS 5xx | Verification unavailable |
| M026 | Introspection | TLS hostname mismatch | Reject, no trust bypass |
| M027 | Introspection | Redirect to untrusted origin | No token/secret forwarding |
| M028 | Introspection | Slow response past deadline | Fail closed |
| M029 | Introspection | Duplicate concurrent cache misses | Controlled request coalescing |
| M030 | Introspection | Response active as string | Schema reject |
| M031 | Cache | Positive TTL exceeds token exp | Test fails |
| M032 | Cache | Sliding TTL extends token indefinitely | Test fails |
| M033 | Cache | Same token across different issuers | Cache isolation |
| M034 | Cache | Same token across resource contexts | Cache context isolation |
| M035 | Cache | Old RS revoked cache not invalidated | Migration gate fails |
| M036 | Cache | New RS warm-up stale | Re-introspect/fence |
| M037 | Cache | AS outage + cache miss | Fail closed |
| M038 | Cache | AS outage + approved positive hit | Only within hard TTL policy |
| M039 | Cache | Revocation during old/new overlap | Both RSs enforce freshness |
| M040 | Cache | Stale loader after invalidation | No positive resurrection |
| M041 | Token format | Valid legacy JWT on legacy profile | Legacy verifier only |
| M042 | Token format | Invalid JWT signature | Reject, no opaque fallback |
| M043 | Token format | Opaque token on opaque profile | Introspection |
| M044 | Token format | Opaque token sent to JWT-only route | Reject |
| M045 | Token format | Unknown token profile | Reject |
| M046 | Token format | New RS falls back to legacy verifier | Test fails |
| M047 | Token format | Old JWT traffic after retirement | Reject/deprecation behavior |
| M048 | Token format | New opaque traffic reaches old RS | Only if explicit support exists |
| M049 | Audience | Same logical Orders audience, new cluster | Reuse only under contract |
| M050 | Audience | New Fulfillment resource | New audience required |
| M051 | Audience | AS issues wrong aud | New RS rejects |
| M052 | Audience | Client requests unauthorized resource | AS denies |
| M053 | Issuer | AS-A token sent to AS-B | Reject absent migration contract |
| M054 | Issuer | New issuer allowlist missing | Readiness/cutover fails |
| M055 | Issuer | Two issuers share same subject | Separate namespaces |
| M056 | Scope | Scope renamed without mapping | Explicit migration required |
| M057 | Scope | Legacy broader scope accepted by new RS | Least privilege review |
| M058 | Scope | Route method scope mismatch | Deny |
| M059 | Client | Old client not upgraded | Keep cohort on supported route or deny per deadline |
| M060 | Client | Refresh token used by wrong client | AS rejects |
| M061 | Client | New audience requested without grant | AS denies |
| M062 | Client | Client retries mutation after 503 | Idempotency prevents duplicates |
| M063 | Client | Partner still uses old URL | Deprecation/traffic observed |
| M064 | Client | Mobile client caches old endpoint | Compatibility window verified |
| M065 | Gateway | Canary route to new RS | Selected cohort only |
| M066 | Gateway | Direct old RS access | Block or enforce same policy |
| M067 | Gateway | Direct new RS access bypasses auth | Block |
| M068 | Gateway | X-User/X-Tenant header spoof | Strip/ignore unless trusted |
| M069 | Gateway | TLS termination hides client cert | Trusted proof delegation tested |
| M070 | Gateway | DNS old backend persists | Route telemetry catches |
| M071 | Gateway | Route config rollback | Right backend and security |
| M072 | Gateway | Redirect changes host | No credential forwarding |
| M073 | Data | Old/new both process POST | Single writer/idempotency |
| M074 | Data | Shadow request writes database | Test fails |
| M075 | Data | Queue job executes after cutover | New principal/policy correct |
| M076 | Data | Old background consumer remains | Inventory/drain gate |
| M077 | Data | Schema incompatible with old RS | Rollback plan tested |
| M078 | Data | Duplicate event/outbox | Idempotent processing |
| M079 | Data | Payment action after authn deny | Zero side effects |
| M080 | Data | Export job runs after revoke | Reauthorize per policy |
| M081 | Revocation | AS revoke before canary | New RS rejects |
| M082 | Revocation | AS revoke during dual-run | Old and new freshness enforced |
| M083 | Revocation | Gateway session cache stale | Invalidate/expire |
| M084 | Revocation | Missing RS ack | Unknown/overdue, not success |
| M085 | Revocation | In-flight request before commit | Apply documented policy |
| M086 | Revocation | Rollback after revoke | Never resurrect token |
| M087 | Sender proof | T1 bound C1, request C1 | Accept if all policy passes |
| M088 | Sender proof | T1 bound C1, request C2 | Reject |
| M089 | Sender proof | Cache hit with no proof | Reject |
| M090 | Sender proof | Gateway forwarded header spoof | Reject |
| M091 | Observability | Old/new metrics missing | Stop rollout |
| M092 | Observability | 401/403 reasons conflated | Test fails |
| M093 | Observability | Raw token in logs | Redaction test fails |
| M094 | Observability | TokenRef in metric labels | Privacy/cardinality fails |
| M095 | Observability | Missing region inventory | Coverage gate fails |
| M096 | Observability | p99 excludes missing RS | SLO not green |
| M097 | Observability | Trace sampled only | No claim of zero unauthorized allows |
| M098 | Observability | Old traffic persists | Do not retire old RS |
| M099 | Observability | Business side effects uncorrelated | Audit gate fails |
| M100 | Positive control | Valid T2 on new RS and old unrelated token remains valid | Correct behavior, no blanket deny |

### 18.1. Test tiers

| Tier | Content |
|---|---|
| Unit | Scope/audience mapper, issuer registry, token profile selection, error mapping |
| AS integration | RFC 7662, client registration, caller privileges, synthetic token profiles |
| Spring Security integration | Bearer filter, opaque introspector, authorization rules, 401/403 |
| HTTPS/mTLS integration | Truststore, hostname, client auth, sender-binding |
| Gateway integration | Routes, header stripping, direct access, canary, and rollback |
| Data integration | Single writer, schema compatibility, idempotency, queues |
| Multi-region | AS replicas, caches, revocation freshness, route/telemetry coverage |
| Security regression | No downgrade, no fail-open, no cross-tenant access |
| Load/chaos | AS latency/outages, cache stampedes, pool saturation, broker failures |

### 18.2. Positive and negative controls

~~~text
Before migration:
  Valid old-profile token -> old RS allows according to policy.

Canary:
  Valid new opaque token -> new RS allows.
  Wrong audience/expired/revoked token -> new RS denies.
  Unrelated valid token -> still succeeds at its intended RS.

After cutover:
  New route -> new RS only.
  Old route -> drained/blocked.
  Direct old/new endpoint -> cannot bypass security.
~~~

If every request returns 503 because the AS mock is down, negative tests can pass falsely. You must have valid positive controls, expected side effects, and actual HTTPS/introspection integration.

### 18.3. Release gate

Do not advance phases when:
 
- There is unexplained old/new authz divergence.
- New RS accepts tokens with wrong audience/issuer/scope.
- Revocation lag exceeds SLO on any eligible RS/region.
- Direct endpoint bypasses or unidentified old-route traffic exist.
- Duplicate business side effects occur.
- AS caller credentials or TLS trust are unstable.
- Observability lacks traffic/coverage evidence.

## 19. Incident Runbook When Resource Server Migration Fails

### 19.1. Incident triggers

- New RS accepts tokens with wrong issuer/audience/scope or revoked tokens.
- AS introspection timeouts/401/403/5xx breach SLO.
- Old RS and new RS produce unexplained differing authorization decisions.
- Old/new direct endpoints can bypass the gateway.
- Cross-tenant/object access or duplicate business side effects occur.
- Revocation/cache freshness fails in a region.
- Clients/workers still call the old RS past deprecation deadline.
- Token format fallback/downgrade is detected.
- Logs/traces contain raw tokens, secrets, or PII.
- Rollback is blocked because schema/data ownership changed.

### 19.2. Triage sequence

~~~text
1. Freeze traffic expansion; preserve current routing and audit evidence.
2. Identify client cohort, tenant, region, route and RS version.
3. Classify authentication vs authorization vs AS dependency failure.
4. Check issuer, audience, scope, token profile and sender proof.
5. Inspect AS caller registration/credentials and introspection health.
6. Compare old/new policy version and decisions for synthetic test cases.
7. Inspect cache TTL, revocation state, invalidation and AS replicas.
8. Check gateway route, direct ingress and forwarded headers.
9. Identify business side effects, queue jobs and duplicate mutations.
10. Decide safe rollback or fail-closed containment.
11. Reconcile database/events/jobs before changing route.
12. Validate using synthetic positive/negative controls.
13. Resume canary only after owners approve and gates pass.
14. Record impacted clients/tenants/tokens and remaining evidence gaps.
~~~

### 19.3. Symptom triage

| Symptom | First area to investigate |
|---|---|
| AS HTTP 401 | RS caller credentials/certificate |
| AS HTTP 403 | RS caller introspection permissions |
| AS active=false | Token inactive/unknown in caller context |
| AS active=true, RS denies | Audience/scope/time/sender/tenant policy |
| RS allows, AS says inactive | Stale cache, wrong issuer, race, wrong token correlation |
| Old RS allows, new RS denies | Compare policy/freshness; do not assume new RS is wrong |
| New RS allows, old RS denies | Check new RS bypass/missing enforcement |
| All new RS 503 | AS dependency, network, TLS, caller credentials |
| Only one region fails | Trust/config/cache/AS replica/route drift |
| POST duplicated | Dual routing, retries, shadow side effects, idempotency |
| No old traffic metric | Telemetry missing vs truly drained |
| User gets 401 after AS caller secret rotation | RS-AS caller config, not necessarily user token |

### 19.4. Containment

Depending on severity and owner approval:
 
- Stop canary/traffic expansion.
- Disable unsafe routes or direct endpoints.
- Keep authentication/authorization fail closed.
- Temporarily disable high-risk mutation routes if enforcement is uncertain.
- Revoke affected tokens/grants via AS if compromise requires it.
- Invalidate old/new positive caches and verify propagation.
- Restore old RS only if its policy/data state remains safe.
- Disable duplicate workers/consumers and reconcile side effects.
- Rotate leaked RS caller credentials/keys.
- Never relax audience/scope/tenant checks to reduce errors.

### 19.5. What NOT to do during firefighting

- Map AS timeout/401 caller failures to active tokens.
- Fall back from JWT failure to opaque introspection.
- Skip audience/scope checks so canary passes.
- Re-enable revoked tokens/cache entries.
- Open a direct old RS path bypassing authentication.
- Paste raw production tokens into chat/logs/tickets.
- Let shadow requests write business data.
- Route the same mutation to old and new RSs without idempotency.
- Roll back to the old RS if it has a known security vulnerability.
- Disable TLS hostname validation or use trust-all.

### 19.6. Incident closure criteria

1. Root cause and affected scope identified.
2. Old/new RS policies correct with no bypass routes.
3. AS caller authentication/authorization working.
4. Token issuer/audience/scope/sender proofs enforced.
5. Revocation freshness/coverage within SLO.
6. Database/queue/payment/export side effects reconciled.
7. Client cohorts and background jobs have right routes/credentials.
8. Logs/metrics/traces scrubbed of sensitive data.
9. Tests/alerts/runbooks have regression coverage.
10. Owners and deadlines assigned for any remaining remediation.

## 20. Production Checklist for Resource Server Migration

### 20.1. Discovery and contract

1. **Scope:** Exact deployment/implementation/resource/issuer/token migration identified?
2. **Owners:** Owners assigned for AS, old RS, new RS, gateway, data, and clients?
3. **Inventory:** All routes, clients, jobs, partners, regions listed?
4. **Logical resource:** Audience is a durable resource ID, not a temporary hostname?
5. **Issuer:** Trusted issuer allowlist and endpoint mapping defined?
6. **Token profile:** Legacy JWT/opaque/mTLS/DPoP profiles distinguished?
7. **Scope:** Every route/method has clear required scopes?
8. **Tenant:** Tenant/object ACLs snapshotted/tested?
9. **Data ownership:** Single writer and side-effect owner defined?
10. **Baseline:** Traffic, latency, authz, cache, revocation, and errors measured?
11. **Threat model:** Downgrade, direct routes, stale cache, token leakage reviewed?
12. **Approval:** Change, rollback owner, and acceptance criteria signed off?

### 20.2. New Resource Server readiness

13. **AS registration:** Dedicated/least-privilege RS caller identity?
14. **Introspection:** Fixed/trusted endpoint, right issuer?
15. **TLS:** CA/hostname verification, egress, and secret handling?
16. **mTLS:** If required, caller cert/registration tested?
17. **Schema:** active Boolean, audience/scope/expiry/cnf parsed safely?
18. **Errors:** 401/403/429/5xx/timeout/TLS/schema distinguished?
19. **Fail closed:** Cache miss + AS outage creates no principal?
20. **Cache:** Hard TTL, cache key context, invalidation, no stale resurrection?
21. **Revocation:** Old/new RS both meet freshness contract?
22. **Sender proof:** DPoP/mTLS checks preserved?
23. **Authorization:** Tenant/object/business ACLs do not rely on controller omission?
24. **Logging:** Raw tokens/client secrets never logged?
25. **Observability:** Metrics, traces, audits, and alerts ready before canary?
26. **Capacity:** AS load, connection pools, rate limits/load tests done?
27. **Readiness:** RS takes no traffic before security dependencies are ready?

### 20.3. Client/token migration

28. **Cohorts:** Clients classified by owner/criticality?
29. **Audience reuse:** Audience kept only when logical resource/security boundary is unchanged?
30. **Audience change:** AS authorized token issuance and client re-requests?
31. **Issuer change:** Issuer/token overlap/reissue plan exists?
32. **Format:** JWT/opaque dual profile never falls back on validation failure?
33. **Refresh:** Refresh token/grant policy preserved properly?
34. **Partner:** External clients have notice/support window?
35. **Mobile/web:** DNS/base URL/cache behavior tested?
36. **Background:** Batch jobs/cron/queues migrated?
37. **Legacy deadline:** Old tokens/routes/verifiers have deprecation dates?
38. **Positive control:** Valid tokens still work at the intended resource?
39. **Negative control:** Wrong-audience/expired/revoked tokens denied?

### 20.4. Routing and data plane

40. **New route:** New RS private/internal until security is ready?
41. **Canary:** Cohort/tenant/region defined?
42. **Direct access:** Old/new direct endpoints blocked or enforced equivalently?
43. **Gateway:** Header stripping/forwarding trust accurate?
44. **DNS:** Connection pools/proxies/clients caching old endpoints accounted for?
45. **Shadow:** Zero duplicate business side effects?
46. **Single writer:** No two authoritative mutation paths?
47. **Idempotency:** Retries/dual deliveries do not duplicate?
48. **Schema:** Expand-contract/backward compatible?
49. **Queue:** Job authorization/revalidation after cutover?
50. **Drain:** In-flight requests drained within bounds?
51. **Retirement:** Old routes, credentials, verifiers, and deployments have decommission plans?

### 20.5. Rollout, rollback, and observability

52. **Phase gates:** Discovery/build/test/canary/expand/drain defined?
53. **Traffic ramp:** Percentages grow based on signals, not timers alone?
54. **Divergence:** Old/new authn/authz decisions compared per cohort?
55. **SLO:** Introspection latency/errors/revocation freshness within budget?
56. **Coverage:** Expected RS instances/regions emit telemetry?
57. **Missing data:** Missing telemetry never treated as zero failures?
58. **Business:** Side effects/duplicate writes monitored?
59. **Rollback:** Old RS still secure/healthy and schema compatible?
60. **Token state:** Rollback never resurrects revoked tokens?
61. **Audit:** Policy version, RS version, operation/correlation IDs?
62. **Incident:** Runbook/owners/on-call ready?
63. **Privacy:** Zero raw tokens/PII/secrets in logs/traces/metrics?
64. **Close old route:** Evidence of zero residual callers/traffic?
65. **Acceptance:** Final sign-off after observation window?

### 20.6. Maturity levels

| Level | Evidence |
|---|---|
| Insufficient | New RS runs, yet lacks contract/inventory |
| Basic | Issuer/audience/scope/introspection and gateway routes correct |
| Capable | Canary/rollback/cache/revocation tests, client cohort migration |
| Good | Multi-region coverage, side-effect/idempotency, audit and SLO |
| Production-ready | Old RS retired, secrets/verifiers/routes cleaned, incident readiness and evidence complete |

This checklist is an educational review framework; organizations must add thresholds/approvals per risk and compliance.

## 21. Lab: Migrating Orders Resource Server from JWT to Opaque Token

### 21.1. Lab objective

In an isolated staging/test environment, migrate a logical Orders API from an old RS verifying JWTs to a new RS using opaque-token introspection. Keep the same logical audience in the first lab to isolate the implementation change; the extended lab changes audience/issuer to test re-issuance.

Environment includes:
 
- Test AS realm supporting legacy JWTs and opaque tokens per profile.
- Old RS (orders-v1) verifying JWTs per issuer/audience/key policy.
- New RS (orders-v2) introspecting opaque tokens.
- Gateway with canary routing.
- Synthetic clients/Tenants and fake/sandbox business data.
- Metrics/audits for routes, authentication, authorization, side effects, and revocation.
 
Never use production credentials/tokens/PII. The lab is a hands-on guide; it does not run deploys/tests on the learner's behalf.

### 21.2. Fixtures

~~~text
Issuer: https://auth.test.local
Logical audience: https://api.test.local/orders
Legacy token: JWT-L1, signed by test issuer, active in test profile
New token: OPAQUE-O1, active in AS token store
Scopes: orders.read, orders.write
Old RS: orders-v1, JWT verifier
New RS: orders-v2, OpaqueTokenIntrospector
AS caller: orders-rs-v2, least-privilege introspection permission
Gateway: 0% canary initially
Cache: positive TTL 2 seconds for deterministic lab only
~~~

A 2-second TTL is a test value, not a production recommendation. Use fake clocks/tickers and controlled test fixtures.

### 21.3. Phase A — Baseline

1. Call GET Orders with JWT-L1 to orders-v1, verify 200.
2. Call POST with a token having only orders.read, verify deny.
3. Call the resource with a wrong-audience token, verify reject.
4. Record baseline routes, latency, authn/authz outcomes.
5. Confirm business side effects occur only once.
6. Record old RS version/policy version and AS issuer/audience.

### 21.4. Phase B — Build and validate new RS

1. Deploy orders-v2 privately (not public).
2. Configure trusted AS issuer/introspection endpoint.
3. Register orders-rs-v2 with permission to introspect Orders tokens.
4. Configure TLS/mTLS/secret handling matching the AS profile.
5. Add issuer/audience/scope/tenant authorization.
6. Add cache hard TTL, revocation handling, and fail-closed policy.
7. Add metric/audit redaction.
8. Test OPAQUE-O1 positive and inactive/wrong-aud/missing-scope negative cases.
9. Test AS timeout/401/403/TLS/schema errors.
10. Test sender-binding if required by the token profile.

### 21.5. Phase C — Dual-profile and canary

~~~text
Legacy JWT-L1 -> explicit legacy verifier -> orders-v1
Opaque O1     -> introspection -> orders-v2
Gateway canary cohort -> orders-v2
Other traffic          -> orders-v1
~~~

Each token profile has its own verifier and fails closed. Never try another verifier after one profile verification fails. Never send production JWTs/tokens to an unauthorized shadow environment.

### 21.6. Phase D — Compare behavior

Compare by synthetic client/cohort:
 
- Valid issuer/audience/scope.
- Expired/revoked tokens.
- Wrong audience.
- Missing scope.
- Tenant/object ACLs.
- Sender-bound proofs.
- AS dependency outages.
- Cache hits/misses and revocation lag.
- Business side effects/idempotency.
 
If the new RS denies more than the old RS, determine whether it is a bug or improved policy enforcement. Never relax policy just to match baseline 401/403 counts.

### 21.7. Phase E — Revoking tokens during overlap

1. Send OPAQUE-O1 to orders-v2, verify positive.
2. AS revokes O1.
3. Observe AS state/outbox/events if using event-driven invalidation.
4. Verify cache/deny at orders-v2.
5. If the old RS still has a corresponding token profile, check the old path per contract.
6. Probe gateway and authorized direct endpoints.
7. Record AS commit, RS cache apply, first observed deny, and coverage.
8. Confirm zero unauthorized business mutations after the freshness boundary.

### 21.8. Phase F — Expand and retire old RS

1. Increase canary per defined gates.
2. Migrate clients to the opaque token profile.
3. Confirm legacy JWT traffic drops cohort by cohort.
4. Stop new requests to orders-v1.
5. Drain in-flight/background jobs.
6. Reconcile queues/DB writes/idempotency.
7. Close old routes/direct endpoints.
8. Retire legacy verifiers, signing-key dependencies, and old caller credentials.
9. Verify zero old traffic during the observation window.
10. Retain audit/change evidence per retention policy.

### 21.9. Extended lab: new audience

Change the logical resource to Fulfillment:
 
~~~text
Old token: JWT-L1 aud=Orders
New token: OPAQUE-O2 aud=Fulfillment
Client requests new resource under AS authorization.
Fulfillment RS accepts O2 with required scope.
Orders RS rejects O2 unless separately authorized.
~~~

Do not merely edit the audience string in RS config. The AS must issue tokens for the right resource, clients must be authorized to request that token, and API/data boundaries must align.

### 21.10. Extended lab: new issuer

If moving to AS-B:
 
- Configure trusted issuer B, TLS, and introspection endpoint.
- Register RS caller with AS-B.
- Client obtains tokens from AS-B.
- Validate old/new issuer overlap policy.
- Revoke/expire old tokens via AS-A as appropriate.
- Do not assume AS-B knows opaque tokens from AS-A.
- Test old issuer rejected after retirement.
 
Without a token-state migration contract, never copy raw token strings between AS-A and AS-B.

### 21.11. Lab acceptance rubric

| Criterion | Passes when |
|---|---|
| Inventory | Old/new RS, routes, clients, audiences, jobs documented |
| Security contract | Issuer/audience/scope/tenant rules correct |
| Introspection | AS caller identity and TLS correct |
| Token profile | JWT/opaque verifier paths explicit, no fallback |
| Cache/revocation | Hard TTL and deny freshness meet lab policy |
| Routing | Canary/rollback and direct-access controls |
| Data | No duplicate side effects, single writer/idempotency |
| Observability | Old/new traffic and decisions distinguishable |
| Privacy | No raw tokens/secrets in telemetry |
| Retirement | Old routes/verifiers/credentials removed safely |

### 21.12. Self-assessment questions

- When moving clusters while the logical resource stays unchanged, why can audience be kept?
- When the security boundary changes, why must the AS issue new tokens?
- Can an opaque token be copied from the old RS to the new RS?
- Why must a failed JWT verification never fall back to opaque introspection?
- How does an RS caller 401 with the AS differ from an inactive user token?
- If the new RS caches a positive token while the AS revoked it, where is the freshness boundary?
- Why does 100% gateway routing not prove the direct endpoint is closed?
- During dual-run, how do you prevent two RSs from both creating orders/payments?
- During rollback, why must you never un-revoke a token?
- What proves the old RS is truly retired?

## 22. Conclusion: Moving the Enforcement Point While Preserving the Security Contract

Migrating a Resource Server changes the enforcement point and sometimes changes the token verification model as well. With opaque access tokens, the new RS depends on AS introspection, caller identity, TLS/network, cache freshness, and revocation behavior. Migration must address both the token contract and gateway/data ownership, clients, and background workloads.

Core principles:

1. **Identify exactly what is migrating:** deployment, API ownership, resource/audience, issuer, or token format; never bundle disparate changes into one ambiguous cutover.
2. **Preserve logical resource identity when truly unchanged:** changing pods/clusters does not automatically require new tokens; changing resources/security boundaries generally requires new audiences and issuance.
3. **Never copy opaque tokens across ASs:** token state belongs to the authoritative issuer; never alter metadata locally or assume a new AS knows old tokens.
4. **Configure dedicated RS callers:** introspection permissions, TLS/mTLS, endpoint allowlists, and secret rotation following least privilege.
5. **No verifier downgrades:** JWT and opaque have distinct verification methods; verification failure must never try another profile to let requests pass.
6. **Keep full authorization:** issuer, audience, expiry, scope, sender proof, tenant/object ACLs, and business policies must still be enforced.
7. **Check cache/revocation on both old and new RSs:** overlap has two enforcement points, not one; measure coverage and missing evidence.
8. **Migrate clients by cohort:** audience/issuer/token format/refresh changes may require clients to reissue tokens or consent.
9. **Protect gateways and direct routes:** never leave old endpoints as post-cutover bypasses; never dual-run non-idempotent business mutations.
10. **Gate rollouts and rollbacks:** blue-green/strangler/canary, side-effect reconciliation, schema compatibility, and old RS security readiness.
11. **Observability before traffic:** metrics, traces, audits, probes, revocation SLOs, and missing-telemetry alerts must be ready.
12. **Retire thoroughly:** drain routes/jobs, revoke old credentials, remove legacy verifiers/configs, and prove zero remaining traffic.

A verifiable migration flow:

~~~text
Discover old RS, clients, AS and logical resource
  -> Define issuer/audience/scope/token-profile contract
  -> Build new RS with trusted introspection caller
  -> Validate TLS, active/inactive, authorization and cache behavior
  -> Canary with explicit client/tenant/region cohort
  -> Compare decisions, revocation and business side effects
  -> Expand traffic behind acceptance gates
  -> Drain old routes and background jobs
  -> Retire old verifier, credentials and deployment
  -> Verify no residual traffic and preserve audit evidence
~~~

**The key question is not merely "Is the new RS running?", but "Which enforcement point receives every request, which exact issuer/resource/token profile and permissions does it verify, and do we have proof that the old path has been safely retired?"**

## Standards and References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection, active flag, caller permissions, and response metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke endpoint and token/grant revocation behavior.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, client, resource owner, grants, and token issuance.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling and error semantics.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations and token theft mitigation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting and audience-related token requests.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP-bound tokens and request proof.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque-token configuration and introspector behavior.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): legacy JWT validation configuration for coexistence/migration.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): request authorization and authority mapping.
- [Spring Boot — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/security/oauth2.html): Boot security configuration.
- [Spring Framework — HTTP Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/WebClient and HTTP integration.
- [Micrometer — Reference Documentation](https://docs.micrometer.io/micrometer/reference/): counters, timers, histograms, and tag cardinality.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): traces, spans, links, and sampling.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization remains necessary after authentication.
- [OWASP API Security — Broken Authentication](https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/): API authentication design and risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive-data exclusion and secure event logging.
- [Google SRE Book — Release Engineering](https://sre.google/sre-book/release-engineering/): staged releases, rollout safety, and operational practices.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): service monitoring, signals, and alert design.
