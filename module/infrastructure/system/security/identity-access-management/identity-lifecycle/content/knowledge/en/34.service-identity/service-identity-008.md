# Revoking Service Identity in IAM Identity Lifecycle

**Revoking service identity** (*service identity revocation/deprovisioning*) is the controlled process of terminating or restricting **the authentication capability and access permissions of a non-human identity** when a service, workload, integration, or usage purpose is no longer valid. In **Identity and Access Management (IAM)**, the goal is not merely deleting an account: systems must prevent remaining credentials, tokens, roles, groups, and sessions from continuing to access resources, while avoiding disruption to workloads with legitimate dependencies.

For example, a report-export job uses service account `report-exporter` with permission to read a database and write data to a bucket. When the job stops operating, the organization must revoke tokens/API keys, data-read roles, bucket-write rights, and the service identity at its issuer. If only the account name is deleted from a management table while access keys stay valid at the resource server, **residual access** remains.

This topic belongs to IAM identity lifecycle management under the **Joiner–Mover–Leaver (JML)** model: service identities are not employees, yet require analogous events for **onboarding, purpose/permission changes, and retirement**. Workflows connect **IdP, SSO, SCIM, RBAC/ABAC, credential management, auditing, and account reconciliation**, though not every mechanism built for human identities applies directly to workloads.

## 1. What is service identity and why is revocation hard?

A **service identity** identifies a software component or automated process: a backend application, batch job, CI/CD runner, microservice, agent, bot, or system integration. That identity may use:

- Service accounts in a directory, cloud IAM, or application platform.
- OAuth 2.0 clients and access tokens with `client_credentials`, when supported by the platform.
- Managed identities or workload identity federation.
- API keys, client secrets, certificates, SSH keys, or credentials in a secret manager.
- Kubernetes `ServiceAccount`s paired with token mechanisms and RBAC rights.
- Database logins, roles, or local technical accounts.
- Principals in SaaS, queue, storage, or cloud provider systems.

One workload can hold **multiple credentials for the same identity** and **multiple identities across different environments**. Moreover, issued tokens can remain valid even after the underlying secret is deleted. Safe revocation requires knowing **which identity, using which credentials, accessing which resources, with what dependencies**.

| Component | May require revocation | Notes |
| --- | --- | --- |
| Identity/principal | Service account, cloud principal, OAuth client | May link to multiple workloads |
| Credential | Password, key, certificate, client secret | Each credential has its own lifecycle |
| Token | Access token, refresh token if present, technical session | Revocation latency depends on resource server |
| Entitlement | Role, group, policy binding, ACL | Includes direct and inherited permissions |
| Trust configuration | Federated identity binding, audience, subject | Can allow minting new tokens |
| Execution environment | Deployment, job, runner, secret mount | Running processes may hold cached credentials |
| Ownership | Owner, team, contract, and purpose | Must prevent unowned accounts |

**Deleting a credential does not remove a principal's permissions**. Conversely, removing a role does not guarantee issued tokens lose execution capability instantaneously.

## 2. When is revocation required?

A service identity needs review or revocation when:

1. An application, job, pipeline, or integration **ceases operation**.
2. A workload **migrates to managed identity** and old credentials are no longer needed.
3. A project, tenant, partner contract, or environment **ends**.
4. Signs indicate a **credential leaked, was misused, or was compromised**.
5. Granted permissions are **overly broad**, obsolete, or shifted in scope.
6. The accountable owner/team changed without a valid successor.
7. Credentials **expired**, require replacement, or were deprecated by policy.
8. An account is discovered **orphaned**, duplicated, or lacking valid usage evidence.
9. An **access review/recertification** requires Revoke/Reduce.
10. A human JML event affects someone holding secrets or operating the workload.

**A human owner leaving is not proof that the workload's mission has ended.** Separate **revoking the owner's personal access** from **shutting down a business-serving service identity**; transfer ownership and verify dependencies before acting.

## 3. Distinguishing disable, revoke, rotate, and delete

