# Evaluating JWT Choices Against Immediate Permission-Change Requirements

## 1. Exercise Objectives

In this lesson, you will evaluate a system currently using self-contained JSON Web Token (JWT) access tokens, then address a new business requirement: when an administrator revokes a user's permission, all subsequent requests must lose that permission nearly immediately.

You will compare implementation approaches, quantify revocation latency, select a model matching the risk profile, and design tests proving the system truly satisfies the requirement. The focus is on architectural decisions and operational contracts, independent of programming language or framework.

After this exercise, you should be able to:

1. Distinguish token authentication from current authorization decisions.
2. Explain why offline-verified self-contained JWTs do not automatically recognize recently changed permissions.
3. Translate "immediate" into a Service Level Objective (SLO) with explicit timing bounds and scope.
4. Compare short token lifetimes, `jti` denylists, authorization versions, introspection, and cache invalidation.
5. Design a hybrid model combining JWT signature verification with online state checks.
6. Handle caching, replication, network partitions, retries, and in-flight requests.
7. Write pseudocode, decision matrices, test plans, and runbooks for permission changes.

## 2. Business Scenario

An e-commerce system has an Identity Service issuing JWT access tokens and an Orders API verifying tokens locally using cached public keys.

Tokens contain information such as subject, audience, expiration, and scope. Users have permissions to read orders and create orders. Administrators can lock accounts or revoke order-creation permissions.

Initial requirements:

- Access tokens have a 15-minute lifetime.
- Orders API verifies signatures and claims locally.
- Do not call the Identity Service on every request.
- Permissions inside the token determine endpoint scopes.

New requirement:

> When an administrator revokes a user's order-creation permission, new order-creation requests must be denied within 2 seconds after the permission change is successfully committed.

This requirement introduces an architectural shift. An already-issued token is a snapshot of state at issuance time. If the Orders API checks only signature, issuer, audience, and expiration, it does not know that a scope inside the token was subsequently revoked.

## 3. Distinguishing Authentication from Current Authorization

Two questions must be answered separately:

**Authentication / token validation:** Was the token issued by a trusted issuer, intended for this API, still valid, and compliant with the profile?

**Authorization:** At the moment the request executes, is the principal still allowed to perform the action on the specific resource?

JWT signatures verify integrity and signing origin under a trusted key. They do not automatically synchronize updated permission state from the Identity Service to resource servers.

Example token issued at 10:00:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-482",
  "aud": "https://api.orders.example.com",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "token-7f31",
  "scope": "orders:read orders:write"
}
~~~

At 10:03, the administrator revokes `orders:write`. The token signature remains valid, `exp` remains in the future, and the payload still contains the old scope. If the API checks only the token, it may still allow creating orders.

This is not a bug in JWT cryptography. It is a direct consequence of self-contained tokens verified without querying external state.

### 3.1. JWT Does Not Force a System to Be Stateless

JWT is a format for representing claims. A system can:

- Verify JWTs completely locally.
- Verify signatures locally, then check authorization state online.
- Call introspection to ask whether the token remains active.
- Combine JWTs with session versions, authorization versions, or denylists.

Thus, the architectural question is not simply "JWT vs. sessions." The real question is where resource servers obtain current permission state, what consistency level is guaranteed, and how failures to reach state are handled.

## 4. Translating "Immediate" into a Measurable SLO

No distributed system should use the word "immediate" without defining start points, end points, and acceptable tolerances.

In this exercise, use the illustrative SLO:

~~~text
Permission revocation SLO:
  Start:
    authoritative permission change is committed successfully

  End:
    every new protected request evaluated after the SLO deadline
    is denied when it depends on the revoked permission

  Maximum propagation time:
    2 seconds

  Measurement:
    p99 <= 2 seconds
    no request admitted using stale permission after the deadline
~~~

This threshold is illustrative. Real systems must choose SLOs based on sensitivity, load, topology, and operational capabilities.

The two measurement lines carry different meanings: `p99` is a statistical goal for propagation latency; admitting zero stale-permission requests after the deadline is a hard security invariant. If an organization commits only to `p99`, it must disclose that a small percentage of requests can exceed 2 seconds and must not present that commitment as an absolute guarantee.

### 4.1. Which Milestones Must Be Defined?

