# Revocation of Delegated Access

## 1. What Does Revoking Delegated Access Mean?

Revocation of delegated access is terminating the validity of a delegation or a portion of a granted scope so that the delegation can no longer serve as grounds for subsequent actions.

For example, Lan owns a report and delegates read access to Minh for one week. After two days, Lan decides to stop sharing. The grant has not expired yet, yet the system must block requests using that grant according to the committed revocation timing and scope.

In IAM, the “revoke” operation touches multiple layers:

- The delegation record in the data store.
- Derived relationships in the ReBAC graph.
- Cached authorization decisions.
- Issued tokens, sessions, or download paths.
- Background jobs and in-flight requests.
- Enforcement points across APIs, services, and data stores.

Changing a field to REVOKED is only part of the solution. What must be verified is that the delegation has lost effect on the actual execution paths, for the right operations, and within the timeframe published by the system.

Permission revocation does not delete content legitimately downloaded beforehand, does not automatically undo completed transactions, and does not implicitly wipe all other permissions held by the recipient.

This lesson uses an illustrative model with identified grants, parent grants, and authority bases. Status names, APIs, revisions, and Java code in the lesson are application design choices, not a universal revocation protocol for every ReBAC engine.

## 2. End-to-End Example: One Document with Multiple Permission Paths

In tenant acme, Lan is the owner of document:report-42. The system holds these grants:

~~~text
dg-101: Lan  -> Minh
        resource: report-42
        actions: read, comment
        redelegation allowed

dg-102: Minh -> An
        resource: report-42
        actions: read
        parentGrantId: dg-101

dg-103: Lan  -> An
        resource: report-42
        actions: read
        direct grant, independent of dg-101
~~~

Permission source diagram:

~~~mermaid
flowchart LR
    L["Lan: owner"] --> G1["dg-101: read, comment"]
    G1 --> M["Minh"]
    G1 --> G2["dg-102: read; depends on dg-101"]
    G2 --> A["An"]
    L --> G3["dg-103: read; independent"]
    G3 --> A
~~~

If Lan revokes dg-101:

- Minh loses the permission path created by dg-101.
- An can no longer use dg-102 if child grants depend on the parent grant.
- An can still read via dg-103, if that grant remains valid.
- Do not delete dg-103 merely because it shares the same recipient or resource.

Observing “An can still read” is insufficient to conclude revocation failed. Determine which permission source An is using. Conversely, dg-101 being marked revoked is also insufficient to conclude every execution path has blocked it.

This highlights two distinct requirements:

~~~text
Requirement A: Revoke granting source dg-101 and permissions dependent on it.
Requirement B: Block An from accessing report-42 regardless of which source grants permission.
~~~

Requirement B may require revoking multiple sources or using a separate restriction policy. Never silently perform Requirement B when the administrator selected only A.

## 3. Distinguishing Revocation from Similar Changes

| Change | Core Semantics | What Must Not Be Inferred |
|---|---|---|
| Revoked | Grant terminated by a revocation action | Does not auto-reactivate when old grounds reappear |
| Expired | Passed validity window | Need not wait for a cleanup job to lose effect |
| Suspended | Temporarily fails conditions | Restores only if policy permits |
| Scope narrowing | Some actions or resources are no longer granted | Does not mean all permissions in the grant are lost |
| Base relation removed | Authority source or membership changed | Impact depends on the grant model |
| Grant data deleted | Record removed from store | Does not prove caches, tokens, and materialized rights lost effect |

In this lesson's model, REVOKED is a terminal state of a grant. To re-grant, the system creates a new grant with a new identifier and history. This distinguishes “intentional re-grant” from “stale data resurrecting due to out-of-order sync”.

A product might support restoring a revoked grant, in which case restoration must be treated as a permission-granting action requiring re-authorization and auditing. Never turn it into a side effect of restoring a database replica.

To remove only comment while keeping read, create a new scope version or replace the old grant with a new grant. Either way, prior decisions granting comment must lose validity under the corresponding freshness contract.

## 4. Validity Across a Chain: AND Conditions and OR Paths

