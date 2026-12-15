# Comparing Identity Sources in Account Reconciliation

## 1. The Problem: Multiple Systems Describing One Identity

In **Identity and Access Management (IAM)**, one person can appear simultaneously in the Human Resource Information System (HRIS), identity governance platform, **Identity Provider (IdP)**, enterprise directory, and multiple applications. A server or automated service can also appear in workload management systems, IdPs, and cloud platforms. Each system has its own view, data fields, and update cadence.

**Comparing identity sources** is the activity of cross-referencing identity records from those sources to determine whether they describe **the exact same subject**, whether they are consistent in **status, organization, roles, and expiration**, and what discrepancies require adjustment. This is a core step of **account reconciliation**: reconciling the account/permission state that *should exist* with the state *actually existing* across systems.

For example, HRIS records that employee Binh's contract has ended; the IdP has disabled the login account; yet a SaaS application still has Binh's account in an active state. Having the same full name or email in three systems is insufficient to conclude they represent a single identity. IAM must verify **account linking**, determine which HR status is authoritative, and inspect actual permissions at the SaaS app before marking revocation complete.

The desired outcomes are:

- Knowing **which source is authoritative** for each data type and lifecycle event.
- Properly linking **person, employment, identity, and account**, avoiding ambiguity or mis-merging people.
- Finding **missing accounts, orphan accounts, wrong statuses, and drifted groups and permissions**.
- Specifying **who handles remediation, which system needs updating, when it must finish, and verification evidence**.
- Preventing **residual access** after **Joiner–Mover–Leaver (JML)** events.

## 2. What Is an Identity Source?

An *identity source* is a system or dataset providing information about identities, attributes, relationships, or accounts. Not every identity source is an **authoritative source** for all fields. Some sources determine business state, while others only record technical state.

| Identity source | Information typically provided | Potential authoritative scope | Limitations to understand |
| --- | --- | --- | --- |
| **HRIS** | Employee ID, contract, department, start/end dates, manager | Employment relationships and HR-governed attributes | Does not necessarily know application accounts, ACLs, or tokens |
| **Contractor/partner management system** | Sponsor, sponsoring org, contract, and collaboration expiry | Non-employee identities per organizational process | Not synonymous with an HRIS employee record |
| **IAM governance / IGA** | Aggregated identity, approvals, roles, target entitlements | Governance decisions and approved permissions | Target permissions may differ from effective permissions |
| **IdP / directory** | Login accounts, authentication status, groups, synced attributes | Accounts and authentication policies at the IdP | Not a complete observation point for local accounts and app permissions |
| **SaaS / on-premise applications** | Local account ID, roles, groups, ACLs, local sessions, tokens | Actual technical state inside the application itself | Lacks authority to decide employment status |
| **Service / workload catalog** | Service account, owner team, application, environment | Machine identity lifecycle and accountable owner | Does not replace HR sources for employees |
| **Project / organization systems** | Project membership, tenant, assignment dates | Project membership and scope per delegation | Does not implicitly prove sensitive resource access |
| **External identity federation providers** | External subject, federation claims, partner status | Authentication or attributes per trust contract | Requires checking trust boundaries, contracts, and claim freshness |

**An authoritative source is per data field**, not an absolute label for an entire system. For example, HRIS can be the source of truth for employment status, while the project system is the source of truth for project assignment. The application remains the place to check its own **effective access**.

## 3. Which Entities Need to Be Compared?

Systems often name related concepts differently. Good reconciliation must separate them:

| Entity | Question | Identifier examples |
| --- | --- | --- |
| **Person** | Which human being is this? | `personId` |
| **Employment / worker relation** | Which active working relationships does that person have? | `workerId`, `employmentId` |
| **IAM identity** | Which digital identity record manages the subject? | `identityId` |
| **Account** | Which account exists in the target system? | `accountId`, directory object ID |
| **Group / role assignment** | Which groups or roles is the person or account assigned to? | `groupId`, `roleId` |
| **Entitlement** | What permissions exist on which resources? | `resourceId`, action, scope |
| **Workload identity** | Which process or service uses the machine identity? | `workloadId`, `clientId` |

