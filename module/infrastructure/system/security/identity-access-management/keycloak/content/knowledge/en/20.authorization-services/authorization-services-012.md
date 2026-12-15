# Managing Caches and Freshness of Authorization Decisions

Caching reduces latency and load on the authorization system, yet it also preserves an outcome from an earlier point in time. When a role is revoked, an owner changes, or a policy is tightened, a cached decision can continue allowing operations if the system lacks appropriate usage limits and refresh mechanisms.

In Keycloak Authorization Services, you must examine permissions carried inside tokens, evaluation inside Keycloak, and how the application enforces results. Clearing a cache in one layer does not automatically refresh every remaining layer.

This lesson uses `invoice-api` as an example: users view or approve invoices per current permissions. Content focuses on general security architecture and operations, independent of Java or Spring.

## 1. Valid Token and Fresh Decision Are Two Different Properties

Suppose at 09:00, a user is granted `approve` permission on invoice `1042`. At 09:01, approval permission is revoked. If that person continues using an existing token or the API keeps using a cached permit result, a request at 09:02 can still be processed under the old state.

Distinguish:

- **Token validity:** whether the token comes from the right issuer, is properly protected, has a matching audience, and satisfies validation checks.
- **Input data freshness:** whether roles, tenant, owner, resource state, or context reflect recent changes.
- **Decision freshness:** when the authorization result was evaluated and whether any change has made that result unusable.

A token with a valid signature does not prove the roles or permissions inside still match current administrative state. An online call to the PDP does not guarantee fresh-data decisions either if policies evaluate stale claims from a token or unrefreshed attribute sources.

Do not use the phrase "real time" as a blanket guarantee. Describe specifically the acceptable lag and the verified update paths.

## 2. Identifying State-Holding Layers

| Layer | Information held | When changes may not yet be visible |
|---|---|---|
| Access token or RPT at client | Issued claims and permissions | New policies, roles, or permissions do not rewrite existing tokens |
| Introspection result cache | Token status and metadata from prior query | Results can be stale until the next introspection |
| Decision cache at PEP | Allow/deny for a permission query | Policy or context changes have not evicted the entry |
| Resource metadata cache | URI/ID mappings, scopes, owners, or attributes per design | PEP may query the wrong resource or use a stale owner |
| Policy input data cache | Identity attributes, relationships, business data | PDP re-evaluates but still relies on stale data |
| Keycloak internal caches | Data serving cluster operations per configuration | Must review sync and invalidation mechanisms of the deployed version |
| Token verification key cache | Public keys and verification metadata | This is a signature verification concern, not a permission decision cache |

These layers do not share a single TTL setting. A path cache in an integration library may only store resource mapping data; do not call it a decision cache if it does not store allow/deny outcomes.

Keycloak has internal caches and cluster invalidation mechanisms. They do not automatically manage decision caches created by your gateway or application API. Specific settings must follow [Keycloak's caching guide](https://www.keycloak.org/server/caching) for your exact running version.

Do not assume every Authorization Services integration provides the same cache, keys, and defaults out of the box. TTL or schema examples in this lesson are illustrative application designs, not Keycloak default option names.

## 3. RPTs Store Grant Outcomes at a Point in Time

Keycloak can issue a **Requesting Party Token — RPT**, a token carrying granted permissions. Resource servers can verify the JWT and inspect permissions in the token without calling the identity server on every request. Full token verification is required, not merely decoding the payload. [Keycloak's RPT documentation](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_service_rpt) describes this capability.

Example permission section in a token:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-of-invoice-1042",
        "scopes": ["view", "approve"]
      }
    ]
  }
}
```

This is an illustrative payload excerpt. Permissions inside it do not automatically change when an administrator edits permissions on the server. If the API accepts tokens via local verification, the remaining usable lifetime of the token is part of the exposure window to manage.

### 3.1. Introspection Does Not Mean Re-Evaluating Every Policy

Introspection queries token status and metadata per the server contract. It should not be assumed to re-run all Authorization Services policies for every resource against all current business data.

If a fresh decision is needed for `invoice-1042#approve`, specify clearly the evaluation mechanism and input data used. A token's `active=true` does not answer every object-level authorization question.

