# Deleting Unused Accounts in Non-human Account Governance and IAM Identity Lifecycle

**Deleting unused accounts** is the activity of identifying, verifying, de-authorizing, and removing in a controlled manner those **non-human accounts (NHAs)** that no longer have a valid purpose. These accounts typically serve services, automation, system integrations, bots, batch jobs, CI/CD, or devices. The security objective is to **terminate access that is no longer needed** while ensuring an active workload is not inadvertently disrupted.

For example, a legacy deployment pipeline was replaced by GitOps, yet the service account `legacy-deployer` still holds production deploy permissions and an unexpired API key. Deleting only the pipeline leaves the account and key usable. Conversely, deleting the account immediately without checking consumers could break a rarely executed recovery job when needed. Therefore, "unused" must be **proven across multiple sources**, and "deletion" must be the **final step of a verified deprovisioning process**, not a simple list-cleanup action.

In **Identity and Access Management (IAM)** under the **Joiner–Mover–Leaver (JML)** lifecycle, non-human accounts follow a parallel lifecycle: created when a workload appears, adjusted when its purpose or owner changes, and revoked when the workload ends. This lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service/machine identity management, credentials, auditing, and account reconciliation** to reduce residual access.

## 1. Which non-human accounts might need to be deleted?

Non-human accounts are not limited to usernames prefixed with `svc-`. Objects may reside across many systems:

| Account Type | Example | Residual Permissions or Access Paths |
| --- | --- | --- |
| **Directory service account** | Account running scheduled tasks | Password, SPN, group membership |
| **Cloud service principal** | Cloud application identity | Role assignments and client credentials |
| **OAuth client** | Client using `client_credentials` | Secret, certificate, scopes, tokens |
| **Managed identity** | Identity attached to a VM/app | Resource roles and policy bindings |
| **Workload federation** | CI job exchanging assertions for cloud tokens | Issuer/subject/audience trust |
| **Kubernetes ServiceAccount** | Pod calling APIs | RBAC bindings and tokens |
| **Database technical user** | ETL account | Database grants and sessions |
| **API key identity** | Legacy partner integration | Key still accepted by gateway |
| **Bot/automation account** | RPA handling tickets | Application roles and credentials |
| **Device/machine identity** | Device holding a certificate | Certificate, trust, and system rights |

One account may hold multiple credentials, and one workload may use multiple accounts. **Deleting a single username in an IdP does not mean every machine-to-machine path has been invalidated.**

## 2. "Unused" is different from "no recent logins"

Commonly confused states:

| State | Meaning | Appropriate Handling |
| --- | --- | --- |
| **Unused** | Confirmed on solid grounds to have no remaining consumer or purpose | Place into controlled retirement |
| **Inactive** | No usage observed over an observation window | Investigate; insufficient on its own to delete |
| **Orphan** | No identifiable owner or purpose | Priority investigation with a deadline |
| **Dormant** | Triggered infrequently by design | Verify runbooks and task schedule |
| **Disabled** | Account blocked at one administrative layer | Check other paths that may still work |
| **Deprecated** | A replacement already exists | Confirm cutover and remove old credentials |
| **Compromised** | Credentials suspected stolen | Emergency revocation per incident response |
| **Retired** | End-of-life process completed | Retain metadata and evidence per policy |

For instance, a **break-glass account** may not log in for months yet remain critical for IdP recovery. Similarly, a year-end reporting job may not run weekly. **Never automatically delete accounts solely because `lastLogin` or `lastUsed` is old.**

## 3. Why is deleting unused accounts important?

Residual NHAs can become compromise targets:

1. **Long-lived credentials:** secrets are hard to rotate or have been copied outside the vault.
2. **Overly broad permissions:** old accounts retain admin roles long after their task ended.
3. **No owner:** no one receives alerts or approves revocation.
4. **Low monitoring:** anomalous activity may go uninvestigated.
5. **Expired partner integrations:** API keys continue accessing organizational data.
6. **Cross-tenant risk:** legacy clients retain trust bindings or access to other projects.
7. **SoD violations:** bots can create and approve the same transaction if roles overlap.
8. **Unintended privilege restoration:** IaC/connectors recreate deleted roles.
9. **Audit confusion:** difficulty proving who governs unneeded permissions.