One person can have multiple accounts; one person can also have multiple employment periods or concurrent contracts. Thus, the **person → employment → identity → account** relationship is not always one-to-one.

~~~mermaid
flowchart LR
    HR["HRIS / Sponsor source"] -->|"job record"| EMP["Employment / Sponsorship"]
    EMP -->|"verified link"| ID["IAM identity"]
    ID -->|"account link"| IDP["IdP account"]
    ID -->|"account link"| APP["Application account"]
    IGA["IGA: target access, approvals"] -->|"expected state"| COMP["Reconciliation engine"]
    EMP --> COMP
    ID --> COMP
    IDP -->|"observed state"| COMP
    APP -->|"observed state"| COMP
    COMP -->|"discrepancy"| EX["Exception / Remediation"]
    EX -->|"read back confirmation"| COMP
~~~

The diagram shows the logical flow. Real-world deployments may use multiple connectors, queues, APIs, and intermediate data stores; the key is never equating **desired records** with **actually existing permissions**.

## 4. Rules for Linking the Same Identity Across Sources

Before comparing two records, you must establish that they belong to the same subject via **reliable linking evidence** (*identity correlation*). Mis-linking can transfer one person's permissions to another.

### Identifiers to Prioritize

1. **Stable ID from an authoritative source:** person, worker, or employment ID with a defined organizational scope.
2. **Link created during provisioning:** `identityId` bound to the account ID returned by the target system.
3. **Governed External ID:** e.g., SCIM `externalId` managed by the provisioning client and mapped per integration contract. This value is not automatically unique across all apps without scope definition.
4. **Subject identifier in IdP:** issuer combined with a verified subject ID or directory object ID, avoiding realm confusion.
5. **Manually approved link:** for pre-existing accounts or sources lacking a shared ID.

**Do not rely solely on email, full name, phone number, display name, or username to automatically assert the same person.** These values can change, collide, be reused, or belong to shared accounts. Email can serve as a search hint for candidate links, not sufficient evidence for merging.

A link record should include **`sourceSystem`, `sourceObjectId`, `identityId`, `linkMethod`, `verifiedAt`, `confidence/verificationState`, and `auditReference`**. When two sources have identical ID strings, you must still verify they belong to the same **tenant/issuer/namespace**.

### Three Correlation Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| **CONFIRMED_MATCH** | Reliable ID or linking evidence exists | Allow attribute and permission comparison |
| **NO_MATCH** | No related subject/account found | Classify as orphan account or missing account; investigate |
| **AMBIGUOUS_MATCH** | Multiple candidates or conflicting data | Isolate from auto-merging/provisioning, require verification |

When source data is insufficiently reliable, **do not automatically map an account to the closest matching identity**. Authorized manual handling with clear evidence is required.

## 5. Which Attributes to Compare and Which Source to Trust?

A **per-field authority matrix** is the foundation of reconciliation rules. The table below is a design example and must be tailored to actual governance assignments:

| Attribute | Source determining desired state | Source verifying actual state | Typical conflict |
| --- | --- | --- | --- |
| Person/worker ID | HRIS or sponsor source | IAM and linked accounts | Account linked to wrong worker |
| Employment status | Delegated HRIS | IAM, IdP, and applications | HR shows terminated yet account remains active |
| Start/end date | HRIS/contract | IAM schedule, account expiration | Activation/lock job ran at wrong time |
| Department/job code | HRIS | IAM/IdP claims | Employee changed teams but IdP holds stale attribute |
| Project membership | Authoritative project system | IAM, groups, and applications | Employee remains in old project group |
| Organization/tenant membership | Designated membership/tenant governance source | Target application | Access exists in the wrong tenant |
| Approved role/entitlement | IAM governance and resource owner | IdP, application, policy engine | Role ungranted or granted broader than approved |
| Account creation/state | Approved provisioning policy | IdP or account-owning app | Create command succeeded yet account does not actually exist |
| Local ACL/PAT/session | Permission and lifecycle policy | Issuing/enforcing application | Local access persists despite IdP group revocation |
| Workload owner | Service catalog/operations team | IAM, cloud, secret manager | Service account lacks a valid owner |

