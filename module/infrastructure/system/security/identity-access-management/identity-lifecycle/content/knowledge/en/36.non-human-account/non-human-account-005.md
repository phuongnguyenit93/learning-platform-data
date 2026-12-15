# Account Owner in Non-human Accounts and IAM Lifecycle Management

The **owner of a non-human account** is the individual or group with authority and accountability for the **purpose of existence, access rights, credentials, changes, and termination timing** of a non-human account. This account may serve an application, bot, background service, device, CI/CD pipeline, partner integration, or automated workflow. Although no employee logs in directly as with a personal account, it still requires **a clearly designated and reachable responsible party**.

For example, the account `svc-invoice-export` is used to read invoice data and send reports to a storage repository. The person who created the account may leave the company, yet the job continues to run. Without a current owner, no one has the authority to confirm whether the `invoice.read` permission is still needed, handle expiring keys, or decide when to revoke the account. **A technical account may operate for many years, but it must never be allowed to become an ownerless account.**

In **Identity and Access Management (IAM)** following the **Joiner–Mover–Leaver (JML)** lifecycle, ownership must be governed end to end—from account creation, role assignment, and changes to the application or owning team, through workload retirement. This ties together **IdP, SSO, SCIM, RBAC/ABAC, service identity, machine identity, access review, auditing, and account reconciliation** to prevent residual access.

## 1. What are a non-human account and an owner?

A **non-human account (NHA)** is an account used by a non-human entity or automation mechanism. It may appear as a service account, service principal, API client, database account, bot account, or device identity, depending on the system.

An **owner** is a designated point of contact responsible for ensuring that the account serves a valid purpose, complies with policy, and is managed until revocation. The owner is **not necessarily the account creator, the password holder, or someone authorized to self-grant arbitrary privileges**.

| Concept | Example | Key Distinction |
| --- | --- | --- |
| **Account** | `svc-orders-sync` | Authentication/authorization object in a system |
| **Workload** | Order synchronization job | Process or service using the account |
| **Business owner** | Department head owning order integration | Accountable for the business need |
| **Technical owner** | Platform Engineering team | Accountable for operations and configuration |
| **Credential custodian** | Vault management team or service | Manages secrets; does not unilaterally decide business permissions |
| **Resource owner** | Data owner of the orders database | Decides access rights to the resource |
| **Approver** | Person designated by policy to review access | Has authority for a specific request |
| **Requester/creator** | Engineer submitting the account creation ticket | Not automatically the long-term owner |

One person may hold several roles concurrently, but for sensitive permissions, **Separation of Duties (SoD)** must be evaluated to prevent uncontrolled self-creation, self-approval, and self-escalation.

## 2. Why is the owner a mandatory security attribute?

An NHA without an owner breaks the decision chain:

1. **Unknown reason for existence:** the account may belong to a decommissioned system.
2. **No one validates least privilege:** initial roles may be retained even after functionality changes.
3. **Ungoverned credentials:** no one plans rotation or handles key exposure.
4. **Rubber-stamp access reviews:** reviewers do not understand the workload and may arbitrarily click Keep.
5. **Missed Leaver actions:** an engineer leaves the organization while secrets remain in legacy systems.
6. **Unknown revocation impact:** deleting the wrong account can cause production outages.
7. **Residual partner integrations:** contracts expire while OAuth clients/API keys remain active.
8. **No audit accountability:** it is difficult to trace permission origins and remediate discrepancies.

**The fact that an account can still log in or call an API does not prove it is still valid.** Validity must be based on the active workload, task scope, owner, and policy decisions.

## 3. Responsibility model: who does what?

An organization may use a model of an **accountable owner** and **responsible operators** groups.

| Activity | Business owner | Technical owner | IAM/Security | Resource owner |
| --- | --- | --- | --- | --- |
| Define reason for creating NHA | Accountable | Consulted | Sets policy | Confirms data scope |
| Register account and metadata | Confirms | Executes | Validates compliance | — |
| Select credential mechanism | Understands business requirements | Designs/operates | Sets standards | — |
| Request roles/permissions | Explains need | Prepares technical request | SoD, policy check | Approves resource access |
| Rotate credentials | Monitors impact | Implements | Monitors controls | — |
| Periodic review | Confirms continued need | Provides evidence | Coordinates audit | Confirms permissions remain valid |
| Handle incident/key exposure | Decides business priority | Contains and recovers | Incident response | Narrows resource access |
| Retire account | Confirms need has ended | Cutover/decommission | Revocation and reconciliation | Confirms access removal |

