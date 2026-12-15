# Authorization cache

## 1. Caching permission decisions is part of the security mechanism

An authorization cache stores results or data used to evaluate authorization decisions. Its goal is typically reducing latency, lowering load on policy evaluation engines, and avoiding repeated reads of roles, relationships, or resource attributes.

For example, an API checks whether user Minh may read document D in tenant A. If the answer was just computed and conditions remain valid, the system can reuse the result instead of re-evaluating everything.

However, permissions can change while cached entries live:

- Minh is removed from the group holding read access.
- D is moved to a restricted scope.
- An admin modifies policy or adds a block rule.
- A session is revoked or delegated rights expire.
- Strong authentication is no longer fresh enough for a sensitive action.

Thus, a requirement saying “cache permissions for 5 minutes” is insufficient for secure design. Clarify what is cached, which inputs keys hold, how long results are usable, which changes invalidate them, and how the system responds when freshness cannot be verified.

In the **Authorization requirements** chapter, this lesson turns caching risks into concrete, measurable, and verifiable requirements—linking them to architecture, logging, revocation, and test criteria across the lifecycle.

## 2. Identifying exactly what is cached

Not every user-related cache carries the same semantics.

| Cache type | Typical stored data | Primary risk |
|---|---|---|
| Decision cache | Allow/deny for subject action on resource | Reusing outcomes out of scope or stale |
| Role/grant cache | Roles, permission sets, or memberships | Continuing to use revoked permissions |
| Relationship cache | Groups, ownership, shares, parents in ReBAC | Stale relations produce no-longer-valid derived permissions |
| Attribute cache | Resource tenant, state, sensitivity level | Right formula evaluated over stale data |
| Policy cache | Rule versions or evaluator bundles | Continuing to apply old policies |
| Session/token state cache | Session validity, token check outcomes | Missing revoked sessions or tokens |
| Business response cache | Document contents, records, export files | Serving data to users no longer allowed even after decision caches clear |

A newly computed decision can still stem from stale attribute data. Clearing decision caches while keeping stale membership caches can immediately produce a stale ALLOW with a brand-new expiration.

Similarly, invalidating permission caches does not automatically invalidate file download URLs, CDN responses, or in-flight sessions. Specifications must follow the entire data-delivery path.

## 3. Defining the safety contract before performance targets

### 3.1. Three foundational questions

Before picking a TTL, answer:

1. **Equivalence scope:** which two requests may genuinely share one decision?
2. **Freshness:** how long may permission or data changes go unreflected?
3. **Enforcement point:** must checks remain true at read time, write time, command dispatch, or throughout a long stream?

TTL (time to live) is an entry lifespan. It is an enforcement tool for staleness bounds, not by itself the system's revocation contract.

### 3.2. Grouping actions by risk

Example for a multi-organization document management platform:

| Action | Sample cache policy | Additional conditions |
|---|---|---|
| View routine metadata | Reuse decisions within agreed staleness limits | Still authenticate requests and verify resource/tenant |
| Read restricted content | Require sufficiently fresh permission mark for data version | Do not read new content using pre-scope-change permissions |
| Bulk data export | Check permissions at job intake, before querying, and before download | Dedicated permission and sufficiently fresh auth evidence |
| Admin permission grant | Do not reuse ALLOW decisions across requests in this example | Check current conditions at write point |
| Payment or single-use confirmation | Do not treat cached ALLOW as proof of single-use consumption | Still requires atomic check and consumption |

These are illustrative choices, not universal product rules. Disabling decision caches for an action is also insufficient if the evaluator still reads overly stale attributes.

### 3.3. Writing verifiable requirements

> For in-scope read APIs, the system may reuse decisions only for the same subject, tenant, action, resource, and permission-affecting context. Expired decisions or those failing minimum permission marks must not be used. Revoked relationships must stop generating permissions within at most 60 seconds after the revocation command is successfully committed at the authoritative source.

This requirement must be detailed with data sources, checkpoints, latency budgets, and test evidence. Sixty seconds in this lesson is a hypothetical parameter.

## 4. Designing cache keys around decision semantics

### 4.1. Inputs that can alter permissions

A conceptual key:

```text
key = hash(canonical(
    namespace,
    subjectIdentity,
    delegationContext,
    tenantIdentity,
    action,
    resourceType,
    resourceIdentity,
    relevantPolicyVersion,
    relevantAuthorizationVersions,
    relevantContext
))
```

