# Delegated Access

## 1. What Problem Does Delegated Access Solve?

Delegated access is a mechanism allowing one subject to grant another subject a controlled scope of permissions, or allowing one party to perform work based on granted authority. The recipient uses their own identity or an identified actor identity; the system still knows where the permission came from, which resource it applies to, and under what conditions it remains valid.

For example, Lan owns a report and wants Minh to read and add comments for two days. Lan does not need to give Minh a password, transfer report ownership, or grant Minh a system-wide admin role. The system creates a clearly scoped delegation and checks it when Minh accesses the report.

In ReBAC — Relationship-Based Access Control — permissions can be derived from relationships between subjects and resources. Delegation adds a kind of permission path: Minh is permitted to perform an action because a valid delegation relationship connects to an authority basis recognized by policy.

The lesson focuses on three questions:

- Who is allowed to create or modify a delegation?
- What can the recipient do, on which resource, and for how long?
- When the authority source changes, how does permission derived from the delegation remain in effect?

Data models, tuples, formulas, and code in this lesson are illustrative application designs. They are not mandatory schemas for every ReBAC system or a universal delegation protocol.

## 2. Distinguishing Delegation, Sharing, and Ownership Transfer

Products may use the same “Share” button to create different permission mechanisms. Read the true semantics rather than inferring from UI labels.

| Mechanism | Primary Change | Example |
|---|---|---|
| Direct permission grant | Policy recognizes a direct relationship between user and resource | Administrator adds Minh to the viewer list |
| Delegation | An authority basis is used to create a permission scope for a recipient | Lan delegates report commenting to Minh until expiration |
| Ownership transfer | Changes the owner relationship and ownership-tied permissions | Minh becomes the new owner of the report |
| Link sharing | Access capability attached to a link or a link condition | Anyone with the URL can download the document within the time window |
| Impersonation | One party is represented as another subject within a defined scope | Support tool opens a session under a user's identity |

A viewer relationship might be created by delegation, yet storing only viewer without the granting source loses information needed to track the delegation's lifecycle.

Delegation is also not synonymous with sharing passwords or handing over a login session to someone else. Those practices make it hard to distinguish who performed an action and break the ability to selectively revoke granted permissions.

Two common forms must be distinguished:

**Access delegation:** Minh receives commenting permission using Minh's own identity. Lan is the granting authority; the comment author is still Minh.

**Work execution delegation:** A service or assistant performs an action on behalf of a user. The system needs to preserve both the requester or represented user and the actual executing actor.

Do not automatically record Lan as the executing identity merely because Minh's permission originated from Lan. How “on behalf of whom” is represented depends on each business flow's contract.

## 3. End-to-End Example: Collaborating on a Report

Suppose tenant acme's document management system has the report document:report-42.

~~~text
Lan   : owner of document:report-42
Minh  : member of tenant acme
An    : member of tenant acme
Hà    : user belonging to another tenant
~~~

Lan wants to create a delegation:

~~~text
Recipient        : Minh
Resource         : document:report-42
Actions          : document:read, document:comment
Starts           : 26/11/2026 09:00, Asia/Saigon
Ends             : 28/11/2026 09:00, Asia/Saigon
Redelegation     : No
Transfer owner   : No
Delete permission: No
~~~

In this system, the document:comment permission also requires read permission. Selecting the action set must respect that dependency rule; do not assume every application shares the same relationship between read and comment.

A successful grant creates a delegation record and does not turn Minh into the owner. If Minh calls the delete document API, having read and comment permissions does not generate delete permission.

If Lan alters the expiration or revokes it, subsequent accesses must be evaluated against the new state within committed consistency bounds. A permission already used to post an earlier comment does not automatically invalidate that comment after the delegation expires.

## 4. Subjects and Components of a Delegation

A sufficiently clear model should distinguish the following roles:

| Component | Meaning in the Example |
|---|---|
| Grantor or delegator | Lan, the party creating the delegation based on policy-recognized authority |
| Grantee or delegate | Minh, the party receiving the permission scope |
| Actor | Person or workload actually sending requests and performing actions |
| Resource | Report report-42 |
| Action set | Operations being delegated |
| Authority basis | Relationship or permission serving as grounds to grant delegation |
| Constraints | Time, tenant, recipient, purpose, or other conditions |
| Parent grant | Parent delegation when redelegation occurs |
| Enforcement point | Place that checks and allows or blocks the operation |

Grantor and owner can be the same person, though not necessarily. An administrator permitted to manage sharing permissions might create a grant without being allowed to read the document content. Thus, “what can be delegated” must rest on the defined authority basis, not solely on the operations that person can execute themselves.

Conversely, having read permission does not automatically grant permission to give read access to others. If anyone with read could share read, a sensitive report could spread beyond the owner's intent.

In the example design, Lan has document:delegate permission because Lan is the current owner. Minh has only the actions listed in the grant and has no redelegation permission.

## 5. Two Distinct Checks: Granting and Using a Grant

The system must control both creating permission relationships and using them.

### 5.1. When Creating a Delegation

The grant creation API must verify:

1. The creator's identity is authenticated.
2. The creator has authority to grant the exact requested scope.
3. The recipient is an existing subject accepted by policy.
4. Resource and tenant are determined from trusted data.
5. Actions, duration, and redelegation capability fall within granted bounds.
6. Any approval or stronger authentication requirements are satisfied.
7. Writing the grant is not based on authority grounds that changed before commit.

Do not accept a client-sent grantor field as proof of identity. The server takes the creator from the authenticated principal; if an actor acts on behalf of someone else, the representative relationship must be verified per contract.

### 5.2. When Using a Delegation

When Minh comments, the server must verify:

1. Current actor is the exact recipient or a valid member of the receiving group.
2. The grant is active, has started, and has not expired.
3. Resource, tenant, and action match the grant's scope.
4. The grant and its dependencies have not been revoked or invalidated.
5. Current conditions such as account status and session assurance level still satisfy policy.
6. Actual execution path is blocked if requirements are not met.

A grant checked at creation time can still become invalid by usage time. A locked recipient account, an owner relationship change, or a revoked parent grant are examples.

## 6. Representing Delegation in the Relationship Graph

A minimal relationship tuple is typically represented by resource, relation, and subject:

~~~text
document:report-42#owner@user:lan
~~~

In this illustrative notation, Lan has the owner relation on the report. The notation is not a specific product API.

A direct edge could be added:

~~~text
document:report-42#delegated_reader@user:minh
~~~

However, such an edge does not fully express who granted it, when it expires, what the parent grant is, or by which granting source it is revoked. If the application needs to manage those factors, a grant can be modeled as an object with its own identifier:

~~~text
document:report-42#delegation@grant:dg-101
grant:dg-101#grantor@user:lan
grant:dg-101#grantee@user:minh
grant:dg-101#resource@document:report-42
~~~

Additional metadata:

~~~json
{
  "id": "dg-101",
  "tenantId": "acme",
  "grantor": "user:lan",
  "grantee": "user:minh",
  "resource": "document:report-42",
  "actions": [
    "document:read",
    "document:comment"
  ],
  "notBefore": "2026-11-26T02:00:00Z",
  "expiresAt": "2026-11-28T02:00:00Z",
  "status": "ACTIVE",
  "parentGrantId": null,
  "allowRedelegation": false,
  "remainingDepth": 0,
  "authorityBasis": {
    "kind": "CURRENT_OWNER",
    "subject": "user:lan",
    "resource": "document:report-42"
  },
  "version": 1
}
~~~

JSON timestamps use UTC, matching 09:00 in Asia/Saigon in the example. Storing timestamps with explicit time zones avoids expiration drift across services.

In this model, permission is not derived solely from grant:dg-101 existing. The evaluator also needs to check metadata, authority basis, and account status. A pure relationship-graph engine may need conditions, auxiliary data, or a coordinating policy layer to perform those checks.