| Action | Goal | When to use | What must NOT be inferred |
| --- | --- | --- | --- |
| **Disable principal** | Block or restrict identity activity per platform | Incident, pending verification, service stop | Does not necessarily invalidate all issued tokens |
| **Revoke credential** | Reject specific secret/key/cert | Credential leaked or unneeded | Does not automatically remove roles/ACLs |
| **Rotate credential** | Replace old secret with new secret | Workload still runs; secret at risk | Not identity decommissioning |
| **Revoke entitlement** | Remove permission, role, group, policy binding | Narrow scope or remove one right | Identity may still authenticate |
| **Revoke token/session** | Curb remaining live tokens/sessions | Emergency revocation or post-incident | Depends on issuer and API capabilities |
| **Delete identity** | Remove principal from management system | Retired with zero remaining dependencies | Must not substitute for verifying revocation |
| **Remove federation trust** | Block exchanging workload assertions for tokens | No longer trust an issuer/subject/audience | Does not inherently invalidate old tokens |
| **Retire deployment** | Stop the request-originating runtime | Job/service shut down under control | Does not ensure secrets are purged from copies |

**Revocation** is the desired security outcome: the subject can no longer use invalid access paths. **Deletion** is merely a technical operation that can break recovery and does not guarantee complete revocation.

## 4. Inventorying before revocation

You cannot safely revoke an identity without knowing where it is used. A minimal inventory record should include:

| Field | Purpose | Illustrative example |
| --- | --- | --- |
| `serviceIdentityId` | Identifier key independent of display name | `svc-report-042` |
| `principalId` | Identifier in the identity provider/issuer | `cloud-principal-198` |
| `workloadId` | Links job or service | `daily-report-exporter` |
| `ownerTeam` | Accountable team | `analytics-platform` |
| `environment` | Environment boundary | `production` |
| `tenantId` | Organization/customer boundary | `tenant-a` |
| `credentialRefs` | Vault/secret references; never store raw secrets | `vault/ref/report-042` |
| `permissions` | Effective permissions at target systems | `dataset.read` |
| `dependencies` | Producers/consumers and job schedules | `batch-report-01` |
| `lastObservedUse` | Activity signal with source/timestamp | `2026-11-20T06:00Z` |
| `lifecycleStatus` | Active, retiring, revoked, archived | `retiring` |
| `revokeOwner` | Person handling the incident/change | `iam-ops` |

This is purely an **illustrative data model**, not a SCIM schema or specific API.

Sources to reconcile can include cloud IAM, IdP/directories, secrets managers, CI/CD, Kubernetes, databases, SaaS apps, and resource server logs. **Never rely on `lastUsed` alone to declare deletion safe**: a workload may run quarterly, exist for disaster recovery, or send requests via unlogged paths.

## 5. Threat model: risks during the revocation process

| Risk | Bad outcome | Control |
| --- | --- | --- |
| Deleting a shared identity | Multiple services go down together | Inventory, dependency graph, and owner confirmation |
| Deleting only one API key | Another key still works | Enumerate every credential/version |
| Old tokens remain accepted | Attacker keeps calling APIs | TTL, revocation/introspection, current-grant checks |
| Secret was copied | Deleting from vault leaves copies valid | Revoke at issuer/resource, rotate |
| Removing target rights while source sync remains | Connector re-grants permissions | Fix authoritative source/desired state |
| Credential embedded in image/logs/backups | Permissions reactivated from old copies | Revoke credential and remediate artifact copies |
| Revoking wrong-tenant identity | Outage or missed target | Stable identifiers, environment, and scope |
| Parallel worker runs during deprovisioning | Inconsistent state | Cutover plan, pause, fencing |
| Closing ticket on connector 200 | Effective access persists | Readback and negative authorization tests |
| Missing owner handoff on Mover/Leaver | Unowned credentials | JML ownership reconciliation |

Distinguish **planned routine revocation** from **emergency compromise revocation**. During credential leaks, prioritize rapid access blocking and containment; minimizing disruption matters, yet compromised privileges must never be prolonged unnecessarily.

## 6. State-based revocation workflow