A child grant can serve as valid grounds only when all of its mandatory dependencies remain valid.

For dg-102:

~~~text
ValidPath(dg-102)
  = dg-102 is still valid
    AND dg-101 is still valid
    AND parent–child relationship is valid
    AND root authority basis still satisfies policy
    AND global conditions allow the request
~~~

This is an AND condition along a single permission path. Revoking one mandatory link invalidates that path.

If An has multiple independent paths:

~~~text
CanRead(An, report-42)
  = GlobalControlsAllow(An, report-42)
    AND (
      ValidPath(dg-102)
      OR ValidPath(dg-103)
      OR OtherRecognizedReadAuthority(An, report-42)
    )
~~~

This is the combination model of the illustrative application. Systems with deny policies, exclusion relations, or different precedence rules must apply their defined semantics; never assume every ReBAC system is solely an OR of allow edges.

A common design mistake is materializing dg-102 into a direct reader edge and forgetting that edge depends on dg-101. When the parent is revoked, the reader edge remains and turns into an unintended independent permission source.

Preserve provenance—origin of permission—via grantId, parentGrantId, or a suitable dependency index. Without knowing which source created a reader edge, it is hard to revoke accurately without accidentally deleting another permission source.

## 5. Choose the Timing Contract Before Choosing the Implementation

“Revoke immediately” is an underspecified description for distributed systems. Specify immediate with respect to what and starting from which milestone.

Illustrative milestones:

~~~text
t_request : server receives revocation request
t_commit  : revocation state is durably committed
t_ack     : API returns response to requester
t_visible : a specific PEP observes sufficiently fresh state
t_effect  : operations within committed scope are no longer accepted
~~~

These milestones may not coincide. An API returning after t_commit does not prove every PEP has passed t_visible.

One of these contracts can be chosen depending on product needs:

| Illustrative Contract | What the API Confirms | Required Mechanisms |
|---|---|---|
| Revocation write succeeded | State committed; propagation may still be underway | Durable record, propagation tracking |
| Effective within bounded time | In-scope access paths blocked before a defined deadline | Staleness bounds and compliance measurement |
| Post-revocation reads reflect change | Checks after commit milestone must not use pre-change snapshots | Revisions, barriers, or suitable consistency protocol |
| Cancel in-flight work as well | Certain in-progress operations must also stop | Cancellation mechanism and checks close to effect point |

The Java code in this lesson confirms only durable revocation persistence together with the event to emit. It does not by itself guarantee canceling all in-flight requests.

Never mechanically sum TTLs, replica lag, and token lifetimes to claim a single universal bound. Some systems run mechanisms in parallel, some in series, and some paths bypass the grant store entirely. Map actual access paths and determine bounds for each path.

Commitments must also state how failures of dependencies are handled. If sufficiently fresh state cannot be read, the PEP may have to block or delay the operation. Continuing to use an old Permit indefinitely renders revocation commitments meaningless.

## 6. Data Needed for Accurate Revocation

An illustrative grant record:

~~~json
{
  "id": "dg-101",
  "tenantId": "acme",
  "resource": "document:report-42",
  "grantor": "user:lan",
  "grantee": "user:minh",
  "actions": ["document:read", "document:comment"],
  "parentGrantId": null,
  "authorityBasis": "CURRENT_OWNER",
  "status": "REVOKED",
  "version": 8,
  "revokedAt": "2026-11-26T03:15:00Z",
  "revokedBy": "user:lan",
  "revocationReasonCode": "SHARING_ENDED",
  "authorizationEpoch": 51
}
~~~

version distinguishes modifications to the grant itself. authorizationEpoch is a resource-scope counter in the example used to constrain freshness when related grants change. These two fields do not mean the same thing.

For epoch to work, every permission change within the protected scope must update it, and the PEP must know the minimum value to respect from a trusted source. If the PEP reads both the grant and the epoch from the same stale cache, adding an epoch field does not solve unawareness of a new revocation.

Typically useful information:

- Stable grant identifier, never reused for a new grant.
- Parent and authority basis to identify dependencies.
- Version to handle concurrency and late-arriving events.
- Revoker, timestamp, and reason code for auditing.
- Revision or sync milestone per permission store contract.
- Event identifier for deduplication.

