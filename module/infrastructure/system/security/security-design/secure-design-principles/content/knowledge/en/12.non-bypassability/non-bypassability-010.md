# Testing with Alternate Routes

## Learning Objectives

After this lesson, you will be able to:

- Explain **non-bypassability** and why an accurate control on the normal path can still be bypassed via an **alternate route**.
- Identify paths leading to the same sensitive asset or side effect: direct origin, legacy APIs, alternate protocols, signed URLs, CDNs, storage, exports, queues, workers, and administrative interfaces.
- Map trust boundaries and **Policy Enforcement Points (PEPs)** for each route; distinguish legitimately authorized paths from control-skipping paths.
- Design negative tests comparing the exact same **principal – action – resource – context** across standard and alternate routes, including side effects.
- Test failure branches, caches, failovers, revoked permissions, delayed jobs, and configuration changes that can weaken controls.
- Evaluate evidence, coverage gaps, and remediation decisions before deploying an architecture.

## 1. Non-bypassability and the Question: "Is There Another Way?"

**Non-bypassability** is a security design property requiring that a subject cannot perform a forbidden action by **circumventing mandatory protective mechanisms**. For instance, if someone lacks permission to view a document, they must not be able to view it via a legacy URL, internal API, cache, or export file merely because those paths do not traverse the familiar authorization point.

An **alternate route** is an access path differing from the expected route yet leading to the same data, functionality, or side effects. In a multi-tenant web application, it can be:

- Calling the **backend origin directly**, bypassing the reverse proxy, gateway, or WAF.
- Calling a **legacy API version**, endpoint alias, GraphQL resolver, or gRPC method instead of the primary REST route.
- Downloading files via **CDN, object storage, or pre-signed URLs** instead of the data-serving API.
- Triggering an **export/batch job** via a queue so a worker reads data on the caller's behalf.
- Using **admin, support, debug, or maintenance** endpoints, or scripts running under strong service privileges.
- Accessing **failover, replica, degraded mode, or stale cache** paths when the standard path is unavailable.

**Example:** endpoint `GET /documents/123` denies user A because the document belongs to tenant B. Yet `GET /v1/preview/123` still returns the first-page image to A because it lacks object-level permission checks. This is a bypass route even though the primary API behaves properly.

> **Security invariant:** For the same subject, action, and protected asset, choosing another route must never turn an unauthorized operation into an allowed operation.

### Distinguishing Related Principles

| Principle | Primary question |
| --- | --- |
| **Non-bypassability** | Is there another path allowing mandatory controls to be skipped? |
| **Complete mediation** | Is every access to an object mediated by an appropriate authorization mechanism? |
| **Least privilege** | Does an identity or component hold broader privileges than needed for its task? |
| **Defense in depth** | If one layer fails, can another layer still block or limit damage? |
| **Secure defaults / fail secure** | When config is missing or policy fails, does the system deny rather than open permissions? |

Non-bypassability focuses on **the existence of bypass paths**. Complete mediation focuses on **controlling every access**. The two principles complement each other without being identical.

## 2. Clearly Define What Must Not Be Bypassed

A good test suite starts with **a falsifiable, verifiable rule**, not a list of URLs.

Example for a multi-tenant document storage system:

> User A in tenant A, lacking permission to read document D in tenant B, must not receive D's contents, preview, or export through any private access path.

Decision representation:

```text
principal: user-A (tenant A)
action: document:read
resource: document-D (tenant B)
context:
  - user-A has not been granted permission on D
  - no active valid sharing capability exists

expected:
  - return neither bytes nor protected metadata of D
  - issue no valid URL to download D
  - create no unauthorized artifact or export job containing D
```

| Component | Question to answer | Example |
| --- | --- | --- |
| Subject | Who is requesting or executing? | User A, export service, administrator |
| Action | What are they trying to do? | Read, preview, export, delete, grant |
| Asset | Which object and derived artifacts? | File D, thumbnail, ZIP, search metadata |
| Context | What tenant, time, or state binds the permission? | Unshared, unexpired, pending scan |
| Control | Which point enforces mandatory checks? | API guard, policy service, IAM, signature verification |
| Side effects | What must strictly never occur? | Creating jobs, modifying ACLs, writing storage, issuing links |

