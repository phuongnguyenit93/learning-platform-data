# Caching User Profiles with Authorization

> **Chapter:** Business Design  
> **Module:** DATA_CACHING  
> **Scope:** Designing caches for user profiles when results depend on tenant, viewer identity, access permissions, viewer–subject relationships, and security policies. Applying cache keys, TTL, eviction, invalidation, Caffeine, Redis, Spring Cache, and operational measurement without introducing data leak paths or bypassing permission revocation.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **viewer/principal**, **profile subject**, **tenant**, **permissions**, and returned **projection**.
2. Identify cross-user/cross-tenant leak bugs caused by caching keys containing only `profileId` or by cache hits bypassing authorization.
3. Design cached profile data as **minimal projections**, preventing full payloads with sensitive data from flowing unnecessarily through shared caches.
4. Design security-scoped keys when appropriate, while understanding why **adding `viewerId` or `role` to a key is still not enough** to guarantee current permissions.
5. Choose between local Caffeine, shared Redis, or two-tier caching based on reuse, sensitivity, heap limits, and desynchronization risks.
6. Specify TTL, fail-closed, negative caching, version/generation, and invalidation policies after profile/ACL/tenant membership updates.
7. Build a Spring Boot + Spring Security read path with explicit authorization, distinguishing cache miss/stale/error and protecting the DB during cache failures.
8. Test permission revocation, relationship changes, admin permissions, cross-tenant reads, loader-vs-invalidation races, Redis failures, and HTTP caching.
9. Define observability metrics for cache performance without exposing PII, tokens, or sensitive cache keys.

## 1. A Profile Has Multiple “Valid Views” Depending on the Viewer

Suppose the application has user account `u17` with source data:

```json
{
  "userId": "u17",
  "tenantId": "t42",
  "displayName": "An",
  "avatarUrl": "/avatars/u17.png",
  "email": "an@example.test",
  "phone": "+84-xxx",
  "dateOfBirth": "1995-01-01",
  "salaryBand": "internal",
  "securityFlags": ["mfa-enabled"],
  "profileRevision": 218
}
```

An API must not return this entire object to every viewer.

- Unauthenticated guests may only view display name and avatar, if the profile is public.
- Colleagues with directory access may see work email.
- The profile owner may see their private phone number, depending on policy.
- Administrators in the right tenant may see certain authorized operational fields.
- Another administrator does not necessarily get to view all PII merely by holding the `ADMIN` role.
- Someone whose permission was just revoked must not use a cache hit to continue viewing the data.
- Someone in another tenant must be denied even if they guess `userId` accurately.

Therefore, the business read function resembles:

\[
\operatorname{View} =
f(\operatorname{tenant},\operatorname{viewer},
\operatorname{subject},\operatorname{relationship},
\operatorname{permissions},\operatorname{policyVersion},
\operatorname{profileVersion})
\]

Not simply `getProfile(userId)`.

**Core invariant:** the returned result must match the **viewer’s** current permissions regarding the **subject** and requested field types, not merely the presence of a key in Redis.

## 2. Distinguishing Authentication, Authorization, and Field Visibility

Three steps serve distinct functions:

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | Valid access token identifies principal `u20` |
| **Authorization** | Which action may the caller perform on which resource? | May `u20` read profile `u17` in tenant `t42`? |
| **Field-level visibility** | Which fields may the caller see? | Allowed to see `displayName` but not `phone`? |

**An HTTP 200 does not imply permission to see all fields.**

Authorization may rely on:

- RBAC: roles or role groups.
- ABAC: attributes such as department, classification, tenant, purpose.
- ReBAC: user–user/user–team relationships, e.g., manager-of, colleague-of, owner-of.
- Scopes from client credentials; session risk or device posture.
- Time conditions, account status, and policy revision.
- Authoritative permission sources, often more than an immutable claim inside a token.

Choose the practical mechanism per domain, but the cache must **not weaken** any check.

## 3. Distinguishing Profile Subject and Viewer

A classic bug:

```java
@Cacheable(cacheNames = "profiles", key = "#userId")
public ProfileDto getProfile(String userId) {
    return repository.loadProfile(userId);
}
```

If the method returns a projection that varies with the current principal, a key containing only `userId` is wrong:

```text
Request 1:
  Viewer = admin t42, Subject = u17
  Method returns email + phone number
  Cache key = profiles::u17

Request 2:
  Viewer = guest, Subject = u17
  Cache hit profiles::u17
  Guest receives data previously returned to admin
```

**This is a data leak via cache**, even if the source code checks permissions inside the method: on a cache hit, the method body may **not execute**.

When a method’s behavior depends on the principal, you cannot blindly cache its output by subject ID. You must redesign where authorization lives and how keys are formed, rather than simply shortening the TTL.

## 4. Security Invariants Must Be Checked on Every Cache Path

Request model:

```mermaid
flowchart TD
    A["Authenticated request"] --> B["Resolve tenant + subject + required action"]
    B --> C{"Currently authorized?"}
    C -- "No" --> D["403/404 per security policy, leak no data"]
    C -- "Yes" --> E["Determine allowed projection"]
    E --> F["Lookup scoped/versioned cache"]
    F --> G{"Hit still valid?"}
    G -- "Yes" --> H["Recheck constraints if policy requires"]
    H --> I["Return permitted projection"]
    G -- "Miss / stale" --> J["Load authoritative record with source budget"]
    J --> K["Project allowlisted fields"]
    K --> L["Version-aware publish"]
    L --> I
```

Every branch must guarantee:

1. The viewer has been properly authenticated.
2. Tenant and resource scopes are resolved from trusted sources, not blindly trusted from client query params.
3. Authorization is performed **before returning cached data**.
4. Cache values contain no fields beyond the projection that the read path is allowed to return.
5. When permissions change, the cache does not continue allowing a revoked action under the security contract.
6. Cache failure does not default to “allow read”.
7. Error responses do not disclose whether a subject exists in another tenant if policy requires hiding it.

No Spring Cache proxy ordering guarantees these invariants across all configurations on its own. **Testing the hit path** is mandatory.

## 5. A Simple Threat Model Table

| Threat | Cause path | Mitigation |
| --- | --- | --- |
| Cross-tenant leak | Key lacks tenant, repository lacks tenant filter | Tenant isolation at DB/query + key scope |
| Cross-viewer leak | Caching output solely by subject ID | Public projection or viewer/policy-scoped key |
| Role downgrade still sees data | Long TTL/stale permission snapshot | Current authorization, revocation generation/fail closed |
| ID guessing (IDOR) | API checks object existence without object permission | Resource-level authorization before data access |
| Data oversharing | Caching full ORM entity and serializing for client | Field allowlist and immutable DTO |
| Stale session/logout | Caching `isAllowed=true` too long | Do not cache positive decisions when immediate revoke is required |
| Cache poisoning | Tenant/locale/claims taken from untrusted headers | Canonical key from authenticated context |
| Information leak via Redis | Keys contain email/token or overly broad Redis ACLs | Opaque IDs, TLS/ACLs, redacted logs |
| Cache stampede | Revocation/flush causes miss surge | Per-key coalescing + global source budget |
| Old loader resurrects data | DB UPDATE/DELETE then loader puts lower revision | Source revision/generation/fencing |
| Wrong negative cache | 403/404 cached for a different viewer | Proper scope and avoid turning errors into NOT_FOUND |
| HTTP shared cache leak | CDN caches personalized `GET /users/{id}` | `Cache-Control: no-store`/private and CDN bypass |

This is a threat model for cache design, not a substitute for an organizational security review or policy.

## 6. Classify Profile Data Before Caching

Not all profile fields require the same policy.

| Field group | Examples | Cache recommendation |
| --- | --- | --- |
| Public profile | Public display name, approved public avatar | Can cache by subject+tenant+schema if authorization/publicness is controlled |
| Directory-visible | Work email, team | Cache projection per policy/relationship scope with invalidation |
| Self-only | Personal email, private phone | Prefer HTTP `no-store`; if cached internally, restrict scope and lifetime |
| HR/sensitive | Salary, identity documents, sensitive attributes | Avoid caching without sufficient need/controls; source-authoritative |
| Security state | Account locked, token revoked, MFA status | Never infer permissions from a stale cached copy; require authoritative policy |
| Derived UI fields | Avatar thumbnail URL, display preferences | Consider L1/L2 when no data leak risk exists |
| Metadata | `profileRevision`, `policyRevision` | Can be used as guards; must be trustworthy with an update protocol |

**Data minimization principle:** only cache data genuinely needed to serve the read path, and only for the permitted duration and scope.

Cached values should normally be **immutable DTOs**. Do not place JPA entities with lazy properties, sensitive relations, persistence contexts, or mutating methods into a shared cache.

## 7. Two Caching Strategies: Canonical Source Data vs. Projections

### Option A — Cache canonical source snapshot

```text
Redis: profile:t42:u17:revision218 -> full internal data
GET -> authorize viewer -> load snapshot -> filter fields -> return DTO
```

**Pros:** one shared copy can back multiple projections.

**Cons:** the cache server holds broad PII, deserialization can expose extra fields, and a single bug in projection logic has severe blast radius. Requires strong ACLs, encryption/retention, zero-trust policies, and field minimization.

This may suit cases where the cache is a trusted backend component under strict security operations, though it is not the default optimal choice.

### Option B — Cache scoped projected views

```text
profilePublic:t42:u17:v3 -> public fields only
profileDirectory:t42:viewerScope:subject:policyV -> directory fields
profileSelf:t42:u17:v3 -> self-allowed DTO
```

**Pros:** limits data inside each entry; read paths carry lower risk of over-serialization.

**Cons:** multiple variants, increased key cardinality, and complex invalidation; changes to viewer policy/relations require deleting/changing keys.

