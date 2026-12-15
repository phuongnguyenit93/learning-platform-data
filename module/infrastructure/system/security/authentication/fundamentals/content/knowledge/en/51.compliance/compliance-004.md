# Access review — Access reviews and the identity entitlement lifecycle

## 1. What is an access review?

An **access review** is a periodic or event-driven process to confirm that every user, service identity, and workload retains only the permissions that are necessary, properly scoped, and have an accountable owner. Reviewers examine who holds which permissions, why those permissions were granted, whether they are still needed, whether they exceed the role, and whether they should be kept, reduced, revoked, or investigated.

For example: an employee transfers from operations to product development. HR updates the department, but production access, admin groups, and old OAuth grants remain. An access review reconciles the current role against actual entitlements, asks the owner to confirm continued need, revokes inappropriate permissions, and records the evidence.

In the **Compliance** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, access reviews connect credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners should understand access reviews as a permission lifecycle control: identifying identities, verifying approvers, reviewing entitlements, enforcing decisions, and retaining audit evidence. Successful authentication only proves a principal was verified at a given assurance level; it does not by itself prove the principal is permitted to access every resource.

**An access review is not just sending a list of permissions to a manager to click Approve.** A review is meaningful only when data is complete, approvers understand scope, decisions are justified, permissions are actually revoked across every system, and evidence is verifiable.

## 2. Why are access reviews important?

Access changes over time. Employees change teams, leave the organization, or work on temporary projects; vendors finish contracts; workloads are replaced; applications integrate via OAuth; and certificates and API keys can outlive their original purpose.

If permissions are not reviewed:

- Users retain old privileges after changing roles.
- Departed accounts still have active sessions, tokens, or keys.
- Privileged groups contain members whose duties no longer fit.
- Service accounts hold broad scopes with no owner.
- OAuth grants continue accessing data after a project ends.
- Emergency or break-glass accounts go unexamined after use.
- Backup credentials or old devices remain trusted.
- One person might create and self-approve their own access.

Access reviews detect excessive access and confirm accountability. They complement provisioning, deprovisioning, authorization policies, MFA, and monitoring; they do not replace those controls.

## 3. Distinguishing identity, authentication, entitlement, and authorization

| Concept | Question answered | Example |
| --- | --- | --- |
| **Identity** | Who or which workload is represented? | Employee, service principal, device, or partner. |
| **Authentication** | What evidence verifies the principal? | Password + MFA, passkey, certificate, or workload credential. |
| **Entitlement** | Which permissions are assigned to the principal? | Groups, roles, scopes, policy assignments, API grants. |
| **Authorization** | Is the principal allowed to perform a specific action on this resource? | Allowed to read records in tenant A, but not modify them. |
| **Access review** | Are current entitlements still accurate and approved? | Owner confirms or revokes a production role. |

A valid access token does not guarantee all permissions in the token remain appropriate. A token may have been issued before a role or membership was revoked. Resource servers need authorization against current policy or an appropriate freshness contract; access reviews detect and remediate unneeded entitlements.

## 4. Scope to review

Access reviews should cover both human users and non-human identities:

| Subject | Permissions or assets to review |
| --- | --- |
| Employee | Roles, groups, application access, tenant memberships, data, and environments. |
| Contractor/vendor | Project scope, contract end date, sponsor, and partner access. |
| Privileged user | Admin roles, production access, break-glass, and approval rights. |
| Service account | Database roles, API scopes, secrets, certificates, and deployment permissions. |
| Workload identity | Cloud roles, federation trust, audiences, namespaces, and resource permissions. |
| OAuth application | Consent, delegated scopes, application permissions, and owner. |
| Device/credential | Active passkeys, security keys, certificates, API keys, and bindings. |
| Group/nested group | Direct members, inherited memberships, and derived permissions. |
| External identity | IdP trust, partner accounts, federation mappings, and guest access. |
| Emergency account | Custodians, usage conditions, credentials, alerts, and post-use reviews. |

