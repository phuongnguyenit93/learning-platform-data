# Testing Direct and Indirect Paths

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the **complete mediation** principle: every access operation to a protected resource must face an effective access control mechanism, not only the common path through the UI.
- Distinguish **direct paths** (APIs, storage, admin endpoints) and **indirect paths** (exports, queues, workers, signed URLs, webhooks, caches, aggregate queries) to the same asset.
- Inventory access paths by **subject – action – resource – context**, identifying each path's policy enforcement point and trust boundary.
- Design negative tests proving bypass paths disclose no data, mutate no state, and create no privileged tasks when the caller lacks permission.
- Analyze revoked permissions, stale caches, asynchronous operations, timeouts, and cases where permissions are checked before state changes prior to use (*TOCTOU*).
- Record coverage, evidence, gaps, and architectural decisions before shipping features to production.

## 1. Why Must Both Direct and Indirect Paths Be Tested?

**Complete mediation** is a security design principle requiring **every access to a protected object** to be mediated by an appropriate access control mechanism. One must never assume that a prior valid access, knowledge of a resource ID, calls from internal services, or a UI check automatically makes a new access valid.

In a document system, users can retrieve contents in multiple ways: clicking a download button in the UI, calling the REST API directly, using GraphQL, requesting a ZIP archive, receiving a signed URL to object storage, fetching a preview from a CDN, or indirectly triggering a document export worker. **If one path lacks appropriate control, strong controls on remaining paths fail to protect the asset.**

Example: `GET /documents/{id}` checks tenant permissions, yet `GET /documents/{id}/preview` checks only whether the user is logged in. A tenant A user guesses document B's ID and views B's preview. This is a complete mediation failure even though the main download API stays secure.

### Checking Every Access Does Not Mean Calling a Policy Service on Every Byte

The principle requires **valid permission proof at the point of permitted use**, not necessarily forcing every packet or every byte to call a remote authorization service. Systems may use cryptographically protected tokens/capabilities, scoped and time-bounded decision caches, sessions, or storage-side checks, **if** those mechanisms bind the exact subject or capability holder, action, resource, lifetime, and revocation conditions per policy.

What is disallowed is *dropping checks* on a new path without an equivalent replacement mechanism. Nor should trust pass implicitly from client to API, from API to queue, or from worker to storage.

### Distinguishing Four Easily Confused Questions

| Question | Content | Cannot substitute for |
| --- | --- | --- |
| **Authentication** | Who is calling? Is the token/credential valid? | Permission on the exact document or action |
| **Authorization** | Can this subject perform this action on this resource in this context? | Decisions for another person or another resource |
| **Mediation** | Do all paths to the asset enforce the appropriate permission mechanism? | Middleware sitting solely on ordinary API paths |
| **Least privilege** | Are actual service/worker privileges restricted? | API business guards or job origin checks |

A strong design typically combines all four: identities are authenticated, permissions are decided for exact objects, every usage path faces guards, and machine identities hold no more privilege than their functions require.

## 2. Identifying Direct Paths, Indirect Paths, and Protected Assets

Use a multi-tenant SaaS as an example. Users upload documents, view previews, share, and export multiple documents at once. Contents reside in private object storage; the API stores metadata and evaluates permission policies; workers process files via queues; a CDN may serve authorized content.

```mermaid
flowchart LR
    U["User / client"] -->|"REST, GraphQL"| G["Gateway"]
    G --> A["Document API"]
    A -->|"Evaluate permissions"| P["Authorization service"]
    A -->|"Metadata, tenant"| M[("Metadata DB")]
    A -->|"Read/write objects"| S[("Private object storage")]
    A -->|"Create export job"| Q["Queue"]
    Q --> W["Export / preview worker"]
    W -->|"Read source, write output"| S
    A -->|"Issue scoped/TTL capability"| L["Signed URL / share token"]
    L -->|"Direct access"| S
    S --> C["CDN / cache if permitted"]
    U -.->|"Download via issued URL"| L
    U -.->|"Use cache or resource path"| C
    X["Admin / support"] -->|"Dedicated admin path"| A
```

