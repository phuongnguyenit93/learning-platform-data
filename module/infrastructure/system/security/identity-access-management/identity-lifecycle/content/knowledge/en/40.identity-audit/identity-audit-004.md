# Account Inventory Evidence in Identity Audits and IAM Lifecycle Management

**Account inventory evidence** is the dataset, collection trail, and reconciliation results used to **prove that an organization knows which accounts exist, which person or workload they belong to, what access they hold, how they were granted, what state they are in, and whether lifecycle processes operate properly**. This is not merely an account list exported from a system; evidence must be sufficiently **complete, accurate, up to date, traceable, and independently verifiable**.

For example, HRIS records that employee Lan terminated on day T0, IdP reports account `lan@example.test` is disabled, and IAM outputs a "Leaver completed" report. However, the ERP still holds a local account and `invoice.approve` works via an old session. **An IdP report alone cannot prove all related accounts and permissions were revoked.** Reliable account inventory evidence must combine ERP inventory, HR/IAM identities, account correlation, provisioning records, and target authorization results.

Within the **Identity and Access Management (IAM)** module following the **Joiner–Mover–Leaver (JML)** model, this topic belongs to **Identity audit**. It connects **IdP, SSO, SCIM, directories, RBAC/ABAC, service/machine identities, access reviews, account reconciliation, and audit logs** to detect ownerless accounts, unneeded access, and residual access. **Inventory evidence is the foundation for audits to evaluate controls; inventory itself does not replace mechanisms for granting or revoking access.**

## 1. Distinguishing Account Inventory and Inventory Evidence

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Account inventory** | Which accounts exist across in-scope systems? | User/account lists from ERP and IdP |
| **Identity inventory** | Which human or non-human subjects exist? | Human identities, partner identities, workload identities |
| **Entitlement inventory** | Which permissions does an account or principal hold? | Roles, groups, ACLs, OAuth scopes, cloud policies |
| **Account correlation** | Which identity/workload does a target account belong to? | ERP account linked to employee ID |
| **Inventory evidence** | How can we prove inventory data is complete and trustworthy? | Timestamped export, source, hash, reconciliation |
| **Reconciliation evidence** | How does desired state differ from observed state, and is it resolved? | Excess accounts, excess access, remediation results |
| **Access review evidence** | Who confirmed an account/access is still needed and on what basis? | Keep/Revoke decision, reviewer, date |
| **Enforcement evidence** | Did the resource actually allow/deny? | Authorization logs, negative API tests |

**An account list** is only one part of the evidence. Audits need to know **system scope, extraction method, capture time, integrity, linkage quality, and data limitations**.

## 2. Control Objectives for Account Inventory Evidence

A solid evidence set should support at least six objectives:

1. **Completeness:** all in-scope systems and account types are included, including local, privileged, and non-human accounts.
2. **Accuracy:** identities, account IDs, statuses, permissions, and owners accurately reflect source/target system data.
3. **Timeliness:** data is fresh enough relative to audit time and lifecycle SLAs.
4. **Traceability:** includes source, timestamp, collection method, executing person/tool, and cross-event links.
5. **Integrity:** data is not silently altered post-extraction; storage and change controls exist.
6. **Remediability:** discrepancies have owners, statuses, remediation deadlines, and readback evidence.

A table with 10,000 accounts that omits **how many applications failed to extract** may be worth less than a smaller table covering a defined scope with provenance and clearly documented gaps.

## 3. Which Account Types Should Be Inventoried?

Not just interactive employee accounts:

| Account Group | Common Sources | Risk If Missed |
| --- | --- | --- |
| **Human employee** | HRIS, IdP, AD, SaaS, ERP | Leaver retains application access |
| **Contractor/temporary** | HR/contractor register, IdP | Access outlasts contract end date |
| **Partner/B2B** | Partner register, federation, apps | Partner account lacks active sponsor |
| **Privileged/admin** | PAM, cloud IAM, directory, local OS | Residual privileges or unowned admin |
| **Service account** | AD, databases, SaaS, cloud IAM | Keys/roles live long after job stops |
| **Machine/workload** | CI/CD, Kubernetes, cloud, PKI | Unmanaged federation trust/secrets |
| **API/OAuth client** | Authorization server, API gateway | Tokens can continue being issued |
| **Shared/legacy** | Databases, legacy systems | Hard accountability, shared credentials |
| **Break-glass** | Tenant recovery, local admin, vault | Must maintain for recovery yet protect tightly |
| **Orphan/unmatched** | Any target application | Lacks identity/owner for certification |