Do not look solely at user lists in the primary application. Permissions can be inherited via groups, role mappings, cloud policies, CI/CD, databases, API gateways, or federation. Know which sources are authoritative and how permissions propagate to each resource.

## 5. Trust boundaries and the access review workflow

A typical workflow combines HR/identity sources, an entitlement inventory, permission owners, enforcement systems, and an evidence store:

~~~mermaid
flowchart TD
    HR["HR / Vendor / Workload registry"]
    ID["Identity governance"]
    INV["Entitlement inventory"]
    CAM["Access review campaign"]
    OWNER["Manager / Resource owner"]
    DEC["Decision: keep / reduce / revoke"]
    EXEC["Provisioning / Authorization systems"]
    AUD[("Audit evidence")]
    HR --> ID --> INV --> CAM
    CAM --> OWNER --> DEC
    DEC --> EXEC
    DEC --> AUD
    EXEC --> AUD
    INV --> AUD
~~~

Identity governance aggregates principals and role relationships. The entitlement inventory collects permissions from applications, cloud, databases, and federation systems. The campaign generates the review items. Managers or resource owners make decisions. Provisioning/authorization systems enforce those decisions; the audit store retains before/after states and evidence.

Boundaries must be clear:

- Users do not self-declare current permissions as a substitute for system inventories.
- Approvers must be authenticated and hold authority over the resource.
- Decisions must bind to the exact principal, entitlement, scope, and duration.
- Enforcement systems must confirm changes were applied.
- Audit evidence cannot be modified by the actor under review.
- Viewing entitlement lists must respect tenant and data access policies.

## 6. Data sources and entitlement inventory

A reliable review needs a complete, reconcilable inventory:

- Principal ID, identity type, account status, and tenant.
- Manager, sponsor, resource owner, or service owner.
- Direct roles/groups and inherited memberships.
- Application, resource, environment, and data classification.
- Scopes, permissions, actions, and policy conditions.
- Grant date, provisioning source, ticket/approval reference, and expiry.
- Related credentials or authentication methods at a reference level.
- Last used, last authenticated, and recent activity if reliable data exists.
- Session/token grants and revocation state if in review scope.
- Owner of service accounts/workloads and consuming systems.

The inventory should store sources and sync timestamps so reviewers know how current the data is. If a connector fails to return permissions or group memberships, flag a coverage gap rather than displaying the list as complete.

### Direct and inherited permissions

For example, a user is not directly assigned the Administrator role, but belongs to the `Operations-Admin` group, which is nested inside `Production-Operators`. The review must compute effective permissions after expanding memberships and policy inheritance.

Do not merely remove a direct membership if the permission is still inherited via another group. Display the entitlement path so reviewers understand where the access comes from.

## 7. Types of access reviews

| Review type | Trigger | Example |
| --- | --- | --- |
| **Periodic review** | Fixed schedule | Quarterly or semi-annual access reviews. |
| **Event-driven review** | Lifecycle event | Team transfer, termination, sponsor change, or contract end. |
| **Privileged access review** | High-impact permissions | Reviewing admin, production, or security console access. |
| **Application review** | By application/resource | Owner confirms users and scopes accessing an application. |
| **Role/group review** | By entitlement | Confirming memberships and nested groups. |
| **Third-party review** | By partner/vendor | Checking guest access and support privileges. |
| **Service identity review** | By workload | Confirming owner, scope, keys, certificates, and dependencies. |
| **Emergency access review** | After break-glass use | Reviewing actor, timing, justification, and actions. |

Frequency must be based on risk and organizational/framework requirements. Production admin access may need more frequent reviews than public documentation read access. Do not apply a single cadence everywhere while ignoring sensitivity, exposure, and rate of change.

## 8. Who should approve?

Approvers must understand the permission's purpose and be accountable for the resource:

- **Line manager:** confirms the employee still belongs to the team and needs the access for their job.
- **Resource owner:** confirms access to systems/data they manage.
- **Application owner:** confirms application roles and scopes.
- **Data owner:** confirms access to sensitive data.
- **Service/workload owner:** confirms a service identity still needs permissions and has valid consumers.
- **Security/IAM:** checks policies, privileges, exceptions, and segregation-of-duties conflicts.

A manager may not understand the technical scope of an OAuth grant or database privilege. For sensitive entitlements, require both the manager and resource owner or specialized approval. Never let a person self-approve their own permissions when policy requires an independent review.

### Delegation

If a reviewer is absent, they may delegate to another person with explicit time limits, scope, and authority. Delegation must be audited; delegates must not expand review scope or re-delegate further unless policy permits.

## 9. Review decisions: keep, reduce, revoke, and investigate

Each entitlement requires a decision with clear meaning:

| Decision | Meaning | Action |
| --- | --- | --- |
| **Keep** | Access is still needed and properly scoped. | Retain access, record rationale/owner and review timestamp. |
| **Reduce** | Only part of the access is still needed. | Narrow role, scope, resource, or duration. |
| **Revoke** | Access is no longer needed or not approved. | Revoke entitlement and verify effectiveness. |
| **Time-bound** | Access is needed only temporarily. | Attach expiry and owner; auto-revoke upon expiration. |
| **Investigate** | Data is missing, anomalous, or conflicting. | Hold or restrict per risk; open verification ticket. |
| **Exception** | Special business justification exists. | Record rationale, approver, compensating control, and expiration date. |

Do not treat silence as approval. If a reviewer does not respond before the deadline, apply escalation or a policy-approved default action. For privileged access, consider temporary suspension or revalidation rather than automatic retention.

## 10. Least privilege and time-bound permissions

Access reviews are an opportunity to enforce **least privilege**:

- Grant only required actions, not broader roles merely for convenience.
- Restrict resources, tenants, environments, and data scope.
- Use specialized roles instead of broad admin groups.
- Privileged permissions are active only while needed.
- Separate read, write, deploy, approve, and admin permissions.
- Use just-in-time access where appropriate.
- Attach owners and expiry to temporary entitlements.

Time-bound permissions still need review if renewed repeatedly or lacking an owner. An automatic expiry does not replace verifying justification and scope before re-granting.

## 11. Access reviews for privileged access

Privileged access carries high potential impact and needs dedicated procedures:

- Inventory admin roles, cloud control planes, production shells, and database superusers.
- Inspect both direct and inherited permissions.
- Confirm the owner and job duties requiring the privilege.
- Check MFA/phishing-resistant authentication and step-up policies.
- Inspect last-used timestamps, without using "unused" as the sole criterion.
- Verify break-glass accounts, custody, and alerts.
- Review permissions to create users, assign roles, change policies, and delete audit logs.
- Require independent approval for high-risk changes.

An inactive admin account may still be needed for contingency scenarios; in that case, enforce compensating controls such as credential custody, disabled-by-default state, alerts, and periodic testing. Do not delete emergency accounts without a verified alternative.

## 12. Access reviews for service accounts and workload identities

Service identities are often overlooked because they lack a human manager. Each identity requires:

- An accountable owner and support group.
- Specific purpose/business function.
- Consuming workload, namespace, pipeline, or application.
- Permitted roles, scopes, audiences, and resources.
- Authentication method: certificate, federated identity, API key, or managed identity.
- Credential expiry, rotation, and revocation owner.
- Last-used data and dependency inventory.
- Replacement/retirement mechanism when the workload ends.

Do not share a single service account across multiple applications or environments unnecessarily. Shared identities obscure attribution and increase blast radius. If a service identity has no owner or identifiable consumer, mark it for investigation and restrict per policy.

## 13. OAuth grants, application permissions, and federation access

Access reviews must examine permissions granted via protocols and identity links:

- Delegated OAuth scopes consented by users or admins.
- Application permissions running under an application identity.
- Active refresh tokens/grants.
- OIDC/SAML federation trust and claim mappings.
- External IdPs, guest accounts, and partner access.
- Service principals with access to tenant data.