Permission source diagram:

~~~mermaid
flowchart LR
    L["Lan"] -->|owner| D["Report report-42"]
    G["Grant dg-101"] -->|grantor| L
    G -->|resource| D
    G -->|grantee| M["Minh"]
    G --> C["read, comment; time-bounded; no redelegation"]
~~~

In products permitting grants to groups, grantee may be a set of users via a membership relationship. In that case, decide whether membership is snapshotted at grant time or evaluated at use time. This lesson uses a direct individual recipient to keep the basic flow clear.

## 7. Permission Bounding Rule: Do Not Amplify Authority

The system must prevent a grant chain from creating more authority than the granting source allows.

In this lesson's model where delegation depends dynamically on its granting source, the effective action set at time t can be described as:

~~~text
EffectiveActions(grant, actor, resource, t)
  = RequestedAndGrantedActions(grant)
    ∩ DelegableActions(authorityBasis, t)
    ∩ AllowedActions(globalPolicy, actor, resource, t)
~~~

This formula is only part of the authorization conditions. The grant must also be valid regarding recipient, resource, tenant, time, and the entire dependency chain.

DelegableActions are the actions the authority basis allows delegating to others. It does not necessarily equal the grantor's direct usage permissions. For example, a sharing administrator might be permitted to grant read without being allowed to read the content themselves.

Dimensions of restriction to evaluate independently:

| Dimension | Restriction Example |
|---|---|
| Action | Allowed read and comment, not delete |
| Resource | Only report-42, not the entire folder |
| Receiving subject | Only Minh, not everyone in the same tenant |
| Time | Expires after two days |
| Environment | Only when session assurance level meets requirements |
| Redelegation | Cannot create child grants |
| Organization scope | No sharing outside the tenant without approval |

Comparing subset scopes is not always string comparison. If a parent scope is “documents belonging to project P”, a child scope “all organization documents” is clearly broader despite using a shorter name.

For dynamic resource sets, define whether delegation applies to current members of the set or only resources existing at grant time. A grant to “read the entire folder” can include documents added later if policy describes it that way. The grantor needs to see those semantics clearly.

If policy uses complex conditions, never assume the server can prove every child expression is narrower than the parent expression. Users can be restricted to scope templates with known comparability, or parent and child conditions can always be checked together at usage time.

## 8. When Does a Grant Still Depend on Its Grantor?

There is no single lifecycle semantics for every delegation. Explicitly choose the model before writing revocation logic.

### 8.1. Grant Dynamically Dependent on Authority Source

The grant remains valid while the authority basis still permits the delegated permission. If Lan ceases to be owner and that is dg-101's sole basis, dg-101 no longer serves as grounds for access.

This is the example's primary model. It is convenient when an organization wants derived permissions to vanish along with the granting source.

### 8.2. Independent Permission Grant After Approval

An authorized person may perform an administrative action creating durable permission for someone else. Once granted successfully, that permission is owned by administrative policy and does not necessarily depend on the grantor keeping their old role.

For example, a project administrator grants a role through a formal approval workflow. The administrator leaving their post does not automatically delete the granted role if governance contracts specify independent permissions.

### 8.3. Task- or Event-Bound Grants

A delegation may end when a job finishes, a contract expires, or a resource transitions phases, even before calendar expiration arrives.

All three models can coexist, but must be expressed with clear grant types or policies. Never use a grantor field intended only for auditing and assume it automatically creates cascading revocation.

For dg-101, the system needs to re-evaluate the CURRENT_OWNER authorityBasis. The version in the grant record detects changes to the grant itself; it does not prove Lan is still the current owner.

## 9. Lifecycle of a Delegation

An illustrative lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Needs approval or recipient acceptance
    Pending --> Active: Activation conditions met
    Pending --> Rejected: Not approved
    Active --> Revoked: Revoked
    Active --> Expired: Time limit reached
    Active --> Suspended: Authority source or conditions lost
    Suspended --> Active: Restored if policy allows
    Revoked --> [*]
    Expired --> [*]
    Rejected --> [*]