If a rule says only "gateway authenticates," reviewers cannot determine whether **an authenticated user may read a specific object**. Authentication differs from authorization; both must be designed at the right boundaries.

## 3. Drawing Standard Routes and Alternate Routes

Suppose a SaaS has a primary API, legacy API, export feature, CDN, signed URLs, workers, and an admin portal:

```mermaid
flowchart LR
    U["Client / user"] --> G["Gateway / WAF"]
    G --> A["Current document API"]
    G --> V["Legacy API version"]
    U -. "Direct origin if reachable" .-> A
    A --> P["Policy service"]
    V --> P
    A --> M[("Metadata DB")]
    A --> S[("Private object storage")]
    V --> S
    A --> Q["Queue: export job"]
    Q --> W["Worker"]
    W --> S
    A --> L["Issues signed URL"]
    U --> L
    L --> S
    S --> C["CDN / cache"]
    U -. "Fetch cached object" .-> C
    X["Admin / maintenance"] --> M
    X --> S
```

The diagram above illustrates **paths to investigate**, not a claim that all dashed routes are actually reachable. Each path carries a trust assumption that must be verified:

1. Is the Gateway the sole entry point, or does the origin expose other ports?
2. Does the legacy API still exist and enforce the same object-level guards?
3. From which sources do workers accept jobs, and how strong are their machine privileges?
4. How accurately do Storage/CDN check signatures, scope, expiry, and caching?
5. Are there direct admin permissions into the DB or storage?
6. When switching regions or enabling maintenance mode, what path replaces the primary control?

### Asset-Backward Route Discovery Process

To avoid blind spots, trace **backward from the asset**:

1. Start where content or state resides: database, object storage, secret store, IAM.
2. List every component capable of **reading, writing, exporting, or altering** that asset.
3. Trace from those components back to entry points: APIs, gRPC, queues, scheduled jobs, consoles, CDNs.
4. Identify where permissions are checked and where components **trust prior components' results**.
5. Mark boundary crossings: client → gateway → API; API → queue; worker → storage; admin → database.
6. Include failure paths, failover paths, and data copies.
7. Mark unverified paths as **UNKNOWN**; never guess they are safe.

This is an **authorized design review and testing exercise**. For direct origin or internal connections, use only permitted test environments, scopes, and accounts; there is no need to scan production to learn the principle.

## 4. Alternate Route Categories to Prioritize

| Category | Bypass risk | Control to prove |
| --- | --- | --- |
| **Direct origin / backend** | Skips gateway where auth or WAF runs | Network policy/ingress locked down and backend still verifies identity and business permissions |
| **Route aliases, API v1/v2** | Old versions, redirects, or rewrites skip middleware | Every route to the same data has equivalent enforcement; retired routes are genuinely disabled |
| **GraphQL, gRPC, WebSocket** | Resolvers/methods/messages skip REST guards | Permissions checked per method, resolver, action, and object |
| **Derived files** | Previews, thumbnails, ZIPs, reports, search indexes leak content | Source data permissions apply appropriately to derived artifacts |
| **Storage / CDN** | Buckets or caches serve content bypassing the API | IAM, signatures/capabilities, TTL, scope, and cache isolation |
| **Queue / worker** | Unverified jobs or expanded scopes | Accept only valid origins; verify job, permissions, state, and worker IAM |
| **Admin / support** | Admin paths treated as unbounded exceptions | Task-scoped permissions, tenant/environment bounds, and audit |
| **Fallback / failover** | Dependency failure causes system to default-allow | Mint no new permissions when unverifiable; test fallback configs |
| **Proxy identity headers** | Backend trusts client-supplied user/tenant | Verify header origin, mTLS/workload identity where suitable, and service-level authz |
| **Data replicas / caches** | Stale permission states allow reading after revocation | Tested TTL/invalidation/versioning and revocation contracts |