| Milestone | Meaning |
| --- | --- |
| T0 | Permission change is committed at the authoritative data source |
| T1 | Change event is emitted |
| T2 | Resource server nodes receive and apply invalidation |
| T3 | Stale caches or authorization snapshots are no longer used |
| T4 | New requests are evaluated against the new state |

Actual revocation latency is `T4 - T0`. Measuring only event publication time or admin API response time is insufficient.

### 4.2. Defining Request Scope

The contract must clarify:

- Are requests started after T0 allowed to use stale permissions during the propagation window?
- Are requests arriving after T0 but before the deadline allowed, or must they be denied immediately upon data-source commit?
- Can requests authorized before T0 that commit side effects after T0 complete?
- Does the SLO apply to all endpoints or only sensitive actions?
- Does the SLO apply across all regions, replicas, and workers or a single cluster?

If the requirement is that zero requests may be admitted after T0, that is stricter than a 2-second SLO. It requires a synchronous authorization point with matching consistency, potentially trading higher latency or lower availability.

## 5. Baseline: Self-Contained JWT with Expiration

The current approach verifies signatures and claims locally only. Permissions in the token hold until the token expires.

### 5.1. How It Works

1. Issuer authenticates the user and issues an access token.
2. Token contains scopes granted at issuance time.
3. Orders API retrieves public keys from the JWKS cache.
4. API verifies signature, issuer, audience, token type, and timestamps.
5. API reads verified scopes and performs authorization.
6. No lookup of current permission state occurs.

### 5.2. Revocation Latency

If an access token has 15 minutes remaining, revoked permissions may continue to be used for nearly the remaining 15 minutes. Clock skew and expiration rules can make the effective window slightly longer.

Setting shorter token TTLs shrinks the risk window, but does not achieve immediate revocation.

| Token Lifetime | Approximate Maximum Stale Permission Window |
| --- | --- |
| 15 minutes | Nearly 15 minutes |
| 5 minutes | Nearly 5 minutes |
| 1 minute | Nearly 1 minute |
| 30 seconds | Nearly 30 seconds |

These estimates assume a token was issued right before permissions changed. Clock skew and verifier time-acceptance rules must also be added.

### 5.3. Pros and Cons

**Pros**

- No central state required per request.
- Predictable, low verification latency.
- Resource servers keep operating during brief issuer outages as long as key caches remain valid.
- Easy horizontal scaling with local-only verification.

**Limitations**

- Fails a 2-second SLO if token lifetime is significantly longer.
- Issued tokens retain stale permissions until expiration.
- Shortening TTLs increases refresh frequency and issuer load.
- Does not immediately address account locks or session revocations unless APIs check state.

**Conclusion:** Expiration alone does not meet the new requirement. It works when the business accepts a revocation window equal to remaining token lifetime.

## 6. Option A: Denylist by `jti`

The issuer assigns each token a unique `jti`. When a token must be revoked, the system records that `jti` in a state store; resource servers check the denylist before admitting requests.

### 6.1. How It Works

1. Verify the JWT signature and all claims.
2. Extract `jti` from verified claims.
3. Look up revocation status namespaced by `issuer + jti`.
4. If a revocation marker exists, reject the token.
5. If absent, proceed to authorization.

Never query the denylist using an unverified `jti`. Attackers could craft tokens with arbitrary `jti` values to induce load or collide across namespaces.

### 6.2. Marker Lifecycle

Markers must persist until the token can no longer be accepted by any verifier. Retention duration must account for:

- Token `exp`.
- Permitted clock skew.
- Clock differences across nodes.
- Cache or replication delays.
- Verifier expiration rules.

A hash/fingerprint of the token identifier can be stored instead of the raw JWT. Storing full bearer tokens in the denylist is unnecessary.

### 6.3. Pros and Cons

| Criterion | Evaluation |
| --- | --- |
| Revoking a single token | Well suited |
| Revoking all tokens of a user | Requires enumerating tokens or adding subject/session state |
| Latency | Adds state lookup |
| Availability | Depends on denylist store |
| Scalability | Requires partitioning, TTLs, and growth controls |
| Consistency | Must ensure committed markers become visible to all verifiers within SLO |

`jti` denylists suit targeted token revocation, but are inefficient if every permission change must invalidate thousands of tokens belonging to the same subject.

