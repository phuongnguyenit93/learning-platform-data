# Reviewing Non-human Accounts: Reviewing Non-human Identities Across the IAM Lifecycle

## 1. What Is Reviewing Non-human Accounts?

In **Identity and Access Management (IAM)**, a **non-human account** is an account or identity used primarily by **applications, services, servers, pipelines, automation, bots, or devices**, rather than a human logging in interactively to perform individual work. **Reviewing non-human accounts** is the activity of **inspecting and re-attesting** their identities, permissions, credentials, purposes of use, accountable owners, and lifecycle states.

For example, account **svc-report-exporter** was granted read and report-export access on the Finance system. A year later, engineering replaced the old pipeline with another service, yet the old account's credentials and roles remained valid. A real review must answer: **is this service still running, who is accountable, which permissions remain necessary, which keys exist, which applications still accept them, and how should they be updated or revoked?**

Reviews are not just scanning an account list and clicking **ACTIVE**. They must connect three decisions:

1. **Business:** does the non-human identity still serve a legitimate task?
2. **Security:** do its permission set, trust relationships, credentials, and environment follow **least privilege**?
3. **Technical:** were the decided changes actually executed at **IdP, cloud IAM, vault, SaaS, APIs/resource servers** and verified completely?

Within the **Identity Lifecycle** module under **Joiner–Mover–Leaver (JML)**, human owners can join, change roles, or leave, while workloads can continue living independently. Therefore, reviews must separate the **owner's human lifecycle** from the **machine account's lifecycle**, avoiding both mistakes: retaining a departed person's secrets indefinitely, or accidentally deleting a production account serving a valid business function.

### Learning Objectives

After this lesson, learners can:

- Distinguish non-human accounts, service principals, managed/workload identities, bots, credentials, and sessions.
- Inventory and correlate account–workload–service owner–tenant–credential using reliable identifiers.
- Design periodic and event-driven campaigns prioritized by risk.
- Analyze **expected, assigned, effective, and used access**, alongside telemetry reliability.
- Evaluate cloud permissions, OAuth, RBAC/ABAC/PBAC, secrets, trusts, SoD, and indirect admin paths.
- Make decisions: **KEEP, REDUCE, ROTATE, TRANSFER_OWNER, REPLACE, REVOKE, or EXCEPTION**.
- Execute planned changes to minimize disruption and verify actual permissions at targets.
- Establish audits, KPIs, tests, and workflows for orphaned or compromised accounts.

## 2. What Types of Accounts Are Non-human Accounts?

Not every non-human identity looks like a human user account. Common types:

| Type | Example | Characteristics Needing Review |
| --- | --- | --- |
| **Service account** | `svc-billing-sync` in an OS or SaaS | Account may hold passwords, SSH keys, tokens, or permissions |
| **Service principal / application identity** | App calling finance APIs | Client ID, credentials/federation, app roles, and tenant |
| **Managed identity** | Workload obtaining tokens from cloud platform | May have no operator-held secret; still holds roles and trusts |
| **Workload identity** | Kubernetes pod, VM, container, serverless job | Links workload runtime to credential issuance policies |
| **CI/CD identity** | Production deploy pipeline | Repository, branch, environment trust, action scope |
| **Automation/RPA bot** | Invoice-processing bot | May use UI/API; sometimes configured like a human user |
| **Integration account** | ERP ↔ CRM connector | API scopes, refresh grants, vendor ownership, and expiry |
| **Device/machine account** | Network gear, hosts, kiosks | Keys/certificates, physical hardware, registration, and posture |
| **Database technical account** | `app_reader`, `backup_operator` | Schema rights, data export, and rotation |
| **Emergency non-human identity** | Recovery automation, break-glass service | Emergency scope, activation, audit, and separate duration |

A service account might be a **User record in a SaaS**, a **service principal in a directory**, or a **machine credential at a cloud provider**. Hence "reviewing non-human accounts" must start from the **target architecture**, rather than forcing one schema onto everything.

## 3. Distinguishing Identity, Account, Credential, Workload, and Owner

| Concept | Meaning | Example |
| --- | --- | --- |
| **Workload/service** | Application or task needing to run | `billing-sync-job` |
| **Non-human identity (NHI)** | Logical identifier representing the workload | `workload:billing-sync:prod` |
| **Target account/principal** | Subject recognized by a target system | `saas-service-user-27` |
| **Credential** | Proof authenticating the account | Certificate, OAuth client secret, API key |
| **Session/token** | Time-bounded access proof | Access token for billing API |
| **Owner/team** | Unit accountable for purpose and risk | `team-finance-platform` |
| **Runtime** | Where the workload runs | Production namespace, VM, CI runner |
| **Entitlement** | Specific resource permission | READ billing for `org-a` |
| **Trust policy** | Who can assume the principal or receive tokens | Repository and branch allowed to assume role |

Relationships are not necessarily one-to-one. **One workload can use multiple principals**, one principal can hold **multiple credentials**, and one owner can be accountable for dozens of bots. Deleting one secret does not delete entitlements; changing owners does not rotate every credential.

**Owner does not mean direct interactive login user.** The owner is accountable for purpose, approvals, and incident handling, while the workload uses a machine identity to call APIs.

## 4. How Reviewing NHAs Differs from Reviewing Users

| Criterion | Human Identity | Non-human Identity |
| --- | --- | --- |
| Primary basis | HRIS, employment/sponsor, job role | Service catalog, CMDB, workload registry, owner, and deployment |
| Who can justify need | Manager or resource owner | Service owner, platform/team owner, and data owner |
| How it signs in | Typically interactive, MFA/SSO | Client credentials, certificates, managed identity, workload federation |
| Activity signals | User sessions, human operations | Jobs, API calls, tokens, crons/batches, backend dependencies |
| When owner leaves | Can lock human access immediately | Transfer ownership, address secrets, check if service still needed |
| Specific risks | Privilege accumulation, account takeover | Long-lived secrets, orphaned principals, overbroad trusts, M2M lateral movement |
| Revocation verification | IdP/SSO/sessions/apps | Principal/roles/credentials/tokens/trusts/runtime/target APIs |
| Impact of wrong revocation | User cannot work | Critical production services, integrations, or batches halt |

**Never treat "rotate password every 90 days" as the sole control** for machine identities. Rotating one password while a pipeline retains another broad PAT leaves the risk unresolved.

Conversely, never exempt controls because an account "has no human user": accountable owners, least privilege, secret lifecycles, reviews, audits, and endpoint authorization are all still required.

## 5. Why Must We Review?

Risks accumulate silently:

- **Orphaned accounts:** creator left or owning team disbanded; no one is accountable.
- **Excessive privilege:** a metrics/data-reading bot holds tenant-wide admin rights.
- **Long-lived static secrets:** non-expiring or unrotated passwords/API keys.
- **Credential sprawl:** identical secrets copied across config files, CI variables, dev laptops, container images, and vaults.
- **Privilege escalation:** service principals allowed to self-grant rights or alter IAM policies.
- **Overbroad trust:** one identity usable by any repository/namespace or cloud account.
- **Unused but active:** old integrations stopped running while keys and roles remain.
- **Multi-tenant confusion:** one principal holds rights in `org-b` when its task serves `org-a` only.
- **Weak attribution:** one account shared across apps prevents audits from pinning down the acting workload.
- **Residual access:** principal disabled in one place while API keys, cached tokens, or direct ACLs remain accepted.

The goal of reviewing is **reducing risk while preserving continuity of legitimate services**. A high-risk account does not always get deleted instantly; you need to map dependencies, required permissions, and replacement rollouts.

## 6. How Review, Reconciliation, and Rotation Differ

| Activity | Question | Output |
| --- | --- | --- |
| **Discovery/inventory** | Which non-human identities and credentials exist? | Sourced inventory with confidence levels |
| **Recertification/review** | Are identity, owner, permissions, and auth method still valid? | KEEP/REDUCE/REVOKE... decisions |
| **Reconciliation** | Do actual target rights/credentials match expected state? | Discrepancies and readback evidence |
| **Secret rotation** | Was the old credential replaced by a new policy-compliant one? | New secret works, old secret invalid |
| **Deprovisioning** | Which accounts, roles, trusts, and credentials must end? | Executed changes |
| **Effective-access verification** | Post-change, which actions actually ALLOW/DENY? | Authorization evidence at targets |
| **Incident response** | How to contain a suspected compromised NHI? | Containment, credential revocation, investigation |

**Selecting "REVOKE" in a review is not enough** if targets still accept the API key. **Rotation "SUCCESS" is not enough** if the old secret keeps working indefinitely alongside it. **Reconciliation matching IGA data is not enough** if expected access itself was defined too broadly.

## 7. Who Has Authority to Review?