However, **deleting without verification also introduces availability risk**: database jobs, backups, disaster recovery, or undocumented consumers may stop working. Thus the goal is **reducing access risk without breaking legitimate dependencies**.

## 4. Defining criteria to identify retireable accounts

A multi-signal criteria set:

- **Business purpose:** has the workload/project/contract ended?
- **Owner attestation:** does the current owner confirm it is no longer needed?
- **Deployment inventory:** do related VMs, pods, jobs, crons, runners, or services still exist?
- **Observed activity:** do issuers, resource servers, gateways, and databases show usage?
- **Credential usage:** are any keys/certificates still used, including secondary credentials?
- **Dependencies:** do other applications consume the shared account or secret?
- **Change history:** has it migrated to a new identity, managed identity, or federation?
- **Data retention/compliance:** are there obligations to preserve evidence, accounts, or configurations?
- **Recovery requirements:** does the account serve emergency recovery or long-cycle batches?
- **Risk indicators:** privileged roles, external trusts, or suspected secret exposure?

Do not apply a blanket rule such as "delete after 90 days of no login" to all accounts. Observation windows must align with **workload cadence, risk level, and organizational policy**.

## 5. Inventory and owner: prerequisites

Before deletion, an adequate record is required to link the account to its actual purpose and permissions:

| Field | Example | Why Needed? |
| --- | --- | --- |
| `nonHumanAccountId` | `nha-legacy-deployer-01` | Stable key |
| `principalId` | `spn-74` | Identifier at the issuer |
| `issuer` | `cloud-iam-prod` | Where credentials are invalidated |
| `workloadId` | `legacy-ci-deploy` | Primary consumer |
| `businessOwnerId` | `EMP-110` | Decides business need |
| `technicalOwnerTeam` | `platform-ci` | Executes cutover |
| `environment/tenant` | `production/tenant-a` | Prevents accidental cross-env deletion |
| `credentialRefs` | `vault://refs/key-74` | Lists authentication paths |
| `entitlements` | `deploy.production` | Checks residual permissions |
| `dependencies` | `release-runner` | Evaluates blast radius |
| `lastObservedUse` | Sourced timestamp | Supporting signal |
| `retirementDecision` | `approved-for-retire` | Evidence of authority |

These fields are an **illustrative schema**, not a mandatory SCIM standard. Store only **credential references or non-sensitive fingerprints**; never place plaintext passwords, tokens, private keys, or API keys in the catalog.

If the owner has undergone **Mover/Leaver**, find a new owner or designated delegate via the replacement process. Do not equate **the account creator** with **the person authorized to confirm account deletion**.

## 6. Flow diagram for deleting unused accounts

```mermaid
flowchart TD
    A[Detect suspected unused NHA] --> B[Correlate principal, workload, and owner]
    B --> C[Check activity, credentials, roles, dependencies]
    C --> D{Truly no longer needed?}
    D -->|Uncertain| E[Investigate, owner, deadline]
    D -->|Yes| F[Approve retirement by risk]
    F --> G{Signs of credential compromise?}
    G -->|Yes| H[Block access urgently per incident]
    G -->|No| I[Plan cutover/stop consumers]
    H --> J[Revoke keys, token paths, trusts, and entitlements]
    I --> J
    J --> K[Disable/suspend principal if supported]
    K --> L[Readback and negative authorization test]
    L --> M{Access lost without breaking valid services?}
    M -->|No| N[Remediate / controlled rollback]
    M -->|Yes| O[Delete/decommission per policy]
    O --> P[Update inventory, audit, monitor re-provisioning]
```