```mermaid
flowchart TD
    A[Decommission event or risk detected] --> B[Reconcile identity, owner, and dependencies]
    B --> C{Urgent security incident?}
    C -->|Yes| D[Lock access paths and isolate per incident runbook]
    C -->|No| E[Plan cutover and change approval]
    D --> F[Enumerate credentials, tokens, roles, and federation]
    E --> F
    F --> G[Stop callers or cut over to replacement identity]
    G --> H[Revoke unneeded credentials, entitlements, and trust]
    H --> I[Disable/delete principal when appropriate]
    I --> J[Read back at issuer and target systems]
    J --> K{Actual access remains?}
    K -->|Yes| L[Escalate, remediate, and check re-grant sources]
    K -->|No| M[Verify target workloads remain safe]
    M --> N[Audit, complete, and update inventory]
```

Steps must adapt to each platform; certain situations require **immediate disablement or revocation before dependency analysis completes**. Workflows need clear decision-makers, risk tiers, and safe recovery plans rather than applying one rigid order to every system.

## 7. Planned revocation: avoiding workload outages

For an application nearing retirement or migrating to a new identity:

1. **Confirm owner and retirement approval**, linked to a ticket/change ID.
2. **Find all consumers** using that identity, credential, service principal, or role.
3. **Create a replacement identity** if the workload keeps running; grant least privilege per resource/action.
4. **Update workload deployments** and secret references without placing secrets in source code.
5. **Monitored cutover:** track requests under old vs. new identities.
6. **Stop issuing new tokens** from the old trust path once justified.
7. **Revoke all old credentials**, removing obsolete entitlements and federation links.
8. **Verify APIs/databases/storage** reject old access while the updated application operates properly.
9. **Disable/delete the old principal** once dependencies are resolved.
10. **Close the audit loop**, mark the identity retired, and store evidence.

A transition period may be needed when clients cannot switch simultaneously. If an **overlap** exists between old and new credentials, set a strict deadline, monitor usage, and execute closure; never keep two access paths open indefinitely.

## 8. Emergency revocation upon credential compromise

When a secret, certificate, API key, or federated trust shows signs of compromise:

- Trigger **incident response** and identify affected systems, credentials, resources, and tenants.
- **Block the credential at issuer/target** as supported; never merely delete the secret from a repo.
- Isolate the workload or narrow scope if signs show attackers still control the runtime.
- Revoke/downgrade related roles, policy bindings, or trust relationships as needed.
- Assess **issued tokens** and available invalidation/TTL/introspection/resource-side denial mechanisms.
- **Issue a replacement secret through a protected workflow** if the app must stay online.
- Inspect logs for anomalies: token issuance, data reads, role edits, post-exposure activity.
- Hunt for secret copies across pipelines, images, logs, configs, artifacts, and other environments.
- Verify **actual authorization** at APIs/resource servers, not only IAM dashboard status.
- Log evidence, containment timestamp, owner, impact, and recovery decisions.

**Swapping a secret only stops new authentications with the old secret**, unless the platform explicitly ties that swap to invalidating issued tokens/sessions. Never promise every issued JWT dies instantaneously from secret rotation alone.

## 9. Credential revocation: tailor by type

### Passwords and API keys

A service account may hold multiple keys or alternating passwords. Locate every active credential, its scope, age, and distribution points. **Deleting a secret in the vault does not erase copies already injected into running runners**. Revocation at the issuer is essential to block usage.

### OAuth client secrets/certificates

Apps using `client_credentials` may authenticate via client secrets, private-key JWTs, or mTLS, depending on the authorization server. Revocation must target that credential at the authorization server while evaluating **already-issued access tokens** at resource servers.

When multiple keys/certificates are active concurrently, specify exact **key IDs or certificate thumbprints** so cutover does not accidentally kill the new credential. Verify accepted token issuers, audiences, and scopes.

### Workload identity federation

Federation lets workloads obtain tokens without necessarily holding long-lived secrets. This **does not eliminate revocation**: trust policies may still allow the same workload subject to request new tokens.

Revocation may require removing **subject/issuer/audience bindings**, environment conditions, service principal rights, or resource links. Verify both **zero new tokens issued** and **old tokens cannot bypass policy**.