**Infrequently used accounts are not automatically unneeded.** Break-glass accounts, quarterly tasks, and recovery jobs may rarely run; evidence must combine owner, purpose, and operational schedule rather than relying solely on `lastLogin`.

## 4. Data Sources to Reconcile

Inventory evidence is typically built from multiple systems:

| Source | Relevant Data | Limitations to State |
| --- | --- | --- |
| **HRIS** | Employee ID, status, JML dates, manager | Does not contain all technical accounts |
| **IdP / Directory** | Users, groups, disable state, sign-ins | Does not contain all SaaS-local accounts |
| **SCIM/connector** | Provision/update/deprovision events | Connector success does not guarantee runtime access |
| **SaaS/ERP apps** | Accounts, roles, statuses, local grants | May hold access outside IAM |
| **Cloud IAM/PAM** | Principals, privileged roles, eligibility | Non-interactive accounts need separate owners |
| **Database/OS** | Technical users, local admins, grants | Often not synced with HR |
| **OAuth authorization server** | Clients, credentials, grants | Does not automatically prove resource server deny |
| **PKI/secrets manager** | Certificate/key metadata, custody | Must not export raw secrets |
| **Workload/CMDB register** | Services, owners, environments, dependencies | May be outdated if not reconciled against runtime |
| **Resource server/audit** | Permit/Deny and actual activity | Missing logs do not mean no accounts exist |

**Do not treat the IdP as the sole complete source if applications allow local logins or directly assigned roles.** Similarly, SCIM data covers only objects/attributes actually supported by the target and connector.

## 5. A Sample Evidence Record

An account inventory record may include:

| Field | Illustrative Example | Audit Significance |
| --- | --- | --- |
| `inventoryRecordId` | `inv-erp-0021` | Internal normalized key |
| `sourceSystemId` | `erp-prod-a` | Observed source |
| `sourceAccountId` | `erp-user-993` | Account ID at target |
| `identityId` | `human-128` | Correlated identity |
| `accountType` | `employee` | Account category |
| `ownerId` | `EMP-447` | Accountable person/group |
| `status` | `disabled` | Status reported by source |
| `entitlementRefs` | `invoice.read` | Observed permission |
| `tenantId` | `tenant-a` | System boundary |
| `environment` | `production` | Operational scope |
| `observedAt` | `2026-11-23T02:00:00Z` | Collection timestamp |
| `extractionRunId` | `extract-20261123-01` | Link to export run |
| `correlationStatus` | `matched` | Linkage quality |
| `lifecycleStatus` | `leaver` | Relationship status from HR |
| `reviewStatus` | `pending-remediation` | Control status |
| `evidenceReference` | `evidence://run/...` | Audit storage location |

This is an **illustrative schema**, not a standard SCIM template or requirement of a specific audit standard. Distinguish `status` observed from the target system from `lifecycleStatus` from the HR source.

**Do not use email or display name as a unique key**: accounts can be renamed or reused. Stable keys and source systems are prerequisites to proving correlation.

## 6. Evidence of the Extraction Process

Beyond list contents, every export needs **provenance** metadata:

- **Scope:** app/tenant/region/environment, account types, filters, and excluded accounts.
- **Method:** API, SCIM, database export, connector, or administrative report.
- **Run ID and times:** start/end, timezone, observed snapshot.
- **Source version:** API/schema version, cursor/pagination, and applied policy.
- **Executor:** tool's service identity or authorized operator.
- **Completeness check:** total records, page count, errors, timeouts, retries, pagination limits.
- **Integrity:** artifact checksum/hash, edit permissions, and storage location.
- **Data freshness:** last sync time, source timestamp, and lag.
- **Exceptions:** inaccessible sources, uncollected account types, resolution deadlines.
- **Reconciliation link:** run ID linking source data and comparison results.

