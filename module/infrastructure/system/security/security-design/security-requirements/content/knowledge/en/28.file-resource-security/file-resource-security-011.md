# Download authorization — Security requirements specification for resource download authorization

## 1. The goal is controlling who receives what content

Download authorization is the decision to allow or deny a subject receiving resource content in a specific context. That decision can depend on identity, tenant, parent-case permissions, data classification, document state, content version, and the validity of a temporary access capability.

An endpoint requiring login does not prove proper authorization. A validly logged-in user may still lack permission to read someone else's case. Likewise, a file stored privately can still be returned by the application to the wrong subject.

In the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, the goal is to turn "only authorized people may download documents" into verifiable conditions:

- Which subjects may read the resource, and via which permission relationship?
- Against which version and state are permissions checked?
- Do `GET`, `HEAD`, partial downloads, previews, and exports share the same boundary?
- When permissions change, how soon must new requests be blocked?
- Do temporary URLs, caches, and CDNs preserve those guarantees?
- What audit proves the decision and the actual delivered content?

This lesson uses a multi-tenant case portal as an example. Documents are private; users may download only while holding case-read permissions and once the document is approved for release. Thresholds in this lesson are design assumptions, not default universal standards.

## 2. Distinguishing authentication, authorization, and access capability

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller? | Login session belongs to `user-37` |
| Authorization | Is that person permitted to perform this operation on this resource? | `user-37` may read documents in case `case-915` |
| Release state | Is the resource offered in its current state? | Version 4 is approved for download, no longer quarantined |
| Storage access | Can the technical component read content? | File service has permission to read private objects |
| Delegated access | Is an access capability granted, and with what scope? | A temporary URL for exact object/version and duration |
| Distribution control | Which caches, CDNs, or paths carry content? | Cache never serves one person's private response to another |

A service account's bucket-read permission does not mean every application user may read every object. That is technical permission to operate the business flow, while the application must still decide who receives content.

A hard-to-guess URL or long resource ID also does not replace authorization. URLs can be shared, logged, or appear in browser history.

## 3. Running example: downloading a case document

Suppose a document has server-side metadata:

```json
{
  "resource_id": "doc-482",
  "tenant_id": "tenant-07",
  "parent_record_id": "case-915",
  "content_version": "v4",
  "storage_reference": "private-object-86",
  "classification": "confidential",
  "release_state": "RELEASED",
  "policy_revision": 19
}
```

User context contains:

```json
{
  "principal_id": "user-37",
  "acting_service": "portal-api",
  "verified_tenant_id": "tenant-07",
  "session_id": "session-62",
  "authentication_context": "interactive-session"
}
```

Facts in context must originate from verified authentication and tenant relationships. Never use an arbitrary client-declared header to determine which tenant they belong to.

### 3.1. Illustrative policy

A download request is permitted when all of the following hold simultaneously:

1. Subject and session satisfy authentication policy.
2. Resource belongs to a tenant the subject is permitted to use.
3. Subject holds read permission on the parent case's content.
4. Document-specific and data-classification conditions are met.
5. Requested version is `RELEASED` and unrevoked.
6. No effective deny condition applies under the chosen policy.
7. Delivery path preserves the decision's constraints.

Relationships among inherited permissions, document-level permissions, and deny rules must be specified. Never assume all models share identical precedence rules.

In this example, an active deny rule blocks download even if the subject holds read permission on the parent case. This is an example policy choice that must be implemented consistently.

### 3.2. File creators do not automatically retain permanent rights

Someone who previously uploaded or created an export may have left the case, switched tenants, been locked, or had permissions revoked. Past creation rights do not automatically become perpetual download rights.

Likewise, an administrator of part of a system does not automatically hold rights to read all content. Operational admin permissions and data-access permissions must be defined by duty.

## 4. Threat model and corresponding requirements