### Managed identity

With managed identities, credentials are typically platform-managed. Revoking access requires editing/removing role assignments, policies, and workload associations; removing a workload from an environment does not always strip all assigned entitlements automatically.

**Never apply a single "delete key" command across every service identity type**. Match actions to the actual authentication model.

## 10. Tokens and sessions: distinct from source credentials

An already-issued access token may be a **bearer token** accepted by resource servers until `exp` even after the client secret is revoked. With introspected tokens, online status checks enable early invalidation; with offline-verified self-contained JWTs, residual exposure usually depends on TTL and supplemental policy checks.

```text
Credential used to request token
       |
       v
Authorization Server ----> Access Token ----> Resource Server
       |                       |
  Revoke credential       Token still valid?
       |                       |
Prevent new issuance     Check revocation mechanism
```

Measures to combine:

- Short-lived access tokens tailored to the workload.
- Revocation/introspection where supported by the platform.
- Resource server checks of current principal, role, or policy version on high-risk operations.
- Terminating server-side sessions/credentials when supported.
- Removing roles/ACLs to deny access even while a token remains valid for authentication.
- Detecting and handling tokens minted for retired identities.
- Tracking latency from revoke decision to API actually denying requests.

**Never confuse an OIDC ID token with an API access token**. Standard service-to-service calls use access tokens matching audience and scope; revocation must be evaluated at the **authorization enforcement point**.

## 11. RBAC/ABAC and effective permissions post-revocation

A service identity can receive permissions through:

- Direct cloud IAM roles.
- Directory groups or SaaS groups.
- Inherited roles from project/organization/subscription.
- Resource ACLs or database grants.
- ABAC/PBAC based on workload, tenant, and environment attributes.
- Federation trust permitting assumption of another identity.
- Secondary credentials or a second identity holding matching rights.

For example, `orders-sync` is no longer allowed to write to bucket A. Removing the direct `bucket-writer` role is insufficient if the workload still inherits `storage.admin` from its parent project.

```text
effective_permissions(identity, resource)
    = direct_grants
    + inherited_roles
    + group_based_entitlements
    + policy_based_access
    + other_valid_trust_paths
```

This is a mental model; set addition is not a formal authorization algorithm. Reconciliation must factor in **deny precedence, policy conditions, and exact runtime context**. Never infer effective access loss from role names or a single connector response.

## 12. Revocation via IdP, SCIM, and target applications

An **IdP/Directory** may govern technical identities or groups, yet not all service identities live inside an employee IdP. **SCIM** synchronizes Users/Groups in protocol-supporting apps, whereas managing OAuth clients, secrets, cloud roles, or certificates usually requires specialized APIs.

| Layer | Action needed | Limitation |
| --- | --- | --- |
| **IdP/AD** | Disable technical account, remove groups if relevant | Does not always govern local service principals |
| **SSO** | Check federation dependencies if used by service | Human SSO does not revoke machine-to-machine keys |
| **SCIM/connector** | Deprovision supported Users/Groups/entitlements | SCIM is not a universal standard to revoke OAuth tokens |
| **Cloud IAM** | Remove principal bindings, roles, policies/trust | Must check inheritance and eventual consistency |
| **Application/database** | Revoke roles, ACLs, accounts, sessions | Locally assigned rights may exist outside IAM |
| **Secret manager** | Stop minting secrets, manage versions and rotation | Deleting secret records does not revoke copies |
| **Kubernetes/CI-CD** | Remove service account bindings/secret refs/runner rights | Existing tokens/runtimes require separate evaluation |
| **Audit/reconciliation** | Read back and confirm deny | Does not replace API-level enforcement |

**SCIM `active=false` does not guarantee every token, key, or ACL is invalidated**. Identify which system is authoritative and where permissions are enforced.

## 13. Relationship to Joiner–Mover–Leaver

### Joiner — creating workload identities with built-in controls

When creating a service identity, capture workload ID, owner, purpose, environment, resource scope, credential lifecycle, and revocation mechanics. **Setting expirations and retirement criteria at provisioning time** makes future revocation verifiable rather than forcing forensics on unowned accounts years later.

