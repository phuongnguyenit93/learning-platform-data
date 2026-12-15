# ReBAC

## 1. Which authorization problem does ReBAC solve?

ReBAC stands for **Relationship-Based Access Control**. Instead of asking only what role a user holds, the system evaluates relationships among subjects, resources, and related objects to decide permissions.

For example, in a document system:

- Lan is the owner of document D.
- Minh is a member of group G.
- Group G is shared view permission on folder F.
- Document D resides inside folder F.
- Minh can view D through group membership and inheritance from the folder.

The key point is not merely having any path in the graph. Only relationship types, directions, and combinations **permitted by policy** create permissions.

In the **Authorization requirements** chapter, learning ReBAC should lead to writing clear specifications: who gets access, through which relationships, within which tenant, who may alter relationships, and when permissions lose effect. The goal is linking this model to risks, enforcement architecture, logging, and test criteria.

A requirement saying “permissions by groups and folders” is insufficient. It fails to define whether permissions traverse nested groups, whether folder owners may share child documents, whether blocks override ownership, or whether removing one relationship truly revokes access or leaves other paths intact.

## 2. Distinguishing ReBAC from roles and attributes

| Approach | Primary question | Example | What must be specified |
|---|---|---|---|
| RBAC – Role-Based | Which roles does the subject hold? | User holds the editor role | Which scopes the role covers, and which actions it contains? |
| ABAC – Attribute-Based | Which attributes satisfy conditions? | Same tenant, document unlocked, auth fresh enough | Where attributes come from, and are they still fresh? |
| ReBAC – Relationship-Based | Which valid relationships does the subject have with the resource? | Member of group shared on folder containing document | Which relationships, how many hops, and how does inheritance work? |

All three can combine. In a ReBAC decision, the system may still require an active account, matching tenant, unlocked document, and session meeting authentication strength.

Authentication provides only trusted identity for the decision. Logged-in users or those completing MFA do not necessarily have permission-granting relationships with a specific document.

ReBAC also does not mandate a graph database. Relationships can live in tables, specialized services, or other structures. What defines the model is relationship semantics and evaluation, not storage technology names.

## 3. Core concepts

### 3.1. Subject, object, and relationship tuples

One way to represent relationships is a triple:

```text
(object, relation, subject)
```

Example:

```text
(document:D, owner, user:lan)
(group:G, member, user:minh)
(folder:F, viewer, group:G#member)
(document:D, parent, folder:F)
```

Where:

- **Object:** entity receiving the relationship, such as a document, group, or folder.
- **Relation:** defined relationship type, such as `owner`, `member`, `viewer`, or `parent`.
- **Subject:** linked subject or entity; depending on relation type, this may be a user, a subject set, or a parent folder.

The tuple `folder:F viewer group:G#member` does not mean group G is a user. It expresses that the set of members of group G is included in F's viewer relation.

This notation illustrates concepts, not mandatory syntax of a specific product.

### 3.2. Subject sets

`group:G#member` is a **subject set**: all users currently belonging to G's `member` relation per policy.

If G contains a subgroup H, the member set can expand through H, but only if the schema allows nesting and evaluation rules define it clearly.

A subject set is not necessarily a static user list copied at share time. If policy uses current membership, newcomers to the group gain access and departing members lose access without editing every individual document.

This is ReBAC's operational benefit, and also why editing membership relations must be protected.

### 3.3. Direct relationships and derived permissions

Distinguish:

- **Direct relationship:** a fact stored or supplied by an authoritative source, such as Lan being owner of D.
- **Derived permission:** an outcome computed from policy and relationships, such as Minh gaining read on D via group and parent folder.

Do not let clients directly write “Minh has read” if read is purely a computed permission. Editing source relationships and evaluating permissions must have distinct contracts.

### 3.4. Typed and directed graphs

An illustrative graph:

```mermaid
flowchart LR
    M["User Minh"] -->|"member"| G["Group G"]
    G -->|"member set granted viewer"| F["Folder F"]
    D["Document D"] -->|"parent"| F
    L["User Lan"] -->|"owner"| D
```

Diagrams help show business links; arrow directions in drawings do not replace tuple definitions. The server must use one consistent convention to avoid inverting inheritance direction.

Having parent F does not automatically let a document's owner read all other documents inside F. Permissions flow from parent down to child only when policy defines it; never infer backward to grant broader access.

## 4. Building a sample model before writing requirements