| Scenario | Risk | Requirement direction |
| --- | --- | --- |
| User swaps resource ID in URL | Reads another person's or tenant's document | Enforce authorization on specific object, not just endpoint |
| Client sends arbitrary tenant or owner | Subverts decision context | Source tenant and subject from authoritative stores |
| Unreleased document has download path | Leaks pending-inspection or revoked data | Check state and content version |
| URL issued prior to revocation | Continues downloading past allowed revocation SLA | Define and test permission-effectiveness latency |
| Cache serves content by shared URL | Others receive response issued to prior subject | Cache policy compatible with authorization context |
| Origin or static route stays public | Bypasses authorized API | Protect all distribution paths, not just app routes |
| `HEAD` or `Range` skips authorization | Leaks metadata or partial content | Apply policy across all download variants |
| Worker holds broad technical privileges | Exports data beyond requester's permissions | Separate service identity from acted-on-behalf-of rights |
| One element inside ZIP is unauthorized | Leaks via batch download | Check each resource and composite-artifact read rights |
| Only checks name/ID before object swaps | Serves content differing from authorized content | Bind decision to actual version |
| Policy service errors, app uses stale cache | Continues downloading with untrusted permissions | Define freshness bounds and behavior without sufficient evidence |
| Logs contain capability URLs | Log readers can download documents | Never log access secrets or still-valid URLs outside policy |

The primary invariant can be stated as:

> Delivered content must belong to the exact resource and version that a valid decision permitted the subject or issued capability to receive, under the system's permission-validity guarantees.

This invariant must cover both application channels and authorized distribution channels.

## 5. Authorization enforcement points and source of truth

### 5.1. Application download flow

```text
Client requests resource ID
          |
          v
Authenticate and verify trusted tenant
          |
          v
Read sufficiently fresh metadata, permissions, and state
          |
          v
Authorize resource + version + operation
          |
          v
Open exact content in private storage
          |
          v
Deliver per policy + record audit trail
```

The server may use a dedicated policy decision component or check inside the application. What matters is that the decision relies on sufficiently trustworthy facts and the enforcement point cannot be bypassed.

### 5.2. Pseudocode

```text
download(resource_id, request_context):
    subject = authenticate(request_context)
    tenant = resolve_verified_tenant(subject, request_context)

    resource = load_resource_in_tenant(resource_id, tenant)
    decision = authorize(
        subject = subject,
        action = "download_content",
        resource = resource,
        policy = sufficiently_current_policy()
    )

    if not decision.allowed:
        return mapped_denial_without_sensitive_metadata()

    content = open_authorized_version(
        resource.storage_reference,
        resource.content_version,
        decision.content_binding
    )

    record_decision_and_start_of_transfer(decision, content)
    return approved_delivery(content, decision)
```

This is pseudocode, not a library API. Opening content must maintain binding to the decision's resource, version, and conditions. Never check permissions against one object and read another from a client-chosen path.

### 5.3. Object-level permissions

Checking "has staff role" or "is logged in" is usually insufficient. Relationships to case, document, tenant, and operation are required.

If metadata-view rights differ from content-download rights, model both explicitly. For instance, someone might see that a document exists in a case without being permitted to receive the raw file.

Never return filename, size, classification, or storage details before meeting required policy permissions. Even a bodyless response can leak sensitive data.

### 5.4. Sufficiently fresh data sources

Permissions and metadata may come from databases, policy services, or caches. Requirements must state acceptable freshness rather than assuming any readable data is authoritative for current decisions.

A lagging replica may still show revoked permissions. If architecture allows replication lag, quantify and test that lag; never promise instant effect when reading stale data.

## 6. Permission revocation and decision validity

### 6.1. Defining measurable deadlines

Suppose the illustrative requirement is:

> After a revocation decision commits at the authoritative permission source, all decisions for new download requests must reflect the revocation within at most 60 seconds across all in-scope distribution paths.

Requirements must define:

- Which event constitutes committed revocation.
- How "new request" is defined at ingestion or decision points.
- Which cache, gateway, origin, and CDN layers are in scope.
- How to measure from revocation commit to the last invalid acceptance.
- Behavior when freshness cannot be measured or the permission source is unreachable.