**HTTP 200 on the first page does not prove a complete export** if the API is paginated. When a source supports cursors, traverse all pages properly and verify record counts, errors, and API limits.

## 7. Collection and Certification Flow for Evidence

```mermaid
flowchart TD
    A[Define audit scope and control objectives] --> B[Inventory sources and account types]
    B --> C[Read target data with provenance]
    C --> D[Verify counts, pagination, errors, and freshness]
    D --> E[Normalize IDs, types, statuses, and entitlements]
    E --> F[Correlate with HR, workload, partner registries]
    F --> G[Compare desired vs. observed]
    G --> H{Discrepancies or missing evidence?}
    H -->|Yes| I[Exception / owner / risk / SLA]
    H -->|No| J[Attestation and control tests]
    I --> K[Remediation and readback]
    K --> J
    J --> L[Protected evidence repository]
    L --> M[Audit report and next-period review]
```

**Collection, normalization, reconciliation, and audit conclusion are distinct steps.** Do not record "Account Inventory Verified" solely because a CSV was generated without handling orphan accounts, missing source extractions, or stale timestamps.

## 8. Completeness: Proving No Accounts Were Missed

Audits must know the **in-scope set of authoritative sources**. One approach:

1. Obtain the application catalog from CMDB, SaaS register, cloud accounts, directories, and workload inventories.
2. Reconcile sources against the approved scope.
3. Enumerate all account types: employee, partner, admin, local, service, device, API client.
4. Collect directly from target systems, not just provisioning logs.
5. Check pagination, rate limiting, default filters, and hidden/archived accounts.
6. Reconcile total account counts against independent native dashboards/reports when feasible.
7. Flag unavailable sources and exclusion reasons with owners.
8. Inspect accounts capable of **local login** outside SSO.
9. Inspect privileged identities and recovery accounts separately.
10. Record coverage at **snapshot time**, without redefining scope after seeing results.

An example coverage gap: querying only `active=true` may miss disabled accounts that still need checking for active roles, tokens, or local credentials. **Audit inventories typically require both active and disabled/suspended/retired records**, per capability and retention policies.

## 9. Accuracy: Correlation and Effective Permissions

For accurate evidence, confirm:

- Account ID belongs to the right issuer, tenant, and environment.
- Identity ID corresponds to the right person or workload.
- Employee/contractor/partner relationship remains valid.
- Secondary/privileged accounts are linked to the accountable subject.
- Groups, roles, and ACLs reflect exact permissions at the target.
- Nested groups, role hierarchies, and inherited policies are evaluated.
- Service principals have owners, purposes, and credential references.
- Two accounts are not mis-linked merely due to similar names or emails.
- Effective JML events are not overwritten by stale snapshots.
- Uncorrelatable accounts are placed on an exception list, not silently dropped from reports.

**Effective permission is not always a static role list.** With ABAC/PBAC, consider resource, tenant, environment, and request-time attributes; inventories may store policy references and representative test results rather than assuming all runtime conditions are always right.

## 10. Snapshots, Timing, and Eventual Consistency

Data across systems may not be captured at the exact same moment:

```text
T0 HR records Mover
T1 IdP updates group
T2 Connector processes app
T3 ERP role changes
T4 Audit extracts account list
T5 Reviewer views report
```

If IdP is exported at T1 and ERP at T2, a discrepancy might be **in-flight propagation**, not necessarily a permanent failure. Yet for sensitive entitlements, check **SLA** rather than ignoring lingering access.

An evidence package must record:
- Snapshot time per system, not just "report date".
- Expected and actual sync lag.
- JML effective timestamp.
- Re-read timestamp after the propagation window.
- Whether data changed mid-export.
- Rules handling late or out-of-order events.

**Audit snapshots must maintain evidentiary immutability**, while remediation should reference current state before writing changes. Avoid using decisions from old snapshots to re-grant roles already removed by Mover/Leaver.

