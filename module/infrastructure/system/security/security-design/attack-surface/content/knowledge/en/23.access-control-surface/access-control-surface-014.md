# Authorization cache

## Lesson objectives

After this lesson, you can explain the role of caching in authorization decision-making; distinguish permission-decision caches from data, session, and token caches; design cache keys covering subject, resource, action, tenant, and policy context; define TTL, invalidation, and consistency requirements when permissions change; and protect caches from poisoning, cross-tenant access, stale decision replays, and fail-open flaws. You will also learn how to measure hit ratio, latency, and stale-decision windows, handle incidents, and test authorization caches within an approved scope.

## 1. What is an authorization cache?

An **authorization cache** temporarily stores results or data needed for authorization decisions to reduce calls to policy engines, identity services, or databases. When a request asks to perform an action on a resource, the system can check the cache first; if a valid result exists, the policy enforcement point (PEP) uses it rather than recomputing the entire policy.

Examples:

- An API checking whether a user holds `invoice:read` permission on a specific invoice.
- A service checking whether workload `report-worker` can invoke operation `report:generate`.
- A SaaS backend verifying a principal holds membership in a tenant and permission to access a project.
- A gateway looking up precomputed policy for route, method, scope, and client.
- A system checking whether a user can view a record based on owner/team relationships.

Caches may store:

- Allow/deny decisions for a subject-resource-action-context tuple.
- Permissions or roles aggregated from multiple sources.
- Membership/relationship data supporting policy evaluation.
- Compiled policy bundles or policy versions.
- Short-lived metadata about account or credential states.

These data types have different lifecycles. Caching a policy bundle differs from caching allow/deny decisions; caching memberships is not caching user profiles; caching token introspection is not automatically an authorization cache. Define clearly what is cached, who writes it, who consumes it, and which conditions invalidate it.

Authorization caches are part of the access-control surface. If cache keys omit tenant, action, or resource; if stale allow decisions remain usable after permissions are revoked; or if callers can write cache entries, the system can grant access exceeding current policy.

## 2. Role of caching in authorization architecture

An architecture typically includes a Policy Enforcement Point (PEP), Policy Decision Point (PDP), policy store, and cache:

```mermaid
flowchart TD
    R[Incoming request] --> PEP[Policy Enforcement Point]
    PEP --> K{Authorization cache lookup}
    K -->|Valid hit| D[Cached decision]
    K -->|Miss or expired| PDP[Policy Decision Point]
    PDP --> S[Policy, identity and relationship data]
    S --> E[Evaluate subject/resource/action/context]
    E --> W[Store decision with bounded TTL]
    W --> D
    D --> PEP
    PEP -->|Allow| H[Protected handler]
    PEP -->|Deny or indeterminate| X[Reject request]
    C[Policy or membership change] --> I[Invalidation/event channel]
    I --> K
```

The PEP enforces decisions before data access or side effects occur. The PDP evaluates policies. Caches may live inside the PEP, a sidecar, gateway, service, or shared distributed cache.

Core principles:

- Caching is strictly an optimization; policies and authoritative data stores remain the source of truth.
- A cache hit must never skip checking conditions absent from the cache key or already expired.
- Only the accountable PEP decides how to handle allow, deny, and indeterminate outcomes.
- All significant permission changes require invalidation strategies or bounded staleness windows.
- If a cache entry cannot be proven fresh/valid, treat it as a cache miss or deny per policy.

## 3. When should authorization decisions be cached?

Caching helps when policy evaluation incurs substantial cost, such as querying memberships, calling remote policy services, or resolving complex relationships. However, not every decision is suitable for caching.

Consider caching when:

- Identical decisions are requested frequently.
- Policy evaluation has high latency or cost.
- Permission data has a clear lifecycle and invalidation mechanism.
- All attributes influencing the outcome can be fully identified.
- The stale window is acceptable given the action's risk level.

Restrict or avoid long-lived caching when:

- Permissions depend on instantaneous state changes such as account locks or revoked sessions.
- Actions carry high impact such as transferring funds, deleting data, modifying IAM, or granting admin rights.
- Policies depend on rapidly changing time, risk score, device, location, or approval states.
- Tenant/resource/context cannot be completely captured.
- No reliable invalidation mechanism exists.
- Stale decisions could cause regulatory violations or severe data leaks.

Low-sensitivity results may be cached briefly while privileged actions always revalidate. The aim is balancing latency, availability, and decision freshness grounded in your threat model—not maximizing hit ratios blindly.

## 4. Distinguishing related cache types

| Cache type | Stored data | Primary risks |
|---|---|---|
| Authorization decision cache | Allow/deny for a specific context | Stale decisions or wrong context |
| Permission/role cache | Aggregated permissions for a principal | Revoked roles take effect too slowly |
| Relationship/membership cache | User-team-project-tenant relationships | Access under stale relationships or tenants |
| Policy bundle cache | Loaded/compiled policies | Evaluating outdated policy versions |
| Token introspection cache | Token active status, subject, scope, or state | Revoked tokens remain accepted |
| Session cache | Session state and login metadata | Session fixation, stale sessions, or replay |
| Resource/data cache | Object contents or API responses | Cross-user/cross-tenant data leaks |
| Query/result cache | Database/search query outputs | Over-privileged results or stale data |

One cache cluster may hold multiple data types, but namespaces, key schemas, TTLs, access policies, and invalidation semantics must be separated. Never use a single cache entry like `user_is_admin=true` across all resources and all actions.

## 5. Identifying decision context before building cache keys

An authorization decision is typically a function of multiple inputs:

\[
Decision = Policy(Subject, Action, Resource, Context, PolicyVersion)
\]

Attributes that can affect outcomes:

- **Subject:** user ID, service identity, client ID, groups, roles, and account status.
- **Action:** read, create, update, delete, approve, export, impersonate, or specific operation.
- **Resource:** object type, ID, owner, classification, and state.
- **Tenant:** current tenant, membership, and permitted cross-tenant relationships.
- **Context:** time, network zone, device posture, MFA freshness, risk score, and request purpose.
- **Policy version:** active rule version, relationship schema, or policy bundle.
- **Credential/session state:** token/session version, revocation epoch, or authentication strength.

Not every policy uses every attribute. However, cache keys must capture every input capable of changing the outcome. If a policy depends on `MFA age` while the key omits authentication freshness, an allow decision from a freshly MFA'd session can be reused after the session no longer qualifies.

## 6. Designing safe cache keys

A cache key uniquely identifies one decision. Overly short keys cause distinct contexts to collide; overly broad keys complicate management or cause high cardinality.

A generalized structure:

```text
authz:v3:{policy-version}:{tenant}:{subject}:{action}:{resource-type}:{resource-id}:{context-fingerprint}
```

This is an illustrative example. Systems must canonicalize and encode each component safely, avoiding ambiguous string concatenation or delimiter collisions.

Principles:

- Include tenant or security domain whenever policies are tenant-scoped.
- Include verified subject/client/workload identity.
- Include the specific action; `read` and `delete` must never share keys.
- Include resource type and resource identifier when policies depend on objects.
- Include policy version or authorization epoch.
- Include a context fingerprint for dynamic attributes affecting policy.
- Normalize casing, encoding, and identifiers under one consistent rule.
- Never use unverified client-declared values as identity keys.
- Never place raw tokens, cookies, or secrets inside cache keys.

### 6.1. Never cache solely by role

A role like `editor` may permit editing project A without permitting editing project B; it may permit reading without permitting exporting; it may apply in tenant X without applying in tenant Y. Keys containing only a role erase these boundaries.

### 6.2. Canonicalization and collisions

If two distinct input sets produce the same key due to missing delimiters or inconsistent normalization, caches can return wrong decisions. Use structured encoding, hash canonical serializations, and version schemas. Never blindly lowercase identifiers if the underlying system is case-sensitive.

### 6.3. Context fingerprints

Under ABAC, context may carry many fields. Build fingerprints from the exact subset of attributes the policy uses. Define which fields are included, canonicalization rules, and validity durations. Never dump all request headers or personal data into keys; include only necessary attributes and avoid storing raw PII.