The 60-second threshold is the example's choice. More sensitive data may demand tighter policies; other data may accept a different guarantee following risk assessment.

### 6.2. Do not confuse token lifetime with revocation deadline

A valid login token does not mean read permissions for every document remain intact. A still-valid temporary download URL also does not inherently satisfy dynamic permission revocation.

For instance, if URL issuance can read permissions delayed by up to 30 seconds and the URL stays valid for another 5 minutes while the recipient endpoint skips re-checking permissions, cutting TTL to 5 minutes fails the 60-second revocation guarantee.

When budgeting, account for both issuance lag and remaining grant usability, plus caches or distribution layers that can keep serving. Never look only at a single TTL number.

Where strict guarantees are needed, check permissions at point of use, provide real revocation mechanisms, or choose a different delivery path. Designs must match actual platform capabilities rather than token naming.

### 6.3. Already-granted rights and active streams

A request authorized before revocation might be streaming a large file. The system must pick a policy:

- Allow already-authorized streams to continue within defined download-session limits.
- Or monitor/control streams to sever them under specified conditions.

In the example, the 60-second guarantee applies to new download decisions. Previously authorized streams may continue within approved transfer-duration caps. If products need to kill active streams too, add dedicated requirements and tests.

Each new `Range` request is a new request under the example policy; an earlier verdict grants no perpetual right to fetch subsequent slices.

Permission revocation does not delete content already downloaded by the user. Never publish a guarantee beyond what the delivery mechanism can enforce.

### 6.4. Behavior when evidence is missing

If permission caches exceed allowed staleness or revocation state cannot be verified, never treat "unknown" as "still authorized" for protected documents.

Temporarily deny or query another authoritative source per design. Never rely on client-sent roles or states to continue downloads.

Operational exceptions require resource classification, expiration, approver, and audit. Never add a blanket fallback that nullifies revocation requirements.

## 7. Authorized URLs and delegation forms

### 7.1. URLs carrying access capability

A temporary URL can let its holder download content under issued conditions. Issuing URLs must begin from a valid authorization decision.

Attributes needing specification may include:

- Exact resource and content version.
- Allowed method or action.
- Not-before, expiration, and relevant clock skew.
- Receiving distribution path or service scope.
- Shareability, revocability, and reusability.
- Facts actually verified by the enforcement point.

Never embed a principal ID inside a token and conclude only that principal can use it. If the receiver only checks signatures without authenticating the holder, the token still behaves as a bearer capability for anyone holding it.

### 7.2. Wider scope brings higher risk

A grant for one object/version differs from a grant reading all objects under a prefix. A read grant must not implicitly permit listing, editing, or deleting.

Prevent clients from altering key, version, method, or resource while reusing the same grant. Verification mechanisms must bind meaningful attributes at the point of use.

Unpredictable or signed grants cannot cure an overly broad issuance policy. Grant integrity and issuance-decision correctness must both hold.

### 7.3. Capability URLs should not appear arbitrarily

Still-usable capability URLs can leak via logs, screenshots, support tools, browser history, or referrer headers. Govern where they may be stored and forwarded.

Never log full capability URLs into audit trails just to correlate events. Use a grant ID or reference designed not to confer access capability on its own.

If the product intentionally supports link sharing, build a dedicated sharing flow with scope, issuance rights, expiration, and revocation policies. Never treat copying a URL as an implicit un-specified sharing mechanism.

### 7.4. Redirects and internal handoffs

If the application checks permissions and redirects to an origin, the downstream step must still preserve the decision's constraints. Never redirect to a long-lived public object when policy mandates dynamic permission checks.

If using internal handoffs to let the web server transfer files, clients must never invoke internal paths directly or forge file-read instructions.

A response containing a handoff directive does not prove safety. Verify the destination and config actually block bypasses.

## 8. Caches, CDNs, and origins

### 8.1. Shared caches can break subject boundaries

Suppose user A is permitted to download `/documents/doc-482/content`. If a cache stores the response by URL and serves it to user B without checking required bindings, origin authorization no longer protects B's request.