During a security incident, the sequence may shift to **block credentials before completing full dependency analysis**. For routine account cleanup, however, minimize outage risk through checks and cutover.

## 7. Disable, revoke, delete: three distinct actions

| Action | Target | Security Value | What Must Be Verified |
| --- | --- | --- | --- |
| **Disable** | Account/principal | May prevent new sessions or authentication | Are old tokens/keys still accepted? |
| **Revoke credential** | API key, secret, certificate, trust | Blocks authentication or obtaining new tokens | Are there secondary credentials/other copies? |
| **Revoke entitlement** | Role, group, ACL, policy binding | Removes permissions on resources | Do inherited/cached rights remain? |
| **Revoke session/token** | Issued sessions or tokens | Limits continued usage | Does the platform support immediate invalidation? |
| **Delete** | Identity/principal record | Ends object lifecycle management | Are there side effects, foreign keys, or recreation? |
| **Archive metadata** | Inventory/audit | Preserves evidence post-retirement | Contains no secrets or unneeded data |

**Deleting a record in a secret manager does not necessarily invalidate copied credentials**; revocation must happen at the **issuer or target system**. Similarly, deleting a user/group via SCIM does not guarantee all app sessions and local keys disappear.

## 8. Surveying dependencies before deleting

One NHA may be shared by multiple consumers. To avoid outages, review:

- **Applications:** microservices, jobs, batches, RPA, and scheduled tasks.
- **Infrastructure:** VMs, containers, pods, clusters, namespaces, devices.
- **CI/CD:** runners, deployment pipelines, environment secrets, and IaC.
- **Data:** database users, storage buckets, queues, report APIs.
- **Partners:** contracts and integration clients using keys.
- **Recovery:** recovery jobs, backups, disaster recovery, break-glass.
- **Keys and certificates:** key versions, certificates, trust chains.
- **Operators:** vault custodians, owners, approval groups, or on-call teams.

For example, account `db-automation` was created for job A, but years later job B also shares it. Observing that job A retired is insufficient to delete the account; active consumers must be identified so you can **split identities or migrate gradually to a new mechanism**.

## 9. Detailed planned retirement process

Once confirmed the account is no longer needed and there is no compromise incident:

1. **Open a retirement request:** record account ID, tenant, purpose, owner, and rationale.
2. **Verify owner:** approver is active, authorized, and has no SoD conflict.
3. **Analyze effective permissions:** direct/inherited roles, groups, ACLs, trusts, and credentials.
4. **Locate consumers:** from deployments, configs, gateways, secret managers, and logs.
5. **Confirm workload schedule:** do not mistake a rarely running job for an abandoned account.
6. **Plan cutover:** migrate valid consumers to another identity/credential if needed.
7. **Set an observation period:** aligned with policy and actual usage cadence.
8. **Stop access-generating sources:** turn off old jobs or update configurations.
9. **Revoke credentials and entitlements:** execute at the authoritative issuer/permission sources.
10. **Disable principal:** apply when supported by the platform; monitor dependency errors.
11. **Verify no remaining access:** issuer, APIs, applications, tokens/sessions, and databases.
12. **Delete principal when appropriate:** avoid leaving active accounts with no purpose.
13. **Update IaC/GitOps:** prevent re-creating the account or roles.
14. **Record audit:** decision, evidence, discrepancies, and outcomes.
15. **Post-deletion monitoring:** alert if the old principal/key is used or the resource reappears.

On platforms that do not support disable-before-delete, use an appropriate approach and thoroughly check the change plan. **Do not treat a "Deleted" status in a single dashboard as the sole proof of actual access revocation.**

## 10. Emergency revocation when compromise is suspected

If an NHA has an exposed credential or suspicious behavior, do not delay blocking access until a routine observation window ends.

A response workflow should:

- Trigger an incident with **owner, resource scope, and severity**.
- Identify potentially exposed credentials, token paths, and principal permissions.
- Block new token issuance or revoke credentials at the issuer per platform capabilities.
- Address still-valid access tokens/sessions and permissions at resource servers.
- Isolate workloads or reduce roles when needed to contain damage.
- Provide a replacement identity/credential per policy if service continuity is required.
- Inspect logs for anomalous activity and signs of privilege escalation.
- Search for secrets in images, repos, runners, logs, or config copies.
- Document the window during which old tokens may remain valid.
- Perform post-incident review, rotation, and reconciliation.

**Deleting a secret from a repository does not revoke already-copied secrets**, and rotating a client secret does not necessarily invalidate all issued access tokens. This is why management must cover both credentials and authorization runtime.

## 11. OAuth clients, API keys, and service principals

An OAuth client using `client_credentials` may own multiple client secrets or certificates. Upon retirement:

| Object | Action | Evidence |
| --- | --- | --- |
| OAuth client registration | Disable/delete per provider capability | Issuer no longer accepts client |
| Client secrets/certificates | Revoke all unneeded credentials | No new tokens issued |
| Old access tokens | Revoke/introspect or manage TTL and target policy | API denies once permissions lose effect |
| Roles/scopes | Remove grants at authorization server and resources | Effective access decreases properly |
| Federated trust | Delete subject/audience/issuer bindings | Cannot exchange assertions for tokens |
| Vault/CI secrets | Remove references after keys are blocked at source | No deployments use the secret |
| Audit | Attach incident/change ID | Trace of lookup, revocation, and validation |

**Do not confuse OIDC ID tokens with API access tokens.** Machine-to-machine OAuth clients typically use access tokens with appropriate audience/scopes; verify that resource servers no longer accept old actions.

## 12. Managed identities and workload federation

With **managed identities**, there may be no static secret to delete. Items to verify include:

- Which resources/runtimes still have the identity association attached?
- Are cloud/resource role assignments still active?
- Are there policies inherited from the account/subscription/project?
- Do token caches or app sessions still use the identity?
- Does deleting the workload automatically delete the principal/roles, or must they be revoked separately?

With **workload identity federation**, removing long-lived secrets is an improvement, yet **trust bindings** for old issuers/subjects/audiences may still remain. If a repo, cluster, or environment has retired while trust still permits exchanging new tokens, that is a residual access path.

**Revoking workload federation means more than deleting a CI config file**: you must verify token issuance permissions at the authorization server and roles on the target principal.

## 13. Unused Kubernetes and database accounts

### Kubernetes ServiceAccount

A ServiceAccount may remain even after a Deployment is deleted. Check the namespace, consuming pods/jobs, RoleBindings/ClusterRoleBindings, tokens, and API permissions. If removing an account shared by multiple workloads, perform an impact analysis.

**ServiceAccount tokens with different lifetimes/issuance mechanisms have different revocation behaviors.** Do not assume deleting a ServiceAccount or pod immediately invalidates all issued tokens in every configuration. Use platform capabilities and appropriate readback/tests.

### Database technical account

A database user may retain `SELECT`, `INSERT`, or `ADMIN` grants and active sessions/connection pools. Before dropping the user, identify consumers, schedulers, stored procedures, or embedded credentials. Upon revocation, check **existing sessions, role-inherited privileges, and new connections**, according to the specific database.

Replacing a database account can impact rarely run reporting jobs. Do not equate **seeing no recent queries** with **having no remaining consumers**.

## 14. RBAC, ABAC, and effective access rights

An NHA can receive permissions from multiple sources:

```text
Observed effective access
  <- Direct role grants
  <- Group membership / nested groups
  <- Resource ACL
  <- Inherited cloud project/organization policy
  <- Workload federation / trust paths
  <- ABAC/PBAC runtime conditions
  <- Access token scope and cached session context
```

For example, an old account loses its direct `bucket-writer` role yet retains `storage-admin` granted at the parent project. Checking only direct roles will falsely report that access was revoked.