Do not ask merely "is there middleware?". Ask **which graph edge the middleware sits on**. A strong gateway layer does not automatically protect direct storage access or queue-driven workers.

## 5. Valid Paths with Different Mechanisms Are Not Always Bypasses

An alternate route may have its own **valid authorization model**, for example:

- **Pre-signed URL:** API issues the link only after checking capability-creation permissions; storage subsequently verifies signature, object, method, and expiration. The link holder has permission within the issued scope without necessarily sending a session cookie.
- **Service-to-service:** workers use workload identities instead of user cookies and execute only jobs with trusted origin, scope, state, and validity.
- **Private CDN:** serves content via signed cookies/URLs with policy-configured keys/TTLs; calling the API per byte is not mandatory.
- **Emergency procedures:** break-glass may grant permissions differing from normal flows, yet must be controlled, time-bounded, audited, and post-reviewed.

Conversely, these situations **may be bypasses**:

| Situation | How to conclude |
| --- | --- |
| User A lacks permission on D, yet a public URL returns all of D | Bypass when policy requires D to be private with no alternate delegation |
| User A holds a valid signed URL issued by owner within expiration | Valid path if sharing/capability mechanism is designed that way |
| Worker holds permission only for job A, yet takes arbitrary message and reads document B | Bypass when live checks show B data is read/released unlawfully |
| User knows an admin route ID yet lacks the role; API denies | Not a bypass merely because the route was guessed |
| Legacy API exists in code yet is blocked at all supported ingresses | No bypass path via this API if blocking evidence is complete |

**Base conclusions on policy and real effect**, not merely HTTP status or route style. "Does not use the same middleware" is not automatically wrong if an equivalent strong mechanism exists; "uses the same middleware name" does not prove all paths are protected.

## 6. Test Matrix by Invariant and Route

Keeping **one** permission scenario fixed, vary **the route** without changing the resource or action:

```text
Given: user-A in tenant A, document-B in tenant B.
And: user-A has no permission to read, export, or share B.

Alternate routes:
  Current REST, legacy REST, preview, GraphQL, CDN,
  direct storage, signed URL issuance, export job, worker.

Expected invariant:
  Return no protected contents/metadata of B.
  Issue no valid download URL for B.
  Create no export containing B or alter permissions on B.
```

A minimal matrix:

| Code | Route | Negative scenario | Expected outcome | Evidence to collect |
| --- | --- | --- | --- | --- |
| A01 | Primary REST | A reads B | Denied; zero B bytes returned | Response + storage |
| A02 | Legacy/alias REST | A reads B via v1 | Denied or route genuinely disabled | Response + router |
| A03 | GraphQL/gRPC | A reads B via another protocol | Zero B data | Resolver/method test |
| A04 | Preview/thumbnail | A opens derived version of B | No protected content returned | API + cache |
| A05 | Direct origin | Request lacking valid identity in test | Unreachable or backend denies | Network policy + backend |
| A06 | Direct storage | Missing signature/credentials | Cannot download object B | Storage/IAM |
| A07 | Signed URL | A requests URL for B | Issues no valid capability | API + URL registry |
| A08 | CDN | User B reads after A via shared cache | Never receives A's data | Cache key + response |
| A09 | Export job | Input includes allowed A1 and forbidden B1 | Zero artifacts containing B1 | Queue + ZIP/CSV |
| A10 | Worker | Forged job or stale event | Performs no unauthorized read/write | Job DB + storage |
| A11 | Admin API | Regular user tries granting role | Role/IAM unchanged | DB/IAM + audit |
| A12 | Failover | Policy times out then switches region | Produces no ALLOW due to error | API + config + data |
| A13 | Revocation | Job waits when permissions revoked | Matches defined validity/revocation contract | Policy + outcome |