**Pragmatic choice:** cache the public projection by subject to leverage reuse, while private/directory projections use appropriate scope/TTL/authorization—or skip caching altogether if risk outweighs benefit.

## 8. Permission Checks Are Independent of Data Caching

Two distinct duties should not be conflated:

```text
A. authorize(viewer, action, subject, context) -> ALLOW/DENY
B. loadProfile(subject) -> record revision R
C. project(record, allowedFields) -> response
```

If `authorize` returns DENY, do not run B/C on the data-returning path.

When A returns ALLOW, it applies only to:

- A specific viewer/principal.
- A specific action (read self, read directory, read admin fields, etc.).
- A specific subject/resource and tenant.
- A set of policy inputs at a specific point in time.
- A security version or risk context if business rules require it.

Do not deduce that ALLOW read-directory implies ALLOW read-private. And do not use the `viewer's ADMIN role` to bypass tenant/relationship/resource classification.

### May permission decisions be cached?

Yes in some systems, provided there is an explicit **revocation contract** and dedicated freshness policy. For permissions requiring immediate revocation, long positive authorization cache TTLs are generally unsuitable. Detailed analysis follows in later sections.

## 9. Cache Keys Must Accurately Describe Result Identity

A sample key for a projected view:

```text
{service}:{environment}:{schema}:
{tenant}:{subject}:{projection}:{viewerScope}:{policyGeneration}

profile-svc:prod:v4:t42:u17:directory:team-A:acl-982
```

Not every component is always present, yet each must be understood:

| Component | Purpose |
| --- | --- |
| `service/environment` | Avoid sharing namespaces across applications/environments |
| `schemaVersion` | Separate key/payload formats across deployments |
| `tenant` | Avoid key collisions across tenants |
| `subjectId` | Profile being viewed |
| `projection` | Public/self/directory/admin, etc. |
| `viewerScope` | Meaningful only when all viewers in the scope receive identical output |
| `policyGeneration` | Prevents using old projections after policy changes if updated reliably |
| `locale`/`currency` | When output varies by that input |
| `profileRevision` | When using immutable snapshots/versioned values |

**Even with a well-scoped key, authorization must still be checked.** A viewer scope or policy generation does not prove the caller currently remains authorized.

## 10. Why Simply Adding viewerId to the Key Is Not Enough

A hasty fix:

```text
profile:t42:u17:viewer-u20
```

This **directly** prevents viewer u21 from receiving u20’s cache entry if all key paths are consistent. However:

- Viewer u20 just transferred departments and lost access, yet the key still exists.
- u20 used to manage u17, and that relationship no longer holds.
- Field visibility policy changed.
- u20 was locked or their session was revoked.
- An admin using “view-as”/impersonation requires a special policy.
- Keys lacking locale or version return the wrong variant.
- A permission guard **inside a `@Cacheable` method** will not execute on a hit.

**Adding `viewerId` separates variants; it does not enforce permissions.**

A more reliable strategy is keeping the authorization check outside the cached method or checking revisions/epochs from an appropriate source **before** using the cached projection.

## 11. Broad vs. Narrow Viewer Scope: Cache Hit and Memory Trade-offs

Suppose 500 viewers are all permitted to view the same public projection of u17.

**Per-viewer key:**

```text
public:t42:u17:viewer-u01
public:t42:u17:viewer-u02
...
public:t42:u17:viewer-u500
```

This can create 500 identical copies, inflating RAM and invalidation fan-out even though the public output does not actually depend on the viewer.

**Public-projection key:**

```text
public:t42:u17:schema-v3
```

Only one copy. Every eligible viewer can share it, provided publicness is determined accurately and the route is not personalized.

For directory visibility, group/team scope can only be shared if **all viewers in the scope truly receive the exact same field set and permission semantics**; if per-person relationships differ, use properly scoped keys/views or omit projection caching.

### Rules

1. Viewer-independent repeated data → cache by resource/projection.
2. Viewer-permission-dependent data → requires current authorization; keys reflect inputs determining output.
3. If permission state changes very frequently and each viewer sees distinct output → consider not caching personalized projections.
4. Use canonical DTOs free of secrets rather than caching whole entities and attempting late filtering.
5. Measure real key cardinality; do not boost hit rates by unsafely broadening scopes.

## 12. Namespaces and Key Encoding Must Not Leak PII

A Redis key like:

```text
profile:tenant=t42:email=an@example.test:viewer-token=eyJ...
```

is poor design because Redis keys can appear in:

- Monitoring, CLI, traces, and debug logs.
- Memory dumps, backups/snapshots depending on configuration.
- High-cardinality metrics or application error messages.
- Administrative tools and operational exports.

Use opaque/stable IDs; do not place access tokens, emails, phones, or raw permission grants in keys. When a long normalized scope must be represented, hash the **canonical normalized input** with appropriate collision prevention.

For example:

```text
profile:prod:v4:t42:subject-u17:projection-directory:scope-h7a2
```

Hashing a sensitive scope does not encrypt the underlying data; collisions, enumeration, and metadata inference still require analysis. Do not treat key hashing as encryption or authorization.

## 13. When Should Private Profiles Not Be Cached?

Confidently **skip caching** when:

- Data is highly sensitive and rarely read repeatedly.
- Viewer-specific projections have cardinality nearly equal to request count.
- Revocation must take effect immediately while the system lacks sufficient version validation.
- Legal deletion/modification obligations apply that cache retention cannot adequately control.
- Data contains secrets, session recovery tokens, or authentication factors.
- Staleness carries high risk, such as account restrictions/entitlements at a decision step.
- Caching saves negligible DB load compared to its complexity and cost.

The goal of DATA_CACHING is to reduce latency and source load **while controlling correctness, freshness, and capacity**; omitting a cache for unsuitable data is a sound engineering decision.

## 14. The Danger of “Authorization Inside @Cacheable”

Buggy example:

```java
@Cacheable(cacheNames = "profileDetails", key = "#subjectId")
public ProfileDetails read(String subjectId) {
    authorization.requireCanReadPrivate(subjectId);
    return repository.loadPrivate(subjectId);
}
```

On the first call, authorization runs. However, on a cache hit, Spring Cache can return the value without invoking the method, skipping the permission check inside the method.

**Redesigning the boundary:**

```java
public ProfileView readProfile(PrincipalContext viewer,
                               String subjectId) {
    authorization.requireCurrentAccess(
        viewer, subjectId, "profile:read");
    return profileCacheReader.loadAllowedView(
        viewer.tenantId(), subjectId, viewer.projectionScope());
}
```

This is **pseudocode**: authorization and policy must come from current authoritative sources, not just client-asserted `PrincipalContext`. Cached methods should only accept canonicalized inputs; keys/projections must not expose fields beyond permitted rights.

If field-level conditions fluctuate constantly, you can load a minimal internal canonical snapshot and apply projection after the check, rather than caching final outputs per viewer.

## 15. Sample Read Path: Authorize First, Then Select Projection

```mermaid
sequenceDiagram
    participant U as Viewer
    participant API as Spring Boot API
    participant AZ as Authorization service/source
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as Profile DB
    U->>API: GET /tenants/t42/profiles/u17
    API->>AZ: canRead(viewer, subject, fields, context)
    alt DENY
        AZ-->>API: DENY
        API-->>U: 403/404 per policy
    else ALLOW + allowed field set/policyGeneration
        AZ-->>API: allowed projection + current guard
        API->>L1: GET scoped key
        alt L1 valid hit
            L1-->>API: immutable projection
        else L1 miss/stale
            API->>L2: GET scoped key
            alt L2 valid hit
                L2-->>API: projection
            else L2 miss/stale
                API->>DB: load permitted source snapshot
                DB-->>API: source revision
                API->>L2: conditional publish
            end
        end
        API-->>U: Minimal allowed ProfileView
    end
```

In real deployments, authorization and source loading may need to be checked within the same transactional/versioned consistency model to handle concurrent permission revocation. Do not assume an early check alone satisfies strict revocation requirements when requests are slow.

**Sharing cached data is different from sharing authorization decisions.** Store only permitted projections and never bypass guards on hits.


## 16. Caching Permission Decisions: Positive Allow Is a Danger Zone

Suppose the application caches:

```text
authz:tenant=t42:viewer=u20:subject=u17:action=viewPrivate -> ALLOW
TTL = 15 minutes
```

At minute 1, the profile owner revokes `u20`’s access. If the API still trusts the ALLOW entry as fresh until minute 15, the revoked user can continue reading the private profile for 14 minutes.

Distinguish **permission decision caches** from **profile data caches**:

| Type | When stale | Risk |
| --- | --- | --- |
| Positive `ALLOW` | User who lost access can still access | Data exposure |
| Negative `DENY` | Newly granted user stays denied | Reduced availability |
| Profile public projection | Viewers see old name/avatar | Policy-dependent |
| Profile private projection | Stale private data or wrong audience | Potentially severe |
| Current auth policy generation | Fails to detect revocation | Disables guards |

You cannot argue “both have a 60-second TTL” to conclude they share the same safety level. For permissions requiring urgent revocation, **do not cache positive allow** or use a trustworthy, end-to-end tested version/epoch/revocation mechanism.

### Is negative authz safer?

A stale `DENY` generally degrades availability rather than leaking data, though permission changes, support incidents, and business workflows still matter. Never cache `DENY` so broadly that tenant A/subject B bleeds onto someone else, and never convert dependency timeouts into DENY or ALLOW without an explicit policy.

## 17. Revocation SLOs Must Be Written Before Setting TTLs

A strict contract might state:

> After an administrator revokes `profile:read-private` at DB commit time, no new request may be permitted based on the revoked grant.

This is a **very strict** target: you must define “new request”, decision point, concurrent requests, and authoritative source.

