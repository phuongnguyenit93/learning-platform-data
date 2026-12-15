# Team Membership

## 1. Team Membership in the ReBAC Model

Team membership represents the relationship where an identity belongs to a specific collaboration group. In IAM, this relationship commonly participates in granting permissions on repositories, documents, projects, or workspaces.

For example, Lan is a member of the Backend team. A design document is shared with edit permissions to members of the Backend team. The system can derive that Lan can edit the document without recording a separate edit permission for Lan on each document.

~~~text
Lan is a member of team Backend
Team Backend is granted editor on the API Design document
=> Lan has editor permission on the API Design document
~~~

The derivation is valid only when the authorization model explicitly defines that relationship path. A team existing in an HR system, a person appearing in a chat channel, or a department name matching a team name does not create access permissions automatically.

ReBAC (Relationship-Based Access Control) uses relationships between entities to determine permissions. Team membership is an input relationship; permissions on a resource are the output of the model combined with current relationship data.

After this lesson, learners should be able to determine who is a direct or indirect member, trace permission-granting paths through teams, and explain what changes when someone is added to or removed from a team.

## 2. Separating Commonly Confused Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| Identity | Who is this subject? | user:lan |
| Team membership | Which team does the subject belong to? | Lan is a member of Backend |
| Team role | What responsibility does the subject have in the team? | Minh is manager of Backend |
| Resource permission | What can the subject do with an object? | Backend has editor on the API document |
| Resource ownership | Who holds the owner permissions under the model? | An is owner of the API document |
| Organization membership | Which organization does the subject belong to? | Lan is a member of tenant A |

One person can belong to multiple teams and hold different roles in each team. “Manager of Backend” does not mean “manager of all teams”. Similarly, being an organization member does not implicitly grant read access to every document in the organization.

Membership also differs from ownership. A team can own a resource under an application's design, yet member permissions on that resource still must be defined. Never assume every member can transfer ownership, delete the team, or add others.

### 2.1. A Team Is Not Just a Global Role

A global role such as platform-admin typically applies platform-wide. A team is an object with its own identity—for instance, Backend in tenant A and Backend in tenant B are two distinct teams.

RBAC and ReBAC can be combined: the manager role is attached to a specific team, and member-management permission is derived from that role. What must be avoided is checking a generic “isManager” flag and then letting the caller edit membership of any team.

### 2.2. Business Scope of a Team

A team can represent a project group, operations group, on-call rotation, or organizational unit. Decide the intended meaning before deciding who may grant membership.

If membership carries permission to read financial data, the “add to team” operation is simultaneously a financial-access-granting operation. A simple-looking group admin UI does not reduce the security impact of this action.

## 3. Representing Membership with Relationship Tuples

A common way to represent relationships is a triple of subject, relation, and object. In this lesson's examples, the human-readable form is written as:

~~~text
object#relation@subject

team:tenant-a-backend#direct_member@user:lan
~~~

Reading from right to left: user Lan has the direct_member relation with tenant A's Backend team.

When represented in JSON, field names may be user, relation, and object:

~~~json
{
  "user": "user:lan",
  "relation": "direct_member",
  "object": "team:tenant-a-backend"
}
~~~

IDs in this lesson are illustrative only. In real systems, use stable IDs unique within the chosen scope. Renaming the display name from Backend to Platform must not accidentally create a new team or break existing relationships.

### 3.1. Team Object and the Team's Member Set

The following two values carry different meanings:

~~~text
team:tenant-a-backend
team:tenant-a-backend#member
~~~

The first value identifies the team object. The second represents the set of subjects having the member relation with that team, often called a userset.

When sharing a document with people in a team, the model typically uses the member set. Writing only a team object as the subject does not guarantee the engine will traverse to individual members; that depends on relation types and defined rules.

