# Tenant support boundaries in account recovery

## 1. Why does recovery support need explicit tenant boundaries?

In a multi-tenant platform, an organization's support staff may need to help users who lose a password, MFA, passkey, or authentication device. That support permission must not become permission to access or modify another organization's accounts.

**Tenant support boundaries** are the limits on subjects, resources, actions, data, and time that support teams may exercise when handling recovery. Boundaries must be enforced on the server and dependent systems, not merely by hiding buttons in the UI.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, tenant support must coordinate with identity verification, risk assessment, one-time tokens, anti-abuse, and session controls. Support roles permit performing certain tasks, yet do not by themselves prove the requester owns the account or authorize bypassing recovery gates.

For example, tenant A is an enterprise and tenant B is a school. Linh may be a member of both. A's support staff may help Linh access A's resources within their granted scope. That does not implicitly allow this staff member to change the password of a shared identity and thereby control Linh's access in B as well.

A complete authorization condition must evaluate multiple factors:

```text
Allow support action =
    valid staff identity
    AND assigned to the exact tenant and case
    AND authorized for the exact account, resource type, and action
    AND requester's evidence satisfies policy
    AND risk, approval, and expiration conditions remain valid
    AND side effects do not exceed the permitted scope
```

## 2. Distinguishing tenant, member, and authentication principal

A common mistake is treating every account listed in a tenant's membership directory as having credentials governed by that tenant's administration. Real architectures can differ.

| Model | Authentication scope | Consequence for support |
| --- | --- | --- |
| Separate accounts per tenant | Credentials are bound to a specific tenant | Local handling rights may be granted if policy permits |
| Platform-wide identity, multiple memberships | One principal used to access multiple tenants | Tenant admin does not automatically hold authority to reset global credentials |
| Identity managed by federated organization | Authentication is performed by an authoritative identity provider | Support must respect identity-source boundaries and federation settings |
| Guest or collaborator accounts | Tenant member whose subject may belong to another organization | Membership management rights do not mean control over the home identity |

Therefore, model these separately:

```text
Principal: the authenticated identity.
Membership: the principal's relationship with a tenant.
Authentication authority: where authority resides to manage authentication methods.
Tenant resource: data or permissions residing inside the tenant.
```

Stable account IDs and tenant IDs identify the exact target. Email or display name alone is insufficient to determine support authority. Two accounts with the same email may have different identity sources; a single principal may also hold multiple memberships with different roles.

Support policy must specify the scope of effect for each action. "Unlock member in tenant A" differs from "unlock platform-wide principal." If the UI uses the same "unlock account" label for both, operators may execute a broader change than they realize.

## 3. Responsibility matrix across support groups

There should not be a single `SUPPORT_ADMIN` permission covering everything. Separation of duties reduces the chance of a single person altering the entire recovery chain.

| Actor | Example policy-valid scope | Must not be implicitly inferred |
| --- | --- | --- |
| Self-service user | Prove ownership of the account and use the granted recovery flow | Ability to reselect the target account after obtaining a token |
| Tenant support | Intake cases, provide guidance, execute delegated local tasks | Reading another tenant's data or resetting global identities |
| Tenant security administrator | View signals and approve actions within the tenant per duty | Removing every factor of a shared principal |
| Platform support | Handle platform-delegated scope under privileged controls | Bypassing identity verification or deleting audit logs |
| External support service provider | Minimal tasks and data within contract and assignment scope | Sharing admin accounts or exporting all cases |

Platform support staff may possess broad technical capabilities, yet every use still requires purpose, current authorization, account scope, and traceability. "Being a platform employee" is not a credential granting unlimited authority.

For sensitive actions, temporary permissions, step-up authentication, independent approval, or limits scoped to active cases may be required. When permissions expire or someone changes duties, support sessions and execution eligibility must be re-evaluated.

## 4. Establishing tenant context from trusted sources

Tenant IDs may appear in URLs, headers, forms, tokens, and case data. These values can conflict. The server must establish the authoritative context and verify the relationships among them.

A valid flow can be:

1. Authenticate the support staff member and load current assignments.
2. Allow selecting a tenant strictly within the actually granted scope.
3. Load the support case with tenant and target account from server sources.
4. Check the action against resources in the same tenant or explicitly delegated scope.
5. Bind all subsequent decisions and tasks to the verified context.

A staff member selecting a tenant in the UI only expresses intent to work; it does not create permissions. If the URL is altered from A to B, the server must still reject when no corresponding assignment exists.

Never use a default tenant as a fallback when context is missing or invalid. An endpoint that forgets to pass the tenant down to the repository could query the right account ID in another scope or drop an essential security condition.