Not every system puts all fields directly in the key. Some attributes can be checked upon reading entries or managed via version mechanisms. What is mandatory is preventing two contexts with different outcomes from colliding onto the same result.

| Component | Why evaluate it? | Flaw if missing |
|---|---|---|
| Stable subject | Distinguish users and service identities | User B receives A's decision |
| Tenant | Same IDs or roles can exist across organizations | Cross-organization bypass |
| Action | Read, edit, share, and export mean different things | Read permissions used to edit/export |
| Resource type and ID | Two types may share identical local IDs | Document permissions applied to other records |
| Delegation context | Services may act on behalf of different users | Broad service rights substitute for requester |
| Policy/permission version | Rules or relationships can change | Stale decision survives revocation |
| Auth strength and time | Actions may require recent MFA | Earlier result skips step-up |
| Decision-affecting context | Assignments, purpose, state, or expiration | Reused outside evaluated conditions |

Do not blindly stuff every header into keys. Inventory attributes that genuinely decide permissions, define trusted sources, and test their effects.

### 4.2. Attributes must come from trusted sources

Never use client-declared roles, tenants, auth levels, or permission versions as trusted bases.

For instance, tokens can carry permission version numbers at issuance time. A valid signature proves the issuer stated that claim; it does not prove that version remains current after permissions were revoked. To use versions for change detection, cross-check against sufficiently fresh authoritative state.

Tenant in a URL can represent the scope the user requests to access. The server must still verify membership and the resource's real tenant.

### 4.3. Key canonicalization and namespace isolation

Canonicalization must preserve semantics:

- Distinguish absent fields from specific values if policy distinguishes them.
- Avoid ambiguity across numbers, strings, case sensitivity, or delimiters.
- If a set is unordered, canonicalize order before hashing.
- Separate environments, services, decision types, and entry format versions.
- Never collide local IDs across tenants or resource types.

Arbitrary string concatenation like `user + ":" + action + ":" + id` can cause semantic collisions if components may contain delimiters. Use well-defined serialization structures.

Key hashing is not data encryption. Do not embed bearer tokens or unnecessary sensitive data in keys, logs, or metric labels just because part of it was hashed.

## 5. Entries must hold validity conditions, not just ALLOW

A conceptual structure:

```text
AuthorizationCacheEntry:
    formatVersion
    effect
    policyVersion
    authorizationRevisionOrDependencyVersions
    evaluatedAt
    sourceFreshnessBounds
    usableUntil
    obligations
    trustedIssuerOrIntegrityMetadata
```

Where:

- **effect:** outcome such as ALLOW or DENY; some systems have outcomes requiring extra conditions.
- **usableUntil:** final timestamp permitted for reuse per policy.
- **sourceFreshnessBounds:** staleness limits of source data used.
- **obligations:** obligations the enforcement point must execute.
- **version:** info to detect policy, relationship, or format changes.

An entry read successfully from storage can still be unusable due to wrong version, insufficient freshness, missing fields, or unexecutable obligations. A storage-layer cache hit does not equal a security-valid cache hit.

### 5.1. Obligations must run on cache hits too

Suppose ALLOW comes with:

- Returning only specific fields.
- Logging audits for every data export.
- Requiring recent authentication.
- Scoping queries.
- Checking quotas or consuming single-use confirmations.

Running these steps only on cache misses turns cache hits into control bypasses.

Never cache “one use remaining” and let concurrent requests share that turn. Being permitted to attempt an action and atomically consuming quota, approvals, or one-time tokens are separate operations; consumption still needs atomic mechanisms.

### 5.2. Lifetimes depend on context

Suppose a user's MFA evidence is 4 minutes 50 seconds old; the task requires no older than 5 minutes. Decisions must not be reused for another 60 seconds just because a global TTL is 60 seconds.

A conceptual formula:

```text
usableUntil = minimum(
    evaluationTime + decisionTTL,
    sourceFreshnessDeadline,
    authenticationFreshnessDeadline,
    delegationExpiry,
    policyNotAfter,
    otherRelevantDeadlines
)
```

Include only relevant limits in the formula. If a dynamic condition cannot be bound safely via keys or deadlines, re-check that condition on every use or do not cache corresponding results.