## 11. Desired State and Observed State

**Desired state** is the accounts/permissions permitted to exist per HRIS, contracts, workload registry, approvals, and policies; **observed state** is the accounts/permissions seen in target systems.

```text
desired_accounts = approved_active_identities + approved_workloads
observed_accounts = target_system_inventory

unexpected_accounts = observed_accounts - desired_accounts
missing_accounts = desired_accounts - observed_accounts

desired_access = approved_entitlements(current_context)
observed_access = effective_target_permissions(current_context)

excess_access = observed_access - desired_access
```

This is a **logical model**, not a complete algorithm for every system since exceptions, temporary accounts, ABAC, inherited permissions, and transitional states exist.

| Discrepancy | Example | Handling Evidence |
| --- | --- | --- |
| **Unexpected account** | ERP user without linked HR/partner/workload | Owner investigation and decision |
| **Missing account** | Approved Joiner not yet provisioned | Connector retry and readback |
| **Excess entitlement** | Mover still holds Finance role | Revoke and negative authorization test |
| **Stale account** | Leaver account still active | Disable/deprovision evidence |
| **Orphan service identity** | Ownerless service principal | Ownership transfer/retire |
| **Direct grant drift** | Role granted directly outside IAM | Resource owner review and cleanup |
| **Credential residue** | Old key still active post service retirement | Revoke at issuer and deny test |
| **Re-provision drift** | IaC automatically re-grants removed access | Fix desired config and follow up |

**Connector reporting success is not evidence that runtime access expired.** For high risk, verify authorization at the resource.

## 12. Account Inventory Evidence in Joiner

**Joiner** evidence must prove:

1. Identity from HR or relationship source was verified and has a stable ID.
2. Account was created in the right system and tenant.
3. Account is not usable prior to effective date per policy.
4. Birthright roles correspond strictly to initial duties.
5. Sensitive entitlements were approved with proper authority.
6. Credentials/MFA were initialized via a protected workflow.
7. SCIM/connector or provisioning API reflects exact target state.
8. Inventory records owner and account correlation.
9. Actual permission test results match, including Deny outside scope.
10. No unnecessary duplicate accounts were created.

**`PROVISION_SUCCESS`** evidence must be supplemented by **application account and entitlement readback** if the control objective is "accurately provisioned access", not merely "provisioning request sent".

## 13. Account Inventory Evidence in Mover

Mover is a common source of residual access because systems **only grant new permissions without deleting old ones**.

Example:

| Before Mover | Desired After Mover | Evidence to Check |
| --- | --- | --- |
| Finance approver | Analytics reader | ERP Finance role removed |
| Project A developer | Project B developer | Project A ACL/repo gone |
| Production operator | Security auditor | SoD and production access |
| Temporary on-call | No longer on-call | JIT role eligibility and sessions |
| Tenant A support | Tenant B support | No remaining tenant A access |

The evidence set should include **HR Mover event, new desired entitlements, old/new role mapping, provisioning operation, observed target account, readback, and negative tests**. A Keep decision from an earlier campaign must not auto-regrant access removed due to a lifecycle change.

## 14. Account Inventory Evidence in Leaver

For **Leaver**, audits typically focus on **timeliness and completeness of deprovisioning**.

| Control Layer | Expected Evidence |
| --- | --- |
| HR/contract event | Person/partner ended relationship and effective time |
| Identity correlation | All accounts linked to the same subject |
| IdP disable | Central account cannot issue new logins |
| SaaS/application account | Target account disabled or revoked appropriately |
| Group/role/ACL | Direct and inherited permissions handled |
| Session/token | Use of old sessions and tokens evaluated |
| Privileged accounts | Secondary/PAM eligibility revoked |
| Partner integrations | Keys/OAuth clients lacking basis blocked |
| Account reconciliation | No unexpected active accounts remaining |
| API authorization | Negative test Denies within defined SLA |
| Audit trail | Who executed, when, result, and exceptions |

**SCIM `active=false` does not mean all local roles, refresh tokens, or access tokens are invalidated immediately.** Evidence must match the control objective: proving **command sent**, **account updated**, or **actual access blocked** are three distinct levels.