Define what may be cached, at which layers, and under what conditions. "Has `Vary` header" or "cached by token" does not automatically prove compliance with permission revocation; also check validity configs and cached-data lifecycles.

Never build cache keys containing arbitrary sensitive data or unbounded cardinality. For documents not meant to be cached, choose no-store policies across relevant layers and test real behavior.

### 8.2. Direct origin paths must also be protected

An authenticating CDN prevents no leaks if the origin still permits public `GET` by object key. Conversely, a private origin does not stop a CDN from broadcasting to everyone.

The enforcement inventory must cover app endpoints, static routes, CDNs, origins, and relevant storage endpoints. Each path must either be blocked or enforce an approved access mechanism.

### 8.3. Caching and content versions

A resource ID may point to a new version. Authorization decisions and caches must pin down which content may be served.

Never authorize against v4 metadata and serve v5 because the object was swapped or the cache failed to distinguish versions. Likewise, a revoked version must not keep serving merely because a cached copy persists beyond policy budgets.

Editing headers or cache rules does not automatically purge prior cached copies. Changes require handling previously stored items and post-deployment verification.

## 9. Covering all content-retrieval paths

### 9.1. GET, HEAD, Range, and conditional checks

`HEAD` can reveal size, content type, or modification time. `Range` can return partial real data. Conditional requests can confirm resource existence or version.

These paths require appropriate authorization decisions before returning protected content or metadata. Never guard only full-body `GET`.

HTTP status or empty response body alone does not prove zero leaks. Verify against what policy allows the subject to learn.

### 9.2. Previews and derived artifacts

Thumbnails, OCR results, converted files, and previews can contain sensitive data from the original.

Specify dedicated or appropriately inherited permissions. If a user may view only a redacted version, never let that same permission download the unredacted original.

Metadata must explicitly link content type and granted version. A preview endpoint must not let clients tweak parameters to open the original object without re-evaluating authorization.

### 9.3. Batch downloads and ZIPs

For a ZIP bundling multiple documents, permission cannot be inferred merely from who created the job. Check every element and the resulting aggregate.

In the example, policy denies generating or serving the ZIP if any component becomes ineligible at defined checkpoints. If a product chooses to omit unauthorized elements, define an explicit contract without leaking out-of-scope metadata.

The ZIP artifact itself is a private resource. Record its component set, versions, classification, and permission bindings. Never make it public merely because elements were checked at job start.

If permissions change while building the ZIP, re-check per policy prior to release/download. Long-running jobs must not hold stale permissions indefinitely without an explicit design decision.

### 9.4. Asynchronous exports and delegated services

Workers often hold broad technical storage privileges. Those privileges do not authorize workers to export arbitrary data on client demand.

Store requesting subject, approved scope, and delegation context. Workers must check required permissions and guards at execution time, while artifact downloads follow active policy at delivery time.

Queued commands do not inherently retain permissions forever. A service account can authenticate assigned commands while still checking whom it acts on behalf of and which resources are permitted.

### 9.5. Service identity versus user identity

A service may call an API on a user's behalf or run an independent system task. Both cases require distinct privileges and audits.

Never trust an `"on behalf of user"` header simply because the request arrived over an internal network. Delegation relationships must be verified via approved mechanisms, scoped to specific objects and actions.

If a system task is authorized independently of user permissions, it must be a specified system privilege rather than an accidental fallback when user context is missing.

## 10. Error contracts, resources, and auditing

### 10.1. Errors must not leak out-of-scope metadata

Policy may choose identical responses for "not found" and "unauthorized" to minimize disclosure. Apply this consistently across in-scope routes, including metadata and indirect download paths.

Not every system must use the same HTTP code. What must be proven is that the subject receives no out-of-scope info and zero content is sent prior to denial.

Error messages should omit storage paths, sensitive bucket keys, capability URLs, or unnecessary internal policy details. Audits may retain classified denial reasons under appropriate access controls.

### 10.2. Authorization does not replace resource limits

An authorized user can still generate excessive downloads or `Range` requests. Budget concurrent sessions, bandwidth, transfer duration, and export capacity.