~~~

Not every system needs all states. An internal collaboration app might create Active immediately; a sensitive data-sharing app might require prior approval.

Distinguish stored status from validity at evaluation time. A record with status ACTIVE whose current time has passed expiresAt must still be treated as invalid. Do not wait for a cleanup job to switch status to EXPIRED before blocking access.

In the example, the validity interval is:

~~~text
notBefore <= evaluation time < expiresAt
~~~

Right at expiresAt, the grant is expired. Use server-side time sources and specify clock-skew handling; client-sent time never decides whether a grant is still alive.

If extending expiration or adding actions is allowed, that is a permission change requiring re-authorization. Grant-editing APIs must not become a bypass around grant-creation API controls.

## 10. Redelegation and Chain Checking

In the initial dg-101 grant, allowRedelegation is false. Minh cannot create dg-102 to grant An access merely because Minh can read the document.

To illustrate a variant allowing redelegation, suppose Lan creates another grant with:

~~~text
actions            = read, comment
allowRedelegation  = true
remainingDepth     = 1
~~~

Minh can create a child grant for An per application rules:

~~~text
parentGrantId      = grant from Lan to Minh
grantor            = Minh
grantee            = An
actions            = read
allowRedelegation  = false
remainingDepth     = 0
expiresAt          <= parent grant's expiresAt
~~~

Dependency relationship:

~~~text
Lan's authority basis
    -> Parent grant: Lan grants to Minh
        -> Child grant: Minh grants to An
            -> An reads that exact report
~~~

The application must verify parent–child edges, not only each record in isolation:

- The child grant's grantor is a valid recipient of the parent grant.
- The parent grant permits redelegation.
- Resource and tenant are not expanded.
- Child grant actions lie within the scope the parent can delegate.
- Child time window lies within parent time window.
- Parent constraints still apply, even if the child does not copy them.
- Child remainingDepth is no greater than parent remainingDepth minus one.
- There are no cycles or chains exceeding system limits.

Under this convention, remainingDepth equal to 1 allows creating one more child level; the child must have remainingDepth equal to 0. The definition must stay consistent across API, data store, and evaluator so different components do not interpret “depth” differently.

If parentGrantId can point to any arbitrary grant, an attacker could attach an active grant to an unrelated permission source. Thus, checking the parent exists is insufficient; verify source relationship and scope.

When grantee is a group, the rule “child grantor equals parent grantee” cannot simply compare two strings. You must prove the child grant creator is a valid member authorized to represent the group under policy. Do not blindly extend direct-recipient algorithms to groups while skipping this proof.

## 11. Java Illustration of Chain Checking

The snippet below focuses solely on the delegation usage path for direct recipients. Interfaces and data types are illustrative contracts, not an SDK of a ReBAC engine and not yet a standalone application.

~~~java
public final class DelegatedAccessEvaluator {

    private final DelegationStore store;
    private final AuthorityPolicy authorityPolicy;
    private final GlobalAccessPolicy globalPolicy;
    private final java.time.Clock clock;
    private final int maxChainLength;

    public DelegatedAccessEvaluator(
            DelegationStore store,
            AuthorityPolicy authorityPolicy,
            GlobalAccessPolicy globalPolicy,
            java.time.Clock clock,
            int maxChainLength) {
        this.store = store;
        this.authorityPolicy = authorityPolicy;
        this.globalPolicy = globalPolicy;
        this.clock = clock;
        this.maxChainLength = maxChainLength;
    }