## 7. Cache keys and tenant isolation

In multi-tenant SaaS, tenants form part of the security boundary. One subject may belong to multiple tenants with different roles; identical resource IDs can exist across tenants.

Mitigations:

- Derive tenant context from server-side verified memberships/identities.
- Include tenant ID in cache keys whenever decisions depend on tenant.
- Verify resources genuinely belong to the tenant in the policy/data layer.
- Never trust client-sent `X-Tenant-ID`, query parameters, or body fields without verifying tenant-switch authority.
- Partition caches or namespaces by tenant where suitable.
- Ensure invalidating tenant A cannot inadvertently wipe or alter tenant B's entries.
- Verify shared caches, local caches, and replicas preserve identical boundaries.
- Avoid short keys like `user:123:can-read` spanning all tenants/resources.

Tenant isolation must exist at both the cache layer and the data access layer. A proper cache key will not rescue a handler that skips object authorization after receiving a cache hit.

## 8. Allow caching and deny caching

Caches can store `allow`, `deny`, or `indeterminate` decisions. Each carries different risks.

- **Allow cache:** increases stale-privilege risk when permissions are revoked.
- **Deny cache:** can keep users blocked after permissions are granted, causing availability or support issues.
- **Indeterminate/error cache:** caching transient errors as deny/allow decisions can prolong unintended behavior.

Never turn PDP errors into allow decisions. If error caching is needed, distinguish error types, use very short durations, and define fallback policies. Typically, errors or indeterminate results should not be cached as allow.

Negative caching helps curb repeated invalid lookups, yet needs tuned TTLs and invalidation when memberships/permissions are granted. On routes involving immediate onboarding or post-action permission grants, long deny caches leave valid users inexplicably blocked.

## 9. TTL and the stale-decision window

TTL governs how long a cached entry remains valid. Longer TTLs boost hit ratios but widen the stale-decision window.

Base TTLs on:

- Resource/action sensitivity.
- Frequency of role, membership, and policy changes.
- Emergency revocation requirements.
- Invalidation event latency.
- Sync lag across regions/replicas.
- Consequences of stale allows versus stale denies.
- Compliance and SLA requirements.

Directional guidance, not universal defaults:

| Decision type | TTL approach |
|---|---|
| Public metadata with no sensitive data | Longer TTL possible if policy is stable |
| Routine read access | Short-to-medium TTL with invalidation |
| Frequently changing memberships/roles | Short TTL and event invalidation |
| Admin/destructive/financial actions | Revalidate or very short TTL plus step-up |
| Disabled accounts/revoked tokens | Fast revocation mechanisms, not just waiting out TTL |
| Policy bundles | Bound to policy version with controlled rollout |

TTL is not an absolute expiration if hits refresh it. Avoid unbounded sliding expirations on allow decisions, as entries can survive indefinitely simply by being accessed continuously.

## 10. Invalidation when permissions change

Invalidation stops stale entries from being used when policies or permission data change. Common triggers:

- User disabled or deleted.
- Role/permission added, edited, or revoked.
- User leaves a group/team/project/tenant.
- Resource changes owner, classification, or state.
- Token/session revoked.
- Policy bundle or relationship schema updated.
- Tenant suspended or plan/entitlements changed.
- Device/risk/MFA context changed.

### 10.1. Invalidation by subject/resource

Entries for a subject, resource, or tenant can be deleted directly. This requires indexes or tags to locate affected entries. Flushing the entire cache is simple but risks cache stampedes and PDP overload.

### 10.2. Version/epoch strategy

Another approach embeds a version or authorization epoch into keys. When roles/memberships change, increment the epoch; new keys no longer match stale entries. Example:

```text
authz:v3:tenant-7:user-42:epoch-18:invoice:read:invoice-900
```

When the epoch bumps from 18 to 19, old entries cease to be looked up. However, the epoch source must be updated and read consistently; caching a stale epoch still lets old decisions survive.

### 10.3. Event-driven invalidation

Policy services or identity systems can emit events such as `membership.revoked`, `role.changed`, or `resource.owner_changed`. Consumers process events and purge matching entries.