### Mover — changing services and accountable people

Service identity Mover includes changing projects/tenants, environments, API functions, or owning teams. This requires **recomputing desired entitlements**, granting valid new permissions, stripping old ones, and handling dependent credentials/tokens.

Mover of a **human secret holder** is a separate event: strip personal permissions on vaults, pipelines, and deployments, and transfer workload ownership. Do not automatically disable the service identity simply because its creator transferred departments.

### Leaver — terminating workloads or relationships

When a workload ends, execute controlled retirement, block token/credential paths, and remove target permissions. When a **partner contract** expires, review revoking partner technical identities, including keys independent of user SSO. When a **human owner resigns**, focus on revoking their personal rights and transferring ownership before altering the service identity.

**Human Leaver and Service Leaver differ in triggers and dependencies**; both must prevent residual access.

## 14. Owners, approvers, and Separation of Duties

Every service identity must have a **clear technical owner or accountable team**, yet workload owners should not be able to self-create, self-approve, and self-grant admin rights outside all controls.

A revocation workflow may involve:

| Role | Responsibility |
| --- | --- |
| Workload owner | Confirms purpose, dependencies, and decommission scope |
| Application/resource owner | Confirms affected entitlements and resources |
| IAM/PAM team | Executes identity, role, and credential changes |
| Security/incident commander | Authorizes emergency blocks during active risk |
| Operator/SRE | Executes cutover and monitors workload health |
| Independent reviewer | Validates evidence and remediation |

**SoD must never become an excuse to delay blocking compromised credentials during an incident**. Organizations can pre-authorize emergency response authority paired with independent post-action audit, provided clear justification is logged.

## 15. Reconciliation: desired state vs. observed state

After revocation, read back **actual permissions** from both issuers and target consumers.

```text
desired = permitted_access(workload_id, current_purpose, approved_scope)
observed = effective_access(principal, roles, groups, ACL, token_paths)

excess = observed - desired
missing = desired - observed
```

This is a **logical model**, not arithmetic blindly applicable to every ABAC policy. Observe token-issuance rights, inherited roles, caches, and active sessions.

A closed-loop cycle:

1. Identify exact identity/principal and all credential paths.
2. Compute desired permissions after change or retirement.
3. Revoke at authoritative source systems.
4. Read back issuer, group, role, policy, and target app state.
5. Verify the resource server **denies the revoked action**.
6. Monitor propagation lag and remediate lingering rights.
7. Record evidence, timestamps, owner, and unclosed exceptions.

**A connector reporting success proves only that the management call was accepted, not that runtime access has ceased.**

## 16. Negative authorization tests post-revocation

Test both **no new tokens issued** and **no continued access via old paths**.

| Scenario | Expected |
| --- | --- |
| Revoked credential requests new access token | Rejected |
| Federated workload subject with removed trust | Cannot exchange assertion for new token |
| Unexpired old access token calls API | Rejected per active revocation criteria; if instant revoke unsupported, govern residual window |
| Database read role removed | Queries using revoked rights fail |
| IdP group removed while SaaS retains direct role | Readback detects remaining role |
| Direct cloud role removed while parent project role remains | Effective permission test catches access |
| Pipeline still mounts old secret | Usage blocked and copies remediated |
| New workload after cutover | Still completes legitimate tasks |
| Tenant A revoked | Cannot access tenant A with old identity/credentials |
| Service account retired while old job retries | Does not recreate unauthorized access paths |
| Owner hit Leaver | Former owner can no longer retrieve secrets or deploy |
| Connector retries stale event | Does not re-grant revoked permissions |

If a platform can invalidate tokens only upon TTL expiry, reports must state the **technical limitation and exposure window**—never report instant success without evidence.

## 17. Preventing race conditions and unintended re-provisioning

Revocation workflows may run concurrently with provisioning or deployments:

- Workflow A requests removing a group.
- Workflow B retries an old queued grant command.
- Pipeline C redeploys an old secret.
- Application D caches roles for active sessions.