Cache lifetimes must never resurrect expired tokens or sessions. Every request still passes authentication and session validity mechanisms per system contract.

## 6. TTL alone does not guarantee revocation deadlines

### 6.1. Staleness can traverse multiple tiers

Consider the flow:

```text
Relationship source
    -> relationship replica
    -> attribute cache
    -> shared decision cache
    -> in-process local cache
    -> enforcement point
```

After the source revokes membership, a stale replica may still return “still a member.” The evaluator builds a fresh ALLOW from that data. Then a local cache copies ALLOW and starts a brand-new TTL.

If each tier grants a full lifespan without tracking source age and deadlines, stale permissions can survive far longer than the published TTL.

### 6.2. End-to-end staleness budget

A conservative model for one execution path:

```text
B_total =
    B_upstream_staleness
    + B_reuse_after_evaluation
    + B_clock_uncertainty
    + B_enforcement_delay
```

Requirement is `B_total <= R`, where R is that action's revocation limit.

This formula helps only if each component has real bounds and every intermediate tier is accounted for properly. If multiple caches extend lifetimes independently, add that extension to the budget rather than assuming they fit inside one shared TTL.

Hypothetical example for R = 60 seconds:

| Component | Sample limit |
|---|---:|
| Relationship/attribute data lagging source | 20 seconds |
| Decision reuse measured from evaluation time | 25 seconds |
| Controlled clock uncertainty | 2 seconds |
| From check to protected enforcement point | 5 seconds |
| Total budget | 52 seconds |

This example works only when local and shared caches keep the original maximum deadline of the same decision without minting fresh TTLs, and no unaccounted source or queue sits outside the 20 seconds.

If requests run long before taking effect, the 5-second bound does not hold automatically. Re-check at suitable points or design transactional conditions to meet commitments.

### 6.3. Copying must not make entries younger

When copying L2 to L1:

- Preserve the original validity deadline or compute remaining time.
- Never overwrite `evaluatedAt` with copy time.
- Never treat reading from cache as fresh source evidence.
- Never extend ALLOW merely because many users hit it.

Sliding expiration can help general data yet is dangerous if repeated hits keep extending revoked permissions. If used, enforce a non-extendable absolute safety deadline.

When refreshing decisions, source data must also meet freshness. Re-evaluating identical stale membership is not a valid refresh for revocation commitments.

### 6.4. Time and expiration boundaries

Specifications must state that at `now == usableUntil`, the entry is no longer usable.

Within one process, measuring durations via monotonic clocks prevents backward clock adjustments from extending lifespans. When passing deadlines across machines, define synchronization and clock-uncertainty rules. Monotonic clock values from two machines cannot be compared directly as a shared timestamp.

After restarts or when entry validity cannot be confirmed reliably, never grant a fresh full lifespan automatically. Discard the entry and re-evaluate along a sufficiently fresh path.

## 7. Cache invalidation and races with in-flight evaluations

### 7.1. Event-driven invalidation

When relationships or policies change, sources can emit invalidation events. Requirements must specify:

- Which changes emit events.
- Which caches and enforcement points must receive them.
- Maximum latency.
- Handling duplicate, out-of-order, or lost events.
- Recovery after disconnections.
- How to know consumers caught up to mandatory marks.

Events must publish durably in coordination with source updates, such as an appropriate outbox. Merely “publish after save” without handling process crashes between steps creates dropped events.

TTLs can act as fallback limits when invalidation fails, yet fallback TTLs and source staleness must still fit inside the revocation budget.

### 7.2. Cache deletion can be overwritten by stale results

Dangerous sequence:

```text
1. Request A reads stale membership and begins evaluation.
2. Membership is revoked.
3. Event deletes entry from cache.
4. Request A finishes ALLOW from stale data.
5. Request A writes ALLOW back with a fresh TTL.
```

Requiring “clear cache on revocation” fails to handle this scenario.

Use revisions, generations, or fencing mechanisms to stop stale outcomes from publishing into newer generations. Here, fencing means checking validity marks to block outdated results from writing back.

Example:

> Every evaluation result must carry the data/permission version used. Caches must not publish or use outcomes from an earlier generation once the enforcement point has observed a required newer generation.

Versioning has limits too: if “current version” is read from an overly stale cache itself, it does not prove freshness. Version provenance, propagation, and latency limits require contracts.