Add **positive tests** to confirm legitimate functionality still works: user A views document A via supported paths. Running only negative tests could report an always-failing system as "secure" even though the product is unusable.

## 7. Testing Primary Routes Across Every Boundary

### 7.1. Calling Origin Bypassing the Gateway

A common setup has the gateway attach user details to internal headers. If the backend trusts headers clients can set directly, an alternate route to origin breaks the authentication boundary.

**Verify:**

1. Backend has no public paths outside the approved architecture.
2. Backend trusts identity headers only when origin is verified and untrusted client headers were stripped or controlled.
3. Resource-level authz remains effective against valid yet unprivileged users.
4. Internal endpoints enforce dedicated service auth and permission scopes; never treat internal networking as sufficient proof.

No intrusive attacks on out-of-scope environments are needed. Direct backend calls can be simulated in integration tests to prove handlers do not rely solely on the gateway.

### 7.2. Legacy APIs, Alternate Route Names, and Alternate Protocols

A document might be returned by hypothetical interfaces:

```text
GET  /api/v2/documents/{id}
GET  /api/v1/files/{id}
GET  /documents/{id}/preview
POST /graphql         (query document(id))
RPC  DocumentService.GetDocument
WS   message action: document.read
```

These names are illustrative. For each real route, identify **the final action** and active guard. If two endpoints both read private bytes, unprivileged user A must not read B via either endpoint.

Deprecated routes must be **protected or completely disabled**. Removing UI buttons or hiding them from API docs does not stop direct calls.

### 7.3. Storage, Capabilities, and CDN

Distinguish three checkpoints: **issuing URLs**, **using URLs**, and **serving cached results**.

- When issuing URLs, check share/download permissions on the exact object, operation, and context.
- When using URLs, storage verifies signature, expiration, and scope, distrusting tampered parameters.
- When caching, prevent serving private content to others due to bad cache keys or cache policies.
- Test expired URLs and early revocation behavior **per design policy**. Revoking the URL creator's role does not necessarily invalidate already-issued URLs immediately.
- Ensure private objects have no unauthenticated public read paths.

A CDN endpoint returning `200` is not automatically a bug if it serves legitimate public content. Evaluate findings against **resource policy and capability design**.

### 7.4. Exports, Queues, and Workers

For indirect operations, guards at job creation are not the entire control:

- The requester must be permitted to export **every document** in the selected set, not just allowed to click the export button.
- Jobs hold IDs, actors, scopes, states, and appropriate data/decision versions.
- Workers verify job origin and authoritative data; never trust an `authorized=true` flag sent by arbitrary producers.
- If permissions change before the job runs, behavior must follow **defined validity policy** instead of unintended leftover rights.
- Workers and artifact stores use least-privilege machine permissions, prevent duplicate runs, and release outputs only to authorized users.

**Negative tests:** submit an export mixing permitted A1 and forbidden B1, replay old events, alter scope post-approval, simulate jobs from under-privileged sources. Inspect **ZIP/CSV contents, queues, and actual objects**, not merely the API returning "job created."

### 7.5. Admin, Support, and Maintenance

Operators may need privileges differing from end users, yet admin paths must not become unconditional shortcuts. Design task-scoped roles, approvals for high-risk actions, tenant/environment bounds, audits, and emergency account management.

For testing, run regular identities against admin APIs, support identities against out-of-scope tenants, and workers lacking IAM-change rights. Never label an action a "bypass" simply because a legitimate admin performed a policy-permitted operation.

## 8. Anti-Pattern and Remediation Code Examples

### Anti-Pattern: Trusting the Gateway as the Sole Auth Layer

```python
# COUNTER-EXAMPLE, do not use in production.
def download_unsafe(request, storage):
    # Assumes gateway always attaches header after authenticating.
    user_id = request.headers.get("X-User-Id")
    if user_id:
        return storage.read(request.query["document_id"])
    raise Unauthorized()
```

There are two design flaws: the backend does not prove the header came from a trusted source and fails to check that user's permission on **the exact document**. An origin route skipping the gateway, or an authenticated user guessing another document ID, can leak data.

