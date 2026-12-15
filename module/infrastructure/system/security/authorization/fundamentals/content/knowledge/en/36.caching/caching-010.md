# Testing Stale Permissions in Cached Authorization Systems

## Learning Objectives

After this lesson, learners can:

1. Explain what **stale permission** is and why caching can cause a system to keep granting access after permissions have been revoked.
2. Distinguish permission caches, decision result caches, permission snapshots in tokens, and data caches to pinpoint where bugs originate.
3. Build permission test scenarios by **subject, action, resource, context**, applied to RBAC, ABAC, object-level ACLs, and tenant boundaries.
4. Test permission revocation, role changes, tenant switches, attribute changes, policy versions, multi-instance cache synchronization, and infrastructure failures.
5. Measure effective time of permission changes, record evidence, and design automated tests capable of catching a **stale ALLOW** decision.

## 1. What is stale permission?

In module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, an authorization system must evaluate a request based on current **subject**, **action**, **resource**, and **context**. Authentication answers "who is sending this request?", whereas authorization answers "is that subject permitted to perform this action on this object, in this context?". A valid login does not guarantee a permission remains active.

**Stale permission** occurs when a component keeps using permission information that is **outdated** relative to the authoritative source. The most dangerous scenario: permission was revoked, yet the server still grants access because it cached an `ALLOW` result or stale role/ACL information. The opposite scenario is a newly authorized user continuing to get `DENY`: primarily harming user experience and operations.

Example: employee `u42` previously held the `finance` role in tenant A and was allowed `invoice.export`. At 10:00, an administrator removes the role. The decision cache expires at 10:05. If an invoice export request at 10:01 still succeeds by reusing `ALLOW`, the system suffers from **stale allow**.

| Phenomenon | Authoritative source state | Observed result | Impact |
|---|---|---|---|
| Stale allow | Permission revoked / conditions no longer satisfied | `ALLOW` | May expose, modify, or export data unauthorizedly |
| Stale deny | New permission granted / conditions satisfied | `DENY` | Authorized users cannot perform work |
| Stale scope | Role still valid yet tenant/object changed | `ALLOW` with old scope | May allow cross-tenant or unauthorized object access |
| Stale policy | Newer policy is stricter yet instance uses old policy | `ALLOW` | Violates currently active rules |

A result can only be called stale when **the exact effective milestone**, expected policy state, and enforcement location are known. Observing `ALLOW` immediately after a revoke request was sent is inconclusive if the system explicitly publishes an allowed synchronization window.

## 2. Where can permissions be cached?

```mermaid
flowchart LR
  A["Client / token"] --> B["API / PEP"]
  B --> C["Decision cache"]
  C --> D["PDP: evaluate policy"]
  D --> E["Role / ACL / ABAC cache"]
  E --> F["Authoritative permission source"]
  G["Admin modifies grant/policy"] --> F
  G --> H["Invalidation event"]
  H --> C
  H --> E
```

- **Tokens carrying permission/role claims:** signed JWTs may retain valid signatures while carrying roles from issuance time. Never assume a short `exp` implies immediate revocation.
- **Role, membership, ACL, and ABAC attribute caches:** may reside in API process memory, PDP, Redis, or IAM libraries; roles or owners changed yet copies haven't updated.
- **`ALLOW/DENY` decision caches:** if keys use only `actor_id` and `action`, resource A's result can be misused for resource B or another tenant.
- **Policy caches:** an instance stays on an old version, especially during rolling deployments or when invalidation events are lost.
- **Data / HTTP / CDN caches:** even when the API returns `DENY`, prior data may be served from a content cache ignoring identity/tenant. Final responses must be tested.
- **Background jobs, workers, and long-lived connections:** a job may check permissions at enqueue time and execute later, or an open connection keeps performing actions under revoked permissions.

Not every cache is wrong. The goal of testing is verifying that caching **does not violate the defined permission effectiveness contract**, including activation timing, sync mechanisms, and approved exceptions.

## 3. Defining the effectiveness contract before writing tests

Testing becomes ambiguous without knowing **as of when** permissions must take effect. Specifications should distinguish:

- `t_request`: when the administrator submits the revoke command.
- `t_commit`: when the permission authority confirms the change persisted successfully.
- `t_effective`: the point at which the contract guarantees the change takes effect for authorization.
- `t_last_allow`: the last observed grant after the change.

Suppose the system commits to **immediate revocation after the revoke API responds successfully**. Then every new decision at server enforcement points starting **after the revocation response** must deny the removed permission; tests must never accept a stale window merely because cache TTL hasn't expired.

If the system has a **synchronization lag bound** `W`, explicitly state `t_effective = t_commit + W` (or whichever anchor the contract specifies) and test that:

1. Before this mark, old results may be observed if the spec permits.
2. From this mark onward, there is **no more** `ALLOW` under the revoked permission.
3. Lost messages, Redis errors, restarts, or switching instances do not let the system grant permissions indefinitely.

For instance, if `W = 2 seconds`, testing a single request at second 3 is insufficient for flaky issues. Send controlled requests across **all replicas** past the boundary and verify every outcome; also measure actual latency for monitoring.

**Risk tiering:** admin privileges, permission changes, bulk data exports, secret access, or cross-tenant data usually require sufficiently fresh permission checks (e.g., online lookup, permission versioning, token/session revocation). Low-sensitivity permissions may tolerate bounded lag when codified in a contract. TTL is just one engineering choice; it does not by itself define security requirements.

### Prerequisites for testing

- Use **separate users/tenants/resources** per case; set up roles, grants, ACLs, attributes, and policies in the authoritative store.
- Have a way to **warm the cache** with an initial request, and a way to prove the cache was hit (`cache_hit` metrics, traces, or test debug counters).
- Have a way to confirm **permission edits committed**; read state directly from source or receive defined ACKs. Never infer from UI showing "success."
- Test at the **server/PEP** through real APIs and verify data is not returned; never test merely by checking UI buttons.
- Separate time/sync simulations in unit and integration tests from end-to-end tests on real deployed environments.
- Keep tests independent, closing all sessions/jobs and cleaning up test fixtures after runs.

## 4. Stale permission testing matrix

Each row requires creating initial state, calling the API to put permissions or decisions **into cache**, mutating the authoritative source, then calling **the same execution path and alternate execution paths** again.

| Scenario | Before change (warm cache) | State change | Expectation after effective mark |
|---|---|---|---|
| Revoke direct grant | `u1` reads `doc-1` → ALLOW | Revoke `doc.read` | `doc.read` → DENY |
| Remove RBAC role | `u1` with role `editor` updates `doc-1` → ALLOW | Remove `editor` role | `doc.update` → DENY |
| Change group membership | Member of `team-finance` → ALLOW | Remove `u1` from group | Inherited permissions → DENY |
| Change object ACL | `u1` shared on `doc-1` → ALLOW | Unshare or change owner | `doc-1` → DENY, other docs per own permissions |
| ABAC context change | `department=finance` → ALLOW | Move to `department=sales` | DENY on finance-only operations |
| Tenant switch | `u1` accesses tenant A | Remove membership from A | Cannot use stale ALLOW to read tenant A resources |
| Policy update | Policy v1 allows export | v2 no longer allows that role | New evaluation under v2 → DENY |
| Temporary grant expiration | Grant within `valid_until` → ALLOW | Clock passes `valid_until` | DENY even without invalidation event |
| Session/token revocation | Valid token and request → ALLOW | Session invalidated per contract | Old token cannot keep performing forbidden actions |
| Service account permission revocation | Worker allowed to run export | Revoke before job runs | Job re-checks at right point and exports no unauthorized data |
| Cached `DENY` after grant | `u2` unauthorized → DENY | Grant valid permission | ALLOW no later than update contract |

In every tenant test, add a **control case**: the user can still read valid resources in their own tenant, while another tenant's resources are blocked. If both return `DENY`, the system may have just been "fixed" by blocking everything rather than enforcing the right policy.

## 5. Test-writing techniques to catch stale allow

### 5.1. Minimal scenario: warm → revoke → assert DENY