OpenFGA describes assigning a relation on a resource to a team's member set and then checking an individual's permission through that relationship chain. [OpenFGA User Groups Guide](https://openfga.dev/docs/modeling/user-groups).

### 3.2. Recorded Membership vs. Effective Membership

A directly stored relationship is a fact. An effective relationship can be derived from other facts according to the model.

For example, if the model states that managers are also members, Minh can belong to the member set without a dedicated direct_member tuple for Minh. Therefore, reading the list of direct_member tuples does not necessarily return all effective members.

At least two questions must be distinguished:

~~~text
Who is directly assigned to the team?
Who is currently counted as a member under the full model?
~~~

This distinction affects admin screens, permission reports, and revocation operations.

## 4. Illustrative Model: Team Collaboration on Documents

Consider a multi-tenant SaaS system. The example below uses OpenFGA modeling syntax and relations coined for this lesson. It illustrates permission logic; tenant constraints, account status, and tuple governance will be analyzed separately.

~~~text
model
  schema 1.1

type user

type team
  relations
    define direct_member: [user]
    define manager: [user]
    define member: direct_member or manager
    define can_manage_members: manager

type document
  relations
    define owner: [user]
    define editor: [user, team#member] or owner
    define viewer: [user, team#member] or editor
    define can_share: owner
~~~

This model intentionally chooses the following rules:

- Anyone assigned direct_member is a team member.
- Manager is also counted as member.
- Only manager has can_manage_members within the team scope.
- Document can grant editor or viewer to a user or a team's member set.
- Document owner has editor, hence viewer, and has can_share.
- Editor does not automatically have can_share or can_manage_members.

These are business choices of the example. If a manager only administers the member roster and must not read documents shared with the team, remove manager from the member definition or use a separate appropriate relation.

In OpenFGA, the authorization model defines what types and relations can exist; relationship tuples supply concrete data for evaluation. DSL syntax is a model presentation format, while APIs use the supported model representation. [OpenFGA Core Concepts](https://openfga.dev/docs/concepts).

### 4.1. Initial Data

~~~json
[
  {
    "user": "user:lan",
    "relation": "direct_member",
    "object": "team:tenant-a-backend"
  },
  {
    "user": "user:minh",
    "relation": "manager",
    "object": "team:tenant-a-backend"
  },
  {
    "user": "user:ha",
    "relation": "direct_member",
    "object": "team:tenant-a-frontend"
  },
  {
    "user": "team:tenant-a-backend#member",
    "relation": "editor",
    "object": "document:tenant-a-api-design"
  },
  {
    "user": "user:an",
    "relation": "owner",
    "object": "document:tenant-a-api-design"
  }
]
~~~

No sharing relationship exists yet for Frontend on this document. Nor is there a separate viewer grant for Lan outside the path through Backend.

~~~mermaid
flowchart LR
    L["user:lan"] -->|"direct_member"| B["team Backend"]
    M["user:minh"] -->|"manager, derives member"| B
    B -->|"member granted editor"| D["API Design Document"]
    A["user:an"] -->|"owner"| D
    H["user:ha"] -->|"direct_member"| F["team Frontend"]
~~~

The diagram depicts permission-granting paths in business terms, without prescribing the engine's internal index structure or storage algorithms.

### 4.2. Expected Results

| Subject | Question | Result from Initial Data |
| --- | --- | --- |
| Lan | Is a member of Backend? | Yes, from direct_member |
| Lan | Can edit the API document? | Yes, via Backend#member |
| Lan | Can re-share the API document? | No, does not have owner |
| Lan | Can manage Backend members? | No, does not have manager |
| Minh | Can edit the API document? | Yes, manager counts as member |
| Minh | Can manage Backend members? | Yes |
| Hà | Can view the API document? | No permission-granting path |
| An | Can view and share the API document? | Yes, from owner |
| An | Can manage Backend members? | Has no manager relation |

The “no permission-granting path” result assumes this is all relevant data and the engine evaluated successfully. Connection errors or evaluation limit exhaustion should not be logged as ordinary negative check results.

### 4.3. Membership Check vs. Resource Check

To ask whether Lan belongs to Backend, the conceptual query is:

~~~json
{
  "user": "user:lan",
  "relation": "member",
  "object": "team:tenant-a-backend"
}
~~~

To protect reading the document, query the right relation on the document:

~~~json
{
  "user": "user:lan",
  "relation": "viewer",
  "object": "document:tenant-a-api-design"
}
~~~

Knowing Lan is a member of Backend is not enough to let Lan read any document. There must be a relationship from the team to the right resource and the right permission type.

Conversely, Lan does not have to belong to Backend to read every document. Lan might be the owner or granted permission directly under the model. Checking on the resource lets the engine evaluate all valid permission-granting paths.

## 5. Why Granting Permissions Through Teams Is Useful

Suppose 80 people need to edit 300 documents in a project. Recording a separate permission for each person on each document can create up to 24,000 sharing relationships if everyone has access to every document.

In a simple team model, 80 membership relationships and 300 sharing relationships to the member set can be used. This is a comparison of fact counts for the example; actual check cost depends on the model, indexes, caches, and engine.

A notable administrative benefit is that adding one person to the team gives them the permissions the model grants to team members. When removing a membership edge, the system does not need to edit every document to strip that specific permission path.

However, this convenience also creates a large blast radius. If Backend is shared on many sensitive documents, mistakenly adding one person to Backend can open access across that entire set of resources.

The principle of least privilege applies to team design as well: do not dump everyone into one very broad team and share sensitive resources with that team just to reduce tuple counts.

## 6. Adding, Inviting, and Activating Members

### 6.1. An Invitation Is Not Yet an Active Membership

An invitation flow typically has states:

~~~text
INVITED -> ACTIVE -> REMOVED
        -> EXPIRED
~~~

This is a reference business state model, not states automatically created by a ReBAC engine.

If only ACTIVE memberships grant permissions, the direct_member tuple should be created once the invitation is accepted and required checks complete. Do not create an active tuple immediately upon sending an email if the recipient has not yet been verified or met joining conditions.

Email can be used to deliver invitations, but the identity granted membership must bind to a stable account after verification. Do not rely on a display name or an unverified client-entered address to choose the subject granted permissions.

Invitations must also be bound to the appropriate team, tenant, recipient, and expiration. Someone entitled to accept an invitation does not thereby get to swap the target team in the acceptance request.

### 6.2. Who Has Permission to Add People?

Before adding Lan to Backend, the backend must verify whether the actor has permission to manage Backend's membership.

In the illustrative model, checking can_manage_members for the actor on the team is one step. Additionally, verify that the target account is valid, belongs to an allowed organization scope, and does not violate external guest policies.

A manager of Backend is not automatically permitted to:

- Add people to Frontend.
- Grant the manager role to others if the application only allows managing regular members.
- Invite accounts from another tenant without a guest workflow.
- Directly edit owners or editors of documents they do not manage.

The can_manage_members relation in the model is a broad permission. The application must define exactly which actions it covers. It can be split into can_add_member, can_remove_member, and can_assign_manager when sensitivity levels differ.

### 6.3. Do Not Expose Arbitrary Tuple-Write APIs to Users

Just because the engine accepts a well-typed tuple does not mean the caller is business-authorized to create that tuple.

If a client can send arbitrary object, relation, and user fields to a privileged relationship-write API, someone can write themselves as manager or owner. The backend must map each supported operation to specific relationship changes after authorization checks.

For example, the add-member endpoint may create only direct_member on a verified target team. It must not accept a free-form relation from the client and write it verbatim using service credentials.

## 7. Revoking Membership and Remaining Permissions

### 7.1. Deleting One Permission-Granting Edge

With the initial data, deleting the tuple:

~~~text
team:tenant-a-backend#direct_member@user:lan
~~~

removes the path Lan -> Backend#member -> editor of the API document. If no other path exists and the new data has taken effect at check time, Lan no longer has permission through that path.

This does not mean “Lan is banned on every resource”. The model above grants permissions via paths that can exist in parallel.

### 7.2. Alternative Paths

Suppose An later shares direct viewer with Lan:

~~~text
document:tenant-a-api-design#viewer@user:lan
~~~

When Lan is removed from Backend, Lan still has direct viewer while losing editor if no other editor path exists. This matches the model; it does not prove the membership deletion failed.

Similarly, Lan may still be a member of another team shared on the document, manager of Backend, or owner of the document.

An admin screen should accurately describe the operation: “Remove from team Backend” changes only that relationship. If the requirement is to revoke all permissions on a document, locate the relevant permission sources and handle them under granted administrative permissions.

### 7.3. Manager Role Can Also Sustain Membership

In the model, member = direct_member or manager. Consequently, deleting Minh's direct_member does not remove Minh from member if Minh still has manager.

Determine whether the requirement is:

~~~text
Remove direct_member assignment
or
Remove every role causing the subject to count as a team member?
~~~

These are two different operations and may require different permissions. Do not automatically delete the manager role just because the UI sent a request to remove direct_member.

### 7.4. Locking an Account vs. Removing from a Team

Locking an account may need to block every request, including direct permissions remaining in the graph. An identity-status check layer or equivalent condition in the model must be enforced by design.

Conversely, removing someone from a team should not accidentally lock their account or delete valid permissions in other teams.

When handling employee offboarding, coordinate login sessions, tokens, memberships, direct grants, and ownership. Deleting a single team tuple does not represent the entire offboarding process.

## 8. Nested Teams and Membership Derivation Direction

### 8.1. Explicitly Defining Team Nesting

Suppose every member of Backend also counts as a member of Engineering. We can extend direct_member in the model as follows:

~~~text
type team
  relations
    define direct_member: [user, team#member]
    define manager: [user]
    define member: direct_member or manager
    define can_manage_members: manager
~~~

Then write:

~~~text
team:tenant-a-engineering#direct_member@team:tenant-a-backend#member
~~~

This brings Backend's member set into Engineering's member set. If Lan belongs to Backend, Lan can be derived as a member of Engineering.

~~~text
Lan -> member Backend -> member Engineering
~~~

The reverse direction does not hold automatically. Someone who is only a member of Engineering is not thereby a member of Backend.

After extending the type, a direct_member assignment can point to a user or a userset. Therefore, “directly assigned” now describes a recorded data edge, not an assertion that every effective person is directly assigned by user ID.

### 8.2. Organizational Structure Does Not Auto-Create Administrative Permissions

Backend sitting under Engineering on an org chart is not enough to derive all permission relationships.

In the model above, member propagates via userset tuples, whereas manager and can_manage_members do not inherit along that structure. An Engineering manager is not automatically allowed to administer Backend's memberships.

Conversely, a Backend manager can indirectly affect resources shared with Engineering by adding people to Backend. Therefore, nesting one team inside another is also a permission change whose blast radius must be reviewed.

### 8.3. Multiple Paths and Cycles

If Lan belongs to both Backend and Security, and both are part of Engineering, removing Backend membership can still leave a path through Security.

Never stop analysis at the first path removed and conclude all permissions are gone.

The application may choose to forbid nested-team cycles and bound valid depth. When adding a new edge, check whether it forms a loop. Under concurrent updates, two independent checks can both pass and still create a cycle; the write mechanism must handle that possibility as well.

Engine depth or evaluation time limits do not replace team-structure governance policies. If a query errors or hits a limit, the backend must handle it per the error contract rather than turning it into an allow.

## 9. Tenant Boundaries and Trusted Data Sources

The illustrative OpenFGA model above does not yet enforce tenant constraints. The tenant-a prefix in IDs helps humans read data; by itself it does not stop a sharing tuple from a tenant A document to a tenant B team.

The design must protect at least three groups of changes:

1. Adding an identity to a team in the right tenant scope.
2. Nesting a team into another team per same-tenant rules or approved cross-tenant collaboration.
3. Sharing resources with users or teams authorized to receive that share.

Checking same-tenant only when adding members while allowing arbitrary document sharing still allows resources to leak through an external team.

The backend must obtain resource and team tenants from governed data, never treating client-sent tenant headers or prefixes as proof. When an external guest mechanism is needed, clearly specify the resource-owning tenant, guest identity, duration, and granted scope.

Organization relationships can be added to the graph and combined with conditions to restrict permissions, or some constraints kept in the business layer. Either way, enforce checks on every relevant write path and at appropriate permission enforcement points.

Account status, the session's active tenant, and MFA requirements may be additional conditions beyond membership. A valid ReBAC path does not prove the current session satisfies every requirement to export data or perform a privileged operation.

## 10. Choosing the Authoritative Source for Membership

### 10.1. Business Data and Authorization Graph

Membership can be administered directly in the application or synchronized from an external identity system. Decide which source is authoritative for each assignment type.

A reference architecture has:

~~~text
Authoritative membership source
    -> ordered change events
    -> relationship synchronizer
    -> graph serving permission checks
~~~

The graph can be either the authoritative store of facts or a projection serving queries. Do not let administrators edit directly in the graph while a sync job simultaneously overwrites from another system without conflict resolution rules.

Information such as inviter, addition reason, approval date, and sync source usually needs to live in business records or audit logs. Basic tuples represent only relationships; do not assume they automatically contain full administrative history.

### 10.2. Multiple Sources Granting the Same Membership

Lan might be added to Backend by two sources:

~~~text
Source 1: group synced from identity system
Source 2: approved manual assignment
~~~

If both produce the same direct_member tuple, the graph may store only one relationship. When source 1 signals removal, do not delete the tuple if source 2 remains valid under policy.

Track provenance of each grant at the authoritative source, then compute effective membership:

~~~text
effective_direct_membership(user, team)
    = at least one valid grant exists for user and team
~~~

That is the union rule of the example. If the system needs to block a granting source or support a banned state, model it explicitly instead of assuming deleting one grant negates all remaining grants.

Using only a reference counter without keeping grant identifiers easily goes wrong under duplicate, missing, or out-of-order events. A grant set with stable IDs and reconciliation is usually easier to trace.

### 10.3. Stable Identifiers and Deleting Teams

Do not use email or team names as reusable IDs without rules. If team Backend is deleted and a new team with the same name is created, the new team must not inherit all old shares merely by reusing the ID.

When deleting a team, define how to handle:

- Team memberships and administrative roles.
- Nesting relationships into or from other teams.
- Resources shared with the team's userset.
- Resource ownership if the product allows teams as owners.
- Audits and history retention obligations.

Changing a display name typically does not change the ID. Deleting and recreating is a different lifecycle and requires handling stale references appropriately.

## 11. Designing Membership Modification Operations

### 11.1. Add-Member Flow

The following pseudocode illustrates an application with a business authoritative source and a graph synchronized via outbox. This is a reference design, not an OpenFGA API or transaction guarantee.

~~~text
addMember(actorSession, teamId, targetUserId, requestId):
    actor = authenticateAndResolveActor(actorSession)
    team = loadTrustedTeam(teamId)
    target = loadTrustedIdentity(targetUserId)

    require actor.sessionIsValid
    require target.isEligibleForTeam(team)
    require authorizationCheck(
        actor.id, "can_manage_members", team.id
    ) == ALLOWED

    begin transaction on membership source of truth:
        require team is active
        require expected team membership version is current
        require requestId has not been applied with different input

        createOrKeepApprovedGrant(
            team.id, target.id, source="manual"
        )
        advance membership version
        append durable outbox event
        record audit event
    commit

    return synchronization status
~~~

In this design, the permission check occurs before the business transaction. If the actor's permissions can change concurrently, add appropriate safeguards such as permission version verification, re-checking at the commit point, or a write workflow with explicitly designed consistency.

No single local transaction automatically guarantees atomicity across the application database, identity source, and independent graph engine.

If the API returns before the graph updates, the response must distinguish “change recorded” from “permission effective at all check points”. The UI should reflect the actual state of the sync flow.

### 11.2. Idempotency and Out-of-Order Events

Clients may retry requests when responses are lost. The same requestId with the same input should be handled consistently to avoid creating duplicate grants or unnecessary duplicate business audits.

Change events can also be delivered multiple times:

~~~text
version 41: ADD Lan to Backend
version 42: REMOVE Lan's grant from Backend
~~~

If event 41 arrives after 42 and the synchronizer does not check order, the old membership can reappear.

Use versions scoped to an appropriate aggregate, query the latest state at the authoritative source, or serialize processing. Do not rely solely on sender wall-clock timestamps to resolve all conflicts.

Periodic reconciliation jobs can compare the authoritative source against the graph to detect missing or extra facts. They must respect multi-source grant policies, avoiding deleting valid assignments just because one source does not list them.

### 11.3. Preventing a Team from Losing Its Last Administrator

If the product requires every team to retain at least one manager, removing the last manager must be controlled.

Two managers leaving the team simultaneously is an important concurrency scenario. Each request may see “one other manager remains”, yet if both commit, the team has no managers left.

This condition must be protected where authoritative state is written using transactions, locking, or appropriate version checks. A count in the UI does not guarantee the invariant.

Teams that are locked, archived, or undergoing ownership transfer may also need dedicated rules. Do not derive team-management permission merely from someone owning one of the team's documents.

## 12. Data Freshness and Permission Revocation Time

### 12.1. Deleting Membership May Not Instantly Change Every Result

Suppose Lan is removed from Backend at T0. The application backend, graph, and caches may observe the change at different times.

~~~text
T0: Authoritative source records membership removal
T1: Event reaches the synchronizer
T2: Graph records tuple deletion
T3: Check point reads new state or old cache expires
~~~

Define the permission revocation commitment from which point and in what scope. “Deleted in database” does not fully describe the remaining permission window when requests still use caches or an un-updated graph.

OpenFGA offers consistency options on queries. According to its documentation, MINIMIZE_LATENCY may use caches, whereas HIGHER_CONSISTENCY bypasses caches to read the database. [OpenFGA Query Consistency Documentation](https://openfga.dev/docs/interacting/consistency).

Choosing a fresher read mode in the engine will not materialize an event not yet synced to the engine, nor clear caches residing at the gateway or application. Evaluate the entire data path.

### 12.2. Caches to Consider

A cache keyed only by userId and documentId may miss action, tenant, model version, or contexts affecting the decision. For permissions routed through a team, the cache also depends on team memberships and team sharing relationships.

Do not assume only document edits change document read access. A team can gain a member, be nested into another team, or lose a membership without the document ever being edited.

Mechanisms that typically must work together include appropriate TTLs, invalidation events, permission versions, or re-evaluation on sensitive actions. Specific mechanisms depend on the architecture and the system's revocation latency commitment.

Tokens containing team lists can also hold stale information until expiration or revocation. If the backend uses that claim as membership, define freshness and handle team departure; a token signature does not prove membership has not changed since issuance.

### 12.3. Active Sessions and Long-Running Tasks

Someone who started an export job before being removed from a team may continue running for minutes. Define whether the task uses permissions from start time or must re-evaluate at key checkpoints.

Similarly, WebSocket connections or subscriptions do not necessarily re-run permission checks whenever membership changes. The product needs a way to terminate or adjust data delivery per its commitments.

Versioning and state trails help investigation, but do not replace enforcement checkpoints. An old decision is not an indefinite license.

## 13. Member Lists and Visible Data

### 13.1. Listing Assignments Differs from Listing Effective Members

In a model where managers are also members, or with nested teams, a table listing only direct_member will not show all effective memberships.

The UI might display:

~~~text
Lan  -> directly in Backend
Minh -> via Backend manager role
Hà   -> via Frontend team nested inside Engineering
~~~

This helps administrators understand permission sources. When removing a row, the UI must make clear which assignment will be removed and whether other permission sources remain.

Do not provide a “completely remove” button if the backend deletes only one edge without evaluating remaining paths.

### 13.2. Viewing the Member List Is Also a Permission

Member lists can reveal organizational structure, customers, or privileged operational groups. Define who can view the list, who can view permission sources, and who can view contact details.

A separate can_view_members relation may be needed rather than letting any logged-in user list arbitrary teams. Pagination, search, and count endpoints must also obey the allowed scope.

### 13.3. Membership Checks Do Not Replace Resource Filtering

When returning a document list, do not fetch every document in the tenant merely because the user belongs to a team in that tenant.

Lists must reflect per-object permissions or use permission queries matching the model. Also protect endpoints that open documents directly; a filtered list does not stop users from guessing IDs and calling another endpoint.

Search data, counters, and attachments require the same permission-scoping principle. Document read permission does not automatically turn into permission to manage membership of a team shared on that document.

## 14. Auditing and Explaining Permission Sources

Two event types hold distinct value:

1. Administrative events: who added or removed membership, changed roles, nested teams, or shared resources.
2. Enforcement events: which identity requested which action, on which resource, with what outcome.

An illustrative administrative record:

~~~json
{
  "event_id": "membership-event-912",
  "actor_id": "user:minh",
  "action": "team.member.add",
  "tenant_id": "tenant-a",
  "team_id": "tenant-a-backend",
  "target_user_id": "user:lan",
  "grant_source": "manual",
  "membership_version": 41,
  "request_id": "request-73",
  "outcome": "SOURCE_COMMITTED",
  "graph_sync_status": "PENDING"
}
~~~

This is an illustrative application schema. Outcome SOURCE_COMMITTED records that the authoritative source committed; it does not claim the graph is already serving the new permission.

For an access decision, useful information can include model ID, decision ID, checked relation, observed version or consistency level, and enforcement outcome.

If the system explains permissions using a graph path, that path is proof of one way to have access, not necessarily an exhaustive list of all paths. This is especially important when planning revocation.

Do not store access tokens, passwords, or full document data in membership logs. Log read permissions and retention periods should fit the identity information recorded.

## 15. Designing Tests for Team Membership

Tests must use a model together with a defined set of tuples and state expected outcomes per business requirements. Do not treat an Allow returned by the engine as correct merely because the data is well-typed.

OpenFGA supports testing models via store files containing the model, tuples, and query assertions. [OpenFGA Testing Models Documentation](https://openfga.dev/docs/modeling/testing).

The following matrix applies to the illustrative model and additional requirements in this lesson:

| Scenario | Result or Property to Confirm |
| --- | --- |
| Lan is direct_member of Backend, Backend has editor | Lan gets editor and viewer on document |
| Lan is only member, not manager | Lan does not get can_manage_members |
| Minh has manager without direct_member | Minh still gets member under chosen union |
| Hà belongs only to Frontend, not shared on document | Hà does not get viewer on API document |
| An is document owner, not Backend manager | An gets can_share on document, cannot manage team |
| Remove Lan's sole membership path | Permission via Backend disappears once new state takes effect |
| Lan retains direct viewer after leaving team | Lan can still view but no longer has editor |
| Remove direct_member while manager remains | Member remains effective via manager |
| Backend is inside Engineering | Backend members derive into Engineering; reverse is not automatic |
| Lan has two paths via two sub-teams | Removing one path does not remove the other |
| Create relationship across teams or resources of different tenants | Blocked unless approved cross-tenant mechanism exists |
| Client swaps relation from direct_member to manager | API does not create roles outside allowed operation |
| Unaccepted or expired invitation | Does not create ACTIVE membership permission |
| Old ADD event arrives after newer REMOVE | Does not restore obsolete membership |
| Remove last two managers concurrently | Enforces rule preventing team from losing all managers |
| Engine timeout or evaluation error | Does not execute operation without a valid allow result |

Beyond these cases, test nonexistent users, teams, and documents; deleted teams; reused IDs; deactivated accounts; and one grant source removed while another remains valid.

Model tests focus on derivation. Integration tests must confirm endpoints actually check the actor, check tenant, block arbitrary tuple writes, and handle sync status per contract.

## 16. Common Design Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Checking only that the user belongs to any team | Grants permissions outside resource scope | Check exact relation on exact object |
| Treating member as owner or manager | Opens administrative permissions beyond requirements | Separate relations and derived permissions |
| Granting to team object expecting expansion to members | Data lacks intended semantics | Use usersets and corresponding model rules |
| Treating tenant prefix in ID as a security barrier | Cross-tenant relationships can still be written | Check tenant data on write and enforcement paths |
| Removing one membership and reporting all access revoked | Misses other grants or relationship paths | Analyze remaining effective permission sources |
| Syncing from multiple sources without provenance | One source removing can drop or revive permissions wrongly | Manage grants and update order at authoritative source |
| Using stale caches after removal | Permissions persist longer than promised | Design freshness and invalidation across layers |
| Letting clients write arbitrary relations | Users grant themselves manager or owner | Map operations through checked administrative APIs |
| Propagating all roles up or down org tree | Administrative permissions expand unintentionally | Inherit only explicitly defined relations |

## 17. Applied Exercises

### Exercise 1: Removed from Team but Still Able to Read

Lan has been removed from direct_member of Backend. Lan no longer has editor, yet can still read the API document.

Identify possible paths explaining this outcome: direct viewer, membership in another shared team, remaining manager, ownership, or stale cache state. Distinguish remaining valid permission paths from a revocation-sync bug.

### Exercise 2: Nested Teams

Both Backend and Security are inside Engineering. Lan belongs to both Backend and Security. Engineering is granted viewer on the architecture document.

If Lan is removed only from Backend, viewer permission via Security still exists. Determine which relationships must change if the true requirement is that Lan can no longer read that document, and review the administrative permissions needed to execute it.

### Exercise 3: Team Manager vs. Resource Ownership

Minh is manager of Backend. An is owner of the API document. Under the lesson model, Minh can add members to Backend, but lacks can_share on the document. An has can_share, but lacks can_manage_members on Backend.

Explain why Minh's ability to indirectly grant document access by adding people to the team must still be accepted by An or the sharing policy when a document is shared with a team.

### Exercise 4: Moving a Team to Another Tenant

An operational request wants to change Backend's tenant while keeping all memberships and document shares intact.

Analyze constraints on member identities, nested team relationships, shared resources, and ownership. Do not treat this as merely editing a `tenant_id` column; shifting scope can alter the set of people authorized to access data.

When designing team membership, what must stay clear is the recorded relationship, derived permissions, and additional enforcement conditions. Every add, remove, or team-nesting operation must be understood in terms of the permission paths it creates or removes.