Do not copy access tokens or full document data into revocation records. Controlled reason codes are usually easier to protect and process than arbitrary free-text boxes containing personal data.

Hard-deleting grants immediately upon revocation can lose evidence or leave late events unaware of the latest state. Keep a record marked revoked for an appropriate period, then purge data under a separate retention policy.

## 7. Who Is Permitted to Revoke?

Revoking permissions is a permission-governance operation. It also requires authorization.

An illustrative policy permits:

- Grantor revoking grants they issued while still holding sufficient authority per policy.
- Current owner managing grants within document scope.
- Recipient renouncing permissions granted to themselves.
- Administrators authorized to manage that exact tenant and scope.
- Lifecycle services revoking when a task or contract ends.

Do not assume all options above are mandatory for every product. For instance, whether a grantor can self-revoke after leaving the organization must be explicitly defined; the system might allow only the current owner or administrator to handle it.

The API must locate grants using verified tenant, resource, and grantId. Knowing a grantId does not imply permission to modify the grant.

Even for idempotent requests, the server still must check permission before disclosing that the grant has already been revoked. If simply retrying reveals recipient name, timestamp, and revocation reason, the endpoint can leak permission relationships.

For bulk operations, verify the caller has permission across the entire requested scope. Never turn one grantId into a statement deleting all of the recipient's relationships across the entire tenant.

## 8. Durably Writing State and Emitting Events

A workflow typically must do two things:

~~~text
A. Record the grant as REVOKED.
B. Notify caches, materializers, and related services.
~~~

If A runs and then calls a broker for B, the process can crash between steps. The grant is revoked in the primary store while no outbound notification goes out.

If B is emitted before A, consumers can receive an event for an uncommitted change or one that rolls back.

One implementation pattern is a transactional outbox inside the same transaction scope:

~~~mermaid
flowchart LR
    A["Check revocation permission"] --> T["Transaction"]
    T --> G["Mark grant REVOKED"]
    T --> E["Increment authorization epoch"]
    T --> O["Write outbox event"]
    G --> C["Commit together"]
    E --> C
    O --> C
    C --> P["Publisher reads outbox and attempts delivery"]
    P --> N["Consumer updates cache or state"]
~~~

Outbox solves durability of the intent to emit events within that transaction scope. It does not make every consumer update instantaneously and does not automatically yield exactly-once processing.

Consumers must tolerate duplicate events, recognize stale events, and recover from interruptions. If a grant version 7 event arrives after version 8 was revoked, the consumer must not overwrite newer state with older state.

Version comparisons must match the exact entity or scope the version represents. Never compare two independent counters of two different grants and treat the larger number as newer for the entire graph.

## 9. Java Example: Writing Revocation with Authorization Epoch and Outbox

The code below illustrates an application with grants, an authority basis to check, resource epochs, and an outbox in the same database. Interfaces are contracts of the example; the code is not yet a standalone application.

~~~java
public final class DelegationRevocationService {

    private final GrantStore store;
    private final RevocationPolicy policy;
    private final java.time.Clock clock;

    public DelegationRevocationService(
            GrantStore store,
            RevocationPolicy policy,
            java.time.Clock clock) {
        this.store = store;
        this.policy = policy;
        this.clock = clock;
    }