Tenant context must also be passed explicitly across queues, scheduled jobs, and inter-service calls. In asynchronous processing, never rely on thread-local variables left over from a previous request. A worker reusing a thread must not inherit another task's tenant.

Custom domains assist routing and user experience, not authorization. Verified domains must map to the exact tenant. Never use client-supplied `Host` values or redirect targets to construct token delivery destinations or establish support authority.

## 5. Checking permissions by action and blast radius

A support decision should examine both role and context: actor, assigned tenant, target account, credential ownership, action type, case state, and current conditions.

Examples of distinct actions requiring distinct permissions:

- Viewing recovery case progress.
- Requesting additional evidence from the user via an authorized channel.
- Viewing verification results or accessing part of the evidence.
- Approving a recovery proposal within the tenant.
- Revoking tenant-only sessions, if the architecture supports that scope.
- Resetting tenant-managed credentials.
- Proposing escalation of the case to a group with platform-wide authority.

Do not equate permission to view tickets with permission to view identity documents or reset credentials. Someone permitted to guide users does not necessarily need to read sensitive identity details.

### Shared identity case

If a password or MFA factor belongs to a platform-wide principal, changing it can affect all memberships. Tenant A must not use an "A reset" permission to cause a global effect.

Handling may direct the user to the authentication principal's self-service flow or transfer to a group with appropriate authority. Transferring groups does not automatically approve the action; the receiving group must still verify evidence and policy for the broader scope.

Similarly, revoking "A's sessions" is only local if session architecture genuinely distinguishes by tenant. If a session is shared platform-wide, its global impact must be stated and corresponding authority required. Never name a parameter `tenantId` and assume the action is thereby bounded.

## 6. Binding cases, approvals, and execution grants

A support case must precisely identify who is requesting recovery, which account, which tenant, and what type of action is under review. A free-text note saying "admin agreed" is not a verifiable execution grant.

A conceptual data model:

```text
SupportCase
  case_id, tenant_id, target_account_id
  requester_reference, assigned_team, state

SupportRecoveryProposal
  case_id, proposal_version, proposal_digest
  authentication_authority, allowed_actions
  evidence_reference, risk_reference, policy_version

SupportExecutionGrant
  grant_id, case_id, tenant_id, target_account_id
  proposal_version, proposal_digest, allowed_actions
  actor_or_executor_scope, expires_at, consumption_state
```

If the target account, tenant, authentication authority, or action scope changes, a new proposal is required and affected decisions must be reviewed. Do not approve a reset for one account and use the same approval to reset another account.

Execution grants should be short-lived and narrowly scoped. They must be re-checked before the final effect, including the support staff's current permissions, case state, evidence, risk, and required approvals. A role valid when opening the ticket may have been revoked before execution.

Checking and consuming one-time grants must remain consistent with the action. Do not return `authorized=true` to the client and then let the client invoke a broader admin API with self-chosen target data. The execution service must verify bindings itself and apply only the accepted plan.

## 7. Java example: restricting reset to local credentials

The example below illustrates strictly matching a grant's scope against a resource. Values must be loaded from server-verified sources, not from a DTO where the client self-asserts permissions.

```java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

enum AuthenticationAuthority {
    TENANT_LOCAL,
    PLATFORM_GLOBAL,
    EXTERNAL_IDENTITY_PROVIDER
}

enum SupportAction {
    RESET_TENANT_PASSWORD
}

record RecoveryTarget(
        UUID tenantId,
        UUID accountId,
        AuthenticationAuthority authority) {
}

record TenantSupportGrant(
        UUID actorId,
        UUID caseId,
        UUID tenantId,
        UUID targetAccountId,
        Set<SupportAction> allowedActions,
        Instant expiresAt) {
}

final class TenantPasswordResetBoundary {
    static boolean matchesScope(
            UUID currentActorId,
            UUID currentCaseId,
            TenantSupportGrant grant,
            RecoveryTarget target,
            Instant trustedNow) {

        if (currentActorId == null || currentCaseId == null
                || grant == null || target == null || trustedNow == null
                || target.tenantId() == null || target.accountId() == null
                || grant.allowedActions() == null
                || grant.expiresAt() == null) {
            return false;
        }

        return currentActorId.equals(grant.actorId())
                && currentCaseId.equals(grant.caseId())
                && target.tenantId().equals(grant.tenantId())
                && target.accountId().equals(grant.targetAccountId())
                && target.authority() == AuthenticationAuthority.TENANT_LOCAL
                && grant.allowedActions().contains(
                        SupportAction.RESET_TENANT_PASSWORD)
                && trustedNow.isBefore(grant.expiresAt());
    }
}
```