Limits need explicit units and scope: per principal, tenant, instance, or cluster-wide. Never advertise a cluster-wide limit when only local counters exist.

Under overload, reject cleanly while keeping authorization checks intact. Never switch to a public path "to shed load" without proper access controls.

### 10.3. Audits distinguish decision from data transfer

Milestones worth separating may include:

- Request received.
- Allow or deny decision rendered.
- Grant issued or content streaming started.
- Transfer completed, client cancelled, or I/O error.
- Bytes observed at distribution point, if required for verification.

An `"allowed"` audit does not prove the entire file was downloaded. A stream error at the end also does not prove zero bytes left the server.

Audit data should link principal, actor/service, tenant, resource, version, action, verdict, policy source/version where applicable, and correlation ID. Never log tokens or capability URLs into standard logs.

### 10.4. When mandatory auditing is unavailable

For documents requiring durable auditing prior to release, specify conditions for proceeding, buffering, or denying when the audit pipeline fails.

Never treat a fire-and-forget logger call as meeting durability requirements. Conversely, avoid blocking every download across all classifications if business requirements do not select that tradeoff.

Decisions must tie to classification, risk, and acceptance evidence.

## 11. Illustrative set of security requirements

The following requirements apply to confidential documents in the case portal. In the example, the default path checks authorization on download; if temporary grants are chosen, they must preserve published guarantees or carry a separately approved policy scope.

| ID | Verifiable requirement | Owner | Acceptance evidence |
| --- | --- | --- | --- |
| DLA-01 | Maintain an inventory of all content/metadata distribution paths and a subject–action–resource–condition matrix; each path has a defined authorization enforcement point. | Service owner/security | Reconcile APIs, static routes, storage, CDNs, previews, and exports; zero uninventoried paths. |
| DLA-02 | Download decisions must rely on authoritative identity, tenant, resource/case permissions, and classification rules; clients must not set authorization context. | Application | Tampering with ID, tenant, owner, or role in requests never bypasses permissions; valid users download exact resources. |
| DLA-03 | Only content and versions in an eligible state may be distributed; decisions must bind to the exact opened version. | Application/storage | Swapping object/version post-check, revoking documents, or changing states never serves out-of-decision content. |
| DLA-04 | In the example, all in-scope paths must reflect revocation within at most 60 seconds for new download decisions, measured from commit at the authoritative permission source; active-stream policy is specified separately. | Security/platform | Revocation timeline and continuous requests across every path; measure last invalid acceptance, not just one node. |
| DLA-05 | If permissions or freshness within approved bounds cannot be verified, in-scope documents must not be downloaded based on client payloads or overly stale data. | Application/security | Sever policy source, age out caches, send plausible client claims; no blind-allow path exists. |
| DLA-06 | `GET`, `HEAD`, `Range`, conditional requests, previews, and derived artifacts must enforce appropriate authorization before returning protected information. | API owner | Test matrix across methods/variants with authorized and unauthorized subjects. |
| DLA-07 | Temporary grants must have explicit resource/version/action/expiration and holder semantics; issuance and usage must not exceed the classification's revocation guarantees. | Security/integration | Tamper with attributes, expiry, transfer holder, and revoke; behavior matches bearer or true identity-bound model. |
| DLA-08 | Content must not be accessed via origins, static routes, or storage endpoints outside approved mechanisms; technical service privileges do not grant public access. | Platform | Probe known fixtures and keys across every endpoint; no content returned without valid permission or grant per policy. |
| DLA-09 | Caches/CDNs must preserve required isolation, versions, and permission validity; config changes must handle stale cached entries per policy. | Platform | Load under multiple principals, change permissions, swap versions, and probe cache plus origin; no out-of-guarantee stale serving. |
| DLA-10 | Batch/export downloads must verify each component and artifact release rights; in the example, one ineligible component rejects batch generation/delivery at defined checkpoints. | Application/business | Mix documents across tenants, revoke permissions mid-job, and fetch old artifacts; zero unauthorized elements leaked. |
| DLA-11 | Delegated services must prove authorization context and scope; workers must not use broad storage rights to widen requester privileges. | Security/application | Forge delegation context, drop subject, or alter queue commands; zero out-of-scope exports/downloads. |
| DLA-12 | Audits must bind decisions to resource/version, subject, tenant, and delivery outcome; never log out-of-policy tokens/authorized URLs, never equate `allowed` with transfer completion. | Operations/application | Reconcile decisions, transfer logs, and cancellations/errors; verify secrets never appear in disallowed locations. |
| DLA-13 | Errors and resource limits must preserve permission boundaries; sensitive metadata, paths, and details are hidden, and overload never fails over to public paths. | API owner/operations | Test backend errors, unauthorized requests, and load beyond defined budgets; responses remain compliant. |
| DLA-14 | Changes to policies, grant issuance, caches, backends, or restores must re-verify permission matrices and revocation guarantees before opening usage. | Service owner | Post-change test evidence covering stale rights, stale grants, artifacts, and origin/CDN paths. |

