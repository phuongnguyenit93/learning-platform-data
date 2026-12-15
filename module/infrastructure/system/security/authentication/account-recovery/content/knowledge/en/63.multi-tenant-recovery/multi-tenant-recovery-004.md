# Tenant factor configuration

## 1. What is tenant factor configuration for?

In a multi-tenant system, organizations may use different authentication methods. One tenant requires passkeys for admin accounts, another uses app-based MFA, while another allows sign-in only via its identity provider.

When a user loses a password, MFA, passkey, or authentication device, the system must know precisely which tenant is being accessed, which scope each factor belongs to, and who has authority to recover what. If the wrong configuration is applied, an easier recovery flow in tenant A can become an unauthorized entry path into tenant B.

**Tenant factor configuration** is the set of policies governing how authentication factors are enrolled, accepted, recovered, replaced, and revoked within a tenant's context. It is not just a UI toggle list of enabled or disabled MFA methods.

The design must achieve two goals simultaneously: allow tenants to enforce appropriate requirements while preserving security boundaries that tenants cannot weaken or bypass.

## 2. Distinguishing identity, membership, and authentication factors

A person may use one platform identity to participate in multiple tenants. That identity may have shared credentials, while each membership has its own roles and access policies.

| Component | Meaning | Scope example |
|---|---|---|
| Platform identity | The subject authenticated by the system | One person may join A and B |
| Membership | Participation relationship and permissions within a tenant | Employee in A, guest in B |
| Credential or enrollment | Factor registered for a subject | Identity-wide credential or restricted enrollment |
| Tenant policy | Conditions for access or recovery in the tenant | B requires stronger factors than A |
| Recovery case | A specific recovery request | Recovering membership access in B |

Recovering membership does not necessarily mean resetting shared credentials. An administrator of A may be permitted to help a user regain access to A, yet have no permission to reset the platform password or a factor usable to access B.

Conversely, recovering a platform identity can affect multiple tenants. That flow requires identity-scoped authority and policy, while individual tenants may still require additional conditions before accepting access again.

Do not use email as the sole key to infer relationships between identities and tenants. Emails can change, be recycled, or exist across multiple contexts. For federated identities, identifiers must be understood within the corresponding issuer's scope, rather than matching only display names or emails.

## 3. Factor scope must be modeled explicitly

An enrollment record should clearly state the subject, factor type, status, and effective scope. Depending on architecture, the following groups may exist:

1. **Platform-identity factors:** managed by the identity service and evaluated across multiple tenants.
2. **Tenant-scoped enrollments:** accepted only for a designated tenant or purpose.
3. **Factors managed by an external identity provider:** the application relies on authentication results under an established trust relationship.
4. **Privileged administrative factors:** subject to separate requirements for operational actions or administrative recovery.

Scope should not exist solely in a name like `tenantPasskey`. A passkey created under a shared relying party does not automatically become a single-tenant credential. If the product wants to restrict by tenant, that restriction must be represented and enforced server-side in the corresponding authentication and authorization flows.

Similarly, a TOTP secret or recovery code labeled with a tenant must not be accepted in another tenant merely because both belong to the same platform account. The verifier must check the enrollment scope and challenge scope, not just whether the code value is correct.

Policy configuration must not contain user secrets. Policy specifies which methods are permitted; credential storage manages secret data and enrollment lifecycle with separate access controls.

## 4. Separating configuration questions often conflated

A tenant allowing enrollment of method X does not mean X is allowed as sole proof for recovery. The following capabilities should be modeled separately:

| Capability | Question to answer |
|---|---|
| Enrollment | Is the user allowed to register this method in the tenant context? |
| Authentication acceptance | Does this method satisfy current access requirements? |
| Recovery proof | May this method be used to prove recovery entitlement? |
| Replacement authority | Who is permitted to disable or replace this enrollment? |
| New factor confirmation | How is a new factor verified and activated? |
| Notification | Which channel is used to notify about changes? |

A notification email address is not by itself strong enough to replace all MFA. A password reset link is a scoped execution capability, not independent proof merely because it was successfully generated.