If caching introspection results, the resource server introduces further delay before seeing status changes. RFC 7662 notes the trade-off between caching, performance, and freshness; when a response contains `exp`, results must not be cached beyond that timestamp. See [RFC 7662, Security Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

### 3.2. Issuing a Fresh Token Also Needs Fresh Input Data

Re-fetching a token or re-requesting permissions is an opportunity for fresh evaluation, yet does not guarantee every data source is up to date. If an attribute source or sync pipeline lags, the new decision can still rest on stale state.

Therefore, investigate change time at the source, the time Keycloak sees the change, evaluation time, and PEP enforcement time.

## 4. Set Freshness Requirements Before Choosing TTLs

A useful question is: "After a permission is revoked, within what maximum time must every new approval request be blocked?" The answer should tie to operation type and impact level.

| Illustrative operation type | How to reason about freshness |
|---|---|
| Viewing low-sensitivity documents | May tolerate an agreed lag window |
| Viewing sensitive records | Needs tighter bounds on tokens, decisions, and source data |
| Approving large disbursements | May require fresh evaluation or additional live state checks |
| Emergency identity lockout | Must know which mechanism actually blocks across every enforcement path |

No single TTL is safe for every resource. A 30-second TTL in an educational example is a hypothetical value, not a default production recommendation.

A design should specify clearly:

```text
Operation type: invoice approval
Acceptable revocation lag: per agreed business requirement
Permission source: Keycloak policies + defined input data
Enforcement point: invoice-api across all replicas
Cache layers: tokens, metadata, decisions
Update mechanism: TTL, invalidation, or supplementary checks
Outage bounds: documented and verified
```

If blocking must take effect nearly immediately, merely lowering one cache's TTL while old tokens remain accepted longer usually fails to meet the requirement.

## 5. Designing Cache Keys Matching the Authorization Question

A decision usually depends on more than the subject. Caching by `userId` can wrongly reuse one invoice's permissions for another invoice or confuse view permission with approve permission.

A conceptual cache key might include:

```text
issuer
+ subject
+ resource-server
+ resource-id
+ normalized-required-scopes
+ tenant-context
+ authentication-or-token-context
+ relevant-resource/context-version
+ policy-generation-if-managed
```

Include only values with defined semantics, while covering every factor capable of altering the outcome.

### 5.1. Dimensions Easily Missed

- **Issuer or realm:** identical subject values across two identity spaces must not be assumed to be the same person.
- **Resource:** permission on invoice `1042` does not mean permission on `2048`.
- **Scope:** `view` differs from `approve`; the exact set of scopes required by an operation must be represented accurately.
- **Tenant:** never use an unverified tenant header as an isolation key.
- **Token context:** the same subject can appear in tokens with different clients, scopes, authentication levels, or delegation contexts.
- **Relevant data version:** owner, amount, resource status, or business relationships can change.

If a policy depends on device, source address, time, or risk attributes, the cache key and lifetime must reflect those factors too. If they cannot be safely represented, narrow cache scope or skip caching for that case.

### 5.2. Controlled Normalization

Normalize scope sets with explicit rules, such as deduplicating and sorting before building keys. Avoid letting two orderings of the same set create unnecessary duplicate entries, while never collapsing distinct permission sets into one shared key.

Resource should be the identifier resolved server-side from the route and real object. Using a raw caller-provided URL can suffer from aliases, URL encoding, or irrelevant parameters. Conversely, stripping too much detail during normalization can conflate two resources.

Never use raw bearer tokens as log fields or visible keys. If distinguishing per-token context is needed, use a suitably designed identifier or fingerprint and govern access and retention of that data.

## 6. Cache Entries Must Have Absolute Expiration

At minimum, an entry needs to know which question it answers, what the result is, when it was evaluated, and until when it remains usable.

Illustrative application-designed schema:

```json
{
  "resource_id": "resource-id-of-invoice-1042",
  "required_scopes": ["approve"],
  "decision": "allow",
  "evaluated_at": "2026-11-30T09:00:00Z",
  "usable_until": "2026-11-30T09:00:20Z",
  "context_version": "invoice-version-18",
  "policy_generation": "deployment-42"
}
```

Fields such as `context_version` or `policy_generation` are integration examples managed by the system. Do not assume every Keycloak response includes such a policy version or decision expiration field out of the box.

### 6.1. Bound TTL by Supporting Evidence Validity

A reuse boundary can be calculated on the principle:

```text
usable_until = min(
    evaluated_at + configured_decision_ttl,
    supporting_token_expiry,
    trusted_context_valid_until,
    known_policy_time_boundary
)
```

Use only timestamps that can actually be determined. If a policy depends on a time condition whose change time the PEP does not know, never fill in a far-future timestamp to boost cache hits.

Tokens still must be validated against the security contract on the current request. A decision still within its TTL never permits ignoring an expired or invalid token. JWT `exp` semantics are specified in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4); clocks and controlled skew tolerances must be handled consistently.