### 7.3. Never resurrect older versions on out-of-order events

If event revision 12 arrives before revision 11, consumers must not roll state back to 11. Retries must be idempotent and version updates monotonic within the defined version domain.

Never compare versions from distinct sources as if they formed one global sequence. A system may require separate marks for policy, tenant, subject, and resource.

When changing formats or policies, use clear namespaces/versions so old entries are never interpreted under new semantics.

## 8. Caching ALLOW, caching DENY, and outage handling

### 8.1. Allow and deny outcomes carry different risks

- **Stale ALLOW** can continue supplying revoked permissions.
- **Stale DENY** can delay new permissions, causing outages and leading users to think permissions weren't granted.
- **Evaluation errors** are not stable business DENY outcomes.

Different TTLs can be chosen for ALLOW and DENY based on risk. For instance, reuse ALLOW up to 25 seconds and DENY up to 5 seconds, provided both respect versions and data sources of the sample policy.

A 5-second DENY limit does not prove new permissions appear in 5 seconds if provisioning sources or indexes lag. Commitments for new-grant latency must measure the entire chain similarly to revocation.

Never cache a timeout as “this user never has permission.” If load shedding is needed during dependency failures, manage error states and recovery windows separately rather than conflating them with policy decisions.

### 8.2. Failing caches can fall back to the authoritative evaluation path

If caches are unavailable while authoritative authorization sources remain healthy, systems can evaluate directly with suitable load limits.

Distinguish:

1. Normal cache miss.
2. Cache returns invalid entry.
3. Cache unreadable.
4. Evaluator or attribute source unavailable.
5. Cannot verify required freshness.

The first three can take the primary path if that path meets identical safety contracts. The last two must never turn into ALLOW automatically.

### 8.3. Never extend ALLOW indefinitely when dependencies fail

Stale-while-revalidate allows using old data during refresh for some routine data. For authorization, separate:

- Soft refresh marks to preserve performance and keep data young.
- Final safety deadline `usableUntil`.

Background refreshes can occur within acceptable bounds, yet never serve ALLOW past `usableUntil` merely because dependencies failed. If business needs accept an extra staleness window, incorporate that window into the revocation contract upfront rather than introducing it silently during incidents.

Emergency access, if present, needs its own identity, scope, duration, and audit. It is never an automatic “if both cache and PDP fail, allow” branch.

PDP is Policy Decision Point, the policy-evaluating component. PEP is Policy Enforcement Point, the outcome-enforcing component such as API, worker, or file download service.

### 8.4. Cache stampedes must not compromise controls

When many entries expire together, concurrent requests can re-evaluate simultaneously and overload sources. Approaches include:

- Coalescing identical-key requests briefly.
- Limiting concurrent evaluations.
- Jittering refresh times within safety limits.
- Early refresh or controlled load shedding.

When coalescing requests, coalescing keys must match decision security scope. Never return a result computed for A to B merely because it is the same resource.

Lock wait timeouts or exhausted evaluation budgets must yield controlled responses, never reasons to skip permission checks. Jitter may only shorten or stay within granted time limits, never expand maximum safety deadlines.

## 9. Protecting caches from tampering and poisoning

Authorization caches become permission-granting points if attackers can write ALLOW or manipulate keys.

Protective requirements should include:

- Only authorized services may write corresponding entry types.
- Cache store identities and access rights restricted by duty.
- Protect channels and stored data per sensitivity level.
- Isolate namespaces across environments, services, and versions.
- Validate entry structure, versions, expirations, and provenance.
- Never trust entries merely because they came from an internal network.
- Never accept complete cache keys or entry contents from clients as authoritative data.
- Never expose debug endpoints letting unauthorized users write/delete/dump all decisions.

Depending on trust boundaries, integrity checks like MACs or signatures may be needed beyond store access controls. This does not replace expiration, version, or revocation checks.

Corrupt or unverifiable entries can be discarded and fall back to valid primary evaluation paths. Never “repair” an incomplete entry by keeping effect ALLOW while dropping unrecognized fields.

Cache misses, response timings, and metrics can also expose which users or resources exist. Public APIs must limit disclosure and omit key lists from error messages.

## 10. Do not overlook response caches, files, and long-lived streams

### 10.1. Permission caches and content caches must coordinate

A dangerous chain:

1. API checks permissions and builds a response containing private data.
2. Reverse proxy caches response by URL.
3. Someone else calls the same URL.
4. Proxy serves cached content without re-running permission checks.

Even with a well-designed decision cache, the system still leaks data.

Specifications must state which endpoints allow response caching, sharing scopes, and where permissions run per delivery. Without safe shared-cache design, sensitive responses need appropriate caching directives and proxy/CDN configs preventing out-of-scope reuse.

Adding one header or putting `Authorization` in `Vary` does not prove the whole flow is safe. Inspect actual configurations, cookies, tenants, key normalization, and revoked permissions.

### 10.2. Never issue capabilities outliving the contract

After an ALLOW cache hit, an API might issue a download URL or task token. If every issuance grants 1 hour of access, an entry with only 2 seconds of validity left can create a 1-hour effect.

Requirements must limit issued artifacts under a separate revocation-checked contract, or bind them to remaining lifetime of underlying evidence. Never let short-lived decisions mint long-lived uncontrolled capabilities.

Likewise, background tasks must re-check permissions at specified points rather than treating queue-time ALLOW as a perpetual license.

### 10.3. Defining revocation scope for streaming

For WebSockets, long file downloads, or event streams, state clearly:

- Whether checks run only at connection open or periodically.
- Whether revocation stops sending new data.
- Maximum window from revocation to next check or disconnect.
- How individual channels, resources, or messages are authorized.
- What happens when dependencies fail freshness checks.

Systems cannot claw back data already transmitted and saved on user devices. Revocation commitments should focus on continued access or receiving new data, with clear start marks and measurement bounds.

## 11. Illustrating a cached execution flow

The pseudocode below suits a read API permitted to cache under policy. It illustrates required conditions rather than providing a complete distributed consistency implementation.

```text
function authorizeAndRead(request):
    identity = authenticateAndValidateSession(request)
    if identity is absent:
        return authenticationRequired()

    context = buildTrustedAuthorizationContext(identity, request)
    metadata = loadResourceMetadataWithinTrustedScope(context, request)
    if metadata is absent:
        return responseWithoutUnnecessaryExistenceDisclosure()

    requirements = loadActionRequirements(context.action)
    currentBounds = resolveRequiredVersionsAndFreshness(
        identity, metadata, requirements
    )
    if currentBounds cannot be established:
        return controlledServiceFailure()

    cacheKey = canonicalKey(
        identity,
        context,
        metadata.typedResourceId,
        currentBounds
    )

    entry = tryReadCache(cacheKey)
    if not isReusable(entry, context, currentBounds, serverNow()):
        result = evaluateWithSufficientlyFreshInputs(
            identity, context, metadata, currentBounds
        )

        if result is INDETERMINATE:
            return controlledServiceFailure()

        entry = deriveBoundedEntry(result, requirements)
        # Must prevent stale-generation results overwriting post-invalidation.
        publishOnlyUnderValidGeneration(cacheKey, entry, currentBounds)

        if not isReusable(entry, context, currentBounds, serverNow()):
            return retryOrFailWithinBudget()

    if entry.effect != ALLOW:
        return policyResponse(entry)

    if not canEnforceAll(entry.obligations):
        return controlledServiceFailure()

    enforcePerUseObligations(entry, identity, metadata)
    return readDataConsistentWithAuthorization(metadata, entry)
```

Version, freshness, and generation functions need real contracts. A local-cache CAS alone does not stop stale results when the source already revoked permissions before events arrived. Without instant checks, that propagation delay must fit inside accepted budgets.

Permissions must remain valid at data execution points. If metadata or sensitive conditions change after checking, verify versions or re-evaluate per design. Never use pseudocode to argue that checking then reading at arbitrary gaps is always safe.

## 12. Sample verifiable requirements set

This set targets a hypothetical document platform. TTLs and measurement thresholds are examples needing adjustment to real risks, architecture, and load.