| Role | Responsibility |
| --- | --- |
| **Business/service owner** | Proves the workload remains needed and its business function |
| **Technical owner/SRE** | Confirms deployments, dependencies, credentials, and runbooks |
| **Resource/data owner** | Approves access to sensitive data and resources |
| **IAM/IGA governance** | Designs policies, campaigns, role mappings, and audits |
| **Cloud/platform owner** | Checks trusts, cloud roles, and runtime permissions |
| **Security/risk owner** | Inspects privileges, SoD, exceptions, and residual risk |
| **Credential/PKI/vault owner** | Manages issuance, rotation, revocation, and secret protection |
| **Provisioning automation/operator** | Executes approved grants/revocations |
| **Independent reviewer/auditor** | Verifies evidence and post-reviews; does not grant rights by default |

Never route every item to **whoever created the account**: they may have switched jobs or hold only technical permissions without knowing current business need. For sensitive access, even a team manager may lack authority to approve reading another tenant's data.

**One person may hold multiple roles**, yet SoD must check whether the same identity is self-creating, self-approving, and self-granting privileges. Admin-privilege reviewers should be independent per policy.

## 8. Ownership Must Have Continuity

Every critical NHI should have at least:

- **Owning service/team**, managed in a service catalog or authoritative source.
- **Accountable owner** or group responsible for business decisions.
- **Technical operator**, able to manage secrets, deployments, and incidents.
- **Resource/data owner** when access spans other systems.
- **Backup/escalation owner** when the primary owner is unavailable.
- **Lifecycle state** of the workload and business application.

If the owner is no longer ACTIVE or the team disbanded, status is **OWNER_UNVERIFIED/TRANSFER_REQUIRED**, never auto-marked **KEEP**. Yet do not delete production accounts blindly before mapping dependencies; you can **freeze new permissions, restrict edits, and trigger ownership remediation** per risk.

An email distribution list alone does not prove accountability if nobody monitors it or holds authority. Cross-check team registries and actual authorized approvers.

## 9. Sources to Reconcile During Inventory

| Source | What It Shows | Limitations |
| --- | --- | --- |
| **IdP/directory** | Service principals, app registrations, groups, owners | Misses SaaS-local API keys |
| **Cloud IAM** | Roles, policies, service accounts, trusts/assume-role | Does not reflect external SaaS grants |
| **Vault/secret manager** | Secret/cert metadata, owners, leases, rotation | Does not prove all copies of secrets are gone |
| **PKI/CA** | Certificate issuance, validity, revocations | Does not prove runtime is still active |
| **Kubernetes/service mesh** | ServiceAccounts, workload bindings, identities, RBAC | Does not identify business owners |
| **CI/CD platform** | Pipeline tokens, deploy keys, runner identities | Often holds separate secret variables and permissions |
| **SaaS/API gateway** | Integration accounts, API tokens, scopes, logs | May lack read access or upstream context |
| **Database/OS** | Technical users, grants, SSH keys, cron accounts | Outside SCIM or IdP |
| **CMDB/service catalog** | Services, deployments, owners, lifecycle states | May be stale or miss exception accounts |
| **Audit/SIEM/telemetry** | Token usage, job runs, access decisions | Coverage gaps do not equal non-usage |

Tag each record with **`sourceSystem`, `extractedAt`, `sourceVersion`, `coverage`, and `confidence`**. Never merge two principals solely because they share a display name or email.

## 10. Identity Correlation: Do Not Mislink Accounts Across Systems

One workload can appear under multiple identifiers:

~~~text
Service catalog:   service=billing-sync, environment=prod
Cloud principal:   cloud-principal-9a7 (org-a account)
Kubernetes SA:     namespace=finance-prod, name=billing-sync
OAuth client:      clientId=billing-sync-prod-client
SaaS account:      integration-user-872
Vault secret ref:  vault/finance/billing-sync/legacy-api-key
~~~

This could be **one integration chain**, yet never assume a one-to-one link without authoritative mapping. Store **principal type, issuer/namespace, tenant, `targetAccountId`, `workloadId`, and `deploymentRef`**.

**Client ID is not a secret** and may collide as a string across systems; correlate using **`issuer/tenant + clientId`** or contract-appropriate keys. In OIDC, **`issuer + subject`** is meaningful within a verified source. **Email, hostname, or service name** is insufficient for merging identities in multi-tenant environments.

If account mapping is ambiguous, classify as **`UNVERIFIED_IDENTITY_LINK`** and investigate. Never let a review decision on principal A mistakenly delete credentials of principal B.

## 11. Normalizing Review Item Data

An item needs sufficient context for reviewers to grasp impact:

| Attribute | Example | Meaning |
| --- | --- | --- |
| **identityId/principalId** | `nhi-prod-billing-sync` | Stable internal/target identifier |
| **principalType** | `CLOUD_SERVICE_PRINCIPAL` | Technical classification |
| **serviceId/workloadId** | `billing-sync` | Task linkage |
| **ownerTeam/backupOwner** | `finance-platform` / `sre` | Remediation accountability |
| **environment** | `production` | Operational impact |
| **tenant/account/project** | `org-a` / `cloud-prod` | Entity/system scope |
| **resourceScope** | `billing API` + `finance datastore` | Actual resources |
| **role/permissionPaths** | `BillingReader` via role binding | How permissions are granted |
| **credentialRefs** | `cert-12`, `vault-secret-22` | Credential lifecycle inspection |
| **trustBindings** | OIDC subject → cloud role | Who may use the identity |
| **lastUsedAt/coverage** | 30-day logs, 80% coverage | Signal, not conclusion |
| **deploymentStatus** | `ACTIVE` | Service catalog basis |
| **riskTier** | `HIGH` | Reviewer routing |
| **reviewPolicy/version** | `nhi-review-v4` | Decision baseline |
| **decision/remediation** | `REDUCE`/`PENDING` | Tracked until verified |

Credential fields must hold **references only**; never expose passwords, private keys, access/refresh tokens, or raw API keys in review campaigns.

## 12. Risk Classification of Non-human Accounts

| Factor | Lower Risk | Higher Risk |
| --- | --- | --- |
| **Permission** | Read on one resource | IAM admin, delete, export, grant roles |
| **Scope** | Single service/namespace | Entire cloud account, organization, multi-tenant |
| **Credential** | Federated/short-lived, audience-bound | Long-lived static key, copied broadly |
| **Trust** | Bound to one workload/branch | Wildcard repository or any principal |
| **Environment** | Isolated test, synthetic data | Production, financial, secrets, or personal data |
| **Owner** | Valid team and backup | Departed/unknown owner |
| **Usage telemetry** | Sufficient audits and posture | Unobservable, missing logs |
| **Lifetime** | Expires with job | Indefinite standing privilege |
| **Connectivity** | Restricted auth paths | Public API, easily reused credentials |
| **Dependencies** | Easy to swap and revoke | Single identity shared across critical systems |

A **"read-only"** account can still be high risk if it reads secrets or all customer data. Conversely, a production account with bounded restart rights may require **JIT/PAM** rather than outright removal.

**Risk scores only help prioritize**; they never override hard-deny policies or authoritative owner approvals.

## 13. When Are Reviews Needed?

**Periodic campaigns** can be scheduled by risk tier: e.g., quarterly for admin permissions, semi-annually for clearly owned read-only integrations, or on another suitable cadence. These are **internal examples**, not a mandatory universal schedule.

**Event-driven triggers** are equally important:

- Creator/owner/project lead **Mover or Leaver**.
- Workload decommissioned, promoted across environments, or moved namespaces/tenants.
- Service contract, vendor integration, or sponsor ended.
- Secret/certificate nearing expiry, leaked, or failed rotation.
- Role/trust policy changed permissions or expanded assumable subjects.
- Account found **ownerless, long unused, or holding duplicate keys**.
- Wildcard permissions or SoD conflicts detected.
- Security incidents or token anomalies.
- Migration from static secrets to workload federation.
- Resource/data classification changes.

**Incident response and critical Leaver revocations must never wait for a campaign.** Reviews re-attest standing rights and clarify ownership; urgent revocations require dedicated workflows under SLA.

## 14. Point-in-Time Reviews: Snapshots and Freshness

When launching a campaign, IAM/IGA must collect a **snapshot** of accounts, roles, credentials, owners, service deployments, usage, and trust relationships.

A snapshot is useful only when it records:

- **`CollectedAt`/`extractedAt`** per target.
- **Source authority/version** and collection scope.
- **Completeness/coverage** of entitlements and credentials.
- **Observed effective rights** where checkable.
- **Current service/owner lifecycle** at snapshot time.
- **Policy version** used for scoring or conflict detection.
- **Review deadline/overall deadline**.

**Data can change while reviewers work.** Roles expand, services pause, or owners become Leavers after snapshot export. Before remediation, **revalidate** current state rather than overwriting newer changes with stale decisions.