## 15. Non-Human Account and Machine Identity Evidence

Non-human accounts do not necessarily have HR employee IDs. A service account should link to a **workload/service ID and accountable owner**:

| Evidence Field | Question to Answer |
| --- | --- |
| `serviceIdentityId` | Does it have a stable management key? |
| `workloadId` | Which job/service uses the identity? |
| `technicalOwnerGroup` | Which team maintains credentials and deployments? |
| `businessOwner` | Who confirms purpose and risk? |
| `environment/tenant` | Where does the identity operate? |
| `credentialRefs` | In which vault/issuer are keys/certs stored? |
| `roleBindings` | What direct/inherited permissions does it have? |
| `lastObservedUse` | Are usage signals reliable? |
| `rotation/revokeState` | Are credentials still valid or handled? |
| `dependencyMap` | Would stopping the identity impact other services? |

**Human owner becoming a Leaver does not mean the workload must be deleted.** Appropriate evidence is **revoking personal permissions to vault, CI/CD, or cloud IAM; transferring ownership; reviewing credentials; protecting workload continuity**. If the job is retired, require a decommission decision and effective permission readback.

## 16. Partner, Shared, and Break-Glass Accounts

### Partner Identity

A B2B account needs an **internal sponsor, partner ID, contract reference, tenant, and expiry**. Evidence must enable checking whether partner users/apps remain permitted to access resources after contract changes.

### Shared/Legacy Account

A shared username needs a consumer list, accountable owner, and supplemental attribution mechanisms. **Do not record "owner = shared" and conclude accountability exists.** If it cannot be split immediately, record an exception, compensating controls, approver, and roadmap.

### Break-Glass Account

Emergency accounts may be rarely used yet must be retained for recovery objectives. Audits should require **custodian, storage reference, drill records, usage alerts, post-activation reviews, and recovery readiness**, rather than marking "unused, delete" simply due to no recent logins.

## 17. Access Review, SoD, and Privileged Entitlement Evidence

An accurate inventory must also link to governance decisions:

- **Access request/approval**: who requested and who approved access.
- **Role mapping**: which groups/roles produce effective permissions.
- **SoD policy**: are there conflicting create/approve or admin/audit combinations?
- **Access review/recertification**: who Keep/Revoked, rationale, and deadlines.
- **Exception**: who accepted the risk, scope, expiration date.
- **Remediation**: revoke commands, readback, sessions/tokens, and completion time.
- **Privileged access/PAM**: eligibility, activation, and duration held.
- **Emergency access**: incident ID, custodian, and restoration to safe state.

**Evidence that a permission was initially approved does not prove it remains valid after a Mover.** Reconcile against current context and active effective permissions.

## 18. Sample-Based Audit Testing and Sample Limitations

Audits may sample based on risk, but must understand **objectives and populations**:

1. Define **population**: all in-scope accounts/entitlements at a specific timestamp.
2. Prove population completeness before sampling.
3. Stratify privileged, human, partner, service, and sensitive apps if needed.
4. Select samples per defined method, recording seed or selection criteria as appropriate.
5. For each sample, trace from target account back to identity/owner, approval, and JML status.
6. Reconcile entitlements against current policy.
7. Inspect creation/change/deletion events and timestamps.
8. Collect readback or negative test evidence for revocation cases.
9. Record exceptions and impact on audit conclusions.
10. Do not extrapolate "no system-wide errors" solely from a small sample.

**If the population is incomplete, audit samples can miss entire high-risk account groups** such as local admins or OAuth clients outside the directory. Therefore, population completeness precedes sampling.

## 19. Audit Results and Finding Classification

A finding should distinguish:

| Result | Meaning | Example |
| --- | --- | --- |
| **Pass** | Sufficient evidence and control satisfied | Leaver account disabled within SLA and verified |
| **Control gap** | Control design lacks coverage | No service account inventory |
| **Operating failure** | Control designed yet execution failed | Connector skipped an account |
| **Evidence deficiency** | Insufficient evidence to conclude | Export lacked timestamp or pagination |
| **Data quality issue** | Wrong correlation/metadata | Owner ID points to departed employee |
| **Exception approved** | Discrepancy temporarily accepted per policy | Handover access with expiry |
| **Remediation pending** | Decided to fix yet unverified | Role removed in IdP, ERP not read back |
| **Out of scope** | Subject excluded with valid basis | Lab environment approved for exclusion |

**Missing evidence does not prove unauthorized access occurred**, yet also **provides no basis to assert the control passed**. Document evaluation limits clearly.

## 20. Auditable Evidence Package Format

A logical dossier can be structured as follows, without necessarily creating separate files during the lesson:

```text
Audit Campaign
  - Scope and control objectives
  - Source systems and extraction manifest
  - Raw target account snapshots (protected)
  - Normalized inventory and stable IDs
  - Identity/workload/partner correlation results
  - Entitlement/effective-access mappings
  - Joiner/Mover/Leaver event evidence
  - Access approvals and exceptions
  - Reconciliation differences and owner decisions
  - Remediation operations and target readbacks
  - Authorization/negative test results
  - Final attestation and open findings
```

Example manifest:

```json
{
  "campaignId": "iam-audit-2026-q4",
  "extractionRunId": "extract-erp-20261123-01",
  "sourceSystem": "erp-prod-a",
  "snapshotAt": "2026-11-23T02:00:00Z",
  "accountTypesIncluded": ["human", "partner", "service", "local-admin"],
  "recordCount": 1420,
  "paginationComplete": true,
  "schemaVersion": "1",
  "artifactDigestReference": "sha256:<digest-placeholder>",
  "collectionStatus": "COMPLETE",
  "knownExclusions": []
}
```

This is **illustrative data**, not real metrics. The digest field helps detect artifact tampering, yet **checksums alone do not prove source data is complete or accurate**; scope, retrieval permissions, and collection processes must still be checked.

## 21. Data Protection and Evidence Integrity

Account inventory evidence often contains HR info, app structures, and admin rights. Therefore apply:

- **Data minimization:** extract only information needed for the control objective.
- **Pseudonymization** or reference IDs when real names/emails are unnecessary.
- **Access controls:** report viewers do not automatically view all HR details.
- **Encryption:** protect artifacts at rest and in transit.
- **Integrity controls:** hashes, signed manifests, or object lock/append-only as appropriate.
- **Separation of Duties:** audited parties cannot alter evidence data untraceably.
- **Retention:** per obligations, purpose, and policy; do not retain indefinitely.
- **Legal hold:** prevent deleting evidence needed for ongoing investigations or holds.
- **Audit access:** log who views, exports, edits configs, or deletes evidence.
- **Secret handling:** never store plaintext passwords, API keys, cookies, bearer tokens, or private keys.

Do not share raw account inventories broadly via email or public wikis; for summary reports, minimize sensitive details and link to a controlled evidence repository.

## 22. Integrity, Immutability, and Reproducibility

A trustworthy evidence set requires:

1. **Raw snapshots** stored per policy and never overwritten after capture.
2. **Manifests** recording source, API/filters, times, record counts, and completion status.
3. **Normalized datasets** with mapping versions and correlation rules.
4. **Transform lineage** showing which field came from where.
5. **Evidence digests/references** to detect modifications.
6. **Reviewer sign-off** bound to the exact snapshot, rather than signing an untraceably mutable file.
7. **Amendment process** when errors are discovered after locking evidence.
8. **Readback** and target verification for critical conclusions.

**Immutable does not mean accurate**: if extraction missed an API page, the immutable artifact remains incomplete. Conversely, live dashboard data is not immutable evidence unless snapshots and collection methods are preserved.

## 23. Technical Testing and Export Quality Controls