| ID | Requirement | Verification criteria |
|---|---|---|
| AC-01 | Decisions may be reused only for identical subject, tenant, action, resource type/ID, and permission-affecting context | Identical user/resource with different tenant, action, or represented user cannot share entries |
| AC-02 | All decision inputs require trusted sources; client versions or stale tokens do not self-assert current state | Altering self-declared roles, tenant, `auth_time`, or revision grants no permissions |
| AC-03 | ALLOW for sample read APIs is reusable up to 25 seconds from evaluation and never beyond underlying condition bounds | With only 10 seconds MFA freshness left, entry cannot be used past 10 seconds |
| AC-04 | At time equal to `usableUntil`, entries are unusable; copying between L2/L1 never extends expiration | Continuous hits, cross-tier copies, or restarts never make decisions younger |
| AC-05 | Revoked relationships must stop generating permissions within at most 60 seconds from successful commit at authoritative source | Measure entire chain: stale source, caches, replicas, workers, files, and enforcement points |
| AC-06 | Invalidation handles duplicate/out-of-order events and recovers from dropped events | Revision 12 then 11 never regresses state; dropped events do not breach revocation deadlines |
| AC-07 | In-flight stale-generation evaluations must not resurrect permissions past contract post-invalidation | Pause evaluator before cache write, revoke, resume write; still stays within commitment |
| AC-08 | Entries failing structure, provenance, integrity, policy version, or obligations never act as ALLOW | Injecting corrupt entries or old policies returns no sensitive data |
| AC-09 | Unreachable caches may fall back to primary evaluation when meeting identical requirements; lacking fresh sources grants nothing | Disable cache with healthy PDP still works validly; failing PDP/source lets nothing pass |
| AC-10 | Never use ALLOW past safety deadline during background refreshes or dependency failures | `stale-while-revalidate` and outage modes never extend `usableUntil` |
| AC-11 | Audit logging, field filtering, and scope checks must run on every cache hit | Two uses of the same ALLOW both log required audits and return only permitted fields |
| AC-12 | Quotas, confirmations, or single-use rights must consume atomically separately, never reused from cache | Two concurrent hitting requests cannot both spend one remaining use |
| AC-13 | DENY for sample APIs is reusable up to 5 seconds; timeouts must not store as durable business DENY | Newly granted rights re-evaluate per contract; outages cause no prolonged policy-external denials |
| AC-14 | Sample admin permission-grant tasks never reuse ALLOW across requests and verify current conditions at write point | Source rights altered before commit are not bypassed via cache |
| AC-15 | Responses, download URLs, task tokens, and streams must not outlive access contracts merely due to cache hits | Contents/download paths stop using stale rights within defined limits |
| AC-16 | Metrics/logs distinguish valid hits, stale entries, invalidations, and errors without logging tokens or out-of-policy sensitive data | Can trace where a stale decision was used without exposing secrets |
| AC-17 | Request coalescing and load limits must not mix subjects/contexts or skip checks when budgets exhaust | Stampedes, lock timeouts, and overload create no out-of-permission ALLOW |

AC-05 measures ceasing use of the revoked permission source. If a user holds another valid granting path, they may still be allowed. To verify “losing all access,” test data must remove remaining paths or apply a policy block.

AC-13 does not promise new permissions appear within 5 seconds solely from DENY TTL. Add provisioning-to-enforcement latency bounds if the product commits to them.

AC-14 also requires addressing attribute caches and concurrency, not merely disabling one decision-cache lookup.

## 13. Tracing risks to architecture and tests

| Risk | Key requirements | Enforcement components | Representative test |
|---|---|---|---|
| Using wrong user/tenant permissions | AC-01, AC-02 | Context builder, key canonicalization, PEP | Swap tenant/action/subject on same resource ID |
| Stale permissions survive too long | AC-03, AC-04, AC-05 | Attribute sources, L1/L2, TTLs | Revoke right after warming cache, read near boundaries |
| Revocation events fail to arrive | AC-05, AC-06 | Outbox, consumers, version recovery | Disconnections, dropped/duplicate/out-of-order events |
| Stale evaluation writes post-invalidation | AC-07 | Evaluator, publication, generation fencing | Control read–revoke–cache-write ordering |
| Forged or poisoned entries | AC-08 | Cache store, entry verification | Inject fake ALLOW, bad schema, or old policy |
| Outages become bypass paths | AC-09, AC-10 | Fallbacks, circuit/load controls | Disable cache/PDP/source and test expired entries |
| Skipping obligations on hits | AC-11, AC-12 | PEP, auditing, quota controls | Repeated cache hits and concurrent requests |
| Outage from stale DENY | AC-13 | Negative caching, provisioning | Grant after DENY and measure recovery time |
| Sensitive actions use stale rights | AC-14 | Admin services, commit points | Concurrent permission changes alongside writes |
| Content/files bypass permission caches | AC-15 | Proxies/CDNs, files, workers, streams | Permissions lost while URLs/connections persist |
| Cannot investigate staleness | AC-16 | Logging, metrics, version traces | Trace one decision across sources and tiers |
| Overload breaks boundaries | AC-17 | Request coalescing, evaluation limits | Multiple users hit same resource on cold cache |