### 6.4. Items to Test

- Marker commits successfully before the admin API reports completion.
- All resource servers observe the marker within the SLO.
- Marker TTL does not expire before the token's acceptance window closes.
- Two concurrent requests do not slip through right as the marker commits.
- Store outages never convert `unknown` state into "not revoked".

## 7. Option B: Authorization Version or Session Version

Instead of revoking individual tokens, the issuer embeds a state version in the token. When a subject's or session's permissions change, the system increments the version at the authoritative source. Resource servers compare the token's version against the current version.

### 7.1. Example

Token issued with:

~~~json
{
  "sub": "user-482",
  "authz_ver": 12,
  "scope": "orders:read orders:write",
  "exp": 1893456900
}
~~~

When an admin revokes `orders:write`, the system updates the subject's authorization state:

~~~text
user-482:
  authz_ver: 13
  scopes:
    - orders:read
~~~

The next request carries a token with `authz_ver = 12`. The resource server reads current version `13` and rejects the stale token or requires re-issuance per policy.

`authz_ver` is a contract-defined custom claim, not a registered JWT claim. In multi-issuer/consumer environments, use collision-resistant namespaced claim names or URIs; lock down data types, version scope, and transition semantics.

### 7.2. Choosing Version Scope

Different scopes can be used:

| Version Scope | Effect |
| --- | --- |
| Subject authorization version | Invalidates old subject tokens when user permissions change |
| Session version | Revokes tokens of one session or device |
| Client version | Invalidates tokens of a specific client |
| Tenant/policy version | Refreshes tokens or policies when tenant configuration changes |

Do not use a single global version where one user's minor change invalidates tokens for all users.

### 7.3. What Does a Version Mismatch Mean?

Two handling options exist:

**Reject stale tokens:** Version mismatch returns an authentication error or signals the need for a fresh token. Simple and safe, though users must obtain new access tokens.

**Evaluate current permissions:** On mismatch, load current entitlements and construct a new authorization context per policy. This can preserve sessions, but requires explicitly defining whether old tokens remain valid for identity or require re-issuance.

Never silently mutate claims inside a token. A signed JWT is immutable; current state must come from an authoritative source.

### 7.4. Pros and Cons

**Pros**

- Revokes all stale tokens of a subject/session with a single version increment.
- Eliminates storing every issued `jti`.
- Pairs cleanly with self-contained JWTs to minimize lookup payload size.

**Limitations**

- Resource servers must read the current version or use bounded caches.
- Stale version caches delay revocation enforcement.
- Requires clear namespacing and semantics across subject, session, client, and tenant.
- Non-atomic updates between version and entitlements can cause inconsistent states.

This option works well when teams want to retain JWTs while supporting bulk invalidation per subject or session.

## 8. Option C: Online Introspection

With OAuth 2.0 Token Introspection per RFC 7662, the resource server sends the token to the authorization server or a trusted introspection endpoint to ask whether the token is active.

### 8.1. How It Works

1. Client sends access token to Orders API.
2. Orders API calls the introspection endpoint over a protected channel.
3. Authorization server identifies the token, status, and permitted metadata.
4. Orders API checks `active` along with attributes like audience, scope, and client.
5. API enforces resource authorization.

With JWTs, resource servers may still verify signatures locally first or follow a hybrid contract. Introspection does not automatically replace all profile checks. The contract must specify which source is authoritative for token status and claims.

### 8.2. Defining `active`

Do not assume `active` merely means "valid signature and unexpired." The authorization server must specify whether `active` reflects:

- Whether the token has been revoked.
- Whether the session or grant remains valid.
- Whether the subject is disabled.
- Whether the client remains permitted.
- Whether audience/resource matches.
- Whether revoked permissions are reflected in returned scopes/entitlements.

If introspection checks only token existence and expiration, it does not automatically resolve business permission changes.

### 8.3. Introspection Caching

Caching `active` responses lowers latency and authorization server load, but introduces a stale window. If cache TTL is 30 seconds, a revoked token can still appear active for nearly 30 seconds, plus propagation and replication delays.

With a 2-second SLO, a 30-second active cache is unsuitable. TTL must be smaller than the SLO budget or backed by guaranteed invalidation. If a cache cannot be reliably invalidated, TTL sets the upper bound on staleness.