A softer contract:

> Every request whose permission depends on ACLs must switch to the new policy generation within at most a published number of seconds.

Both must be proven architecturally, not merely with a TTL.

**A TTL-only model offers no hard guarantee:** if `ALLOW` is cached for 60 seconds and a DB commit revokes it at second 1, the stale-permission window can approach 59 seconds. If L1 pulls the old copy from L2 and resets the TTL, the window can stretch even longer.

### Choosing fail-closed

- When the authentication/authorization service fails, do not default to `ALLOW` just because a stale cache entry exists.
- For sensitive data, lacking current authorization confirmation → return an error or safely deny per policy.
- Do not assume `403` is always right for every infrastructure error: returning `503` may reflect a transient outage, while **never** leaking data.
- Log/audit decision reasons without unnecessary PII.
- Do not “extend TTL during an authz service outage” if doing so permits revoked grants.

## 18. Policy Revisions and Permission Generations

One way to avoid serving wrong projections after policy changes is attaching versions:

```text
tenant t42:
  policyGeneration = 103
viewer u20:
  grantsRevision = 78
subject u17:
  aclRevision = 54

key = profile:t42:u17:directory:scope-teamA:pg103:gr78:acl54
```

When grants or ACLs change, the version inside the key changes; entries from older generations are no longer looked up by read paths observing the new generation.

**Yet this only helps if the versions themselves come from a source guaranteeing the required freshness.** If `grantsRevision=78` is also cached on the JVM for 5 minutes, revocation 79 remains invisible and the old key keeps getting accessed.

### Design patterns

1. **Authoritative check per request:** fits strict revocation, higher source/authz cost.
2. **Epoch/version from an authoritative low-latency service:** suffices only if the epoch source satisfies the update/freshness SLO.
3. **Push invalidation to all L1 caches:** requires durable delivery or catch-up for offline pods; pure broadcasts can be lost.
4. **Signed short-lived authorization capabilities:** reduces checks, though a revocation window persists until expiry unless paired with a revocation list/epoch check.
5. **Versioned immutable projections:** prevents reusing stale projections, yet still needs a reliable current pointer.

Do not issue a JWT containing a 30-minute role claim and then claim a 5-second Redis TTL revokes access within 5 seconds: if authorization relies solely on an unexpired JWT claim, the flaw sits upstream of Redis.

## 19. Viewer–Subject Relationship Changes

Permissions do not change only when roles change. Examples:

- Employee u20 transfers from team A to team B.
- u20 ceases to be u17’s manager.
- u17 moves tenants.
- Profile owner blocks viewer u20.
- User enables hiding their phone number.
- Company policy changes directory visibility rules globally.
- Tenant subscription expires.
- Support impersonation session ends.

Each event can alter the **field set**, access decision, and cache identity even if the profile source record was not updated.

### Invalidation dependencies

| Event | May need to invalidate |
| --- | --- |
| `ProfileUpdated(subject)` | Subject’s data snapshots and projections |
| `ViewerRoleChanged(viewer)` | Permission decisions and viewer-specific projections |
| `MembershipChanged(viewer,group)` | Relationship/group-based views |
| `ProfileVisibilityChanged(subject)` | Public/directory/private projections, public CDN representations if any |
| `TenantPolicyChanged(tenant)` | Policy generation + affected authorization/read caches |
| `UserDisabled(viewer)` | Active sessions/permission state, not only profile data |
| `SubjectDeleted(subject)` | Data projections, negative caches, and HTTP responses |
| `AccessRevoked(viewer,subject)` | Relationship-based policy decisions and scoped views |

**You must maintain a dependency graph or use appropriate generations/versions.** Deleting only `profile:t42:u17` is insufficient when multiple viewer-specific projections or Caffeine L1 caches across JVMs exist.

## 20. Profile Revision Is Not Permission Revision

Suppose u17’s profile is at revision 218, while ACL revision advances 53 → 54 after a revocation. The profile content did not change at all, so `profileRevision=218` remains valid.

If the key is only:

```text
profile:t42:u17:revision218
```

it does not recognize that the ACL changed. For a cached projection holding private fields for a previously authorized viewer, the key would still match.

Therefore, at least two version domains are required:

- **Data revision:** source content changed.
- **Access/policy revision:** permission set or field-projection rules changed.

Additional relation generations, tenant policy epochs, and schema versions may also be needed. Still, you do not have to cram every version into keys: you can validate current authorization on each request and cache only **public/minimal data**, reducing variant count.

### Separating data and permissions reduces complexity

If every request requires a fresh permission check, caching canonical **public-only** profile data to reduce DB QPS remains valuable. Private fields can be fetched from the source on rarer paths instead of caching 10,000 viewer-specific private projections.

## 21. Allowlist Projections, Not Blacklists

An anti-pattern:

```java
Map<String, Object> fields = convertEntityToMap(profile);
fields.remove("passwordHash");
fields.remove("securityFlags");
return fields; // Can accidentally leak newly added fields!
```

When the schema later adds `nationalId` or `privateNotes`, the old blacklist does not know to strip them. Defining allowlisted DTOs is safer:

```java
public record PublicProfileView(
    String userId,
    String displayName,
    String avatarUrl,
    long profileRevision
) {}

public record DirectoryProfileView(
    String userId,
    String displayName,
    String avatarUrl,
    String workEmail,
    long profileRevision,
    long policyGeneration
) {}
```

**Do not treat `DirectoryProfileView` as automatically safe**; only construct/return it after business authorization decides the `workEmail` field is visible.

### Immutable DTOs

- Use records/immutable classes where appropriate.
- Do not return JPA entities with lazy relationships and mutable state.
- Do not allow callers to mutate cached objects directly.
- Omit/restrict fields unnecessary for the response.
- Separate serialization schema from source revision.
- For consent-governed data, check consent/policy before building projections.
- Add tests verifying that a new field added to an entity **does not automatically appear** in DTOs/JSON APIs.

## 22. Use Spring Security Properly; Avoid Inferring from Untrusted Requests

Inputs like `tenantId`, `viewerId`, scopes, and groups must come from a trusted authentication/authorization context or be verified with an authoritative source.

Anti-pattern:

```java
@GetMapping("/tenants/{tenantId}/profiles/{subjectId}")
ProfileView read(@PathVariable String tenantId,
                 @PathVariable String subjectId,
                 @RequestHeader("X-Role") String role) {
    return profileService.read(tenantId, subjectId, role);
}
```

If `X-Role` is client-supplied and trusted by the service, an attacker can self-declare `ADMIN`. Including `role` in the cache key does not stop this.

### Spring Security context

For requests passing through the Spring Security filter chain, `Authentication`/principal holds authenticated identity, yet:

- Claims may be stale relative to DB revocations.
- Spring Security’s `hasRole('ADMIN')` expression does not automatically check tenant/subject/field scope.
- `@PreAuthorize` requires the method to be invoked via a Spring AOP proxy with proper advisor ordering.
- Method security on a `@Cacheable` method can interact with the caching advisor; never assume check/short-circuit order is guaranteed without testing.
- Service accounts/on-behalf-of/impersonation introduce separate policy dimensions.
- Async tasks may not safely carry the security context automatically; explicit context propagation is required.

**Design clean boundaries:** check access in a service **outside** the cached data method, avoiding dependence on a hard-to-verify advisor order.

## 23. A Safe Starting Spring Boot Structure

Split the service into three roles:

```text
ProfileController
    |
    v
AuthorizedProfileService
    |----> ProfileAuthorizationPort (current policy)
    |
    +----> PublicProfileCacheReader (minimal data, makes no permission decisions)
    |
    +----> PrivateProfileSourceReader (source when policy requires)
    |
    v
Response DTO (allowlisted fields)
```

Pseudocode:

```java
public final class AuthorizedProfileService {
    private final ProfileAuthorizationPort policy;
    private final PublicProfileCacheReader publicProfiles;
    private final ProfileRepository repository;

    public ProfileView read(ProfileRequestContext ctx,
                            String subjectId) {
        // ctx was built from an authenticated principal,
        // not directly from client role/tenant headers.
        AccessGrant grant = policy.requireCurrentGrant(
            ctx.viewerId(), ctx.tenantId(), subjectId,
            "profile:read", ctx.requestedFieldScope());

        PublicProfileView base = publicProfiles.read(
            ctx.tenantId(), subjectId);

        if (grant.projection() == Projection.PUBLIC) {
            return ProfileView.fromPublic(base);
        }

        // Apply field-level policy; may read source for private data.
        PrivateFields permitted = repository.loadPermittedFields(
            ctx.tenantId(), subjectId, grant.allowedFields(),
            grant.requiredRevision());

        return ProfileView.mergeAllowlisted(base, permitted, grant);
    }
}
```

**This is architectural illustrative code**, not copy-paste runnable: interfaces/types must be implemented, policy must guard against races, and the repository must enforce tenant/field scope. When requests require strict revocation up to completion time, a version check/transactional decision model near the response boundary is required.

### Benefits

- Public data can be reused from Caffeine/Redis without carrying excess PII.
- Authorization runs on every request at a clear boundary.
- Private fields are not accidentally cached.
- Data caching and authz costs can be measured separately.
- Swapping cache providers does not alter access policies.


## 24. @Cacheable on Public DTO Retrieval: Convenient When Keys Are Correct

Example of a method that fetches only a public projection confirmed as public by policy:

```java
@Service
public class PublicProfileCacheReader {
    private final ProfileRepository repository;

    public PublicProfileCacheReader(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicProfile",
        key = "#tenantId + ':' + #subjectId + ':v3'",
        sync = true
    )
    public PublicProfileView read(String tenantId, String subjectId) {
        return repository.loadPublicProfile(tenantId, subjectId);
    }
}
```