If recovery uses multiple steps, real independence must be evaluated. Two codes sent to two addresses that both forward to the same mailbox do not form two independent verification sources. Configuration should not just count steps while ignoring relationships between channels.

## 5. Effective policy is a combination of constraints

A mental model can be expressed as:

```text
EffectivePolicy =
    PlatformSecurityConstraints
    AND ApprovedTenantPolicy
    AND SubjectAndActionRequirements
    AND CurrentRiskRestrictions
```

This states that all applicable constraints must be satisfied, rather than a simple intersection of method lists. Policies may include quorums, timing conditions, evidence types, and authority scopes; the evaluator must understand their semantics.

For example, the platform forbids an unverified contact channel from serving as the sole basis for replacing MFA. A tenant may require an additional reviewer or accept only a suitable subset of methods. A tenant cannot enable an option to drop that minimum constraint.

Privileged accounts may face higher requirements than regular accounts in the same tenant. A general "MFA optional" setting must not automatically apply to admin account recovery if privileged policy requires otherwise.

When constraints leave no satisfying option, the system must report an infeasible configuration or no eligible recovery path. Do not silently switch to a weaker fallback just to ensure every case can complete.

## 6. Policy fields to consider

Configuration may include the following groups, depending on product type:

- Methods permitted for enrollment and accepted for access.
- Specific requirements by account type, role, or action sensitivity.
- Accepted proof when one or more factors are lost.
- Re-authentication conditions before replacing factors or contact information.
- Authority of support, reviewers, and tenant administrators.
- How new factors are confirmed before activation.
- How affected factors, sessions, and tokens are revoked.
- Lifetimes for challenges, proofs, and recovery cases.
- Post-recovery restriction conditions and additional verification requirements.
- Notification channels, content templates, and authorized redirect addresses.
- Rate limits, code-sending limits, and anti-abuse constraints.

Time values and quotas must stay within platform-permitted bounds. Reject negative values, unintended infinities, or limits so large they render controls meaningless.

Configuration must also state the blast radius. "Reset factor" may mean revoking a tenant enrollment, revoking a shared credential, or sending a request to an identity provider. Those three actions carry different authorities and impacts.

## 7. Example policy configuration

The following YAML only illustrates how to organize policy semantics; it is not a schema for a specific framework and contains no enrollment secrets:

```yaml
policyReference: tenant-recovery-policy-A
revision: 18
state: PUBLISHED

scope:
  tenantReference: tenant-A
  authority: TENANT_ACCESS

enrollment:
  allowedMethods:
    - PASSKEY
    - TOTP
  requireVerifiedEnrollment: true

recovery:
  acceptedProofTypes:
    - ENROLLED_RECOVERY_CODE
    - APPROVED_TENANT_IDENTITY_PROOFING
  allowUnverifiedContactAsSoleProof: false
  requireNewFactorConfirmation: true
  requireIndependentReviewForPrivilegedAccount: true

effects:
  allowGlobalCredentialReset: false
  reevaluateTenantSessionsAfterFactorChange: true

notifications:
  usePreviouslyVerifiedContact: true
  includeRecoverySecretInAudit: false
```

`authority: TENANT_ACCESS` limits the authority of this policy. Permitting a proof type does not automatically grant authority to reset identity-wide credentials. Specific methods must still have valid enrollments, subjects, and states when evaluating a case.

`PASSKEY` in the list represents a method class under consideration, not an assertion that every passkey meets every requirement. The evaluator must check credential context, verifiable properties, and action policy.

The booleans in the example cannot replace a complete policy set. For instance, requiring an independent reviewer still needs definitions for who qualifies, who they must be independent from, and what content they approve.

## 8. Resolving the tenant from trusted context

A request may carry a tenant in the URL, hostname, headers, claims, or a form field. These inputs do not inherently share the same trust level.

The server must resolve the tenant via an established mechanism, then verify that all related references match that context. An arbitrary `X-Tenant-Id` header sent by the browser is not proof that the caller has permissions in the named tenant.

For unauthenticated users initiating recovery, the tenant route can help select the flow but does not yet prove identity or membership. The system still needs to verify the requester and avoid disclosing memberships prior to sufficient authorization.