### 8.4. Pros and Cons

| Criterion | Evaluation |
| --- | --- |
| Centralized token revocation | Effective if authorization server updates state accurately |
| Per-request checking | Can increase latency and load |
| Availability | Depends on introspection endpoint |
| Caching | Reduces load but slows revocation |
| Multiple resource servers | Can share centralized status |
| Network partitions | Requires explicit fail-closed or fallback policy |

Introspection suits architectures needing centralized token status that can accept an online dependency.

## 9. Option D: Push Invalidation and Event Distribution

When permissions change, the authoritative data source emits an event so resource servers clear caches or update versions.

Example event:

~~~json
{
  "event_id": "evt-90182",
  "event_type": "subject.authorization.changed",
  "subject": "user-482",
  "new_authz_version": 13,
  "committed_at": "2026-11-16T10:03:00Z"
}
~~~

### 9.1. Processing Flow

1. Permission change and version increment commit in the same database transaction.
2. Transactional outbox records the event to emit.
3. Event publisher delivers the event to consumers.
4. Each resource server updates its version or invalidates matching caches.
5. Consumer ACKs that the event has been applied.
6. System monitors propagation lag and inactive consumers.

### 9.2. Why Pub/Sub Alone Is Insufficient

Messages can:

- Be delayed.
- Be delivered more than once.
- Arrive out of order.
- Be lost while a consumer is disconnected.
- Fail to reach a partitioned region.
- Be ACKed before caches are actually invalidated if consumer handling is buggy.

Therefore, event delivery alone does not guarantee every node updates within 2 seconds.

### 9.3. Requirements for Reliable Push Invalidation

- Events carry unique IDs and are processed idempotently.
- Events carry monotonically increasing versions or sequence numbers to detect stale ordering.
- Consumers ACK only after state has been applied.
- Retries, dead-letter handling, and consumer lag alerts are present.
- Reconnecting consumers resync from the authoritative source.
- Event gap detection exists.
- When propagation deadlines are exceeded, resource servers must stop serving stale caches for protected actions.

Push invalidation should usually pair with a bounded fallback, such as short cache TTLs or version lookups. Relying solely on events leaves disconnected nodes holding stale permissions indefinitely.

## 10. Option E: Checking Current Entitlements at Request Time

Instead of treating scopes in the token as final permissions, the API uses the token to verify subject/client identity, then queries an authorization service or policy store for current permissions on the specific action and resource.

Example:

~~~text
function authorizeCurrentRequest(principal, action, resource):
    currentEntitlements = authorizationStore.getCurrent(
        subject = principal.subject,
        resource = resource
    )

    require currentEntitlements.allows(action)
    allow
~~~

The token still verifies identity and issuer/audience bindings. Actual permissions are decided from current state.

### 10.1. When to Use

- Permissions change frequently.
- Permissions depend on resource state.
- New policies must take effect without waiting for access tokens to expire.
- High-impact actions require the freshest possible decision.

### 10.2. Trade-Offs

Each request may incur one or more lookups. Requires versioned policy caching, timeouts, bulkheads, and fail-closed strategies. If the policy service is unavailable, never grant permissions from stale claims when the SLO requires immediate revocation.

For sensitive operations, re-check permissions close to side-effect commit time to avoid races between authorization and data writes.

## 11. Comparing Options

| Option | How Permission Changes Reflect | Achievable Latency | Request Cost | Key Risks |
| --- | --- | --- | --- | --- |
| Local JWT + short `exp` | Waits for token expiration | Bounded by remaining TTL | Low | Fails SLOs shorter than TTL |
| `jti` denylist | Checks revoked token status | Depends on write/read propagation | State lookup or cache per request | Store growth, consistency |
| Subject/session version | Compares current version | Depends on version lookup/cache | Single state lookup or cache | Stale cache, non-atomic version updates |
| Introspection | Queries authorization server | Depends on endpoint and cache TTL | Network call or cache | Availability and tail latency |
| Push invalidation | Broadcasts changes to nodes | Depends on event propagation/ACK | Event traffic and consumer state | Event loss, lag, partitions |
| Current entitlement check | Reads current permissions | Depends on policy store | Policy lookup | Centralized dependency, latency |
| Hybrid model | Combines mechanisms | Bounded by SLO and consistency of strongest component | Medium to high | Operational complexity |