**Conditions:** the method contains no viewer-specific logic, returns no private data, the repository enforces tenant boundaries, and profile publicness is accurately verified. If a subject flips from PUBLIC to PRIVATE, cached entries must be invalidated or a read gate must check current public status before returning.

Do not assume `@Cacheable(sync=true)` provides distributed single-flight across 20 JVMs. Providers can coalesce loaders within a single cache instance, not stop multiple pods from missing simultaneously.

### Spring AOP self-invocation

If a caller inside the same bean invokes `this.read(...)` in standard Spring proxy mode, caching advice may not execute. Unit tests calling the POJO directly also fail to prove annotations work. Integration tests must invoke the method through a real Spring bean/proxy.

## 25. One Cache Region Should Hold One Clear Projection Type

Do not share a single `profile` region for all of:

```text
publicProfile -> PublicProfileView
privateProfile -> PrivateProfileView
adminProfile -> AdminProfileView
```

if the cache manager/serializer/key scheme does not enforce type separation. In Redis, type mismatches or rolling schema upgrades can cause deserialization errors or leak fields outside the expected representation.

Suggested regions:

| Region | Value | Key dimensions | Sensitivity |
| --- | --- | --- | --- |
| `publicProfile` | PublicProfileView | tenant, subject, schema | Lower, subject to publicness policy |
| `directoryProfile` | DirectoryProfileView | tenant, subject, projection/policy scope | Medium |
| `selfProfileDraft` | PrivateProfileView | tenant, subject, viewer=self, version | High; often not cached |
| `profileAuthzDecision` | Decision metadata | viewer, subject, action, policy version | Very sensitive to revoke; prefer not caching |
| `profileExistence` | Existence/negative | tenant, subject, visibility context | Can disclose existence; scope must be verified |

**Do not let region names govern access.** Data retrieval and authorization paths must still enforce endpoint permissions and policies.

## 26. Caffeine L1: Fast, Yet Permissions Do Not Auto-Sync Across JVMs

Caffeine reduces network trips and load for public/minimal projections:

```java
Cache<PublicProfileKey, PublicProfileView> cache =
    Caffeine.newBuilder()
        .maximumSize(25_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
```

This is a cache creation example requiring imports and singleton bean wiring in the application.

Considerations:

- A pod restart clears L1 while other pods still retain old L1.
- Invalidation in JVM A does not evict L1 in JVM B.
- `expireAfterWrite` does not refresh permissions from the DB.
- `maximumSize` bounds entry count, not exact heap bytes.
- Cached mutable objects can be altered by other requests.
- When a profile flips to PRIVATE, an old `PublicProfileView` may still be served if the API trusts `PUBLIC` solely from the cached DTO.

**When publicness/permissions change rapidly, you need a current guard or reliable invalidation of all affected L1s.** Short TTLs are only a risk-reduction layer, not a hard guarantee.

## 27. Redis L2: Shares Data, Does Not Solve Authorization by Itself

Redis fits well as L2 when multiple JVMs read the same public profile working set:

```text
Pod A Caffeine L1 --\
Pod B Caffeine L1 ---+-> Redis L2 -> Source DB
Pod C Caffeine L1 --/
```

Benefits:

- Pods reuse data snapshots populated by other pods.
- Reduces duplicate DB loads during scale-out.
- Provides TTL, eviction, capacity, and metrics in a shared tier.
- With version-aware envelopes, supports invalidation and conditional publication.

Limitations:

- Shared Redis values can be read by any client credential with permissions; requires ACLs/TLS/network isolation.
- Redis keyspace is not a tenant boundary if credentials are overly permissive.
- Redis primary/replicas have replication lag; reading replicas may return stale data.
- Redis Cluster only shards keys; it does not ensure up-to-date permissions.
- Eviction/TTL can drop markers protecting revocation if poorly designed.
- A Redis outage can affect multiple pods simultaneously and cause a DB avalanche.

**If data is a private profile, examine whether it truly belongs in Redis**; serializers, at-rest protection, retention, and least privilege must match its sensitivity.

## 28. L1 → L2 Caching and Defining a Valid HIT

An entry counts as a valid hit only if all hold:

1. Key matches tenant, subject, projection, schema, and scope version.
2. Value deserializes to the right type and contains no fields exceeding the projection.
3. Source revision is not below the required minimum.
4. Policy/access generation matches when output depends on policy.
5. Entry has not exceeded expiry/hard deadline for that cache tier.
6. Caller still holds **current** permission.
7. If using negative hits, keys and policies ensure resources are not disclosed.

```text
Request
  -> Authorize viewer/subject/action
  -> Lookup Caffeine L1
     HIT + guards satisfied: return
     MISS/STALE -> Redis L2
        HIT + guards satisfied: L1 populate + return
        MISS -> Source load + conditional publish
        ERROR -> policy-driven bounded fallback or fail closed
```

**`CompositeCacheManager` does not automatically build an L1→L2 cascading cache.** A read coordinator/custom adapter with explicit semantics is required. A Redis timeout error is not a MISS and must never be turned into `NOT_FOUND`.

## 29. TTL Must Align with Permission Volatility, Not Just Hotness

Example data groups:

| Region | Illustrative TTL | Key constraint |
| --- | ---: | --- |
| Public display name/avatar | 30–120s | Invalidation/version guard on publicness change |
| Directory projection | 10–30s | ACL/relationship revision must be checked |
| Viewer-specific private projection | 0–10s or uncached | Authz/consent/revocation policy |
| Permission `ALLOW` decision | Do not cache or very short with epoch check | Must not bypass revoked permission |
| Permission `DENY` | Business-short, properly scoped | Do not block new grants too long |
| Account disabled/suspended | Authoritative guard | Never decide from stale snapshot |

Numbers are **for discussion**, not default production TTLs. The window from database commit to blocking an unauthorized user is the **security freshness SLO**, distinct from entry TTL.

### A simple calculation

An `ALLOW` cached at `t=0` with a 300-second TTL, revoked in DB at `t=1`. Without invalidation/epoch checks, the stale-decision window can approach 299 seconds.

Lowering TTL from 300 to 30 seconds only shrinks the potential window; **it cannot reduce it to 0**. Current decision sources or stricter revocation protocols are required when demanded.

## 30. Negative Cache: Distinguish “Does Not Exist” from “Not Permitted to View”

An API can return:

- `404 NOT_FOUND` because the subject does not exist in the tenant.
- `403 FORBIDDEN` because the viewer lacks permission.
- `404` intentionally to **mask the existence** of a subject per security policy.
- `503` because the authz service/DB is unavailable.
- `200` containing a restricted projection.

Never treat these outcomes as the same cache miss/negative hit.

### Buggy example

```text
Viewer A is denied access to u17; API returns 404 to hide existence.
App caches negative key profile:t42:u17 -> NOT_FOUND.
Viewer B has permission to view u17, hits cache NOT_FOUND.
Result is wrong and may disrupt business workflows.
```

### Proper approach

- Negative existence caches should use keys scoped by **tenant/resource visibility scope** if possible and very short lifetimes.
- Authorization DENY should not be cached as a global `NOT_FOUND` across all viewers.
- On CREATE/RESTORE/unhide profile, invalidate related negative entries.
- On authz/DB timeout, return an error per policy; do not write negative cache entries.
- If distinguishing non-existence from lack of permission leaks information, align response/error policies consistently.
- Avoid putting raw subject identifiers into error messages/logs beyond necessary boundaries.

**Negative caching is especially sensitive to multi-tenancy and resource enumeration**; verify security semantics before using it to reduce source load.


## 31. Invalidation After Profile Updates and Permission Changes

A profile has multiple cached representations, so business events must carry sufficient semantics.

Example events:

```text
ProfileContentChanged(tenant=t42, subject=u17, profileRev=219)
ProfileVisibilityChanged(tenant=t42, subject=u17, aclRev=55)
ViewerMembershipChanged(tenant=t42, viewer=u20, grantRev=79)
TenantPolicyChanged(tenant=t42, policyGeneration=104)
ProfileDeleted(tenant=t42, subject=u17, incarnation=2)
```

Each event impacts different targets:

- `ProfileContentChanged`: invalidates snapshots/projections depending on modified fields.
- `ProfileVisibilityChanged`: invalidates publicness/field visibility and any projections that may have exposed private fields.
- `ViewerMembershipChanged`: updates the viewer’s authz floor and affected viewer-scoped projections.
- `TenantPolicyChanged`: alters policy broadly; suits generation bumps rather than scanning individual keys in Redis.
- `ProfileDeleted`: prevents old loaders from resurrecting data, invalidates HTTP caches, and updates negative/existence semantics.

**A single `redis.del("profile:"+userId)` does not cover all cache regions and all JVMs.**

### Post-DB-commit sequence

```mermaid
flowchart TD
    T["DB transaction"] --> A["Update profile/ACL + revision"]
    T --> B["Insert outbox event"]
    A --> C["Commit"]
    B --> C
    C --> D["Durable consumer"]
    D --> E["Update generation/revision floor"]
    E --> F["Invalidate Redis and L1 caches"]
    F --> G["Revalidate/purge public HTTP response if needed"]
    G --> H["Observe state and reconcile"]
```

The sequence in the diagram is illustrative; real systems may update the revision floor before invalidation finishes so requests stop using stale data sooner.

## 32. Transactional Outbox: Essential When Events Must Not Be Lost

Anti-pattern:

```text
BEGIN DB
 UPDATE permission SET revoked = true
 COMMIT
 send Redis DEL
 publish invalidate event
```

If the app crashes after COMMIT but before invalidation, caches can retain old permissions until TTL expires, violating the security SLO.

Pattern reducing event-loss risk:

1. In the same DB transaction, update permissions and store an outbox event carrying `policyRevision`.
2. Commit.
3. A worker claims the event, retries on error, and processes idempotently.
4. Update authoritative policy generation/floor if used for request guards.
5. Invalidate or version-switch entries across cache tiers.
6. Record outcome/retry state and alert when backlog lag exceeds limits.
7. Reconcile periodically for out-of-order events or offline consumers.

**An outbox alone does not make authz safe across every window.** After commit and before the worker updates the version floor, a new request may still read a cached positive ALLOW. For immediate revocation requirements, the authorization/read path must observe current revocation state via a sufficiently strong source, or use a verified barrier/quiescence protocol.

### Event ordering

Two changes:

```text
Grant rev79: revoke viewer u20.
Grant rev80: re-grant with a narrower field set.
```

A worker may receive rev80 before rev79. If rev79’s handler blindly “puts old state” or deletes newer markers, permissions break. Use monotonic revisions, idempotent invalidation, and never allow older events to decrement generations.

## 33. Old Loaders Finishing After Revoke: The TOCTOU Scenario

Example:

```text
t0  Request for u20 authorized under policyRev53.
t1  Cache miss; loader reads private profile rev218.
t2  Admin revokes u20 access, DB COMMITs policyRev54.
t3  System invalidates viewer-scoped cache.
t4  Loader from t0 finishes, puts private projection under policyRev53.
t5  New request hits that value if current policy is not checked.
```

This race differs from stale TTL. Deleting the key at t3 does not stop the earlier writer from putting back at t4.

### Appropriate guards

- Every loader captures `policyGeneration` or decision revision at start.
- Before publishing, compare against the current revision floor via a trusted mechanism.
- Redis conditional updates can use Lua/scripts or transaction logic within key/slot scope to reject lower revisions.
- When keys are deleted/evicted, the revision floor must persist independently to keep fencing old loaders.
- Spring read paths must check current authorization **before returning**, not just when a loader starts.
- For strict revocation, ensure policy versions cannot be served stale via replica reads or L1 lag.

### Pseudocode example

```java
public void publishIfCurrent(
        ProfileCacheKey key,
        ProfileEnvelope candidate) {

    long currentPolicyGeneration =
        policyFloorStore.currentGeneration(key.tenantId());

    if (candidate.policyGeneration()
            < currentPolicyGeneration) {
        return; // Do not store projection from old policy.
    }

    sharedCache.putConditionallyByRevisions(key, candidate);
}
```

This is **pseudocode**, insufficient for complex permission systems: a global tenant generation may be too coarse, needing viewer/subject ACL revisions too. Checking generation and putting require a strong protocol to avoid a race between the two steps; conditional Redis updates inside a single atomic operation or versioned keys/fencing may be necessary.

**The cache does not invent revision ordering**; authoritative policy/sources must issue change ordering.

## 34. Time-of-Check/Time-of-Use and Strict Revocation

Even when calling `authorization.requireCurrentGrant(...)` on every request, a window remains:

```text
t0  Policy service returns ALLOW.
t1  Request begins reading data.
t2  Admin revokes permission.
t3  Request returns prepared response.
```

If the contract allows “requests started before revocation may complete”, this may be acceptable. If the contract mandates “no sensitive bytes returned after revocation commit”, tighter controls are needed—such as consistent read/decision protocols, validation at response boundaries, or lock/epoch barriers—with in-flight behavior explicitly defined.

No claim that **“authorize before cache = 100% race-free”** holds across all security standards.

### Questions to ask before deployment

1. Does revocation take effect from **DB commit**, policy generation publish, or event receipt?
2. Are requests started prior to commit allowed to finish?
3. If the authz service is unavailable, fail closed or allow degraded mode?
4. May cached positive decisions be used, and for how long?
5. Are roles in an unexpired JWT considered current permissions?
6. How long can read replicas, CDNs, and Caffeine hold old revisions?
7. What mechanism proves the bound? Can benchmarks/fault tests verify it?

**If answers are unclear**, adopt a conservative policy: do not cache ALLOW decisions for sensitive data and do not serve stale private projections without verifying permissions.

## 35. Stampedes When Many Profiles or Permission Entries Are Invalidated

A tenant policy update can change the generation of tens of thousands of profile projections. If old keys are deleted or stop matching, the first request to each profile can hit the source together.

Protections:

| Layer | Purpose |
| --- | --- |
| Per-key single-flight in JVM | Coalesce multiple threads loading the same key |
| Distributed coalescing if needed | Reduce duplicate loads across JVMs |
| Global source QPS/concurrency limit | Stop distinct keys from flooding the DB |
| TTL jitter | Spread expirations over time |
| Admission policy | Skip caching low-reuse viewer-specific projections |
| Bounded warm-up | Pre-warm hot public profiles selectively |
| Bounded retry/circuit breaker | Avoid multiplying Redis/authz errors |
| Versioned generation | Switch policies without scanning/deleting all keys |

**Never serve stale positive ALLOW just to avoid a DB/authz stampede** when permissions could have been revoked. Source protection and privacy protection must never be traded off silently.

### Distributed locks alone do not solve it

Leases can expire while a loader stalls; a new process can load the new version and the old loader can still put afterward. You still need source revision fencing, cache admission guards, and explicit timeout error handling.

## 36. Distinguishing Cache Errors from Authorization Errors

An application-layer result type can distinguish:

```text
CacheLookup:
  VALID_HIT
  MISS
  EXPIRED
  STALE_SOURCE_REVISION
  STALE_POLICY_GENERATION
  NEGATIVE_HIT
  DESERIALIZE_ERROR
  INFRASTRUCTURE_ERROR

Authorization:
  ALLOW_WITH_SCOPE
  DENY
  UNKNOWN_DEPENDENCY_FAILURE
```

Scenarios:

| State | Safe handling |
| --- | --- |
| Cache MISS after authz ALLOW | Source load within permit, project fields |
| Cache STALE after authz ALLOW | Reject value, reload valid data |
| Redis timeout, authz still ALLOW | Budgeted source fallback or error per policy |
| Authz DENY, profile cache hit | **Never return cached data** |
| Authz UNKNOWN due to service error | Do not turn UNKNOWN into ALLOW |
| Cached 404 from another viewer | Never reuse across mismatched scopes |
| Deserialization error | Alert/bounded bypass; never return 200 from corrupt value |
| Principal token expired | Authentication failure independent of data cache |

### Fail closed does not mean infinite requests

When the policy service or Redis fails, the API can return 503 for paths requiring current authorization. Ensure:

- Fail-fast past deadlines.
- Per-dependency circuit breakers.
- Bounded queues, no retry storms.
- Anti-enumeration rate limits.
- Authz metrics and audited outcomes.
- No raw profile payloads/tokens in logs.
- Never convert 503 into a cacheable 404.

## 37. HTTP/Browser/CDN: Private Profile APIs Should Use no-store

A personal profile route:

```http
GET /api/me/profile HTTP/1.1
Authorization: Bearer <token>
```

Response can set:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

Per HTTP semantics, `no-store` instructs HTTP caches not to store the response. However:

- It does not clear internal Caffeine/Redis caches.
- It does not retroactively delete copies stored under earlier policies.
- It does not replace access control, TLS, or data minimization.
- It does not stop logs, snapshots, or intentional client saving.
- It does not prove session/permission revocations took effect.

### Spring MVC illustration

```java
@GetMapping("/api/me/profile")
public ResponseEntity<MyProfileView> me() {
    MyProfileView view = authorizedProfileService
        .readOwnProfile(currentTrustedPrincipal());

    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(view);
}
```

This snippet is a skeleton requiring Spring MVC imports and valid identity context. Spring Security may configure default cache headers, yet **you must verify the final HTTP response** through filter chains, gateways, and CDNs.

### When to use private instead of no-store?

`Cache-Control: private, max-age=30` lets a browser’s private cache store the response for 30 seconds while forbidding shared caches. Use only when data/privacy and revocation policies allow it; `private` does not mean “do not store”.

**Never add `public`/`s-maxage` to personalized responses** just to raise CDN hit rates. `Authorization`/`Cookie`/`Set-Cookie` headers alone do not guarantee shared caches will skip storing under every configuration.

## 38. Protecting Personal Data in Redis and Memory

A profile cache backend may hold PII inside:

- Redis key/value bytes.
- Caffeine heap of each JVM.
- Redis snapshots/backups/AOF if enabled.
- Client buffers and replication traffic.
- Logs, traces, profiler dumps, and support exports.
- Monitoring dashboards and test fixtures.

Principles:

1. **Minimize:** do not cache unnecessary fields; use allowlisted DTOs.
2. **Scope:** one cache region per appropriate projection/classification.
3. **Transport:** TLS/secure networking per topology.
4. **Access:** dedicated Redis ACLs/credentials, principle of least privilege.
5. **At rest:** encrypt storage/backups if policy requires; verify provider controls.
6. **Retention:** TTL and cleanup within permitted periods; backups require separate policies.
7. **Secrets:** never place access tokens, refresh tokens, password hashes, or TOTP seeds in business caches.
8. **Deletion:** deleting a subject must account for L1, L2, negative/derived projections, and HTTP caches if any.
9. **Observability:** mask/redact logs; exclude profile IDs/emails from high-cardinality labels.
10. **Test/staging:** never use unauthorized production PII or production Redis endpoints.

**TTL/DEL only affects live cache entries**; it does not ensure data was removed from backups, logs, or client devices. Data deletion workflows must cover the full data lifecycle and applicable policies.

## 39. Serialization and Versioning of Security DTOs

Caffeine normally holds Java objects; Redis holds serialized bytes. Verify:

- Only fields belonging to the permitted projection are serialized.
- Do not rely on serializers automatically traversing JPA relationships.
- Do not enable dynamic polymorphic deserialization from untrusted data.
- Versioned envelopes include `schemaVersion`, `dataRevision`, `policyGeneration`, `projectionType`, and `tenantScope` when needed.
- Rolling releases A/B can read compatible cache payloads or use separate namespaces.
- Deserialization failure is an error, never falling back to default private data.
- Capacity plans cover purging/cleaning up old schemas.
- Retention of security-sensitive payloads is documented.

Example envelope:

```json
{
  "schemaVersion": 3,
  "tenantScope": "t42",
  "subjectId": "u17",
  "projection": "PUBLIC",
  "profileRevision": 219,
  "policyGeneration": 104,
  "payload": {
    "displayName": "An",
    "avatarUrl": "/avatars/u17.png"
  }
}
```

**Envelope metadata itself does not prove permission.** Callers must still verify current policy; a `policyGeneration` written from an untrusted source or read from a lagging replica does not protect revocation.

## 40. Metrics: Measuring Effectiveness Without Exposing Users

| Metric | Interpretation |
| --- | --- |
| `profile_cache_lookup_total{tier,region,outcome}` | HIT/MISS/STALE/ERROR; no per-user labels |
| `profile_cache_hit_ratio` | Hit rate across public/directory/private |
| `authz_decision_total{outcome,actionClass}` | ALLOW/DENY/UNKNOWN, low cardinality |
| `authz_check_latency_p95_p99` | Cost of checking current permissions |
| `authz_revocation_visibility_seconds` | DB revoke → new requests blocked |
| `profile_stale_rejected_total` | Version guard rejecting cached values |
| `cross_tenant_denied_total` | Policy blocks of cross-scope reads, no raw subject logged |
| `profile_source_reads_qps` | Source load on cache misses |
| `cache_invalidation_lag_seconds` | Profile/ACL commit → cache reaches new generation |
| `redis_error_total` | Timeout/connection/deserialization failures |
| `caffeine_eviction_total` | Memory pressure/hot set |
| `profile_response_latency_p95_p99` | End-to-end read path performance |
| `profile_sensitive_fields_leaked_total` | **Incident**; handle as security incident, not just a statistic |

### Safe tracing tips

- Trace spans for authn, authz, L1, L2, source, and projection.
- Use route templates/tenant tiers instead of raw tenant IDs in shared metrics.
- Never log emails, phones, subject lists, cache keys, tokens, or values.
- Access audits may record subject IDs under separate policies with strict access/retention, distinct from application debug logs.
- Every DENY/UNKNOWN should record a non-disclosing policy code reason.
- Verify `sourceRevision`/`policyGeneration` mismatches in controlled test/probe systems.

**A high hit rate is not success if a user who lost permission can still read a profile.**


## 41. Sizing Caches: Private Projections Explode Cardinality

Suppose a directory has:

- 100,000 profiles.
- 20,000 viewers.
- Each viewer can view an average of 500 profiles.
- Average private/directory projection payload is 1.5 KiB, excluding overhead.
- Average public projection is 0.5 KiB.
- Temporarily ignore fragmentation, metadata, and compression.

If caching **a separate directory projection per viewer–subject pair**:

\[
N_{\text{viewer-subject}}
=20.000\times500
=10.000.000\ \text{entries}
\]

\[
M_{\text{payload}}
=10.000.000\times1{,}5\ \text{KiB}
\approx14{,}31\ \text{GiB}
\]

That is only serialized payload in an ideal model; adding key strings, object overhead, Redis metadata, replication, persistence buffers, and headroom costs considerably more.

If caching only **one public projection per subject**:

\[
M_{\text{public}}
=100.000\times0{,}5\ \text{KiB}
\approx48{,}83\ \text{MiB}
\]

The cardinality gap is massive. Naturally, public projections lack directory/private fields and cannot replace every query. Still, it illustrates why **caching safely shareable data** usually beats caching every viewer variant.

### Trade-offs

- Key too broad → data leak risk.
- Key too narrow → redundant duplicates, low hit rate, high eviction.
- Neither extreme is right: split data into public/shared vs. private/authorization-sensitive; measure access patterns and enforce clean boundaries.

## 42. Calculating Source Load When Both L1/L2 and Authz Have Costs

A system has:

- 15,000 profile GET/s.
- Every request needs a valid authorization check.
- 70% of reads qualify for the public projection.
- Caffeine L1 hits 80% **within the public request group**.
- Redis L2 hits 90% **of public L1 misses**.
- The remaining 30% are private/directory projections read from source (assuming uncached private parts).
- One source load maps to one database query in this simplified model.

Public lookups:

\[
Q_{\text{public}}=15.000\times0{,}7=10.500/s
\]

Public L2 lookups:

\[
Q_{\text{L2}}=10.500(1-0{,}8)=2.100/s
\]

Public DB source reads:

\[
Q_{\text{DB,public}}=2.100(1-0{,}9)=210/s
\]

Private/directory source reads:

\[
Q_{\text{DB,private}}=15.000\times0{,}3=4.500/s
\]

Assumed total:

\[
Q_{\text{DB,total}}=210+4.500=4.710/s
\]

**Key point:** caching public projections does not eliminate 15,000 authorization checks/s. If authz is the bottleneck, optimize authorization sources/evaluation **without sacrificing revocation semantics**, rather than simply resizing Redis.

### During a Redis outage

If L1 still hits 80% on public traffic while L2 fails, up to 2,100/s public L1 misses attempt source fallback. If the DB only tolerates 500/s extra, you need source budgets, queue bounds, and degraded/fail-fast behavior. For private data, never skip permission checks to save time.

## 43. Mandatory Security Test Matrix

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Public cache hit | Two viewers read public u17 | DTO contains only public fields |
| Admin→guest | Admin warms cache, then guest reads same subject | Guest sees no admin fields |
| Cross-tenant | u17 in t42; caller in t77 | t42 mapping cannot be used when policy denies |
| Viewer role change | Warm directory view then downgrade role | Post-revoke requests blocked/restricted per SLO |
| Relationship revoke | Manager u20 loses relationship to u17 | Stops returning private fields |
| Subject privacy change | u17 flips PUBLIC→PRIVATE | Cached public view not served against policy |
| Tenant policy change | Epoch bumps | Old policy projections invalidated |
| Self profile | u17 views own profile | Gets self-allowed fields, not admin fields |
| Impersonation | Support view-as ends | Support projection never reused in user session |
| Disable viewer | Token remains unexpired | Policy revocation takes effect per contract |
| Subject DELETE | Warm profile then delete | Old profile is not resurrected |
| Subject RESTORE | Prior cached negative 404 | Authorized viewers see new data |
| Authorization dependency down | Redis retains old ALLOW | Private data not returned via stale ALLOW |
| Redis timeout | L1 miss | Not converted to 404/ALLOW; budgeted fallback |
| Redis replica lag | Revoke on primary, replica behind | Lower version rejected on strict reads |
| Loader race | Loader rev218, commit rev219, invalidate, loader finishes | rev218 not published/served against policy |
| Key schema migration | Pods v3/v4 concurrent | No cross-type deserialization or cross-scope leak |
| HTTP shared cache | User A and B GET profile API via CDN | No shared caching of private responses |

**First test to prioritize:** admin warms cache → guest reads same profile. It catches subject-only keys easily and closes a direct data leak path.

## 44. Spring Security Integration Tests Must Traverse the Proxy

A unit test instantiating `new ProfileService(...)` misses:

- Authentication filters.
- Method security advice.
- Spring caching proxies.
- Redis/CacheManager.
- Serialization.
- HTTP `Cache-Control`.

Therefore, run at least one `@SpringBootTest` or `@WebMvcTest` suite with real infrastructure to verify:

1. User A and User B authenticate with distinct identities/scopes.
2. Call HTTP endpoints through the full Spring MVC/Security pipeline.
3. Warm the cache with the higher-privileged user.
4. Call the same subject with the lower-privileged or unauthorized user.
5. Assert response fields and status, not just repository query counts.
6. Verify HTTP no-store/private policy on 200/403/404/5xx as appropriate.
7. With Redis, inspect serialized values to confirm only expected public fields exist.
8. Test after-commit invalidation through a real update path.

### Pseudocode test objective

```java
@Test
void adminCacheHitMustNotLeakPrivateFieldsToGuest() {
    // Arrange: tenant t42, subject u17, admin A, guest B.
    // Admin A reads u17; response contains only A-allowed fields.
    // Guest B reads same subject ID.
    // Assert: B sees public DTO only, or 403/404 per policy.
    // Assert: no phone, privateNotes, salaryBand in B response.
    // Assert: warm cache cannot bypass authorization.
}
```

**Why assert response contents?** A cache can report “valid hit” metrics while returning private fields. Measuring hit rates or counting source loads will not catch privacy bugs without content assertions.

### Do not test roles via self-declared headers

Unless a trusted gateway validates the header and the service verifies its origin, tests should use framework-provided mock authentication, valid test JWTs, or proper security test contexts. Do not send `X-Role: ADMIN` to simulate principals when production lacks a matching trust boundary.

## 45. Deterministic Race Testing with Latches, Not Sleeps

A race test should precisely control interleaving:

```text
Thread A: authorized at policyRev53
Thread A: starts source load; pauses before publish
Thread B: DB COMMIT revoke policyRev54
Thread B: invalidate/advance policyGeneration
Thread A: resumes and attempts cache put
Thread C: new GET by revoked viewer
Expected:
  A's stale private projection not published as current;
  C cannot see private fields.
```

Use `CountDownLatch` and `CompletableFuture`:

```java
CountDownLatch loadedOldSnapshot = new CountDownLatch(1);
CountDownLatch releaseOldLoader = new CountDownLatch(1);

// Loader A:
//   oldSnapshot = repository.readAtRevision(218);
//   loadedOldSnapshot.countDown();
//   releaseOldLoader.await();
//   cache.publishIfCurrent(oldSnapshot, policyRev53);

// Test:
//   start loader A;
//   assertTrue(loadedOldSnapshot.await(testTimeout));
//   commitPolicyRevocation(54);
//   releaseOldLoader.countDown();
//   await completion;
//   assertRevokedViewerCannotReadPrivateFields();
```

This is a **pseudocode test sketch** without a concrete harness. Always include timeouts to prevent hung tests; avoid arbitrary `sleep(100ms)` hoping event delivery lines up as expected.

### Multi-JVM/Redis tests

- Pod A L1 holds a public/directory projection.
- Pod B commits a privacy change.
- Pod A misses events for a simulated window.
- Policy generation guards or authoritative checks still block leaks.
- Restart Pod A; stale keys in Redis must not roll permissions backward.
- Redis replica lag; strict authorization never reads stale grants.
- DELETE/RECREATE the same `userId` with a new incarnation; old loaders do not revive old projections.

**If a test fails due to a rare race, treat it as a design warning rather than a flaky test to ignore.**

## 46. Case Study A: Multi-Tenant Enterprise Directory

Context:

- A SaaS platform serving 250 tenants.
- Thousands of employees per tenant.
- Public fields: `displayName`, `avatar`.
- Directory fields: `team`, `workEmail`.
- Sensitive fields: `personalPhone`, `employeeId`, `privateNotes`.
- Directory permissions depend on tenant membership and team relationships.
- Employees can switch teams or have accounts locked immediately.
- 20 Spring Boot pods, Redis L2, and Caffeine L1.
- Many profile updates and permission changes occur daily.

### Proposed design to evaluate

1. **Authenticated context:** verify tenant and viewer identity.
2. **Current authorization:** check action, relationship, and field visibility before responding.
3. **Public projection:** cache immutable DTOs by tenant+subject+schema version.
4. **Directory projection:** if cached, use scope/policy generation and bounded lifetimes; measure cardinality.
5. **Sensitive fields:** load from source under current grant; often uncached.
6. **After-commit changes:** DB update + durable outbox; consumer invalidates L1/L2 or switches generations.
7. **Revocation:** read path enforces strong checks so stale ALLOW is never trusted even if events lag.
8. **HTTP:** `no-store` for user/private APIs; public directory landing pages use HTTP shared cache only when truly public.
9. **Failure:** Redis timeouts never bypass authz; global source load budget.
10. **Observability:** stale policy generations, revocation visibility, DB QPS, p99, and audits.

### Why not just use key `tenant:subject:role`?

A `MANAGER` role granted in tenant t42 might only grant access to their direct reportees. Two different managers share the same role yet have different relationships with the subject, so `role=MANAGER` cannot determine the projection.

**Permission scopes must reflect relationships/resources and current authorization**, not just role names.


## 47. Case Study B: Public and Private Social Profile Pages

A social application lets users:

- Set profile visibility to PUBLIC, FRIENDS_ONLY, or PRIVATE.
- Hide friend lists and phone numbers per consent.
- Block specific viewers.
- Edit avatar, display name, and short bio.
- Serve parts of public profiles via CDN to unauthenticated visitors.
- Allow reading private details when the viewer is the owner or authorized.

### Possible keys

```text
public-profile:v3:subject=u17:profileRev218
friend-view:v3:viewer=u20:subject=u17:aclGen54
self-view:v3:viewer=u17:subject=u17:policyGen104
```

These are **logical keys**; production needs tenant/scope namespaces in multi-tenant setups, and self-view should be skipped if sensitive.

### PUBLIC → PRIVATE transition

Suppose:

```text
t0  CDN holds /public/users/u17 with s-maxage=300.
t1  User u17 switches PUBLIC -> PRIVATE, DB COMMIT.
t2  Origin Redis/Caffeine still holds old public DTO.
t3  CDN purge sent.
t4  CDN fetches origin and may get old public DTO if origin is not ready.
```

Correct design:

1. Privacy changes increment `visibilityGeneration`.
2. After commit, read paths verify current publicness before serving public DTOs.
3. Invalidate/version-switch affected public L1/L2 snapshots.
4. Purge public CDN URLs/tags if previously cached.
5. On CDN refill, origin must not return a public DTO if current privacy is PRIVATE.
6. Return private/no-store responses when the endpoint now requires auth.
7. Test prior cached 200, subsequent 403/404 per policy, including edge/browsers holding older copies.

**Challenge:** a public HTTP response already cached in browsers or CDNs before a user switched to PRIVATE cannot be “recalled from every device” via Redis DEL or CDN purge alone. Establish clear public disclosure contracts, reasonable TTLs/retention, and privacy update policies—avoiding public caching for data needing instant retraction.

### Blocking a viewer

If u17 blocks u20, u20’s cached friend-view must stop being served per the revocation contract. Incrementing only `profileRevision` is insufficient when ACLs/relationships change separately.

## 48. Synthesis Exercise: Designing Keys, TTL, and Invalidation

A system has:

- 12 Spring Boot pods.
- 50,000 user profiles in one tenant.
- Each profile has `displayName`, `avatar`, `workEmail`, `personalPhone`, `managerId`, `visibility`.
- Public DTO has name and avatar, assumed 0.8 KiB/entry.
- Directory DTO adds `workEmail`/`managerId`, 1.6 KiB/entry.
- A manager can view directories of **direct reportees**, not the whole tenant.
- 5,000 managers, averaging 20 reportees each.
- 10,000 profile read requests/s; 80% need only the public DTO.
- For public DTOs, Caffeine L1 hit rate is 75%, and Redis L2 hit rate is 90% on L1 misses.
- When someone changes teams, manager–reportee relationships change.
- Upon permission revocation, new requests after commit must not use stale ALLOW decisions.
- A Redis outage occurs concurrently with many ACL updates.
- The DB tolerates at most 300 extra public profile reads/s during an outage.

### Questions

1. Is key `profile:{subjectId}` safe for both public and directory views? Why?
2. Should key `directory:{tenant}:{subject}:role=MANAGER` be used when two managers do not manage the same reportees?
3. When manager u20 loses access to u17, what must be invalidated or checked?
4. What is the risk of putting `@Cacheable` directly on a method containing `requireAuthorization()`?
5. Calculate payload RAM for 50,000 public DTOs in Redis assuming 0.8 KiB/entry.
6. If caching 5,000×20 directory projections separately, roughly how many MiB of serialized payload?
7. What are public requests/s and Redis L2 requests/s under normal operation?
8. What is the ideal public DB source reads/s?
9. During a Redis outage, how many public L1 misses/s want to hit the DB? Does it exceed the 300/s extra budget?
10. If a permission is revoked at t=1 while cached ALLOW TTL=300s from t=0, how long can the stale ALLOW window be?
11. If a revoke event invalidated Redis yet Pod B missed the L1 invalidation, is the next request safe?
12. If an old loader reads ACL rev53 and publishes after DB commit rev54, what mechanism blocks it?
13. A public profile flips to PRIVATE while the CDN still holds a cached 200; what must happen?
14. When the authz service is unavailable, may a directory DTO be served from warm Redis?
15. List the five most critical tests before deployment.

### Answers and Analysis

**1. Unsafe.** The same key could contain a private projection populated by a higher-privileged viewer and then returned to another viewer. Separate public and directory regions/projections and authorize every request.

**2. Insufficient.** Two users share the MANAGER role while access depends on specific manager→reportee relationships, subject, and tenant. Never equate a role name with a shared permission scope.

**3. Current authorization check**, updating relationship/ACL generation, invalidating related cached directory views/ALLOW decisions, plus outbox/reconciliation if policy demands. Do not delete only the public profile.

**4. Cache hits can bypass the method body**, skipping `requireAuthorization()`. Place the guard outside the cached method and test Spring proxy behavior.

**5. Public payload:**

\[
50.000 \times 0{,}8\ \mathrm{KiB}
=40.000\ \mathrm{KiB}
\approx39{,}06\ \mathrm{MiB}
\]

Excludes Redis key/allocator metadata and replication.

**6. Directory projections:**

\[
5.000\times20=100.000\ \text{entries}
\]

\[
100.000\times1{,}6\ \mathrm{KiB}
=160.000\ \mathrm{KiB}
\approx156{,}25\ \mathrm{MiB}
\]

Serialized payload only; actual memory is higher. Even so, this cardinality is smaller than caching all viewers × all profiles, depending on access patterns.

**7. Public requests and L2:**

\[
Q_{\text{public}}=10.000\times0{,}8=8.000/s
\]

\[
Q_{\text{L2}}=8.000(1-0{,}75)=2.000/s
\]

**8. Ideal public source loads:**

\[
Q_{\text{DB,public}}=2.000(1-0{,}90)=200/s
\]

Ignoring refreshes, duplicate loads, and source revision checks.

**9. Redis outage:** 2,000 public L1 misses/s seek fallback, whereas the extra budget is only 300/s; you need bounded fallback, circuit breakers, and load shedding. Never serve private data when authz is unavailable.

**10.** Nearly 299 seconds in a model without invalidation or authoritative revision checks. Unsuitable for strict revocation.

**11.** Safe only if the read path does not rely on stale L1 to assert permission and current authorization/revision guards block it; if cached projections are returned directly without a guard, a leak occurs.

**12.** Use source revision/policy generation fencing and conditional publishing, keeping a sufficiently durable revision floor even when keys are deleted/evicted.

**13.** Block origin from returning public DTOs immediately after commit, invalidate L1/L2 and public CDN representations within available controls, and evaluate browser-cache policies and prior client downloads.

**14.** No, if current permissions cannot be confirmed per contract; fail closed/return infrastructure errors per policy. Never turn an outage into ALLOW.