A dash **—** indicates it is not the primary role in this example, not complete non-involvement. Specific assignments depend on organizational policy.

**Accountability must have a clear endpoint**: if the primary owner is absent, there must be a delegation path or backup; otherwise, revocation tickets can stall indefinitely.

## 4. Minimum metadata to identify an owner

Ownership records should use **stable IDs** rather than relying solely on display names:

| Field | Purpose | Illustrative Example |
| --- | --- | --- |
| `accountId` | Technical identifier in the issuing system | `svc-erp-042` |
| `identityType` | Service, workload, bot, device | `service-account` |
| `workloadId` | Link to application/job | `invoice-exporter` |
| `businessOwnerId` | Person accountable for the business need | `EMP-182` |
| `technicalOwnerGroupId` | Current operations team | `platform-data` |
| `backupOwnerId` | Delegate when the owner is unavailable | `EMP-196` |
| `purpose` | Task description | End-of-day report export |
| `environment` | Operating boundary | `production` |
| `tenantId` | Customer/organization boundary | `tenant-a` |
| `resourceScope` | Data/APIs accessed | `invoices.read` |
| `credentialReference` | Vault reference, not the password | `vault://invoice-exporter` |
| `lifecycleStatus` | Account state | `active` |
| `lastOwnershipVerifiedAt` | Most recent owner confirmation | Timestamp |
| `nextReviewAt` | Scheduled next review | Timestamp |
| `contractOrProjectRef` | Partner/project basis if applicable | `PROJECT-72` |

The schema above is an **illustrative example**, not a mandatory SCIM schema. Do not store raw secrets, private keys, access tokens, or passwords in the inventory.

An `ownerId` may link to an employee account in HRIS, whereas a **group owner** needs both a group ID and a mechanism to locate an authorized person at approval time. A shared mailbox is insufficient if accountability cannot be established.

## 5. Principles for choosing the right owner

A good owner must meet these criteria:

- **Understands the purpose:** knows which service or transaction the account supports.
- **Has authority:** can confirm continued use or account retirement.
- **Is reachable:** the organization knows how to contact them during an incident.
- **Has continuity:** has a team or backup when personnel change.
- **Has no SoD conflict:** does not self-approve sensitive privileges outside policy.
- **Can view appropriate evidence:** the owner can evaluate roles, usage logs, and impact.
- **Remains accountable through closure:** does not merely acknowledge the creation email and abandon it.

**Do not default to making the account creator the permanent owner.** The creator may be a consultant, deployment administrator, or employee who later becomes a Mover/Leaver, whereas decision authority belongs to the business operations group.

## 6. Flow for establishing an owner at account creation

```mermaid
flowchart TD
    A[Request to create non-human account] --> B[Identify workload and business purpose]
    B --> C[Select accountable owner and technical owner]
    C --> D[Verify owner is active and authorized]
    D --> E[Register principal, credential reference, scope]
    E --> F[Policy / SoD / resource approval]
    F --> G[Provision account and entitlements]
    G --> H[Readback at target system]
    H --> I[Record owner, expiry, review schedule]
    I --> J[Monitor JML, activity, and drift]
    J --> K{Owner or workload changed?}
    K -->|Yes| L[Transfer ownership / reduce / revoke]
    L --> H
    K -->|No| J
```

If an owner cannot be identified, **sensitive production permissions should not be granted automatically**. It should be routed for resolution or a time-bound exception decision. However, for pre-existing discovered accounts, do not delete blindly before understanding dependencies; classify risk and apply interim controls.

## 7. Distinguishing the account owner from the resource owner

For example, an order sync job uses an NHA to read a Finance team data table. The **account owner** confirms the job still needs to run, while the **data/resource owner** decides whether reading the sensitive table is permitted.

An owner may request `database-owner` for "maintenance convenience," but the resource owner and IAM must verify **least privilege** and grant only `orders.read` on the appropriate resource.

**Approval does not equal successful provisioning.** Once permissions are approved, the connector/cloud IAM/API must apply the exact scope and read back the state; the account owner must be notified if permissions are missing or drifted. IdP/SSO authenticating the subject does not replace authorization decisions at the database or resource server.

## 8. Does a service account owner need to know the credential?

**Not necessarily.** The person responsible for the account must ensure credentials are governed, but **should not know or hold plaintext secrets** when the platform provides an appropriate vault, managed identity, or workload federation mechanism.