A grant for tenant A does not match a local account in B. An account with authority `PLATFORM_GLOBAL` or `EXTERNAL_IDENTITY_PROVIDER` is also excluded from local reset operations, even if the user appears in A's member list.

Returning `true` only confirms the illustrated binding subset. It does not yet check whether the grant is consumed or revoked, current assignment, step-up authentication, support role, proposal version, evidence, or risk. The execution gate must verify all of those conditions with appropriate synchronization.

`currentActorId`, `currentCaseId`, and `trustedNow` must be established server-side. `authority` must come from authoritative configuration and data, not a field the client can switch from `PLATFORM_GLOBAL` to `TENANT_LOCAL` to make the check pass.

A system with platform-wide reset permissions needs a separate contract and authorization gate. Do not extend the example by removing tenant or authority checks and still calling it a local support operation.

## 8. Data boundaries must run end to end

Controller authorization is necessary but insufficient. Repositories, caches, file stores, exports, queues, and support tools can all leak data if tenant context is dropped.

### Queries and caches

Local case queries should include the corresponding scope conditions, for example:

```sql
SELECT case_id, target_account_id, state
  FROM support_recovery_case
 WHERE tenant_id = :authorized_tenant_id
   AND case_id = :case_id;
```

`:authorized_tenant_id` is the context authorized by the server. Having a tenant ID in the statement is not safe if that value is simply copied verbatim from the client without verification.

Caches also need sufficiently scoped keys. Caching authorization results solely by `actor_id` can reuse A's decision when the person switches to B. Cache keys and lifecycles must reflect action, tenant, resource, and relevant permission versions.

Database separation mechanisms, such as separate schemas or row-level policies, can strengthen defense. They still require trusted configuration and context. When using pooled connections, ensure old context cannot leak into another request; never treat a database-layer mechanism as a reason to drop service-layer checks.

### Files and access links

A verification document belonging to case A must not be readable by changing the artifact ID to a case in B. The service must verify the artifact against the case, tenant, and viewer's permissions before granting access.

Hard-to-guess URLs do not replace authorization. Signed links need appropriate scope, lifetime, and issuance controls; never drop an all-access link into a ticket readable by every support member. Do not place recovery tokens, documents, or secrets into routine operational notifications.

### Queues and inter-service calls

Task messages need tenant, case, target account, and action identifiers for the receiver to verify. Trust payloads only when they come from an appropriate origin and sending authority; an internal service can also send the wrong scope due to a bug or compromise.

The execution service must not become a **confused deputy**: a highly privileged component asked by a less privileged caller to act outside their scope. It must check the grant and target rather than performing a reset merely because the call arrived from the internal network.

## 9. Limiting data visibility, user impersonation, and exports

Support staff do not need to know passwords, OTPs, backup codes, or full recovery tokens to handle cases. Never ask users to read those secrets over the phone or send them in chat.

Evidence viewing rights must follow need-to-know principles. Someone may only need to see the verification outcome, while a specialized team views source documents. Separate read, download, export, and execution rights so ticket-viewing access does not entail bulk copying of sensitive data.

Do not let the support UI automatically list all memberships of a shared principal. Support in A may need to know the user belongs to A, without needing to know they are simultaneously a member of a sensitive organization in B. Global sources can serve server-side decisions without exposing everything to tenant support.

If the product has an impersonation mechanism, it needs separate permissions and policy. Recovery support does not implicitly grant signing in as the user after a reset. Valid impersonation must have tenant scope, time limits, action restrictions, and appropriate auditing; never create a global user session to service a local ticket.

Collecting "screenshots for easier handling" can also cross boundaries. Restrict content in screenshots, exports, and logs; never copy cases into personal tools or unauthorized external channels.

## 10. Escalation and exception handling

When current support permissions are insufficient, the right outcome is escalating via an authoritative workflow or holding, not borrowing a colleague's admin account.

A handoff should pass necessary references and outcomes: case ID, verified scope, action type under review, policy, and escalation reason. The receiving team accesses using their own permissions. Never forward passwords, tokens, or full raw cases merely to prove the prior team worked on it.

A platform team receiving a case from tenant A must still check whether the request involves a global identity, affects other tenants, and requires additional evidence. A's local approval does not automatically become approval for a platform-wide change.

For external support staff or remote support sessions, limit permissions by task and duration, use individually accountable identities, and revoke permissions when the task finishes. Shared accounts make it hard to determine who viewed or changed information.

### Emergency cases