To evaluate accurately, read **effective permissions by resource and context**, rather than assuming subtracting two role-name lists always reflects actual authorization. With ABAC, policies may depend on tenant, environment, workload subject, or data classification.

## 15. IdP, SSO, SCIM, and limits of deprovisioning

| Component | Can Support | Cannot Assume |
| --- | --- | --- |
| **IdP/Active Directory** | Disabling technical accounts, removing groups/SPNs | Contains all OAuth clients or cloud principals |
| **SSO/OIDC/SAML** | Authentication linkage in supported apps | Terminates all RP sessions when account is deleted |
| **SCIM** | Deprovisioning Users/Groups where target supports | Revokes all tokens, certs, secrets, and local roles |
| **Cloud IAM** | Deleting principals and role bindings | Issued credentials invalidate immediately |
| **Secrets manager** | Managing key versions, secrets, and retrieval | Deleting stored copy invalidates copies outside vault |
| **Application/database** | Dropping accounts, revoking grants, closing sessions | Permissions exist only at the IdP |
| **IGA/JML** | Computing desired state, approvals, reviews | Eliminates need for target readback |
| **Audit/reconciliation** | Comparing and detecting residual access | Replaces runtime authorization |

**SCIM `active=false` is an account-management operation per target system support, not a guarantee that all API keys and self-contained JWTs are revoked.**

## 16. Human JML and Machine JML

### Joiner

When a new workload deploys, the account must be registered with **owner, purpose, resources, environment, scope, credential lifecycle, and retirement conditions**. Initial permission grants should follow least privilege with readback.

### Mover

Machine Mover means changing function, project, tenant, environment, or owner. IAM must recompute permissions and prevent **adding new roles while leaving old roles intact**. Human Mover of someone who held secrets also requires removing personal access to vaults, CI/CD, and credentials.

### Leaver

Machine Leaver means stopping a workload or ending an integration relationship. Perform verified revocation and deletion. Human Leaver of the engineer who created the account **does not automatically mean the workload has stopped**: transfer ownership and assess secrets they knew, rather than blindly deleting a production account.

## 17. Unused partner accounts and ended contracts

A partner integration typically has dedicated API keys/OAuth clients/certificates that do not rely solely on employees logging into SSO. When a contract expires:

1. Check partner ID, contract ID, sponsor, and granted tenants/resources.
2. Identify all related clients, credentials, principals, and permissions.
3. Confirm which data/consumers remain within valid transition obligations.
4. Block new tokens; revoke unjustified keys and trusts.
5. Remove roles/ACLs; verify APIs deny access outside the agreement.
6. Retire the account, update inventory, and retain appropriate evidence.

**A partner IdP still authenticating their employees does not mean their integration retains access to enterprise resources.** Authorization must be managed independently per contract and machine identity lifecycle.

## 18. IaC/GitOps and risk of accounts reappearing

A common error is manually deleting a service principal while **Terraform, GitOps, or state-management automation** still declares that principal/role. On the next pipeline run, permissions can be re-provisioned.

The workflow needs to:

- Identify whether the account is a **declaratively managed** resource.
- Update configuration manifests/state under change approval.
- Ensure no bootstrap jobs or connector retries recreate credentials.
- Use version/generation and idempotency to avoid executing stale grants.
- Check for drift after every deployment or reconciliation run.
- Alert if a retired account/key is used or reappears.

**Deleting at the target without updating the authoritative desired state is not durable deletion.** Prevent permissions from being re-granted from the configuration source.

## 19. Race conditions between revocation and provisioning

Consider this scenario:

- At T0, the application owner confirms an account is unused.
- T1, IAM queues a revoke command.
- T2, an older pipeline deployment re-applies the grant.
- T3, the connector returns "success" for revoke while the resource server still accepts a valid token.

To resolve this:

1. **Bind decisions to account/resource ID and version**.
2. Check lifecycle state before accepting new grants.
3. Prevent stale events from reversing retirement decisions.
4. Handle duplicate events and idempotent retries.
5. Update IAM/IaC sources before or alongside target commands.
6. Read back target state and test actual API denial.
7. Maintain alerts watching old credential paths during the residual risk window.