Do not simply pick the record with the **newest `updatedAt`** across all sources. An application may have been updated today while still storing an old technical state; HRIS may record a decision taking effect tomorrow. Rely on **authority, business timestamps, versions, and policies**, not timestamps alone.

## 6. Normalizing Data Before Comparison

Two systems may represent the same value differently:

- HRIS records status as **terminated**, IdP uses **disabled**, and an application uses **`active = false`**.
- HRIS records **`departmentId = ENG-01`**, IdP records **engineering**, and SaaS displays **Engineering**.
- HRIS uses a **calendar date**, while IdP uses a **UTC timestamp** for expiration dates.
- Account IDs may include a tenant or realm, whereas another system stores only a local ID.
- Role scopes differ: **Viewer** in app A does not automatically equal **Reader** in app B.

A **normalization** step must handle:

1. **Formats and types:** string, boolean, date-only, timestamp, system codes.
2. **Status vocabularies:** map each source's values to an internal model with clear semantics.
3. **Time zones and effective times:** define how start/end dates are interpreted; do not default to 00:00 UTC blindly.
4. **Mapping org, project, and role codes:** look up versioned mapping tables rather than guessing from names.
5. **Identifier scoping:** combine source ID, tenant/realm, and object ID to avoid collisions.
6. **Unknown fields:** distinguish null/unknown, lack of permission, not yet synced, and not applicable.
7. **Data freshness:** record `snapshotAt`, `sourceVersion`, `receivedAt`, and `effectiveAt`.

### Never Turn Missing Data into Deny or Allow Results

Suppose an application returns **`role = null`** because the API lacks permission to read roles. You must not infer the user **has no role** and automatically mark PASS. That is an **UNKNOWN/UNVERIFIED** state; another verification source or assigned handler is needed. Likewise, an HRIS missing an end date is insufficient to conclude access is retained indefinitely.

## 7. Identity Source Reconciliation Pipeline

A typical workflow consists of these stages:

~~~mermaid
flowchart TD
    A["Collect snapshots from HRIS, IdP, IGA, applications"] --> B["Validate source, version, timestamp, completeness"]
    B --> C["Normalize schema, status, timezone, org/role"]
    C --> D["Identity correlation via verified IDs"]
    D --> E{"Link accurate and data sufficient?"}
    E -->|"No"| X["Exception: missing / ambiguous / stale"]
    E -->|"Yes"| F["Compute expected identity/account/access"]
    F --> G["Read observed state at target systems"]
    G --> H["Compare expected and observed"]
    H --> I{"Discrepancy?"}
    I -->|"No"| P["PASS, record evidence"]
    I -->|"Yes"| J["Classify root cause, risk, owner"]
    J --> K["Approve and execute appropriate remediation"]
    K --> L["Read back state, verify effective access"]
    L --> H
    X --> M["Investigate source/mapping and fix under controls"]
    M --> C
~~~

**Collection:** use governed APIs, SCIM, exports, or connectors to retrieve current records, not just change events. Store run ID, source version, and snapshot time.

**Correlation:** establish person/identity/account mappings. Uncertain cases must not proceed to automated permission granting or transfer.

**Computing desired state:** consider employment, assignments, groups, approvals, expiration, RBAC/ABAC policies, and other valid relationships.

**Comparison:** examine **missing accounts**, **extra accounts**, **status differences**, **owner differences**, **permission differences**, and **effective access** across multiple grant paths.

**Remediation:** determine actions, required approvers, priority, idempotency, and recovery options.

**Verification:** read back from the application/IdP after changes. A provisioning job returning success is insufficient if the target state does not reflect the decision.

## 8. Discrepancy Types to Classify