This lesson uses a multi-tenant document management application. A tenant is an organizational scope requiring data and permission isolation.

### 4.1. Object types and constraints

| Type | Sample relations | Constraints in the example |
|---|---|---|
| `tenant` | `active_member` → `user` | Only active members are eligible for document permissions |
| `group` | `member` → `user` or `group#member` | Nested groups within same tenant, acyclic |
| `folder` | `owner` → `user`; `viewer`/`editor`/`blocked` → `user` or `group#member`; `parent` → `folder` | Each folder has at most one parent; root folders have no parent |
| `document` | `owner` → `user`; `viewer`/`editor`/`blocked` → `user` or `group#member`; `parent` → `folder` | Each document has exactly one parent folder |

In the example, every document or folder has a direct owner. Group, folder, and document relationships must stay within the same tenant. One person may belong to multiple tenants, yet permissions in one tenant do not carry over to another.

IDs must accurately identify type and scope. If two tenants both have local ID “D-1,” storing keys or caches solely by “D-1” risks mixing permissions.

Type constraints are security controls. For instance, disallow writing `document:D parent user:minh` or linking a folder in tenant A to a parent in tenant B.

### 4.2. Union, intersection, and exclusion

Treat relations as sets of users:

- **Union:** granted by at least one allow source.
- **Intersection:** must satisfy conditions simultaneously.
- **Exclusion:** remove users belonging to blocked sets.

```text
candidates_read(r)
    = owner(r)
      ∪ editor(r)
      ∪ viewer(r)
      ∪ inherited_read_from_parent(r)

effective_blocked(r)
    = blocked(r)
      ∪ inherited_blocked_from_parent(r)

read(r)
    = (candidates_read(r) ∩ active_member(tenant(r)))
      \ effective_blocked(r)
```

The `\` symbol denotes set difference. For root folders, inherited sets from parent are empty.

Edit permission in the example:

```text
edit(r)
    = ((owner(r) ∪ editor(r) ∪ inherited_edit_from_parent(r))
       ∩ active_member(tenant(r)))
      \ effective_blocked(r)
```

Share permission:

```text
share(r)
    = (owner(r) ∩ active_member(tenant(r)))
      \ effective_blocked(r)