For custom domains, verified domain mappings and proper infrastructure configuration must be used. Do not take an uncontrolled host header to construct recovery links or arbitrarily select a tenant.

Fields that may need cross-checking include:

```text
resolvedTenantReference
recoveryCaseTenantReference
targetMembershipTenantReference
factorEnrollmentScope
challengeTenantReference
policyTenantReference
actorAuthorityScope
```

If fields conflict, the request is rejected or routed to appropriate handling. Do not pick one field at random as valid and proceed.

## 9. Challenges and proofs must bind to tenant, subject, and purpose

A recovery challenge must be bound to the exact account or membership, tenant, action type, enrollment if any, expiration, and usage state.

A reference model may include:

```text
challengeReference
tenantReference
subjectReference
membershipReference
purpose
factorEnrollmentReference
policyReference
policyRevision
caseReference
caseVersion
expiresAt
usedAt
```

An OTP valid in value but belonging to tenant A must not be usable for a case in B. A proof confirming a TOTP replacement must not be used to change the recovery notification email if the purpose does not permit it. An unexpired proof also does not apply to a case whose contents changed outside the confirmed scope.

Opaque identifiers or signed tokens help control references, yet the verifier must still verify tenant, audience, purpose, and current state. A token generated by the same platform does not mean every tenant may accept it.

Consuming a one-time proof and writing the change must be coordinated safely. Only checking `usedAt == null` and updating non-atomically can allow two requests to execute a factor change concurrently.

## 10. Configuration changes must have a lifecycle

Recovery policies are part of the privileged attack surface. Someone able to weaken recovery requirements can indirectly create a path into other accounts, so configuration-modification permissions must be governed as sensitive permissions.

A lifecycle may include drafting, constraint validation, approval when required, immutable version publication, and effective-time tracking. Do not edit in place a configuration already referenced in proofs or approvals and act as though the old content still stands.

Pre-publication checks may include:

- Does not violate platform minimums.
- Does not grant identity-wide authority to administrators holding only tenant authority.
- Does not create circular dependencies leaving users who lost factors with no permitted option.
- Referenced methods have viable implementations and integrations.
- Lifetimes, quotas, and redirect channels stay within permitted bounds.
- Clear rules exist for active cases and proofs.

The policy editor should not necessarily be allowed to self-approve their own high-risk changes. If separation of duties is required, independence must be checked by real identity and permissions, not merely two different login accounts.

Rolling back to previous configuration content should create a new published audited version, rather than decrementing the revision or rewriting history. It must also be re-evaluated against current platform constraints.

## 11. Handling in-flight recovery cases when policy changes

Pinning a case to a revision helps explain the policy used when issuing a challenge. However, pinning does not authorize continuing to use a configuration disabled due to an incident.

Different types of changes must be distinguished:

| Change | Handling that must be defined |
|---|---|
| Display wording change with no security impact | May not require revoking proof if confirmed content is unchanged |
| Tightening factor or reviewer requirements | Old cases must be re-evaluated under transition rules |
| Disabling a method due to compromise risk | Proofs relying on that method may need to be revoked |
| Relaxing a policy via valid process | Do not assume old proofs automatically expand in scope |
| Changing credential authority or scope | Must review permissions and impacts for all affected cases |

A higher revision number does not automatically mean a stronger policy. The evaluator must understand the change type and validity rules, not just compare two numbers.

One design approach is keeping the policy snapshot for explainability alongside current decisions on which revisions or methods remain executable. If a case fails mandatory new constraints, the system requires supplemental steps or restarting under an authorized workflow.

Do not silently evaluate against a weaker new configuration and then reuse an old approval for a broader scope. What the user and reviewer confirmed must continue to match the change about to be executed.

## 12. Per-tenant execution workflow

Illustrative flow:

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Resolve tenant and trusted context]
    B --> C[Check case, subject, and enrollment scope]
    C --> D[Load effective policy and revocation state]
    D --> E[Evaluate proof, risk, and authority]
    E --> F{Eligible for action?}
    F -->|No| G[Reject, supplement, or review in right scope]
    F -->|Yes| H[Consume proof and record controlled change]
    H --> I[Apply session, factor, and notification effects]
    I --> J[Record result by tenant and plan]