| Discrepancy type | Example | Risk or impact | Handling direction |
| --- | --- | --- | --- |
| **Missing account** | Approved Joiner lacks account in required app | Employee cannot work | Check approval/connector then provision |
| **Orphan account** | SaaS has an account unlinkable to identity or owner | Ungoverned access path | Isolate/investigate, verify before locking or merging |
| **Stale active account** | HR Leaver yet app remains active | Residual access | Prioritize deprovisioning per policy, verify at target |
| **Incorrect identity link** | A's account linked to identity B | Data exposure or wrong revocation | Halt automated edits, fix mapping with evidence |
| **Attribute drift** | Department/organization in IdP differs from HR | Wrong ABAC policy scope | Update from authoritative source, check claims/tokens |
| **Missing entitlement** | Approved role absent in app | Missing needed permissions | Re-provision/approve and verify |
| **Excess entitlement** | App holds unapproved admin role | Excessive privilege | Revoke per security process, check root cause |
| **Residual project access** | Mover changes projects yet retains direct ACL | Out-of-duty data access | Recompute permissions, revoke all related paths |
| **Duplicate account** | Retry creates a second account | Hard to control and audit | Verify links; merge/close per workflow |
| **Stale snapshot** | Application data older than new events | False discrepancy or missed issue | Refresh data before acting |
| **Ownerless workload** | Bot keeps token after owner departs | Unaccountable credentials | Transfer owner, review access and secrets |

**Discrepancies carry different risk levels.** An active account for a Leaver or an over-privileged admin role usually takes precedence over an unsynced display name. Yet whenever account ownership is uncertain, do not auto-merge or delete data via simple email matching.

## 9. Example of Comparing Three Sources for One Employee

Suppose HRIS confirmed **Binh moved from Project Atlas to Nova at 00:00 on 01/12 Vietnam time**. IAM stored the target permissions post-Mover. The source code application has not updated in time.

| Information | HRIS / authoritative project source | IAM/IGA: desired state | Application: observed state |
| --- | --- | --- | --- |
| Worker / identity | `worker-510` | `iam-id-510` | account `git-720` linked to `iam-id-510` |
| Employment status | active | identity active | account active |
| Project assignment | Nova, starting 01/12 | Nova | Still has Atlas membership |
| Atlas repository read access | No longer justified | Revoke | **Still present** via `atlas-readers` group |
| Nova repository read access | Justified, approved | Grant | **Missing** |
| Owner/approval | Confirmed by HR and project owner | Valid Mover approval | Execution unconfirmed |

Reconciliation results must distinguish:

- **Correct:** account is linked to the right identity, active status matches valid employment.
- **Excess discrepancy:** Atlas access unrevoked, creating **residual access**.
- **Missing discrepancy:** Nova access ungranted, impacting work.
- **Required action:** revoke Atlas membership/ACL, grant Nova per approval, reconcile effective access at the application.

If HR enters a project transfer effective 01/12 while the application snapshot was taken **before 01/12**, that difference must not be treated as a live error at a future point. Comparisons must align by **effective time**, sufficiently fresh data, and defined SLAs.

## 10. Example Data Structure and Reconciliation Result

The JSON below is an **illustrative model**, not an official schema of SCIM or any IAM product.

~~~json
{
  "reconciliationRunId": "recon-2026-1201-01",
  "subject": {
    "personId": "person-510",
    "employmentId": "emp-2026-14",
    "identityId": "iam-id-510"
  },
  "sourceSnapshots": [
    {
      "source": "hris",
      "recordId": "worker-510",
      "employmentStatus": "active",
      "departmentId": "engineering",
      "snapshotAt": "2026-12-01T01:00:00+07:00",
      "version": 23
    },
    {
      "source": "iam-governance",
      "recordId": "iam-id-510",
      "expectedGroups": ["nova-readers"],
      "snapshotAt": "2026-12-01T01:01:00+07:00",
      "version": 52
    },
    {
      "source": "git-service",
      "recordId": "git-720",
      "observedGroups": ["atlas-readers"],
      "snapshotAt": "2026-12-01T01:02:00+07:00",
      "version": 78
    }
  ],
  "correlationStatus": "CONFIRMED_MATCH",
  "findings": [
    {
      "type": "EXCESS_ENTITLEMENT",
      "target": "git-service",
      "entitlement": "atlas-readers",
      "action": "REVOKE",
      "status": "OPEN"
    },
    {
      "type": "MISSING_ENTITLEMENT",
      "target": "git-service",
      "entitlement": "nova-readers",
      "action": "PROVISION",
      "status": "OPEN"
    }
  ]
}
~~~