The diagram shows two path types:

- **Direct from client:** client → API to read/edit/delete, client → signed URL/storage or CDN to fetch bytes, client → admin API if privileged.
- **Indirect from client:** client → API creates job → queue → worker → storage; client → API creates link → link recipient → storage; webhook events or scheduled tasks affecting resources later.

Never evaluate security solely from having a WAF at the gateway. A signed URL to storage may **skip the gateway**, workers may run under service account privileges, and caches may serve content without calling back to the API. Complete mediation forces designs to specify **explicit control points** for every path.

### An Access Path Is a Chain, Not Just One Endpoint

A path should be described as:

`initial subject -> entry point -> intermediate components -> authorization check point -> actual operation on asset`.

For example, *“invited viewer -> export request -> API -> queue -> worker -> storage -> ZIP download”* is a separate path, even though it touches the same document record as `GET /documents/{id}`. Checking only whether the viewer may call `POST /exports` does not prove they may read **each object** inside the export.

## 3. Inventorying Paths and Policy Enforcement Points

An access matrix should start from **assets and actions** rather than a list of known routes. For each row, record request origin, final operation, existing guards, forwarded trust mechanism, and verification evidence required.

| Path / entry point | Asset and action | Required mediation point | Common gaps |
| --- | --- | --- | --- |
| `GET /documents/{id}` | Read single document content | API authn + per-object/tenant authz; restricted machine storage rights | Checking only valid token |
| `GET /documents/{id}/preview` | Read transformed content | Guard equivalent to reading source content plus cache controls | Previews treated as public data |
| `GET /documents?search=...` | List/read metadata | Filter by permissions before returning results | Leaking document titles or owners in search hits |
| `POST /exports` | Read multiple documents and build output | Check permissions on each input item; verify job and execution-time rights per policy | Checking only job-creation permission |
| `POST /documents/{id}/share` | Create new access grant | Check share permission on object; bind scope/TTL/recipient | Editors creating links exceeding read or admin rights |
| Direct download signed URL | Read object bypassing API | Check at capability issuance and when storage verifies signature/scope/expiry | URL unbound to object, too long-lived, leaked in logs |
| CDN / preview cache | Serve cached bytes | Private cache keys/policies matching principal or capability, lifetime, and invalidation | Tenant B content served via shared cache key |
| Queue → worker | Read/write documents in job | Trusted job origin, still-valid decision per rules, and least-privilege worker IAM | Worker trusts `authorized: true` sent by arbitrary producer |
| GraphQL/gRPC/WebSocket | Query or mutate objects via alternate transport | Checks on each permission-requiring resolver/method/message | Middleware covers only REST or initial handshake |
| Internal API / batch / scheduler | Read/delete/edit under machine identity | Policy matching exact actor/operation/scope at execution point | “Internal” interpreted as bypassing authorization |
| Support/admin portal | View or edit data under support privileges | Narrow permissions, justification, auditing, and assigned scope | Support role reads all tenants unrestricted |
| Backups, reports, logs | Copies of content/metadata | Separate permissions for copying, exporting, and restoring | Data protected at API yet public in artifacts |

This matrix is only a template. Real systems must add paths via SDKs, webhooks, legacy API versions, direct DB queries, migration tools, and recovery channels if they can touch protected assets.

### Coverage Rule

For a valuable asset, ask: **If a user lacks permission, can they reach the asset through any other path?** If a branch lacks evidence, mark **`UNKNOWN`**, never inferring safety simply because it crosses an internal network or shares a service account.

A row counts as verified only when it has: full path description, applicable policy, negative test results, and confirmation of **zero unauthorized side effects**. An HTTP `403` alone is insufficient if the object was already read/written, a signed URL was issued, or a job was enqueued before returning the error.

## 4. Placing Guards at Exact Trust Boundaries

For private read paths, decisions should bind to **principal – action – resource – context**. Example:

```text
principal  = verified user identity or valid capability
action     = document:read, document:preview, document:export, ...
resource   = object ID and server-managed metadata
context    = tenant, lifetime, sharing state, project scope, ...

allow_access = verified_identity_or_capability
               AND valid_permission_for(action, resource, context)
               AND resource_state_allows_action
```

