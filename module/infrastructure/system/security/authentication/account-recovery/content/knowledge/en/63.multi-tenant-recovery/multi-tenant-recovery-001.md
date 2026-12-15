# Tenant recovery policy

## 1. What does a tenant recovery policy solve?

A multi-tenant platform serves multiple organizations on the same system. Each organization may use different sign-in methods, verification requirements, and support models. When a user loses a password, MFA, passkey, or authentication device, the system must apply the appropriate workflow for the relevant scope while preserving the platform's common security constraints.

A **tenant recovery policy** is the set of rules that determines who can request recovery, what evidence is accepted, which processing routes are used, who can approve, and which changes are permitted within a tenant's scope.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this policy must ensure a request is processed for the right organization, the right subject, and the right authority. A tenant is not merely a label for selecting a UI: it is part of the access boundary and recovery decision.

For example: Company A requires users to return via the enterprise identity provider. Company B allows local account recovery with backup codes. A user who is a member of both companies must not choose B's route to bypass A's identity protection or access conditions.

## 2. Identifying the actual subject to recover

Before writing a policy, the product's identity model must be determined.

| Model | Characteristics | Tenant policy scope |
|---|---|---|
| Tenant-specific account | Each tenant has its own accounts and authentication factors | Can control recovery of local accounts within platform limits |
| Global identity, multiple memberships | A shared principal participating in multiple tenants | Controls entry to the tenant; does not implicitly allow resetting the global identity |
| Federated identity via IdP | Authentication is managed by an identity provider | Routes back to the authoritative source and manages in-app permissions |
| Hybrid model | Has both federated sign-in and some local accounts | Must classify each case individually, without automatically creating a fallback route |

Three entities often need to be separated:

```text
Global principal: the user's shared identity across the platform.
Tenant membership: the principal's relationship and permissions within an organization.
Tenant-local account: an authentication account that actually belongs to the tenant namespace.
```

A tenant administrator may have the right to suspend or restore membership under policy. That does not mean they may change global MFA, change the shared login email, or sign the user out of all other organizations.

If a change affects the global principal, a recovery route with global authority must be used. Do not use the tenant "currently selected in the UI" as the sole basis for granting permission for that change.

## 3. Platform constraints and tenant customization

The platform needs a baseline that tenants cannot arbitrarily weaken. For example:

- Process only the exact tenant and subject bound to the case.
- Do not grant recovery permission based solely on email, display name, or public information.
- Tokens and grants have purpose, scope, expiration, and replay protection mechanisms.
- Do not allow the requester to choose an unauthorized approver.
- Record security decisions and operations with appropriate auditing.
- Do not turn service outages into verification-bypass routes.
- Do not use a tenant policy to change authentication secrets of another scope.

A tenant may require stricter conditions or disable certain routes supported by the platform. A tenant must not enable a route that the platform prohibits for that account type.

One mental model for representing this:

```text
Permitted routes = intersection of routes allowed by all policy layers.
Required conditions = applicable conditions from all relevant policy layers.
Time limit = the strictest limit among applicable limits.
```

This is not a sufficient formula for every policy. Two verification methods may not be equivalent; a route is only feasible when its specific conditions are met. If policy layers conflict to the point where no valid route remains, the result must be that it is impossible to proceed under the current configuration, rather than automatically choosing a weaker route.

## 4. Required contents of a tenant recovery policy

A policy may consist of the following groups:

| Group | Questions to answer |
|---|---|
| Identity scope | Does the policy protect local accounts, memberships, or which entity? |
| Case initiation conditions | Who may initiate and in what context? |
| Recovery routes | Self-service, backup code, IdP, support, or dedicated review? |
| Evidence | Which conditions must be established, freshness, and which sources are trusted? |
| Risk | When to delay, reroute, or disallow proceeding? |
| Approval | Who has authority, and must submitter and reviewer be separated? |
| Execution authority | Which factors may be reset, and what must not be changed? |
| Tokens and grants | Scope, lifetime, purpose, binding to case and tenant |
| Notifications | Trusted channels, disclosed content, and sending limits |
| Quotas | Controlling spam, brute-force attempts, and support request storms |
| Audit and data | Events to record, read permissions, evidence references, and lifecycle |
| Policy governance | Who may change it, when it takes effect, and how in-flight cases are handled? |