When two attributes differ, store the **source of the expected value** and the **source observing the actual value**. `OPEN` status only indicates a discrepancy was detected; after remediation, you must read back the target system and update the result to `VERIFIED` or an appropriate exception status.

## 11. Comparison Rules Across Joiner–Mover–Leaver

### Joiner: Compare to Avoid Gaps or Misassignment

HR sources confirm the new hire, start date, organization, and job code. IAM checks the person/worker ID, links or creates an identity, and determines required accounts/roles. Technical sources (IdP, apps) indicate whether the account **actually exists** and permissions are in effect.

Signs to look for: uncreated accounts, duplicate accounts, wrong-identity mappings, overly broad grants, activation before start date, target app missing provisioning, and MFA/SSO failing policy criteria.

### Mover: Compare Pre- and Post-Change States

HR or the authoritative project system indicates the **new assignment and effective time**. IGA recalculates desired permissions, separating retained, added, and revoked permissions; IdP and apps show currently remaining permissions.

Only adding new groups without checking old groups causes **privilege accumulation**. Reconciliation must check **direct shared ACLs**, nested groups, app roles, and tokens carrying old permission claims. If valid handover access exists, clear approval, scope, and expiration are required.

### Leaver: Compare to Prove Revocation

HR/sponsor sources confirm the working relationship has ended. IAM determines whether another valid relationship exists before disabling the entire identity. After deprovisioning, compare at the IdP, applications, PATs, sessions, tokens, and local permissions.

**Locking the IdP or setting SCIM `active = false` does not automatically prove all sessions/access tokens are invalidated.** The application/resource server provides evidence of the actual state of its tokens/ACLs. Unverified items must remain open rather than closing Leaver based on a single sync flag.

## 12. IdP, SSO, SCIM, and Gaps Between Sources and Actual Access

The **IdP** may store user attributes synced from HR or IAM, such as `department` and `groups`. **SSO** uses tokens/claims to pass authentication info or configured attributes to apps. **SCIM** is typically used to provision and update users/groups in supported applications.

During reconciliation, understand:

| Mechanism | What can be compared | What cannot be directly inferred |
| --- | --- | --- |
| IdP | Account state, groups, attributes, and provisioning history at the IdP | All local ACLs and tokens inside applications |
| SSO/OIDC/SAML | Issuer, subject mapping, login/session, or claims when evidence exists | Current employment status solely from an old token |
| SCIM | `User`/`Group` from supported systems, create/update responses | All custom roles, PATs, API keys, and effective access |
| RBAC | Assigned roles, role → entitlement mappings | Actual enforcement across all systems if mapping is flawed |
| ABAC | Subject/resource/context attributes | Correct decisions if source attributes are stale or spoofed |

For example, HRIS changes `department` to Finance and the IdP updates the attribute, yet an earlier issued JWT access token still carries claim `department = Sales`. APIs verifying tokens offline may continue using the old value unless permissions are re-checked. **Comparing identity sources** must account for claim freshness and how resource servers enforce policy, especially when access must be revoked immediately.

### Target Access vs. Effective Access

IAM may indicate the Atlas group must be removed. However, the app might still allow Atlas access through **another group, a direct ACL, or an inherited role**. Compare **effective access** alongside synced membership fields; if effective access cannot be read, explicitly document the verification limitation.

