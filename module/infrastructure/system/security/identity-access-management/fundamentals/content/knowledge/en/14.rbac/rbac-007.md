# Default role

## 1. What is a default role?

In RBAC, permissions are grouped into roles, and roles are assigned to an identity within an appropriate scope. A **default role** is a role selected by the system to be assigned under a predefined policy when an event occurs, such as account creation or membership activation.

For example, a collaboration application specifies that new members who complete workspace onboarding receive the `BASE_MEMBER` role. This role only allows viewing basic workspace information and viewing one's own membership. Permissions to edit documents, invite others, and administer the workspace are granted through separate roles.

```text
Authenticated account
  + valid membership in workspace-a
  + onboarding conditions completed
  → assign BASE_MEMBER in workspace-a
```

What needs defining is not only the role name. Policy must answer: assigned to whom, when, in what scope, which permissions the role contains, and what happens when eligibility conditions no longer hold.

"Default role" is a product-dependent configuration concept. Some systems auto-assign one role; others auto-assign multiple roles or use default groups. For example, Keycloak's documentation describes default roles as automatically assigning role mappings when users are created or imported via identity brokering. One should not extrapolate one product's mechanism as mandatory behavior for all RBAC systems. [Reference: Keycloak — Using default roles](https://www.keycloak.org/docs/latest/server_admin/index.html#_default_roles).

## 2. Distinguishing commonly confused meanings

### 2.1. Default role vs. deny by default

Default role addresses **how an initial permission set is granted**. Deny by default addresses **how a decision is made when there is no basis to allow**.

The two concepts can coexist:

```text
BASE_MEMBER grants workspace.metadata.read.
BASE_MEMBER does not grant member.invite.

Request to read metadata of the right workspace → check conditions and potentially allow.
Request to invite member                        → deny unless another permission applies.
```

Having a default role does not mean every undeclared action is allowed. When a new endpoint appears, access to that endpoint still requires an explicit policy decision.

OWASP recommends deny by default and granting only permissions justifiable by business requirements. That principle still applies to signed-in users who have received a default role. [Reference: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 2.2. Default role vs. active role in a session

A person may be assigned multiple roles while activating only a subset in the current session. "Default role when opening a session" is the initial active role selection; it does not mean a new role was granted to that person.

For example, Lan is assigned `BASE_MEMBER` and `SUPPORT_OPERATOR`. Routine sessions use only `BASE_MEMBER`; when performing support work, Lan goes through activation for the remaining role. Session role selection must never exceed the roles Lan is actually authorized to use.

### 2.3. Default role vs. unauthenticated user access

Permission to read a public page can apply to unauthenticated visitors without creating a user or assigning a member role. Conversely, a role intended for accepted members should not apply to everyone who can open the sign-up page.

A system may name a role `GUEST`, but that name alone does not tell whether it is for anonymous visitors, authenticated users, or invited external members. Role definitions and assignment conditions must be read.

### 2.4. Default role vs. database DEFAULT values

A column with `DEFAULT 'MEMBER'` is merely a fallback value when inserting data. It does not check invitations, organizations, account status, or the creator's permissions.

In particular, when a principal can belong to multiple organizations, a `users.role` column cannot express per-organization roles. Access-granting policy needs a proper model and cannot be replaced by column defaults.

## 3. Designing a minimal baseline permission set

Default roles typically apply to a large number of identities. Thus, an overly broad permission in this role can become a shared privilege across almost all users in the applicable scope.

Start with the minimum tasks a newcomer needs after acceptance, rather than picking a friendly-sounding role like `USER` and keeping every permission inside it.

| Need in illustrative application | Permission | Supplemental condition |
|---|---|---|
| View one's own membership | `membership.read.self` | Matching principal and matching workspace |
| View workspace name and basic description | `workspace.metadata.read` | Active membership |
| Edit documents | Not in `BASE_MEMBER` | Requires editor role and resource policy |
| Invite others | Not in `BASE_MEMBER` | Requires separate member-management permission |
| Change others' roles | Not in `BASE_MEMBER` | Requires bounded administrative permission |
| View all organization documents | Not auto-granted | Requires decision per data classification |

This is a sample design, not a standard RBAC permission list. In another system, new members might not read any workspace data until an extra approval step finishes.

### Self-service permissions still need object bounds

The `membership.read.self` permission must be enforced by confirming the membership record belongs to the caller. Simply putting a `.self` suffix in the name does not enforce that bound.

Similarly, if the role allows editing one's personal profile, edits must be restricted to allowed fields. Do not let permission to edit a display name include modifying `roles`, `tenantId`, `accountState`, or access-control attributes.

### Read permissions can also be very broad

A default `READER` role is not automatically safer than every write role. If `read` covers reading all customer records, secrets, or financial reports, the impact remains large. Evaluate the data being read and actual scope, not just the verb in the permission.

## 4. Choosing the right moment to assign the role

Not every "user record exists" event proves the person is eligible to access an organization. Separate account lifecycle from membership lifecycle.

An illustrative flow could be:

```mermaid
stateDiagram-v2
    [*] --> AccountCreated
    AccountCreated --> MembershipPending: Start onboarding workflow
    MembershipPending --> MembershipActive: Valid confirmation and approval
    MembershipActive --> BaselineAssigned: Assign BASE_MEMBER in right workspace
    BaselineAssigned --> MembershipSuspended: Temporarily suspend membership
    MembershipSuspended --> MembershipActive: Restore via workflow
    BaselineAssigned --> MembershipRemoved: Leave workspace
    MembershipRemoved --> [*]
```

The diagram shows business milestones; it does not require storing exact matching state names in one table. What must hold is that workspace permissions cannot be used before onboarding conditions take effect, and must be blocked when membership is suspended or ended.

### Events needing separate policies

| Event | Question before assigning default role |
| --- | --- |
| Self-registration | Only self-service account access, or already joined an organization? |
| Accepting an invitation | Is the invitation still valid, for the right recipient and right workspace? |
| Admin-created user | Does the creator have authority over the target scope? |
| Identity system sync | Are the source and mapping rules trusted? |
| First SSO login | Which authoritative membership is the identity linked to? |
| Creating a service account | Which specific permission set does the workload need for its task? |

Do not use a "post-every-login" hook to auto-restore missing default roles without explicit rules. Such a hook could re-grant a role an administrator intentionally revoked.

## 5. Scope of the default role

In a multi-organization application, model a role assignment with all relevant components:

```text
principalId = u-42
role        = BASE_MEMBER
scopeType   = WORKSPACE
scopeId     = workspace-a
source      = DEFAULT_POLICY
policyVersion = baseline-v1
```

This role does not grant membership in `workspace-b`. If the user selects `workspace-b` via a header or query parameter, the server must still confirm permissions in that scope.

```text
Correct: Has BASE_MEMBER in workspace-a
         → evaluate corresponding permissions only in workspace-a.

Wrong:   Has BASE_MEMBER in some workspace
         → use as permission to access every workspace.
```

OWASP emphasizes that a client-supplied tenant ID is only a scope selector; the system must bind scope to server-verified identity and membership or authorization. [Reference: OWASP — Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

For an application-wide baseline role, keep clear which global functions it permits, such as operating on one's own account. Do not use a global role as proof that the caller is a member of every organization.

### Do not take the desired role from a sign-up request

Example request:

```json
{
  "displayName": "Lan",
  "workspaceId": "workspace-a",
  "role": "OWNER"
}
```

Clients may suggest a workspace or desired job if supported by business logic, yet the server must determine the granted role from authoritative policy. Do not map a `role` field in the request body directly into a role binding.

Even a role with a valid name in the catalogue is not enough to be granted. Role existence and user eligibility to receive the role are two separate questions.

## 6. Three implementation approaches and revocation consequences

### 6.1. Explicit role assignment at onboarding

When a user qualifies, the system creates a role binding with source `DEFAULT_POLICY`. Thereafter, requests use current bindings like any other role assignment.

The advantage is traceability of time, reason, and granting policy version. However, if the role is removed, sync processes must not blindly re-add it as "missing data."

### 6.2. Inferring baseline permissions from active membership

An application can specify that every active membership carries baseline permissions without creating individual bindings per person. This is a valid design choice if documented and enforced consistently.

The consequence is that baseline permissions cannot be revoked by deleting a binding that was never the source. Suspending a member or creating an exception must act on the exact state or rule used by policy.

### 6.3. Picking a role when no roles are found

An error-prone implementation pattern is:

```text
if role list is empty → treat as having BASE_MEMBER
```

An empty role list can happen because the user was never granted permissions, had all roles revoked, is pending, or queried the wrong scope. If query errors also collapse into an empty list, fallback behavior turns system failures into access grants.

Avoid this inference without precisely defining eligible subjects and revocation mechanisms. If you genuinely want all active members to have baseline permissions, express that rule directly and check membership, rather than guessing from an absence of roles.

| Choice | Source producing baseline permissions | Where must revocation act? |
|---|---|---|
| Explicit binding | Role assignment record | Binding and any other related permission sources |
| Membership-derived permissions | Policy based on active membership | Membership or policy conditions |
| Fallback on empty roles | Fallback rule | Must eliminate or tightly control the fallback rule itself |

A system may use multiple mechanisms simultaneously. When it does, sum all grant sources rather than assuming deleting one record is enough.

## 7. Java illustration: proposing a role from onboarding facts

The code uses Java 17 and chooses explicit binding assignment. It only proposes the default role when the account is active, membership is `ACTIVE`, and onboarding is approved under application policy.

```java
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class DefaultRolePolicy {
    public enum MembershipState {
        PENDING, ACTIVE, SUSPENDED, REMOVED
    }

    public enum Role {
        BASE_MEMBER
    }

    public record EnrollmentFacts(
            UUID principalId,
            UUID workspaceId,
            boolean accountActive,
            MembershipState membershipState,
            boolean onboardingApproved) {
        public EnrollmentFacts {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(workspaceId);
            Objects.requireNonNull(membershipState);
        }
    }

    public record ProposedBinding(
            UUID principalId,
            UUID workspaceId,
            Role role,
            String source,
            String policyVersion) {
    }

    public static Optional<ProposedBinding> proposeInitialBinding(
            EnrollmentFacts facts) {
        Objects.requireNonNull(facts);

        if (!facts.accountActive()) {
            return Optional.empty();
        }
        if (facts.membershipState() != MembershipState.ACTIVE) {
            return Optional.empty();
        }
        if (!facts.onboardingApproved()) {
            return Optional.empty();
        }

        return Optional.of(new ProposedBinding(
                facts.principalId(),
                facts.workspaceId(),
                Role.BASE_MEMBER,
                "DEFAULT_POLICY",
                "baseline-v1"
        ));
    }
}
```

The method does not accept client-chosen roles. Output contains only the policy-permitted baseline role, bound to the exact principal and workspace in input facts.

`EnrollmentFacts` must be constructed from server-verified data. A strongly typed record can still carry forged values if the application deserializes it directly from a registration request body.

`Optional.empty()` represents evaluated cases not yet eligible for the role. Data fetch failures, corrupted facts, or inability to build context must be handled as provisioning errors, never converted into valid facts or a stronger role.

The code only performs policy selection. It does not write to a database, consume invitations, prevent re-granting after revocation, or handle concurrent membership changes. Those belong to the surrounding transaction or provisioning workflow.

When handling subsequent business requests, the application still needs to check current account status, membership, role bindings, and resources. A validly created binding yesterday does not prove today's permission remains effective.

## 8. Granting roles safely under retries and concurrency

### 8.1. Safe idempotency

A "membership activated" event may be redelivered due to network failures or consumer restarts. The provisioning flow must avoid creating duplicate bindings or extra side effects from the same event.

Event IDs or an idempotency key tied to the specific onboarding event can be stored. Data constraints should also prevent duplicate bindings under the chosen model. However, preventing duplicate rows does not solve re-granting a revoked role.

For example:

```text
09:00  Event E1 processed, BASE_MEMBER granted.
10:00  Administrator revokes binding by valid decision.
10:05  E1 is redelivered.
```

If the consumer only checks "binding does not exist" and inserts, E1 can re-grant the permission at 10:05. The system needs to know E1 was already processed, or store state showing the revocation decision must be preserved.

Idempotency must consider task execution history, not merely the current presence of a permission record. If a user rejoins after leaving a workspace, the new join must also be distinguished from the old one.

### 8.2. Consistency between membership and binding

Suppose a service verifies membership is `ACTIVE`, and then membership changes to `REMOVED` before the binding is written. Without coordination, a binding could end up newly granted for a terminated join.

An implementation can use transactions combined with locking or version checks, depending on datastore and architecture. When membership and roles live in two systems, use a stateful workflow, controlled retries, and reconciliation. During incomplete windows, permission checks must still block ineligible states.

Do not mark onboarding complete for a feature requiring the role while ignoring a failed role assignment. Conversely, do not patch around errors by temporarily allowing everyone lacking a binding.

### 8.3. Permissions of the provisioning process

A consumer whose sole job is granting `BASE_MEMBER` does not need authority to assign all roles. Its workload identity can be restricted to the exact role group and scopes it handles.

Queue messages must also come from trusted sources and be validated. `workspaceId` or `approved=true` fields inside a payload do not prove the producer had authority to confirm joining that workspace.

## 9. Who is affected when the default role changes?

"Changing the default role" can refer to two very different changes.

### 9.1. Changing the role chosen for new grants

For instance, starting from a new policy effective date, new members receive `BASE_MEMBER_V2` instead of `BASE_MEMBER_V1`. With explicit bindings recorded at creation time, existing users may keep the old role unless migrated.

Do not assume every product behaves this way. A product might use composite roles or dynamic derivation so that changing the default affects existing accounts too. Verify actual mechanics before concluding impact scope.

### 9.2. Changing permissions of a role held by many users

If the same `BASE_MEMBER` is used by many people and the application resolves permissions from current definitions, adding a permission to the role can raise privileges for that entire population.

```text
Before:
BASE_MEMBER → workspace.metadata.read

After:
BASE_MEMBER → workspace.metadata.read, document.export
```

This change does not just help onboard newcomers. It can grant everyone holding the role the ability to export data as soon as the new policy takes effect at enforcement points.

### Version metadata does not freeze permission sets on its own

A binding with `policyVersion=baseline-v1` helps trace why it was granted. If the binding still points to a role whose permissions are edited in place, that version field does not create a snapshot of old permissions.

To preserve distinct permission sets by version, there must be a real mechanism separating them, such as versioned role definitions or version-resolved policies. Do not just put a version string in a log and treat permissions as frozen.

### A verifiable change workflow

Before applying, identify added or removed permissions, affected identity groups, related inherited roles, and how long caches retain stale permissions. If existing users need updating, treat it as an intentional migration with scoped reconciliation.

When updating new-grant configurations, avoid running a "sync default role for all accounts" job without accounting for departed users, suspended members, or explicit revocation decisions.

## 10. Revocation, suspension, and restoration

### 10.1. Suspension must affect runtime eligibility conditions

If the application stipulates that suspended memberships cannot access a workspace, every workspace entry path must evaluate that condition. Retaining bindings for history is not necessarily wrong, provided bindings cannot be used when membership is invalid.

If the system decides to delete bindings upon leaving a workspace, check remaining grant sources: group mappings, inherited roles, inferred baseline permissions, or roles assigned via other paths.

```text
Deleting one default binding
  does not mean
the permission has vanished from every grant source.
```

### 10.2. Tokens and caches must reflect revocation requirements

Roles or permissions may already be embedded in tokens, sessions, or caches. Changing a database record does not automatically edit already-issued content.

Design needs concrete targets for revocation latency and mechanisms to meet them: live membership lookup, permission versioning, session invalidation, or appropriately short lifetimes. For sensitive actions, live evaluation may be necessary instead of relying solely on cached data.

Do not treat an unexpired token as proof that membership remains active if system contracts do not guarantee that.

### 10.3. Restoring membership is not restoring all historical permissions

When a member is restored, baseline permissions may be re-granted if policy specifies. Sensitive roles previously granted temporarily or already expired must be evaluated separately.

Distinguish "restoring account usability" from "returning every role ever held." Using an old snapshot of all roles for restoration can bring back privileges that are no longer needed.

## 11. The first account and administrative roles

An application can allow the creator of a workspace to become its initial owner. That is a conditional decision of the workspace-creation operation, not a reason for every new account to receive `OWNER`.

The workspace-creation flow must verify the creator is allowed to create workspaces, link the owner to the exact new workspace, and guarantee consistent outcomes. Avoid generic rules like:

```text
no administrator found → promote the currently signed-in user to administrator
```

An empty query result can stem from misconfiguration, wrong scope, or unloaded data. Moreover, multiple concurrent requests can all see "nobody yet" if initialization is unprotected.

For system-wide administrators, use a dedicated bootstrap or recovery process with proper authority and audit trails. Never let self-registered accounts go through a privileged repair branch just because the system lacks a role or a record.

Likewise, default roles for interactive human users should not automatically apply to service accounts. Workloads need permissions for specific duties; creating a technical identity is not proof that it needs read access to general member data.

## 12. Verifying and auditing default role policies

### 12.1. Scenario matrix

Suppose the application uses explicit bindings, requires approved membership, and only grants `BASE_MEMBER` in the target workspace:

| Scenario | Expected outcome |
|---|---|
| Account exists, membership pending | Not yet granted workspace role |
| Account active, membership valid and approved | Proposes baseline role in right workspace |
| Client sends `role=OWNER` during sign-up | Does not alter the policy-selected role |
| User has baseline role in workspace-a, selects workspace-b | No permissions in workspace-b from old binding |
| Client swaps `principalId` to read another's membership | `.self` permission forbids that request |
| Role-grant event redelivered | Creates no duplicate side effects or re-grants of revoked access |
| Policy lookup service fails | Does not grant a fallback role to let request pass |
| Membership suspended while binding remains | Blocks workspace access per status condition |
| New endpoint has no permission granted to baseline role | Not automatically opened to default-role holders |
| Baseline role receives an added permission | Assesses existing user group receiving elevated permissions |

These scenarios guide verification during application implementation. Specific policies must still be agreed beforehand: join eligibility, readable data scope, and revocation requirements are decisions for each system.

### 12.2. Granting audit trail

A role assignment event can record:

```text
eventId       = membership-activation-812
principalId   = u-42
workspaceId   = workspace-a
role          = BASE_MEMBER
source        = DEFAULT_POLICY
policyVersion = baseline-v1
membershipRevision = 6
result        = ASSIGNED
```

When needed, record execution flow, timestamp, and approval decision identifier. Do not log login tokens or verbatim invitation tokens just to prove they were checked.

Denial or grant decision trails do not replace business access logs. One log records that a role was assigned; another records which role or policy was used to authorize an operation on a resource.

## 13. Applied exercise

A project management application allows users to self-create accounts. Users become workspace members only after accepting a valid invitation. New members may view workspace metadata and their own membership; they must not read project documents unless they have joined the project.

Design the default role policy and explain the following cases:

1. Does a user who verified their email but has not accepted an invitation receive a workspace role?
2. Can a user who accepted an invitation to workspace-a access workspace-b by changing a header?
3. An administrator revokes the baseline role, and then an old invitation-acceptance event is redelivered—how is it handled?
4. If every active member should always have baseline permissions, how should that rule be expressed and how should suspension work?
5. When adding document-read permission to the baseline role, which existing users might be affected?

In your answers, keep identity authentication evidence, workspace join evidence, and role-grant decisions distinct. These three elements can appear in the same onboarding flow without substituting for one another.

A complete design must show both the permission-granting path and the path by which permissions cease to take effect. A default role then becomes a baseline permission policy with clear scope and lifecycle, traceable from eligibility conditions to allowed actions.