Verify scopes under least privilege and confirm the application still has an owner. An unused application holding an active grant can continue accessing data. When revoking consent or grants, verify issued tokens and refresh token families are handled per system semantics; deleting an application assignment alone may not suffice.

## 14. Credential inventory related to access reviews

Reviewing permissions does not always require viewing secrets, but requires knowing which credentials can unlock access:

- Active passkeys/security keys and their bound principals.
- TOTP/push authenticators and bound devices.
- Certificates, issuers, serials, key usage, and expiry.
- API key/client secret references, scopes, and consumers.
- Recovery methods and verified channels.
- Session/token families tied to the permissions under review.

Never display plaintext passwords, OTPs, recovery codes, private keys, or tokens in the review interface. Reviewers should see credential type, status, owner, creation/last-used timestamps, and permitted revocation actions.

If a credential is no longer controlled by the user or workload, treat it as a credential lifecycle issue: suspend/revoke, re-enroll, or rotate. Do not merely remove a role in one application while leaving equivalent downstream tokens, certificates, or keys active.

## 15. Joiner, mover, leaver, and access reviews

Access reviews should integrate with HR lifecycle processes:

| Event | Controls to execute |
| --- | --- |
| **Joiner** | Create identity, verify, assign least-privilege access by role and owner. |
| **Mover** | Evaluate old and new permissions; revoke entitlements no longer suited to the new team. |
| **Leaver** | Disable account, revoke sessions/tokens, revoke credentials and external access at effective time. |
| **Contract end** | Check sponsor, partner accounts, VPN, guest, and related service access. |
| **Role change** | Update groups/roles, re-evaluate policy, and review privileged access. |

Do not rely solely on periodic review schedules. When HR or vendor registries emit mover/leaver events, workflows should trigger promptly. If HR sources are unavailable, establish an owned, audited manual process so stale permissions do not linger indefinitely.

## 16. Segregation of duties and toxic combinations

An individual may hold multiple individually valid permissions that create risk when combined:

- Someone who creates vendors also approves payments.
- Someone who deploys to production also approves their own changes.
- Someone who administers IAM also deletes audit trails.
- Someone who requests recovery is also the helpdesk approver.
- Someone who creates a credential also has authority to grant it privileged roles.

**Segregation of duties (SoD)** separates sensitive duties across actors. Access reviews must check for toxic combinations against policy and context, not merely count roles.

When full separation is infeasible, apply compensating controls: independent approval, dual control, time-bound privilege, transaction limits, monitoring, and post-action review. Exceptions require an owner, rationale, and expiry.

## 17. Review frequency, campaigns, and scope

A campaign should define:

- Review objective and rationale.
- Population: principals, applications, tenants, resources, and entitlements.
- Risk tier and cadence.
- Approvers and delegates/supporters.
- Start date, deadline, and escalation.
- Non-response handling rules.
- Permitted actions and additional approvals.
- Evidence to retain.
- Completion criteria and metrics.

Campaigns can be segmented by application owner, data sensitivity, privileged roles, or business units. Avoid sending thousands of ungrouped entitlements without context; reviewers struggle to understand them and tend to rubber-stamp approvals.

### Risk-based cadence

Administrative permissions, sensitive data, and external access typically require more frequent reviews than low-risk access. Cadence must align with internal policies, contracts, and applicable compliance frameworks. Do not claim a specific cycle is mandatory for every organization.

## 18. Workflow and approval evidence

Each entitlement should move through trackable states:

1. Inventory snapshot is created with timestamp/source version.
2. Campaign identifies reviewers and deadlines.
3. Reviewer authenticates, inspects entitlements, and decides.
4. Decision is stored with actor, timestamp, rationale, and policy version.
5. Additional approval is obtained for sensitive permissions or SoD conflicts.
6. Provisioning system executes keep/reduce/revoke/expiry.
7. System verifies actual effective state changed.
8. Exceptions or failures are queued for handling.
9. Audit evidence is stored and the campaign closes once completion criteria are met.