| Role | What they need to know | Not required by default |
| --- | --- | --- |
| Business owner | Purpose, risk, SLA, scope | Private key value |
| Technical owner | Workload configuration, secret reference, rotation plan | Read access to all organizational secrets |
| Vault custodian | Secret status and retrieval policy | Authority to self-approve resource roles |
| Security/IAM | Credential policy, events, metadata | Plaintext tokens in audit logs |
| Workload runtime | Credential or assertion via the proper method | Interactive user permissions |

**Managed identity/workload federation** can reduce the need to distribute long-lived secrets. However, the account owner remains accountable for trust policy, subject/audience, target permissions, and retirement when the workload is decommissioned.

## 9. Owner and RBAC/ABAC permission models

Owners need to understand account permissions in terms of **business intent**, not just a list of technical roles.

For example, service `invoice-reader` has:
- Direct role `report-reader`.
- Group `finance-integration` in the IdP.
- Inherited policy `storage.writer` on the project.
- OAuth scope `invoice.read`.
- ABAC condition restricting to tenant A.

If only direct roles are shown, the owner may certify incorrectly by missing the inherited `storage.writer` permission. Access reviews should present **effective entitlements and grant paths**.

```text
ALLOW service_request IF
    workload.status == "active"
    AND workload.owner_status == "valid"
    AND subject.tenant_id == resource.tenant_id
    AND action IN workload.approved_actions
    AND resource.id IN workload.approved_resource_scope
ELSE DENY
```

This is **pseudocode**. Owner status is not always checked at runtime by APIs; organizations must design trusted attribute sources and appropriate fail-safe mechanisms to avoid self-inflicted outages. Ownership controls do not replace per-request authentication and authorization.

## 10. How does a Human Joiner affect ownership?

When a new person joins the operations team:

1. HRIS confirms identity, relationship, and effective date.
2. Manager assigns technical responsibilities when justified.
3. IAM grants scoped access to the inventory, vault, or workload management system.
4. The new joiner is trained on runbooks, rotation, and incident response.
5. Ownership is updated once they actually take over handover.
6. Sensitive permissions go through appropriate approval and SoD checks.
7. Read back the grants and record evidence.

**A new employee granted permission to edit a pipeline does not automatically become the business owner of all service accounts that pipeline uses.** Ownership is an authoritative governance decision, not merely inferred from tool access.

## 11. Human Mover: transferring ownership properly

Employee **Mover** events often occur before an NHA reaches end-of-life. If an owner transfers from the Platform team to the Data team, steps include:

| Step | Action | Evidence |
| --- | --- | --- |
| 1 | Identify all NHAs under that person's responsibility | Inventory by owner ID |
| 2 | Confirm workloads remain active and identify the receiving team | Owner acceptance |
| 3 | Appoint new business/technical owner per policy | Approval or handover record |
| 4 | Transfer management rights for vault, CI/CD, cloud principals | ACL/role readback |
| 5 | Revoke no-longer-needed admin rights of the former owner | Negative access test |
| 6 | Assess secrets the former owner may have known | Rotation plan |
| 7 | Update incident contacts, runbooks, and review schedule | Metadata/version |
| 8 | Verify jobs suffer no unintended disruption | Operational verification |

**Simply editing the `ownerName` field does not complete a handover.** If the former owner still has SSH keys, vault access, or permissions to edit cloud policies, they can still control the workload even after the owner record changes.

## 12. Human Leaver: revoking the manager's access without blindly deleting the service

When an owning employee leaves the organization, IAM must separate two concerns:

**A. Personal permissions of the Leaver**

- Disable the IdP/SSO account and related privileged accounts.
- Revoke access to secret vaults, repositories, CI/CD, and cloud IAM.
- Remove approval/delegation rights and recovery channels.
- Assess credentials previously viewed, copied, or stored locally.
- Revoke sessions/tokens according to platform capabilities.

**B. Continuity and accountability of the NHA**

- Transfer ownership to an approved successor team.
- Review workload purpose, permissions, and dependencies.
- Check rotation or replace credentials based on risk.
- Schedule recertification for the transferred NHA.
- If no longer needed, plan a controlled retirement.
- If no successor is available, create a time-bound **ownership exception** with a remediation owner and escalation.

**A service account creator's Leaver event does not equal the workload's Leaver event.** Deleting an active principal can cause downtime; conversely, keeping credentials known to a former employee can turn the account into a backdoor.

## 13. Machine Mover and Machine Leaver

An NHA also has its own lifecycle.

### When the workload changes (Machine Mover)