Event invalidation needs:

- Event IDs to prevent duplicate processing.
- Versions/sequences to detect out-of-order events.
- Retries and dead-letter handling.
- Monitoring for consumer lag and dropped events.
- Periodic reconciliation against authoritative data stores.
- Never acknowledging invalidation complete until caches actually update per required semantics.

Event-driven invalidation shrinks stale windows without guaranteeing zero staleness on its own. Measure end-to-end delay from permission change until all PEPs/regions stop honoring stale decisions.

## 11. Consistency in distributed systems

Systems with multiple API instances, gateways, regions, and cache tiers can observe different permission states briefly.

Common models:

- **Strong consistency:** every read sees recent updates per store semantics; higher cost and latency.
- **Eventual consistency:** updates propagate gradually; stale windows exist.
- **Bounded staleness:** system bounds how stale data may become.
- **Version-based consistency:** consumers accept only entries matching the current version/epoch.

Choose models per risk. Transferring funds, granting admin rights, or deleting resources may require reading fresh permission state or revalidating; low-sensitivity metadata reads may tolerate bounded staleness.

### 11.1. Invalidation fan-out

When one user holds thousands of cache entries across instances, deleting each key individually is costly. Subject epochs or namespace versions invalidate in bulk. Avoid out-of-sync epoch increments or instances clinging to stale epochs.

### 11.2. Multi-region

Region A may receive revocation events before region B. When permissions are revoked, clarify which regions may still permit requests and for how long. Consider global revocation epochs, synchronous checks for sensitive actions, or constraining permissions in regions lagging on updates.

### 11.3. Clocks and expiration

Time-based TTLs must account for clock skew. Synchronize clocks, use monotonic clocks for local durations where appropriate, and prevent clock rollbacks from extending cache lifetimes. When receiving timestamps from events or clients, never treat them as the sole trusted time source.

## 12. Cache poisoning and write controls

Cache poisoning occurs when an attacker causes the system to store or serve corrupted entries. In authorization caches, a forged `allow` entry grants unauthorized access.

Risk vectors:

- Clients controlling part of the cache key or cache namespace.
- APIs allowing callers to write permissions/decisions directly into cache.
- An overly privileged cache-writing service getting compromised.
- Unsafe serialization/deserialization or key collisions.
- Caches shared across environments or tenants.
- Replicas/restores reloading stale entries without version checks.
- Cache keys constructed from unauthenticated inputs.

Mitigations:

- Allow only trusted PDPs or dedicated service identities to write decision entries.
- PEPs never accept decisions from client requests or query parameters.
- Enforce network isolation, authentication, and ACLs on cache stores.
- Separate read/write/admin rights and namespaces by environment.
- Canonicalize keys and version schemas.
- Harden serialization formats; avoid deserializing arbitrary objects.
- Bound TTLs and verify policy version/epoch on read.
- Audit writes, flushes, restores, and configuration changes.
- Never use cache keys as secrets or authorization tokens.

## 13. Protecting cache stores and credentials

Authorization caches hold sensitive metadata such as subject IDs, tenants, roles, relationships, and policy outcomes. Even without storing tokens, cache contents can reveal permission structures and internal data.

Infrastructure controls:

- Expose cache endpoints only on required private networks/subnets.
- Enable TLS or mTLS when traffic crosses untrusted networks.
- Enforce authentication and ACLs per service identity.
- Separate application permissions from cache administration permissions.
- Never share one admin credential across all services.
- Rotate secrets and govern secret manager access.
- Encrypt persistence/snapshots/backups per policy.
- Restrict shell/debug consoles and administrative commands.
- Audit flushes, key scans, exports, restores, and configuration changes.
- Monitor unusual connections, abnormal commands, and eviction policy modifications.

Never write access tokens, refresh tokens, cookies, or private keys into cache keys/values unless a dedicated credential store architecture requires it with corresponding controls. Authorization caches should hold only minimal decision outputs, never copies of entire principal objects.

## 14. Negative caching and handling newly granted permissions

Negative caching stores deny or "no membership" results briefly to avoid repeated queries. However, when an admin grants permissions, stale deny entries can keep valid operations failing.