    public Decision check(
            VerifiedAccessRequest request,
            String leafGrantId) {

        // Load chain and permission facts under the application's consistency contract.
        DelegationSnapshot snapshot = store.loadSnapshot(
                request.tenantId(), leafGrantId);

        java.util.List<Grant> chain = snapshot.leafToRoot();

        if (!snapshot.complete()
                || chain.isEmpty()
                || chain.size() > maxChainLength) {
            return Decision.deny("INVALID_CHAIN");
        }

        Grant leaf = chain.get(0);

        if (!leaf.granteeId().equals(request.actorId())) {
            return Decision.deny("WRONG_GRANTEE");
        }

        java.time.Instant now = clock.instant();
        java.util.Set<String> visited = new java.util.HashSet<>();

        for (int i = 0; i < chain.size(); i++) {
            Grant current = chain.get(i);

            if (!visited.add(current.id())) {
                return Decision.deny("CYCLE");
            }

            if (!current.activeAt(now)
                    || !current.covers(request)) {
                return Decision.deny("GRANT_NOT_APPLICABLE");
            }

            if (!globalPolicy.allowsGrantLink(
                    current, request, snapshot)) {
                return Decision.deny("GRANT_LINK_RESTRICTED");
            }

            if (i + 1 < chain.size()) {
                Grant parent = chain.get(i + 1);

                if (!current.parentGrantId().equals(parent.id())
                        || !parent.granteeId().equals(current.grantorId())
                        || !parent.allowRedelegation()
                        || !current.isValidNarrowingOf(parent)) {
                    return Decision.deny("INVALID_PARENT_LINK");
                }
            } else {
                if (current.parentGrantId() != null) {
                    return Decision.deny("MISSING_PARENT");
                }

                if (!authorityPolicy.mayDelegate(
                        current.grantorId(),
                        current.authorityBasis(),
                        request,
                        snapshot)) {
                    return Decision.deny("ROOT_AUTHORITY_LOST");
                }
            }
        }

        if (!globalPolicy.allowsUse(request, snapshot)) {
            return Decision.deny("GLOBAL_POLICY_RESTRICTED");
        }

        return Decision.permit(
                snapshot.revision(),
                leaf.id(),
                snapshot.validUntil()
        );
    }
}
~~~

Key contracts of the code:

**VerifiedAccessRequest** contains the authenticated actor, resource, tenant, and backend-mapped action. leafGrantId is a grant selection, not sufficient proof to grant permission.

**DelegationSnapshot** holds the leaf-to-root chain and facts for authorization. complete is false when a parent is missing, data is truncated, or a snapshot cannot be built per contract. Snapshot read failures must stop without producing Permit.

**activeAt** checks usable status and time interval. **covers** verifies exact resource, tenant, and action on each grant.

**isValidNarrowingOf** includes action set, resource, time, depth, and scope-narrowing rules. In this lesson's single-resource model, child must point to the exact parent resource. Additional parent conditions are still evaluated when traversing through parent.

**allowsGrantLink** applies limits to each link, such as policy forbidding continued use of a grant through a deactivated subject. **allowsUse** checks the actual actor and current request conditions.

**mayDelegate** verifies the root authority basis from facts in the snapshot. It must not derive Lan's authority using the very grant being proven, as that would create circular reasoning.

**Decision.permit** is an evaluation outcome, not yet publishing or modifying the resource. The PEP must bind the decision to the request, revision, and appropriate expiration before executing the operation.

A real implementation must check nulls, data types, and grant structure at the data ingestion boundary; never let malformed records become a way to bypass conditions. If the evaluator errors or exhausts its traversal budget, that flow's outcome must not turn into Permit.

This algorithm evaluates one chosen permission path. A user may have another independent permission-granting path. For instance, dg-101 is revoked while Minh remains direct viewer under a separate permission. When checking overall permission, the application can look for another valid path; record the exact permission source used.

## 12. Creating a Grant Must Guard Against Mid-Flight Authority Changes

A common bug lies in the window between checking grant-creation permission and writing the grant:

~~~text
T0: Lan is owner of the report.
T1: API confirms Lan can delegate.
T2: Ownership transfers to someone else.
T3: API still writes a new grant based on old grounds.
~~~

If the contract requires the creator to still hold authority when the grant is written, bind creation to the version or state of the granting source.

An illustrative workflow:

~~~text
1. Read resource and revision of the owner relationship.
2. Verify creator is permitted to grant exact scope, recipient, and duration.
3. Open a transaction or use a conditional operation fitting the data store.
4. Verify the baseline revision has not changed.
5. Write grant with granting source, parent, and version.
6. Commit, emit lifecycle events per the application's guarantees.
~~~

If the relationship source and grant store live in two different systems, a local transaction does not automatically cover both. Coordination mechanisms are needed, or an explicitly defined consistency model paired with authority re-evaluation at usage time.

The same principle applies to child grants. Never check that the parent is active and then create a child after the parent was revoked while claiming the child grant is independently valid.

In the dynamically dependent model, re-checking the chain at usage time prevents a late-created grant from becoming long-lived access. It does not replace checking properly at creation time, because an invalid grant can still pollute audit logs, trigger notifications, or be used via other unprotected paths.

## 13. Revoking Grants and Effects on Derived Permissions

Revocation is changing whether a grant can be used, not merely deleting a row in the UI.

Suppose we have:

~~~text
dg-201: Lan -> Minh, read + comment, redelegation allowed
dg-202: Minh -> An, read, parent = dg-201
~~~

When dg-201 is revoked, dg-202 must lose validity if policy states child grants depend on parent. Two implementation approaches can often be combined:

| Approach | Mechanism | Points to Handle |
|---|---|---|
| Check dependencies at usage time | Every evaluation verifies all parent grants remain valid | Must control latency, consistency, and traversal cost |
| Update derived grants | Mark or invalidate child grants when parent is revoked | Needs dependency index and durable event processing |

Marking the parent grant revoked and checking the full chain can block access before every child record is updated. If relying solely on an asynchronous child-update job running later, define the window during which the child could still be accepted.

Do not automatically delete all of An's permissions. An might still hold another grant directly from the owner. Source-based revocation must preserve independent permission sources recognized by policy.

A “revoke grant dg-201” API and a “remove all of An's permissions on the document” API have different scopes. Admin interfaces should clarify which action is being performed and which permission paths remain.

A REVOKED grant should not automatically resurrect if Lan regains the owner role. To restore it, use an authorized workflow with preserved history. Temporary loss of a source condition followed by recovery can be handled with a suspended state in another model, but must be distinguished from intentional revocation.

Revoking access also does not retrieve content the recipient already downloaded earlier. For already-released data, the system needs separate usage policies and data controls; do not describe revocation as memory erasure or recall of external copies.

## 14. Consistency, Caching, and Validity Windows

A revocation model that is correct on paper can still misbehave if the checker uses stale relationship data.

For example, service A wrote dg-201 as REVOKED, yet service B reads an un-updated replica and continues accepting dg-202. Explicitly state the commitment: revoked permissions take effect immediately upon API response, after a revision milestone, or within a maximum lag window.

Delegation decision caches must account for relevant dependencies:

~~~text
actor
resource + resource authorization version
action
leaf grant id + grant version
ancestor grant versions or revision covering them
authority basis revision
policy version
conditions affecting permission
~~~

Caching only by leafGrantId fails to detect a revoked parent. Adding only the leaf's expiresAt is also insufficient if the parent expires sooner or policy allows permissions to change from other conditions.

A decision's usable lifetime must not exceed the earliest time any mandatory dependency expires. For example, if a child grant has one day left while the authentication session is accepted for only ten more minutes, do not reuse the same decision ignoring session expiration.

Even a cache key with sufficient fields does not solve freshness on its own. You need version awareness, invalidation events, or bounded staleness windows.

For strict revocation requirements, read at a sufficiently fresh revision before sensitive operations. Revisions are meaningful only under the relationship store's contract; never turn a local counter into proof of cross-service consistency.

When the relationship store or status source is unreachable, the system may use only evidence still valid under defined policy. Query failures never turn into “no delegation limits”.

## 15. Delegation in ReBAC and OAuth Tokens