A policy should not be turned into an unrelated set of flags, such as enabling manual support without any group having review authority. Configuration must be checked for both validity and feasibility.

An illustrative structure for local accounts:

```yaml
policyId: tenant-recovery-example
version: 12
identityScope: TENANT_LOCAL_ACCOUNT
allowedRoutes:
  - BACKUP_CODE
  - TENANT_SUPPORT_REVIEW
requiredControls:
  - CURRENT_RISK_ASSESSMENT
  - AUDIT_DECISION
review:
  separateSubmitterAndReviewer: true
  routeReference: tenant-support-reviewers-example
execution:
  allowedActions:
    - REPLACE_TENANT_MFA
  maximumGrantLifetime: PT10M
notification:
  usePreexistingTrustedChannels: true
publicResponse:
  accountEnumerationProtection: true
```

This is an illustrative schema in the lesson, not a directly applicable configuration. Durations are also illustrative; actual values depend on risk and product contracts. The platform baseline still applies even when it does not appear in the tenant configuration snippet.

## 5. Resolving the tenant from trusted context

At the recovery stage, the user may not be fully signed in. The system needs a way to route the tenant, but must not treat routing data as proof of authority.

Routing sources may include a registered hostname, organization path, verified invitation, or an existing case. The backend must map them through a system-managed registry.

Do not directly trust an `X-Tenant-Id` header sent by the client. If a reverse proxy adds an internal header, ensure the client cannot supply or overwrite it and only accept it from trusted infrastructure.

Similarly, do not construct recovery URLs from an arbitrary `Host` in the request. Hostnames and custom domains must go through an allowlisted routing table to prevent outbound links from pointing to attacker-controlled servers.

An email whose suffix matches a company domain does not by itself prove the person belongs to the tenant. The domain may only be a routing hint; membership and permissions must still be verified at the authoritative source.

Once a case is opened, the tenant must be bound to the case. Do not allow the user to switch tenants in a later step and continue using an assessment, decision, or token created for the previous tenant.

If the tenant cannot be determined or multiple possible matches exist, use an appropriate guidance flow without disclosing the list of organizations the user belongs to. Do not automatically pick the tenant with the weakest policy.

## 6. Tenant administration permissions are not global recovery permissions

Authority should be described by operation and target, not just an "admin" label.

For example:

```text
manage_tenant_recovery_policy
review_tenant_local_recovery
restore_tenant_membership
view_tenant_recovery_audit
execute_global_principal_recovery
```

The last permission has a different scope from the tenant permissions above. Do not let a check such as `isTenantAdmin()` automatically unlock every recovery function.

An administrator account that has lost MFA must also not lower the policy itself and use a weaker route to recover itself. Modifying a policy is a high-risk control-plane operation requiring appropriate authentication, current permission checks, and approval steps according to the product model.

For a tenant that has lost all accessible administrators, a pre-designed bootstrap or platform review route is needed. Do not let the first person who proves control of a new mailbox become the replacement administrator.

A reviewer's permissions must be checked at decision time, not only when the notification is sent. An employee who switches tenants or has permissions revoked must not retain authority over old requests simply because a link is still valid.

## 7. Combining policies in Java: a simplified model

The following code illustrates three combination operations: intersecting routes, taking the union of required controls, and taking the shorter lifetime. It does not implement the full semantics of verification or authorization.