Design:

- Tune deny TTLs to permission-grant frequency and operational criticality.
- Invalidate immediately when memberships/permissions are created or updated.
- Use versions/epochs rather than relying solely on entry deletion.
- Return consistent errors with correlation IDs for support investigation.
- Never silently fall back to allow merely because deny caches lag.
- For provisioning workflows, await invalidation confirmation before reporting completion when needed.

Avoid one long TTL for all denies. Denies from static policies can be cached longer than denies from temporary missing memberships or transient service errors.

## 15. Contextual and time-based authorization

ABAC can depend on time, IP/network zone, device, MFA freshness, risk score, or resource state. These values shift while cached entries still have remaining TTL.

Examples:

- Access valid only during working hours.
- Admins require MFA within the last 10 minutes before an action.
- Devices must remain compliant.
- Elevated risk scores trigger step-up requirements on sessions.
- Resources transition from `draft` to `approved`.

Mitigations:

- Identify which context attributes genuinely alter policy outcomes.
- Include context fingerprints in keys when reliably capturable.
- Cap TTLs so they never outlive policy condition expiration.
- Revalidate dynamic context prior to sensitive actions.
- Avoid caching volatile risk scores or device posture long.
- When context is missing or unknown, fail safely via deny/step-up policy.

For time-based policies, cap TTLs at the next state-transition boundary. For example, if access ends at 17:00, an allow entry must never survive past 17:00 simply because the default TTL is 15 minutes.

## 16. Authorization caches vs. token/session caches

Token caches store token verification or introspection results; session caches store login states. Authorization caches store decisions on whether a principal can execute an action on a specific resource.

A token may remain valid while the user's permissions were revoked. Conversely, a user may hold permissions while their access token expired or session was revoked. Evaluate both layers separately.

A checking flow may include:

1. Authenticate credentials and check expiry/revocation per policy.
2. Construct a trusted principal with identity, issuer, audience, and authentication context.
3. Assemble authorization inputs from principal, action, resource, and tenant.
4. Query the authorization cache using a fully contextualized key.
5. On miss/stale, invoke the PDP and store results with bounded TTL/version.
6. Enforce the decision prior to handlers/side effects.

Never treat a token introspection cache hit as an automatic allow for every route. Token validity and resource permissions are independent checks.

## 17. Resource/data caches and confused authorization risks

Applications may cache responses or objects post-authorization. If data cache keys omit user/tenant or handlers skip permission re-checks, responses built for high-privilege users can be served to others.

Principles:

- Separate decision caches from resource/response caches.
- Authorization must run before returning cached data, unless the cache layer enforces identical policies itself.
- Partition data cache keys by tenant/principal or classification/access scope.
- Never assume a decision cache hit proves a data cache entry matches the caller's scope.
- Invalidate data caches when resource owners, classifications, or permissions change.
- Inspect CDNs, reverse proxies, application caches, ORM caches, and DataLoader caches.
- Never store sensitive responses in shared public caches without explicit policy.

A route may enforce authorization properly while the CDN caches the wrong response; or data caching may be isolated while stale authorization decisions allow access. Test both independently.

## 18. Failure modes: unavailable caches, timeouts, and stale state

When caches fail, PEPs need explicit fallback policies. Three primary options exist:

- **Fail closed:** deny or return a temporary error when permissions cannot be verified.
- **Fallback to PDP:** bypass the cache and evaluate directly if the PDP remains healthy.
- **Use bounded stale entries:** serve stale entries strictly within a policy-approved limit.

Never fail open by default. When caches error, never infer permission simply because an earlier request succeeded.

### 18.1. Cache miss storms

Bulk flushes or synchronized expirations can send surges of requests to the PDP, causing overload. Mitigations include TTL jitter, request coalescing, single-flight, rate limiting, and capacity planning. Ensure anti-stampede techniques never extend stale allows beyond the allowed window.

### 18.2. Stale-while-revalidate

Stale-while-revalidate improves availability by serving slightly stale entries during asynchronous refresh. For authorization, apply only to actions assessed as acceptable; set strict stale limits and prohibit across admin/destructive actions.