No single option is universally best. Selection must consider:

- Maximum time stale permissions may remain valid.
- Request volume and subject/token scale.
- Region count and topology.
- Tolerance for online dependencies.
- Operational maturity with events, caches, and central state.
- Impact of wrongly admitting a request after permission revocation.

## 12. Reference Hybrid Design

For the Orders API scenario, one suitable choice is:

1. Keep JWTs to verify issuer, subject, client, audience, token type, and lifetime.
2. Include `authz_ver` in tokens at issuance time.
3. Increment `authz_ver` atomically at the authorization store whenever a subject's permissions change.
4. Have resource servers consume push invalidations for fast cache updates.
5. Maintain an online version lookup or short-TTL cache as a verification/fallback source.
6. Perform authorization checks near commit time for order creation/cancellation.
7. Deny sensitive actions if the current version cannot be verified within policy bounds.

### 12.1. Request Flow

~~~text
Client
  |
  | Bearer access token
  v
Orders API
  |
  | 1. Verify JWS, issuer, audience, time, profile
  |
  | 2. Read subject authz_ver from trusted state/cache
  |
  | 3. Compare token.authz_ver with current version
  |
  | 4. Evaluate current scope/entitlement for action
  |
  | 5. Recheck at commit for high-impact operation
  v
Allow or Deny

Admin
  |
  | Revoke permission
  v
Authoritative authorization store
  |
  | Atomic update permission + authz_ver
  v
Transactional outbox / event publisher
  |
  v
Resource server instances invalidate/update cache
~~~

### 12.2. Verification and Version Comparison Pseudocode

~~~text
function authorizeOrdersRequest(request):
    token = extractBearerToken(request)
    verified = verifyJwtAndValidateProfile(
        token,
        expectedIssuer,
        expectedAudience,
        allowedAlgorithms,
        expectedTokenType
    )
    require verified

    claims = verified.claims
    require claims.sub exists
    require claims.authz_ver is a valid non-negative integer

    current = authorizationState.getVersion(
        subject = claims.sub,
        consistency = "required-by-revocation-SLO"
    )
    require current is known
    require claims.authz_ver == current.version

    decision = authorizationPolicy.evaluate(
        subject = claims.sub,
        action = request.action,
        resource = request.resource,
        currentState = current
    )
    require decision.allowed

    return authorizationContext(claims.sub, decision)
~~~

This is conceptual pseudocode. Function names like `consistency` do not represent a concrete API; implementation contracts must specify data sources, consistency levels, cache TTLs, timeouts, and behavior when state cannot be read.

### 12.3. Notes on Granting New Permissions

When adding permissions, older tokens may lack the new scope. Two policies exist:

- Require the client to acquire a new access token carrying the new scope.
- Have the API evaluate current entitlements independently of old scopes if allowed by profile and authorization contract.

Never grant permissions to a principal merely because a version incremented. Permissions must originate from an authoritative policy source. Nor should stale tokens retain revoked permissions.

## 13. Selecting Controls by Risk Level

A design can classify actions:

| Action | Example | Reference Check |
| --- | --- | --- |
| Low-sensitivity read | Public content or low-risk data | Local JWT with suitable token lifetime |
| Personal data read | Viewing orders or account details | JWT verification plus entitlement/session state per SLO |
| Routine data modification | Updating order details | JWT verification, current authorization, and resource ownership |
| High-impact operation | Refunds, cancellations, security changes | Current authorization, commit-time recheck, audit |
| Administrative | Granting/revoking roles, locking accounts | Strongly consistent authorization state and full audit |

Do not classify actions solely by HTTP method. A `GET` can return highly sensitive data; a `POST` can be low-risk. Policies must bind to actual actions and resources.

## 14. Handling Caching and Consistency

Caching directly determines how long stale permissions remain accepted.

### 14.1. Calculating the Stale Budget

When using cache TTLs, approximate maximum staleness includes:

~~~text
stale_window =
    event_delivery_delay
  + cache_invalidation_delay
  + fallback_cache_ttl
  + clock_or_scheduling_margin
~~~

Do not sum components mechanically if they overlap; measure end-to-end from commit to final decision. Yet every component must fit inside the SLO budget.

### 14.2. Event Invalidation and Fallback TTL