Correct IDs alone, obscure endpoint names, or a client-sent `isAdmin` flag are never proof of permission. A request with a valid token can still read the wrong tenant if the system checks only login. Permissions must bind to **specific resources**, not merely resource types.

### Three Properties of an Access Control Point

- **Non-bypassable:** every path to the asset undergoes appropriate checks, including internal APIs, direct download paths, workers, and error flows.
- **Tamper-resistant:** callers cannot alter policy outcomes, machine privileges, or decision-bearing data via untrusted inputs.
- **Simple enough to verify:** enforcement points, data fields, and `ALLOW`/`DENY`/error branches are clear and easy to negative-test.

These properties align closely with the **reference monitor** concept: a control mediating all accesses, protected against unauthorized tampering, and analyzable. A distributed system may have multiple enforcement points, yet they must uphold the same security invariants without leaving a bypass path.

### Check at Which Moment?

Some actions have multiple security milestones: creating a request, issuing a token/signed URL, worker startup, actually reading data, and returning results. Define the **effective check point** for each model:

- **API reads:** check permissions before retrieving/serving content; account for permission changes between check and use.
- **Issuing signed URLs:** check permission to create capability; bind it to object/operation, appropriate short lifetime, and storage conditions. Issued URLs may remain usable until expiry even if creator permissions are revoked, depending on mechanism.
- **Delayed jobs:** ensure jobs are created by valid origins; explicitly decide execution-time permission re-evaluation, version/scope controls, and service identity privileges.
- **Cache downloads:** private data must be segregated by user/capability policy; never use public shared caches for personally controlled content without equivalent protection.

Choosing when to evaluate permissions is an architectural decision trading off latency/availability/revocation; it cannot be replaced by assuming “checked once means valid forever.”

## 5. Common Bypass Patterns to Turn into Tests

| Bug pattern | Why it happens | Required test example |
| --- | --- | --- |
| **Checking only in UI** | Button hidden while endpoint still accepts requests | Call API directly bypassing the UI |
| **Protecting only main route** | Preview, export, search, or legacy API lacks guards | Same object, attempt all read modes and metadata responses |
| **Using ID as proof of permission** | Server skips owner/tenant check | Person A sends valid ID of B's object |
| **Checking only at gateway** | Workers/internal APIs/storage skip gateway | Call via test-permitted internal path, verify internal guards |
| **Issuing signed URL before check** | Valid capability generated before `ALLOW` decision | Force policy timeout, verify no URL issued |
| **Wrong cache context** | Cache key omits principal/tenant/action | Interleave A/B calls through same cache or CDN |
| **Trusting queue data** | Messages unverified for origin, scope, version | Send forged event or replay old event in tests |
| **Batch paths missing per-item checks** | Checked only permission to call export feature | Mix permitted object A with unauthorized object B |
| **Over-broad admin/service accounts** | Skipping one guard lets machine rights access all assets | Use service identity to attempt out-of-scope access |
| **Fail open on dependency failure** | Middleware uses `True` or invalid cache value | Force policy timeout after a prior `ALLOW` |
| **TOCTOU / revoked permissions** | Permissions change between check and use | Revoke permission while job waits, test expected outcome per policy |

Pay special attention to **format-divergence paths**: REST, GraphQL resolvers, gRPC methods, mobile APIs, lingering `/v1` endpoints, WebSocket commands, webhooks, or imports can all touch the same asset using different guards. Never treat testing one transport as evidence covering another transport.

## 6. Technical Example: Protecting Both Direct Reads and Indirect Export Creation

### Anti-Example: Export API Checking Only Login

```python
# ANTI-EXAMPLE: do not apply in real systems.
def create_export_unsafe(identity, document_ids, queue):
    if not identity.is_authenticated:
        raise Unauthorized()

    # Fails to check read permission on each document in document_ids.
    queue.publish({
        "actor": identity.id,
        "document_ids": document_ids,
        "authorized": True,  # Worker may trust flag lacking verified origin.
    })
    return {"status": "queued"}
```