| Scenario | Expected Result |
| --- | --- |
| Multi-page API account list | Collector handles all cursors/pages |
| Endpoint returns 429/rate limit | Controlled retry, marked incomplete if failed |
| Account renamed | Correlate via source ID, preserve linkage |
| Employee ID not found | Placed in unmatched, not dropped from population |
| Service account owner Leaver | Flagged for owner transfer and credential review |
| Local admin absent from IdP | Still inventoried at target system |
| Role inherited via group | Inventory records effective permissions or source mapping |
| Snapshot taken mid-Mover | Record timestamps and distinguish transitional state |
| SCIM deprovision succeeds, local role remains | Reconciliation detects it |
| Token still Permits after Leaver | Negative authorization test fails, reports excess access |
| API collector lacks sufficient permissions | Report missing coverage, do not return PASS |
| Duplicate extracted events | Deduplicate by ID without wrongly deleting accounts |
| Artifact digest changed | Integrity violation detected |
| Owner updated post-snapshot | Keep old snapshot, record amendment/new version |
| Unused break-glass account | Review readiness, do not auto-delete |
| IaC re-provisions retired account | Re-detected in next reconciliation run |

## 24. Query Detecting Still-Active Leaver Accounts

Assuming normalized tables and authorized access:

```sql
-- Illustrative SQL, dependent on database engine.
SELECT
    a.source_system_id,
    a.source_account_id,
    a.identity_id,
    a.account_status,
    l.effective_at AS leaver_at,
    a.observed_at
FROM account_inventory AS a
JOIN lifecycle_events AS l
  ON a.identity_id = l.identity_id
WHERE l.event_type = 'LEAVER'
  AND l.effective_at <= a.observed_at
  AND a.account_status = 'ACTIVE';
```

Results are **discrepancy candidates requiring inspection**, not automatic proof of active access: inspect local roles, tokens/sessions, exceptions, or rehire events; also verify snapshots and cross-system status mappings.

To find uncorrelated accounts:

```sql
SELECT
    source_system_id,
    account_type,
    COUNT(*) AS unmatched_accounts
FROM account_inventory
WHERE correlation_status = 'UNMATCHED'
GROUP BY source_system_id, account_type;
```

**Do not delete `UNMATCHED` accounts merely because no identity was found**; conduct owner/consumer investigations and impact assessments, especially for databases and production service accounts.

## 25. Inventory Evidence Governance Metrics

| Metric | What It Reflects |
| --- | --- |
| **Source coverage** | Share of in-scope systems with collected data |
| **Population completeness** | Extent to which account lists cover the proven scope |
| **Extraction success rate** | Share of export jobs completing all pages |
| **Snapshot freshness** | Lag between source data and audit timestamp |
| **Identity correlation rate** | Share of accounts linked to identities/workloads |
| **Unmatched/orphan count** | Accounts missing owners or correlation |
| **Owner coverage** | Share of non-human accounts with accountable owners |
| **Privileged coverage** | Admin accounts/entitlements inventoried |
| **Leaver residual account count** | Accounts still active after Leaver |
| **Mover excess entitlement count** | Old permissions unremoved after Mover |
| **Reconciliation discrepancy age** | Age of unresolved discrepancies |
| **Verified remediation rate** | Share of revokes with readback/deny evidence |
| **Evidence integrity failures** | Evidence altered or unverifiable |
| **Audit traceability rate** | Share of conclusions traceable to source and operations |

**An increase in detected orphan accounts** may indicate better discovery, not necessarily that the system became less secure. Evaluate alongside coverage, accuracy, and remediation speed.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Exporting only IdP users | Misses local, service, SaaS accounts | Collect from targets and multiple sources |
| Failing to verify pagination | Incomplete population unnoticed | Extraction manifest and count checks |
| Pulling only active accounts | Misses disabled accounts retaining tokens/access | Scope all relevant statuses |
| Using email as unique key | Mis-correlation after rename/reuse | Stable source/identity IDs |
| Forgetting NHA owners | No one to decide keep/revoke | Workload registry and owner attestation |
| Storing only screenshots | Hard to reproduce/filter/reconcile | Exports with provenance, versions, and digests |
| Omitting snapshot times | Cannot distinguish drift from stale data | Clear source-specific timestamps |
| Treating SCIM HTTP 200 as access gone | Misses still-active roles/tokens | Target readback and negative tests |
| Not expanding nested groups | Blind to effective privileges | Expand entitlement paths |
| Saving only normalized data | Hard to prove transformations | Keep raw snapshots/lineage under control |
| Omitting missing coverage | Skewed coverage reports | Exceptions and incomplete statuses |
| Logging plaintext secrets | Credential leakage in audit | Metadata/references and redaction |
| Treating missing logs as no access | Wrong conclusions | Verify log coverage and test |
| Deleting evidence after account deletion | Lost audit trails | Retention and legal hold |
| Not checking IaC/GitOps | Access/accounts get re-created | Desired state and reconciliation |