```java
import java.time.Duration;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class RecoveryPolicyCompiler {
    public enum Route {
        BACKUP_CODE, IDP_REENTRY, TENANT_SUPPORT_REVIEW, PLATFORM_REVIEW
    }

    public enum Control {
        CURRENT_RISK_ASSESSMENT,
        INDEPENDENT_REVIEW,
        AUDIT_DECISION
    }

    public record PolicySlice(
        Set<Route> allowedRoutes,
        Set<Control> requiredControls,
        Duration maximumGrantLifetime
    ) {
        public PolicySlice {
            allowedRoutes = Set.copyOf(allowedRoutes);
            requiredControls = Set.copyOf(requiredControls);
            Objects.requireNonNull(maximumGrantLifetime);
            if (maximumGrantLifetime.isZero()
                    || maximumGrantLifetime.isNegative()) {
                throw new IllegalArgumentException("Invalid grant lifetime");
            }
        }
    }

    public PolicySlice compile(PolicySlice platform, PolicySlice tenant) {
        Objects.requireNonNull(platform);
        Objects.requireNonNull(tenant);

        Set<Route> routes = new HashSet<>(platform.allowedRoutes());
        routes.retainAll(tenant.allowedRoutes());
        if (routes.isEmpty()) {
            throw new IllegalStateException("No permitted recovery route");
        }

        Set<Control> controls = new HashSet<>(platform.requiredControls());
        controls.addAll(tenant.requiredControls());

        Duration lifetime = platform.maximumGrantLifetime()
            .compareTo(tenant.maximumGrantLifetime()) <= 0
                ? platform.maximumGrantLifetime()
                : tenant.maximumGrantLifetime();

        return new PolicySlice(routes, controls, lifetime);
    }
}
```

Inputs must come from authenticated configuration, with the right scope and version, not from a policy object in the recovery requester's body.

The set of controls in the example represents simultaneous additive requirements, not alternatives such as "passkey or an equivalent set of evidence." For branching conditions, an explicit expression model is needed, and everything must not be arbitrarily reduced to a point count.

A route appearing in the intersection does not mean that route is feasible. For example, a tenant requires independent review, yet only one person remains as both submitter and reviewer. The next validation step must determine that the route cannot be completed, rather than dropping the independence requirement.

The compiler also needs an identity scope validation layer before combining. A policy for `TENANT_LOCAL_ACCOUNT` cannot be applied directly to an MFA reset operation on a global principal.

## 8. Policy versions and in-flight cases

Each case and decision needs to know the versions that were applied, for example:

```text
platform_policy_version
tenant_policy_id / tenant_policy_version
risk_policy_version
effective_policy_reference
identity_scope
tenant_reference
```

Do not record only "current policy used," because the current policy may differ during a later investigation. At the same time, storing an old snapshot does not mean every case is allowed to run indefinitely under old rules.

When a policy changes, rules must be defined for how it applies to open cases:

| Change | Handling that may be needed |
|---|---|
| Disabling a route due to risk | Block continuation of the route, transfer to re-review, or revoke unused grants |
| Adding required evidence | Require re-evaluation before decision or execution |
| Changing the reviewer group | Check current authority, reroute if needed |
| Relaxing conditions under a new configuration | Apply only through authoritative rules; do not automatically validate old decisions |
| Changing UI wording | May not affect security conclusions if semantics are unchanged |

Transition rules must be defined by the product. Do not choose arbitrarily between "everything follows the snapshot" and "everything automatically follows the new version" across different services.

Before issuing or consuming a grant, the system must verify the validity of the decision and currently required conditions. If the policy version changed in a way that invalidates old grants, do not merely check the token signature and let it proceed.

## 9. Binding data and tokens to the tenant

Tenant context must flow throughout the case, assessment, approval request, grant, audit, and asynchronous jobs.

A recovery grant may require the following bindings:

```text
tenant_reference
subject_reference
identity_scope
case_reference
decision_reference
allowed_actions
policy_reference
issued_at / expires_at
grant_reference / consumption_state
```

Depending on the design, data is stored server-side or partially inside a protected token. Either way, a cryptographically valid token must still match the tenant, subject, purpose, case state, and action being performed.

