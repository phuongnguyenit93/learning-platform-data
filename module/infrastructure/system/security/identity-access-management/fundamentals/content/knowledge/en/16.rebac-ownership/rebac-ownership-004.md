# Organization Membership

## 1. What Is Organization Membership in IAM?

Organization membership is a relationship defining that a subject belongs to an organization in an application. This relationship answers the question: “What standing does this user hold in the organization under consideration, and is that standing still valid?”.

In a multi-customer SaaS system, one account can participate in multiple organizations. Lan may be an administrator of organization An Phát while simultaneously being an ordinary member of organization Bình Minh. Both standings attach to the same login identity, yet they produce different permission scopes.

Successful login proves an identity under the implemented authentication mechanism. Membership adds a business relationship. Permissions to read documents, invite members, or transfer ownership still must be determined from membership, roles, and relationships with specific objects.

In ReBAC — Relationship-Based Access Control — membership is typically an edge in the relationship graph. Permissions can be derived from that edge when the authorization model defines corresponding inference paths. [OpenFGA's User Groups documentation](https://openfga.dev/docs/modeling/user-groups) illustrates assigning permissions to a member set and checking permissions of individuals in that set.

This lesson uses a custom-designed B2B document application to explain membership. Status names, data fields, policies, and code in the examples are not mandatory schemas of any IAM vendor.

## 2. Distinguishing Organization, Tenant, Team, and Ownership

| Concept | Meaning in the Example | What It Does Not Automatically Imply |
| --- | --- | --- |
| Organization | Unit of collaboration and member management, such as a customer company | Does not automatically grant permissions on every company object |
| Tenant | Isolation scope for application data and operations | Does not always coincide 1:1 with a legal entity or organization |
| Team | Working group inside an organization | Does not automatically grant organization administration roles |
| Membership | Relationship between subject and organization, with status and scope | Not a global single-valued attribute |
| Organization role | Role tied to membership, such as `MEMBER`, `ADMIN`, `OWNER` | Not valid in another organization |
| Resource ownership | Ownership relationship over a resource, such as document owner | Does not automatically allow managing organization membership |

For clarity, this lesson's example maps one organization to one data tenant. That is a design choice for the example. If a product has multiple organizations inside one tenant or a multi-level model, its mapping and permission boundaries must be specified separately.

Within an identity provider, the word “tenant” can also refer to a provider configuration area. Someone administering that configuration area is not thereby an administrator of every customer organization in the application.

Similarly, organization owner is a product-defined administrative role. It is not automatically synonymous with owner of every document. Managing billing, changing members, exporting data, and reading confidential documents may require different capabilities.

## 3. Placing Membership in the Right Place in the Data Model

### 3.1. One User, Multiple Memberships

A hard-to-scale model places a single `organizationId` and `role` on the user table:

```text
User:
    id = lan
    organizationId = org-a
    role = ADMIN
```

When Lan joins `org-b`, the system can no longer tell which role applies to which organization. Overwriting `organizationId` can lose the prior standing; keeping a global role can cause administrative permissions to be misused in the wrong organization.

A separated relationship model expresses this more cleanly:

```text
Principal:
    id
    accountStatus

Organization:
    id
    status

Membership:
    id
    organizationId
    principalId
    state
    roles
    membershipKind
    validUntil
    version
```

In the example, `membershipKind` distinguishes employees from collaborating guests. It does not grant permissions on its own; policy must specify what each kind means. `validUntil` allows time-bounded memberships. `version` supports change detection and stale-data control.

### 3.2. Identity Binding and Uniqueness

Tie membership to a stable internal principal identifier. When federating multiple identity providers, the backend can map verified `(issuer, subject)` pairs to an internal principal. Do not treat the same subject string from two different issuers as the same person.

Email can serve for contact and sending invitations, but can change or be reassigned. Do not use email as sole proof to automatically merge an account into all historical memberships. Account linking workflows must verify control and follow appropriate policy.

A design keeping one current membership record per `(organizationId, principalId)` pair can enforce a unique constraint on that pair. Change history is stored separately. If the design allows multiple membership periods, identify each period and prevent unintended overlapping active states.

### 3.3. Invitations Should Be Distinguished from Active Membership

Example separating invitations from membership:

```text
Invitation:
    id
    organizationId
    recipientBinding
    requestedRole
    expiresAt
    status
    tokenVerifier
    version
```

An invitation in the `PENDING` state does not yet create access permissions. Only after the recipient authenticates and accepts under proper conditions does the backend create or transition the membership to `ACTIVE`.

Another design might store membership with an `INVITED` state. The essential point is that authorization logic must not treat an invited record as an active membership.

## 4. Example: One Identity Across Two Organizations

Suppose the application has the following records:

| Principal | Organization | Membership Status | Role |
| --- | --- | --- | --- |
| Lan | `org-a` — An Phát | `ACTIVE` | `ADMIN` |
| Lan | `org-b` — Bình Minh | `ACTIVE` | `MEMBER` |
| Bình | `org-a` — An Phát | `SUSPENDED` | `MEMBER` |
| Chi | `org-a` — An Phát | `ACTIVE` | `MEMBER`, guest collaborator kind |

Several resources belong to the two organizations:

| Resource | Owning Organization | Sharing in Example |
| --- | --- | --- |
| `doc-public-a` | `org-a` | Shared with members of `org-a` |
| `doc-private-a` | `org-a` | Direct view permission assigned only to Lan |
| `doc-public-b` | `org-b` | Shared with members of `org-b` |

From this data, Lan may have member-management permission in `org-a` but not in `org-b`. Bình does not receive active member permissions in `org-a`. Chi must be evaluated under the policy applying to guest-kind memberships; the label “guest” by itself does not determine which documents can be read.

For the formulas that follow, the example uses only active membership and document permission conditions. If a product needs to restrict guest collaborators more than employees, that condition must be added explicitly.

## 5. Membership Is an Edge; Permission Is a Derivation Path

### 5.1. Graph Representation

Relationships can be written in illustrative notation:

```text
organization:org-a#member@user:lan
organization:org-b#member@user:lan
document:doc-public-a#organization@organization:org-a
document:doc-private-a#viewer@user:lan
```

Read the first line as “Lan has the member relation with org-a”. This notation only helps illustrate edges; it is not an API command to copy verbatim into every relationship engine.

```mermaid
flowchart LR
    L[Lan] -->|membership ACTIVE, ADMIN| A[Organization org-a]
    L -->|membership ACTIVE, MEMBER| B[Organization org-b]
    X[Binh] -.->|membership SUSPENDED| A
    DA[Document A] -->|belongs to| A
    DB[Document B] -->|belongs to| B
    L -->|direct viewer| P[Private Document A]
    P -->|belongs to| A
```

A suspended edge may still be kept in the business store for history, but must not be used as proof of active membership. If the relationship store represents only active edges, the projection into that store must reflect this state.

### 5.2. Illustrative Access Formula

The example chooses this policy: every read of an internal document requires active membership in the organization owning the document, together with a permission-granting path on the document.

```text
CanRead(user, document, contextOrg) =
    AccountActive(user)
    AND OrganizationActive(contextOrg)
    AND OrganizationOf(document) == contextOrg
    AND ActiveMembership(user, contextOrg)
    AND (
        DirectViewer(user, document)
        OR SharedWithMembers(document, contextOrg)
    )
```

Where:

```text
ActiveMembership(user, org) =
    Membership(user, org).state == ACTIVE
    AND (no validUntil OR now < validUntil)
```

`SharedWithMembers(document, org)` is an explicit grant to the member set of that organization. A `document` belonging to `org` does not create this grant automatically. Private documents can still belong to the organization while only certain members can view them.

With the formula above, a direct viewer relationship does not bypass the membership condition. When Lan leaves the organization, a leftover viewer edge is not enough to continue reading internal documents. This is the chosen policy for the lesson, not a default law of all ReBAC systems.

If the product supports sharing with people outside the organization, design a separate external sharing branch with scope, expiration, and revocation capabilities. Do not silently drop the membership requirement across the whole application just to support one exception.

### 5.3. Organization Context of a Request

Lan belongs to both `org-a` and `org-b`, yet a request needs to know which scope it is acting within. Do not take the union of all permissions across all organizations and use that result for any object.

For example, when Lan is in the `org-b` context, a request to manage `org-a` members must be blocked or switched through a properly verified context flow. An `ADMIN` role in `org-a` must not become an `ADMIN` role in an `org-b` session.

OpenFGA provides guidance on combining permissions with organization context in [Authorization Through Organization Context](https://openfga.dev/docs/modeling/organization-context-authorization). In this lesson's application, context is per-request data validated by the backend, not a global `currentOrganization` field mutated on the user account.

Two browser tabs can work in two different organizations. Writing “current organization” to a global variable or shared record can cause one tab to alter the other tab's scope. Context must be bound to the request, session, or token according to design and re-verified in the backend.

## 6. Separating Membership from Roles and Administrative Permissions

Membership represents participation; roles describe a set of capabilities within the organization scope. Roles can be represented as a field on membership or as relations like `organization#admin`. In either approach, validity conditions must be specified.

Example chosen rule:

```text
CanManageMembers(actor, targetOrg, contextOrg) =
    AccountActive(actor)
    AND OrganizationActive(targetOrg)
    AND targetOrg == contextOrg
    AND ActiveMembership(actor, targetOrg)
    AND HasRole(actor, targetOrg, ADMIN or OWNER)
```

This does not state that ADMIN can assign every role. Creating regular members and transferring the OWNER role have different impact levels. For instance, ADMIN might invite MEMBER, while assigning ADMIN or transferring OWNER requires separate capabilities, step-up authentication, and a dedicated workflow.

| Operation | Conditions Requiring Separate Definition |
| --- | --- |
| Invite MEMBER | Invite permission, organization scope, recipient eligibility |
| Assign ADMIN | Who can grant admin roles and is approval needed? |
| Suspend member | Who can suspend whom; are there exceptions for owners? |
| Remove last owner | How to ensure the organization retains valid administrators |
| Transfer ownership | Recipient confirmation, authorization checks, and consistent switch |
| Change own role | Is it blocked to prevent self-escalation? |

Last-owner preservation is a design invariant, not just a UI check. If two owners simultaneously leave the organization, both requests may count another owner remaining and both depart, leaving the organization ownerless. The invariant must be protected in transactions or appropriate synchronization mechanisms.

Membership administration permissions also do not automatically grant permission to read all confidential documents. If a product allows administrators special access, that access path requires its own policy and audit trail.

## 7. Membership Lifecycle

The example uses the following effective states:

| State | Meaning | Grants Membership-Based Permissions in Example? |
| --- | --- | --- |
| `ACTIVE` | Joined and not deactivated | Possibly, if unexpired and policy is met |
| `SUSPENDED` | Access standing temporarily suspended | No |
| `REMOVED` | Membership has ended | No |

Invitations have their own lifecycle: `PENDING`, `ACCEPTED`, `EXPIRED`, `REVOKED`. These are custom-defined names to explain the workflow.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Accept valid invitation or permitted provisioning
    ACTIVE --> SUSPENDED: Suspend
    SUSPENDED --> ACTIVE: Permitted restoration
    ACTIVE --> REMOVED: Leave or removed
    SUSPENDED --> REMOVED: Terminate membership
    REMOVED --> [*]
```

A membership with `validUntil` also loses effect once expiration time arrives, even if a background job has not yet updated the status label. Do not wait for a cron job to run before stopping access for an expired membership.

In the example, rejoining after `REMOVED` is a new authorization period. The backend increments the version or creates a new membership with a new identifier and re-evaluates roles, team grants, and direct permissions. Do not automatically restore all prior privileges merely because the user and organization pair is the same.

## 8. Member Invitation and Acceptance Flows

### 8.1. Creating an Invitation

The backend authenticates the actor, verifies the actor's membership in the target organization, and checks capability for the invited role. The actor sending `organizationId` does not mean the actor can manage that organization.

Invitations must bind to the organization, recipient per the chosen mechanism, requested role, and expiration time. If a secret token is used, protect the token in storage, transit, and logs; store a one-way verifier instead of the raw token.

Do not accept `{ "role": "OWNER" }` and write it straight into membership merely because the actor has permission to invite regular users. The backend must restrict which roles the actor can grant and their corresponding conditions.

### 8.2. Accepting an Invitation

An illustrative workflow:

```text
1. Authenticate the accepting user.
2. Verify the invitation token or proof.
3. Verify the target organization is active.
4. Verify the invitation is unexpired, unrevoked, and unused.
5. Verify current identity matches recipient binding conditions.
6. Re-verify grant permission under currently active policy.
7. Create or activate membership and mark the invitation used.
8. Record audit log and synchronize authorization data per designed mechanism.
```

Conditions at step 6 must be explicitly stated. For example, policy may require the inviter to still hold capability to grant the corresponding role, or require new approval if policy changed. Never assume old invitations stay valid indefinitely after the actor loses permissions.

Marking the invitation used and activating membership must be protected against two concurrent acceptances. Transactions and conditional updates on state plus version can be used. If membership already exists, the flow must produce an idempotent result or explicitly reject, never silently escalate roles.

### 8.3. Auto-Joining via Domain or SSO

Matching an email domain suffix is not enough to conclude a user is allowed to join an organization. Domains can belong to multiple partners, accounts may be guests, or enterprises may have dedicated onboarding rules.

Auto-joining should happen only under a configured provisioning policy: domain verified by the system's mechanism, trusted identity provider, accurate organization mapping, and appropriate default role. Membership status should continue reflecting changes from the authoritative source.

Successful SSO solves part of authentication. It does not automatically decide all permissions in the application. If the application trusts a claim to create membership, specify issuer, audience, mapping, and conditions for creating or revoking that relationship.

## 9. Checking a Document Access Request

Suppose Lan calls:

```http
GET /organizations/org-a/documents/doc-private-a
Authorization: Bearer <access-token>
```

The path supplies the selected organization. The backend still must verify the token, identify the principal, and check the principal's current standing in that organization. This is also the principle of server-verified tenant context described in the [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

Illustrative flow:

```text
AuthenticatedPrincipal = verify token or session
SelectedOrg = org-a from route, treated as choice to verify
Membership = look up by (SelectedOrg, AuthenticatedPrincipal.id)
Organization = fetch org-a status from authoritative source
Document = look up by (SelectedOrg, doc-private-a)
Decision = evaluate membership and document permissions
Return data only when Decision permits
```

There is no need for the client to send role or membership state. If the client sends those fields anyway, the backend must not use them as permission proof.

Document queries must be constrained by the verified organization. Data representations vary, but an illustrative SQL query is:

```sql
SELECT id, organization_id, shared_with_members
FROM documents
WHERE organization_id = :verified_organization_id
  AND id = :document_id;
```

This query fetches metadata required for evaluation, not a complete authorization layer. After confirming the document's organization, still check specific document permissions. Parameterized queries prevent one class of injection bugs, but do not prove permission for the passed organization value.

Between check time and content retrieval, the document might change organization or grants. The execution path needs snapshots, versions, or transactions matching required consistency. Never check one document and then use another document ID at the data-return step.

## 10. Java Illustration of Scoped Membership Conditions

The Java 17 example below illustrates the document-reading formula described above. All input objects must be constructed by the backend from authenticated identities and trusted data. The snippet does not implement token verification, repositories, caches, relationship engines, or transaction management.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public class OrganizationMembershipExample {
    enum MembershipState { ACTIVE, SUSPENDED, REMOVED }

    record Principal(String id, boolean active) {
        Principal {
            Objects.requireNonNull(id, "id");
        }
    }

    record Organization(String id, boolean active) {
        Organization {
            Objects.requireNonNull(id, "id");
        }
    }

    record Membership(
            String organizationId,
            String principalId,
            MembershipState state,
            Instant validUntil) {
        Membership {
            Objects.requireNonNull(organizationId, "organizationId");
            Objects.requireNonNull(principalId, "principalId");
            Objects.requireNonNull(state, "state");
        }

        boolean activeAt(Instant now) {
            return state == MembershipState.ACTIVE
                    && (validUntil == null || now.isBefore(validUntil));
        }
    }

    record Document(
            String id,
            String organizationId,
            boolean sharedWithMembers,
            Set<String> directViewers) {
        Document {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(organizationId, "organizationId");
            directViewers = Set.copyOf(directViewers);
        }
    }

    static boolean canRead(
            Principal principal,
            Organization contextOrganization,
            Membership membership,
            Document document,
            Instant now) {
        Objects.requireNonNull(now, "now");

        if (principal == null || contextOrganization == null
                || membership == null || document == null) {
            return false;
        }

        return principal.active()
                && contextOrganization.active()
                && contextOrganization.id().equals(document.organizationId())
                && contextOrganization.id().equals(membership.organizationId())
                && principal.id().equals(membership.principalId())
                && membership.activeAt(now)
                && (document.sharedWithMembers()
                    || document.directViewers().contains(principal.id()));
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-26T03:00:00Z");
        Principal lan = new Principal("user-lan", true);
        Organization orgA = new Organization("org-a", true);
        Organization orgB = new Organization("org-b", true);

        Membership lanA = new Membership(
                "org-a", "user-lan", MembershipState.ACTIVE, null);
        Membership lanB = new Membership(
                "org-b", "user-lan", MembershipState.ACTIVE, null);
        Membership suspendedA = new Membership(
                "org-a", "user-lan", MembershipState.SUSPENDED, null);

        Document privateA = new Document(
                "doc-private-a", "org-a", false, Set.of("user-lan"));

        System.out.println(canRead(lan, orgA, lanA, privateA, now));
        System.out.println(canRead(lan, orgB, lanB, privateA, now));
        System.out.println(canRead(lan, orgA, suspendedA, privateA, now));
        System.out.println(canRead(lan, orgA, lanB, privateA, now));
    }
}
```

Expected output:

```text
true
false
false
false
```

The first call satisfies matching-organization membership and has a viewer grant. The second uses a context different from the document's organization. The third has a suspended membership. The fourth attempts to use `org-b` membership for an `org-a` document and context.

The crucial point is checking both `membership.principalId` and `membership.organizationId`, not just `state == ACTIVE`. A valid membership record belonging to someone else or another organization is not proof for the current request.

The example uses Boolean for brevity. In a real service, missing membership, expired membership, and data-source timeouts should be distinguished for logging and operations. When sufficient authorization evidence is absent, the enforcement layer must not allow access merely for lack of an explicit deny result.

The timestamp `now` must come from a controlled server source. Letting the client pass a past timestamp to bypass `validUntil` defeats membership expiration checks.

## 11. Team Membership and Inheritance Inside an Organization

An organization may contain many teams, each shared on certain documents. When adding a team-based permission branch, keep organization boundaries intact:

```text
TeamGrant(user, document, org) =
    there exists team T such that:
        TeamOrganization(T) == org
        AND MemberOfTeam(user, T)
        AND SharedWithTeam(document, T)

CanRead = general conditions on account, organization, and membership
          AND (DirectViewer OR SharedWithMembers OR TeamGrant)
```

Team membership must be a managed relationship, not a client-declared team list. If nested teams are allowed, define which relationships are derived, depth limits, cycle prevention, and the impact when a team changes organization.

A “parent organization–child organization” relationship also does not default to permission inheritance. A user who is a member of a parent organization does not automatically become a member of every child organization. If a product needs this capability, the model must define the derivation path and which permission types traverse it.

[OpenFGA's Parent-Child Objects documentation](https://openfga.dev/docs/modeling/parent-child) presents how a relationship on a parent object affects permissions on child objects under an authorization model. In this lesson's example, whether to inherit remains a business decision that must be written into policy.

Do not use the same label `owner` for team owner, organization owner, and document owner and then assume they grant interchangeable permissions. Each relationship must bind to its object type and the operations it governs.

## 12. Authoritative Data Source and ReBAC Projection

Membership may be managed in the application, an identity provisioning system, or a dedicated relationship store. What must be decided upfront is which source determines truth when two sources disagree.

The example chooses the business membership table as the authoritative source. The relationship store keeps only a projection of active relationships for faster graph queries. Separating where business data and authorization data live is also discussed in [OpenFGA: Source of Truth](https://openfga.dev/docs/best-practices/source-of-truth).

An illustrative synchronization workflow:

```text
Business transaction:
    update membership + increment version
    write event to outbox

Consumer:
    receive event
    check organization, membershipId, generation, and version
    update or delete corresponding edge in relationship store
    record application idempotently
```

Outbox stores business changes together with outbound events in one transaction of the source store. It does not make two data stores into a single atomic transaction. Retries, deduplication, ordering control, and reconciliation are still needed.

For example, membership at version 12 is removed, yet the consumer later receives a version 11 membership-creation event. If the consumer fails to detect stale data, the user can be re-added unintentionally. Per-membership event ordering, orchestration-layer version fencing, or an equivalent designed mechanism can be used; do not assume every relationship engine natively provides compare-and-set on application versions.

If a new membership period is created, a new generation or identifier is needed to distinguish it from the removed period. A consumer seeing version restart at 1 could misread ordering without a period identifier.

More importantly, define read policy while the two stores are out of sync. In an example requiring suspension to take effect at the source before graph update, the backend can check current membership at the authoritative source as a mandatory guard before evaluating grants in the graph.

This approach has a cost and does not automatically guarantee absolute consistency across multiple services. If the guard also uses a cache, cache latency must be factored into the revocation commitment. Do not claim instant revocation merely because an event was placed in a queue.

## 13. Membership Revocation and Leftover Permissions

Suppose Lan is removed from `org-a`, while the following data still exists:

```text
Old access token has not expired.
Edge document:doc-private-a#viewer@user:lan has not been deleted.
Document-read decision cache still holds Permit.
Document-export job is waiting in the queue.
WebSocket remains open.
```

Deleting one membership row does not ensure these access paths stop immediately. Examine where membership is re-checked, where stale decisions are used, and the validity window of each mechanism.

In this lesson's model, the mandatory `ActiveMembership` condition blocks leftover direct grants when membership check data is sufficiently fresh. However, if Lan rejoins, those old grants could produce permissions again. Therefore, clean up grants or bind them to membership generation per the chosen policy.

| Channel | Questions to Resolve on Revocation |
| --- | --- |
| New HTTP requests | Check current membership or trust old token only? |
| Refresh tokens or sessions | Stop issuing new sessions or organization contexts? |
| Permission cache | What is the invalidation method and maximum lag? |
| Relationship store | Has the consumer deleted the edge; could old events re-add it? |
| WebSockets and data streams | When to re-check, disconnect, or downgrade the connection? |
| Background jobs | Check permissions at job creation, execution, or both? |
| API keys and workload identities | Which subject owns that credential and what is its organization scope? |

Do not automatically delete an organization's service account merely because the person who created it leaves the organization. Workload identities need separately defined ownership and lifecycles. Conversely, credentials genuinely representing a user must be evaluated under that user's revocation policy.

For jobs running on behalf of a user, the example may require re-checking membership at execution time. A job operating under an independently authorized service identity must be evaluated under its own authorization model, never impersonating a user with an expired membership.

## 14. Caching, Tokens, and Consistency Levels

### 14.1. Scoping Membership Caches Properly

A key containing only `userId` cannot distinguish Lan as ADMIN in `org-a` from MEMBER in `org-b`. Membership caches must at least represent organization scope along with principal, and need appropriate validity bounds.

```text
membership-cache-key = organizationId + principalId

authorization-cache-key may also need:
    action + resourceId + membershipVersion
    + resourceVersion + policyVersion + sessionContext
```

If versions cannot be looked up while preserving performance, explicitly state cache limits instead of assuming versions self-update. For time-bounded memberships, caches must not keep validity past `validUntil`. Invalidation propagation delay and cross-instance sync both affect actual revocation time.

### 14.2. Tokens Carrying Organization Information

A token with signed organization claims can help bind context by design. The backend still must run required token validation checks and understand what the claim guarantees. A valid signature does not prove membership has not changed after the token was issued.

Do not place all roles from all organizations into one flat `roles` array and then use `contains("ADMIN")` to administer the current organization. Keep `(scope, role)` pairs, or issue context aligned with how the application checks permissions.

Switching organizations in the UI might require exchanging tokens or simply issuing requests with a new backend-verified context; that depends on the session model. Either way, client-selected values must pass corresponding standing checks.

### 14.3. How Fresh Must Relationship Reads Be?

Some engines offer latency-vs-freshness tradeoffs. For example, [OpenFGA's Query Consistency Modes](https://openfga.dev/docs/interacting/consistency) distinguish a cache-preferring mode from a mode querying the engine's database directly.

Choosing a fresher read mode in the relationship store does not fix membership events not yet delivered from the business store to the relationship store. Freshness must be evaluated end-to-end across the chain: source update, event emission, consumer, relationship store, application-side caches, and the decision being used.

## 15. Administration, Auditing, and Concurrent Requests

Modifying membership is a permission-modifying operation. The backend must record the executing actor, organization, affected principal, action, before–after state, before–after roles, version, and outcome.

```json
{
  "eventType": "membership.suspended",
  "organizationId": "org-a",
  "membershipId": "membership-72",
  "targetPrincipalId": "user-binh",
  "actorPrincipalId": "user-lan",
  "before": { "state": "ACTIVE", "version": 6 },
  "after": { "state": "SUSPENDED", "version": 7 },
  "requestId": "req-301",
  "outcome": "APPLIED"
}
```

Do not log invitation tokens, access tokens, or authentication secrets in audit logs. An administrator of `org-a` must also not read `org-b` membership logs merely for holding an ADMIN role in one place.

An update API can take an expected version and apply only if the record has not changed. When versions differ, the backend returns a conflict response and requires re-reading rather than overwriting newer changes. Version checks protect only invariants bound to that record or transaction; the last-owner invariant requires controls over the organization's owner set.

Cases where the actor's permissions are revoked while modifying someone else's membership must also be handled. Checking at request start and writing much later can leave a gap. Re-checking or using transactions and constraints fitting the permission store can be used; distributed systems must disclose actual consistency bounds.

In anti-self-escalation design, the actor field must come from authenticated identity, never a client-sent `actorId`. Separating profile-editing APIs from role-changing APIs prevents an ordinary update payload from inadvertently writing permission fields.

## 16. Test Matrix for Organization Membership

These are suggested scenarios to test the design, not a claim that the code and infrastructure in this lesson have been executed.

| Scenario | Expected Result Under Lesson Model |
| --- | --- |
| Lan active in `org-a`, document shared with `org-a` members | Allowed to read when general conditions are valid |
| Lan is member, private document has no grant for Lan | Denied |
| Lan has direct viewer, membership suspended | Denied |
| Lan in `org-b` context, reads `org-a` document | Denied |
| Using someone else's active membership | Denied |
| Using active membership of another organization | Denied |
| Lan ADMIN in `org-a` but MEMBER in `org-b`, invites to `org-b` | Denied if MEMBER lacks invite capability |
| Accepting an expired or revoked invitation | Does not activate membership |
| Two concurrent requests using one invitation | Does not create two memberships or unintentionally escalate role |
| `validUntil` equals current time | Expired per the chosen time interval |
| Remove member then receive stale re-add event | Does not restore permissions from stale event |
| Leave then rejoin | Does not auto-restore historical grants outside policy |
| Two owners leave organization simultaneously | Invariant retaining a valid owner is protected |
| Two tabs using two organizations | Context does not bleed between requests |
| Cache holds stale data after suspension | Behavior meets revocation latency commitment |
| Membership source times out | Does not grant permission merely due to missing check result |

Test direct backend invocation paths, role-change APIs, file downloads, data exports, and relevant background jobs. A UI screen displaying the right organization list does not prove every endpoint preserves boundaries.

For list queries, check both organization scope and sharing conditions. Fetching all documents in the organization and returning counts, previews, or download paths before filtering permissions can already leak private document information.

## 17. Common Mistakes

| Mistake | Problem | Better Expression |
| --- | --- | --- |
| Placing a global ADMIN role on B2B users | Admin permissions misused in another organization | Roles tied to membership and specific organization |
| Assuming members can view all resources | Private documents become public to org | Membership is baseline eligibility; resource grants evaluated separately |
| Checking only `state == ACTIVE` | Misusing another person's or organization's membership | Check principal, organization, status, and expiration |
| Treating email domain as approved membership | Unauthorized users can be auto-added | Explicit provisioning policy and verified source mapping |
| Creating member edge immediately upon sending invite | Unaccepted user already gains permissions | Include only active membership in permission paths |
| Deleting membership while ignoring caches and tokens | Old permissions persist via other channels | Design per-channel revocation and measure latency |
| Ignoring leftover direct grants upon rejoining | Old privileges reappear | Clean up grants or bind to membership period |
| Consumer applies events without version checks | Stale events can restore deleted edges | Enforce generation, ordering, and idempotency |

## 18. Self-Check Exercises

1. Lan is ADMIN in organization A and MEMBER in organization B. Why is `roles.contains("ADMIN")` insufficient to let Lan invite members into B?
2. A document belongs to A but is shared directly only with Bình. Chi is an active member of A. Under this lesson's formula, can Chi read it?
3. Bình's membership is suspended while the viewer edge has not been deleted. Which condition in the formula blocks Bình, and what happens if the membership source still has a stale cache?
4. An invitation was sent before the inviter lost administrative permissions. Which conditions must the system explicitly enforce when the recipient accepts the invitation?
5. Why does reading the relationship engine's database directly still fail to guarantee seeing a membership just deleted in the business store?
6. When someone leaves and rejoins an organization, which grants and credentials must be reviewed before restoring permissions?

Reference hints: administrative permissions must be bound to the operation's organization; membership does not automatically grant private document access; membership guards help only when data freshness meets requirements. Dual-store synchronization and rejoining both require clear policies on versions, validity, and historical permissions.

A trustworthy membership needs the right subject, the right organization, a valid status, and a clear administrative source. In ReBAC, that information must be placed into scoped permission-derivation paths and respected across enforcement, caching, and revocation.