**15.** Admin→guest warm-cache leak test, cross-tenant test, revoke + L1 lag, old-loader race, Redis/authz outage. Add privacy change + CDN and negative 403/404 scope tests where applicable.

## 49. Runbook: Suspected Profile Data Leak via Cache

When discovering User B saw User A’s private data, **prioritize stopping ongoing exposure** before optimizing hit rates.

### Phase 1 — Containment

1. Identify the affected route and cache region.
2. Enable bypass or return safe errors on the affected read path if needed.
3. Stop shared caching for personalized responses; enforce proper `no-store`/private policies.
4. Identify whether the cause is key collision (tenant/viewer/projection), authz bypass, or stale positive ALLOW.
5. Do not log additional raw PII while debugging during mitigation.
6. If CDN/proxy caches exist, issue targeted purges for affected representations per incident policy.
7. Do not purge-all unrelated regions without justification and a source load budget.

### Phase 2 — Root cause

1. Reproduce with two principals and the same subject.
2. Check whether `@Cacheable` advice skipped an authorization method body.
3. Inspect the actual `CacheManager`, serializer, and cache key construction.
4. Compare source profile revision against policy/relation generation.
5. Inspect DB commit/outbox/invalidation delivery and L1 caches missing events.
6. Check old-loader-after-revoke/DELETE/CREATE races.
7. Check Redis replica read lag or shared CDN key/`Vary` settings.
8. Scope affected users, data, timeframe, and cached copies via authorized audit logs.

### Phase 3 — Remediation

1. Move authorization guards outside the cache-hit path.
2. Separate immutable DTOs per projection, removing unnecessary fields.
3. Fix tenant/viewer/subject/policy scoping in cache keys.
4. Implement reliable version/generation fencing and after-commit invalidation.
5. Roll out controlled cache key schema migrations with expiry bounds for old keys.
6. Verify source load budgets under sudden miss spikes.
7. Add regression tests for admin→guest, cross-tenant, revoke, false 404, and outages.
8. Execute security incident handling, notifications/investigations per organizational policy and applicable obligations.

### Phase 4 — Verification

- Revoked users can no longer read private fields on either cache hit or miss.
- The same subject’s profiles never bleed projections across principals.
- After logout/disable, stale sessions/tokens are never trusted against contract.
- Redis/Caffeine/CDN metrics align with the remediated state.
- DB QPS and p99 remain stable following targeted invalidation.
- New cache entries store only permitted fields for permitted durations.

**Do not declare “deleting the Redis key fixed it”** while browser/CDN caches, L1s across JVMs, backups, logs, and vulnerable code paths can still re-cache improperly.

## 50. Anti-Patterns to Eliminate

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Cache principal-dependent `getProfile(subjectId)` keyed only by subject | Cross-viewer disclosure | Separate policy guard and projection cache |
| Check permissions only inside `@Cacheable` method | Cache hit skips method | Guard outside cached method |
| `role=ADMIN` means permission to view all tenants | IDOR/cross-tenant leak | Resource + tenant + field authorization |
| Add `viewerId` to key and assume it is enough | Revocations not updated | Current authz + policy generation |
| Cache positive ALLOW for 15 minutes on private data | Stale authorization | Skip caching or enforce strong revoke protocol |
| Trust old JWT roles while ignoring revokes | Unexpired tokens keep old rights | Session/policy validation per contract |
| Cache full JPA entity and blacklist fields | New fields easily leak | Immutable allowlisted projections |
| Caffeine `expireAfterWrite=30s` means immediate revoke | TTL leaves window open | Authorization guard/invalidation |
| Redis DEL only, ignoring JVM L1 | Stale projections remain in pods | Multi-tier invalidation/versioning |
| Cache private profiles in CDN to boost HITs | Shared cache leak | no-store/private, CDN bypass |
| Use `Vary: Cookie` instead of privacy policy | Insufficient security | Never shared-cache personalized responses |
| Treat Redis Cluster as strongly consistent | Replication and DB races remain | Source revision/read guards |
| Read Redis replica for latest ALLOW check | Replica lag | Authoritative routing/version floor |
| Authz outage → serve stale ALLOW | Continued access post-revoke | Fail closed |
| Redis timeout → 404 global negative cache | Masks errors, breaks other viewers | Separate MISS/ERROR/DENY |
| Keys containing email/token/PII | Exposed in logs/monitoring | Opaque IDs, redaction |
| Overwrite cache with rev218 after rev219 commit | Data rollback/wrong permissions | Conditional publication/fencing |
| Cache publicness inside long-TTL DTO | Privacy changes unapplied | Current policy guard |
| DELETE key erases revision floor too | Old loaders resurrect stale data | Tombstone/incarnation |
| Single cache region for public/admin DTOs | Type/visibility confusion | Region/schema isolation |
| All tests use NoOp CacheManager | Key/permission bypass hidden | Real-cache integration tests |
| Measure hit rate only, not denied-after-revoke | Privacy bugs undetected | Security freshness metrics |
| Invalidate whole tenant when one user changes avatar | Avalanche and DB overload | Dependency-specific events |
| Purge-all “to be safe” without load budget | DB outage while client copies remain | Targeted mitigation + policy fix |

## 51. Acceptance Checklist for Authorized Profile Caching

### Data and permission model

- [ ] Viewer, subject, and tenant are separated explicitly in the API contract.
- [ ] Actions, relationships, consent, and field-level permissions are defined.
- [ ] Public/directory/self/private/sensitive fields are classified.
- [ ] Output DTOs are allowlisted immutable projections.
- [ ] Full entities are not stored in shared caches without explicit need and controls.
- [ ] Role names alone do not grant access across all subjects/tenants.
- [ ] Sources of truth for profiles and ACLs/policies have clear ownership.

### Authorization and cache keys

- [ ] Authorization executes on both cache HITs and MISSes.
- [ ] Enforcement does not depend on `@Cacheable` method bodies running.
- [ ] Tenant/subject/projection/variant are properly included in cache keys.
- [ ] Viewer-specific projections are isolated or left uncached when reuse is low.
- [ ] Policy/ACL/relation generations are checked when permission scope changes.
- [ ] Permissions are never taken from unverified request headers.
- [ ] Positive ALLOW is not cached past the revocation window against contract.
- [ ] In-flight request behavior during revocation is explicitly defined.
- [ ] Passwords/tokens/emails/phones/raw sensitive claims are excluded from keys.
- [ ] Negative 403/404s are not shared across mismatched viewer scopes.

### TTL, invalidation, and versioning

- [ ] Data revisions and access/policy revisions are tracked separately.
- [ ] Both profile UPDATEs and ACL/relation UPDATEs have matching events/guards.
- [ ] Revoke, hide, DELETE, RESTORE, and tenant moves are tested.
- [ ] After-commit invalidation or outbox is used when reliability requires it.
- [ ] Old-loader races are blocked via generation/fencing.
- [ ] Redis key eviction does not erase required revision floors.
- [ ] Caffeine L1 across multiple JVMs does not drop policy revocations.
- [ ] L1 does not grant fresh TTLs to stale L2 entries beyond freshness policy.
- [ ] Cache miss, stale, negative, and infrastructure errors are categorized separately.
- [ ] TTL alone is never used as proof of strong revocation.

### Security and operations

- [ ] Redis uses TLS/ACLs/network isolation and secret rotation.
- [ ] Serialization schemas/versions are verified for rolling deployments.
- [ ] Private HTTP responses carry security-reviewed `no-store`/private policies.
- [ ] CDNs never shared-cache personalized profile responses.
- [ ] Cache entries/backups/logs follow data retention policies.
- [ ] Permission service outages do not default to open access.
- [ ] DB fallback obeys a global source-load QPS/concurrency budget.
- [ ] Stampede protection never replaces source revision guards.
- [ ] Metrics contain no raw PII/tokens/high-cardinality user IDs.
- [ ] Revocation visibility and cross-tenant security alerts exist.
- [ ] Runbooks cover privacy incidents, targeted invalidation, and rollback.

### Testing

- [ ] Admin warm-cache → guest same subject test.
- [ ] User A/tenant A → User B/tenant B test.
- [ ] Profile PUBLIC→PRIVATE flip while Caffeine/Redis/CDN are warm.
- [ ] Role/group/membership/relationship revocation test.
- [ ] Authz service unavailable while Redis retains stale ALLOW.
- [ ] Redis timeout, replica lag, and fail-closed behavior test.
- [ ] Loader finishing after invalidation or DELETE test.
- [ ] CREATE/RESTORE against cached 404 test.
- [ ] Spring proxy/self-invocation and real CacheManager test.
- [ ] Serializer/schema migration across app versions test.
- [ ] p95/p99, conditional hit rate, and source QPS under invalidation bursts.
- [ ] Test ensuring newly added entity fields do not leak into public responses.

## 52. Conclusion

**Caching user profiles with authorization combines performance, data modeling, and security—it cannot be solved merely by picking Redis, Caffeine, or a TTL.** Cache keys must reflect data identity and scope, yet **a correct key never replaces current permission checks**. Cache hits must never bypass authorization, and returned data must be allowlisted projections rather than full ORM entities filtered by blacklists.

A trustworthy DATA_CACHING design **separates authorization from data retrieval**, caches public/minimal immutable DTOs in appropriate tiers, restricts or avoids private decision caches, manages **profile revisions and policy/relation generations independently**, runs post-DB-commit invalidation with outboxes where needed, prevents old-loader races, fails closed when permissions cannot be verified, and enforces `no-store`/private HTTP policies on sensitive responses. Measure **hit rate, latency, DB QPS, revocation visibility, and privacy outcomes** together to prove caching improves operations without compromising correctness, freshness, or access boundaries.