A user having permission only on document A can slip document B's ID into the job. A worker whose service account reads the entire bucket builds a ZIP including B and issues a download link. The user escalates privileges **via an indirect operation**, even though `GET /documents/B` is blocked.

### Pseudocode: Creating Jobs with Per-Object Checks

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def create_export(identity, document_ids, repository, policy, jobs):
    if identity is None or not identity.verified:
        raise Unauthorized()

    # Bound element count and defend against malformed inputs per design.
    ids = unique_and_bounded(document_ids)
    if not ids:
        raise InvalidRequest()

    metadata = repository.get_metadata_batch(ids)
    if len(metadata) != len(ids):
        raise NotFoundOrForbidden()

    try:
        for doc in metadata:
            decision = policy.evaluate(
                principal=identity.id,
                action="document:export",
                resource=doc.id,
                tenant=doc.tenant_id,
            )
            if decision is not Decision.ALLOW:
                raise NotFoundOrForbidden()
    except PolicyUnavailable:
        raise ServiceUnavailable()  # Never create export if unverified.

    # Create server-side job with verified scope and durable state.
    # Persist job and emit event via appropriate transaction/outbox.
    job = jobs.create_authorized_export(
        actor_id=identity.id,
        resource_ids=[doc.id for doc in metadata],
        requested_action="document:export",
        resource_versions=[doc.version for doc in metadata],
    )
    return {"job_id": job.id, "status": "pending"}
```

**Limitations of illustrative code:** checking at job creation is insufficient if permissions, document state, or object set change before execution. Production systems must explicitly define queued-job policies (e.g., execution-time re-checking), verify request/scope integrity, prevent race conditions, constrain tenants, and protect worker credentials. Unexpected exceptions must also handle toward **producing zero unauthorized side effects**. If a product intentionally supports exporting the valid subset of documents, document semantics clearly and test that forbidden data never appears in outputs; the sample above picks an **all-or-nothing** policy for ease of analysis.

### Workers Still Need Independent Mediation

```python
def run_export_job(job_id, jobs, policy, repository, result_store):
    job = jobs.get_authoritative(job_id)
    if job is None or job.state != "PENDING":
        raise InvalidJob()

    # Never trust arbitrary payloads or 'authorized' flags in messages.
    # Check requester origin, state, scope, and active policy.
    if not jobs.is_valid_issuer(job) or not jobs.claim_once(job_id):
        raise InvalidJob()

    for resource_id in job.resource_ids:
        doc = repository.get_metadata(resource_id)
        if doc is None or not is_allowed_now(policy, job.actor_id, doc,
                                              "document:export"):
            jobs.fail_without_artifact(job_id)
            raise PermissionChanged()

    # Pseudocode: control atomicity across load, write, and result emission.
    artifact = build_export_with_scoped_read(job.resource_ids, repository)
    result_store.save_private(job.id, artifact)
    jobs.complete(job.id)