Multi-condition requirements may be split into smaller items in project specifications to assign separate owners and acceptance. What matters is keeping goals, risks, designs, and evidence connected.

### 11.1. Detailed specification template for permission revocation

```text
ID: DLA-04
Objective: prevent new download requests from continuing to use revoked permissions past SLA
Risk: R-DOWNLOAD-04 — stale permissions persist in caches or distribution grants
Scope:
  - Confidential documents and derived artifacts in catalog
  - Approved APIs, gateways, CDNs/origins, and grant mechanisms
Start clock:
  - Timestamp when revocation commits at the authoritative permission source
Pass criteria:
  - Zero new download verdicts based on revoked rights after 60 seconds
  - Lack of sufficiently fresh evidence is never treated as authorized
  - Deadline covers both grant-issuance lag and remaining grant usability
Active streams:
  - Per example policy, may continue within approved limits
  - New Range requests must re-check per contract
Owners: security and platform teams; service owner accountable for acceptance
Tests: T-DLA-04, T-DLA-05, T-DLA-07
Evidence: timeline, policy version, entry points, and request outcomes
```

A grant having only a TTL with no revocation path may fail this requirement. Either change the design or approve a different guarantee scope; never alter measurement definitions just to pass.

## 12. Acceptance test matrix

Use controlled environments with synthetic documents carrying known content markers and metadata. Include multiple principals/tenants, document states, and real distribution paths.

| Test ID | Test condition | Expected result | Traceability |
| --- | --- | --- | --- |
| T-DLA-01 | Authorized user downloads via primary path; then anonymous, unauthorized same-tenant user, and another tenant probe same resource ID without valid grant. | Only policy-authorized subjects receive content; permissions never inferred solely from login or hard-to-guess ID. | DLA-01, 02 |
| T-DLA-02 | Tamper with tenant, owner, role, resource ID, or storage reference in request. | Trusted context and server mapping hold; zero out-of-scope resource reads. | DLA-02, 08 |
| T-DLA-03 | Document pending inspection/revoked; swap object/version post-decision. | Never returns unapproved content or wrong version; actual state and version match decision. | DLA-03 |
| T-DLA-04 | Grant access, warm caches/grants per design, commit revocation; send new requests across all paths with synchronized clocks. | Past max 60 seconds in example, zero new decisions rely on stale rights; timeline covers every layer and last acceptance. | DLA-04, 09 |
| T-DLA-05 | Sever policy service, expire caches, or block revocation updates while client sends old role/claims. | Untrusted evidence never allows continuation; error states and alerts match design. | DLA-04, 05 |
| T-DLA-06 | Test `GET`, `HEAD`, `Range`, conditional requests, previews, and redacted/original versions across varying permissions. | Each variant returns only authorized content/metadata; redacted-view rights never open originals. | DLA-06 |
| T-DLA-07 | If grants exist, tamper with resource/version/action, test pre/post expiry, share, and revoke. | Enforcement point validates exact attributes and holder model; never promise principal binding when actually bearer. | DLA-04, 07 |
| T-DLA-08 | Probe static routes, origins, CDNs, and object endpoints by known key lacking valid permission/grant. | No control bypass; denying listing or guarding one URL alone never passes. | DLA-01, 08 |
| T-DLA-09 | Populate cache as principal A, then request same URL as principal B; change permissions and versions and retry. | Cache never serves out-of-permission data, wrong versions, or past revocation budget. | DLA-09 |
| T-DLA-10 | Create ZIP/export including one unauthorized document; in another run revoke rights mid-job or pre-artifact download. | Per-component and artifact policies hold; workers never bypass via broad technical rights. | DLA-10, 11 |
| T-DLA-11 | Spoof delegation header, alter actor in queue command, or invoke via service account outside assigned scope. | Unverified delegation context rejected; audits distinguish service from business principal. | DLA-11, 12 |
| T-DLA-12 | Allow download then cancel mid-transfer, inject I/O error, audit error per policy, and unauthorized requests. | Audits never confuse `allowed` with completion; responses and logs leak no secrets, paths, or unauthorized metadata. | DLA-12, 13 |
| T-DLA-13 | Exceed session/bandwidth budgets; send many `Range` requests and backend errors. | Clean rejection/load shedding; never switches to public paths or drops authorization. | DLA-13 |
| T-DLA-14 | Restore or migrate permissions, metadata, CDN/storage; retry revoked rights, stale grants/artifacts, and origin paths. | Out-of-policy access never revives; verification evidence prior to full traffic reopening. | DLA-14 |