ReBAC describes permission sources and relationships. Tokens are a transport medium carrying proof or authorization outcomes across system boundaries. The two must map cleanly without replacing each other.

[RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html) distinguishes delegation from impersonation: delegation keeps the actor separate from the represented subject. Token Exchange supports issuing tokens for these semantics; the act claim can represent the actor. The protocol does not automatically guarantee revoking an input token invalidates output tokens. Revocation propagation is up to the implementation.

In this lesson's application, options include:

- The token identifies Minh, while the backend checks grants in the relationship store on every access.
- The token carries grant identifier and required scope; the backend still checks current conditions per contract.
- A service receives a token for an on-behalf-of action, then maps it to relationship and business scope checks.

Do not assume the sub claim is always the grantor. For access granted to Minh, sub can identify Minh; grantor Lan is the authority source stored separately. For a service acting on behalf of a user, how subject and actor are represented must follow the token protocol and contract in use.

An actor chain or a grantId inside a token does not prove every link still holds authority. The server must validate the token and apply the appropriate permission model. Never accept self-asserted headers like X-Acting-For as proof.

[RFC 9700, Section 2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3) recommends constraining access token privileges to what is necessary and restricting audience. Resource servers must reject tokens not intended for them. This prevents using a token issued for a document service as permission to call every backend.

In delegation design, control both protocol scope and resource scope. A document:read scope does not necessarily enumerate every readable document; the backend may still need ReBAC to decide Minh can read report-42 but cannot read report-99.

A valid, unexpired token whose underlying grant was revoked is a scenario that must be designed upfront. If the backend verifies only token signature and exp, revocation latency will differ from a design reading grant status at use time. Do not promise instant revocation if the execution path has no mechanism fulfilling that promise.

## 16. Workload Identity and the Risk of Over-Privileged Execution

Suppose Minh asks ReportService to generate an export of a delegated report. ReportService has a workload account accessing many documents to serve the system.

If the service uses only its broad permissions and returns data for the resource Minh requested, it can perform actions exceeding Minh's delegation. This is a situation where a privileged service is induced to perform work for an under-authorized party.

Context to keep explicit:

~~~text
actorWorkload    = report-service
requestingUser   = user:minh
delegationId     = dg-101
resource         = document:report-42
requestedAction  = document:export
~~~

In the initial grant, dg-101 has only read and comment. The backend must not treat export as read if policy distinguishes the two operations. The service being able to read files in storage does not create permission for Minh to export that file.

Authorize the proper milestones:

1. Minh requests creating the job.
2. The job actually reads and exports the document.
3. Minh or someone else downloads the output file.

If the delegation expires before the job starts, the example's policy requires re-checking and blocking. If the product wants to create an independent job execution permission at request time, model that permission, duration, and cancellation mechanism explicitly.

Do not persist entire user tokens in logs or queue messages just to “avoid losing context”. Use job identifiers and protected delegation proof by design, while also restricting the workload's own permissions.

## 17. Audits Must Preserve Permission Source and Executing Actor

A delegation system must be able to answer who granted permission, who used it, and which permission served as the basis.

Illustrative grant creation event:

~~~json
{
  "event": "delegation_created",
  "grantId": "dg-101",
  "grantor": "user:lan",
  "grantee": "user:minh",
  "resource": "document:report-42",
  "actions": ["document:read", "document:comment"],
  "authorityBasis": "CURRENT_OWNER",
  "parentGrantId": null,
  "allowRedelegation": false,
  "grantVersion": 1
}
~~~

Illustrative permission usage event:

~~~json
{
  "event": "delegated_access_enforced",
  "actor": "user:minh",
  "resource": "document:report-42",
  "action": "document:comment",
  "grantId": "dg-101",
  "decision": "Permit",
  "enforcementResult": "comment_committed",
  "relationRevision": "revision-782",
  "requestId": "req-619"
}
~~~

Event and revision values here are application-defined. Log comment_committed only after the change commits under the transaction contract; the PDP returning Permit does not prove the operation succeeded.