Do not use a token issued for tenant B to access a tenant A endpoint by modifying the URL or headers. Do not allow a token scoped only to membership recovery to be used to change a global password.

At the data layer, queries should require tenant context when the entity belongs to a tenant:

```sql
SELECT id, subject_id, identity_scope, state, policy_version
FROM recovery_case
WHERE tenant_id = :tenant_id
  AND id = :case_id;
```

Looking up solely by caseId and trusting the tenant in the body is an easy way to miss access controls. Relationships across tables should also ensure no cross-tenant references occur outside the permitted model, for example via tenant-scoped keys and constraints.

Caches must be namespaced by the appropriate scope, not only by email or local caseId that may collide. Quotas, idempotency keys, and object storage references must also be designed with the same boundary.

Do not let a worker process a previous tenant and accidentally retain the tenant context on the thread for a subsequent job. Each job must have its context established, verified, and cleared according to its lifecycle.

## 10. Federated sign-in and recovery routes via IdP

If a tenant uses an enterprise IdP, the platform must know which parts of authentication are owned by the IdP. A "password reset" operation inside the application may be meaningless if the password does not actually reside in the application.

The appropriate route may direct the user to the IdP's official recovery workflow, then re-verify the link and membership permissions when the user returns. Do not automatically create a local account with the same email to bypass inability to access the IdP.

Likewise, do not treat the IdP authenticating an email as sufficient to link to any existing principal with a similar email. Linking must rely on identifiers and the product's federation rules, including the tenant, issuer, and relevant subject.

If the IdP is temporarily down, that is an availability issue, not justification for manual support to skip verification. If the product has break-glass accounts or fallback routes, those routes must be established, controlled, and monitored in advance.

Tenant policy should explicitly specify how local users, federated users, and hybrid cases are handled, rather than leaving staff to guess based on email domains.

## 11. Request processing sequence

A high-level workflow:

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Resolve tenant via trusted registry]
    B --> C[Determine identity scope and case]
    C --> D[Load baseline with versioned tenant policy]
    D --> E[Check scope and route feasibility]
    E --> F{Valid route exists?}
    F -->|No| G[Maintain permission limits and provide appropriate guidance]
    F -->|Yes| H[Collect evidence and assess risk]
    H --> I[Review under authority]
    I --> J{Approved?}
    J -->|No| K[End or transition step per policy]
    J -->|Yes| L[Issue grant scoped to tenant and action]
    L --> M[Re-check conditions at execution]
    M --> N[Record audit and notify within scope]