Do not mark a campaign complete merely because a reviewer clicked Submit. Confirm revocations/reductions were applied, failures have owners, and exceptions have expiry.

## 19. Automation and continuous access reviews

Automation can:

- Sync entitlement inventories from IdPs, cloud, SaaS, databases, and code platforms.
- Compute effective permissions from group/role inheritance.
- Detect ownerless accounts, stale credentials, or unused entitlements.
- Trigger reviews on mover/leaver, role changes, or risk changes.
- Create tasks for managers/resource owners.
- Execute decisions via provisioning APIs.
- Re-verify state after execution.
- Generate audit evidence and metrics.

Automation should not auto-revoke based solely on last-used timestamps without understanding workloads and dependencies. A service account running quarterly may be legitimate. Use owner, purpose, schedule, dependency graph, and policy to classify.

Continuous access evaluation can detect changes between campaigns, but accountable human reviews remain necessary where policy requires human attestation.

## 20. Handling exceptions and emergency access

Exceptions often arise from migrations, incident response, vendor support, or special assignments:

- Document specific business justification and resources.
- Assign a sponsor/owner and an independent approver.
- Restrict scope, tenant, environment, and duration.
- Enforce appropriate MFA/step-up and monitoring.
- Include an expiration date and renewal procedure.
- Review after use or after the incident.
- Auto-revoke upon expiration if not validly renewed.

Break-glass access requires separate credential custody, alerting upon use, and post-event review. Do not use break-glass as a routine admin account or skip auditing simply because it is an emergency privilege.

## 21. Metrics for measuring access review quality

Measure quality and effectiveness, not just completion rates:

| Metric | Meaning |
| --- | --- |
| Review completion rate | Share of entitlements decided before deadline. |
| Revocation completion time | Time from decision until access is actually revoked. |
| Overdue entitlement count | Number of permissions not reviewed on time. |
| Orphan identity count | Number of identities/service accounts lacking an owner. |
| Stale entitlement count | Permissions no longer needed or lacking valid activity. |
| Exception age | How long exceptions persist and renewal counts. |
| Privileged access coverage | Share of privileged permissions included in campaigns. |
| Evidence completeness | Share of decisions with actor, rationale, timestamp, and execution proof. |
| Reversal/rework rate | Decisions requiring correction due to faulty inventory or context. |
| Toxic combination findings | SoD conflicts detected and remediated. |

Do not optimize completion rate by auto-approving everything or closing campaigns before revocations execute. Metrics must reflect control outcomes and data quality.

## 22. Common risks and mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Inventory omits inherited groups | Effective permissions missed. | Compute entitlements across full inheritance paths. |
| Reviewer does not understand scope | Rubber-stamp approvals. | Provide purpose, resource, sensitivity, and last-use context. |
| Silence treated as approval | Excessive access persists. | Policy-defined escalation/default actions. |
| Reviewing only employees | Service accounts, OAuth grants, and vendors missed. | Expand population across all identity types. |
| Not verifying revocation | Dashboard says revoked while downstream still accepts. | Verify effective state at verifiers/resources. |
| Relying solely on last-used | Infrequently scheduled workloads mistakenly revoked. | Combine owner, purpose, and dependencies. |
| Self-approval | Permission holder legitimizes own access. | SoD and independent approval. |
| Exceptions without expiry | Temporary access becomes permanent. | Owner, deadline, and auto-expiry. |
| Removing role only, forgetting tokens | Old tokens still carry scopes or active sessions. | Revoke grants/families/sessions per semantics. |
| Stale inventory | Review relies on outdated data. | Attach timestamps, source versions, and coverage gaps. |
| Uncontrolled bulk revocation | Production or recovery outage. | Change plans, dependency validation, and safe rollback. |

## 23. Pseudocode: access review campaign

Pseudocode illustrating a workflow with decisions, execution, and verification:

~~~text
runAccessReviewCampaign(scope, reviewer):
    inventory = collectAuthoritativeEntitlements(scope)
    require inventory.coverageIsKnown
    snapshot = createVersionedInventorySnapshot(inventory)

    tasks = buildReviewTasks(
        snapshot,
        reviewer,
        includeInheritedPermissions = true
    )

    for task in tasks:
        decision = collectAuthenticatedDecision(
            reviewer,
            task.entitlement,
            allowed = ["keep", "reduce", "revoke", "investigate", "exception"]
        )
        require reviewerAuthorizedFor(task.resourceOwner)
        require rationalePresentWhenRequired(decision)
        require independentApprovalForSensitiveChange(decision)

        recordDecisionWithAudit(
            campaign = scope.campaignId,
            snapshotVersion = snapshot.version,
            task = task,
            decision = decision,
            actor = reviewer
        )

        if decision.action in ["reduce", "revoke"]:
            result = executeEntitlementChange(decision)
            verifyEffectiveAccessChanged(result)

        if decision.action == "exception":
            require decision.owner and decision.expiresAt
            scheduleExpiryAndFollowUp(decision)

    reconcileAllExecutionResults(tasks)
    reportIncompleteTasksAndCoverageGaps()
    closeCampaignOnlyWhenCompletionCriteriaMet()
~~~

In real implementations:

- Inventory must come from authenticated connectors/APIs with source timestamps.
- Reviewer decisions must bind principal, resource, entitlement, and snapshot version.
- Approvals must not be replayable or modifiable by unauthorized actors.
- Provisioning can fail partially; idempotent retries and reconciliation are required.
- Verify effective permissions at the resource server, not only status in the governance tool.
- Exceptions must have expiry and owners; never auto-renew indefinitely.

## 24. Real-world scenario: employee transfers teams yet retains production access

An employee moves from operations to product development. HR updates the department, but group sync to the cloud lags. The employee remains in `Production-Admin` and holds an OAuth grant to the customer data system.

### Analysis

1. The mover event indicates the new role no longer needs production access.
2. Inventory reveals admin rights were inherited via a nested group.
3. The OAuth grant remains active even though the prior project ended.
4. A refresh token family could continue issuing access tokens while permissions have not synced.
5. The review owner must confirm which permissions remain necessary for the new role.

### Remediation

1. Revoke old memberships and verify effective permissions at the cloud/resource server.
2. Revoke unneeded grants or scopes; handle related tokens/sessions per policy.
3. Grant the new role under least privilege with time bounds if temporary.
4. Inspect keys/certificates/workload access linked to prior duties.
5. Audit actor, approver, before/after entitlements, and execution results.
6. Monitor propagation and confirm old production access is denied.

If the employee still needs temporary production support during handover, create a time-bound exception with an owner and independent approval instead of leaving old permissions intact indefinitely.

## 25. Testing access reviews

| Scenario | Expected result |
| --- | --- |
| User has direct role | Inventory shows entitlement and provisioning source. |
| User has nested group | Inherited permissions computed with an explanatory path. |
| User transfers teams | Mover event triggers review/revocation of old permissions per policy. |
| Employee leaves | Account, sessions, tokens, and credentials handled per leaver workflow. |
| Service account lacks owner | Flagged as orphan and routed for remediation. |
| OAuth grant lacks owner | Scopes/application permissions reviewed and revoked where appropriate. |
| Privileged role | Domain-competent reviewer, independent approval, and complete evidence. |
| Non-responsive reviewer | Escalation/default policy; not auto-approved. |
| Unauthorized reviewer | System rejects decision. |
| Self-approval | Blocked by SoD policy. |
| Exception missing expiry | Cannot be approved or campaign cannot close. |
| Revoke API timeout | Task remains pending/failed; not reported completed. |
| Provisioning succeeds but resource stale | Reconciliation continues until verifier denies old access. |
| Token retains scope after revocation | Token/grant/session handled per revocation semantics. |
| Inventory connector drops data | Campaign reports coverage gap; not shown as complete. |
| Duplicate event | Idempotent workflow, no duplicate decisions/operations. |
| Snapshot changes mid-review | Version conflict detected and task re-evaluated. |
| Emergency access recently used | Post-use review and alert generated. |

