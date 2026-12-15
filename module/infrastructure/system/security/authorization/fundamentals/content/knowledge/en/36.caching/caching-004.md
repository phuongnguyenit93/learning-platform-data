# Invalidate on Role Change: Safely Invalidating Authorization Caches

## 1. The problem: permissions changed, yet the cache still allows

In an authorization system, every request typically needs to check the **subject**, **action**, **resource**, and **context**. To reduce query time for memberships, roles, permissions, ACLs, or the Policy Decision Point (PDP), an application can temporarily store `ALLOW/DENY` decisions and related data in cache. Performance improves, but the cache also becomes part of the security boundary.

Suppose employee An belongs to tenant Acme and has role `REPORT_ADMIN`, allowed to call `report.export`. At 09:00, the `ALLOW` result is stored in Redis for 15 minutes. At 09:02, an administrator revokes the role. If at 09:03 the application still fetches the old `ALLOW` from cache, An can export data after permission was revoked. Having the database store the new role does not ensure every access point enforces the new permission.

**Invalidate on role change** is the process of ensuring cached data depending on roles, permissions, or memberships becomes **no longer usable to grant access** when those facts change. This lesson belongs to the **Caching** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, connecting directly to RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policies, auditing, and unauthorized access testing.

After this lesson, learners can:

- Identify caches containing permission decisions or permission-filtered data.
- Distinguish a single user's role change, editing a role definition, and membership/ACL changes.
- Design cache keys and invalidation mechanisms that do not mix data across users, tenants, resources, or policy versions.
- Choose between TTL, event-driven eviction, versioned keys, and permission checks from an authoritative source.
- Define bounds on revocation latency and handle cache/PDP incidents with `fail closed` where required.
- Test scenarios for permission revocation, granting permissions, role changes concurrent with requests, message bus failures, and stale JWT sessions.

## 2. Distinguishing authentication from authorization

**Authentication** proves the identity of a subject, for example via a valid session cookie or access token. **Authorization** decides whether that subject is allowed to operate on a specific resource in the current context.

A valid session does not imply membership or roles remain valid. After a role is revoked, a user may still stay logged in normally while no longer having the `report.export` permission. Thus:

~~~text
authenticated(subject) = true

authorize(
  subject = user-An,
  action = report.export,
  resource = report/2026,
  context = tenant-Acme + current-membership + policy
) = DENY
~~~

You cannot merely clear browser data or hide an Export button to protect an API. The server-side **Policy Enforcement Point (PEP)** must obtain current facts or a cached copy meeting revocation latency requirements. The **Policy Decision Point (PDP)** computes the decision, while the **Policy Information Point (PIP)** supplies roles, groups, tenant state, ACLs, and resource attributes.

## 3. Which caches are affected when a role changes?

A role change can impact more cache layers than a single `user_permissions` key:

| Cache layer | Typical stored content | Risk when role changes |
| --- | --- | --- |
| Permission cache | User's permission set within a tenant | Continues seeing revoked permissions |
| Authorization decision cache | `ALLOW`/`DENY` for user–action–resource | Uses stale decision |
| Role definition cache | Mapping role → permissions | All users holding the role may use stale mapping |
| Membership/group cache | Which tenant and groups the user belongs to, and status | User removed from tenant is still accepted |
| Resource/ACL cache | Owner, share grants, classification, object tenant | Object-level permission changed without taking effect |
| Response/data cache | GET JSON, search results, facets, export manifests | Returns previously viewable data now unauthorized |
| Session/token claims | `roles` or `permissions` embedded in JWT/session | Unexpired token still carries old permissions |
| Local L1 cache | In-RAM copy on each API instance | Redis cleared yet node still holds `ALLOW` |
| CDN/proxy/browser cache | Personalized HTTP responses | Others or former user receive data from off-server cache |

**Not every cache needs the same deletion approach.** A document content cache can be shared if responses are always permission-checked at serve time. A personalized response cache must be isolated by identity, tenant, permissions, and policy, or never stored in a shared tier.

## 4. "Role change" encompasses different scenarios

Removing a role from a user is just one case. Build a dependency matrix:

| Change | Affected scope | Data needing refresh |
| --- | --- | --- |
| Revoke An's `REPORT_ADMIN` role in Acme | User An × tenant Acme | An's membership/permission/decision caches in Acme |
| Grant `EDITOR` role to Binh | Binh × tenant | Old `DENY` decisions may expire/invalidate |
| Modify `REPORT_ADMIN` definition: remove `report.export` | Every user holding that role within policy scope | Role mapping and all dependent decisions |
| Change ABAC policy on `clearance` | Set of subjects/resources matching the policy | Policy cache and related decisions |
| Remove user from tenant or lock account | User × tenant or entire account | All permissions within revoked scope |
| Revoke document grant/ACL | Document × granted user/group | Decisions on document and derived data |
| Change document owner/classification | One resource, potentially many subjects | ACL/resource attributes and related decisions |
| Change group/project membership | Users or resources depending on group | Membership/group and relationship-based decisions |

The invalidation scope must cover conditions that genuinely affect the decision. If the system combines RBAC with ABAC, ACLs, and tenants, incrementing only the role version does not cover changes in clearance, membership, owner, or policy conditions.

The safe approach is to identify **authoritative state sources**, change types, and corresponding revisions rather than guessing from the final URL called by the user.

## 5. Permission revocation time window must be defined upfront

No single cache strategy fits every action. The system must define **revocation consistency**: after a permission change commits, how soon must new requests reflect the new permission?

| Requirement level | Example | Selectable strategy |
| --- | --- | --- |
| Must guarantee at action commit time | Money transfer, granting admin, deleting sensitive data | Check permissions from authoritative source within appropriate transaction/commit boundary |
| Near real-time, within defined technical bound | APIs reading confidential data, exports | Authoritative revision + active invalidation + session control |
| Accepts short delay with clear threshold | Certain UIs or low-sensitivity features | Short TTL + event-driven invalidation + monitoring |
| Public data, user-independent | Public product descriptions | Standard caching, no role-based key needed |

**TTL does not mean immediate revocation.** If an `ALLOW` decision is cached for 15 minutes, a user can keep being granted access for nearly 15 minutes after role revocation unless another mechanism exists. Event-driven invalidation also does not guarantee zero revocation time, because events can be delayed, lost, or not yet processed by all nodes.

Define the reference milestone: does "permission revoked" count from when the change commits at the permission source, when a message is emitted, or when all PEPs confirm the new version? For sensitive functions, the safe anchor usually ties to **commit at the authoritative source** and a check right before side effects.

## 6. What dependencies does a permission decision have?

Consider the policy:

~~~text
canReadDocument(subject, document, context) =
    authenticated(subject)
    AND activeMember(subject, document.tenant_id)
    AND roleAllows(subject.roles, "document.read")
    AND subject.clearance >= document.classification
    AND (
      document.owner_id == subject.id
      OR document.visibility == "TENANT"
      OR hasGrant(subject, document, "read")
    )
    AND policyAllows(context)
~~~

An `ALLOW` depends on:

1. Current identity and session.
2. User's membership, roles, and groups in the right tenant.
3. Role → permission mapping.
4. ABAC attributes: clearance, classification, account status, timestamp.
5. Object-level ACL and owner relationship.
6. Policy version and context conditions.
7. Potentially also permissions on a parent resource or organization.

A cache key containing only `user_id` and `document_id` cannot represent all those dependencies. Conversely, stuffing all sensitive attributes into the key can leak metadata via Redis logs and metrics. Prefer **versions/revisions** or controlled fingerprints over unnecessary raw attributes.

## 7. Three invalidation strategies and how to combine them

### 7.1 TTL: bounding lifetime

Each entry lives for at most a short duration.

~~~text
key: authz:tenant-Acme:user-An:document.read:doc-41
value: ALLOW
ttl: 30s
~~~

Pros: simple, bounds staleness under normal system conditions. Cons: an `ALLOW` entry can still be used after role revocation until expiration; actual duration also depends on local caches, CDNs, and other caches.

TTL is a **fallback layer**, insufficient for operations needing immediate blocking after revocation.

### 7.2 Active event-driven eviction

When a role changes, the permission management service emits an event after commit. Consumers locate dependent keys, delete them from Redis/L1, and emit metrics.

~~~mermaid
flowchart LR
    A[Admin revokes role] --> B[DB commits permission update]
    B --> C[Outbox event]
    C --> D[Message broker]
    D --> E[Invalidation consumer]
    E --> F[Delete or mark stale in cache]
    F --> G[Subsequent requests must re-evaluate]
~~~