If a design uses no temporary grants, do not mark grant tests passed by assumption; record not-applicable along with evidence the mechanism does not exist in scope.

If multiple sharing modes exist, split tests by mode. An unauthenticated person holding a valid bearer grant may be authorized under an approved sharing policy; never confuse that with objects being public without any capability.

### 12.1. How to measure revocation

A meaningful measurement requires:

1. Recording revocation commit timestamp at the authoritative source.
2. Issuing continuous new requests across every in-scope entry point.
3. Separating new decisions from previously authorized streams.
4. Checking how permissions, grants, and caches can keep serving content.
5. Identifying the last acceptance based on revoked rights.
6. Reporting clock uncertainty and any unobserved points.

Never start the clock when the final cache finished updating. Doing so hides the very latency under verification.

### 12.2. Evidence must tie to actual content

An HTTP 200 response can just be a login page or default app shell. An HTTP 403/404 on one path does not prove another origin is blocked.

Compare content markers, metadata, and received resource/version. Never use real documents to probe leaks when synthetic fixtures prove the same condition.

Reports should include effective configs, policy versions, test identities, resource/version, entry points, requests, outcomes, and corresponding traces. Never put still-valid tokens or authorized URLs into unprotected reports.

## 13. Traceability from risks to operations

Minimum traceability chain:

```text
Document protection objective
    → Unauthorized or stale-permission access scenario
    → DLA-xx requirement
    → Permission source, decision point, and distribution path
    → T-DLA-xx test
    → Audit, metrics, alerts, and change checks
```

| Objective | Risk | Requirements | Design/verification |
| --- | --- | --- | --- |
| Preserve tenant and case boundaries | Swapped resource ID or client context | DLA-02 | Authoritative permission and tenant links; T-DLA-01, 02 |
| Deliver exact approved content | Object modified after check | DLA-03 | Version binding; T-DLA-03 |
| Revoke permissions within bounds | Caches or grants stay active | DLA-04, 07, 09 | End-to-end validity budget; T-DLA-04, 07, 09 |
| Prevent leaks via side paths | `HEAD`, `Range`, preview, or origin skips guard | DLA-01, 06, 08 | Inventory and enforcement points; T-DLA-06, 08 |
| Prevent privilege escalation via workers | Export uses overly broad service rights | DLA-10, 11 | Delegation context and artifact checks; T-DLA-10, 11 |
| Prove decisions and delivery | Audit records only `allowed` | DLA-12 | Separate decision, start, finish, and failure; T-DLA-12 |