## 27. Audit Preparation Checklist

- [ ] Defined audit scope and in-scope systems/account types.
- [ ] Maintained inventory of target applications and identity/owner sources.
- [ ] Manifest records API/filters, timestamps, run ID, record counts, and pagination.
- [ ] Separated raw snapshots, normalized inventories, and audit conclusions.
- [ ] Used stable source account IDs and identity/workload IDs.
- [ ] Maintained list of uncorrelatable accounts and remediation owners.
- [ ] Appropriately covered privileged, local, service, partner, and break-glass accounts.
- [ ] Clarified effective entitlements or role/group/ACL grant paths.
- [ ] Joiners have provisioning and target readbacks.
- [ ] Movers have evidence of old-access removal and SoD reviews.
- [ ] Leavers have timely disable/deprovision evidence.
- [ ] Tokens/sessions/runtime authorization examined for sensitive access.
- [ ] Access review Keep/Revoke decisions have reviewer, timestamp, and reason.
- [ ] Reconciliation discrepancies have owners, SLAs, and statuses.
- [ ] Revoke decisions have execution/readback evidence.
- [ ] Snapshots and transformations are integrity-protected.
- [ ] No raw secrets or excessive PII recorded.
- [ ] Audit trail maintained for anyone accessing/modifying evidence.
- [ ] Missing coverage clearly described; never report PASS when incomplete.
- [ ] Remediation plan exists for all open findings.

## 28. Self-Check Questions

**Scenario A:** IdP has 2,000 accounts and CSV export succeeds. Is that enough to prove the account inventory is complete? **No.** Must define scope, target systems, local/non-human accounts, and export completeness.

**Scenario B:** ERP reports a local account still active for a Leaver, yet IdP shows disabled. Conclusion? **There is a discrepancy requiring investigation and target remediation**, never treat IdP status as sufficient.

**Scenario C:** An account has no matching HR employee ID. Can it be dropped from the audit population? **No.** Determine whether it is a service/partner/orphan account and record an exception.

**Scenario D:** Export pulled only the first API page yet the file is signed and hashed. Is the evidence valid? **Not yet.** Integrity does not replace completeness.

**Scenario E:** A Mover user was removed from an IdP group, yet ERP still holds a direct role. What evidence is needed? **Target entitlement readback and authorization deny**, beyond IdP change logs.

**Scenario F:** Break-glass account had no logins for a year. Conclude "unused, delete"? **No.** Check recovery purpose, custodian, and drills.

**Scenario G:** No access logs appear after a Leaver. Can we assert tokens/sessions are blocked? **Not from log absence alone.** Verify coverage and run negative authorization tests where appropriate.

**Scenario H:** Audit sampled only from a table missing one SaaS application. Can results be extrapolated to that SaaS? **No.** Population is incomplete; state scope limitations and collect additional data.

## Key Takeaways

**Account inventory evidence** is auditable proof of **which accounts exist, which identity/workload they belong to, who manages them, what access they have, what state they are in, and reconciliation outcomes**. To be trustworthy, it requires **clear scope, multiple sources, provenance-backed snapshots, stable IDs, correlation, completeness/accuracy/freshness checks, integrity, protected access controls, and remediation evidence**. Within **Joiner–Mover–Leaver**, combine **IdP/SSO, SCIM, RBAC/ABAC, service/machine identities, access reviews, audits, and reconciliation** not only to prove accounts were updated on paper, but also to **detect and verify the elimination of residual access at target systems**.