Pros: reduces stale cache lifetime compared to pure TTL. Cons: must handle retries, duplicates, lost events, offline consumers, races, and multiple cache nodes. Eviction is good for saving memory and reacting quickly, yet a message on a broker is not proof that every request will see the new permission.

### 7.3 Versioned keys and authoritative revisions

Instead of trying to delete every old key, each decision includes revisions of permission facts. After a role change, the revision increments, so new requests hit a new key.

~~~text
Before:
authz:tenant-Acme:user-An:mem-v7:policy-v12:document.read:doc-41
-> ALLOW

After role revocation:
authz:tenant-Acme:user-An:mem-v8:policy-v12:document.read:doc-41
-> cache miss -> DENY
~~~

Key `mem-v7` may remain in Redis until TTL expires, but it will not be read again if requests use **revision v8 fetched from an authoritative source**. This is a key advantage of versioned keys. However, if a request takes its revision from an **old JWT or a stale revision cache**, it can still access `mem-v7`. Thus, versioning only meets requirements when the revision read mechanism has appropriate consistency.

In practice, **revision + event eviction + TTL** are commonly combined: revisions protect correctness within trusted-source bounds; eviction cleans up old data; TTL assists memory reclamation and recovery when pipelines fail.

## 8. Designing revisions with the right scope

A system can use multiple version sources:

| Revision | When incremented? | Scope |
| --- | --- | --- |
| `membership_revision` | User gains/loses role, is locked, or changes membership | User × tenant |
| `role_definition_revision` | Role's permission mapping changes | Role or tenant/global policy scope |
| `policy_revision` | ABAC rules, precedence, default deny, or scope change | Tenant or global |
| `resource_authz_revision` | ACL, owner, classification, or visibility changes | Resource |
| `group_revision` | Group membership relationships change | Group/tenant |
| `session_revision` | Session/credential revoked per application model | Subject/session |

A separate column for every type is not strictly needed; a composite **authz epoch** per tenant or per user can be used when the model is simpler. Trade-offs:

- Revision **too broad**: every ACL change on one document invalidates the whole tenant's cache, causing massive misses.
- Revision **too narrow**: changing a role definition affects many users yet updates only one person, leaving stale permissions.
- Revision **without a consistent source**: cache key changes on one service while staying at the old version on another.

Dependency relationships must be documented explicitly. For instance, editing the `REPORT_ADMIN` rule tenant-wide must increment the mapping/policy revision applying to all users holding that role; you cannot only increment the membership revision of the administrator who edited the rule.

## 9. Cache keys: tenant, subject, action, resource, and versions

A sample key pattern for a decision cache:

~~~text
authz:v2:
  tenant={verifiedTenant}:
  subject={verifiedSubject}:
  membershipRev={membershipRev}:
  policyRev={policyRev}:
  resource={type}:{safeRef}:{authzRev}:
  action={registeredAction}:
  context={safeFingerprint}
~~~

In implementation, canonical keys can be hashed/HMACed to avoid excessive length or exposing IDs, though logical components must remain complete. Requirements:

- **Tenant** must come from verified membership and resource, never trusting client-supplied parameters.
- **Subject** must come from an authenticated session/token, never using a `userId` query parameter.
- **Action** must be explicit: `document.read` differs from `document.export` or `document.delete`.
- **Resource** must include ID and type; an ID `41` could exist for both a document and a payment.
- **Revisions** must cover all permission dependencies; if any are uncovered, do not cache that decision.
- **Context** must reflect conditions affecting results. For highly dynamic IP, time, risk score, or step-up, usually skip caching or set TTL to the shortest determined validity.
- Never store OTPs, raw tokens, document titles, emails, or secrets in cache keys, logs, or metrics.

If a key contains only `tenant + role + action`, it is unsuitable when permissions also depend on owner, ACL, or classification per resource. If a key contains only `user + action + resource`, it can mix permissions across tenants or across policy versions.

## 10. Atomic role write and revision increment flow

A common design flaw is updating the role first and incrementing the revision in another request. If the system crashes in between, the role changed while the version stayed old, causing requests to keep reading stale `ALLOW` entries.

When the source of truth is a database, update the role and revision **in the same transaction**. If emitting events, use a transactional outbox:

~~~sql
BEGIN;

-- Only accounts authorized to modify roles in the right tenant enter this flow.
DELETE FROM tenant_user_roles
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id
  AND role_id = :role_id;