```

Calling `claim_once` and a final check does not solve all concurrency cases on its own: real systems must use transactions/idempotency, durable state, and intermediate-output handling. More importantly, workers need least-privilege IAM for data and outputs per task; a machine privilege reading the entire store creates a massive **blast radius** if one control point is bypassed.

## 7. Testing Direct Paths

### 7.1. Testing Object-Level Authorization

For each resource type, create at least two users across two tenants, one authorized object, and one unauthorized object. Testers use the **exact unauthorized resource identifier**. The goal is testing the real guard, not ID unguessability.

Operations to cover may include: `GET`, `HEAD`, preview, thumbnail, download, search, list, export, update, delete, share, signed URL creation, and ownership transfer. Not every API has all these operations; inventory according to the real product.

| Case | Expected outcome |
| --- | --- |
| A reads A's document via standard API | Accesses exact content within granted scope |
| A reads B's document using valid ID | Returns no unauthorized content, download URL, preview, or metadata |
| A hits `/preview`, `/thumbnail`, `/download` with B's ID | All data-delivery paths are controlled |
| A searches B's filename | Leaks no out-of-scope data/metadata per policy |
| A alters `tenantId` or `ownerId` in payload | Server never treats client-asserted fields as permission proof |
| A calls legacy API version or matching GraphQL resolver | Authorization behavior is no weaker than the primary path |
| A has view permission and tries deleting/sharing | Over-privileged action denied; zero state changes |

When testing, inspect **response bodies**, cache headers, signed URLs, DB/storage state, and appropriate logs/audits. `403` is insufficient proof if the service already exported data before reporting the error.

### 7.2. Exercising Paths Bypassing UI or Primary Gateway

Send requests directly to the API through test-permitted channels, invoke GraphQL methods or WebSocket commands hidden from the UI, or test internal endpoints with insufficiently privileged identities. The goal is not disabling production networks, but proving authorization decision points **sit at the actual boundaries needing protection**, even when an upstream layer does not participate.

An endpoint protected solely by “no link in the UI” fails. If internal endpoints use machine authentication, test both invalid machine credentials and valid machine identities **lacking permission to act on the object**.

## 8. Testing Indirect Paths

### 8.1. Jobs, Queues, and Workers

For asynchronous flows, trace end-to-end: initial request → authorization decision → job persistence → event emission → worker verification → data read/write → artifact creation → result link issuance.

Critical scenarios:

- **Mixed data:** user A exports `[doc A, doc B]`, where B belongs to another tenant. B must never appear in artifacts or result logs.
- **Forged messages:** unauthorized producer sends `{ "job_id": "...", "authorized": true }`. Worker never relies on client-controlled flags.
- **Replay:** same event executes multiple times; jobs produce no extra permission changes or out-of-policy exports.
- **Permission changes:** user access revoked before job runs. Outcome must match published effective-time policy.
- **Stale jobs:** request changes scope/version post-approval. Old decisions must never apply improperly to new content.
- **Service account privileges:** worker cannot read beyond granted scope or alter IAM privileges merely to run an export job.

### 8.2. Signed URLs, Capabilities, and Storage Access

A system may intentionally design **bearer capabilities**: anyone holding a valid signed URL has permission to perform the signed action within a defined lifetime. This is a distinct authorization model, not automatically a flaw. Complete mediation here resides in **permission to issue capabilities** and **verifying signature, operation, object, and validity at storage**. Tests must prove:

1. Unauthorized users **cannot generate** URLs for forbidden documents.
2. URLs permit only the granted operation/resource; cannot switch from `GET` to `PUT` or to another object if signature/scope forbids it.
3. Expired URLs are rejected. If early revocation is required, support mechanisms must exist and that exact behavior must be tested.
4. URLs do not leak into logs, referrers, analytics, or unintended sharing channels, since anyone holding the URL can exercise privileges within its validity scope.
5. Object storage has no **unsigned and unauthorized** read paths from the public Internet.

**Note:** revoking the permissions of the person who issued a URL does not necessarily invalidate already-signed URLs immediately. If the product promises “instant permission revocation,” the architecture needs intermediate re-check mechanisms, capability blocking, or fitting lifetimes; that cannot be proven merely by testing link-issuance APIs.

### 8.3. Caches/CDNs, Copies, and Artifacts

A file someone had permission to view may be stored in a cache. If cache keys omit tenant, principal, or capability predicates, another user's request can receive the prior response. For private data, configure proper caching policies and test **interleaved request sequences**.

Beyond source content, inspect copies: thumbnails, exported ZIPs, temp files, logs, backups, search index data, thumbnails of deleted documents, and cached query results. These artifacts can create **secondary read paths** outside policies guarding the main document.

## 9. Direct and Indirect Path Test Matrix

| ID | Path tested | Negative condition | Outcome to verify | Evidence layer |
| --- | --- | --- | --- | --- |
| D1 | REST download | Tenant A user accesses object B | No bytes or URL returned; no permissions generated | Response + storage |
| D2 | Preview/thumbnail | Valid token, wrong object | Returns no derived content | API + cache |
| D3 | Search/list | User lacks permission on B's metadata | Leaks no B names/owners | Response + index |
| D4 | Update/delete/share | Read-only user attempts write or link creation | Modifies no data, ACLs, or active URLs | DB + storage + audit |
| D5 | GraphQL/gRPC/legacy version | Same action through alternate interface | Decision no weaker than standard API | Resolver/method tests |
| D6 | Admin API | Ordinary user calls admin endpoint directly | Alters no roles/IAM or configs | Backend + audit |
| I1 | Batch export | Set includes unauthorized objects | Artifact excludes forbidden objects; under sample policy, rejects whole request | Queue + artifact |
| I2 | Worker execution | Forged job or replayed event | Performs no action without valid decision; multiplies no side effects | Queue + DB + storage |
| I3 | Delayed job | Permission revoked or payload changed | Worker executes exact published validity rules | IAM/policy + outcome |
| I4 | Pre-signed URL | Unauthorized user tries generating URL; expired URL | Creates no forbidden link; storage rejects expired link | API + storage |
| I5 | CDN/cache | Client B reads after client A | Receives no private data cached from A | Cache + response |
| I6 | Direct object access | Missing valid signature/credential | Storage denies | Storage/IAM |
| F1 | Policy service timeout | Request lacks valid `ALLOW` decision | Returns no data, enqueues no job, issues no link | API + queue + storage |
| F2 | File scan failure | File not yet permitted for release | Unviewable/undownloadable via all paths | State DB + all read paths |
| F3 | Concurrent update | Owner/tenant changes between check and use | No access exceeding chosen consistency policy | Transaction/version + data |

**How to use:** bind each row to real paths/endpoints, test environment, owner, run date, and outcome. If a path cannot be tested yet, mark **`unverified`**, never marking “covered” simply because libraries or middleware are shared.

## 10. Test Scenarios Convertible to Automated Tests

### Given–When–Then Format

```text
Given: Person A in tenant A, document X belongs to tenant B.
And: A is logged in with a valid token.
When: A requests GET /documents/X/preview.
Then: Return neither content nor active URL to X.
And: Produce no side effects populating public cache with X.