**Do not close tickets based solely on HTTP 200/204 from a connector** if execution paths remain open.

## 20. Readback and negative authorization tests

A logical model:

```text
desired_account_state = RETIRED
desired_entitlements = NONE

observed_principal = read_issuer(account_id)
observed_access = read_effective_permissions(account_id, resource_scope)
runtime_result = try_denied_operation_using_controlled_test()

if observed_access != desired_entitlements OR runtime_result == PERMIT:
    mark_remediation_incomplete()
else:
    record_verified_revoke()
```

This is **pseudocode**, not production-ready code. Some systems retain identity metadata after revocation; thus, principal existence alone does not prove remaining permissions. Check **actual authentication capability and authorization** within the scope required by the organization.

| Test Case | Expected Result |
| --- | --- |
| Old key requests new token | Rejected |
| Old federated subject exchanges assertion for token | Denied after trust revocation |
| Old access token calls API | Denied per designed lifetime and revocation mechanism |
| Direct role grant removed | Operations within that scope fail |
| Role inherited from group/project | Detected if access persists |
| Database technical user attempts new connection | No longer permitted |
| Old pipeline reruns | Does not restore account/credentials against policy |
| New workload post-cutover | Continues performing approved tasks |
| Leaver owner attempts secret retrieval | No longer has read access |
| Cross-tenant request using old identity | Cannot cross tenant boundary |
| SaaS local role remains after SCIM delete | Detected by reconciliation |
| Unexpired self-contained JWT | Track technical/TTL limits; do not falsely claim instant revoke |

If issued tokens cannot be invalidated immediately, explicitly document the **residual window** and mitigating controls rather than reporting "all permissions revoked immediately."

## 21. Deciding Keep, Migrate, Disable, or Delete

| Decision | Condition | Work Required |
| --- | --- | --- |
| **Keep** | Account retains valid purpose | Owner attests, narrow scope, and schedule review |
| **Reduce** | Account still used but overprivileged | Revoke excess entitlements, readback |
| **Migrate** | Better identity/credential available | Cutover, limit overlap, revoke old path |
| **Disable** | Temporary suspension or dependency check | Block appropriate rights, monitor |
| **Revoke** | Permissions/credentials lack justification | Block issuer, token paths, and ACLs |
| **Delete** | Dependencies stopped and revocation complete | Remove principal, retain audit metadata |
| **Investigate** | Owner/consumers unknown | Assign owner, SLA, interim controls |
| **Emergency block** | Suspected credential compromise | Block immediately per incident runbook |

**Not every inactive account should be deleted immediately.** Recovery accounts, infrequent batch accounts, or specially retained accounts require clear justification, an owner, and compensating controls.

## 22. Auditing and preserving evidence

A retirement record should capture:

- Account ID, principal ID, issuer, tenant, resource, and environment.
- Owner, technical contact, and approver.
- Business justification and reason why the need ended.
- Timestamps for discovery, decision, disable, revoke, and delete.
- List of credentials/references processed, **without storing raw secrets**.
- Changed roles, groups, ACLs, trusts, and API scopes.
- Connector/issuer results and target readback.
- Denied authorization tests, including token TTL limits.
- Impact on active workloads and cutover confirmation.
- IaC/GitOps updates and absence of re-provisioning.
- Open incidents/exceptions, remediation owners, and deadlines.

Audit logs must be protected for integrity, access control, and retention per policy. Do not delete evidence needed for investigation just because the principal was deleted.

## 23. Metrics for non-human account cleanup quality