## 13. Handling Asynchronous Sources, Stale Events, and Skewed Snapshots

Reconciliation rarely obtains strictly simultaneous snapshots from all systems. Key principles:

1. **Versioned sources:** use `eventId`, `sourceVersion`, or sequences so stale events do not overwrite newer info.
2. **Business time:** distinguish `effectiveAt` (when job changes take effect) from `recordedAt`/`updatedAt` and `processedAt`.
3. **Minimum freshness:** define snapshot age thresholds by risk; overly stale snapshots must not be used to conclude a user lost access.
4. **Acceptable latency:** a newly occurred change may still be provisioning; mark `PENDING` within SLA rather than concluding instant failure.
5. **Source errors:** if an app API returns incomplete data or a connector lacks read permissions, the state is `UNKNOWN`/`FAILED`, not evidence of no account.
6. **Periodic full reconciliation:** events can be dropped; compare sufficiently broad snapshots alongside event-driven incremental checks.
7. **Idempotent retries:** re-sending grant/revoke operations must not spawn extra accounts or unintended entitlements.

If a user has multiple employment relationships, ending employment A does not always invalidate the shared identity. The system must compute permissions across **all remaining active relationships** before concluding. For rehires, do not automatically re-enable old roles and credentials solely because `personId` matches.

## 14. Service Accounts and Non-Human Identity Sources

A rigid rule that "every account must have an employee record" cannot be applied to **service accounts, workload identities, bots, and API clients**. They may be managed by a service catalog, CI/CD platform, or cloud system.

A workload reconciliation should verify:

- Does the workload have a stable `serviceId`/`workloadId` and an active application/environment?
- Is there a still-valid **owner team or sponsor**?
- Do existing accounts, OAuth clients, roles, and secrets match **approved permissions**?
- Do tokens, API keys, and certificates have appropriate expirations, owners, and revocation mechanisms?
- Has the workload stopped while accounts/credentials remain?
- Did a former owner experience Mover/Leaver without **ownership** being transferred?

For instance, a deployment bot keeps running legitimately after a former administrator leaves. Account reconciliation must recognize this as a **workload account with an expired former owner**, transfer ownership, and review credentials. Never auto-delete a bot serving production solely for missing an employee record. Conversely, a personal PAT created by a departing employee for a pipeline must be replaced and revoked per policy.

## 15. Pseudocode for Reconciliation and Issuing Remediation Actions

The following pseudocode describes the idea of comparing expected vs. observed; it is not an API of a specific product:

~~~text
reconcileIdentity(subjectReference, runId):
    sourceRecords = loadTrustedSourceSnapshots(subjectReference)
    validateSourceFreshnessAndVersions(sourceRecords)

    identityLink = correlateIdentityAndAccounts(sourceRecords)
    if identityLink.isAmbiguous:
        return openException("AMBIGUOUS_IDENTITY_LINK", owner="identity-governance")

    if not identityLink.isVerified:
        return openException("UNVERIFIED_IDENTITY", owner="identity-governance")

    normalized = normalizeBySourceContract(sourceRecords)
    expected = calculateExpectedState(
        authoritativeAttributes(normalized),
        approvedRoleAndEntitlementPolicy(),
        effectiveTime = runId.businessEffectiveAt
    )
    observed = readActualAccountsRolesAndAccess(identityLink)

    if not observed.isCompleteOrFresh:
        return openException("INCOMPLETE_OBSERVED_STATE", owner=observed.targetOwner)

    findings = compareWithFieldLevelAuthority(expected, observed)
    recordAudit(runId, identityLink, expected, observed, findings)

    for finding in findings:
        if finding.requiresIdentityProofing or finding.isHighImpact:
            openReviewWithAppropriateOwner(finding)
        else if finding.isApprovedForAutomatedRemediation:
            applyIdempotentChange(finding)
        else:
            openReviewWithAppropriateOwner(finding)

    verifyAtTargetSystemsAfterChanges(findings)
    return closeOnlyVerifiedFindings(findings)
~~~