### 18.3. Evictions and memory pressure

Caches may evict entries before TTL under memory pressure. PEPs must treat evictions as cache misses without falling back unsafely. Monitor eviction rates, memory, fragmentation, and key cardinality.

## 19. TTLs, refreshes, and asynchronous invalidation

Some systems refresh entries proactively before expiry; others recompute post-expiry. Proactive refreshes can race between policy versions or between revocation and refresh.

Controls:

- Refreshes must read the current policy version/epoch.
- Never overwrite newer entries with older in-flight responses.
- Use compare-and-set or version checks where supported by the cache store.
- Ensure invalidation events cannot be overwritten by in-flight refreshes.
- Cap retries when the PDP errors.
- Measure propagation delay from policy change to all cache nodes.
- Run periodic reconciliation to catch missed consumer events.

Example: at 10:00 the PDP starts computing an allow under policy version 12; at 10:00:01 an admin revokes the permission and bumps version to 13; if the stale response arrives at the cache after the invalidation event, version 12 could overwrite fresh state. Cache writes must check versions to reject stale results.

## 20. Observability and auditing

Monitoring authorization caches must answer: is caching improving performance, are decisions contextually accurate, and do stale windows stay within policy?

Useful metrics:

- Hit/miss ratio by service, route, and decision type.
- Lookup latency and PDP evaluation latency.
- Entry age at time of use.
- TTL distribution and eviction rates.
- Invalidation event lag, failures, and retries.
- Policy version/epoch mismatches.
- Cache backend availability, timeouts, and connection errors.
- Negative-cache hits and denial duration post-grant.
- Stale allow/deny usage by action class.
- Key cardinality and memory consumption.
- Cache stampedes, request coalescing, and PDP load.

Audit events should record principal reference, tenant, action, policy-compliant resource type/ID, allow/deny, policy version, cache hit/miss, entry age, and correlation ID. Never log tokens, cookies, secrets, or full resource payloads.

### 20.1. Anomaly detection

Monitor for:

- Allow decisions served under old policy versions after revocation.
- Tenants exhibiting unusual cache hit rates or key cardinality.
- Cache writes originating from non-PDP identities.
- Invalidation consumers lagging or disconnected.
- Cache entries carrying TTLs exceeding policy bounds.
- Cache keys missing tenant/action/resource segments.
- Sudden cache miss spikes after deployments or flushes.
- Cache stores receiving connections or admin commands off-baseline.
- Deny caches blocking users long after permissions were granted.

Avoid logging full cache keys if they embed sensitive identifiers; log hashes/fingerprints alongside permitted fields.

## 21. Controlled testing of authorization caches

Testing must specify services, policy engines, cache tiers, tenants, subjects, resources, actions, and permitted permission edits. Use test identities and synthetic data; never alter real users' permissions or flush production caches outside approved plans.

Reference procedure:

1. **Confirm scope:** list PEPs, PDPs, cache stores, authoritative policy sources, services, and environments.
2. **Review key schemas:** verify subject, tenant, action, resource, context, and policy version coverage.
3. **Test cross-tenant isolation:** create two test tenants with matching resource IDs and confirm entries never share.
4. **Test action separation:** an allow for `read` must never apply to `delete`, `export`, or `admin`.
5. **Test permission revocation:** grant access, warm cache, revoke permission, and measure how long stale entries persist.
6. **Test permission grants:** populate deny entry, grant permission, and verify invalidation/epochs activate new access.
7. **Test resource changes:** change owner or classification and verify stale decisions invalidate.
8. **Test context shifts:** alter MFA freshness, device posture, or time windows and confirm stale context is rejected.
9. **Test policy rollouts:** bump policy version and verify older-version entries are rejected past limits.
10. **Test event ordering:** simulate duplicate, delayed, and out-of-order invalidation events in testing.
11. **Test cache outages:** make test caches unavailable and verify fail-closed or PDP fallback per policy.
12. **Test stampedes:** apply bounded test load to verify request coalescing, TTL jitter, and PDP capacity.
13. **Test cache ACLs:** confirm only permitted identities can write, flush, or read sensitive namespaces.
14. **Test observability:** verify hit/miss, age, policy version, and invalidation lag log without leaking credentials.
15. **Retest:** verify remediation and measure stale windows post-deployment.