| Metric | Meaning |
| --- | --- |
| **Dormant account count** | Number of NHAs with no observed activity over a set threshold |
| **Ownerless NHA count** | Accounts lacking an identified valid owner |
| **Confirmed unused count** | Accounts confirmed unneeded by owner/dependency review |
| **Deprovision completion rate** | Share of requests with completed revoke/delete operations |
| **Verified revoke rate** | Share actually losing access at targets |
| **Time to deny** | Latency from revocation decision to API denial |
| **Credential residue** | Keys/secrets/certs remaining valid post-retirement |
| **Re-provision incidents** | Identities/roles recreated by automation |
| **Retirement outage incidents** | Outages caused by deleting while valid consumers remained |
| **Partner integration leftovers** | Credentials persisting after contract termination |
| **Mover/Leaver access drift** | Old workload/owner permissions remaining |
| **Exception overdue** | Suspected unused accounts lacking timely decisions |

A cleanup wave deleting many accounts is not a success if it breaks production or leaves valid tokens and roles active. **Balance verified revocation, risk, and operational impact.**

## 24. Pre-deletion checklist

- [ ] Account has accurate ID, issuer, tenant, and environment.
- [ ] Owner or designated delegate has been identified.
- [ ] Evidence confirms workload/purpose is no longer valid.
- [ ] Decision does not rely solely on `lastLogin` or `lastUsed`.
- [ ] All jobs, consumers, and backup dependencies have been surveyed.
- [ ] All keys, certificates, token paths, and trust bindings are identified.
- [ ] Direct, inherited roles/groups/ACLs and ABAC policies are reviewed.
- [ ] Appropriate approval or incident authority is obtained.
- [ ] Cutover or controlled shutdown of consuming sources is prepared.
- [ ] Old credentials are blocked at the issuer, not only deleted from the vault.
- [ ] Permissions at applications/databases/APIs are removed and read back.
- [ ] Old sessions/access tokens are handled per platform capability.
- [ ] IaC/GitOps/connectors are updated to prevent account recreation.
- [ ] Other valid workloads are verified to keep operating.
- [ ] Negative authorization tests are run where needed.
- [ ] Audits, exceptions, deadlines, and owners for remaining items exist.
- [ ] Inventory is updated to retired/deleted while preserving required metadata.

## 25. Self-Check Questions

**Scenario A:** An account running a year-end job has not logged in for 10 months. Can it be deleted immediately as unused? **No.** Check task schedules, owner, and recovery needs.

**Scenario B:** An old service account was deleted from the IdP, yet an API key at the gateway remains valid. Is revocation successful? **No.** Block the credential path where the key is accepted and verify.

**Scenario C:** The employee who created an NHA has left, while the service still runs. Should the NHA be deleted immediately? **Not automatically.** Transfer ownership, revoke personal permissions, and evaluate the workload separately.

**Scenario D:** Terraform defines a service principal; an engineer deletes the principal directly in the cloud. What might happen? **IaC recreates the principal/role** on the next apply; the desired state must be updated.

**Scenario E:** A direct role was removed, yet the NHA retains admin via a parent project. What is missing? **Effective entitlement reconciliation** and removal of inherited grant paths.

**Scenario F:** An OAuth client secret was revoked, yet old JWTs are still accepted by the API. Can verified revoke be closed? **Not yet**; check token TTL, resource-side authorization, and the residual window.

**Scenario G:** An account is shared by multiple applications. The owner of app A confirms it is no longer needed. Can it be deleted now? **No.** Confirm remaining consumers and establish a proper cutover.

## Key Takeaways

**Deleting unused non-human accounts** is not simply removing an account name, but **terminating all unjustified authentication and access paths** after identifying the owner, workload, credentials, and operational dependencies. Distinguish **inactive, orphan, disabled, revoked, and retired**; execute **inventory → owner attestation → dependency review → cutover/disable → revoke → readback/deny test → delete → audit**, flexing order during incidents. Within **Joiner–Mover–Leaver**, manage workload and owner lifecycles separately, coordinating **IdP/SSO, SCIM, RBAC/ABAC, service/machine identity, credential governance, and reconciliation** to **eliminate residual access without disrupting still-valid services**.