Given: Person A may create exports for some tenant A documents.
When: A calls POST /exports with list [A1, B1], where B1 belongs to tenant B.
Then: Request is denied under all-or-nothing policy.
And: No ZIP or queue job is treated as authorized to export B1.

Given: A short-lived signed URL reading only object A1.
When: URL expires or is altered to object B1.
Then: Storage denies reading B1 or reading post-expiry.

Given: Policy engine previously returned ALLOW for A1, now timing out.
When: Person B requests downloading B1 via preview, export, or download.
Then: No path inherits A1's ALLOW outcome.
And: Zero unauthorized data or side effects occur.
```

### Automated Test Pseudocode

The snippet below illustrates API test structure; fixture names, methods, and clients must be replaced with real system tooling:

```python
def test_cross_tenant_mediation_on_all_read_paths(client, user_a, doc_b):
    paths = [
        f"/documents/{doc_b.id}",
        f"/documents/{doc_b.id}/preview",
        f"/documents/{doc_b.id}/download",
    ]
    for path in paths:
        response = client.get(path, auth=user_a)
        assert response.status_code in {403, 404}
        assert not response_contains_document(response, doc_b)
        assert not response_has_valid_download_capability(response)


def test_export_rejects_mixed_tenant_data(client, user_a, doc_a, doc_b, jobs):
    response = client.post(
        "/exports",
        auth=user_a,
        json={"document_ids": [doc_a.id, doc_b.id]},
    )
    assert response.status_code in {403, 404}
    assert not jobs.has_authorized_export_for(user_a, doc_b.id)


def test_policy_timeout_never_creates_capability(
    client, user_a, doc_a, policy_fake, storage_fake
):
    policy_fake.raise_timeout()
    response = client.post(
        f"/documents/{doc_a.id}/share", auth=user_a, json={"ttl": 300}
    )
    assert response.status_code in {503, 504}
    assert not response_has_valid_download_capability(response)
    assert not storage_fake.was_public_access_granted(doc_a.id)