Design must include:

1. **Versioning or generation** on desired state to identify the latest command.
2. **Idempotency keys** for revoke/retry operations.
3. **Fencing** so stale grants cannot resurrect removed entitlements.
4. **Checking JML and resource scope before granting**.
5. **Propagation monitoring** across IdP, connectors, and targets.
6. **Event ordering** and handling duplicate/out-of-order events.
7. **Periodic reconciliation** to detect re-granted permissions.
8. **Negative tests** after appropriate cache/propagation delays.

Never conclude retirement is complete just because the account vanished from an inventory UI. A deployment still configured with old credentials may restart or probe alternate access paths.

## 18. Example: replacing an API key with workload federation

An `inventory-sync` service uses a long-lived API key to read a data warehouse. The organization migrates to federated workload identity:

1. Identify workload, owner, environment, issuer, and API resources.
2. Configure a federated identity binding restricted by **subject, audience, and environment**.
3. Grant only the `inventory.read` role on approved resources.
4. Update the app to fetch tokens via the new path without logging tokens.
5. Test legitimate access, denied out-of-scope access, and operational stability.
6. Cut over traffic while monitoring any remaining uses of the old API key.
7. Revoke the old key at the issuer and remediate secrets in CI/CD and vaults.
8. Verify the old key **can no longer be used**; inspect already-issued tokens.
9. Revoke the old role/identity if unused elsewhere.
10. Update inventory and mark remediation verified.

**Replacing an API key with federation does not reduce permissions by itself** if trust bindings are overly broad. Constrain both principals and exact needed permissions.

## 19. Example: retiring a CI/CD service account

A retired pipeline still holds a secret with production deployment rights. Workflow:

| Finding | Action | Evidence |
| --- | --- | --- |
| Pipeline archived | Confirm no dependent jobs/runners remain | Owner and change ID |
| Service principal still active | Disable/revoke per platform | Principal status |
| Secret present in runner and vault | Revoke source credential; clean refs/copies under control | Key version/secret reference |
| Production role still assigned | Remove role and policy bindings | IAM readback |
| Old tokens may stay valid | Check runtime and TTL/revocation | API deny test |
| Pipeline creator resigned | Check personal access to repo/secrets | JML evidence |
| Terraform/GitOps still defines grant | Update desired state to prevent recreation | Config review |
| Retirement complete | Record owner, timestamps, reconciliation outcome | Audit trail |

Deleting only the secret from the repository while the principal retains permissions and other credentials stay active leaves revocation incomplete.

## 20. Partner integrations and cross-tenant access

A partner integration may use OAuth clients, API keys, or certificates to access contracted data. When the contract ends:

- Block all token/credential issuance paths tied to the contract.
- Revoke scopes, roles, policy bindings, and permissions by **partner ID, contract ID, tenant**.
- Remove federation trust if the trust relationship ends.
- Check issued tokens and technical accounts in SaaS/internal apps.
- Verify APIs deny access to out-of-contract data or past effective end dates.
- Preserve data and logs required under retention obligations without destroying evidence carelessly.
- Notify system owners and track unresolved discrepancies.

**A partner's IdP still authenticating partner staff does not mean the partner integration retains rights in your enterprise**. Resource-server authorization must enforce current contracts, subjects, tenants, and policies.

## 21. Measuring service identity revocation quality

| Metric | Meaning |
| --- | --- |
| **Service identity inventory coverage** | % of workloads with recorded principal, owner, and entitlements |
| **Orphaned service identities** | Identities lacking a confirmed owner or purpose |
| **Credential revoke completion** | % of targeted keys/secrets blocked at the issuer |
| **Residual effective privileges** | Permissions still usable after a deprovisioning decision |
| **Time to deny** | Latency from revoke decision to API actually denying access |
| **Unrotated exposed credentials** | Suspected leaked credentials not yet swapped/revoked |
| **Token lifetime exposure window** | Risk window from issued tokens not yet invalidated |
| **Re-provision incidents** | Old grant commands or IaC restoring removed permissions |
| **Retirement outage rate** | Incidents from deleting identities still serving valid consumers |
| **JML owner drift** | Mover/Leaver staff still managing secrets or workloads |
| **Verified remediation rate** | % of revoked items backed by readback/deny evidence |
| **Access review exception age** | Age of technical permissions lacking final decisions |