```

The pseudocode below focuses on boundaries, not complete implementation code:

```java
RecoveryResult replaceTenantFactor(RecoveryRequest request) {
    TenantContext context = tenantResolver.resolveTrustedRoute(request);
    EffectivePolicy policy = policies.requireCurrent(context.tenantId());

    return transaction.run(() -> {
        RecoveryCase recoveryCase = cases.lock(
            context.tenantId(), request.caseReference());
        authorization.requireAllowedActorOrFlow(request, context, recoveryCase);
        require(recoveryCase.tenantId().equals(context.tenantId()));
        require(recoveryCase.version() == request.expectedCaseVersion());

        FactorEnrollment enrollment = factors.loadForUpdate(
            recoveryCase.factorReference());
        scopes.requireAllowedReplacement(
            context, recoveryCase, enrollment, policy);

        RecoveryProof proof = proofs.lock(request.proofReference());
        proof.requireCurrentBinding(context, recoveryCase, enrollment);
        policy.requireStillExecutable(proof.policyReference(), proof.policyRevision());
        policy.requireAcceptedProofAndApprovals(recoveryCase, proof);
        require(proof.isUnusedAndUnexpired(clock.now()));

        // Permission and policy versions must be bound at the write point.
        executionGuard.requireCurrentAuthorization(context, policy, recoveryCase);
        proof.consume(clock.now());
        RecoveryResult result = factors.recordAuthorizedReplacement(recoveryCase);
        outbox.recordEffectsAndAudit(context, recoveryCase, result);
        return result;
    });
}
```

If the enrollment is an identity-wide credential yet the case holds only tenant authority, `requireAllowedReplacement` must reject the out-of-scope operation or route to an appropriately authorized flow. Do not modify the credential first and check impacts on other tenants afterward.

Local transactions do not automatically protect all external services. Version-checking boundaries, fencing, or equivalent mechanisms are needed so permission or policy revocations are not bypassed by races. If activating the new factor occurs in another system, appropriate state and confirmation results are required rather than treating outbox insertion as full completion.

## 13. Caches, keys, and integrations must not mix tenants

A common configuration bug is caching solely by `userId` or method type while the result depends on the tenant. Tenant A's acceptance of TOTP could be reused for B, which requires a different method.

Policy caches should use keys representing the tenant and required version. Caching a decision for a specific action may also need the subject, action type, and corresponding security state. No single cache key fits every data type.

Provider clients, code senders, notification templates, callbacks, and integration configuration must also match the tenant. Never let a fallback configuration pick up the secret or redirect address of the first loaded tenant.

Integration secrets must be managed via references and proper access controls, not copied into public policies or audit logs. Rotating an integration secret is also distinct from rotating a user credential.

When the policy source is temporarily unavailable, clear rules are needed for the latest verified configuration, usage lifetime, and revocation data. Stale cache entries must not continue in use if they fail current operation requirements. If mandatory conditions cannot be proven, hold or reject sensitive operations instead of falling back to a weaker default configuration.

## 14. Code-sending limits and multi-scope anti-abuse

Tenants may configure limits within platform-permitted ranges, but should not remove global anti-abuse limits. An attacker could rotate across tenants to evade per-tenant-only limits.

Limit keys must be considered across multiple dimensions: tenant, safely resolved subject or target, receiving channel, request origin, and abuse campaigns. Not every dimension needs to be exposed to the tenant.

Letting a tenant know a user was blocked due to signals tied to another tenant can leak unnecessary information. The platform can enforce system-wide controls while returning messages suited to the permitted scope.

Two extremes must be avoided: limits too narrow and easily bypassed by switching tenants, or uncontrolled shared limits allowing one tenant to exhaust recovery capacity for all other tenants. Policies must support overall protection and operational blast-radius isolation.

Error messages, response timing, and send counts must not become tools for enumerating a person's memberships or enrolled methods in other tenants.

## 15. Federated sign-in and tenant authority

A tenant using only an enterprise identity provider may forbid the platform from resetting factors at that provider. Recovery configuration must indicate which authority manages the factor and what the platform is allowed to do.

If a user loses MFA at an external provider, the appropriate path may be that provider's or organization's recovery process. The platform should not open a local password as a fallback if doing so breaks the login policy committed for the tenant.

An account may have multiple login links, yet adding a new link can also open an access path. Link-addition authority, verification requirements, and impact on other tenants must be reviewed, rather than treating it as a low-risk profile edit.

Federated authentication results may be accepted only per issuer, audience, trust relationship, and verifiable conditions. A descriptive field such as "MFA passed" in arbitrary data does not by itself satisfy a tenant's factor requirement.

## 16. Auditing policy changes and recovery

Audit logs must show the tenant, actor, authority type, policy reference and revision, credential scope, action type, proof reference, and outcome. Do not log TOTP secrets, recovery codes, cookies, or raw tokens.

Events should distinguish:

```text
TENANT_FACTOR_POLICY_DRAFTED
TENANT_FACTOR_POLICY_PUBLISHED
TENANT_FACTOR_POLICY_REVOKED
TENANT_RECOVERY_POLICY_EVALUATED
TENANT_FACTOR_REPLACEMENT_AUTHORIZED
TENANT_FACTOR_REPLACEMENT_CONFIRMED
TENANT_RECOVERY_SCOPE_REJECTED
```

Publishing a configuration does not mean all in-flight cases have moved to the new configuration. Audits must reflect transition actions, proof invalidations, or supplemental requirements when they occur.

Audit read access also follows tenant and duty scope. An administrator of A must not view enrollments, cases, or details from B merely because both relate to the same platform identity. The platform may have a cross-tenant investigative role with separate authority and audit trails.

## 17. Composite scenario

A user participates in tenants A and B using the same platform identity. A accepts certain tenant-scoped recovery proofs; B requires stricter methods and reviewers for privileged accounts.

The user loses their TOTP phone and requests support in A. A's staff may process the case to restore access to A. If the factor to replace is an enrollment belonging solely to A, the system applies A's policy, verifies the right proof, confirms the new enrollment, and handles sessions according to the impact scope.

If that factor is actually a shared identity credential, A's staff must not reset it using tenant authority. The flow must transfer to the appropriate identity authority. After identity recovery completes, B still evaluates its own requirements before granting privileged access.

While case A is running, the platform disables a proof method due to an incident. A case pinned to the old revision must not continue using the affected proof merely because it has not expired. The executor checks current decisions and requires an option that remains permitted.

If the user switches tenants in the UI and submits A's proof to case B, the server detects the mismatch in tenant, case, and purpose. No factor-replacement operation executes, even though the proof value remains valid for A's context.

## 18. Configuration mistakes to avoid

| Mistake | Risk | Appropriate control |
|---|---|---|
| Having only an on/off MFA list | Conflating enrollment, login, recovery, and notification | Separate each capability and authority |
| Trusting client-sent tenant ID | Crossing tenant boundaries | Resolve trusted context and cross-check entities |
| Tenant admin resetting shared credential | Unauthorized impact on other tenants | Check credential scope and execution authority |
| Counting two OTPs as two independent sources | Overestimating evidence | Examine channels and real dependencies |
| Treating pinned revision as ignoring current revocation | Stale proofs continue in use after an incident | Snapshot for explainability, current state for execution decisions |
| Caching solely by user | A's policy gets used for B | Cache keys reflecting exact tenant and context |
| Falling back to weak default on config error | Creating a policy bypass | Block or route per permitted alternatives |
| Enabling local passwords when SSO fails | Bypassing identity provider authority | Maintain trust model and approved recovery flow |
| Letting tenant disable all rate limits | Enabling code spamming and account enumeration | Bound tenant limits within platform constraints |
| Audit containing secrets or other tenant data | Data leakage through monitoring systems | Safe references and properly scoped read access |

Tenant factor configuration must describe methods, scope, and authority, and be checked on every recovery action. A secure multi-tenant system lets organizations maintain distinct policies without turning one tenant's easier policy into recovery authority for the remaining tenants.