The matrix shows cache optimization spans many components beyond the cache store. A requirement without an enforcement point or an unmeasured tier is a gap to resolve before acceptance.

## 14. Purposeful test plan

### 14.1. Preparing data and time control

A useful dataset includes:

- Two tenants with colliding local resource IDs.
- Two users holding the same role yet different object permissions.
- One person with multiple permission-granting paths.
- One service acting on behalf of two different users.
- Policies featuring read, edit, export, and recent MFA conditions.
- L1, L2, and an attribute source capable of simulated delay.
- One queued task, one download file, and one open stream.
- Ability to deliberately pause evaluators, consumers, and dependencies.

Time tests should use controllable clocks whenever possible. Randomly waiting a few seconds and retrying fails to prove boundary behavior or race handling.

### 14.2. Scenarios to cover

| Scenario | How to test | Expected outcome |
|---|---|---|
| Valid hit | Repeat identical request within limit, unchanged conditions | Can use cache while still fulfilling obligations |
| Different action | Cache read then call edit/export | Never misuses ALLOW |
| Different tenant/subject | Keep resource ID, swap user or tenant | Zero cross-scope data leakage |
| Different delegation | Service calls on behalf of A then B | A's permissions do not transfer to B |
| Near auth expiry | MFA has 10s left, global TTL is 25s | Entry usable only within MFA bound |
| Exact expiration | Call just before, at, and after `usableUntil` | At exact limit, entry is not reused |
| Cache copy | Populate L1 from L2 right before expiration | Original deadline is not extended |
| Sliding expiration | Continuous hits post-revocation | Does not keep ALLOW alive indefinitely |
| Stale source | Clear decision cache while keeping stale membership | Stays within specified staleness budget |
| Multi-path revocation | Remove one relation then all permission sources | Distinguishes still-valid vs. fully revoked rights |
| Dropped invalidation | Block event delivery to one node | Node still stops using old rights before limit |
| Out-of-order | Send newer revision then older revision | Does not regress state/version |
| Late write | Pause stale evaluator, revoke, process invalidation, resume write | Does not resurrect permissions outside contract |
| Spoofed version | Client sends arbitrary old/new revisions | Does not lower required marks or grant permissions |
| Cache error | Induce cache store timeout | Falls back only to safe primary path |
| Source error | Let entry expire then disable source | Never reuses expired ALLOW |
| Obligations | Two cache hits for action with audit/filter | Both properly logged/filtered |
| Single-use permission | Two concurrent requests hit ALLOW | Only one consumption permitted |
| Stampede | Many requests expire together | No mixed contexts and no skipped checks under overload |
| Response cache | A opens URL then B opens same URL | B receives no private content belonging to A |
| Long-lived artifacts | Issue URL as ALLOW nears expiry | URL does not break revocation commitments |
| Streams/tasks | Revoke while open or queued | Stops delivering new data per defined mark |
| Restarts/clocks | Controlled restarts or clock adjustments | Never extends decisions outside policy |

### 14.3. Acceptance evidence

Reconcile:

- Timestamp when source accepted change.
- Before/after versions or revisions.
- Evaluation timestamp and data sources used.
- Initial `usableUntil` and post-copy `usableUntil`.
- Cache tiers, hits/misses, and entry eviction reasons.
- Decisions at PEP and actual data side effects.
- Last point in time still using stale permissions.
- Audits and states of related tokens/files/tasks.

Never rely solely on high hit rates or a few `403` responses. Prove zero unauthorized contents, messages, files, or write effects occurred past limits.

## 15. Operational observability and change management

### 15.1. Events to distinguish

```text
authz.cache.valid_hit
authz.cache.miss
authz.cache.expired
authz.cache.version_mismatch
authz.cache.integrity_failure
authz.cache.invalidation_received
authz.cache.invalidation_lag
authz.cache.old_generation_rejected
authz.cache.fallback_evaluation
authz.evaluation.indeterminate
```