    public RevocationReceipt revoke(
            VerifiedActor actor,
            RevokeGrantCommand command) {

        return store.inResourceTransaction(
                actor.tenantId(),
                command.resourceId(),
                tx -> {
                    // Transaction locks the resource scope per contract.
                    Grant grant = tx.loadGrantForUpdate(
                            actor.tenantId(),
                            command.resourceId(),
                            command.grantId()
                    );

                    // Check even before the idempotent return branch.
                    policy.requireCanRevoke(
                            actor,
                            grant,
                            tx.currentAuthorityView()
                    );

                    if (grant.status() == GrantStatus.REVOKED) {
                        return RevocationReceipt.writeCommitted(
                                grant.id(),
                                grant.version(),
                                grant.revokedAt(),
                                grant.revocationEpoch()
                        );
                    }

                    if (grant.version() != command.expectedVersion()) {
                        throw new GrantVersionConflict();
                    }

                    java.time.Instant now = clock.instant();
                    long epoch = tx.incrementAuthorizationEpoch(
                            command.resourceId()
                    );

                    Grant revoked = grant.revoke(
                            actor.id(),
                            command.reasonCode(),
                            now,
                            epoch
                    );

                    tx.save(revoked);

                    String eventId =
                            revoked.id() + ":" + revoked.version();

                    tx.appendOutbox(
                            new GrantRevokedEvent(
                                    eventId,
                                    revoked.tenantId(),
                                    revoked.resourceId(),
                                    revoked.id(),
                                    revoked.version(),
                                    epoch,
                                    now
                            )
                    );

                    return RevocationReceipt.writeCommitted(
                            revoked.id(),
                            revoked.version(),
                            now,
                            epoch
                    );
                }
        );
    }
}
~~~

Conditions for interpreting the example accurately:

- VerifiedActor comes from the authentication layer and is not built directly from client-asserted data.
- Command specifies valid resourceId, grantId, expectedVersion, and reason code.
- inResourceTransaction returns success only after the transaction has committed.
- Resource-scope locking and reading the authority view must be followed by all related modification paths; method names alone do not create that mechanism.
- Grant.revoke produces REVOKED status, increments version, and preserves grant ID. Never reuse old versions.
- Saving the grant, incrementing epoch, and writing outbox must succeed together or roll back together.
- eventId has a uniqueness constraint in outbox to prevent emitting duplicate business events for the same version.
- writeCommitted confirms only durable change persistence. It does not claim every PEP and token is synchronized.

In the retry branch for an already REVOKED grant, the method returns information from the stored revocation. It does not overwrite revokedAt with the retry time or needlessly increment epoch. The caller still must hold sufficient permission to receive that outcome.

If the client loses connection after commit, it can retry and receive the matching result. Do not infer the first attempt failed merely because the client saw no response.

The example handles the entire grant. To narrow only certain actions, a command and policy with dedicated semantics are needed; do not flip the entire grant to REVOKED and assume read still exists inside that same grant.

## 10. Three Strategies for Invalidating Child Grants

### 10.1. Check the Chain at Usage Time

Each time dg-102 is used, the evaluator verifies dg-102, dg-101, and the root authority basis. If dg-101 is REVOKED, that path lacks sufficient grounds.

The advantage is not having to wait to edit every child grant before invalidating the permission path. The cost is reading and evaluating dependencies with suitable freshness.

Illustrative flow:

~~~text
load leaf under accepted snapshot
-> verify recipient, resource, and action
-> traverse parent under same data contract
-> block if any mandatory grant is REVOKED, expired, or missing
-> check authority basis and global conditions
-> return Permit only for a valid path
~~~

A missing parent due to a read error must not be treated as “no parent needed”. Cycles or hitting traversal limits also must never make a permission path valid.

### 10.2. Invalidate Materialized Derived Permissions

The system can maintain an index from parent grant to child grants or generated permission edges. When revoking a parent, a job marks dependencies invalid.

This helps with permission lists, search, and query optimization, yet requires handling:

- A parent grant with a very large number of children.
- Child grants created concurrently with revocation.
- Tasks interrupted mid-way.
- Consumers processing duplicates or out of order.
- Recipients holding another permission source.
- Materialized permissions residing across multiple stores.

If blocking occurs only after every child row finishes updating, job processing lag becomes part of effective revocation time.

### 10.3. Combine Blocking at the Source with Background Updates

A hybrid design invalidates the source grant first, requires PEPs to check a sufficiently fresh source or epoch, and updates materialized copies in the background.

The decisive condition is that PEPs must not continue treating a materialized reader edge as independent proof. Without corresponding dependency checks or barriers, “revoked at source” still fails to block that access path.

Background tasks finish display state and data optimization. They must never become a forgotten step in a promise that revocation has already taken effect.

## 11. Concurrency Between Creating a Child Grant and Revoking a Parent Grant

Two commands can execute concurrently:

~~~text
Command A: Minh creates dg-102 from dg-101.
Command B: Lan revokes dg-101.
~~~

A flawed implementation:

~~~text
A1: Read dg-101 ACTIVE.
B1: Mark dg-101 REVOKED.
B2: Scan existing child grants, does not see dg-102 yet.
A2: Write dg-102 ACTIVE.
~~~

If the system relies only on B2's scan, dg-102 slips through.

Depending on the storage model, this can be solved by:

- Child creation and parent revocation both honoring locking or source-version checks at commit.
- Always evaluating child grants together with parent at use time, so newly written children cannot bypass an invalidated parent.
- Consumers tracking changes via revisions and running reconciliation to detect late-created dependencies.
- Source barriers invalidating any decisions based on stale sources.

In the dependent model, it is not strictly necessary to guarantee “an ACTIVE child record never exists under a REVOKED parent” at every instant. What is mandatory is that such a record never becomes a valid permission path. Still, misleading stored states should be synchronized and explained accurately in the UI.

If grant data spans multiple systems, identify which system determines validity. Reading parent from a new store while using an independent reader permission in an old store can render all parent concurrency checks pointless.

## 12. Stale Permission Data Can Leak New Content

Suppose:

~~~text
09:00:00  Minh still has permission to read the report.
09:01:00  Lan revokes dg-101.
09:01:05  Lan adds new sensitive information to the report.
09:01:06  PEP reads permissions from pre-09:01 cache and returns the new report.
~~~

The issue is not merely the UI still showing a read button. A stale decision was used to serve content produced after permission was revoked.

Bind permission freshness to resource-related changes. If new content requires checking permissions at least after a revocation milestone, the PEP must use data meeting that milestone or refuse serving via the current check path.

One product example is [SpiceDB's consistency mechanism](https://authzed.com/docs/spicedb/concepts/consistency): ZedToken represents a data point in time, and at_least_as_fresh requires checking with data no older than that point. This token is an opaque value per product contract; do not compare strings as sequence numbers or treat it as an authorization-granting token.

That example does not require every system to use SpiceDB. With other stores, use custom revisions or coordination, provided you can prove the relationship between permission changes, content, and enforcement decisions.

Returning a revision solely in the response to the person who clicked revoke does not protect every other client. Minh will not necessarily send the new revision themselves. The server needs a way to set and enforce freshness requirements across all relevant read paths.

Fixed snapshots also have limits: an old snapshot can help paginate consistently over a data view, yet does not satisfy seeing a newer revocation.

## 13. Caches: Indirect Dependencies Must Also Be Invalidated

A decision “An can read report-42 via dg-102” depends at least on dg-102, dg-101, the root authority basis, and global conditions.

If a cache key contains only:

~~~text
user:an + document:report-42 + read
~~~

then revoking dg-101 does not change the key automatically.

Mechanisms can be designed such as:

| Mechanism | Usage in Example | Limitation |
|---|---|---|
| Dependency-aware cache | Track grantIds and versions used in the decision | Must invalidate every dependency |
| Per-resource epoch | Decision tied to report-42's authorization epoch | PEP must obtain a sufficiently fresh epoch |
| Bounded TTL | Do not retain Permit longer than allowed | Accepts a stale-permission window without other mechanisms |
| Revocation notifications | Consumer deletes or marks related caches | Has lag, errors, and duplicate events |
| Fresh permission reads | Bypass cached results not meeting required milestone | Requires data store support and error handling |

A stale Deny cache usually harms usability after re-granting permissions. A stale Permit cache harms access blocking after revocation. Both need lifecycle consideration, yet never fix a stale Deny by resurrecting a REVOKED grant.

Never use cache memory as the sole store of revocation state. Cache loss or restarts must not turn old grants back into ACTIVE.

When consumers update caches, preserve versioning rules. A late-arriving ACTIVE event must not override a newer REVOKED event. To re-grant, use a valid administrative change and a new permission source or policy-permitted state transition.

## 14. Tokens, Sessions, and Download URLs Are Separate Access Capabilities

A revoked ReBAC grant does not automatically invalidate every kind of issued credential.

### 14.1. Access Tokens and Refresh Tokens

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) specifies OAuth token revocation and acknowledges propagation lag may exist. Invalidating related tokens depends on policy and authorization server support. Looking solely at HTTP 200 from that endpoint does not let you conclude every resource server has blocked a business grant in ReBAC.