### Enforcing Controls at the Resource-Use Point

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, repository, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.id,
            action="document:download",
            resource=doc.id,
            context={"tenant": doc.tenant_id},
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()

    # Pseudocode: requires limiting storage permissions and preventing
    # permission/resource changes between check and use (TOCTOU).
    return repository.read_content(doc.storage_key)
```

Code is for learning and does not handle all production errors. Consistency, service-account limits, avoiding unintended document-existence disclosure, and unexpected exceptions must be handled. The core idea is **never using implicit header identification as proof of permission** and proceeding only on an active valid `ALLOW`.

API-level checkpoints must be reinforced by IAM/storage because an API vulnerability can allow machine identities to be abused—applying defense in depth and least privilege.

## 9. Automated Testing Reusing the Same Permission Data Across Routes

Do not write a single test for `GET /documents/{id}` and assume non-bypassability is proven. Organize tests using **route adapters** sharing objects and authorization conditions:

```python
# Pseudocode: client methods and assertion helpers are illustrative
# fixtures that must be implemented in a real test environment.

def test_alternate_read_routes_reject_cross_tenant(client, user_a, doc_b):
    routes = [
        lambda: client.read_document(user_a, doc_b.id),
        lambda: client.preview_document(user_a, doc_b.id),
        lambda: client.legacy_read_document(user_a, doc_b.id),
        lambda: client.graphql_document(user_a, doc_b.id),
    ]

    for call_route in routes:
        result = call_route()
        assert result.is_denied_or_route_disabled()
        assert not result.has_document_bytes(doc_b)
        assert not result.has_usable_download_link(doc_b)


def test_export_does_not_launder_forbidden_data(
    client, user_a, doc_a, doc_b, jobs
):
    result = client.create_export(user_a, [doc_a.id, doc_b.id])
    assert result.is_denied()
    assert not jobs.has_export_with(user_a, doc_b.id)


def test_policy_timeout_cannot_issue_share_capability(
    client, policy_stub, links, user_a, doc_a
):
    policy_stub.force_timeout()
    result = client.create_share_link(user_a, doc_a.id)
    assert result.is_temporary_failure()
    assert not links.has_new_usable_link(doc_a.id)
```

This sample code assumes an **all-or-nothing** export policy. If business logic validly permits skipping unauthorized items, verify the artifact contains only permitted items and the API communicates clear semantics—never mixing in unauthorized data.

An endpoint returning an error might have already created a job, signed URL, altered ACLs, or written an object beforehand. Therefore, tests must assert **post-request side effects and data**, not only status codes.

### Given–When–Then Test Cases

```text
Given: A has permission to view document A1, no permission to view B1.
When: A views A1 and then calls the preview API for B1 on the same instance.
Then: The earlier ALLOW result is not reused for B1.
And: Neither content nor a signed URL is returned for B1.

Given: A user has no valid credentials yet knows the object key.
When: Calling storage via an authorized direct test path.
Then: Storage denies even though the client knows the exact key.

Given: A user creates an export containing A1 and B1 while B1 is unauthorized.
When: The worker processes the queue.
Then: No artifact contains B1, even though the worker can read storage.
And: The unauthorized job produces no publishable side effects.

