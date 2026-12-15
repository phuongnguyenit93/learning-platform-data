# Relationship Between Subject and Resource

## 1. A Relationship Answers “How Is This Person Connected to This Resource?”

In a support ticket management system, Lan may be the requester of ticket T-482, Huy is the staff member assigned to handle it, and An belongs to the support team responsible for the ticket. All three are connected to the same resource, yet they are not necessarily allowed to perform the same actions.

Lan can view public replies and add information. Huy can read internal notes. An can pick up handling under the team's permissions. Someone who logs in successfully but has no qualifying relationship with the ticket still cannot view its contents.

In Relationship-Based Access Control, or ReBAC, a **relationship** is the existence of a specific relation between objects in the system. When checking authorization, the model uses those relationships to determine whether a subject is allowed to perform an action on a resource.

Three questions must be clearly separated:

1. Which identity authenticated by the system is the subject?
2. Which exact object being accessed is the resource?
3. Which relationship, under which policy, forms the basis for the requested action?

A relationship has authorization significance only when the model defines that meaning. “Previously commented on the ticket”, “mentioned in the body”, or “knows the ticket code” does not by itself create permission to read the ticket.

## 2. Subject, Resource, Relation, and Permission

| Concept | Role in Decision | Example |
| --- | --- | --- |
| Subject | Entity whose permissions are being checked | `user:u-lan` |
| Resource | Protected target object | `ticket:acme/T-482` |
| Relation | Declared type of link | `requester`, `assignee`, `observer` |
| Relationship | A concrete link of a given relation | Lan is the requester of T-482 |
| Permission | Action allowed to be performed | `view_public`, `view_internal`, `reassign` |
| Policy or model | Rules turning relationships into permissions | Assignee can read internal notes |

A relationship can be written in simple mathematical notation:

```text
requester(user:u-lan, ticket:acme/T-482) = true
```

This notation states that Lan is the requester of the ticket. It does not by itself answer whether Lan can read internal notes.

To answer an action request, we must also consider the model:

```text
allow(subject, action, resource)
    = evaluate(model, relationships, subject, action, resource)
```

This is a conceptual expression, not an engine API. If the decision also depends on account status, time, or ticket state, those conditions must also participate in evaluation at their designed point.