Never flush cluster-wide production caches or forge live cache decision entries to prove flaws. Use test namespaces, test identities, synthetic policies, and isolated cache instances.

## 22. Recording findings and prioritizing remediation

An authorization cache finding should document PEP/PDP, cache tier, key schema, TTL, invalidation path, policy version, action/resource/tenant context, evidence, and owner. Never put tokens or raw cache credentials into reports.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Cache key contains only subject or role | Allow reused across wrong resource/action/tenant | Add complete decision context |
| Missing tenant in key | Cross-tenant access | Tenant-scoped keys and data-layer checks |
| Allow TTL overly long | Revoked privileges stay active | Risk-aligned TTLs, epochs, and invalidation |
| Lost invalidation events | Prolonged stale decisions | Retries, reconciliation, and event lag monitoring |
| Policy version omitted from key | New policies honor stale results | Versioned keys and write-time version checks |
| Cache store writable by arbitrary apps | Cache poisoning to forged allows | ACLs, PDP-only writes, and auditing |
| Cache outage falls back to allow | Authorization bypass on failure | Fail closed or fallback to PDP |
| Deny cache not invalidated | Valid users blocked | Short negative TTLs and grant invalidation |
| ABAC context omitted from keys | Stale decisions ignore device/MFA/time | Context fingerprints, bounded TTLs, and revalidation |
| Shared data cache lacks principal/tenant | Cross-user response leakage | Partition data cache keys and check permissions |
| Refresh overwrites recent revocation | Revoked allows resurrected | Versioning/CAS and race-safe invalidation |

Prioritize by protected action, data sensitivity, tenant count, stale window, and cache writeability. A stale allow on admin or fund-transfer actions demands far higher urgency than a stale deny delaying onboarding.

## 23. Example: authorization cache for multi-tenant SaaS

A SaaS platform hosts multiple tenants. `GET /projects/{id}` checks whether the user holds `project:read`; `DELETE /projects/{id}` requires `project:delete` and membership in the matching tenant. The policy engine aggregates roles, team memberships, and project ownership from multiple sources.

Cache design:

- PEP verifies access tokens before constructing principals.
- Tenant context resolves from server-side verified memberships.
- Cache keys incorporate policy version, tenant, subject, action, resource type/ID, and required context fingerprints.
- The PDP is the sole identity permitted to write authorization decisions.
- Allow/deny entries use action-specific TTLs; delete/admin actions require revalidation or very short TTLs.
- Membership/role/resource-owner changes emit versioned invalidation events.
- PEPs verify epoch/version before honoring entries.
- Cache stores enforce TLS, ACLs, and network isolation; apps read only required namespaces.
- Data caches maintain separate tenant-partitioned keys; authorization is still checked before returning objects.
- Metrics track hit/miss, entry age, policy version, and invalidation lag.

In testing, the team created two tenants with identical project IDs. User A could read the project in tenant A but lacked access in tenant B. They warmed the cache for tenant A, then called the route for tenant B and verified proper cache miss/denial. Next, they warmed an allow and revoked membership, measuring the interval until all instances rejected requests. Finally, they brought down the test cache and verified APIs fell back to the PDP or failed closed rather than honoring stale allows indefinitely.

## 24. Monitoring authorization cache changes

Authorization caches shift whenever policies, roles, relationship schemas, cache keys, TTLs, stores, invalidation events, or PEP code change.

Track:

- Cache key schemas and versions.
- TTLs, stale limits, and negative-cache policies.
- Policy bundles/versions and authorization epochs.
- Invalidation topics, event schemas, consumer groups, and retry policies.
- Cache ACLs, network exposure, credentials, and encryption settings.
- PEP/PDP deployments and fallback behavior.
- New context attributes added to ABAC.
- Tenant mappings, memberships, and resource ownership models.
- Data cache/CDN keys and authorization ordering.
- Multi-region replication and consistency settings.
- Flushes, restores, eviction policies, and cache snapshots.