```

Thus:

- Editors can read and edit per policy.
- Viewers have only read permission.
- Parent read and edit permissions inherit down to children.
- Share permission does not auto-inherit from parent in this model.
- Blocking at a folder applies down to child objects.
- Blocking takes effect even if the user is owner or direct viewer.

This is the example's policy, not mandatory semantics for every ReBAC system. Another product might allow breaking inheritance or letting editors share, provided it is specified clearly and tested accordingly.

### 4.3. Why define inherited blocks separately?

Suppose Minh is blocked on F yet holds direct viewer on document D inside F.

If you only define “permissions from F do not flow down to Minh,” D's direct viewer might still allow access. In this example, the business requirement is that ancestor blocks override direct child grants, so `effective_blocked` must be computed at D and excluded from the final result.

Finding a single allow path is insufficient to conclude allow when policy still has block, tenant, or account-state conditions yet to be evaluated.

## 5. Tracing a concrete decision

Suppose we have:

```text
(tenant:A, active_member, user:minh)
(group:G, member, user:minh)
(folder:F, viewer, group:G#member)
(document:D, parent, folder:F)
(document:D, owner, user:lan)
```

D and F both belong to tenant A; no relevant `blocked` relations exist.

When checking whether Minh can read D:

1. Verify Minh is the session subject; do not treat self-declared user ID as identity.
2. Confirm D and related relationships belong to tenant A.
3. Check Minh is an active member of A.
4. Compute F's viewers through G's member set.
5. Apply F's read permission to D via `parent`.
6. Check direct and inherited blocked sets.
7. Return allow along with obligations such as field restrictions or audit logging if policy requires.

If G membership is removed, that allow path vanishes. However, the final result still depends on other paths. If Minh is also a direct viewer of D, Minh can still read D.

Distinguish two different requirements:

> Deleting group G membership must eliminate the effect of that relationship.

and:

> Minh must lose all read permissions on D.

The second requirement may demand revoking multiple relationships or adding a block per policy. Never report “fully revoked” just because one edge was deleted.

## 6. Threats to bring into specifications

| Risk | How it occurs | Requirement to derive |
|---|---|---|
| R-01: Cross-tenant bypass | Writing share or parent edges linking two tenants | Validate types and tenants on both ends of every relation |
| R-02: Self-granting permissions | Caller lacking share writes viewer/editor for self | Server-side authorization on tuple write operations |
| R-03: Escalation via groups | Membership-only manager adds self to privileged group | Define group management authority and derived grant limits |
| R-04: Overly broad inheritance | Moving document into a broadly shared folder without proper rights | Check permissions at source, target, and sharing impact |
| R-05: Ignoring blocks | Finding an allow path and stopping before checking `blocked` | Fully evaluate intersections and exclusions |
| R-06: Revoked permissions still active | Slow cache or graph replica updates | Commit to freshness and revocation deadlines |
| R-07: Complexity abuse | Creating cycles or overly deep group chains | Cap structural limits and evaluation budgets |
| R-08: Leakage via lists | Check API works but search/list/count omits permission filters | Same permission semantics across all access paths |
| R-09: New data paired with old permissions | Content sensitivity changed yet evaluated against pre-change relation snapshot | Coordinate data versions and relationship snapshots |
| R-10: Spoofed context relations | Client sends unverified “is group member” claim | Use only authoritative sources and verified evidence |
| R-11: Overly broad service identity | Worker exports all data instead of requester's scope | Bound delegation and re-check permissions |
| R-12: Exposing the permission graph | API returns derivation paths or sensitive group lists | Authorize viewing and explaining relationships separately |

The permission graph itself is an asset needing protection. It can expose org structure, secret projects, who holds access to documents, and privileged accounts.

## 7. Specifying writing, editing, and deleting relationships

### 7.1. Who may alter permission-granting sources?

Every relationship write must be authorized as a sensitive action.

| Operation | What to verify in the example |
|---|---|
| Add viewer/editor to document | Caller has `share` on document, valid recipient, same tenant |
| Add person to group | Caller has authority to manage that group within delegation limits |
| Nest group H into G | Valid types, same tenant, acyclic, within depth limit |
| Move document to another folder | Sufficient move rights at source and target; same tenant; handle inheritance changes |
| Transfer ownership | Holds dedicated transfer or `share` right per policy; valid recipient |
| Add/remove blocked | Holds separately defined block-control authority |
| Remove tenant member | Proper authority; revoke membership and derived rights within time limit |

Holding content `edit` permission does not imply permission to edit tuples. Holding authority to manage a group also does not permit changing a document's `parent` relation.

Permission to edit grant sources must avoid self-bootstrapping loops. Never let a caller submit a batch containing “grant me share” and “use newly granted share to grant editor” when the initial share grant lacked authority.

### 7.2. Moving resources alters permissions

Moving D from F to H can:

- Lose permissions inherited from F.
- Gain permissions inherited from H.
- Gain or lose ancestor blocks.
- Retain direct share relations if policy allows.
- Alter access for many users without modifying D's viewers.

Sample requirement:

> The server may move a document within the same tenant only when the caller holds move-management permission on the document, may act on the source folder, and may add documents to the target folder. Updating `parent` and applying new permission conditions must execute under the specified consistency mechanism. No intermediate state may unintentionally permit both old and new scopes.

If the UI warns about sharing changes, warnings aid user decisions but never replace server-side permission checks.

### 7.3. Atomicity, idempotency, and deletion

Changes to multiple related tuples need defined atomicity. For example, transferring owner should not leave an ownerless window or grant both parties simultaneously longer than policy allows.

Retries need stable semantics. Re-adding the same relation can typically be idempotent; transferring ownership or triggering external effects needs transactions and proper operation IDs.

Deleting a group or folder must define how referencing relations and child resources are handled. Never reuse IDs in a way that causes old relationships to attach automatically to unrelated new objects.

## 8. Freshness, consistency, and permission revocation

### 8.1. A decision depends on multiple version types

Reading D can depend on:

- Policy version defining `read`.
- `viewer`/`editor`/`owner` tuples on D.
- `parent` and ancestor folders.
- Membership across nested groups.
- Tenant membership.
- `blocked` relations and account status.
- Additional conditions like document state or auth strength.

Do not refresh only D's tuples while reusing stale group membership without proper consistency guarantees.

If a decision mixes “pre-revocation” and “post-revocation” snapshots, the system could synthesize a permission path that never existed in any valid state. Specifications must state consistency levels, snapshot acquisition, or version checks rather than merely saying “data is eventually consistent.”

### 8.2. Revocation requirements with measurable deadlines

Sample requirement:

> Within 60 seconds after a relationship revocation command is successfully committed at the authoritative source, all in-scope enforcement points must stop using the revoked relationship to grant permissions. Other still-valid grants continue to be evaluated per policy.

Define start mark, checkpoints, caches, replicas, workers, and download paths in scope. A 5-second average sync does not prove every point satisfies the 60-second maximum.

If the goal is “user can no longer access the resource,” inspect all allow paths or apply an approved block mechanism. Deleting one path does not equate to revoking all permissions.

For especially sensitive actions, require fresh checks immediately after changes or at commit time rather than accepting a 60-second window. Describe both commitment levels separately.

### 8.3. New data must not be served under old permissions

Suppose F was once shared with all of group G. Later the owner moves D into restricted folder H and updates sensitive content. If the content service serves the new revision while the permission checker still sees D inside F, G members could read unintended content.

One way to specify this:

> Resources must carry the minimum permission revision required to serve that data version. Enforcement points must not use relationship snapshots older than the mandatory mark; if a sufficiently fresh revision cannot be read, wait within budget or deny in a controlled manner.

This revision must come from the server or verified evidence. Clients must not self-request an old revision to bypass revocation.

If changes span two separate stores, local transactions in one store do not guarantee system-wide consistency. Outboxes, version fences, restricted transitional states, or other coordination mechanisms may be required. Designs must prove data is not released before corresponding permission conditions take effect.

### 8.4. Caches must be dependency-aware

A cached result like “Minh can read D” can become invalid when Minh leaves group G, even though D's direct tuples did not change.

Keys and invalidation rules must account for:

- Subject and tenant.
- Action and resource type.
- Policy version.
- Versions or freshness marks of relevant relationships.
- Context conditions and evidence expiration if any.
- Changes to groups, parents, and blocks.

It is unnecessary to list every edge in the cache key; versions, dependency indexes, or other mechanisms can be used. Yet TTLs and invalidation must satisfy revocation requirements in worst-case scenarios, not only when every update notification arrives on time.

Stale deny caches primarily delay newly granted access; stale allow caches delay revocation. Both need appropriate usability and safety commitments.

## 9. Structural limits and evaluation cost

### 9.1. Nested groups and cycles

Example application limits:

- No cycles in nested group relationships.
- Maximum 5 consecutive group-to-group edges on one membership path.
- Maximum 20 parent edges from folder to root.
- Each document has one parent; each folder has at most one parent.

These are hypothetical specification parameters, not universal ReBAC limits.

Cycle and depth checks must be safe under concurrent updates. Two requests adding G into H and H into G could both pass checks if each looks only at state before the other commits.

Rules must be enforced at write time with an appropriate mechanism. If legacy data already violates limits, define controlled failure behavior and remediation procedures rather than silently dropping edges and granting permissions.

### 9.2. Evaluation budgets and indeterminate outcomes

Beyond depth, breadth, visited node counts, time, and dependency query budgets may be needed. All must fit real data and load.

Evaluation results should distinguish:

```text
ALLOW          All allow conditions and obligations proven.
DENY           Evaluated and policy does not permit.
INDETERMINATE  Insufficient data or evaluation did not complete.
```

If evaluation times out before finishing the `blocked` set, never treat “no block seen yet” as “not blocked.” INDETERMINATE must grant no permission and yield appropriate responses/alerts.

For pure positive-union expressions, one valid witness can suffice for that sub-part. Yet the final outcome must still satisfy every intersection, exclusion, tenant condition, and obligation. Do not apply a simple expression's short-circuiting to every policy.

## 10. Evaluation point and enforcement point in architecture

### 10.1. Sample check flow

- **PEP – Policy Enforcement Point:** enforces decisions, such as document API, file service, or worker.
- **PDP – Policy Decision Point:** evaluates policies and relationships.
- **Relationship store:** stores tuples and revision info per commitments.
- **Identity/context source:** provides subject, status, and trusted evidence.
- **Data store:** holds document content and metadata.

```mermaid
sequenceDiagram
    participant C as Client Application
    participant E as Document API
    participant R as ReBAC Evaluator
    participant G as Relationship Store
    participant D as Data Store
    C->>E: Request to read D
    E->>E: Verify identity and tenant
    E->>D: Metadata and required permission revision mark
    E->>R: check(subject, read, D, trusted context)
    R->>G: Read sufficiently fresh relationships
    G-->>R: Tuples and revision
    R->>R: Compute allow, membership, and block sets
    R-->>E: Decision, revision, obligations
    E->>E: Enforce obligations and verify data mark
    E->>D: Fetch content version permitted to serve
    E-->>C: Content within permitted scope
```

Components can live in the same application. Splitting into multiple services is useful only when requirements warrant it, not a prerequisite for ReBAC.

### 10.2. Pseudocode at the enforcement point

```text
function readDocument(request):
    subject = authenticate(request)
    require(subject is valid)

    tenant = resolveTrustedTenantContext(subject, request.tenantReference)
    metadata = loadInternalMetadata(tenant, request.documentId)
    if metadata is absent:
        return responseWithoutUnnecessaryExistenceDisclosure()

    minimumRevision = trustedMinimumRevisionFor(
        subject, tenant, metadata
    )

    result = rebac.check(
        subject = subject.id,
        action = "document.read",
        resource = metadata.typedResourceId,
        tenant = tenant.id,
        minimumRevision = minimumRevision,
        trustedContext = verifiedContext(subject, request)
    )

    if result.decision == INDETERMINATE:
        return controlledServiceFailure()

    if result.decision != ALLOW:
        return accessDeniedWithoutSensitiveDetails()

    if not canEnforce(result.obligations):
        return controlledServiceFailure()

    # Must coordinate version/permission checks with reading data.
    # If metadata or permission mark changes, re-checking may be required.
    document = loadContentConsistentWithAuthorization(metadata, result)
    return authorizedProjection(document, result.obligations)
```

Pseudocode does not imply two separate reads are always safe. Real designs must prove how document or parent changes between steps are handled.

Do not return full graphs or derivation paths to clients just to explain errors. Permission-explanation features need their own authorization.

### 10.3. Contextual permission grants

Some systems combine relationships with temporary conditions like on-call shifts, support sessions, or sharing expiration.

When using contextual relations or attributes, specify:

- Which components have authority to assert them.
- How provenance and integrity are protected.
- Resource, user, and action scopes.
- Expiration, anti-replay, and revocation.
- Whether they may substitute for durable relationships.

Never accept `groupMember=true`, `tenantAdmin=true`, or browser-sent fake tuples as authoritative inputs.

## 11. Lists, searches, files, and background tasks

### 11.1. Checking one object is insufficient

Beyond “can Minh read D?”, products need to:

- List documents Minh can read.
- Search documents by keyword.
- Count or aggregate results.
- List who has access to a document.
- Create and download export files.

List APIs must have identical permission semantics to per-object checks under corresponding revisions and contexts. Every returned object must be permitted; counts, pages, and snippets must not disclose unauthorized data.

If lists rely on eventually consistent indexes, specify completeness and latency for new permissions to appear. Stale indexes must never be an excuse to return resources whose permissions were revoked. Re-checking before returning data may be necessary.

Do not let clients pick a broader tenant filter to bypass enforced scopes. Business filters combine with permitted scope rather than replacing it.

### 11.2. Listing who has permissions is a separate permission

A list of “who can read this document” can reveal group members, internal structures, and sensitive accounts. Holding content `read` does not automatically grant permission to inspect the entire sharing graph.

Specifications must define:

- Who may view direct recipients.
- Who may view expanded group members.
- Who may view derivation paths and ancestor relationships.
- Any count limits, pagination, and identity masking.
- Which response is returned when full enumeration is impossible.

### 11.3. Downloadable files and signed URLs

If an API checks ReBAC and returns a signed URL, that URL may stay usable until expiration even after relationships are revoked. Thus, revocation requirements must cover the actual download path.

Options include downloading via a permission-checking gateway, sufficiently short expirations combined with proper limits, or other invalidation mechanisms. Never claim compliance with a 60-second limit if issued URLs remain readable for 1 hour.

Never rely on “hard-to-guess object keys” instead of document and file authorization.

### 11.4. Workers acting on behalf of users

Export tasks must store requester and tenant context from trusted sources. Sample policy:

> Check permissions at task intake, before querying data, and before allowing result downloads. Every exported object must fall within permitted scope at the committed permission mark. Broad service-identity permissions must not replace the requester's permissions.

If a task holds independent system authority, specify it separately. Never assume every task continues unconditionally after the user leaves the organization.

## 12. Sample verifiable requirements set

The requirements below apply to the document model in this lesson. Time, depth, and performance parameters are design examples.

| ID | Requirement | Verification criteria |
|---|---|---|
| RB-01 | Only relationships matching schema types and subjects may be written | Cannot write `parent` pointing to a user or nonexistent relation |
| RB-02 | All group, parent, and sharing relations must respect tenant boundaries | Writing an edge from tenant A resource to tenant B group/folder is rejected, including via bulk APIs |
| RB-03 | Read/edit granted only to active tenant members and must exclude `effective_blocked` | Direct viewer who left tenant or is blocked on an ancestor cannot access |
| RB-04 | Share permission belongs only to valid owner and does not inherit in sample model | Editors or parent-inherited users cannot add viewers/editors |
| RB-05 | Writing relationships must check current authority before applying changes | Users cannot grant themselves owner/share and use it within the same request to open permissions |
| RB-06 | Nested groups are acyclic and do not exceed 5 group-to-group edges | Test below, at, and above limit; concurrent updates cannot create cycles |
| RB-07 | Folder tree is acyclic, each folder has at most one parent, and max depth 20 parent edges to root | Writing a second parent, self-parent, or linking to descendant is rejected |
| RB-08 | Inherited permissions follow only defined paths and actions | Folder viewer reads child documents without share; document owner cannot auto-read sibling documents |
| RB-09 | Moving documents checks source/target rights, same tenant, and applies new permissions consistently | No out-of-scope read window while parent and content change |
| RB-10 | Revoked relationships must stop granting permissions after at most 60 seconds across all in-scope points | Tokens, caches, replicas, workers, and download paths stop relying on old edges past limit |
| RB-11 | System must distinguish removing one path from losing all access | With direct viewer remaining, removing group membership still permits reading; when no valid path remains, deny |
| RB-12 | Content must be served with a permission snapshot meeting the server-determined minimum mark | Replicas lagging behind mandatory mark never leak new content under old permissions |
| RB-13 | Timeouts, budget overruns, or missing mandatory data must never yield ALLOW | Failure mid-calculation of `blocked` or membership causes controlled access failure |
| RB-14 | Lists/search/count must enforce matching permission scope and disclose no out-of-scope resources | Results, snippets, totals, and pagination reveal no unauthorized documents |
| RB-15 | Viewing graphs, explaining permissions, and listing authorized users require separate authority | Read-only users do not receive full group lists or derivation paths |
| RB-16 | Workers and file APIs must have enforcement points meeting the same revocation commitments | Revocation while task queued or URL active is handled per chosen policy |
| RB-17 | Adding/removing privileged relations and policy changes must have durable audits, actor, and versions | Can trace who changed which edge under which authority; no bearer tokens logged |
| RB-18 | Cached decisions must bind to full scope and be invalidated/age-bounded by dependencies | Group membership, `blocked`, or `parent` changes alter decisions within committed time |

RB-04 does not mean folder owners can never administer subtrees in any product. It expresses the example's restrictive policy; if inherited admin permissions are needed, create distinct actions and rules.

RB-10 measures the effect of the revoked relationship. To verify losing all access, test data must remove remaining allow paths or apply an active block.

RB-13 does not require identical responses for DENY and service errors. What is mandatory is never serving unauthorized data; error codes, retries, and alerts should reflect actual causes.

## 13. Risk – requirement – architecture traceability matrix

| Risk | Requirements | Enforcement components | Test evidence |
|---|---|---|---|
| R-01: Cross-tenant bypass | RB-01, RB-02, RB-03 | Tuple write API, schema, evaluator | Cross-tenant edges rejected; resources never returned |
| R-02: Self-granting permissions | RB-04, RB-05 | Sharing API, relation write policy | Direct API calls cannot bypass `share` |
| R-03: Escalation via groups | RB-05, RB-17 | Group management, derived grants | Group managers cannot add out-of-authority relations |
| R-04: Overly broad inheritance | RB-08, RB-09 | Resource move, inheritance policy | Post-move permissions match new tree without granting sibling access |
| R-05: Ignoring blocks | RB-03, RB-13 | `effective_blocked` calculation, PEP | User with viewer path yet blocked is still denied |
| R-06: Stale permissions | RB-10, RB-11, RB-18 | Caches, replicas, enforcement points | Measure post-revocation and verify alternate paths |
| R-07: Graph complexity cost | RB-06, RB-07, RB-13 | Write checks, evaluator | Cycles, depth, breadth, and timeouts |
| R-08: Leakage via lists | RB-14, RB-16 | Search/list/count, exports, files | No leakage via payload or metadata |
| R-09: Mixing content/permissions | RB-09, RB-12 | Data store, version fences | New content unreadable under stale snapshot |
| R-10: Spoofed context | RB-03, RB-05, RB-12 | Auth, attribute sources | Client-declared membership/revision fails to pass checks |
| R-11: Overly broad service rights | RB-16 | Workers and file service | Requester scope still bounds results |
| R-12: Graph exposure | RB-15, RB-17 | Explain API, audits, support tools | Derivation paths hidden from unauthorized users |

The matrix supports reviews across design, implementation, and testing. A requirement lacking an enforcement point or an access path lacking tests is a gap to resolve before acceptance.

## 14. Designing tests for permission graphs

### 14.1. Minimal purposeful dataset

Prepare:

- Two tenants A and B.
- Lan, Minh, an external-tenant user, and a disabled user.
- Group G containing Minh; group H nested into G.
- Two sibling folders and one multi-level folder branch.
- D as child document of F; E as document in another branch.
- One direct viewer grant and one group-based viewer grant for the same person.
- One direct block and one ancestor block.
- One deliberately delayed replica or cache.
- One queued export task and one issued file download link.

Datasets with just one user, one group, and one document fail to uncover inheritance bugs, cross-tenant leaks, and multi-path revocations.

### 14.2. Typical test cases

| Scenario | Operation | Expected outcome |
|---|---|---|
| Direct relation | Lan is owner of D and still `active_member` | Allows read/edit/share per model |
| Group membership | Minh in G, G is viewer of F, D inside F | Minh can read D |
| Nested groups | Minh in H, H is member of G | Permission expands within defined limits |
| Unidirectional relation | Owner of D requests reading sibling E in same folder | Does not gain E access merely from owning D |
| Action scope | Viewer of F calls edit/share API on D | Cannot edit/share from viewer alone |
| Direct block | Minh has viewer on D yet is blocked on D | Denied |
| Inherited block | Minh has direct viewer on D yet is blocked on F | Denied per `effective_blocked` |
| Leaving tenant | Retains viewer tuple yet loses `active_member` | Cannot read/edit/share |
| Removing one path | Remove G membership, direct viewer on D remains | Still reads via remaining valid path |
| Removing all paths | Remove both granting membership and direct viewer | Denied after committed window |
| Cross-tenant | Add group B as viewer on document A | Edge cannot be written; no permission granted |
| Unauthorized relation write | Editor adds viewer for someone else | API rejects, no new tuple |
| Cycle | G contains H, then add H contains G | Rejected |
| Concurrent cycle | Two competing transactions create a loop | Cannot commit cyclic state |
| Depth boundary | Create path at exact limit and one edge over | At limit succeeds; over limit rejected |
| Incomplete evaluation | Timeout before finishing all `blocked` checks | Never returns ALLOW |
| Move | Move D from F to H where permissions differ | Post-move permissions match policy with no intermediate leak |
| Stale replica | Read new content using lagging relationship store | Wait or fail controlledly; never use stale permissions |
| Lists | Search/count with out-of-scope documents present | Leaks no content, snippets, or counts |
| Explain permission | Read-only user calls explain or list subjects | Receives no sensitive graph |
| Background tasks | Revoke while export queued or before download | Cannot exceed scope via service identity |
| Reused IDs | Delete group then create another group | Old relationships do not auto-attach to new group |

Tests must deliberately vary one condition or group of conditions to see why decisions change. For policies with exclusions, include cases where both an allow path and a block path exist simultaneously.

### 14.3. Acceptance evidence

Collect at least:

- Decision and obligations at a specific policy version.
- Relationship version/revision mark used.
- Before/after state of tuples and resources.
- Actual returned content or write side effects that occurred.
- Revocation commit timestamp and timestamp when all in-scope PEPs stopped using old permissions.
- Results from multiple nodes or replicas if applicable.
- Audit logs of relationship changes and critical action executions.

Do not check only that the relationship-write API returned success. Prove read systems applied the change per commitment. Similarly, an error response does not prove no tuples or data were modified.

## 15. Logging, policy management, and operations

### 15.1. Auditing relationship changes

A change event should include:

```text
timestamp
actor_id
service_identity_if_any
tenant_id
operation
object_type
object_id
relation
subject_reference
authorization_reason_code
policy_version
relationship_revision
correlation_id
outcome
```

For batches, know which changes committed, which were rejected, and what atomicity applied. Do not log access tokens or secret context data.

Subject references and relationships can also be sensitive data. Audit systems require access control, integrity protection, and appropriate retention.

Decision-explanation trails can store references to required permission sources or revisions rather than copying the entire graph into every log entry.

### 15.2. Schema and policy changes

A change like “editors may share” can grant permissions to crowds of users without adding a single tuple. Thus, policy changes must be treated as critical security changes.

Define:

- Who proposes, approves, and publishes.
- Policy versions and schema compatibility conditions.
- Testing against representative graphs and veto cases.
- Coordinated rollout handling caches and replicas.
- Rollback to prior versions without losing audit trails.
- Detecting unintended permission expansion.

When adding relationship types or breaking inheritance, check impact on legacy resources. Do not assume old data has safe meaning under the new schema.

### 15.3. Metrics and performance limits

| Metric | Sample definition | Meaning |
|---|---|---|
| Check latency | p95 from PEP sending valid request to receiving decision, under defined load and graph | Evaluates UX and dependency health |
| Revocation latency | From change commit to all in-scope points ceasing use of old relationship | Verifies security boundary |
| Indeterminate rate | INDETERMINATE count / total evaluation requests in period | Detects timeouts, missing data, or budget overruns |
| Index lag | From relationship change to list results reflecting per contract | Evaluates usability and completeness |
| Relation write failure rate | Changes rejected for wrong type, tenant, cycle, or authority / total write requests | Detects integration bugs or abuse |
| Orphaned relationships | Relationships pointing to deleted objects not yet processed per policy | Monitors data lifecycle |

For example, require p95 check latency under 50 ms at 200 requests/second with stated tuple count, group breadth, depth, and cache configuration. These are illustrative thresholds.

Measuring on tiny graphs with permanently warm caches does not prove performance for groups with tens of thousands of members or trees near max depth. Conversely, never drop block checks or relax permission freshness to hit latency targets.

## 16. Specification patterns that cause misunderstandings

| Insufficient statement | Problem | How to clarify |
|---|---|---|
| “Having a path grants access” | Might follow wrong relation types, wrong direction, or skip blocks | State schema, permission expressions, and veto conditions |
| “Group members can view” | Unclear which groups, nesting depth, or same-tenant restriction | Define subject sets and structural limits |
| “Folder owner manages everything” | Unclear whether read/edit/share/ownership inherit identically | Specify each action individually |
| “Deleting edge removes permission” | Other granting paths may still exist | Distinguish losing one edge's effect from losing all access |
| “Block just removes viewer” | User may still have access via owner, editor, or parent | Define `effective_blocked` and exclusion precedence |
| “Eventual consistency is enough” | No commitment on data exposure window | State revocation latency and when fresh snapshots are required |
| “Cache by user and document” | Omits tenant, action, policy, and group dependencies | Define proper scope and invalidation |
| “Only need to check detail API” | Search, count, files, and workers can leak data | List all PEPs and access contracts |
| “Ignore policy service errors” | Errors become authorization bypasses | INDETERMINATE must never grant permissions |
| “Explain permissions to everyone” | Exposes structure and authorized users | Authorize explain and relation-listing separately |

## 17. Applied exercise

A document store has three characteristics:

- Groups can nest and be shared on folders.
- Documents inherit permissions from folders yet also have direct viewers.
- The detail API uses ReBAC, while search and file download use separate indexes/mechanisms.

Users report that after being removed from a group they can still open some documents. Operations does not yet know whether this is stale cache, still-valid URLs, or another direct sharing path.

Create a specification including:

1. Typed relationship schema with tenant and structural limits.
2. Expressions for `read`/`edit`/`share` and direct/inherited block rules.
3. Distinguishing three goals: deleting membership, revoking one permission source, blocking all access.
4. Freshness requirements for detail API, search, workers, and download paths.
5. Permissions and checks required when writing tuples or moving documents.
6. Test cases for multiple granting paths, concurrent cycles, stale replicas, and new content after permission change.
7. Audit trails needed to explain exactly why an access attempt was still permitted.
8. Traceability matrix linking risks, requirements, enforcement points, and acceptance evidence.

A satisfactory specification helps distinguish permissions still valid via another path from stale permissions used past deadline. From there, developers can fix the right mechanism and testers can prove access boundaries rather than merely confirming one edge was deleted.