Example:

- Events normally arrive within 100 ms.
- Consumers apply invalidation within the next 100 ms.
- If an event is lost, fallback cache TTL is 1 second.
- System detects consumer lag and fails closed when exceeding the deadline.

Numbers are illustrative only. Claiming compliance with a 2-second SLO requires proving both normal and fallback paths under load and failure conditions.

### 14.3. Strong Consistency vs. Eventual Consistency

If every request after commit must immediately see the new version, reads must use a consistency level meeting that requirement. An eventually consistent replica might return an old version after the primary commits.

Options:

- Read from a strongly consistent source.
- Use synchronization/lease mechanisms with clear semantics.
- Use event invalidation with ACKs and fallbacks for unsynchronized nodes.
- Restrict actions on nodes/regions unable to prove freshness.

Never call a system "immediate" merely because events travel quickly under normal conditions.

## 15. Network Partitions and Fail-Open / Fail-Closed

Suppose Orders API in region B loses connectivity to the authorization store and misses invalidation events. Region B holds only a cached older version.

Two choices:

**Fail-open:** continue admitting requests using stale cache state. Higher availability, but cannot guarantee the permission revocation SLO.

**Fail-closed:** deny or pause actions requiring state verification. Protects revocation guarantees, though network faults reduce availability.

For immediate permission revocation on sensitive actions, fail-closed is the reference choice. If business requirements dictate fail-open, explicitly publish the relaxed SLO and accepted risk.

### 15.1. Unknown State Is Not Active State

When authorization state cannot be read, the result is `unknown`. Never interpret `unknown` as:

- Subject is still active.
- Permission is still granted.
- Token has not been revoked.
- Stale cache is definitely still valid.

Explicitly separate `active`, `revoked`, and `unknown` across internal APIs and operational metrics.

## 16. In-Flight Requests During Permission Revocation

An often-overlooked case: a request passes authorization just before an admin revokes permissions, but has not yet committed side effects.

Example:

1. Order-creation request is authorized at `T0 - 100 ms`.
2. Admin revokes `orders:write` at `T0`.
3. Request writes data at `T0 + 300 ms`.

If the system checks only at the start of the request, side effects can still occur after permissions are revoked.

The contract must choose semantics:

- **Admission-time authorization:** permissions decided when request handling begins.
- **Commit-time authorization:** permissions must remain valid when side effects commit.
- **Lease/transaction authorization:** request holds a defined lease window or transaction snapshot.

For high-impact actions, consider re-checking version/entitlements right before commit or binding permission updates and side effects with appropriate transactions/serialization.

Not every system can undo committed side effects. Define the business boundary: whether requests admitted prior to revocation may finish or must abort.

## 17. Testing the Permission Revocation SLO

Tests must measure from when the permission change commits, not just when the event publishes.

### 17.1. Functional Tests

| Scenario | Expected Outcome |
| --- | --- |
| Old token has `orders:write` before revocation | Initially allowed |
| Admin revokes `orders:write` and commits | Version or permission state changes |
| New request uses old token after propagation completes | Rejected |
| New token has `orders:read` only | Reads succeed if other checks pass |
| New token attempts to create order | Rejected |
| Revoke one permission | Unrelated permissions retained if policy requires |
| Account locked | All actions blocked per account policy |
| Single session revoked | Other sessions unaffected if scope is session-level |

### 17.2. Timing Tests

- Measure from T0 until each instance applies the change.
- Send continuous requests across the propagation window.
- Verify p50, p95, p99, and maximum observed delay.
- Run with cold caches and warm caches.
- Run under peak load.
- Run with event queue backlogs.
- Run right after an instance restarts.
- Run across multiple regions.

If the SLO mandates denial only after the deadline, tests must verify all requests starting after the deadline. If the contract mandates denial immediately at commit, every request authorized after T0 must be rejected.

### 17.3. Concurrency and Race Tests

- Two concurrent requests using the same token while a permission update commits.
- Permission update occurring between authorization and database commit.
- Two version events arriving out of order.
- Duplicate event delivery.
- Consumer ACKs before cache actually updates.
- Subject permission revoked and then re-granted.
- Old token submitted after version has incremented multiple times.

Key invariant: older versions must never overwrite or downgrade newer permission states.

### 17.4. Failure Tests