In production systems, you must control connector read/write permissions, timeouts, rate limits, concurrent update conflicts, risk classification, and recovery from partial success. **Automated actions** are only suitable when identity, authoritative source, policy, and edit scope are firmly verified.

### Why Not Auto-Fix Every Discrepancy?

A local account unlinked to HR might be a **workload**, an independently managed emergency account, a valid partner account, or an orphan account needing deactivation. Immediately deleting all accounts absent from HR can disrupt operations or remove emergency access. Classify and assign an owner before deciding. Conversely, a verified Leaver account with dangerous access may require immediate blocking per an approved playbook.

## 16. Approving and Handling Discrepancies

A reconciliation system should generate an **auditable finding** containing at minimum:

| Attribute | Content |
| --- | --- |
| Finding ID / run ID | Identifier for the discrepancy and reconciliation run |
| Subject and target reference | Identity, account, application, tenant, and resource |
| Expected / actual | Desired value and actual value |
| Authority and evidence | Source of truth, version, timestamp, and linking evidence |
| Risk/severity | Impact level, privileges, sensitive data |
| Proposed action | Provision, revoke, correct link, investigate, or justified no-action |
| Owner and approval | Accountable person, approval where required |
| Deadline / status | Open, pending, blocked, verified, accepted exception |
| Verification evidence | Target state readback and effective access check |

Cases involving **unknown identity, duplicate accounts, high administrative privileges, and ownerless accounts** require strict handling workflows. Never let a connector modify HRIS based on application data just to clear an alert. Conversely, never edit a target account without knowing whose account it is.

A discrepancy may have a **valid exception**: post-Mover handover access, time-limited support requests, emergency accounts, or special technical accounts. Exceptions need a purpose, owner, scope, approval, and review date; never let exceptions become a way to ignore errors indefinitely.

## 17. Data Security and Auditing of the Comparison Process

Combining multi-source data creates composite profiles that may contain personal info, org structures, and sensitive access rights. Therefore, reconciliation must:

- **Minimize fields:** fetch only IDs, attributes, statuses, and permissions needed for comparison; do not copy entire HR records.
- **Protect transit and storage:** use connector authentication, platform encryption, access control, and proper secret management.
- **Separate read and write privileges:** systems reading account states should not implicitly hold resource admin rights or HR record edit rights.
- **Never log credentials:** tokens, passwords, recovery codes, and private keys must not enter snapshots or logs.
- **Trace sources and decision makers:** retain versions, timestamps, policies, approvals, actions, outcomes, and discrepancy owners.
- **Restrict report viewing:** prevent reconciliation reports from becoming broadly accessible lists of privileged accounts or HR data.
- **Data retention policies:** limit snapshot and audit retention per legal, organizational, and investigative requirements.

If access tokens/sessions must be verified post-Leaver, use authorized tools and evidence from resource servers or narrowly scoped test tokens—never place production bearer tokens in reports.

## 18. Operational Metrics and Confidence Levels

A good account reconciliation system reports more than discrepancy counts; it indicates confidence and remediation capability:

| Metric | Interpretation |
| --- | --- |
| **Identity correlation coverage** | Percentage of accounts linked to a verified identity or owner |
| **Ambiguous match count** | Number of cases with multiple candidates that cannot be auto-merged |
| **Orphan account count** | Accounts lacking an identified valid source or subject |
| **Leaver access residuals** | Accounts/permissions still active past revocation time |
| **Mover stale entitlements** | Permissions from old roles/projects not revoked on time |
| **Missing required accounts** | Joiners lacking policy-mandated accounts |
| **Excess privilege findings** | Permissions exceeding approval or anomalous admin roles |
| **Reconciliation freshness** | Age of snapshots and source update latency |
| **Time to verified remediation** | Time from detection until target system confirms fix |
| **Unverified target ratio** | Percentage of apps whose state could not be read or sufficiently verified |