Reports should **separate "revoke command dispatched" from "actual access blocked"**. Permissions capable of modifying policies, deleting logs, or exporting sensitive data must be prioritized by risk, not raw counts.

## 22. Auditing and evidence preservation

A meaningful revocation record captures **identity/principal ID, workload/owner, resource/tenant, reason, ticket/incident ref, start time, approver, dependency decisions, modified credentials/roles, connector responses, readback, negative tests, and final outcome**.

For credentials, store **non-sensitive references or fingerprints**—never store plaintext passwords, private keys, access tokens, refresh tokens, cookies, or secrets inside tickets and audit logs.

Protect evidence integrity; personnel operating workloads should not be able to arbitrarily erase their own audit trails. During incidents, preserve pre-revocation snapshots for investigation under authorized procedures.

## 23. Practical checklist before closing a revocation request

- [ ] Exact service identity, issuer, tenant, environment, and owner identified.
- [ ] Current purpose and dependent workloads/consumers mapped.
- [ ] Classified as planned retirement or emergency compromise.
- [ ] Proper approval or incident authority obtained.
- [ ] Workload cutover/shutdown handled as needed.
- [ ] Enumerated **all credential and token paths**.
- [ ] Revoked invalid secrets/keys/certificates at issuers.
- [ ] Removed unneeded roles, groups, ACLs, policy bindings, and trust.
- [ ] Checked secondary accounts, inherited rights, and other environments.
- [ ] Updated IaC/GitOps/connector desired state to prevent re-provisioning.
- [ ] Read back entitlements at both source and target.
- [ ] Tested API/resource server denial of revoked permissions.
- [ ] Evaluated residual token/session windows and mitigating controls.
- [ ] Verified unrelated valid workloads remain unaffected.
- [ ] Logged audit, owner, deadline, and exceptions if incomplete.
- [ ] Updated inventory to appropriate retired/revoked status.

## 24. Self-check questions

**Scenario A:** Operations deletes a client secret, yet an unexpired access token still calls the API successfully. Is revocation complete? **No.** Evaluate TTL and resource-server revocation/authorization mechanisms.

**Scenario B:** The engineer who created a service account resigns, while the payment service still runs. Delete the account immediately? **Not automatically.** Transfer ownership, revoke personal permissions, and verify the workload before altering the identity.

**Scenario C:** Direct role removed, yet the service retains permissions via a role inherited from the parent cloud project. What is the issue? **Residual effective entitlements**; reconcile inheritance paths.

**Scenario D:** A service migrates from API keys to federation, yet trust allows any repository in the organization. Is least privilege achieved? **No.** Restrict issuer/subject/audience and resource scope.

**Scenario E:** A pipeline was deleted while Terraform still defines the service principal's role binding. What can happen? **Re-provisioning/privilege resurrection** on the next IaC run; update desired state.

**Scenario F:** SCIM returns HTTP 204 on deprovisioning, yet the SaaS app retains a local role on the service account. Close the ticket? **No.** Perform application readback and remediation.

**Scenario G:** An old token cannot be revoked immediately and has 10 minutes left on its TTL. Report "instant revocation complete"? **No.** Document the limitation, mitigate risk, and verify once the residual window closes.

## Key takeaway

**Revoking service identity** means **ending invalid workload authentication and authorization**, not just deleting an account or secret. A complete workflow identifies **owners, consumers, resource scopes, credentials, tokens, roles/groups/ACLs, trust, and inherited rights**, handles **planned cutover** separately from **emergency compromise**, and performs **readback and API negative tests against old rights**. Within **Joiner–Mover–Leaver**, distinguish workload lifecycles from secret-holding employees' lifecycles; coordinate **IdP/SSO, SCIM, RBAC/ABAC, service account governance, access reviews, auditing, and reconciliation** to eliminate residual access **without breaking legitimately operating services**.