### Operational testing

- Measure inventory freshness and connector coverage.
- Check elapsed time from decision to effective revocation.
- Conduct drills for privileged access and vendor access reviews.
- Verify evidence exports, retention, and access controls.
- Test nested groups, role inheritance, and cross-tenant boundaries.
- Test expiry jobs, retries, and reconciliation on provisioning failures.

## 26. Access review design checklist

- [ ] Define population covering employees, contractors, guests, service accounts, workloads, and applications.
- [ ] Inventory includes direct permissions, inherited permissions, OAuth grants, cloud roles, and downstream permissions.
- [ ] Attach owner, purpose, source, timestamp, scope, and expiry to entitlements.
- [ ] Display permission provenance so reviewers understand why the principal has access.
- [ ] Select reviewers with appropriate authority and resource expertise.
- [ ] Separate actor, requester, approver, and executor for sensitive permissions.
- [ ] Maintain periodic and event-driven reviews for joiner/mover/leaver.
- [ ] Classify risk and set appropriate cadences.
- [ ] Require rationale for keep/reduce/revoke/investigate/exception decisions.
- [ ] Never treat non-response as approval unless explicitly governed by policy.
- [ ] Temporary access has an owner, expiry, and auto-revocation.
- [ ] Check SoD/toxic combinations and require independent approval.
- [ ] Review service identities, API keys, certificates, passkeys, and OAuth grants by reference.
- [ ] Never display plaintext secrets in review interfaces or evidence.
- [ ] Execute decisions via provisioning/authorization systems and verify effective state.
- [ ] Handle sessions, refresh tokens, and caches when permissions are revoked.
- [ ] Retain inventory snapshots, decisions, approvers, execution results, and audit evidence.
- [ ] Maintain reconciliation, escalation, exception expiry, and quality metrics.

## 27. Self-check questions

**Question 1.** Does successful authentication prove a user is allowed to access a resource?

**Hint:** No. Authentication verifies the principal; authorization decides permissions on resources/actions. Access reviews verify whether entitlements remain appropriate.

**Question 2.** Why must access reviews compute nested groups and inherited permissions?

**Hint:** A user can receive effective permissions through multiple layers of groups or policies even without a directly assigned role.

**Question 3.** Why do service accounts need an owner and purpose?

**Hint:** They have no human manager; owner/purpose establish whether the workload still needs access and who is accountable for revocation.

**Question 4.** Should a non-responsive reviewer be treated as having approved?

**Hint:** Not by default. Escalation or a policy-approved default action is required, especially for privileged access.

**Question 5.** Does revoking a role guarantee old tokens lose access immediately?

**Hint:** Not necessarily. Grants, token families, sessions, caches, and authorization state at resource servers must be handled.

**Question 6.** When is independent approval required?

**Hint:** For privileged access, high-risk changes, or situations involving segregation-of-duties/self-approval conflicts.

**Question 7.** Why can a campaign only close after verifying execution?

**Hint:** Review decisions may fail to apply in provisioning or remain stale downstream; effective access must be verified.

## 28. Key takeaways

**Access reviews confirm whether current permissions of users and workloads remain necessary, properly scoped, and owned.** The process requires a complete inventory covering direct permissions, inherited permissions, OAuth grants, cloud roles, credentials, and service identities; authorized reviewers; justified keep/reduce/revoke/exception decisions; and post-execution verification of actual effective access. Reviews must connect joiner/mover/leaver, least privilege, privileged access, segregation of duties, session/token revocation, and audit evidence. Never treat silence as approval, never remove a role in one system assuming downstream tokens/permissions automatically vanish, and never close a campaign before coverage and execution results are verified.