KPIs must be segmented by **risk level and application**, avoiding good averages that hide a few unrevoked privileged accounts. For sensitive permissions, revocation/reconciliation thresholds must align with organizational policy and system capability; no single SLA fits every organization.

## 19. Scenario Exercises

**Context:** An organization has three sources:

- **HRIS:** Hoa has `workerId` W-018, working in Finance; Minh has `workerId` W-025, departed on 18/11.
- **IdP:** account U-100 linked to W-018, group `finance-readers`; account U-105 linked to W-025, currently disabled.
- **SaaS:** account A-77 uses Hoa's work email, role `FinanceViewer`; account A-81 carries Minh's old email yet is active with a PAT; an account `automation-bot` has no HR record.

**Question 1:** Can A-77 be automatically assigned to W-018 because the emails match?

**Hint:** Not enough. You need account mapping evidence from provisioning, a reliable `externalId`, or a verification workflow; email is only a search signal.

**Question 2:** How should account A-81 be treated?

**Hint:** As a **stale active account or orphan account** candidate with Leaver risk. Must confirm link to Minh, trace permission source/owner, and revoke account/PAT per workflow; disabled status in IdP does not automatically prove the PAT is invalidated.

**Question 3:** Should `automation-bot` be automatically deleted because it lacks a `workerId`?

**Hint:** No. Determine whether it is a valid workload identity with an owner, service, environment, entitlements, and expiration. If truly orphaned, handle per workload workflow and risk.

**Question 4:** When HR transfers Hoa from Finance to Sales, which system determines target permissions and which systems prove permissions changed?

**Hint:** HR confirms the job change; IAM/IGA and resource owners determine entitlements per policy; IdP and apps show existing accounts/groups/roles; the resource server/app confirms effective access.

**Question 5:** Why not mark PASS if the SaaS connector returns an error reading ACLs?

**Hint:** Because evidence is missing; must mark `UNKNOWN`/`UNVERIFIED`, retry, or route to exception handling. A query failure does not equal absence of permissions.

## 20. Identity Source Reconciliation Design Checklist

| Question | What must be clearly defined |
| --- | --- |
| Which identity sources are used? | HRIS, partner, IAM/IGA, IdP, apps, workload sources |
| Which source is authoritative per attribute? | Field- and identity-type-based authority matrix |
| How are identities and accounts linked? | Stable IDs, namespace/tenant, verified `externalId`, mapping evidence |
| Are multiple employments/rehires handled? | No auto-inheritance of access; separate relationships over time |
| How are schemas and time normalized? | Enums, timezone, `effectiveAt`, version, null/unknown |
| Are target or actual states compared? | Both expected and observed, with effective access when needed |
| Are risk levels and over-privileges classified? | Leavers, admin roles, wrong tenants, orphan accounts |
| What if sources are late, incomplete, or failing? | Freshness, idempotency, retries, snapshot reconciliation |
| What about machine accounts lacking HR records? | Define workload source, owner, and separate lifecycle |
| How is remediation approved and confirmed? | Owner, policy, workflow, readback, audit |
| Do reports expose sensitive data? | Data minimization, access control, no logged tokens |
| How is JML completion proven? | Reconcile accounts, permissions, and sessions across mandatory systems |

## 21. Summary

**Comparing identity sources** in **Account reconciliation** is the process of determining **which source is right about what**, linking records of the same subject, normalizing data, and comparing **desired state** against **actual accounts/permissions**. No single identity source knows everything: **HRIS** and sponsor sources confirm working relationships; **IAM/IGA** manages permission decisions; **IdP/SSO/SCIM** supports authentication and synchronization; **applications/resource servers** confirm effective access; and workload sources govern machine identities.

To support **Joiner–Mover–Leaver**, comparisons must align on effective time and per-field authority, link via trusted IDs, and detect orphan accounts, missing access, excess access, and residual access. Every discrepancy must be risk-assessed, remediated within scope, and **read back at the target system** before recording completion. This forms the basis for accurate **RBAC/ABAC** provisioning, proper account revocation, and auditable evidence across the identity lifecycle.