In the application, determine whether a token only identifies the user or carries capability to access a resource itself. If every request still checks current grants, the grant can be blocked even while the user-identifying token remains valid.

If a resource server verifies only signature, audience, and exp of a permission-bearing token, status changes in the grant store are not automatically seen. Design explicit status checks, permission versions, or acceptance time bounds.

Revoking a refresh token can stop obtaining new tokens per the server's contract. Never assume all already-issued access tokens are immediately rejected by every backend.

### 14.2. Token Exchange

[RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html) notes that token exchange does not automatically create tight lifecycle coupling between input and output tokens; propagating revocation events is up to the implementation.

If a service exchanges Minh's token for a token for another backend, the system must retain necessary ties to dg-101 or a separately managed permission. Otherwise, the token chain can outlive the delegation the product intended to terminate.

### 14.3. Login Sessions and Long-Lived Connections

An active authentication session does not mean every delegated permission remains active. WebSockets, streams, or interactive connections may need event-driven, periodic, or per-unit re-checks.

Terminating one browser session does not automatically terminate other device sessions, background jobs, or workload connections.

### 14.4. Signed URLs and Exported Copies

If before revocation, Minh received a download URL usable directly at the object store, the API is no longer on the download path. Design expiration or invalidation at the exact place controlling the URL.

Short-lived URLs limit the usage window, not instantaneous revocation. An already-downloaded CSV is released data, no longer merely a permission decision in the system.

## 15. Handling In-Flight Requests at Revocation Time

A request might already have passed authorization before revocation time:

~~~text
T0: Minh receives Permit to update a comment.
T1: Lan revokes the grant.
T2: Minh's request prepares to commit.
~~~

The system must explicitly choose behavior for this request.

**Allow accepted operations to complete:** permission is evaluated at a defined point, such as transaction start. Revocation blocks new operations without canceling operations already past that point.

**Re-check before effect:** the operation must check new status or epoch before commit. If permission changed, stop or re-evaluate.

**Active cancellation:** certain jobs or connections must receive a cancellation signal upon revocation. Define latency, checkpoints, and cancellation limits.

Never describe an independent re-check as an absolute guarantee if a gap still exists before commit. To strictly order revoke and data update, both operations must coordinate via transactions, locking, or an equivalent protocol.

For instance, when grants and business data share the same database, writes can check epoch under the same synchronization mechanism used by revoke. This mechanism holds only if every write path strictly follows it.

For payments or external system calls, a database transaction does not pull external side effects into the same atomic boundary. Define when the action is accepted and how cancellations or compensations are handled. Revoking permission does not automatically refund money or reverse an already-sent notification.

For reads with long outputs, checking before emitting each chunk or at checkpoints may be necessary. A cancel signal arriving after part of the data was sent cannot retrieve that part.

## 16. Background Jobs and Derived Access Capabilities

Delegation is often used to initiate work executed later. If a job keeps an authorized=true flag forever from creation time, the grant may be revoked while the job keeps using the workload's permissions to continue.

Identify the milestones:

~~~text
User requests job
-> job sits in queue
-> worker starts
-> worker reads data
-> worker publishes output
-> user downloads output
~~~

At each milestone, define whether permissions are checked against the current grant or a separately granted task-execution permission.

A grant-dependent design can:

- Bind the job to grantId and the requester's permission source.
- Re-evaluate when starting processing.
- Use checkpoints to stop between data chunks.
- Refuse publishing the output file if download permission is gone.
- Mark the job canceled due to revoked permission rather than reporting a generic network error.

If the product wants the job to continue after the source grant is revoked, grant a task permission with its own scope and lifecycle. This is a semantic change, not a queue performance optimization.

Revocation event handlers must address completed jobs, running jobs, and queued jobs per contract. A cancel message might not arrive on time; workers still need appropriate checks before significant side effects.