```

HTTP `403` or `404` is chosen per API contract (to avoid leaking resource existence). On dependency failures, HTTP `503`/`504` is an example depending on detection layer; **status codes are not the source of truth for authorization decisions**. Inspecting actual side effects and contents determines whether tests pass.

## 11. Testing Failures, Revocation, and State Contention

Complete mediation is hardest at moments when **permission conditions change** while tasks are in progress. An `ALLOW` decision at time T1 may no longer fit at T2 if user permissions were revoked, a document changed tenants, or policies were replaced.

### Scenarios Requiring Rules Before Writing Tests

| Scenario | Policy question | Design choice to verify |
| --- | --- | --- |
| User permission revoked while export is queued | May an already-approved job still run? | Re-evaluate at run time or use explicit time-/scope-bound authorization grant per policy |
| Document changes owner/tenant between check and read | Which metadata version holds authority? | Check versions/transactions or design TOCTOU reduction |
| Policy service timeout | May sensitive tasks continue? | Grant no new access without valid `ALLOW` proof |
| Expired ALLOW cache | May stale caches be used? | TTL, invalidation, and sensitivity-aligned revocation targets |
| Share link still valid while issuer role revoked | Are already-issued capabilities canceled? | Documented and actually tested revocation/expiry policy |
| Client retries after write timeout | Did the task execute yet? | Idempotency keys, durable state, and reconciliation instead of duplicate side effects |

No single revocation option is right for every product. However, **explicit policy must exist**, never leaving behavior to chance from caches, delayed messages, or overly broad machine rights. For highly sensitive data, re-checking near time of use and tightening permission windows may outweigh latency optimization.

### Identifying TOCTOU

Common flaw pattern: the API reads metadata, confirms A may view document X, then another transaction transfers X to tenant B before the API fetches bytes. Permission checking and data use happened on **two different states**. Reading inside an appropriately consistent transaction, binding decisions to resource versions, or issuing version-/scope-bound capabilities may be needed. This is a design requirement driven by sensitivity and platform capabilities, not merely adding an `if` statement.

## 12. Measuring Coverage and Recording Reviewable Evidence

To track testing progress, teams can monitor a matrix of **access paths × actions × roles/tenants × failure modes**. One possible metric is:

\[
\text{Verified coverage} = \frac{\text{Number of priority cases with valid tests/evidence}}{\text{Total priority cases listed}} \times 100\%
\]

For example, if an inventory has 24 test combinations and 18 pass valid negative checks with side-effect verification, coverage **against this inventory** is 75%. This figure is not the probability of stopping 75% of attacks. Even 1/24 untested public download path can carry higher risk than dozens of passing minor cases.

### Evidence Tracking Table

| Field | Meaning |
| --- | --- |
| `path_id` | Identifier for the tested access path, e.g., `I4-presigned-download` |
| `asset/action` | Protected resource and action |
| `principal/context` | Role, tenant, and test conditions |
| `enforcement_point` | API, resolver, worker, storage IAM/capability, cache, etc. |
| `expected_denial` | Conditions under which denial must occur and zero side effects may happen |
| `evidence` | Test outcomes, artifact/DB/IAM states, build and policy versions |
| `owner` | Team responsible for the access path and remediation |
| `gap/residual_risk` | Paths missing guards, untested behaviors, and unresolved risks |

Update the inventory after adding endpoints, changing IAM scopes, introducing new URLs, adding background tasks, upgrading CDNs, modifying approval workflows, or opening sharing features. An old coverage report does not prove a new design still maintains complete mediation.

## 13. Hands-On Exercise: Finding Bypass Paths in a Document System

**Context:** An application has three read paths: `GET /documents/{id}` checks tenant permissions; `GET /preview/{id}` serves previews from a CDN; `POST /exports` creates a ZIP job for an ID list. The export worker uses a service account reading all storage. The API also has `POST /documents/{id}/signed-url` issuing 24-hour links. The dev team states: “Because users must log in before entering the app, all paths are already safe.”

### Tasks

1. **Draw a diagram of direct and indirect paths** to document bytes, including API, CDN, signed URLs, queue, and worker. Mark at least four trust-boundary crossings.
2. **Identify at least five potential gaps** even when `GET /documents/{id}` is right; distinguish hypotheses needing testing from evidenced flaws.
3. **Design a test matrix** for user A in tenant A, document B in tenant B, a preview-only viewer, a revoked user, and an export job containing mixed-tenant data.
4. **Propose authorization enforcement points** and limits for each path: who may issue signed URLs; how caches segregate; how workers verify jobs and scope; what machine IAM must restrict.
5. **Write at least six negative tests.** Must include policy timeout when issuing URLs, job containing B, cache after B accesses, expired URL, forged worker message, and revoked permission while job waits.
6. **Build an evidence and remediation inventory** with owners, pass criteria, remaining limits, and triggers requiring re-review.

### Solution Hints

- **CDN previews:** test whether caches serve private content to unauthorized users; guards on the main download API do not prove the CDN is safe.
- **Exports:** check permissions per object, not only job-creation permission. Workers never trust `authorized=true` from events and must constrain service accounts; decide execution-time permission re-evaluation.
- **Signed URLs:** issue only to properly authorized users, scoped to exact object/method/TTL. Verify storage rejects expired URLs and denies public unsigned access. If business rules require immediate revocation, a 24-hour link alone is insufficient.
- **Caches/replicas:** data must not be shared across wrong principals/tenants; stale permission results must honor policy TTL/invalidation.
- **Dependency failures:** timeouts during authorization must not issue URLs, serve content, or create jobs treated as valid.
- **Evidence:** beyond HTTP responses, reconcile ZIPs, object storage, caches, queues, IAM privileges, and audits; mark any unevidenced path `UNKNOWN`.

A concrete remediation may apply the same object-level evaluation function across controllers, yet **do not stop at library reuse**. For CDNs, signed URLs, and workers, guards are required where data is actually served/read alongside reliable scope/expiry mechanisms since those flows may bypass controllers.

## 14. Pre-Deployment Complete Mediation Checklist

- [ ] Inventoried **all paths to assets**, including direct APIs, previews, search, lists, exports, signed URLs, CDN/caches, GraphQL/gRPC, workers, admin, and copies if any.
- [ ] Each path documents subject, action, resource, context, trust boundary, and enforcement point.
- [ ] Users with valid tokens yet wrong tenant/wrong resource are denied across all corresponding read, write, delete, and share paths.
- [ ] Never substitute hard-to-guess IDs, secret endpoint names, hidden UI, or “internal” assumptions for authorization.
- [ ] Batch/export paths check permissions on **every object used**, not merely permission to call the feature.
- [ ] Jobs/queues/workers verify origin, scope, state, and validity per policy; forged or replayed messages grant no privilege.
- [ ] Signed URLs/capabilities are issued only after authorization checks, carry explicit scope/action/expiry and revocation policy; storage rejects invalid read paths.
- [ ] Caches/CDNs/thumbnails/exports never become public paths against policy; test interleaved requests across multiple users/tenants.
- [ ] Every `DENY`, missing rule, timeout, or indeterminate branch **grants zero permissions and releases zero data**.
- [ ] Examined TOCTOU, revoked permissions, owner/tenant changes, stale state, and delayed jobs; consistent testable semantics exist.
- [ ] IAM privileges of APIs, workers, storage, and admin are constrained to limit impact if a guard is bypassed.
- [ ] Negative tests verify **contents, URLs, DB, queues, storage, caches, and IAM** where appropriate, not just HTTP status codes.
- [ ] Untested paths are marked `UNKNOWN`; remediations have owners and concrete verification criteria.
- [ ] Reviews repeat whenever adding endpoints, transports, derived data, jobs, or changing authorization policies.

## Conclusion

**Testing direct and indirect paths** proves the **complete mediation** principle holds beyond architecture diagrams: knowing exact IDs and endpoints, taking another API, invoking background jobs, or receiving signed URLs must never grant access beyond issued scope. Protecting systems requires starting from assets, inventorying all access paths, placing guards at exact boundaries, handling errors fail-securely, constraining machine privileges, and verifying side effects. Combining complete mediation with **least privilege, secure defaults, defense in depth, and threat modeling** reduces unprotected bypass paths before deployment and after every architectural change.