## 15. Expected, Assigned, Effective, and Used Access

Distinguish four data layers:

| Layer | Question | Source |
| --- | --- | --- |
| **Expected access** | What permissions should the workload hold per task and policy? | Service catalog, access approvals, owner, and IGA |
| **Assigned access** | What grants are configured at the target? | IAM roles, groups, API accounts, database GRANTs |
| **Effective access** | What can it actually do given trusts, denies, scopes, tokens, and resource policies? | PDP/PEP, IAM policy evaluation, target API tests |
| **Used access** | What activity was observed in the log window? | Cloud/SaaS/API/DB telemetry |

Example:

~~~text
Expected:    BillingReader on org-a/billing-reports
Assigned:    BillingReader + OrganizationAdministrator
Effective:   READ billing + MANAGE_ACCESS across org-a
Used:        READ billing daily; no MANAGE_ACCESS seen in 60-day logs

Finding:     MANAGE_ACCESS exceeds approved need,
             not merely because it was 'unused'.
~~~

**Zero observed usage does not prove an entitlement is unneeded**: quarterly backups, incident-only DR jobs, or missing log coverage can explain zero logs. **Observed usage also does not prove access is legitimate** if the action exceeded purpose or used a compromised credential.

## 16. Reviewing Direct and Indirect Grant Paths

An identity can gain permissions through:

- Direct roles or group memberships.
- Nested groups and role hierarchies.
- Cloud identity policies combined with resource policies.
- Assume-role/trust relationships.
- Service-account tokens or workload identity bindings.
- Database role/schema grants.
- SaaS direct ACLs/shares.
- Secret vault policies able to read other credentials.
- Capabilities to **impersonate**, **create service-account tokens**, **attach roles**, or modify policies.
- CI/CD admin permissions able to alter workflows to grab production credentials.

Example:

~~~text
Workload: service-report-worker
  -> Kubernetes service account
  -> trusted federation subject
  -> cloud role DataReader
  -> resource policy for READ bucket reports
  -> secret manager permission: GET_SECRET for admin-key
  -> indirect ability: use admin-key outside DataReader boundary
~~~

The role looks like **DataReader**, yet reading the admin secret creates an indirect privilege path. Reviews must inspect **what the principal can reach**, not just role display names.

When engines compute effective permissions, evaluate **explicit denies, conditions, resource scopes, session policies, and trusts**. Wildcard roles signal risk, though whether a specific action ALLOWs depends on multiple layers.

## 17. Reviewing Secrets, Keys, Certificates, and Tokens

| Credential | Fields to Evaluate | Notes |
| --- | --- | --- |
| **Password** | Owner, vault, rotation, usage locations, shared exposure | Avoid human accounts with fixed passwords for bots |
| **API key** | Target, scope, `issuedAt`/expiry, `lastUsed`, revocation | Not all APIs support automatic expiration |
| **OAuth client secret** | Issuer, `clientId`, expiration, storage, and permissions | Never treat `clientId` as a secret |
| **Private key/certificate** | Certificate profile, `notAfter`, CA trust, revocation, key protection | Valid certificate does not prove current owner |
| **SSH deploy key** | Repository, read/write, host, rotation | Easily overlooked outside the IdP |
| **Cloud access key** | Principal, permissions, last used, lifecycle | Differs from managed identities/temporary credentials |
| **PAT** | Principal, owner, scopes, repo/resource | Can survive after IdP group changes |
| **Federated workload token** | Issuer, audience, subject claim, TTL, trust config | Typically short-lived yet trusts can still be overbroad |
| **Kubernetes token** | Service account, pod binding, lifetime, projection | Never assume every token is short-lived |

**Never collect raw credentials for reviews.** Campaigns need only metadata and controlled references. When unknown where all copies of a secret exist, mark **`UNKNOWN_COPY_COVERAGE`** rather than claiming "the vault is the sole copy" just because vault integration exists.

## 18. Rotation: Changing Credentials Does Not Narrow Permissions

A safe rotation cycle typically follows:

1. Confirm which **identity and target** are in scope.
2. Create a new credential matching policy **purpose/scope/TTL**.
3. Update **vault/secret references** and authorized deployments.
4. Verify the workload uses the new credential via health checks or controlled tests.
5. Invalidate the old credential within a **managed overlap window**.
6. Inspect old sessions/tokens and access paths per risk.
7. Update inventory and logs, recording new/old `credentialRefs`.

**A deployment-complete rotation may still leave excess access** if the account keeps `OrganizationAdmin`. Conversely, deleting an old key before mapping dependencies breaks pipelines. Reviews should separate **credential decisions** from **entitlement decisions**.

During compromises, never wait out routine overlap windows; execute **incident containment** and policy recovery to cut how long suspected credentials remain accepted.

## 19. Migrating from Static Secrets to Workload Federation

Where platforms support it, **workload identity federation** or **managed identity** reduces storing long-lived secrets. Instead of placing an eternal client secret in a pipeline, a workload presents a short-lived token/assertion from a trusted issuer to obtain scoped access.

Yet moving to federation **does not eliminate trust-policy risk**:

- Is the **Issuer** strictly trusted and not overly broad?
- Does **Audience** match the exact relying party/token exchange endpoint?
- Do **Subject/claims** bind specific repositories, branches, environments, or service accounts?
- Could someone **spin up a spoofed workload** carrying identical claims?
- Who can edit pipeline definitions and trust configurations?
- Do granted roles/permissions exceed need?
- Are token TTLs, proof/bindings, and revocation strategies adequate?

**OIDC supplies signed identity assertions for federation**, yet holding an OIDC token does not entitle a principal to access every cloud resource. Relying parties must validate issuer, signature, audience, time, subject, and trust policies.

During review, a trust policy like **`repo:any/branch:any → production-admin`** can be riskier than a tightly scoped static secret, despite having no long-lived secret. Assess the **actual control path**.

## 20. OAuth 2.0 and Client Credentials for Non-human Accounts

For non-interactive API-calling services, **OAuth 2.0 client credentials grant** is an option when supported by the authorization server and resource server.

~~~text
Workload -> Authorization Server:
    authenticate client using approved method
    request token with permitted scopes / audience

Authorization Server:
    validate client and granted permissions
    issue access token subject to policy

Workload -> Resource Server:
    present access token

Resource Server:
    validate token and check action/resource/tenant authorization
~~~

Reviews must inspect **client registration, credentials/federation, permitted scopes, target audience, application roles, owner, and token lifetime**.

**Client credentials do not automatically represent an employed human**; if the business flow truly requires user-delegated access, never replace user consent with an overprivileged service principal to skip authorization. **OAuth scopes** constrain token/API claims, not object- or tenant-level authorization on their own.

Revoking a token at the Authorization Server may not immediately cause **self-contained JWT access tokens** to be rejected at every resource server if they check only signature and expiry. Evaluate introspection, denylists, policy freshness, TTLs, and system-specific revocation strategies.

## 21. Cloud IAM Roles and Trust Relationships

In clouds, a service account or service principal can **assume roles** or receive access through workload bindings. Reviews must answer concurrently:

| Layer | Question |
| --- | --- |
| **Principal identity** | Which principal is identified, and in which account/project/tenant? |
| **Trust policy** | Who can use/assume/impersonate that principal? |
| **Permission policy** | Once authenticated, what can the principal do? |
| **Resource policy** | Do target resources add conditions or extra grants? |
| **Session conditions** | Are TTL, audience, claims, source network, or context enforced? |
| **Organization/tenant guardrails** | Are explicit denies or org boundaries applied? |
| **Credential evidence** | Are token issuance/audits valid and fresh? |

For example, a service principal with a narrow role that **any developer in the organization can impersonate** effectively exposes those rights beyond the owning team. Conversely, a READ permission in cloud account A does not grant cross-account access to account B unless trust/resource policies permit it.

**Do not review only directly attached policies**; evaluate trust subjects, role-modification rights, principal chaining, and privilege-escalation paths.

## 22. Kubernetes: Service Accounts and Workload Identity

A workload on Kubernetes may use a **ServiceAccount** to access the Kubernetes API or obtain tokens for federation. Reviews must check:

- Namespace, ServiceAccount name, owning workload/deployment.
- RoleBindings/ClusterRoleBindings and Kubernetes API permissions.
- Token projection, audience, expiration, and automount policy.
- Which pods/deployments are configured to use this ServiceAccount.
- Whether pods/SAs can read secrets, create workloads, or impersonate.
- OIDC/workload federation mappings to cloud roles, if any.
- Admission/security context/network policies per threat model.
- Audit policies and paths to verify effective permissions.

Example:

~~~text
Namespace: finance-prod
ServiceAccount: billing-sync
Kubernetes RBAC: read configmaps for own namespace
Cloud federation: subject system:serviceaccount:finance-prod:billing-sync
Cloud role: billing-read-only
Owner: finance-platform
~~~

If the trust policy accepts **any ServiceAccount in any namespace**, an unrelated workload can claim the wrong cloud role. Moreover, **creating a Kubernetes ServiceAccount does not prove which pods actually used it**; cross-check workload specs, runtime attestation/logs, and token issuance per observability.

## 23. CI/CD and Non-human Identities in Pipelines

CI/CD handles builds, tests, releases, deployments, and production infrastructure changes. Identities to review include **runners, build bots, deploy keys, artifact publishers, OIDC federation clients, and release automation**.

| Review Area | Question |
| --- | --- |
| **Repository trust** | Which branches/tags/refs may receive production access? |
| **Workflow governance** | Who can edit pipeline YAML/scripts that fetch tokens? |
| **Secret storage** | Are long-lived keys stored in variables or images? |
| **Environment protection** | Does production require independent approvers? |
| **Artifact provenance** | Which build is deploying and who signed it? |
| **Runner isolation** | Can shared runners read another job's secrets? |
| **Cloud roles** | Scoped to deploying one service or admin over the whole account? |
| **Token handling** | Are TTLs and audiences as short/narrow as needed? |

A **`deploy-bot`** account with no interactive login can still hold sensitive production privileges. Never treat "nobody logs into the bot" as low risk. Conversely, a pipeline idle for 45 days may simply follow a release cadence, insufficient grounds to delete.

**SoD** may prohibit code authors from self-approving production deployments. Reviews must examine both **human control of CI/CD configuration** and **machine privileges**, not merely service principal lists.

## 24. SaaS Integrations, RPA, and Legacy Service Accounts

Some SaaS tools support only "integration users" with username/password or static API tokens; RPA bots may log into UIs like humans. Those are **technical constraints**, not exemptions from review.

Check:

1. Does the platform offer **service principals/API-only accounts** instead of interactive users?
2. Do API keys have individual **scopes, expiry, rotation, and revocation**?
3. Was the user/bot granted **super-admin** for lack of granular roles?
4. Are credentials in a **vault**, or hardcoded in scripts/screenshots?
5. Does the bot use an approved **MFA bypass**, and is that bypass monitored?
6. Are **owner, runbook, job schedule, tenant/resources**, and disable impact documented?
7. Does the SaaS hold **local roles or shares/ACLs** outside IdP/SCIM?
8. Is there a plan to **replace the legacy integration** once safer protocols are supported?

**Never bind an employee's human account to automation without justification and Leaver-impact management.** For irreplaceable legacy accounts, require time-bound exceptions, narrowed permissions, credential controls, and audits.

## 25. SCIM, IdP, SSO, and Limits on Non-human Accounts

| Mechanism | What It Supports | What Not to Misunderstand |
| --- | --- | --- |
| **HRIS** | Identifies whether human owners/workers are employed | Not the permission source for workloads |
| **Service catalog/CMDB** | Owners, lifecycles, dependencies | ACTIVE records may be stale or omit NHIs |
| **IdP** | Directory principals, app registrations, policies | Does not automatically see all SaaS tokens/keys |
| **SSO/OIDC** | User authentication; can serve as federation issuer | Does not grant business rights to machines |
| **OAuth 2.0** | Client authentication, access tokens, and scopes | Scopes do not replace object authorization |
| **SCIM 2.0** | Core User/Group provisioning at Service Providers | Does not standardize all service principals/secrets/cloud roles |
| **IGA** | Owner workflows, reviews, expected entitlements, audits | Review decision does not prove target applied changes |
| **PAM/JIT** | Time-bound privileged access, activation, session oversight | Does not replace cloud/workload trust reviews |
| **RBAC/ABAC/PBAC** | Roles and context-aware permission rules | PEPs must still enforce per resource/action |

A service account may appear as a **SCIM User** in a SaaS app, yet many systems keep **API tokens, local bots, or dedicated service principals** outside SCIM core. **SCIM User `active=false` does not automatically revoke all client credentials, tokens, or secrets.**

**IdP user SSO logout is not a complete NHI revocation mechanism.** Locate the exact **principals, credential issuers, resource servers, and vaults/PKI**.

## 26. RBAC, ABAC, and PBAC When Reviewing NHIs

**Role-Based Access Control (RBAC)** assigns rights via roles; **Attribute-Based Access Control (ABAC)** uses workload, resource, and environment attributes; **Policy-Based Access Control (PBAC)** structures decision rules by policy. Catalog grants do not guarantee identical effective rights at resource servers.

Illustrative policy:

~~~text
ALLOW READ_BILLING_REPORT(report) IF
    principal.type == WORKLOAD
    AND principal.serviceId == "billing-sync"
    AND principal.environment == "production"
    AND principal.tenantId == report.tenantId
    AND principal.hasRole("BillingReader", report.projectId)
    AND credential.issuer IN trustedIssuers
    AND credential.audience == "billing-api"
    AND credential.notExpired
    AND workload.trustBindingCurrentlyValid
    AND NOT principal.suspended
    AND noHigherPriorityDeny
~~~

This is **pseudocode**. Resource servers must check **exact object/action/tenant**, never trusting client-sent `serviceId` headers. **A token carrying scope `billing:read` does not grant access to read every invoice across all tenants.**

Reviews must verify:

- **Assigned role sets** and permissions arising via hierarchies/trusts.
- **Policy conditions** genuinely bounding environment, origin, and resources.
- **Explicit denies** and tenant-specific exceptions.
- **Policy version/freshness** at PDP/PEP.
- **Endpoints** bypassing the expected authorization layer.

**A KEEP decision on a role never waives ABAC/PBAC constraints** after a service changes owners, environments, or resource classifications.

## 27. Separation of Duties and Indirect Control Rights

**SoD (Segregation of Duties)** applies beyond pairs of human roles. For NHIs, inspect **who controls the workload**, alters code, issues tokens, approves deployments, and edits audits.

| Capability A | Capability B | Risk |
| --- | --- | --- |
| Pipeline builds artifacts | Pipeline self-approves and deploys to production | Bypasses independent review |
| Bot creates invoices | Bot approves the exact invoices it created | Self-completes sensitive transactions |
| Service principal grants IAM roles | Same principal edits audits/monitoring | Privilege escalation and cover-up |
| Developer edits workload federation trust | Same person self-approves production rights | Opens self-impersonation path |
| NHI reads admin secrets | NHI runs resource-modifying commands | Exceeds direct role limits |

A service account may need two capabilities for operational scheduling; if policy grants an exception, require **a risk owner, independent approval, compensating controls, scope, expiry, and monitoring**. Never use the "bot" label to waive SoD or permit everything.

For **dynamic SoD**, enforce checks at transaction level: e.g., **creator identity cannot approve the same invoice**, not just separating role names in a portal.

## 28. End-to-End Non-human Account Review Process

~~~mermaid
flowchart TD
    A["Define risk scope & campaign"] --> B["Inventory principals / credentials / trusts / owners"]
    B --> C["Identity correlation, snapshot, and coverage"]
    C --> D["Compute expected, assigned, effective, and used access"]
    D --> E["Assign authorized reviewers"]
    E --> F{"Task and permissions still valid?"}
    F -->|"Keep"| G["KEEP with rationale / review schedule"]
    F -->|"Excess scope"| H["REDUCE / REPLACE / ROTATE"]
    F -->|"No longer needed"| I["REVOKE / DECOMMISSION"]
    F -->|"Missing owner"| J["TRANSFER_OWNER / investigate"]
    F -->|"Exception"| K["RISK REVIEW / time-bound exception"]
    F -->|"Unclear"| L["NEEDS_EVIDENCE / never auto-Keep"]
    H --> M["Impact analysis and remediation plan"]
    I --> M
    J --> M
    K --> N["Approve compensating controls, expiry, and owner"]
    G --> O["Audit decision"]
    N --> O
    M --> P["Execute via target, vault, CI/CD, IAM"]
    P --> Q["Readback and effective-access testing"]
    Q --> R{"Expected state reached?"}
    R -->|"Yes"| O
    R -->|"No/UNKNOWN"| S["UNVERIFIED/BLOCKED, owner and deadline"]
    S --> Q
    L --> E
    O --> T["Next campaign/KPI/recertification"]
~~~

**A KEEP decision does not necessarily require technical changes**, yet still requires an owner, scope, and credible evidence. **A REVOKE decision must pass through remediation/readback**, never closing just because a reviewer clicked revoke.

## 29. Assigning Reviewers by Authority, Not Convenience

One item may need multiple decisions:

| What Needs Confirmation | Appropriate Reviewer |
| --- | --- |
| Service still runs and has business justification | Service/business owner |
| How workloads consume credentials | Technical owner, platform team |
| Which financial data the NHI may read | Finance data owner |
| Whether cloud roles can grant rights/impersonate | Cloud IAM/security owner |
| Whether CI/CD trust permits production deploys | Platform/Security and release governance |
| Accepting static-key or wildcard exceptions | Risk owner per policy thresholds |
| Post-check verifying access was removed | IAM/target operator or independent reviewer per policy |

Reviewers **need not be whoever originally created the credential**; it may have been created years ago. Approvers must hold authority over the **role, tenant, resource classification, and risk tier**.

If multiple services share an account, **verify every dependency and owner**; one team clicking Revoke could break another app. This signals the need to **split the shared identity** into dedicated principals where feasible.

## 30. Review Decision Matrix

| Decision | When Appropriate? | Actions and Evidence |
| --- | --- | --- |
| **KEEP/ATTEST** | Service needed; rights/credentials/trusts aligned | Record owner, justification, next expiry/review |
| **REDUCE** | Permissions or trust scope exceed task | Narrow roles, API scopes, resources/branches/tenants; test |
| **ROTATE** | Credential old/at-risk or due per schedule | Issue new, verify use, disable old, and read back |
| **REPLACE/MIGRATE** | Static secret replaceable by managed/federated identity | Migration plan, canary, reconcile, delete old path |
| **TRANSFER_OWNER** | Owner Mover/Leaver while service remains needed | New owner accepts accountability; review all keys/rights |
| **REVOKE/DECOMMISSION** | Service no longer needed or replaced | Dependency analysis, revoke trusts/secrets, verify Deny |
| **TEMPORARY_EXCEPTION** | Genuine need not yet architecturally fixable | Independent risk approval, compensating controls, expiry, follow-up |
| **NEEDS_EVIDENCE/BLOCKED** | Account mapping, owner, or target rights uncertain | Investigate; never auto-conclude valid |

**ROTATE and REDUCE are distinct decisions.** An account remains overprivileged after rotation; conversely, roles may shrink while a static key remains leaked.

**KEEP does not extend expiring credentials indefinitely.** If a certificate or grant has an expiration date, extending it must meet separate issuance/renewal policies.

## 31. Presenting Permissions and Risks in Business Terms

Reviewers should not see only:

~~~text
principalId: cloud-sa-09
roles: RoleA, RoleB, TokenPolicy3
lastUsed: 2026-11-02
~~~

Instead, display:

~~~text
Service: Billing sync production
Owner: Finance Platform
Business purpose: Sync invoices from ERP to reporting system
Environment/Tenant: production / org-a
Observed actions: READ billing, WRITE processed-status
Risk: Can MANAGE_ACCESS across all of org-a
Credential: Long-lived static key, vault managed, unknown expiry
Dependencies: ERP job 02:00, billing-api client, dashboard service
Recommended actions:
  1. Reduce cloud role: remove MANAGE_ACCESS
  2. Migrate static key -> workload federation
  3. Validate production smoke tests
Evidence coverage: Billing API audit 90 days, cloud control-plane audit complete,
                   third-party credential usage UNKNOWN
~~~

**Clear business purpose prevents rubber-stamping.** Still show high-risk technical permissions: secret reads, policy edits, or impersonation rights.

## 32. Sample Review Item JSON

This is an **organization-designed illustrative schema**, not a SCIM or OIDC standard:

~~~json
{
  "campaignId": "nhi-recert-2026-q4",
  "reviewItemId": "nhi-item-0029",
  "principal": {
    "identityId": "nhi-billing-sync-prod",
    "principalType": "SERVICE_PRINCIPAL",
    "issuer": "org-a-cloud-identity",
    "targetPrincipalId": "cloud-sp-9a7",
    "tenantId": "org-a"
  },
  "workload": {
    "serviceId": "billing-sync",
    "environment": "production",
    "ownerTeam": "finance-platform",
    "backupOwner": "sre-oncall",
    "lifecycleState": "ACTIVE"
  },
  "access": {
    "expectedRoles": ["BillingReader", "BillingStatusWriter"],
    "assignedRoles": ["BillingReader", "BillingStatusWriter", "OrgIAMAdmin"],
    "effectiveRiskFinding": "EXCESSIVE_IAM_PRIVILEGE",
    "targetResources": ["billing-data/org-a", "billing-api/org-a"]
  },
  "credentials": [
    {
      "credentialRef": "vault/billing-sync/legacy-key",
      "type": "STATIC_API_KEY",
      "expiryStatus": "UNKNOWN"
    },
    {
      "credentialRef": "federation/billing-sync",
      "type": "OIDC_WORKLOAD_FEDERATION",
      "status": "CONFIGURED"
    }
  ],
  "evidence": {
    "snapshotVersion": "snapshot-2026-q4-v7",
    "usageWindowDays": 90,
    "usageCoverage": "PARTIAL",
    "targetReadbackAt": "2026-11-23T09:00:00+07:00"
  },
  "review": {
    "reviewerRef": "finance-service-owner",
    "decision": "REDUCE_AND_MIGRATE",
    "decisionStatus": "APPROVED",
    "remediationStatus": "PENDING",
    "effectiveAccessVerified": "UNKNOWN"
  }
}
~~~

**Keep the meaning of `UNKNOWN` honest.** Without proof the key stops working, never set `revoked=true` or `verified=true` just because an owner ticked a checkbox.

## 33. Reviewer Timeouts and Unowned Accounts

When a reviewer fails to respond by the deadline, workflows may **remind, escalate, reassign** to an authorized delegate, or follow terminal policy. Never default to:

- **KEEP** all accounts because nobody objected.
- **REVOKE** all production services immediately without checking dependencies.
- **Auto-approve** admin rights because a manager missed the deadline.

For exceptionally dangerous privileges, a pre-approved policy may require **temporarily suspending grants or credentials** alongside operational fallbacks. Without sufficient evidence, accurate states are **`OVERDUE`/`NEEDS_OWNER`/`BLOCKED`**, with owner/escalation and SLA.

**Former approvers who became Leavers or lost authority must not approve via old email links.** Verify authority at decision-receipt time, blocking late callbacks and race conditions.

## 34. When Owners Change Roles or Leave

Owner lifecycle is a **review trigger**, not the end of the NHI lifecycle.

| Owner Event | Action Needed for NHI |
| --- | --- |
| **Owner Joiner** | Verify assigned accountability, training, and scoped approvals |
| **Owner Mover** | Identify NHAs staying vs. moving; transfer ownership under control |
| **Owner Leaver** | Revoke personal rights, PATs, known credentials; find new owner |
| **Team disbanded** | Transfer service/app owner or plan controlled decommissioning |
| **Contractor sponsor expired** | Verify integration justification; assign new sponsor if permitted |
| **Resource owner changed** | Re-approve sensitive data entitlements per policy |

New owners should not merely receive a "transferred account" email. They must **accept business purpose, credential inventory, privileges, dependencies, incident on-call, rotation duties, and upcoming review schedules**.

Never leave **secrets previously owned by departed staff** in active use without assessing whether copies exist. Rotate/revoke per risk rather than merely changing `ownerTeam`.

## 35. Joiner: Creating Non-human Accounts from Verified Needs

New non-human identities are created when new apps/services deploy, often by Joiner engineers assigned build/ops tasks.

1. **Register service/workload** with `serviceId`, purpose, and environment.
2. Assign owner/team and authorized approvers.
3. Define **target systems, tenants, resources, actions, TTLs, and trust policies**.
4. Prefer **managed/federated identities or short-lived credentials** where supported.
5. Check **least privilege, SoD, privilege escalation, and cross-tenant scope**.
6. Approve roles/trusts/credentials by risk tier; never let developers self-grant OrgAdmin by default.
7. Provision principals and credentials via controlled sources.
8. Read back assigned permissions and test **ALLOW in scope, DENY out of scope**.
9. Set up monitoring, backup owners, rotation, and recertification cadences.

**Human Joiners never automatically spawn production-admin NHIs.** A new developer may create a pipeline identity only after service/cloud owners grant scoped permissions within their duties.

## 36. Mover: Moving Services, Owning Teams, or Environments

Owner Mover or workload Mover events alter **expected access**.

Example: integration migrates from **LegacyERP** to **BillingAPI v2**:

| Permission | Pre-Mover | Desired Post-Mover |
| --- | --- | --- |
| READ LegacyERP | Yes | REVOKE after verified cutover |
| WRITE LegacyERP status | Yes | REVOKE |
| READ BillingAPI v2 | Not yet | ALLOW within new scope |
| WRITE BillingAPI v2 | No | Add only if business logic requires |
| OrgIAMAdmin | Unneeded | DENY |

A proper plan must:

- Record **cutover time/rollback window** and deployment version state.
- Reconcile **roles, credentials, trusts, tokens, and direct ACLs** on the old service.
- Execute rollback-capable migrations before cutting old rights where business permits.
- Never allow "temporary dual access" to live forever post-cutover.
- Read back permissions on both systems and run negative tests.

**Changing owners** and **changing environments/tenants** are separate events; a dev approval never validates production access.

## 37. Leaver: Revoking Human Access, Protecting Workload Continuity

**Leaver** of an NHI creator/owner requires two parallel tracks:

### Revoking Personal Access

- Lock/revoke **user sessions, IdP roles, PATs, SSH keys, personal API keys, and local access** for the ended relationship.
- Check whether the person knew **shared secrets** and rotate per policy.
- Remove them from **vault ACLs, cloud IAM roles, CI/CD deploy rights, and approver chains**.
- Block stale jobs from re-granting human rights via late events/approvals.

### Maintaining or Ending the NHI

- If the workload remains needed, **transfer ownership to a valid person/team**, review credentials/trusts, and eliminate reliance on the Leaver's personal rights.
- If the workload has no remaining task, create a **decommission plan**, map dependencies, and revoke principals/roles/credentials.
- Reconcile target rights and token states.

**Never blindly delete production service accounts just because the creator left**, yet **never leave credentials they could access unrotated indefinitely**. Reviews must pair continuity with risk containment.

## 38. Non-human Account Offboarding: Safer Than a Delete Button

A service account may serve multiple jobs, requiring **dependency-aware decommissioning**:

1. Confirm **business owner** and decision to retire the service.
2. List **deployments, jobs, API consumers, queues, SaaS integrations, and secret references**.
3. Verify a **replacement** account or approved rollback path exists.
4. Block minting **new credentials/grants** from old workflows.
5. Apply **controlled disablement** or scope narrowing per policy.
6. Monitor health/telemetry of dependent services.
7. Revoke **cloud roles, trust bindings, API tokens, PKI certificates, vault access, and direct ACLs**.
8. Handle **running sessions, cached tokens, and long-lived credentials** per target.
9. Read back targets and verify out-of-scope operations **DENY**.
10. Retain **audits, preservable data, and `RETIRED` state**, rather than wiping all history.

If a system cannot verify one path lost access, keep status **`UNVERIFIED`** with an owner. **Successful local user deletion does not prove remote SaaS tokens lost validity.**

## 39. Handling Orphaned and Unknown-Purpose Accounts

A principal might:

- Lack an owner in the service catalog.
- Point to a Leaver former owner.
- Have no identifiable active deployment.
- Hold a secret used in unknown locations.
- Lack collected audits.
- Hold broad privileges or production access.

**Do not mark every item KEEP out of outage fear**, nor blindly delete every unfamiliar account. Use this workflow:

~~~mermaid
flowchart TD
    A["Detect orphaned/unknown NHI"] --> B["Verify identity, tenant, credentials, roles"]
    B --> C["Search service catalog, deployments, logs, owners"]
    C --> D{"Owner and valid need verified?"}
    D -->|"Yes"| E["Reassign / review least privilege and secrets"]
    D -->|"Not yet"| F["Risk-based containment / block new grants"]
    F --> G["Find dependencies; set deadline and escalation"]
    G --> H{"Valid dependency?"}
    H -->|"Yes"| E
    H -->|"No"| I["Decommission plan / controlled revocation"]
    H -->|"UNKNOWN"| J["BLOCKED with owner; never auto-Keep"]
    E --> K["Readback + audit"]
    I --> K
~~~

For dangerous rights like **unowned `OrgIAMAdmin`**, incident response may demand fast containment. Decisions must match risk and recovery options, never hiding missing data behind a "reviewed" label.

## 40. Pseudocode: Evaluating Review Conditions

~~~text
reviewNonHumanPrincipal(item, reviewer, requestedDecision):
    principal = resolvePrincipal(item.issuer, item.tenant, item.principalId)
    service = loadAuthoritativeServiceRecord(item.serviceId)
    owner = verifyCurrentServiceOwner(service)

    if principal.isAmbiguous or principal.isUnknown:
        return NEEDS_IDENTITY_CORRELATION

    if not reviewer.authorizedFor(principal, item.resourceScope, item.riskTier):
        return FORBIDDEN_REVIEW_DECISION

    if reviewer.hasProhibitedSoDConflict(principal, item):
        return INDEPENDENT_REVIEW_REQUIRED

    current = readCurrentRolesTrustCredentialsAndGrants(principal)
    if current.materiallyDifferentFrom(item.snapshot):
        return REVALIDATION_REQUIRED

    expected = calculateExpectedAccess(
        service.purpose,
        owner,
        principal.environment,
        item.tenant,
        current.policyVersion
    )

    risk = evaluateRisk(
        current.permissionExpansion,
        current.trustSubjects,
        current.credentialExposure,
        current.telemetryCoverage,
        expected
    )

    if requestedDecision == KEEP:
        if not service.active or not owner.valid:
            return MISSING_BUSINESS_EVIDENCE
        if risk.hardDeny or current.hasUnapprovedPrivilege:
            return POLICY_DENIED_OR_REMEDIATION_REQUIRED
        recordAttestationWithReasonAndExpiry(item, reviewer)
        return ATTESTED_WITH_REVIEW_CADENCE

    if requestedDecision in [REDUCE, ROTATE, REPLACE, REVOKE, TRANSFER_OWNER]:
        requireImpactPlanAndCorrectApprover(item, requestedDecision)
        createScopedRemediation(item, requestedDecision, expected, current)
        return REMEDIATION_PENDING

    if requestedDecision == TEMPORARY_EXCEPTION:
        requireIndependentRiskApprovalControlsAndExpiry(item)
        return EXCEPTION_PENDING_OR_APPROVED

    return NEEDS_EVIDENCE
~~~

**This is business pseudocode**, not a runnable SDK. Production systems must distinguish policy-eligible auto-reviews from cases needing human attestation, and represent missing target data as **`UNKNOWN`/`INDETERMINATE`** rather than inferring safety.

## 41. Pseudocode: Remediation and Readback Preventing Old-Privilege Regrants

~~~text
executeNhiRemediation(remediationId):
    job = loadVersionedRemediation(remediationId)
    current = loadCurrentAuthoritativeWorkloadAndPrincipalState(job)

    if job.state in [CANCELLED, VERIFIED_CLOSED]:
        return NO_ACTION

    if current.isNewerMaterialChangeThan(job.snapshot):
        return REVALIDATION_REQUIRED

    if job.isRevocation:
        disableNewCredentialIssuanceAndTrustIfNeeded(job)
        revokeTargetRoleGrantCredentialWithIdempotency(job)
        verifyNoUnauthorizedRegrantFromOldJobs(job)

    if job.isRotation:
        issueScopedCredentialUnderApprovedPolicy(job)
        verifyConsumerUsingNewCredential(job)
        revokeOldCredentialAccordingToRiskAndCutover(job)

    if job.isReduction:
        applyApprovedNarrowerScopeAtTarget(job)

    observed = readTargetPrincipalsRolesTrustAndCredentialStatus(job)
    if observed.unavailable:
        return UNVERIFIED_WITH_OWNER_AND_DEADLINE

    effective = verifyAllowedAndDeniedActionsOnAuthorizedTestResources(job)
    if not effective.matchesExpected:
        return REMEDIATION_NOT_COMPLETE

    recordEvidenceWithTargetVersionAndVerificationTime(job, observed)
    return VERIFIED_CLOSED
~~~

**Two independent systems do not form an atomic transaction merely by sharing one workflow.** Require idempotency, bounded retries, snapshots/versions, state transitions, and reconciliation. If a connector times out, **never blindly retry minting keys or granting roles** before reading back the target.

Do not treat **effective DENY at one endpoint** as proof every path is disabled; record the exact endpoints, sessions, tokens, and resources verified.

## 42. Audit Trail of an NHI Review

An audit record should explain:

- Which **campaign, `reviewItem`, and snapshot version** were used.
- How **principal/workload/target/tenant** were correlated.
- **Service owner, reviewer, and approval authority** at decision time.
- **Task, expected rights, assigned permissions, permission expansions/trusts**.
- Which **credential metadata** was reviewed without leaking secrets.
- **Decisions, rationales, exceptions, approval chains**.
- **Remediation commands, connector outputs, target readbacks, and effective access tests**.
- **Missing evidence gaps, owners, deadlines, and incident references**.

Example:

~~~json
{
  "eventId": "nhi-audit-2026-0029",
  "correlationId": "nhi-recert-2026-q4-item-0029",
  "eventType": "NHI_PERMISSION_REDUCED",
  "principalRef": "org-a/cloud-sp-9a7",
  "workloadRef": "billing-sync-prod",
  "ownerTeam": "finance-platform",
  "reviewerRef": "finance-service-owner",
  "targetSystem": "cloud-iam",
  "targetTenant": "org-a",
  "permissionRemoved": "OrgIAMAdmin",
  "permissionRetained": ["BillingReader", "BillingStatusWriter"],
  "decisionRef": "review-decision-029",
  "sourceSnapshotVersion": "snapshot-2026-q4-v7",
  "targetRoleReadback": "VERIFIED",
  "effectiveAccessTest": "VERIFIED_WITHIN_TEST_SCOPE",
  "occurredAt": "2026-11-23T10:15:00+07:00",
  "policyVersion": "nhi-review-v4"
}
~~~

**Sensitive audit data must be minimized and protected against unauthorized alteration/deletion.** Whoever administers an NHI should not also hold permission to delete all logs of that NHI's activity where policy requires independence.

## 43. Post-Review Monitoring and Alerting

| Signal | Meaning | Action |
| --- | --- | --- |
| NHI lacks owner or owner is Leaver | Governance drift | Transfer owner, assess secrets |
| Credential due yet unrotated | Outage/residual-secret risk | Plan renewal/rotation |
| New static secret created in prod | Potential bypass of federation policy | Review approval and scope |
| Wildcard role added outside approved delta | Privilege creep | Reconcile roles/trusts |
| Principal impersonated by unfamiliar workload | Overbroad trust or compromise | Investigate issuer, subject, token |
| Key used from unusual IP/region | Potential abuse | Correlate network/context; never conclude from IP alone |
| NHI still ALLOWs post-revoke | Residual access | Block and inspect targets/sessions |
| Workload decommissioned yet principal ACTIVE | Orphan account | Revocation plan |
| API client uses out-of-task scopes | Overprivilege | Reduce scope, API authorization |
| Review 100% KEEP in seconds | Suspicious rubber-stamping | Inspect reviewer and evidence quality |
| CI/CD trust expanded to all branches | Risk spike | Constrain ref/environment |
| New credential has unknown owner | Secret inventory gap | Assign/validate owner, audit |

**An alert does not mean a finding is confirmed.** A DR workload may sit idle for months yet remain essential. Base conclusions on **business purpose, trusts, effective target rights, telemetry coverage, and approvals**.

## 44. Common Anti-Patterns

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Reviewing only human accounts | Misses bots, keys, service principals | Multi-source NHI inventory |
| Assigning "IT Admin" as owner for all NHIs | Nobody holds business accountability | Specific service owner + backup |
| Review asks only if account is ACTIVE | Misses privilege/trust/secret risk | Analyze rights, credentials, and dependencies |
| Deleting immediately on zero observed usage | Disrupts DR, batches, or cyclical integrations | Check coverage and cutover plans |
| Keeping on zero usage because "probably needed" | Unbounded account accumulation | Owner attestation and review deadlines |
| Keeping non-expiring secrets in source code | Credential leaks and hard revocation | Vault/federation/short-lived |
| Rotating keys while keeping `OrgAdmin` | Overprivilege persists | Review permissions independently |
| Federation with wildcard subject | Any workload can assume role | Bind issuer/audience/subject |
| Removing IdP role and closing request | Local ACLs/API keys keep working | Target readback and effective checks |
| Deleting service immediately on owner Leaver | Production outage | Transfer owner and address secrets |
| Never decommissioning out of outage fear | Orphan accounts/credentials pile up | Dependency-aware revocation |
| Developer self-approving production admin | SoD conflict | Independent approvals and PAM/JIT |
| Using only screenshots as evidence | Untrustworthy technical state | Structured audits + source/version + readback |
| Logging API keys in review logs | Creates credential leakage | Metadata references, redaction |

**Review quality is not measured by checkbox counts.** Good outcomes cut excess permissions, risky credentials, and orphan accounts while keeping valid services running.

## 45. KPIs for a Non-human Account Review Program

| KPI | Goal | Interpretation Note |
| --- | --- | --- |
| **NHI inventory coverage** | Share of targets/principals discovered | Must declare uncovered targets |
| **Owner-attested NHI ratio** | Share with current owner attestation | Not merely an unmonitored email alias |
| **High-risk entitlement review completion** | Sensitive rights reviewed on time | Separate approved from remediation verified |
| **Orphaned identity count** | Detect/reduce ownerless accounts | Categorize shared/legacy |
| **Unbounded trust count** | Overbroad federation/assume-role rules | Evaluate both direct and indirect trusts |
| **Long-lived static credential ratio** | Shift toward short-lived/federated | Never delete abruptly without alternatives |
| **Credential rotation success** | New secret works and old secret invalidated | Do not count issuance alone |
| **Overprivileged NHI ratio** | Rights exceeding expected access | Depends on expected-model completeness |
| **Time to verified revocation** | Latency from decision to effective Deny | May vary by target/risk tier |
| **Residual access after Leaver/retirement** | Rights remaining after justification ended | Prioritize by severity |
| **Review overdue rate** | Items lacking timely decisions | Never treat timeout as Keep |
| **Unverified-remediation ratio** | Targets lacking readback evidence | UNKNOWN never counts as PASS |
| **Regrant-after-revoke count** | Stale events/workers re-granting access | Check source versions and idempotency |

### Illustrative Formulas

~~~text
Verified remediation completion rate
  = Remediations passing target readback + effective checks
    / Total remediations requiring verification in measurement scope

Ownerless high-risk NHI ratio
  = HIGH/PRIVILEGED NHIs lacking a valid accountable owner
    / Total inventoried HIGH/PRIVILEGED NHIs with sufficient data to classify
~~~

**Never lump UNKNOWN into "safe"** to inflate metrics. Snapshot times, data sources, "sufficient to classify" criteria, and exclusions must be explicit.

## 46. Non-human Account Review Test Suite

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Principal has valid owner, purpose, and scoped roles | KEEP recorded with rationale and review cadence |
| T02 | Service account lacks an owner | NEEDS_OWNER/ESCALATE; never auto-KEEP |
| T03 | Owner is Leaver while production service runs | Transfer owner + assess credentials; never auto-delete service |
| T04 | Static key sits outside vault | Credential sprawl/rotation finding |
| T05 | ReadOnly service can read admin secrets | Indirect privilege escalation detected |
| T06 | Cloud role carries out-of-scope wildcards | REDUCE/owner approval per policy |
| T07 | Role narrowed yet old API key remains admin | Not VERIFIED_CLOSED |
| T08 | Credential rotated yet old key stays active | Rotation not marked complete |
| T09 | Credential near expiry on quarterly DR workload | Plan renewal; do not delete for 90-day inactivity |
| T10 | OAuth client credentials scoped to all tenants | Cross-tenant overprivilege detected |
| T11 | OIDC trust permits any repository/branch | Overbroad federation subject detected |
| T12 | Prod CI/CD role used from dev pipeline | Denied by trust/environment mismatch |
| T13 | Kubernetes SA holds unnecessary `cluster-admin` | Flag risk; reduce to task |
| T14 | SaaS API returns only partial grants | UNKNOWN coverage; never claim full review |
| T15 | One principal shared by three apps | Review every dependency before split/revoke |
| T16 | Reviewer lacks authority over target tenant | Decision rejected |
| T17 | Reviewer is the actor barred from self-approval | SoD guard blocks |
| T18 | Reviewer times out | Reminder/escalation; never auto-approve |
| T19 | Service decommissioned, retry event re-issues key | Current-state guard prevents regrant |
| T20 | Target times out during revocation | Read back before retrying |
| T21 | Principal retired yet active JWT session ALLOWs | Do not close; address token/session |
| T22 | Person Leaver in `org-a`, still employed in `org-b` | Revoke strictly `org-a` relationship and tenant |
| T23 | Accounts share identical names in two SaaS apps | Do not mis-merge identities |
| T24 | Mover changes service owner without updating vault ACL | Former owner's residual access detected |
| T25 | Workload federation migrated, static key still used | Incomplete migration flagged |
| T26 | Logs show zero uses while endpoint telemetry missing | UNKNOWN; do not conclude unused |
| T27 | Emergency NHI holds standing admin past limit | Review/contain/revoke per policy |
| T28 | Revoking shared principal breaks another job | Dependency/cutover check required before closure |
| T29 | Role catalog changes permission mappings mid-campaign | Revalidate snapshot/approvals |
| T30 | Access readback impossible | Mark UNVERIFIED and track owner/SLA |

**Policy unit tests must pair with integration tests** across IAM, vaults, clouds, CI/CD, Kubernetes, SaaS, and resource servers. Destructive revoke/rotate tests must target authorized test fixtures or follow approved rollout plans, never breaking production accidentally.

## 47. Practical Scenario: Reviewing an Invoice-Sync Bot