- Introspection timeout.
- Authorization store timeout.
- Event broker outage.
- Consumer offline past SLO.
- Region partition.
- Un-invalidatable cache.
- Replication lag exceeding thresholds.
- Clock drift across nodes.
- Retries after timeouts when prior write commit status is unknown.

`unknown` outcomes must obey defined fail-closed/fail-open policies. Never let fallbacks accidentally honor stale permissions.

## 18. Metrics and Operations

Track the following metrics:

| Metric | Meaning |
| --- | --- |
| `permission_change_commit_timestamp` | SLO start milestone |
| `authorization_invalidation_lag` | Latency from commit to application |
| `revocation_denied_request_count` | Requests denied due to revoked state |
| `stale_authorization_cache_age` | Age of permission data in cache |
| `authz_version_mismatch_count` | Tokens carrying stale versions |
| `introspection_latency/error` | Health of introspection |
| `authorization_store_latency/error` | Health of state source |
| `event_consumer_lag` | Consumer delay |
| `event_gap_or_duplicate_count` | Out-of-order or duplicate events |
| `fail_closed_request_count` | Requests denied due to inability to verify state |
| `post_revocation_admission_count` | Requests admitted after the deadline |

The final metric must equal zero under the committed SLO. Never log raw JWTs or `Authorization` headers. Use controlled subject identifiers or pseudonymous IDs per data policy.

### 18.1. Runbook When SLO Is Breached

1. Identify T0 from the permission change audit record.
2. Identify which resource servers/regions still hold old versions.
3. Check event delivery, consumer lag, and ACKs.
4. Check cache TTLs, invalidation, and fallback paths.
5. Check replica lag or partitions.
6. Switch sensitive actions to fail-closed if freshness is no longer guaranteed.
7. Resync state from the authoritative source.
8. Verify requests past the deadline are rejected.
9. Document root cause and update SLO/tests.

## 19. Design Exercise

Assume you are responsible for the Orders API and must present your decision to an architecture review board.

### 19.1. Given Facts

- 20,000 requests/second system-wide.
- 8 resource server instances across 2 regions.
- 15-minute JWT access token lifetime.
- User permissions can change at any time.
- Requirement: new requests must reflect revoked permissions within 2 seconds of commit.
- Admin API must report success only after the permission change commits.
- Certain order-creation/cancellation operations carry high business impact.
- When updated state cannot be verified, the system must not continue using stale permissions for sensitive operations.

### 19.2. Tasks

1. Calculate the risk window of the current local-JWT design.
2. Select at least three approaches to compare.
3. Select the authoritative data source for permissions/versions.
4. Specify version scope: subject, session, client, or tenant.
5. Define event invalidation, ACKs, retries, and resync.
6. Choose cache TTLs and propagation budgets so the end-to-end flow meets 2 seconds.
7. Define fail-open/fail-closed behavior when one region is partitioned.
8. Specify how in-flight requests authorized prior to commit are handled.
9. Write at least 10 positive, negative, timing, concurrency, and failure tests.
10. Propose metrics, dashboards, and runbooks.

### 19.3. Sample Decision Table

| Criterion | Local JWT + TTL | `jti` Denylist | `authz` Version + Push | Introspection |
| --- | --- | --- | --- | --- |
| Meets 2-second SLO |  |  |  |  |
| Per-request latency |  |  |  |  |
| Load on central services |  |  |  |  |
| Partition behavior |  |  |  |  |
| Revoking a single token |  |  |  |  |
| Revoking subject permissions |  |  |  |  |
| Operational complexity |  |  |  |  |
| SLO verifiability |  |  |  |  |

Do not fill cells merely with "fast/slow" or "safe/unsafe." Record explicit conditions, TTLs, consistency, and failure behavior for each option.

## 20. Reference Answer

A sound approach for the exercise constraints is retaining JWTs to verify identity and issuing origin, pairing an authorization version with push invalidation, and maintaining a controlled version lookup as the confirmation source.

Rationale:

- Local JWT verification preserves signature checking and issuer/audience validation without introspecting everything.
- Authorization versions invalidate all stale tokens of a subject/session with one small update.
- Push invalidation propagates changes to instances quickly.
- Version lookups or fallback freshness checks catch nodes that miss events.
- Fail-closed protects sensitive operations when current state cannot be proven.
- Commit-time rechecks mitigate races between permission revocation and side effects.