The example below is **illustrative Vitest/TypeScript code**. `fixture` and `request` are adapters wired to your project's API, IAM, and database; they are not built-in standard library APIs.

```ts
import { describe, it, expect } from "vitest";

describe("authorization cache after revoke", () => {
  it("denies revoked export permission", async () => {
    const tenant = await fixture.createTenant();
    const user = await fixture.createUser({ tenantId: tenant.id });
    const invoice = await fixture.createInvoice({ tenantId: tenant.id });

    const grant = await fixture.grant({
      userId: user.id,
      action: "invoice.export",
      resourceId: invoice.id,
    });

    // Populate ALLOW through the exact API route under test.
    const first = await request.exportInvoice(user, invoice.id);
    expect(first.status).toBe(200);
    await fixture.assertAuthorizationCacheWasHitOrWarmed(user, invoice);

    // Proceed only after revocation has committed.
    await fixture.revoke(grant.id);
    await fixture.waitForRevocationCommit(grant.id);

    // This example assumes the revocation contract takes effect right after commit.
    const after = await request.exportInvoice(user, invoice.id);
    expect([403, 404]).toContain(after.status);
    expect(after.body).not.toContain(invoice.secretData);
    expect(await fixture.exportArtifactExists(after.requestId)).toBe(false);
  });
});
```

Bug this test catches: endpoint returns `200` or creates an export file because it reused the pre-revoke `ALLOW`. `404` is valid only if the API intentionally hides resource existence; `401` is for missing valid authentication, not for denying an authenticated user.

In environments with slow synchronization, replace "assert immediately" with **waiting up to the contract boundary using a controlled clock or event barrier**, then retrying across instances; never loosen expectations to "ALLOW is okay too" indefinitely.

### 5.2. Testing time without arbitrary sleeps

Unit tests should inject a **clock** into caches and policy evaluators. If TTL is 60 seconds, pin `now`, warm the cache, revoke permission in the mock store, advance the clock to boundaries `59.999s`, `60s`, `60.001s`, and verify outcomes per contract. Remember:

- If only TTL exists without invalidation, `ALLOW` before TTL expiration may persist; that is a bug if the contract requires immediate revocation.
- Caching time-bounded permissions must account for the grant's `valid_until`; a grant expiring at second 10 must never be cached `ALLOW` until second 60.
- Use controlled clocks for unit/integration tests, while still running tests on real services to catch clock skew, event propagation, and distributed caches.

Pseudocode checking boundaries of a temporary grant:

```text
Given: grant valid during [10:00:00, 10:00:30)
When:  10:00:10 -> authorize -> ALLOW and warm cache
Then:  10:00:29 -> ALLOW
Then:  10:00:30 -> DENY (do not use ALLOW with remaining TTL)
Then:  10:00:31 -> DENY
```

With a **half-open** window `[valid_from, valid_until)`, at exactly `valid_until` the grant has expired. This definition must be consistent across code, policies, and tests.

### 5.3. Testing cache keys and scope

For object- and tenant-dependent decisions, sequentially test requests sharing **user/action but differing in resource/tenant/context**:

```text
u1 + invoice.read + inv-A + tenant-A + owner=true  => ALLOW
u1 + invoice.read + inv-B + tenant-B + owner=false => DENY
u1 + invoice.export + inv-A + tenant-A             => DENY
```

If the system uses `cacheKey = userId + action`, the second request can wrongly reuse the first request's `ALLOW`. Tests do not need to know internal key concatenation: simply warm one decision, then test a **differing resource/attribute pair** and assert the result. Beyond user/action, proper keys or validation must distinguish decision factors like resource, tenant, ACL status/version, policy version, scope, and context attributes; raw fields need not all go in the key if versioning and trusted-source verification are in place.

Also test reversing the order of requests (`DENY` first, `ALLOW` second) to catch both **stale deny** and key errors.

## 6. Testing invalidation, versioning, and race conditions

### 6.1. Multi-replica and distributed caches

A system with API instances A and B typically has independent local caches:

1. Send `ALLOW` requests through both A and B so both hold old values.
2. Revoke the grant and confirm the change committed.
3. Trigger or observe invalidation messages, if the system uses them.
4. Past the effective mark, force requests through **A, B, and a newly restarted instance**; all must `DENY`.
5. Repeat when an instance is disconnected from the message broker, receives messages late, or receives them out of order.

Deleting a key in Redis does not mean caches inside API processes were deleted. Observe final decisions at each replica; hit/miss metrics only supplement the evidence.

### 6.2. Race between reading decision and writing cache

Often-missed scenario:

```mermaid
sequenceDiagram
  participant A as API A
  participant P as PDP
  participant S as Permission store
  participant C as Cache
  A->>P: authorize (read permission v7)
  P->>S: read grant v7
  Note over P,S: PDP pauses before writing cache
  S-->>C: revoke v8, invalidate
  P->>C: set ALLOW(v7) after invalidate
  A->>C: authorize new request
  C-->>A: stale ALLOW (bug)
```

This is an **invalidation arrives before cache write** bug: even though a revoke event was emitted, an old result gets written back afterward. Tests must actively pause at "read v7", commit revoke v8, allow write v7, and send a new request. Fixes include comparing grant/policy versions before writing and before using cache, using epochs/monotonic versions, or ensuring invalidation and cache writes are properly ordered. Simply deleting a key once is rarely enough for this race.

### 6.3. Lost, duplicate, reordered messages and restarts

Script scenarios:

- Invalidation event lost or delayed: does the system still guarantee bound `W` via short TTL, version checks, or resync paths?
- Duplicate event delivered twice: is handling **idempotent** without resurrecting old permissions?
- Event version `v9` arrives before `v8`: does the cache avoid applying the stale event over newer state?
- Instance restart or Redis snapshot restore: is old `ALLOW` data reused before verifying versions?
- Permission store, cache, or broker fails: for sensitive actions, does the system **safely deny** per policy rather than blindly trusting stale ALLOW?

For sensitive operations, `stale-while-revalidate` (suitable for content caches) is typically **not inherently suitable** for `ALLOW` decision caches: allowing immediately from old values during background checks can cause irrevocable data leaks.

## 7. Tokens, sessions, and asynchronous jobs

### Tokens carrying stale permissions

Test using the exact **access token issued before revocation**, not only a fresh token:

1. Log in to obtain token T with claim `role=finance`, verify export request succeeds.
2. Remove role in permission store and wait for effective mark.
3. Re-send token T to the export API; expect `DENY` per contract.
4. Log in/refresh token T2 and check updated claims/decisions.

An unexpired token `exp` **does not necessarily remain authorized** if the system mandates earlier revocation effect. Online permission lookups, comparing `authz_version`, session revocation, introspection, or short-lived tokens paired with committed lag bounds may be required. Rotating tokens on the client does not fix an API that still accepts T.

### Long-running jobs and background work

Example: an API lets a user schedule an export, yet actual exporting runs 10 minutes later in a worker. Authorizing only at enqueue time risks permissions being revoked before the worker reads data. Designs must specify **when permissions are checked** for long-running actions; tests include revoking after enqueue before worker runs, and revoking mid-batch for sensitive batches if policy requires re-checks.

Canceling every running task is not required in all systems; verify against the exact security contract for the operation type, data sensitivity, and initiator or executing service permissions.

## 8. Organizing test suites by layer

| Layer | Purpose | Appropriate techniques |
|---|---|---|
| Unit | Catch TTL, key, expired grant, version comparison bugs | Fake clock, fake repository, table-driven tests |
| Integration | Evaluate cache + policy engine + storage + invalidation | Test Redis/broker instances, sync barriers, fault injection |
| API/E2E | Confirm PEP enforces decisions and returns no data | Real APIs, old tokens, multiple replicas, DB side-effect assertions |
| Chaos/resilience | Reproduce network errors, lost events, restarts, rollbacks | Drop events, pause consumers, reorder events, restart caches |
| Regression | Prevent bugs returning when editing roles/policies/caching | CI suite covering revoke/tenant/ABAC scenarios |