Emergency procedures must be designed in advance: authorized personnel, incident types, resource scope, required approvals, duration, and monitoring. There is no self-selected `emergency=true` flag for staff to bypass all tenant checks.

If context cannot be verified or the authorization source is failing, do not fall back to a default tenant or platform privileges. Hold the task appropriately and use pre-authorized fallback routes. Pressure that "a VIP customer needs access now" does not prove entitlement to the account.

## 11. Notifications, anti-enumeration, and logging

Notifications must be routed from the authoritative source for the exact tenant and purpose. Requesters must not supply an arbitrary `tenantAdminEmail` to receive approval authority or case details.

If an action affects a global identity, policy may require notification or handling at the platform scope. Do not send B's data to A's administrator merely to explain that the action has broader impact. The reason can be stated at the necessary level and routed to the appropriate group.

Public responses must avoid becoming account- or org-structure-enumeration tools. Even for authenticated staff, returned information must obey permissions: do not reveal whether an account exists in another tenant, MFA configurations of out-of-scope users, or contact addresses of unrelated teams.

Denial messages can use wording that does not over-distinguish between nonexistent resources and unauthorized access, depending on the surface and contract. Detailed investigative data is recorded for authorized staff, not returned in full to the caller.

Rate limits by support identity, tenant, target account, and behavior help detect probing or abuse. Do not let one tenant generate load that renders recovery flows unavailable for other tenants; resource allocation must consider scope and priority.

Logs should retain enough context to distinguish:

```text
actor_principal_id
actor_assignment_reference
acting_tenant_id
target_account_id
authentication_authority
support_case_id
proposal_version, grant_reference
requested_action, effective_scope
policy_version, authorization_outcome
execution_id, outcome, occurred_at
```

`acting_tenant_id` is the scope in which the actor is working; authority and effective scope indicate where the action truly takes effect. Recording only an ambiguous `tenant_id` can erase this crucial distinction.

Log rejections caused by wrong tenant, wrong account, invalid authority, expired grants, or replay attempts as well. Do not log full tokens, passwords, authentication codes, or raw documents. Tenant support staff may only view the logs they are authorized for; centralized logs must also enforce access control rather than letting all tenants read each other's data.

## 12. Designs prone to boundary violations

| Design | Risk | Mitigation |
| --- | --- | --- |
| Checking SUPPORT role then resetting by account ID | Support authority is not scope-bound | Check tenant, account, action, and authority |
| Filtering tenant only in the UI | APIs can still be called directly | Enforce on the server and at data access layers |
| Resetting a shared principal with tenant rights | Affects access in other tenants | Route to a flow with global authority |
| Caching permissions by person without tenant and action | Prior scope's decision gets reused | Design cache keys and validity by context |
| Worker using leftover tenant in thread | A's task executes under B's context | Pass and verify tenant explicitly per task |
| Support reading token then handing it to user | Staff can take over account after check | Deliver secrets through user-authorized channels |
| Case link self-grants permissions when opened | Forwarded link leaks data or enables execution | Authenticate, authorize, and constrain actions at target |
| Treating tenant approval as platform-wide authority | Bypasses global subject's scope and evidence | Separate decision gate when broadening impact |
| Setting default tenant when context is missing | Wrong target can still succeed | Reject or hold to establish valid scope |

## 13. End-to-end scenario

Linh uses a platform-wide principal and is a member of both tenant A and tenant B. Linh loses her MFA phone and contacts A's support staff.

Staff assigned to A's case can view relevant progress and guide Linh to the official recovery flow. The server does not display all of Linh's memberships and grants no read access to B's data.

When the staff member selects "reset MFA," the service determines that MFA belongs to the global principal. A's local permissions are insufficient to remove it. The case is escalated along the platform route with the necessary references and outcomes; staff do not send tokens or documents over personal channels.

The team with global authority verifies the requester, assesses risk, and applies the appropriate policy before creating a recovery plan. They do not rely solely on tenant A's admin saying "approved." The execution grant binds to the accepted account, proposal, and scope.

In another scenario, tenant A has local accounts with separate credentials. A grant may permit acting on that account if all conditions pass. When the client modifies the tenant or account ID to B, scope validation fails. If the staff member's permissions expire before the final step, the server also refuses to proceed merely because the ticket was originally opened validly.

Asynchronous tasks carry explicit context, and the receiving service re-checks execution authority. Notifications go to recipients within the need-to-know scope; logs show who acted, on behalf of which tenant, and where the actual impact landed.

Tenant support boundaries are valuable when they constrain both decisions and side effects. A staff member can help users regain access within their assigned scope without becoming a bypass to control another tenant's identities or data.