A reference design:

1. Update permissions and increment `authz_ver` within the same transaction.
2. Write events to a transactional outbox in the same transaction.
3. Publisher emits events carrying `event_id` and `authz_ver`.
4. Resource servers apply only versions strictly greater than their current version.
5. Consumers ACK only after updating caches.
6. Version caches have TTLs shorter than the SLO budget.
7. If event lag exceeds thresholds, nodes stop serving stale caches for sensitive actions.
8. When the store is unreachable, nodes reject actions requiring freshness.
9. For creating/canceling orders, re-check version/entitlements prior to commit.
10. Dashboards track commit-to-deny latency per region and instance.

You cannot claim this model automatically meets 2 seconds simply by setting a 1-second cache TTL. You must measure propagation, queuing, invalidation, read consistency, and scheduling under real load. If a node can remain partitioned indefinitely while still admitting requests from stale cache, the SLO is not guaranteed.

## 21. Design Evaluation Rubric

| Criterion | Meets Expectations When |
| --- | --- |
| JWT understanding | Accurately states limits of self-contained tokens and separates authentication/authorization |
| SLO | Includes T0, deadline, request scope, and measurement method |
| Comparison | Evaluates at least three options across latency, consistency, availability, and cost |
| State | Identifies authoritative source and version/revocation scope |
| Cache/events | Includes TTL, invalidation, ACKs, retries, gap detection, and resync |
| Partitions | Specifies explicit fail-open/closed behavior per risk level |
| Races | Handles in-flight requests and commit-time authorization |
| Testing | Includes timing, concurrency, multi-region, and failure tests |
| Operations | Includes metrics, alerts, and runbooks |
| Reasoning | All trade-offs tie back to requirements and measurable evidence |

## 22. Self-Check Scenario

A subject holds a token containing `authz_ver = 4`. An admin revokes a permission and the data source commits `authz_ver = 5`. Region A receives the event after 200 ms; Region B is partitioned and continues holding cached version 4. The SLO mandates that every new request after 2 seconds must be denied if it uses the revoked permission.

**Question 1:** Can Region B continue allowing requests simply because the JWT signature is valid?

**Answer:** No. Signatures only verify the token was validly signed. Region B cannot prove authorization state is fresh, so it must apply fallback freshness checks or fail closed when unable to verify.

**Question 2:** Is setting a 1-second cache TTL sufficient by itself?

**Answer:** Not if nodes can continue using expired caches when the store is unreachable. TTL bounds staleness only when cache expiration actually forces a refresh or denial. Behavior on refresh failure must be tested.

**Question 3:** Should a version-4 event arriving after a version-5 event be applied?

**Answer:** No. Consumers must ignore versions older than the current version. Event IDs/versions handle duplicates and out-of-order delivery.

**Question 4:** What about a request authorized prior to revocation that has not yet committed?

**Answer:** Outcome depends on an admission-time vs. commit-time contract. For high-impact actions, re-check permissions/versions near commit time to prevent side effects after permissions are lost.

**Question 5:** What if introspection caches `active` responses for 30 seconds while the SLO is 2 seconds?

**Answer:** That cache TTL violates the SLO unless backed by guaranteed invalidation. Lower the TTL, add reliable invalidation, or pick another mechanism.

## 23. Key Takeaways

A signed self-contained JWT is a snapshot of claims at issuance time. Local signature verification cannot inherently know when permissions were subsequently revoked. Short token lifetimes only cap the risk window; they do not provide immediate revocation.

Reflecting permission changes quickly requires a current state source and a freshness contract: denylist, authorization/session version, introspection, current entitlement lookup, or push invalidation with fallbacks. Caching, event propagation, and replication must all fit inside the SLO budget.

Do not overlook in-flight requests. If business rules require permissions to remain valid when side effects commit, re-check at the commit boundary. When state cannot be verified under strict revocation requirements, failing open breaks security guarantees.

**The right decision is not about choosing JWT or not choosing JWT; it is about how the system proves permissions remain valid at the moment an action executes.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): token structure, claims, and lifetimes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status at the authorization server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation protocol.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification practices.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access tokens, refresh tokens, and OAuth 2.0 practices.