- Moving from staging to production.
- Changing project or tenant.
- Changing API endpoints or data scope.
- Replacing static credentials with workload identity federation.
- Splitting one service into multiple components.
- Changing service provider or owning team.

The owner must confirm that **new permissions are accurate, old permissions are removed, and both credential paths during cutover are controlled**. Workload owner changes must be recorded in the inventory and linked to permissions at the target system.

### When the workload stops operating (Machine Leaver)

- Owner confirms the job/service no longer has a valid need.
- Technical owner identifies consumers, dependencies, and cutover plan.
- IAM/Security revokes principals, roles, groups, ACLs, trusts, and credentials.
- Resource servers/APIs are verified to no longer accept old permissions.
- Account is marked retired/revoked with evidence.
- Event retries or IaC/GitOps must not re-provision revoked permissions.

**Deleting a secret from the vault does not mean the API key is invalidated at the issuer**; **SCIM `active=false` does not by default terminate all tokens and local technical accounts**.

## 14. Orphan accounts: when no owner can be found

An **orphan non-human account** is an account without an identifiable owner or without provable purpose and linkage to an active workload. It does not simply mean an infrequently used account.

Indicators:

- Owner ID points to a Leaver employee or disbanded team.
- Account exists without a corresponding application/contract record.
- Active API key has no identifiable valid consumer.
- Service principal still holds production roles after project closure.
- Certificate or SSH key is installed on systems with no maintainer.
- Account is shared across teams with no one claiming accountability.
- Past review due date with no authorized person to attest.

Handling procedure:

1. Flag `ownership_unverified` and classify risk.
2. Search for the owner via CMDB, source repos, deployments, secret metadata, and logs **under authorized access**.
3. Inspect grant sources and effective permissions.
4. Identify potentially impacted workloads or dependencies.
5. Escalate to the authorized manager, resource owner, or security.
6. If a valid owner is found, record them and schedule review.
7. If no longer needed, revoke on a planned or emergency basis depending on risk.
8. Read back and store remediation evidence.

**Do not automatically mark Keep just because the account still calls APIs.** Yet for critical systems, do not delete immediately solely because no one replied, without impact assessment and a recovery plan.

## 15. Ownership for shared accounts

Non-human accounts are sometimes used by multiple workloads or teams. A **shared account** model complicates attribution and lifecycle management.

For example, a database account `integration-user` is used by three applications. Team A wants to retire it, while B and C still depend on it. If a single owner decides to delete it, other systems may break.

Preferred handling:

- Identify all consumers and purposes.
- Assign **one clear accountable owner**, plus a list of consumer owners.
- Split into separate identities per workload where feasible.
- Scope credentials and permissions by environment.
- Manage rotation on a coordinated schedule.
- Revoke per-consumer permissions rather than breaking the entire integration.
- Increase auditing when immediate separation is not possible.

**A shared password does not provide good attribution.** Consider migrating to managed identities, workload federation, per-consumer credentials, or gateway/proxy logging to identify which workload actually acted.

## 16. Owner of partner/bot accounts

Bot or machine-to-machine accounts used by partners require **two perspectives of accountability**:

- **External technical contact:** operational point of contact on the partner side.
- **Internal accountable sponsor/owner:** internal owner of the data or contractual relationship, accountable for permission decisions.

The inventory should attach **partner ID, contract ID, tenant, scope, sponsor, expiration date, and target permissions**. Do not treat a partner support email as a complete substitute for an internal owner.

When a contract ends, the internal organization must proactively revoke API keys, OAuth clients, federation trusts, or application permissions per the agreed scope, even if the partner IdP still authenticates their employees. **SSO only proves an authentication session; authorization requires current justification on the resource owner's side.**

## 17. Approval and SoD for owners

An owner can decide the account's business purpose, but **does not have authority to self-approve every entitlement**.

| Situation | Required Control |
| --- | --- |
| Owner requests a standard data-read role | Resource owner confirms per policy |
| Owner requests production admin for their own managed workload | IAM/Security and resource owner review risk |
| Owner expands trust from one repo to the entire organization | Policy restricting federation subject/audience |
| Owner wants to suppress alerts because a job is noisy | Security/monitoring owner approves if valid |
| Owner requests emergency break-glass | Separate emergency process with audit/post-review |
| Owner proposes account deletion | Verify dependencies and affected app owners |

**Separation of Duties (SoD)** is not only for humans: a workload capable of both creating and approving transactions can also create business conflicts.

## 18. Owners in Access Review and recertification

An NHA **access review** must provide enough data for reviewers to answer:

1. Which service does the account serve, and is it still active?
2. Who are the current accountable owner and technical owner?
3. Which permissions come from direct roles, groups, inherited policies, or API scopes?
4. Which tenants/environments does the account access?
5. Do credentials comply with standards and remain necessary?
6. Are there pending Mover/Leaver events for the owner or workload?
7. Should permissions be reduced, credentials rotated, ownership transferred, or the account retired?
8. Is the last-used timestamp reliable and representative of the operating cycle?
9. Are there time-bound exceptions or special privileges needing re-approval?
10. Has remediation been executed and **read back at the target**?

Decisions may be **Keep**, **Reduce**, **Transfer ownership**, **Rotate**, **Revoke**, or **Investigate**. A Keep decision requires justification of purpose and permissions, not just familiarity with the account name.

## 19. IdP, SSO, SCIM, and limits of owner synchronization

| Component | Relation to NHA Owner | Limitations |
| --- | --- | --- |
| **HRIS** | Status of human owner, manager, department | Does not automatically know which workloads an employee owns |
| **Workload/CMDB registry** | Service, team, dependencies, and purpose | May lack actual credentials/roles |
| **IdP/AD** | Principals, groups, technical accounts if supported | Does not contain all bot/cloud identities |
| **SSO/OIDC/SAML** | Authenticates certain accounts/integrations | Does not determine business ownership |
| **SCIM/connector** | Provisions/deprovisions Users/Groups as supported | Not a universal standard for managing all API keys/clients |
| **RBAC/ABAC/PBAC** | Roles, resource scopes, and policies | Owner metadata does not replace enforcement |
| **Secrets manager/PAM** | Custody, rotation, and retrievers | Vault owner may differ from business owner |
| **Audit/reconciliation** | Evidence of actual permissions and changes | Does not replace verifying whether the workload is still needed |

In particular, **an OIDC ID token is not an access token for calling APIs**. Changing the owner in an inventory does not automatically replace tokens or revoke credentials; those are separate technical operations requiring verification.

## 20. Owner and credential exposure incidents

Suppose an NHA private key is leaked in CI logs. The process must not wait for the next review cycle:

1. Detect the incident; identify account, issuer, resource, owner, and consumers.
2. Security/incident commander prioritizes blocking access.
3. Technical owner determines cutover or workload isolation mechanisms.
4. Revoke credentials at the **issuer/resource**, not just by deleting the log line.
5. Check still-valid access tokens and abused roles/ACLs.
6. Issue a replacement credential/identity with appropriate scope if continuity is needed.
7. Search for key copies in secret stores, runners, images, and artifacts.
8. Verify APIs reject the old credential and the legitimate workload operates.
9. Record audit, timestamps, owner, and evidence.
10. Review secret protection practices and preventive responsibilities.

**Do not confuse rotation with immediate revocation of all tokens.** Self-contained JWTs may still be accepted by resource servers until expiration unless the platform supports status checks or additional revocation mechanisms.

## 21. Safe ownership transfer: an example

Service `orders-batch` is handed over from Data team A to Platform team B. A sound workflow:

| Milestone | Verification Condition |
| --- | --- |
| **Initiate** | A declares workload, principal, credentials, and dependencies |
| **Review** | B confirms acceptance, purpose, and risk |
| **Approve** | Authorized manager/service owner records the change |
| **Transfer** | Update inventory, vault access, repository/CI-CD grants |
| **Revoke old custody** | A loses no-longer-needed rights; address secret copies |
| **Verify** | B can operate; A can no longer modify/retrieve credentials out of scope |
| **Recertify** | Roles/ACLs are evaluated for the new team |
| **Close** | Audit includes owner, timestamp, readback, and exceptions |

If only the notification email address is changed while vault and cloud IAM permissions remain untouched, **the handover is incomplete**.

## 22. Reconciling owner and access rights

```text
desired_owner = owner_from_approved_workload_registry(account_id)
observed_owner = owner_metadata_from_connected_systems(account_id)

desired_access = approved_workload_permissions(account_id, purpose)
observed_access = effective_target_permissions(account_id)

owner_drift = desired_owner != observed_owner
access_drift = observed_access differs_from desired_access
```

This is pseudocode for explanation, not a complete comparison for every system. For accounts with multiple owner roles, reconcile by **ownership type**; for ABAC, evaluate context.

When drift is detected:

- **Ownership drift:** account points to a Mover/Leaver employee or non-existent team.
- **Permission drift:** actual rights exceed approved rights.
- **Credential drift:** secrets lack an owner/expiry or exist outside the vault.
- **Workload drift:** principal is no longer tied to a current deployment.
- **Provisioning drift:** IaC/connectors recreate revoked permissions.

Every discrepancy needs a remediation owner, risk level, deadline, and readback result. **Do not merely edit the owner field in the catalog and claim residual access has been eliminated.**

## 23. Metrics for ownership quality

| Metric | Meaning |
| --- | --- |
| **Owner coverage** | Percentage of non-human accounts with a valid accountable owner |
| **Technical owner coverage** | Percentage of accounts with an identified operations team |
| **Orphan account count** | Number of NHAs with no identifiable owner/purpose |
| **Owner transfer lead time** | Time from Mover/Leaver event to completed handover |
| **Stale owner references** | Owner references pointing to departed, transferred, or disbanded entities |
| **Unreviewed privileged NHA** | Privileged accounts not yet certified |
| **Credential custody drift** | People no longer in role still able to retrieve secrets |
| **Retired workload residual accounts** | Accounts retaining permissions despite workload retirement |
| **Verified revoke rate** | Requested revocations that actually took effect |
| **Cross-team shared accounts** | Accounts shared across teams needing separation or controls |
| **Unowned partner integrations** | B2B integrations lacking an internal sponsor |
| **Ownership exception overdue** | Accounts without a formal owner past their exception deadline |

**A high owner coverage rate does not mean good governance if owners are populated pro forma.** You must prove they understand the purpose, hold decision authority, and actually receive notifications/risk escalations.

## 24. NHA Owner Governance Checklist

- [ ] Every non-human account has a stable ID and workload linkage.
- [ ] A current business/accountable owner is assigned.
- [ ] A clear technical owner or operations group is designated.
- [ ] A backup or escalation path exists when the owner is absent.
- [ ] The owner confirms the account's purpose and permission scope.
- [ ] The resource owner approves sensitive entitlements per policy.
- [ ] Credentials are stored securely, with only references kept in inventory.
- [ ] A rotation/revocation plan and responsible party are defined.
- [ ] Manager/operator Joiner/Mover/Leaver triggers ownership updates.
- [ ] Workload Mover updates desired permissions and owner if needed.
- [ ] Workload Leaver leads to deprovisioning and readback.
- [ ] Partner integrations have an internal sponsor and contract end date.
- [ ] Shared accounts maintain a consumer list and a separation roadmap where appropriate.
- [ ] Orphan accounts have a remediation owner, risk level, and deadline.
- [ ] Inherited permissions, API scopes, and credential paths are reviewed.
- [ ] Auditing, periodic reviews, and negative authorization tests exist for high-risk revocations.

## 25. Self-Check Questions

**Scenario A:** The creator of a service account has left the company, but the workload is still running. Should the account be deleted immediately? **Not automatically.** Revoke the Leaver's personal rights, assign a new owner, and evaluate workload dependencies.

**Scenario B:** An account's `ownerEmail` is a shared mailbox with no accountable group or named representative. Is that sufficient? **No.** Clear accountability and a contact/delegation path are required.

**Scenario C:** The technical owner knows the password and self-approves admin rights for their account. What controls are missing? **SoD, independent approval, and least privilege**.

**Scenario D:** The owner was updated in the CMDB, but the former owner's vault access remains active. Is the handover complete? **No.** Credential custody must be revoked and read back.

**Scenario E:** A partner bot has an external contact but no internal sponsor. Who is accountable for data access? **An internal owner/sponsor is required** under the contract relationship and resource policy.

**Scenario F:** An NHA shows no activity for a quarter. Should it automatically be flagged orphan and deleted? **No.** Last-used is a signal; purpose and dependencies must be verified.

**Scenario G:** The owner attests Keep, yet the account holds an undisclosed inherited admin role. Is the review result trustworthy? **No.** Effective entitlements and reconciliation are needed.

## Key Takeaways

The **owner of a non-human account** is the person or group **accountable** for the **purpose, permission scope, credentials, operations, review, and revocation** of a technical identity. The owner differs from the requester, creator, secret custodian, and resource approver; clear assignment and SoD controls are essential. In **Joiner–Mover–Leaver**, ownership must be transferred when personnel change roles, the former owner's personal access must be revoked, and the workload lifecycle must be handled separately. Coordinate **IdP/SSO, SCIM, RBAC/ABAC, service/machine identity, auditing, and reconciliation** so accounts do not become ownerless, are not granted excessive permissions, and **do not leave residual access once their function ends**.