-- For role versions used in caching, increment revision in the
-- same transaction as the membership change.
UPDATE tenant_memberships
SET authz_revision = authz_revision + 1
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id;

INSERT INTO authz_outbox (
    event_id,
    event_type,
    tenant_id,
    subject_id,
    created_at
) VALUES (
    :event_id,
    'membership.authorization_changed',
    :verified_tenant_id,
    :target_user_id,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

The example above illustrates structure; production code must verify whether a role actually changed, affected row counts, admin permission boundaries, and concurrency handling. If nothing changed, revision may not need incrementing; if a batch of changes occurred, the revision must reflect the entire commit.

**Do not emit events before transaction commit.** A consumer deleting cache early could allow another request to repopulate `ALLOW` from the old role before commit makes it stale again. Outbox publishing after commit ensures events reflect persisted state, while atomic revision ensures new keys cannot access previous-version permission data when the revision reader is authoritative.

## 11. Reading cache when permissions change

The server-side flow should proceed as follows:

~~~mermaid
flowchart TD
    A[Request with valid session] --> B[Verify tenant and resource]
    B --> C[Fetch permission revisions fresh enough for action]
    C --> D[Build cache key from subject action resource context revisions]
    D --> E{Valid entry exists?}
    E -- Yes --> F[Use policy-compliant decision]
    E -- No --> G[PDP evaluates current permission facts]
    G --> H{ALLOW / DENY / ERROR}
    H -- ALLOW or DENY --> I[Store in cache if policy permits]
    I --> F
    H -- ERROR --> J[Do not grant access, report safe error]
    F --> K[Execute with extra checks if action is sensitive]
~~~

A TypeScript example illustrating the idea:

~~~ts
type Decision = "ALLOW" | "DENY" | "ERROR";

async function authorizeDocument(
  ctx: VerifiedRequestContext,
  action: "document.read" | "document.export",
  documentId: string
): Promise<Decision> {
  const resource = await documentRepo.findWithinTenant(
    documentId,
    ctx.verifiedTenantId
  );

  if (!resource) return "DENY";

  // This component MUST return membership and revisions at the
  // consistency level defined for the action; do not trust roles from old JWTs.
  const snapshot = await authzSource.readAuthoritativeSnapshot({
    subjectId: ctx.subject.id,
    tenantId: ctx.verifiedTenantId,
    resourceId: resource.id,
    action
  });

  if (snapshot.kind === "UNAVAILABLE") return "ERROR";
  if (!snapshot.activeMembership) return "DENY";

  const key = makeAuthzCacheKey({
    tenantId: ctx.verifiedTenantId,
    subjectId: ctx.subject.id,
    action,
    resourceType: "document",
    resourceRef: resource.safeRef,
    membershipRevision: snapshot.membershipRevision,
    policyRevision: snapshot.policyRevision,
    resourceRevision: snapshot.resourceAuthzRevision,
    contextFingerprint: snapshot.contextFingerprint
  });

  const cached = await safeCache.get(key);
  if (cached === "ALLOW" || cached === "DENY") return cached;

  const result = await policy.evaluate({
    subject: ctx.subject,
    action,
    resource,
    verifiedFacts: snapshot
  });

  if (result.kind === "ALLOW" || result.kind === "DENY") {
    await safeCache.set(key, result.kind, { ttlSeconds: 20 });
  }
  return result.kind;
}
~~~

This is illustrative code, not a complete library. In real implementations, model return types as distinct success/error branches and access snapshot fields only after handling error branches; also define how to handle `safeCache` errors (typically bypassing cache to check via PDP, or denying when unable to evaluate safely).

Note: if the service already has to read all permission facts from the DB every time, the benefit of a decision cache may diminish. The revision source can be optimized, though consistency requirements are the deciding factor. For high-risk tasks, re-check permissions and state within a transaction right before writing data, as an in-flight request might have read an old version prior to the revocation commit (TOCTOU).

## 12. Event-driven invalidation in multi-instance systems

A production flow typically has multiple API instances, Redis L2, and local L1 caches:

~~~text
Role service --commit--> DB/outbox
                             |
                             v
                         Event bus
                        /    |     \
                       v     v      v
                   API-1   API-2  Background worker
                     |       |          |
                    L1      L1         L1
                      \      |         /
                              Redis L2
~~~

Upon receiving `membership.authorization_changed`, the consumer needs to make caches for the right `subject + tenant` stale. With versioned keys, consumers can clean up old keys or clear local revision caches; with index keys, related decision groups can be deleted. Never use `KEYS authz:*` to blindly scan and delete across a large Redis; prefer namespaces, controlled sets/indexes, bounded scans, or versioning.

Characteristics that must be handled:

- **Duplicate:** consumers must be idempotent; reprocessing an event must not grant wrong permissions.
- **Out-of-order:** event v7 may arrive after v8. Only apply higher versions or read-through from source; never overwrite v8 with v7.
- **Delay:** monitor latency from DB commit to invalidation; do not assume near-instantaneous without measuring.
- **Message lost:** periodically reconcile revisions/TTLs; never rely on best-effort Pub/Sub as the sole guarantee for revoking sensitive permissions.
- **Consumer offline:** a node that missed events must not keep trusting L1 indefinitely.
- **Event forgery:** authenticate producers and schemas; never let client requests forge "role updated" events to wipe or corrupt others' caches.
- **Multi-region:** ensure consistency strategies match replication lag and how users move across regions.

A good event includes at minimum `event_id`, `tenant_id`, `subject_id`, `new_revision`, `change_type`, and `committed_at`. There is no need to send full role lists, tokens, or sensitive ACLs over the bus if consumers only need invalidation.

## 13. Avoiding races between cache fill and role changes

Consider the scenario:

~~~text
T1: Request A reads membership revision=7, role=REPORT_ADMIN.
T2: A starts computing the ALLOW decision.
T3: Admin revokes role, DB commits revision=8.
T4: Consumer receives event and deletes old cache.
T5: A now writes the revision=7 ALLOW result into cache.
~~~

If the cache key is unversioned, the `ALLOW` entry gets "resurrected" after deletion. Mitigations:

1. Cache key binds the revision used to compute the decision: v7 results only go into the v7 namespace.
2. Where strong guarantees are needed, confirm the current revision before commit/cache fill or use fencing/CAS with a trusted version source.
3. For actions with sensitive side effects, re-check permissions and locks/versions at business commit time.
4. Prevent cache writes with results based on old revisions from overwriting newer-version entries.
5. Emit events/metrics detecting when authorization evaluation lags behind revision changes.

Versioned keys solve **requests after seeing v8** from wrongly reading v7's `ALLOW`. They do not automatically cancel requests already started before the role was revoked; that requirement demands a consistency model at the execution boundary. For read responses already sent prior to revocation, the system also cannot "take back" data; hence the boundary between blocking new requests and in-flight requests must be clearly defined.

## 14. JWTs and sessions retaining old roles

A self-contained access token (JWT) often carries `roles` or `permissions` claims from issuance time. When roles change, already-issued tokens **do not change themselves**. Even if Redis caches are cleared, if the PDP keeps trusting permissions inside an unexpired JWT, access may still be granted.

Options:

| Strategy | How it works | Limitations |
| --- | --- | --- |
| Short-lived access token | Old claims expire when the token expires | Still has a stale window during token lifetime |
| Token introspection | Server queries status/validity from a trusted source | Adds cost/latency; requires safe error handling |
| Session/authz revision | Token or session carries a version; server checks current version | Version must come from a sufficiently fresh source |
| Refresh/reissue | Require issuing a new token when permissions change | Old token still needs revocation/expiration mechanisms |
| Server-side opaque session | Permissions looked up from current session state | Must ensure session cache is properly invalidated |

You cannot claim "role changes take effect immediately" while APIs trust role claims from a 60-minute unexpired JWT without re-checking versions or membership. For high-risk actions, avoid trusting long-lived role claims; use authoritative permission facts at decision time.

If a user is locked or removed from a tenant, beyond decision caches, consider revoking sessions and tokens per policy. Changing a role in one tenant does not necessarily revoke account-wide login, yet all actions in that tenant must be evaluated under the new permissions.

## 15. Permission-bound data and HTTP response caches

Invalidating the decision cache is not enough if data layers keep returning stale responses:

- **List/search:** a cached `GET /reports` may contain documents the user can no longer read.
- **Facet/count:** `total=9` can reveal the existence of 4 newly forbidden documents.
- **Signed download URL:** a URL issued before revocation may remain usable until expiry without revocation measures.
- **CDN/Reverse proxy:** shared caching by URL while forgetting cookies/Authorization can leak data across users.
- **Frontend offline cache:** data already on a device cannot be guaranteed fully revocable remotely; data retention policies, expiry, and client protection are needed.

A permission-dependent response needs a cache key or cache policy covering **user/tenant/scope and relevant fact versions**. If safety is hard to prove, use `Cache-Control: private, no-store` per security needs; `no-store` prevents HTTP-compliant caching, though it does not replace API-level controls.

For search and export, perform security trimming before computing hits, totals, facets, cursors, or generating files. Role/membership changes must invalidate results depending on the changed scope; never just clear a single `canSearch` flag.

At file download endpoints, check permissions at request time; a link from a previous response is insufficient proof the user is still allowed to download.

## 16. Newly granted permissions also require invalidation

For example, `DENY` is cached for 10 minutes because Binh did not yet have the `EDITOR` role. At 10:01 the admin grants the role, yet the stale `DENY` cache keeps Binh unable to edit documents until 10:10. This is primarily a consistency/quality-of-service issue, though it can also break business workflows.

Therefore, when roles change, stale both **cached ALLOW** and **cached DENY** within the right scope. Do not delete only ALLOW entries. Specifically, caching "not found" results can conflate truly nonexistent resources with resources hidden by a 404 policy; after a user gains permission, the old 404 result should no longer be served.

However, caching `DENY` on untrusted data or decisions depending on rapidly changing conditions must also be weighed: use appropriate TTLs/versions so users are not denied longer than policy permits.

## 17. Caching PDP errors: never treat ERROR as permanent DENY

A PDP can time out or lose connectivity. Distinguish:

~~~text
ALLOW: valid decision, servable if policy allows caching
DENY: valid decision, cacheable per policy
ERROR/INDETERMINATE: no reliable decision yet
~~~

If the PDP errors, high-risk actions must be blocked via `fail closed`. However, do not cache an `ERROR` result as a `DENY` with a long TTL; after the service recovers, valid requests would continue being rejected due to the stale cache.

A reasonable fallback flow:

1. If the cache backend breaks while the PDP is still healthy, evaluate permissions directly.
2. If the required permission snapshot is unreadable and no copy meets required consistency, block execution; return an appropriate service error.
3. Never fall back to serving stale `ALLOW` simply because Redis or the PDP is unavailable.
4. Bound retries and monitor errors to avoid overloading the PIP/PDP.

For systems permitting degraded mode, scope and maximum latency must be transparently defined by action and resource; never apply to sensitive actions when revocation cannot be guaranteed.

## 18. Auditing permission changes and invalidation

A role change should leave both a **business trail** and a **cache validity trail** sufficient for investigation. Audit events typically include:

- Actor performing the change and target subject, role, tenant/scope.
- Action `role.assign` or `role.revoke` and the admin's authorization decision.
- Commit timestamp, before/after membership/policy revisions, change ID.
- Event ID linking outbox and consumers.
- Invalidation emission/receipt status, number of acknowledging nodes if needed by the system.
- Which version subsequent sensitive requests were evaluated against.

Example:

~~~json
{
  "event_type": "authorization.membership_changed",
  "event_id": "evt-108",
  "change_id": "chg-71",
  "actor_id": "admin-7",
  "target_subject_id": "user-17",
  "tenant_id": "tenant-acme",
  "change": "ROLE_REVOKED",
  "role_id": "REPORT_ADMIN",
  "before_revision": 7,
  "after_revision": 8,
  "committed_at": "2026-11-28T10:02:00Z"
}
~~~

This is an internal event; do not send this full event to users unauthorized to know others' information. Do not log access tokens, cookies, or secrets. Track dashboards such as `authz_invalidation_lag_seconds`, cache hits by version, re-checked request counts, and version skew across nodes.

## 19. Testing: role changes must take effect in the right scope

Create fixtures: tenants Acme and Beta; An in Acme with `REPORT_ADMIN`, Binh in Acme with `VIEWER`; An also has role `VIEWER` in Beta; a private document with an ACL; two API instances with L1 and shared Redis; a broker capable of simulating delay.

| Scenario | Expectation |
| --- | --- |
| An accesses report then admin revokes `REPORT_ADMIN` in Acme | New requests per revocation policy do not use old ALLOW |
| An remains VIEWER in Beta | Does not lose valid Beta permissions due to mis-scoped invalidation |
| Admin grants `EDITOR` to Binh | Cached DENY is invalidated, new requests can ALLOW |
| Modify `REPORT_ADMIN` definition removing `report.export` | All subjects holding the role are affected, not just the rule editor |
| Change document ACL without changing role | ACL-dependent decision cache also becomes stale |
| User removed from tenant | Cannot use stale permission cache; old sessions/tokens cannot grant tenant access |
| API-2's L1 hasn't received event yet while Redis is deleted | Does not use wrong L1 past required consistency bound |
| Event v8 arrives before v7 | Revision is not rolled back to v7 |
| Duplicate or retried message | Does not re-grant permissions; consumer is idempotent |
| Redis connection lost | Fallback to direct policy or safe error, never auto-ALLOW |
| PDP timeout on cache miss | Fail closed; do not cache ERROR as long-lived DENY |
| Cache fill ALLOW v7 runs concurrently with revoke v8 | Subsequent requests reading v8 do not use ALLOW v7 |
| Unexpired JWT carrying old roles | PEP still reflects revoked membership/role as required |
| Search/list/export response cache containing sensitive data | Does not return data or totals/facets under stale permissions |
| Role revoked before commit of a payment operation | Final transaction does not exceed current permissions |
| Client tampers with `tenantId`/`userId` or supplies `membershipRevision` | Cannot alter authoritative scope/key |
| Two concurrent role changes | Revision increments consistently; no lost updates |
| User without permission to read another tenant's audit | Cannot view role change and invalidation info of the other side |

Some test invariants:

~~~text
for request in new_requests_after_revocation_commit:
  assert authorization_uses_revision_at_least(revoked_revision)
  # Applies only when designed to guarantee reading sufficiently fresh revisions.

for cached_decision in decisions:
  assert cache_key_includes_authoritative_scope_and_revisions

for sensitive_mutation in mutations:
  assert no_commit_if_current_authorization_is_denied

for user in tenant_A:
  assert changing_role_in_tenant_B_does_not_grant_access_to_tenant_A
~~~

Integration tests with a real cache and message broker or test doubles accurately simulating ordering/races are needed, plus chaos tests for delays/consumer outages. Unit tests merely asserting `invalidate(key)` was called will not prove all nodes or old sessions have stopped using stale ALLOWs.

## 20. Exercise: designing an authorization cache

Build an API `GET /reports/:id` and `POST /reports/:id/export` using RBAC, ABAC, and tenants. Users have roles `REPORT_VIEWER` (read) or `REPORT_ADMIN` (read + export). Each tenant has a policy version, each membership has a revision. Reports have classification and ACLs, and can receive object-level grants.

Requirements:

1. Diagram the `authorize(subject, action, resource, context)` flow across API, PDP, and cache.
2. Define cache keys including tenant, user, action, resource, membership/policy/ACL revisions, and necessary context.
3. Design the transaction revoking a role, incrementing revision, and writing outbox without splitting the three operations into independent commits.
4. Write an idempotent consumer handling `membership.authorization_changed`; resilient to delayed or out-of-order events.
5. Set revocation requirements: read APIs may tolerate a defined delay; sensitive exports must check current permissions at execution time.
6. Test differences among cached ALLOW/DENY, stale JWT claims, Redis/L1, search cache, cross-tenant, and races.
7. Write audit events containing actor, tenant, role, revision, request ID, and outcome, avoiding logging secrets.

### Pre-deployment checklist

- When a role is revoked, which caches can still return data or an ALLOW decision?
- Was the role change a single user's assignment or a permission definition affecting many people?
- Are membership, tenant, and actual resource verified on the server?
- Does the cache key cover all required RBAC, ABAC, ACL, and context dependencies?
- Are revisions fetched from a sufficiently fresh source or merely stale claims/tokens?
- Does event invalidation handle duplicates, delays, out-of-order delivery, and outages?
- Are permission revocation timing requirements verified by tests and metrics?
- When the PDP or cache fails, are sensitive actions guaranteed not to use stale ALLOWs?
- Do response, search, download, and export layers have separate caches needing invalidation?
- Does auditing have enough information to trace from a role change to subsequent authorization decisions?

**Key takeaways:** An authorization cache is a copy of security state. When roles, memberships, ACLs, policies, or related attributes change, prior cached decisions can become invalid. To invalidate safely, you must have **a trusted permission source, accurate cache key scoping, consistent revisions, refresh mechanisms, and re-checks at sensitive execution points**. TTLs and messages help the system run efficiently; the correctness of permission revocation depends on the consistency policy required by each action.