High-volume events can be sampled per policy, yet mandatory audits for sensitive actions must never disappear because of cache-log sampling.

Useful fields include correlation ID, cache tier, action, policy version, revision, entry age, deadline, and reason code. Do not log raw tokens, entire sensitive attribute sets, or document payloads. Metric labels should omit per-user/per-resource IDs if doing so leaks data or creates unbounded cardinality.

### 15.2. Metrics requiring definitions

| Metric | Sample definition | Interpretation |
|---|---|---|
| Valid hit ratio | Reuses meeting all conditions / total cache-eligible requests | Differs from finding a key in the store |
| Decision age at use | Usage timestamp minus `evaluatedAt`, per time rules | Does not replace source data age |
| Invalidation lag | From source commit to consumer application | Track per critical tier/region |
| Actual revocation latency | From source commit to all in-scope PEPs ceasing stale source use | Measures security result, not just event pipeline |
| Stale results blocked | Publication/use rejections due to old generation | Detects races and evaluator lag |
| Fallback rate | Requests taking primary path due to cache failure / eligible total | Monitors load and resilience |
| Indeterminate rate | INDETERMINATE / total evaluations | Distinguishes from valid DENY |
| Safety deadline breaches | Reuses past `usableUntil` | Sample policy target is 0 |

For example, a performance requirement might be p95 PEP check under 40 ms at 300 requests/second in a described environment, dataset size, and hit rate. Also measure cold caches and slow dependencies to understand fallback paths.

Low hit rates can signal poor optimization, yet excessively high hit rates do not prove safety: overly broad keys or wrongly extended entries can also paint pretty numbers.

### 15.3. Changing TTLs, keys, or policies is a security change

When changing TTLs, recalculate revocation budgets. When changing keys, verify old entries are not reused under new meanings. When changing policies or entry schemas, require versioning and plans to purge incompatible data.

Software rollbacks must not resurrect caches or revoked permissions. Rollback operations must uphold current permission-state constraints rather than merely reverting to runnable binaries.

## 16. Specifications needing clarification

| Insufficient phrasing | Gap | More concrete phrasing |
|---|---|---|
| “Cache permissions 1 minute” | Unclear stale sources, tiers, and start point | Name cached object, `evaluatedAt`, deadline, source freshness, and revocation budget |
| “Key by user and role” | Omits resource, action, tenant, and context | List decision-affecting inputs and canonicalization |
| “Events revoke immediately” | Events can drop, lag, or be overwritten by stale evaluators | State lag, recovery, fencing, and fallback TTLs |
| “Cache hit skips checks” | Skips sessions, obligations, and dynamic deadlines | State reuse conditions and checks still required every time |
| “On PDP error use latest result” | No final staleness bound | Use only within accepted `usableUntil` |
| “Clearing cache is enough” | Attribute sources, responses, and URLs can stay stale | Follow entire decision and data-delivery chain |
| “Version in JWT is current version” | Tokens reflect issuance time only | Cross-check sufficiently fresh source or bound staleness clearly |
| “95% hit rate means secure” | Performance metric only | Verify keys, revocation, obligations, and actual side effects |

## 17. Applied exercise

A service stores ALLOW in Redis for 5 minutes and copies it into local cache for another 5 minutes upon each read. The evaluator fetches membership from a separate cache with a 10-minute TTL. When a user leaves a group, the system sends a key-delete event by user ID. The file download API issues URLs valid for 1 hour. The product requires permissions revoked within 60 seconds.

Create an improved specification:

1. List every place capable of holding or regenerating stale permissions.
2. Define decision keys and required trusted inputs.
3. Allocate staleness budgets from source to enforcement point.
4. Specify `usableUntil` and cross-tier copying rules.
5. Design requirements preventing stale outcomes writing back post-invalidation.
6. State behavior when caches fail, membership fails, and events drop.
7. Bind download URLs, workers, and streams to identical revocation commitments.
8. Write boundary, race, cross-tenant, and cache-hit obligation test cases.
9. Build a matrix of risks, requirement IDs, enforcement sites, and acceptance evidence.

A satisfactory solution proves the 60-second limit across all access paths. Lowering Redis TTL to 60 seconds alone fails when membership, local caches, or download URLs still retain access longer.