```

At every state-changing step, appropriate concurrency and idempotency checks are needed. A policy with sound rules can still be broken if a denial request and a grant-issuance request overwrite each other's state.

Notification events should be durably recorded alongside the relevant business state change, then dispatched via an outbox mechanism or equivalent design. Email delivery failure must not switch the case to a different policy or automatically generate a new grant.

## 12. Notifications and membership disclosure prevention

Before sufficient authorization exists, the system should not respond that an email belongs to tenant A but not to tenant B. The recovery flow can become a tool for enumerating employees or customers.

A public response can take a form such as:

> If the request matches the organization's information and policy, further instructions will be provided through an authorized channel. The reference code is for tracking the request only.

Exact wording depends on the design, but must be consistent across APIs, UI, support channels, and status lookups. A generic message cannot compensate for another endpoint returning the user's list of tenants.

Sensitive notifications must be sent via channels determined by the system under policy. Do not take a new email from the request body as the recipient for all case details. If the user needs to change their contact channel, that is a separate step with its own conditions.

Email templates and URLs must match the tenant, but must not allow the tenant to customize content into requests asking users to send passwords, OTPs, or recovery codes to staff. Branding must not override platform safety constraints.

## 13. Quotas, incidents, and operational resilience

Multi-tenant recovery requires multi-level quotas so one tenant or attacker cannot exhaust all support capacity and notification throughput.

Control dimensions may include caller source, recovery session, case, tenant, delivery channel, and risk signals. For shared identities, additional global controls may be needed, without allowing outsiders to exhaust a victim's quota merely by knowing their identifier.

Do not rate-limit solely by IP because many legitimate users may share a network. Nor limit solely by accountId because that creates an opportunity for targeted account denial of service.

If the policy cannot be loaded, do not default to the most permissive configuration. Sensitive operations can be paused, or a verified snapshot can be used under a cache policy with explicit validity. It must be clear which version is in use and when it is no longer permitted for use.

When risk, approval, or IdP services fail, operational response must preserve permission boundaries. Routing to support does not mean automatically lowering proof requirements. Incident routes must be predefined with their own scope and authority.

## 14. Per-tenant auditing and data

Recovery auditing must preserve the original tenant and operation scope, even if the account is renamed, membership changes, or accounts are merged via a valid route.

Commonly useful references:

```text
tenant_reference
identity_scope / subject_reference
case_reference / operation_reference
actor_reference / authority_context
platform_policy_version / tenant_policy_version
assessment_reference / decision_reference
action / outcome / controlled_reason_code
occurred_at
```

Do not log tokens, passwords, OTPs, or raw evidence just to distinguish tenants. Internal references and properly scoped read permissions are usually more appropriate.

Tenant administrators may only view recovery data within their granted permissions. For a global principal, an event may relate to platform security, yet must not disclose memberships or activity in other tenants.

Evidence and audit lifecycles must be configured within platform policy boundaries. A tenant should neither arbitrarily delete audit trails related to shared controls nor arbitrarily mandate retaining all sensitive data indefinitely. The product must clearly define data management authority and configuration limits.

## 15. End-to-end scenario

Minh has a global principal and is a member of tenant A and tenant B. A requires access via an enterprise IdP; B has a support route for restoring membership under its own policy.

1. Minh loses his authentication device and selects B on the recovery UI.
2. The backend resolves tenant B via the registry and opens a case scoped to restoring B's membership.
3. B's support team processes evidence and reviews within their granted scope.
4. A grant, if issued, only permits operations on B's membership; it has no permission to change the MFA or password of the global principal.
5. Minh cannot take that grant to A's endpoints or to the endpoint for changing global authentication factors.
6. To recover his global identity, Minh must use an authoritative platform route; to return to A, A's and the IdP's conditions must still be satisfied.
7. If B's policy changes while the case is in progress, the system applies the defined transition rules rather than silently picking the more favorable version.
8. B's audit log shows only information B is permitted to view, without exposing A's internal data.

In a different product that uses completely tenant-isolated accounts, B might allow replacing B's local MFA. Even then, the grant must remain bound to the local account and must not affect the account in A, even if they share the same email.

## 16. Common design mistakes

- **Using tenant only to switch UI:** downstream decisions and tokens still lack tenant scope.
- **Trusting tenantId in the request body or public headers:** callers arbitrarily switch into another scope.
- **Applying the weakest tenant's policy to a shared principal:** creates a global recovery bypass.
- **Equating tenant admin with platform admin:** grants identity-modification power beyond authority.
- **Auto-creating a local account when the IdP fails:** bypasses identity federation policy.
- **Not storing policy versions:** makes decisions unexplainable and mishandles in-flight cases.
- **Using a token with the wrong scope:** membership authority is used as global authentication reset authority.
- **Caches or jobs missing tenant context:** data and decisions of two tenants get mixed.
- **Using infrastructure outages as justification to lower verification standards:** turns an availability issue into a control bypass.
- **Returning membership lists in public recovery:** exposes organizational relationships before authorization.

An effective tenant recovery policy begins with the identity model and action scope. When the baseline, tenant configuration, policy versions, review authority, and grants maintain one consistent boundary, the system can support multiple organizations without letting one tenant's recovery route become a bypass for another organization or the entire platform.