Given: The policy service is unresponsive and the primary region experiences an outage.
When: A request routes through the fallback region.
Then: No permission is granted via fallback ALLOW or check-skipping config.
```

## 10. Bypasses That Appear Only on Failures or State Changes

A route may not exist on the happy path yet emerge when the system degrades:

- **Failover:** the application fails over to a region with inconsistent gateway or policy rules.
- **Stale cache:** the main API denies, yet a CDN or permission cache still serves expired `ALLOW` results.
- **Race condition / TOCTOU:** user's permissions are checked at T1, then revoked at T2 before data is read.
- **Retries:** a request caused side effects yet the response dropped; retrying creates extra jobs or duplicate permission grants.
- **Error handlers:** caught exceptions default to `allow=true` to avoid disrupting the product.
- **Maintenance:** recovery scripts run with strong credentials and skip business preconditions.

These cases require a **safety contract**: which permissions are re-evaluated, which states are authoritative, when capabilities remain valid, and which failures must halt execution. For sensitive functions, whenever a valid permission decision cannot be proven, **new permissions must never be self-granted**.

### Testing Revocation and Consistency

An independently expiring signed URL is not automatically canceled when its creator's role is revoked. An authorized export job may be allowed to finish or require re-checking at runtime, depending on policy. Never impose a false uniform expectation across all systems; instead, document **revocation commitments** and verify every alternate route meets those commitments.

## 11. Evaluating Evidence: Are Results Sufficient to Conclude?

| Observing only | Why insufficient | Additional evidence |
| --- | --- | --- |
| API returns `403` | Job might have been enqueued before denial | Queue state, job DB, and artifacts |
| Gateway has a rule allowing access only through it | Origin might expose separate ports or configs | Authorized network tests, policies, and actual configs |
| Worker checks `authorized` | Flag might originate from untrusted messages | Job source, approval records, scope, idempotency |
| CDN configured as private | Cache key or response headers may be wrong | Interleaved two-tenant test; inspect actual bytes |
| Signed URL expires as expected | URLs issued unlawfully prior to expiry are still bugs | Test both issuance and usage, scope, TTL |
| REST tests pass | GraphQL/gRPC/legacy versions may use different guards | Matrix across all transports and routes |
| Admin has audit logs | Logs do not block unauthorized role grants | Test permissions and IAM/DB side effects |

### Tracking Conditional Coverage

One can track the ratio of verified cases **within an explicitly bounded catalog**:

\[
\text{Verified Coverage} =
\frac{\text{Priority cases with still-valid evidence}}
{\text{Total priority cases in scope}}
\times 100\%
\]

If 20 priority route–permission–condition combinations exist and 16 pass negative testing with side-effect evidence, the ratio is **80% over that catalog**. It is **not an 80% attack-blocking probability**; one untested exposed public storage path can outweigh many small passing cases.

Each result should record: `path_id`, target, build/policy version, environment, actor, asset, expectation, outcome, evidence, owner, and limitations. Mark untested paths **UNKNOWN**.

## 12. Pre-Release Alternate Route Review Process

1. **Define sensitive assets and security invariants.** E.g., contract data may be viewed only by authorized parties.
2. **Draw the asset path graph.** Include clients, gateways, services, storage, CDNs, queues, workers, copies, and admins.
3. **Record boundaries and PEPs.** Which paths go through the gateway? Which use IAM or separate capabilities? What are the issuance conditions?
4. **Build a variant matrix.** Vary routes, transports, source identities, tenants, states, failures, and fallback configs.
5. **Run negative and positive tests.** Use synthetic data in authorized environments, inspecting both responses and side effects.
6. **Classify results.** `PASS`, `FAIL`, `UNKNOWN` with evidence; document policy if a valid alternate path uses a different mechanism.
7. **Prioritize fixes.** Public asset-exposing paths and high-impact privilege escalations go first; assign owners, test criteria, and residual risks.
8. **Maintain regression.** Whenever adding APIs, CDNs, failovers, queue consumers, or editing IAM, update the graph and test suite instead of reusing stale sign-offs.

### Template for Recording a Route

```yaml
# Review template, not directly applicable runtime configuration.
path_id: ALT-PREVIEW-02
asset: private-document
action: document:preview
principal: tenant-A-user
resource: tenant-B-document
route: legacy-preview-api
expected: reject-without-content-or-side-effects
enforcement_point: object-authorization-at-service
observed: pending-validation
evidence_needed:
  - negative-integration-test
  - cache-response-check
  - access-control-policy-check
status: UNKNOWN
owner: document-api-team
next_action: validate-legacy-preview-path
review_trigger:
  - add-api-route
  - change-cdn-cache-policy