For instance, if the configured TTL is 60 seconds but the token has only 12 seconds left before its applicable expiration boundary, the cache must not turn those 12 seconds into 60 seconds of permission use.

### 6.2. A Cache Hit Is Not a Fresh Evaluation

Never extend the lifetime of a permit result just because it is being used frequently. With sliding expiration, someone calling the API continuously could keep a stale result alive longer than intended unless an absolute cap exists.

Least-recently-used eviction can manage memory capacity, but capacity management must remain separate from safety expiration. Eviction due to memory pressure lowers hit rates; it does not replace a freshness policy.

### 6.3. Caching Denials Differs from Caching Errors

Deny outcomes can be cached under their own policy to reduce repeated evaluations. However, doing so can also keep a newly granted user denied until the entry expires or is invalidated.

Never turn dependency timeouts, TLS errors, parse errors, or HTTP errors into a persistent policy `deny` entry. These errors must be classified separately. Requests may need to halt safely, yet operational diagnostics must recognize a dependency failure rather than a subject truly lacking permissions.

## 7. Invalidation Must Reach Every Enforcement Point

TTLs cap usage duration; invalidation helps react sooner to known changes. The two mechanisms typically complement each other.

Changes that may require invalidating related entries:

| Change | Potentially affected entries |
|---|---|
| Role or membership revocation | Decisions using the subject's roles or memberships |
| Editing policies or permissions | Decisions within that policy/permission's scope |
| Changing resource owner or tenant | Decisions on the resource or related relationships |
| Adding sensitive scopes or changing route mappings | Entries keyed by scope, resource, or request mapping |
| Locking an identity or changing token status | Entries tied to that identity/token per applied mechanism |

If 20 API replicas run local caches, clearing cache on one replica does not update the other 19. You need invalidation distribution, fallback expiration bounds, and observability for lagging or disconnected replicas.

An event bus in your application architecture can broadcast change notifications, yet you must know where events originate, whether they cover every configuration-edit path, and what their latency is. Do not assume Keycloak automatically emits invalidation events matching every custom PEP cache schema.

### 7.1. Cache Cleared and Then Stale Decisions Return

A common race condition:

```text
T1: Request A starts evaluating against old state.
T2: Policy changes; system clears cache.
T3: Request A finishes late and writes the old result back into cache.
T4: Request B consumes the newly written stale entry.
```

Merely issuing a cache-delete command at T2 does not solve this race. Generation/epoch counters, snapshot versions, or equivalent coordination may be needed to avoid writing back results already superseded by changes.

A generation check before and after the call can prevent some in-flight results from being written back after invalidation. However, an application-assigned generation does not by itself prove Keycloak or attribute sources read the new version. To rely on it as a strong guarantee, update and evaluation workflows must share a corresponding consistency contract.

### 7.2. Invalidation Is Best-Effort Without Delivery Guarantees

If notifications can be delayed or lost, the TTL must still satisfy the risk bound even if no notification arrives. Never configure an infinite TTL and rely on an unresilient invalidation channel to claim permissions are always fresh.

When a replica restarts or reconnects after an outage, avoid resuming with a stale snapshot of uncertain origin. Clear caches, synchronize generations, or reconcile per design.

## 8. Analyzing Stale-Permission Windows with Timelines

### 8.1. Short Decision Caches Can Still Use Old Tokens

Assume the values below are for illustration only:

| Time | Event |
|---|---|
| 09:00:00 | Token containing approver role is issued, expiring at 09:05:00 |
| 09:01:00 | Approver role is revoked at the governance source |
| 09:01:20 | PEP queries PDP; policy in this case relies on the role still in the token |
| 09:01:20–09:01:40 | PEP caches permit result for 20 seconds |
| 09:01:41 | Cache expires, yet a fresh evaluation still uses the old token if inputs are unchanged |

A 20-second TTL does not create a 20-second revocation guarantee. Each fresh evaluation can regenerate a permit decision from stale inputs. To narrow this window, you must change how checks work or how evidence is refreshed, not just lower decision TTLs.

### 8.2. Multiple Delay Layers Can Chain Together

Suppose an attribute source can lag up to 40 seconds, and right at the end of that period a decision is issued and cached for another 15 seconds. Without other caps, the stale-permission window can exceed any single TTL alone.

Conversely, do not sum every TTL mechanically. If caching is capped by an earlier token expiry, the token expiration boundary limits reuse time. If a layer is invalidated effectively, it may not contribute its full configured lifetime in a specific case.

The right analysis builds the data and decision path: when a change occurs, when each layer learns of it, and which layers can still produce or reuse old results. Distinguish proven bounds from latencies observed in a single test run.