With multi-level chains, store or be able to retrieve the authority chain at decision time. Keeping only the current leaf grant may be insufficient if parent records are later edited or deleted.

Audit logs also contain sensitive relationships between users and documents. Do not expose the full permission graph to someone only permitted to read one document, and do not write tokens or session info into logs.

## 18. Essential Test Scenarios

Delegation tests must cover creation, usage, modification, and revocation.

| Scenario | Expected Result Under Lesson Model |
|---|---|
| Owner grants read and comment within allowed duration | Creates grant with exact scope and records granting source |
| Viewer tries to grant permission to someone else | Denied if viewer lacks authority to delegate |
| Client claims grantor is owner | Does not replace authenticated principal |
| Recipient accesses matching resource, action, and time | Allowed through a valid permission path |
| Recipient uses same grant to delete or export | Denied if action was not granted |
| Another actor uses Minh's grantId | Does not grant permission via grant dedicated to Minh |
| Grant before notBefore or right at expiresAt | Disallowed from use |
| Minh redelegates when allowRedelegation is false | Does not create child grant |
| Child grant expands resource, action, or duration | Denied |
| Child grant points to an unrelated parent | Denied |
| Chain has a cycle or exceeds traversal limit | Does not return Permit for that path |
| Parent grant is revoked | Child grant loses grounds in dependent model |
| Lan loses ownership | Grant dependent on CURRENT_OWNER becomes invalid |
| An's permission has another independent source | Revoking one chain does not delete the independent source |
| Grant changes while creating child | Conflict detected or re-evaluated per contract |
| Cache holds stale parent data | Revocation behavior meets freshness commitment |
| Job uses broadly privileged service account | Still checks requester scope and grant |
| Token still valid while grant is revoked | Behavior matches published status-check model |
| Relationship store errors | Never allows by default due to missing facts |

In API tests, verify not only status codes but also side effects: was an invalid grant written, was data exported, and was a business event emitted by mistake?

For revocation, test on the exact access path that includes caches, data replicas, or background jobs. Running tests directly against the primary store does not prove every PEP in the system sees changes on time.

## 19. Knowledge Self-Check

**Does having permission to read a document allow delegating read permission to someone else?**

That cannot be inferred. Policy must separately grant authority to create delegations or explicitly specify which relationships allow it.

**Does delegation require changing owner?**

No. Owner can remain unchanged; the recipient gets only the action set within the granted scope.

**Why might storing a single delegated_reader edge be insufficient?**

That edge does not fully represent granting source, expiration, parent grant, and revocation rules. If the product needs those factors, the model and evaluator must include them.

**When a parent grant is revoked, must all child grants be deleted before blocking?**

Not necessarily. If the evaluator always checks dependencies against sufficiently fresh data, child grants can be blocked as soon as the parent loses validity. If relying only on asynchronous child updates, handle the corresponding lag window.

**If owner changes and then reverts, does a revoked grant become active again automatically?**

Under this lesson's model, no. Intentional revocation differs from suspension due to unmet source conditions.

**Does a token with scope document:read prove permission to read every document?**

No. Scope may be only part of the decision; the system still must check resource, relationships, tenant, and relevant conditions.

**Why record both actor and authority source?**

Actor tells who executed the action. Authority source explains why the action was authorized. Both pieces serve different audit questions.

## 20. Applying to IAM Design

Delegated access must be designed as a permission relationship with origin, scope, and lifecycle. Before implementing, clearly define which authority types may create grants, which bounds must hold across every level, and how behavior changes when the granting source changes.

When a grant is used, the system must check executing actor, resource, action, time, and dependency chain under the chosen semantics. Record existence, a grant ID, or a signed token does not replace that verification process.

The PEP must protect real execution paths, from interactive APIs to workloads and background jobs. Audits must preserve the permission source used; caches and revocation mechanisms must meet the effective time committed by the product.

## References

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): references delegation, impersonation, actor, and limits on token lifecycle coupling.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security, Section 2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3): limiting access token privileges and audience.