Do not delete someone else's valid output file just because one grant was revoked. Results may have multiple authorized downloaders or belong to a separate retention workflow. Revoking download permission and deleting data are two operations needing distinct authorities.

## 17. System Recovery Must Not Resurrect Revoked Permissions

After an incident, the system might restore grants from a backup older than revocation time. Simply loading the grant table and marking the service ready could flip dg-101 back to ACTIVE.

Recovery workflows must address permission data, revocation markers, outbox, consumer offsets, and materialized data.

Scenarios to handle:

| Scenario | Risk | Required Control |
|---|---|---|
| Restore old grant backup | REVOKED grant returns to ACTIVE | Reconcile or replay revocation history before serving |
| Cache restored from snapshot | Stale Permit continues being used | Check epoch or purge caches lacking freshness proof |
| Consumer rewinds to old offset | Old events reprocessed | Per-entity idempotency and versioning |
| Consumer misses events | A materialized copy stays un-updated | Reconcile against authoritative source |
| Bulk revocation job fails mid-way | Part of grants stay active | Persist durable progress and resume exact scope |

An old event describing an ACTIVE grant must never resurrect a grant that has newer REVOKED proof. Revocation tombstones and archived history must remain long enough to cover the system's replay and recovery windows.

Nor can you promise to keep all evidence forever. Retention periods, data deletion requirements, and recovery capabilities must be designed together. If history is insufficient to verify permission state after recovery, complete reconciliation or restrict serving per defined policy.

## 18. Auditing and Proof of Revocation Effectiveness

Distinguish administrative events from enforcement outcomes.

~~~json
{
  "event": "delegation_revocation_committed",
  "eventId": "dg-101:8",
  "grantId": "dg-101",
  "grantVersion": 8,
  "tenantId": "acme",
  "resource": "document:report-42",
  "revokedBy": "user:lan",
  "reasonCode": "SHARING_ENDED",
  "authorizationEpoch": 51,
  "committedAt": "2026-11-26T03:15:00Z"
}
~~~

This event confirms the grant was recorded as revoked per contract. It does not prove every client has been disconnected.

A post-revocation check result might log:

~~~json
{
  "event": "delegated_access_checked",
  "requestId": "req-902",
  "actor": "user:an",
  "resource": "document:report-42",
  "action": "document:read",
  "selectedGrant": "dg-102",
  "pathResult": "INVALID",
  "reasonCode": "ANCESTOR_REVOKED",
  "invalidatingGrant": "dg-101",
  "observedAuthorizationEpoch": 51
}
~~~

If An is allowed via dg-103, the overall permission outcome can still be Permit. Record the exact permission source used; never report “revocation was ignored” merely because another path is valid.

Meaningful operational metrics include:

- Latency from commit until mandatory PEPs meet the new milestone.
- Number of unpublished outbox events and age of oldest event.
- Consumer lag and processing error count.
- Count of PEPs unable to check with required freshness.
- Count of jobs or connections stopped because grants became invalid.
- Count of materialized permissions mismatched with authoritative source during reconciliation.

Do not attach arbitrary grantId, userId, or resourceId values as metric labels if that creates unbounded cardinality. Those identifiers fit logs or traces with access-controlled querying.

Proof of effectiveness must come from real execution paths—for example, requests after the commit milestone failing to retrieve data via dg-102. A consumer receiving an event does not prove the PEP used the new state.

## 19. Revocation Test Matrix

| Scenario | Result to Verify |
|---|---|
| Revoke an ACTIVE grant | Writes REVOKED, increments version, stores revocation source |
| Retry same grant | Idempotent result per contract, no spurious revocations |
| Under-authorized caller | Does not edit grant or leak out-of-scope metadata |
| Revoke across different tenant | Blocked by server-verified identity and scope |
| Parent grant revoked | Permission path via child grant becomes invalid |
| Another independent grant exists | Preserves access via remaining valid source |
| Remove comment only | comment loses validity; read handled per scope-change design |
| Child grant created concurrently | No permission path escapes parent revocation |
| Outbox not yet published | Commit state preserved; retries and monitoring active |
| Duplicate or out-of-order events | Never resurrects old ACTIVE or overwrites newer version |
| PEP has stale Permit cache | Meets access path's freshness bound |
| Document updated after revocation | De-authorized user does not receive new content via stale decision |
| Token still unexpired | Behavior matches published grant-checking mechanism |
| Job sitting in queue | Re-checks or uses separate task permission per contract |
| Request already passed permission check | Follows in-flight request policy |
| Issued download URL | Remaining validity matches storage-side controls |
| Restore from old backup | Does not auto-restore revoked permissions |
| Permission store stale or failing | Does not use stale Permit outside allowed bounds |