## 9. Freshness Does Not Solve All Business Consistency

Even when querying the PDP on every request, the gap between checking permission and updating data can still cause issues.

For instance, the PEP checks approval permission for invoice version 18, yet before the update runs, another process changes owner or amount and creates version 19. A decision for the old snapshot may no longer fit the updated object.

The resource server needs business mechanisms such as version-conditional updates, transactions, or re-checking critical invariants. A cache key with `context_version` helps only when that version is verified against the actual mutated object; logging a version without checking it at commit time offers no guarantee.

Long-running flows such as batch jobs, multi-page data fetches, or streaming connections also need explicit re-evaluation points. Permission checked when opening a stream is not an indefinite grant for every subsequent action.

## 10. Handling Keycloak or Update-Path Outages

Caching is often used to improve availability when dependencies slow down. Decide beforehand what is acceptable when fresh results cannot be obtained.

For a permit result still within its designed usable lifetime, the PEP can continue using it provided current validation checks still pass. Once an entry has expired or no longer proves the right context, extending it automatically is a security policy change.

Never use `stale-while-revalidate` by default for sensitive operations. Allowing stale data while refreshing in the background works for ordinary content, yet for access rights it can keep allowing actions past their intended cutoff.

A clear model must specify:

- Which operation types may use cached results and maximum allowed staleness.
- When fresh evaluation is mandatory and stale entries are forbidden.
- When permission cannot be determined, whether operations halt and which error is returned.
- How to prevent retry storms from overloading Keycloak.

Use single-flight deduplication so concurrent requests with the same key await one evaluation, concurrency caps, and backoff for technical errors. If adding jitter to TTLs to prevent synchronized expiration, never exceed calculated safe validity bounds.

A dependency error can be returned as an appropriate service error rather than asserting the user lacks permissions. Even so, protected side effects must never execute without policy-compliant permit evidence.

## 11. Observing Caching for Both Performance and Security

A high cache hit rate does not prove a good design. It can be achieved by holding decisions too long or collapsing too many contexts into one key.

Metrics and data worth observing:

| Group | Useful data |
|---|---|
| Performance | Hit/miss, PDP call counts, latency, timeouts, concurrency |
| Freshness | Decision age when used, invalidation duration, permission change timestamps |
| Correctness | Exact resource/scope checked, token vs. online source, context version if present |
| Update health | Replicas lagging behind changes, consumer errors, delayed events, dropped in-flight writes |
| Business outcomes | Permit/deny at PEP and whether the actual action completed |

Avoid placing high-cardinality subjects, token IDs, or resource IDs into metric labels arbitrarily. Record them in logs/traces subject to access controls and data policies; use aggregated metrics for trends.

Never log bearer tokens or sensitive claims to debug cache misses. If correlating tokens, use an appropriate identifier and restrict access. Fields like policy generation or decision ID should be logged as factual data only if the system genuinely manages or receives them.

## 12. Freshness Verification Plan at Deployment

To evaluate an integration, observe old tokens, new tokens, warm caches, and cold caches. Key scenarios include:

1. Grant permission, warm the cache, then revoke permission; test across every replica and equivalent route.
2. Keep an old token after changing roles; compare with a freshly issued token per proper flow.
3. Switch scope from `view` to `approve` or change resource in the request to detect keys missing dimensions.
4. Change tenant, owner, or resource version and verify stale decisions are not reused out of scope.
5. Let an in-flight evaluation complete after an invalidation event to test write-back races.
6. Delay or sever the invalidation channel; verify fallback TTLs and replica recovery.
7. Let the token expire while the decision cache still holds an entry; ensure requests do not pass using that entry.
8. Simulate PDP timeouts; distinguish dependency errors from policy denials and verify permissions are not extended out of contract.

Measure when a change is committed at the source, when each PEP begins blocking, and the last time a stale result is observed. Reports must note processing paths, versions, configuration, and test conditions. A good test result does not guarantee behavior across other topologies unless remaining delay layers are analyzed.

This is a verification plan for real deployments, not a mandate to write tests merely echoing cache logic inside a single function.

## 13. Design Principles to Preserve

Authorization caches may only be reused while the question, context, and evidence remain valid. TTLs must bound how long stale results are tolerated; invalidation must have clear scope, latency, and recovery mechanisms; tokens must be validated independently of whether a cache still holds an entry.

With Keycloak, evaluate permissions granted in tokens, data used during policy execution, and caches at enforcement points together. Only when that entire path is mapped can operations make a grounded commitment on decision freshness and permission revocation timelines.