Put key schemas, TTL policies, and invalidation contracts under version control. Changes widening stale windows or broadening cache write permissions require access-control/security owner review. Use policy-as-code or contract tests to catch keys lacking tenant/action/resource and TTLs exceeding bounds.

Useful metrics:

- Percentage of authorization decisions cached by action class.
- P50/P95/P99 cache lookup and PDP latencies.
- Actual post-revocation stale-decision window.
- Invalidation delivery success and consumer lag.
- Count of entries evaluated under outdated policy versions.
- Cache writes from unauthorized identities.
- Cross-tenant test failures and authorization regressions.
- Percentage of deny caches lingering post-grant.
- PDP request surges during cache misses/flushes.
- Count of stale-while-revalidate exceptions and their expirations.

## 25. Common misconceptions

- **"Caching only affects performance."** Authorization caches directly decide who gets access.
- **"Once a user logs in, `is_allowed=true` can be cached."** Access still depends on action, resource, tenant, and context.
- **"Short TTLs always solve revocation."** Invalidation delays, replication, and clock skew can still extend stale windows.
- **"Event invalidation guarantees instant effect."** Events can lag, drop, or arrive out of order.
- **"Deny caching is harmless."** Stale denies block newly authorized users.
- **"A user ID in the cache key is enough."** Keys must capture every input the policy evaluates.
- **"Valid token means cached authorization allows are still valid."** Token/session validity and resource permissions are distinct layers.
- **"Cache stores inside private networks don't need ACLs."** Internal workloads can be compromised or misconfigured.
- **"Stale-while-revalidate fits all actions."** Admin/destructive actions normally require fresher decisions.
- **"Cache flushes are the simplest invalidation."** Broad flushes trigger stampedes and disrupt availability.
- **"Decision caches and response caches are the same."** Each has distinct keys, payloads, and risks.
- **"High hit ratio means the cache is safe."** Hit ratios do not measure correctness or stale decisions.

## 26. Authorization cache review checklist

- [ ] Are PEP, PDP, cache stores, and authoritative policy sources identified?
- [ ] Are decision caches, permission caches, token/session caches, and data caches separated?
- [ ] Do cache keys include subject, tenant, action, resource, and required context?
- [ ] Are keys canonicalized/versioned and collision-resistant?
- [ ] Are raw tokens, cookies, and client-supplied identities excluded from keys?
- [ ] Do allow, deny, and error/indeterminate decisions have distinct TTLs and semantics?
- [ ] Do TTLs bound stale windows proportionally to action sensitivity?
- [ ] Does invalidation trigger when roles, memberships, resources, or policies change?
- [ ] Do invalidation events enforce retries, dedupe, ordering, monitoring, and reconciliation?
- [ ] Are policy versions/epochs verified at both lookup and write time?
- [ ] Have multi-region consistency and clock skew been evaluated?
- [ ] Is dynamic context like MFA, device, time, and risk keyed or revalidated?
- [ ] Do cache stores enforce network isolation, TLS, ACLs, credential rotation, and auditing?
- [ ] Are only PDPs/trusted identities permitted to write decision entries?
- [ ] Do cache outages, miss storms, evictions, and refresh races have safe fallbacks?
- [ ] Are negative caches invalidated when new permissions are granted?
- [ ] Do resource/data caches maintain independent keys and authorization ordering?
- [ ] Do metrics measure entry age, stale windows, invalidation lag, and policy versions?
- [ ] Do tests cover cross-tenant isolation, action separation, revokes/grants, context shifts, and cache outages?
- [ ] Do stale-policy exceptions have owners, rationales, and expirations?

## Conclusion

Authorization caches reduce latency and load on policy engines, yet every cache hit reuses an access decision. Safe design requires keys capturing full subject, action, resource, tenant, and context; risk-aligned TTLs; reliable invalidation/versioning; hardened cache stores; and fallbacks that never turn errors into access. When stale windows are measured, revoke/grant flows are tested, and decision caches are separated from data caches, organizations optimize performance without eroding authorization boundaries.