For concurrency tests, control step ordering using barriers or synchronization primitives in the test. Simply firing many random requests can miss the exact gap between checking parent and writing child.

For validity-timing tests, use a controllable clock and observe revisions or epochs. Waiting a fixed duration and checking once easily makes tests flaky and fails to pinpoint at which milestone the system violated the contract.

For integration tests, go through the exact PEP, caches, and data paths real users use. Querying the grant table directly verifies storage only.

## 20. Analyzing an Ineffective Revocation Case

Suppose the owner revoked Minh's permissions, yet An can still download the document via a data export job.

Analysis can proceed through these questions:

1. Does An have another independent permission source besides Minh's child grant?
2. Which grant and action is the job using?
3. At which version did the parent record commit REVOKED?
4. At which revision or epoch was the job's decision evaluated?
5. Did the job check the parent or look only at a materialized reader edge?
6. Is a workload token being used in place of the requester's full permissions?
7. Was the output file generated before or after revocation, and where is download permission checked?
8. Did the revocation API promise durable commit, bounded propagation, or canceling in-flight work?

If the job only stored authorized=true at creation time, fixing the UI or speeding up share-list updates will not close that access path.

A fix under the dependent model binds the job to the grant and permission source, re-checks at required checkpoints, enforces sufficiently fresh permission data, and separately protects output download permission. Afterward, tests must prove the exact path the job used can no longer use the revoked grant.

Never apply a command wiping all of An's permissions just to make a test pass when the requirement was solely revoking Minh's chain. That can mask bugs and break independently granted permissions.

## 21. Knowledge Self-Check

**Does a grant marked REVOKED in the database mean revocation is complete everywhere?**

No. Consider caches, replicas, tokens, materialized permissions, and execution paths under the system's timing contract.

**When revoking a parent grant, must all child records be deleted immediately?**

Not necessarily. Access can be blocked via sufficiently fresh dependency checks and child data synchronized later. However, if PEPs rely solely on materialized child permissions, updating only the source is insufficient.

**Why might a recipient still read after a grant is revoked?**

They may still hold an independent permission source. Distinguish revoking one permission source from an overall access ban.

**What does transactional outbox solve?**

It persists changes and the intent to emit events durably in the same transaction. It does not guarantee consumers update instantaneously.

**Can expiresAt alone replace revocation?**

Only if the product accepts permissions persisting until expiration. Early revocation requires another mechanism on the execution path.

**What must be watched when re-granting after revocation?**

Re-granting must be an authorized action with clear history. Never let caches, stale events, or backup restores accidentally resurrect grants.

## 22. Principles to Uphold

Accurate revocation requires knowing which permission source is terminated and which permissions depend on it. Along a chain, every mandatory link must be valid; across independent paths, the system must preserve policy semantics.

Timing commitments must tie to enforcement points. Committing state, emitting events, updating caches, and blocking operations are distinct milestones that must be coordinated and measured.

Tokens, workloads, background jobs, download URLs, and in-flight requests can all continue carrying access capabilities. Each path needs a clear contract for freshness, re-checking, and cancellation.

Proof that revocation is complete is the right behavior across all operations within committed scope, without mistakenly deleting still-valid permission sources.

## References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation mechanism and notes on propagation and related tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): limits on lifecycle coupling between input and output tokens.
- [AuthZed — Consistency in SpiceDB](https://authzed.com/docs/spicedb/concepts/consistency): example of data timestamps and freshness requirements during permission checks.