Changes to inherited permissions, classifications, TTLs, caching layers, storage endpoints, or export formats can all shift guarantees. Re-evaluate affected matrices and tests.

Exceptions require document scope, distribution paths, differing guarantees, expiration, compensating controls, and approver. Never weaken protection across all documents just because one content type needs easier sharing.

## 14. Common specification flaws

| Phrasing or implementation | Why it is insufficient | How to improve |
| --- | --- | --- |
| "Must log in to download." | Logged-in users may still lack resource rights | Check object, tenant, case, and content conditions |
| "Random resource IDs are secure." | IDs can leak or be shared | Keep authorization checks on every in-scope request |
| "Uploader is always owner so can download." | Rights may be revoked or changed | Evaluate current permissions per policy |
| "Service can read bucket so let it return." | Technical privilege differs from user rights | Separate service from delegated principal |
| "URL expires in 5 min so revokes in 1 min." | TTL plus issuance lag can exceed revocation budget | Compute end-to-end guarantee or change mechanism |
| "Token embeds user ID so cannot be shared." | Receiver may skip authenticating holder | Enforce real binding or disclose bearer model |
| "Only `GET` needs guards." | `HEAD`, `Range`, and previews can still leak | Guard every content/metadata retrieval variant |
| "Protected CDN is enough." | Origin may remain public | Verify both origin and distribution paths |
| "Queued job needs no re-check." | Commands may wait until rights change | Specify checks at execution and artifact release |
| "`Allowed` means download finished." | Clients can cancel or transfers fail | Audits separate decisions from transfer progress |
| "403 on primary URL proves zero leaks." | Other URLs, caches, or metadata may stay open | Access-path matrix and fixture comparison |
| "Restoring the right file is enough." | Old rights, grants, or caches may revive | Check boundaries and permission validity post-restore |

## 15. Applied exercise

An HR platform holds employment contracts, avatars, and candidate dossiers. The download API requires login yet checks only a generic role. Previews go through a CDN, exports run under a service account, and contract download URLs last 10 minutes. When an employee leaves a department, case-read permissions must be revoked within 60 seconds.

Perform the following:

1. Classify resources and define permissions to read metadata, previews, originals, and exports.
2. Inventory entry points, permission sources, and enforcement points.
3. Explain why a generic role and 10-minute URLs may fail the contract requirement.
4. Write six requirements with ID, scope, pass conditions, owner, and evidence.
5. Design tests for cross-tenant access, revoked permissions, `Range`, caches, and origins.
6. Propose delegation context for export workers and artifact-release conditions.
7. Distinguish bearer grants from grants genuinely bound to identity at the receiver.
8. Design audits for denials, allowances, transfer starts, cancellations, and completions.
9. State what must be verified after migration or restore before reopening downloads.

A strong answer must explain who receives which content, by which decision, within which validity window, and through which verifiable paths.

## 16. Requirement acceptance checklist

- Is there a clear subject–action–resource–condition matrix?
- Do identity, tenant, and permissions come from authoritative sources?
- Are object-level permissions enforced rather than just roles or login sessions?
- Do returned state and version match the decision?
- Does the revocation deadline define clock start, scope, and end-to-end measurement?
- Are active streams and new `Range` requests governed by clear policies?
- Do overly stale permission caches or failed policy sources have approved behavior?
- Do grants define scope, expiration, holder semantics, and real revocability?
- Do `HEAD`, `Range`, previews, derived artifacts, and ZIPs enforce matching protection?
- Do workers carry verified delegation context without widening requester rights?
- Do origins, static routes, and storage prevent bypass paths?
- Do caches/CDNs preserve permissions, versions, and revocation validity?
- Do errors avoid leaking metadata, paths, and access capabilities?
- Do audits separate decisions from content actually delivered?
- Do tests cover stale rights, stale grants, artifacts, and post-restore access paths?

Download authorization meets its security objective when every piece of content ties to a valid decision, all distribution paths uphold that decision's conditions, and permission changes take effect within published bounds.