**Context:** Enterprise service **`billing-sync`** runs nightly in production to sync invoices from ERP to the **`org-a`** reporting API. Three years ago, the project team created a service principal and a static API key. The original owner transferred away; the system keeps running smoothly.

### 47.1. Inventory and Findings

The review campaign collects:

| Component | Observed State |
| --- | --- |
| Service catalog | `billing-sync` ACTIVE, owner lists a disbanded team |
| Deployment | Nightly job runs with real output |
| Cloud role | `BillingReader` + `OrgIAMAdmin` |
| SaaS API key | Static, missing `expiresAt`, stored in vault |
| CI/CD pipeline | Holds deploy role with insufficiently restricted trusted branches |
| API telemetry | Nightly READ billing; zero IAM admin calls in 90 days |
| Resource owner | Finance Data Owner can confirm business purpose |
| IdP | Service principal creator underwent Mover/Leaver from old role |

**You cannot conclude the service is unneeded**: telemetry proves active work. However, **`OrgIAMAdmin`, static key, broad branch trust, and invalid owner** are critical findings.

### 47.2. Reviewers and Decisions

Finance Data Owner confirms the service needs **READ billing `org-a`** and writing approved processing status, not IAM administration. Platform owner confirms deployment and dependencies. Security approves the plan:

1. **TRANSFER_OWNER** to `finance-platform`, with SRE backup owner.
2. **REDUCE** cloud role from `OrgIAMAdmin` to minimal app scope.
3. **MIGRATE** static API key to federation/short-lived credentials if supported; otherwise plan rotation and a time-bound exception.
4. **RESTRICT TRUST** to the pipeline's real repository/branch/environment.
5. **REVIEW vault ACLs** and strip departed employees' access.
6. **TEST** the real job via canary/cutover with a rollback plan.

### 47.3. Controlled Execution

Engineering adds the replacement principal/credential, tests on authorized data, updates deployment, narrows roles, and disables the old key post-verification. For strict SLAs, use a **time-bounded rollback window** with log monitoring; never leave two privileged principals active long-term.

### 47.4. Verification

~~~text
New workload READ billing org-a -> ALLOW
New workload WRITE approved status -> ALLOW if business needs it
New workload MANAGE_ACCESS org-a -> DENY
New workload READ billing org-b -> DENY
Old static API key call -> DENY after cutover
Old owner IAM/vault permission -> DENY
Unapproved CI/CD source assume prod role -> DENY
~~~

If the old key's **revocation status cannot be verified** at the SaaS, keep the item **`REMEDIATION_UNVERIFIED`** with an owner and deadline—never mark `VERIFIED_CLOSED` just because the new pipeline works.

### 47.5. Complication

Suppose the job fails after narrowing roles because the legacy app calls **`LIST_ALL_TENANTS`** even though it processes only `org-a`. Do not blindly restore `OrgIAMAdmin`. Fix the app/target policy or design an equivalent narrow permission approved by the owner. If a temporary exception is needed for continuity, require a **risk owner, compensating controls, and `expiresAt`**.

## 48. Self-Check Questions

**Q1: If a non-human account has no interactive login, does it need recertification?**

**Answer:** Yes. It still holds permissions, credentials, trusts, and data access; it can even be higher risk due to automated, long-lived execution.

**Q2: If the owner becomes a Leaver, should a production service principal be deleted immediately?**

**Answer:** Not by default. Handle human permissions, transfer ownership, review secrets, and check real need; decommission only if unjustified or when risk containment demands it.

**Q3: Once an API key rotates, does `OrgIAMAdmin` vanish automatically?**

**Answer:** No. Credential rotation and entitlement reduction are separate operations.

**Q4: Zero account usage logs for 90 days—is that enough proof the account is excess?**

**Answer:** No. Inspect log coverage, batch/DR cycles, business purpose, owners, and dependencies.

**Q5: Does workload federation mean the service no longer needs credential/secret reviews?**

**Answer:** No. Review issuer, subject/audience trusts, roles, token TTLs, pipeline edit rights, and lingering legacy keys.

**Q6: Does SCIM User `active=false` invalidate all bot tokens?**

**Answer:** No. SaaS/local API keys, refresh grants, access tokens, and cloud principals follow distinct mechanisms requiring target-side verification.

**Q7: Why test the resource server itself after REVOKE?**

**Answer:** To confirm authorization truly denies and no role, token, cache, direct ACL, or impersonation path keeps allowing access.

**Q8: A service principal holds ReadOnly yet can read admin secrets; does that follow least privilege?**

**Answer:** Likely not. Secret-read access can create an escalation path; evaluate **effective capabilities** rather than trusting role names.

## 49. Non-human Account Review Checklist

| Question | Evidence or Control |
| --- | --- |
| Are principal and issuer/tenant accurately identified? | Stable ID, account type, namespace |
| Are `serviceId`, business purpose, and owner recorded? | Service catalog, owner + backup |
| Does the current owner still hold authority? | Team registry, HRIS/sponsor, and authorization |
| Are account/credential/workload distinguished? | Clear principal–service–secret mapping |
| Were all targets inventoried? | Cloud, IdP, vault, PKI, SaaS, DB, CI/CD, Kubernetes |
| Do snapshots and coverage have timestamps? | Source version, `extractedAt`, confidence |
| Are expected/assigned/effective/used rights captured? | Entitlement model, target readback, telemetry |
| Were indirect grant paths checked? | Trusts, role chaining, secret reads, impersonation |
| Do roles follow least privilege? | Tenant/resource/action/environment scope |
| Are hard denies or SoD conflicts evaluated? | Risk review, independent approver |
| Are credentials protected and bounded by expiry? | Vault, key/cert metadata, rotation, revocation |
| Could copies of secrets exist outside the vault? | Discovery and controlled investigation |
| Were managed/federated identities considered? | Issuer/subject/audience bindings and credential plans |
| Do OAuth client scopes match the API? | Audience, scope, client policy, object authorization |
| Do workload trusts bind repo/namespace? | Federation/assume-role rules |
| Were local ACLs/API keys outside the IdP checked? | SaaS/target-specific readback |
| Does `lastUsed` have sufficient coverage? | Observation window, log sources, UNKNOWN handling |
| Are both periodic and event-driven reviews active? | Risk cadence, owner Mover/Leaver, decommission |
| Are KEEP/REDUCE/ROTATE/REVOKE kept distinct? | Decision and remediation semantics |
| Is there an impact plan for critical accounts? | Dependencies, canary, rollback/cutover |
| Did a new owner formally accept responsibility? | Transfer acceptance, secret/vault access reviewed |
| Do exceptions expire? | Risk owner, controls, `expiresAt`, follow-up |
| Are reviewer timeouts governed? | Reminders/escalation; never auto-KEEP |
| Are stale events blocked from re-granting rights? | State/version, idempotency, lifecycle guards |
| Were target readbacks and negative tests run? | Roles/trusts/credentials revoked; API Denies |
| Were residual tokens/sessions checked? | Issuer/resource-server strategy, TTL, revocation |
| Are audits and log-read rights protected? | Correlation, owner, decision, verification evidence |
| Are UNKNOWN/UNVERIFIED states preserved? | Missing evidence never counted as PASS |
| Do KPIs reflect excess-privilege reduction? | Overprivilege, orphaned, static keys, revoke latency |

## 50. Summary

**Reviewing non-human accounts** is the process of re-attesting the **purpose, owner, permissions, trust relationships, credentials, and lifecycle state** of accounts/identities used by services, automation, bots, workloads, CI/CD, and machine-to-machine integrations. Unlike human accounts, NHIs may continue serving the business after their creator or former owner undergoes **Mover/Leaver**, yet every right and secret tied to that person must still be reviewed and remediated.

Under the **Joiner–Mover–Leaver** model, **HRIS/sponsors** verify owners and their work relationships; **service catalogs/CMDBs** identify workloads and accountable parties; **IAM/IGA** manages approvals, roles, reviews, and expected access; **IdP/SSO/OIDC/OAuth** handle identification, tokens, and federation per contract; **vaults/PKI/cloud IAM** manage credentials and trusts; **SCIM** supports Users/Groups where implemented; and **RBAC/ABAC/PBAC plus resource servers/PEPs** enforce permissions at actual resources.

An effective program requires **multi-source inventories, accountable owners, least-privilege permissions and credentials, risk-based reviews, adequate multi-source observability, independent decisions, controlled privilege reduction/rotation/decommissioning, and readback/negative tests proving access is truly blocked**. **Never end a review at a Keep checkbox or Revoke button**, nor treat short-lived credentials or federation as exemptions from control. The ultimate goal is keeping legitimate workloads running while reducing **orphaned accounts, excess privileges, residual secrets, and unjustified access paths**.