OpenFGA distinguishes a relation defined in the model from a relationship representing an actual link; the model together with tuple data determines whether a direct or derived relationship exists. [Source: OpenFGA — Concepts](https://openfga.dev/docs/concepts).

## 3. Subject Needs a Stable Identity and a Trusted Source

### 3.1. Subject in a Request Must Come from the Authentication Layer

The backend must obtain the subject from a verified session or authentication credentials. It must not trust an arbitrary `subjectId` field sent by the browser and then check permissions under that identity.

For example, the following request does not prove the caller is Huy:

```json
{
  "ticketId": "T-482",
  "subjectId": "u-huy",
  "action": "view_internal"
}
```

The client may choose which ticket to access, but must not choose an authorized identity for the backend to act as.

In a typical API, the subject must be derived by the backend from the authenticated principal. If the product has an “act on behalf of someone else” feature, it must be a dedicated delegation workflow with conditions and recording of the true initiator.

### 3.2. Do Not Use Display Names as Relationship Keys

The name “Lan Nguyễn” can collide and can change. Email addresses can also change or be reassigned. Tuples tied to unstable keys easily lose their link or shift permissions to someone else.

A sound way to organize this is to use a durable internal ID:

```text
user:u-7f31
```

and maintain a mapping from external identities to that ID.

In OpenID Connect, the specification defines `sub` as a stable identifier within the scope of an issuer; the `(iss, sub)` pair is used to identify the user in the RP's context. Two users from two different issuers should not be merged just because they share the same `sub` string. [Source: OpenID Connect Core 1.0 — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Mapping example:

```text
(issuer A, subject 123) → user:u-7f31
(issuer B, subject 123) → user:u-9b02
```

If a person signs in via multiple providers and needs to share an internal account, the identity-linking workflow must verify appropriate ownership. A matching email alone is not sufficient to transfer one account's relationships to another.

### 3.3. Subject Is Not Only Human

A workload may also need relationships with resources:

```text
service_account:report-worker
    has relation exporter with
report:acme/monthly-2026-10
```

Distinguish the identity of the calling service from the user the service may be representing. A service having broad technical permissions does not mean every user request forwarded through the service is permitted.

Which subject types are accepted for each relation must be part of the model. Do not implicitly share all user permissions with a service account merely because both have IDs.

## 4. Resource Must Be Identified Precisely

### 4.1. Resource Is a Specific Object, Not Just a Data Type

`ticket` is a resource type. `ticket:acme/T-482` is a specific resource. Permissions on T-482 do not automatically apply to T-483.

Similarly, “allowed to call the GET ticket endpoint” is not enough if that endpoint can read any customer's tickets. The decision must be bound to the exact object the request will read or modify.

A resource key typically needs to express or map to factors such as:

- Object type.
- Stable ID.
- Tenant scope when the ID is unique only within a tenant.
- Version or data partition if business logic genuinely needs to distinguish them.

Everything does not have to be concatenated into a single display string. What matters is preventing two distinct resources from mapping to the same authorization object.

### 4.2. URL Paths Do Not Prove Relationships

A request:

```text
GET /tenants/acme/tickets/T-482
```

indicates the client is requesting a resource within Acme's scope. It does not prove the caller is a member of Acme, nor does it prove T-482 actually belongs to Acme.

The backend must verify against trusted resource data. With nested URLs such as:

```text
/projects/P-10/tickets/T-482
```

if authorization checks against P-10 while fetching T-482 via a query unconstrained by project, a caller can swap the ticket ID to one belonging to a different project.

Hard-to-guess IDs only make enumeration harder; they do not replace per-object authorization checks. OWASP describes IDOR as a situation where object references are exploited when an application lacks corresponding authorization checks. [Source: OWASP — Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

### 4.3. One Resource May Have Multiple Differently Protected Parts

A ticket may contain public information, internal notes, attachments, and administrative history. Having the requester relationship with the ticket does not necessarily allow viewing all of these parts.

The application can use multiple permissions on the same resource:

```text
view_public(ticket)
view_internal(ticket)
download_attachment(ticket)
manage_access(ticket)
```

Or use child resources such as `attachment:A-17` if each file has its own policy. Choose granularity matching business needs and ensure every data-returning channel follows that choice.

## 5. Relationships Have Direction, Type, and Scope

### 5.1. Relationships Are Not Implicitly Symmetric

If Lan is the requester of the ticket, that does not mean the ticket is the requester of Lan.

If the support team is the unit handling the ticket, that does not mean the ticket is a member of the team under the same relation.

Relation names must follow a clear reading convention, for example:

```text
Lan is the requester of ticket T-482.
Ticket T-482 has support_team set to group Tier 1.
An is a member of group Tier 1.
```

A system may store edges in the direction object → subject, while educational diagrams draw subject → resource. Distinguish storage direction from reading direction so meaning is not inverted when creating tuples.

### 5.2. Relationships Are Not Implicitly Transitive

From two facts:

```text
Lan is a friend of Minh.
Minh is the requester of ticket T-482.
```

one cannot conclude Lan is allowed to view the ticket.

Even with more reasonable business relationships:

```text
An is a member of the support team.
The support team handles the ticket.
```

read permission is derived only if the model defines that members of the responsible team have read permission. Never replace all rules with “if there is a path in the graph, allow”.

### 5.3. Same Relation Name with Different Scopes

`member` on an organization, a project, and a team may carry different meanings.

Being a member of the organization does not guarantee being a member of the finance group. Being a project member does not guarantee managing permissions on every resource within the project.

Therefore, a relation's contract must accompany the resource type. Writing only “member has read permission” without saying member of which object creates ambiguity.

## 6. Representing Relationships with Tuples

This lesson uses the notation:

```text
resource#relation@subject
```

Examples:

```text
ticket:acme/T-482#requester@user:u-lan
ticket:acme/T-482#assignee@user:u-huy
team:acme/tier1#member@user:u-an
```

In an API taking separate fields, the same assignee relationship can be represented as:

```json
{
  "object": "ticket:acme/T-482",
  "relation": "assignee",
  "user": "user:u-huy"
}
```

The field name `user` here follows OpenFGA's convention. When using another product, follow its schema; the presentation notation in this lesson is not a universal API standard.

### 6.1. Distinguishing a Group Object from Its Member Set

The following two values carry different meanings:

```text
team:acme/tier1
team:acme/tier1#member
```

The first value refers to the group object. The second refers to the userset of subjects holding the member relation with the group.

For example:

```text
ticket:acme/T-482#support_team@team:acme/tier1
```

represents the team handling the ticket.

Whereas:

```text
ticket:acme/T-482#observer@team:acme/qa#member
```

represents the QA team's member set receiving the observer relation on the ticket, if the model allows this assignment type.

A userset is a way to reference a set of people by their relationship with another object; in OpenFGA, it takes the form `object#relation`. One should not drop `#member` and assume the engine still interprets it as all team members. [Source: OpenFGA — Usersets](https://openfga.dev/docs/modeling/building-blocks/usersets).

### 6.2. Accepting a Tuple Type Is a Model Decision

A requester relation might accept only user, whereas observer might accept both user and team usersets. Being able to express something as a string does not make it a valid tuple.

Example of an illustrative type declaration:

```text
ticket.requester    accepts user
ticket.assignee     accepts user
ticket.observer     accepts user, team#member
ticket.support_team accepts team
team.member         accepts user
team.lead           accepts user
```

This is notation describing a contract, not configuration syntax to paste directly into an engine.

## 7. Complete Example: Relationships on a Support Ticket

### 7.1. Context and Data

Ticket T-482 belongs to tenant Acme. Assume the following facts:

| Object | Relation | Subject | Reading |
| --- | --- | --- | --- |
| `ticket:acme/T-482` | requester | `user:u-lan` | Lan is the ticket requester |
| `ticket:acme/T-482` | assignee | `user:u-huy` | Huy is directly assigned |
| `ticket:acme/T-482` | observer | `user:u-mai` | Mai watches the public portion |
| `ticket:acme/T-482` | support_team | `team:acme/tier1` | Tier 1 handles the ticket |
| `team:acme/tier1` | member | `user:u-an` | An belongs to group Tier 1 |
| `team:acme/tier1` | lead | `user:u-thao` | Thao is the lead of group Tier 1 |

For clarity, the example assumes these people's accounts are active and they satisfy the corresponding tenant conditions. Those constraints still need to be enforced in a real application.

### 7.2. Chosen Policy

We define the business policy:

```text
team_participant(team)
    = member(team) OR lead(team)

view_public(ticket)
    = requester(ticket)
      OR observer(ticket)
      OR assignee(ticket)
      OR team_participant(support_team(ticket))

reply_public(ticket)
    = requester(ticket)
      OR assignee(ticket)
      OR team_participant(support_team(ticket))

view_internal(ticket)
    = assignee(ticket)
      OR team_participant(support_team(ticket))

write_internal(ticket)
    = assignee(ticket)
      OR team_participant(support_team(ticket))

reassign(ticket)
    = lead(support_team(ticket))

manage_access(ticket)
    = lead(support_team(ticket))
```

The expressions above describe the set of subjects permitted to perform each action. They are conceptual notation for the example, not a specific product's DSL.

In this policy, lead is also considered a team participant. This is an explicit rule written with union; the name `lead` does not automatically cause an engine to derive all member permissions.

An observer can only view the public part. They cannot reply, read internal notes, or reassign the ticket.

### 7.3. Permission Explanation Paths

```mermaid
flowchart LR
    Lan["Lan"] -->|requester| Ticket["Ticket T-482"]
    Huy["Huy"] -->|assignee| Ticket
    Mai["Mai"] -->|observer| Ticket
    An["An"] -->|member| Team["Group Tier 1"]
    Thao["Thao"] -->|lead| Team
    Team -->|"support team"| Ticket
```

The diagram is drawn in the reading direction from subject to ticket. Concrete decisions still must apply the expression of each permission.

An can read internal notes because An is a member of the responsible team. Lan cannot read that part because requester is not in the `view_internal` set. Thao can reassign the ticket because Thao is the lead of the responsible team.

### 7.4. Result Matrix

| Subject | View Public | Reply Public | View/Write Internal | Reassign | Manage Access |
| --- | --- | --- | --- | --- | --- |
| Lan | Yes | Yes | No | No | No |
| Huy | Yes | Yes | Yes | No | No |
| Mai | Yes | No | No | No | No |
| An | Yes | Yes | Yes | No | No |
| Thao | Yes | Yes | Yes | Yes | Yes |
| Binh, no qualifying relationship | No | No | No | No | No |

Each result applies strictly to T-482 and the stated policy. An being a member of Tier 1 does not mean An can read tickets belonging to Tier 2.

## 8. Relationships Differ from Roles, Attributes, and Historical Events

### 8.1. Relationships and Roles

`assignee` can be thought of as a ticket-scoped role. What matters is its scope:

```text
Huy is the assignee of T-482.
```

differs from:

```text
Huy has the system-wide SUPPORT_AGENT role.
```

A general role may allow Huy to use support features, while the ticket-scoped relation determines what Huy can do on a specific ticket. The two layers can be combined if business rules require it.

### 8.2. Relationships and Attributes

An `assigned_user_id` column in a database can serve as the data source for the assignee relationship. Being stored in a column does not strip it of its relational nature.

Conversely, `priority=HIGH` describes an attribute of the ticket. It does not indicate which user is connected to the ticket. If only high-priority tickets require team-lead approval for an action, that is an additional condition in the policy.

Choose representations that match business semantics and query needs. There is no need to turn every status value into a node just to have a graph.

### 8.3. Current Relationships vs. History

“Person who was once assigned” and “person currently assigned” are two different concepts.

When reassigning T-482 from Huy to An, history can still record that Huy previously handled it. If the system does not want Huy to retain permissions via assignee, current authorization data must be updated accordingly.

Historical queries such as “anyone who has ever handled the ticket can read it” should not be used unless business rules intentionally grant that permission. Keeping audit trails and maintaining active grants serve two different purposes.

## 9. How Explicit Does a Relation's Contract Need to Be?

A good definition does not stop at the relation name. It must describe the data source, subject types, scope, and permission impact.

Example contract for `ticket.assignee`:

```text
Meaning:
  Person currently responsible for directly handling the ticket.

Subject type:
  Internal user permitted to participate in handling within the corresponding tenant.

Cardinality:
  At most one current assignee per ticket in this business workflow.

Who can change it:
  Lead of the current support_team, via the assignment API.

Derived permissions:
  View and reply publicly; view and write internal notes.

Not automatically derived:
  Manage access, change support team, tenant administration.
```

The model accepting the user type does not automatically guarantee only one assignee. If the tuple store allows multiple values for the same relation, the business layer must still enforce cardinality when needed.

Rules must also specify what happens when the user is locked, leaves the team, leaves the tenant, or is deleted. A tuple may remain in the store while the subject is no longer eligible to use the permission.

For `support_team`, define whether a ticket belongs to exactly one team or multiple teams. If multiple teams can be linked and the policy uses union, the set of readers may expand beyond expectations.

## 10. Data Sources and Permission to Modify Relationships

### 10.1. Choosing the Authoritative Source for Each Relation Type

A design might choose:

| Relation | Assumed Authoritative Source |
| --- | --- |
| team.member | HR system or group administration |
| team.lead | Team lead appointment workflow |
| ticket.requester | Authenticated ticket creation flow |
| ticket.assignee | Ticket dispatch service |
| ticket.support_team | Support routing workflow |
| ticket.observer | Ticket access management API |

This table is one option for the example. Real projects may choose different sources, but should not let two independent sources write the same relation without conflict resolution rules.

If the business database is the authoritative source and the engine holds a relationship replica, define synchronization and reconciliation rules. If the engine is the authoritative source for a grant type, the admin UI must read from the right source to avoid displaying stale state.

### 10.2. Checking Relationship-Write Permission Is as Important as Read Permission

Huy has permission to write ticket content but does not have `manage_access`. If the ticket update API lets Huy also submit:

```json
{
  "content": "In progress",
  "observerIds": ["u-binh"],
  "supportTeamId": "acme/tier2"
}
```

and the backend applies all fields without separate checks, Huy has changed access scope through a content-editing API.

Separate or explicitly guard fields that affect relationships. Changing the responsible team is not just editing metadata; it can open internal access to all members of the new team.

The `manage_access` policy also only tells who can initiate an operation. Business logic still needs to check whether the added person is valid, what scope is granted, and whether any rule forbids sharing.

### 10.3. Recording Cause and Actor

Two tuples with the same object, relation, and subject can originate from different administrative workflows. A system with audit requirements needs to track the source and reason of grants, even if audit data is stored outside the tuple triple.

If permissions come from multiple independent sources, removing one source's grant should not accidentally remove a valid permission from another source. The model or grant ledger must be designed sufficiently to handle each source's lifecycle.

## 11. Relationship Lifecycle and Permission Revocation

### 11.1. Creation

When Lan creates a ticket, the backend authenticates Lan, determines the tenant, and creates the requester relationship according to policy. The client must not declare someone else as requester unless there is a controlled on-behalf-of creation feature.

If the system needs to write both the ticket and the tuple in two different places, it must handle the state where one side succeeds and the other fails. An incompletely initialized ticket should not accidentally appear in a flow that bypasses access checks.

### 11.2. Modification

When reassigning from Huy to An, the system must consider:

- When is the old assignee relationship replaced?
- Does the old person still have another permission path?
- Is the new person eligible within the tenant?
- How are two concurrent assignment requests handled?
- When is the UI notified that the operation is complete?

A “delete old, add new” operation across two separate requests can create a gap or a two-assignee state. If business rules require atomicity, use appropriate transactional capabilities or a workflow that maintains the equivalent invariant.

### 11.3. Revoking One Path Does Not Guarantee Revoking All Permissions

Suppose Huy is also a member of Tier 1. When Huy's assignee relation is deleted, Huy can still read internal notes via the team.

Conversely, if Huy leaves the team while remaining assignee, Huy can keep permissions via direct assignment under the model being examined.

To answer “Can Huy still view?”, evaluate all current paths:

```text
Huy → assignee of ticket
Huy → member of support team → permission on ticket
Huy → another grant permitted by policy
```

Permission revocation is changing the outcome of the whole policy, not just deleting the first matching row of data found.

### 11.4. Deactivated Subject or Resource

When locking an account, the application must prevent that account from continuing to use permissions while also handling related sessions or credentials. A remaining tuple must not be treated as proof that the account is still active.

When deleting a resource, define how relationships are cleaned up or ensure IDs are not reused such that a new resource inherits old grants. Having the same display name does not mean two resources are the same.

Historical data can be retained for auditing under a retention policy, but must be separated from the set of relationships currently granting permissions.

## 12. Tenant Boundaries in Relationships

Suppose there are two tickets with the same business code:

```text
ticket:acme/T-482
ticket:beta/T-482
```

If the model uses only `ticket:T-482`, permissions can be mistakenly attached to another tenant's resource.

Even when IDs already include the tenant, the system still must prevent out-of-scope tuples:

```text
ticket:acme/T-482#support_team@team:beta/tier1
```

If the policy allows team members to read the ticket and there are no additional constraints, this tuple can open access to Beta's team. The string `acme/` does not create a control boundary on its own.

In systems forbidding cross-tenant sharing, the write workflow must reject that link. In systems with cross-tenant collaboration, an explicit guest or sharing policy with appropriate scope and lifecycle is needed.

Nor should one conclude “same tenant is sufficient permission”. Tenant is a coarse boundary; inside a tenant there are still private tickets, different support teams, and internal data parts that must be restricted.

## 13. Checking Relationships in the Backend Flow

The following pseudocode illustrates reading internal notes:

```text
principal = authentication.requireVerifiedPrincipal()

ticket = ticketRepository.findMetadata(ticketId)
requireTicketExists(ticket)

subject = identityMapping.resolveCanonicalSubject(principal)
resource = resourceMapping.canonicalTicket(ticket)

tenantPolicy.requireEligibleSubject(subject, ticket.tenantId)

decision = authorization.check(
    subject = subject,
    permission = "view_internal",
    resource = resource
)

if decision is not ALLOW:
    stopWithoutReturningInternalNotes()

return ticketRepository.readInternalNotes(ticket.id)
```

This is a processing flow description, not runnable SDK code.

Points to preserve in implementation:

- Subject comes from the authenticated principal.
- Resource comes from the actual object the backend will read.
- Permission is the specific action, not arbitrarily swapped by the client for an easier permission.
- Return internal notes only after receiving an appropriate allow.
- Timeouts or engine errors must not be used as grounds to return protected data.

An endpoint reading the public portion needs a different permission. Endpoints downloading attachments or exporting tickets also need appropriate permission checks rather than relying on the user having previously opened the page.

If caching is used, keys and update mechanisms must accurately reflect subject, resource, permission, and any factors affecting the decision. An allow result for Lan on the public portion must not be reused for Huy or for the internal portion.

A decision also applies at a point in time. If relationships change between check and critical data update, the application needs versioning, transactions, or re-checking matching business invariants; an earlier check does not guarantee state will stand still.

## 14. Stored Relationships, Derived Permissions, and Request-Time Facts

### 14.1. Directly Stored Relationships

```text
ticket:acme/T-482#assignee@user:u-huy
```

is direct assignment data. It may need to be persisted durably because it is part of current state.

### 14.2. Derived Permissions

```text
Huy has view_internal because Huy is assignee.
```

is the result of model evaluation. It is not necessary to store an extra separate `view_internal` tuple for Huy.

If all derived permissions are materialized without a corresponding update mechanism, permissions can linger after the source relation has been deleted. Such an optimization requires dedicated synchronization and revocation design.

Some engines allow specifying which relations accept direct assignment and which are derived only. This is a useful way to prevent directly granting a permission that business logic wants controlled through source relations. [Source: OpenFGA — Direct Relationships](https://openfga.dev/docs/modeling/building-blocks/direct-relationships).

### 14.3. Request-Time Facts

Some systems allow passing temporary relationships into a check request. When using that capability, the source of facts must be controlled just like stored data.

Do not convert a raw group list sent by the client into trusted relationships. If the backend uses group claims from a token, validate the token for its intended purpose and evaluate whether the claim is fresh enough to meet revocation requirements.

The fact that temporary data exists only for a single request does not make its impact small. Within that very request, it can still flip the decision from deny to allow.

## 15. Common Mistakes When Modeling Subject–Resource Relationships

| Mistake | Possible Consequence | Proper Mindset |
| --- | --- | --- |
| Taking subject from request body | Caller impersonates an authorized user | Use authenticated principal |
| Using email or name as durable ID | Permissions attach to wrong person after changes | Use stable identity mapping |
| Same tenant grants view of all tickets | Overly broad access within the organization | Check resource-scoped relations |
| Any connecting path yields allow | Deriving permissions via unrelated links | Accept only paths permitted by the model |
| Observer can read full payload | Internal notes leaked | Separate permissions and control returned data |
| Content edit permission includes grant edits | User expands their own access | Separately authorize relationship-modifying actions |
| Removing assignee revokes all permissions | Permissions remain via team or other grants | Evaluate all granting paths |
| Changing support team treated like label edit | Opens access to a new set of people | Assess authorization impact of structural relations |
| Tuple store enforces all invariants alone | Multiple assignees or cross-tenant links | Enforce business constraints in write workflows |
| Allow results cached indefinitely | Revoked permissions remain effective too long | Design freshness and decision updates |

These mistakes often stem from conflating business relationships, direct grants, and effective permissions. When investigating, clarify which layer is being discussed.

## 16. Reasoning Exercises and Expected Results

The following scenarios use the exact ticket data and policy from section 7. These are academic exercises, not results from running a real system.

### Scenario A: Mai Wants to Read Internal Notes

Mai is an observer. The `view_internal` permission includes only assignee and participants of the support team. With the given data, Mai satisfies neither branch and cannot read.

That Mai can see the public portion or knows the exact ticket ID does not change the conclusion.

### Scenario B: Huy Loses Assignee but Is Added as a Tier 1 Member

Huy can still read and write internally via the team. However, Huy cannot reassign the ticket because the `reassign` permission is reserved for the lead of the support team.

To determine effective permissions, look at the full new data, not just the event “assignee removed”.

### Scenario C: Ticket Moves from Tier 1 to Tier 2

If An had access only through Tier 1 membership, An will lose that permission path when the change takes effect. Tier 2 members may gain access according to the model.

However, Huy can still keep permissions if direct assignee has not changed. This is why team transfer and handler reassignment must be clearly defined in business logic.

### Scenario D: Lan Is Both Requester and Becomes a Tier 1 Staff Member

Lan may gain internal permissions through team membership if the system intentionally applies that policy. If business rules forbid ticket requesters from handling their own tickets, the current model does not yet express this separation-of-duties requirement.

Appropriate rules must be added and their impact assessed, rather than assuming the requester relation carries an inherent deny property.

### Scenario E: A Group in a Token Was Revoked at the Source

If decisions still use stale memberships from a token, the user may retain access for as long as those facts remain accepted. Define the authoritative source, validity window, and revocation mechanism according to system requirements.

The right question is not only “is the token valid?”, but also “are these relationship facts sufficiently trusted and fresh for the current decision?”.

When designing a relationship, state it as a complete sentence: **which subject has what relation with which resource, where does the relationship come from, who can change it, and what actions are derived from it**. Clearly answering those parts makes the model easier to explain and maintain as users, groups, and resources change.