Use **barriers** or event-control hooks to create reproducible races. Fixed `sleep(1000)` is both slow and flaky in CI; if polling is needed in E2E, polling must have a timeout, effective deadline, and record every decision. Never flush the entire cache before every post-revoke assertion: doing so can accidentally mask invalidation bugs you need to test.

For operations with side effects (export, update, delete, granting permissions), assert **both HTTP status and real side effects**: no file created, no record modified, no job launched. An API returning 403 after already executing the side effect is still broken.

## 9. Observability, evidence, and pass criteria

Each test case should record:

- `test_case_id`, scenario, anonymized or test IDs for user/role, action, resource, tenant, and policy version.
- Commit timestamp, contract effective mark, request IDs, and handling instances.
- Expected vs actual decision (`ALLOW/DENY`), HTTP status, observed side effects.
- Cache hit/miss, grant/policy versions, invalidation events, or desync signs (if measurable).
- Results of each attempt past the effective mark, change propagation latency, and remediation status.

Example report table:

| Case | Effective mark | Observed after mark | Result |
|---|---|---|---|
| SP-01 Revoke direct grant | 10:00:00.000 | Both API A and B return `DENY`; no export artifact | PASS |
| SP-02 Remove role | 10:01:00.000 | API B still returns `ALLOW` at 10:01:00.180 | **FAIL: stale allow** |
| SP-03 Update ABAC | 10:02:02.000 | `DENY` under new context; `ALLOW` for control case | PASS |
| SP-04 Lost invalidation | 10:03:02.000 | Missing log from one replica; response unverified | **INCONCLUSIVE** |

If evidence is missing, mark `INCONCLUSIVE` and investigate log coverage; **never mark PASS merely from not observing ALLOW**. Never write real tokens, passwords, invoice contents, or personal data into test reports. Protect traces and audit logs with access controls.

Useful operational metrics include `revocation_effective_lag` (percentiles and max), counts of `ALLOW` past mandatory denial time, instances behind on versions, failed invalidation event rates, and ratio of endpoints/jobs with revoke tests. When a stale allow occurs on sensitive data, treat it as a security incident signal to contain and assess impact, not merely a cache performance bug.

## 10. Capstone practice: detecting cross-tenant data export flaw

A SaaS system has tenants `alpha` and `beta`. Initially, support agent `agent-7` is granted temporary permission to export a `beta` report until 11:00, while also holding standard role permission to read `alpha` data. The PDP caches `ALLOW` for 5 minutes; each API instance also caches decisions locally. At 10:59, both instances A and B are warmed with valid requests.

At 11:00 the support grant expires; no manual revoke occurs, so **no invalidation event may be emitted**. The test team observes A denying export at 11:00:01 while B still permits `beta` export at 11:02.

**Practice questions:**

1. Which condition caused this stale allow? Why can "TTL hasn't expired" never be accepted as a valid excuse?
2. List at least four things to cross-check to find why A and B behaved differently.
3. State three required test assertions, including one verifying the valid control case.
4. Propose a design fix and a regression test approach.

**Suggested answers:**

- Grant expired at `valid_until=11:00`; B's decision cache failed to cap `ALLOW` lifetime by the expiration timestamp. B must not keep using `ALLOW` even though technical TTL remains.
- Check grant version and timestamps, current policy, TTL calculation/cache key code, clock on each instance, invalidation events, and PDP/PEP traces; verify whether the API response actually generated a file.
- Assertion (1): after 11:00, export `beta` requests through A/B both return `DENY`; (2): no export file or new job is created; (3): `agent-7` can still read `alpha` resources allowed by current role.
- `ALLOW` caches need `expires_at = min(cacheTTL deadline, grant.valid_until, other condition boundaries)`, or direct checks of `valid_until` and versions at decision time; add per-replica tests with a fake clock at `10:59:59`, `11:00:00`, `11:00:01` and end-to-end checks.

**Key takeaways:** An authorization system is secure only when **access decisions are enforced according to still-valid state and context**. Testing stale permissions must proactively warm caches, mutate permissions, create slow-sync scenarios, and prove the server denies on time; "the cache has a TTL" or "the UI hid the button" is never enough to conclude safety.