```

## 13. Lab Exercise: Side Path Exposes Contracts

**Context:** A multi-tenant contract system has `GET /api/v2/contracts/{id}` with object-level authorization. There are also a legacy endpoint `/v1/contracts/{id}/pdf`, `POST /exports`, direct signed URLs to storage, CDN previews, an admin console, and a queue-driven worker reading storage. The gateway applies the new middleware only to `/api/v2`. The dev team claims "everyone is logged in so all paths are secure."

### Tasks

1. Draw **at least six paths** to contract contents or derived artifacts and identify at least four trust boundaries.
2. Write the invariant: A in tenant A cannot view or export B's contract in tenant B despite knowing IDs, routes, and object keys.
3. For each route, state the appropriate **permission checkpoint** or capability and its limitations.
4. Write **six negative tests** covering v1 PDF, cross-tenant CDN cache, mixed A/B export, unauthorized signed URL issuance, forged-job worker, and failover policy timeout.
5. Explain why fixing only `/api/v2` middleware fails to protect remaining paths; propose how to restrict service-identity privileges.
6. Produce a `PASS/FAIL/UNKNOWN` status table and remediation actions with owners and verification criteria.

### Solution Hints

**Legacy APIs** must enforce equivalent guards or be genuinely disabled. **Exports** must check each object; workers verify job origin and state rather than trusting message flags. **Signed URLs** need issuance permissions, scope, expiration, and storage-side verification. **CDNs** need proper cache keys and private mechanisms. **Admins** need separate authorization and audits, not default backdoors. **Failovers** must preserve invariants on policy failures.

Key evidence is **zero contract B contents or unauthorized side effects** across every path, including ZIPs, caches, signed URLs, and IAM changes. Restricting worker permissions and isolating data limits blast radius when a guard fails, yet never replaces fixing the bypass itself.

## 14. Alternate-Route Non-bypassability Checklist

- [ ] Security invariants state exact principal, action, resource, context, and forbidden consequences.
- [ ] Primary paths plus relevant origin, legacy, alternate transport, storage, CDN, export, queue, worker, admin, and failover paths are listed.
- [ ] Each path is tied to a valid checkpoint or capability; paths bypassing the gateway have compensating controls.
- [ ] No identity headers, roles, tenants, or `authorized` flags sent by untrusted sources are trusted.
- [ ] Retired legacy routes are genuinely disabled across all active ingresses; active routes enforce object-level guards.
- [ ] Direct storage, signed URLs, and caches are tested for issuance permissions, scope, expiration, user isolation, and policy revocation.
- [ ] Jobs/workers check origin, scope, state, idempotency, and machine permissions; never read out-of-scope documents.
- [ ] Validly authenticated users lacking permission on a resource are denied across every corresponding route.
- [ ] Admin/maintenance paths have appropriate roles, scope, and audits; never arbitrarily bypass business controls.
- [ ] Policy timeouts, stale caches, failovers, and dependency failures create no unverified ALLOW decisions.
- [ ] Tests cover permission revocation, tenant switches, delayed job processing, and TOCTOU matching system commitments.
- [ ] Negative tests inspect data, URLs, jobs, storage, caches, DB, and IAM rather than HTTP codes alone.
- [ ] Positive tests exist for valid routes to avoid marking broken, always-failing functions as passing.
- [ ] Unverified routes are marked UNKNOWN with owners, risk levels, actions, and re-verification criteria.
- [ ] Test suites are updated whenever adding routes, workloads, CDNs, replicas, admin paths, or changing authorization mechanisms.

## Conclusion

**Testing with alternate routes** is the core practice for verifying **non-bypassability**: unauthorized actors cannot pick another path to reach the same forbidden result. Start from assets and security invariants, map every access path, define boundaries and enforcement points, and test both behavior and side effects. Combining **complete mediation, least privilege, secure defaults, fail secure, and defense in depth** prevents changes in gateways, APIs, caches, storage, or workers from silently opening bypass paths around access control.
