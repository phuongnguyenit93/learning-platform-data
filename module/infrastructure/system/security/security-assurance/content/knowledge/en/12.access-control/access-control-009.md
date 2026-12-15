# Unused accounts: detecting, disabling, and proving access control effectiveness

## 1. What is an “unused account”?

An **unused account** (*inactive/dormant account*) is an account that still exists in an identity system or application yet **shows no recorded activity matching its account class and granted purpose** over a defined threshold period. In practice, this can include former learners, offboarded staff, guests whose projects ended, old admin accounts, or machine identities no longer used by workloads.

In the **Access Control** chapter of **SECURITY_SECURITY_ASSURANCE**, managing unused accounts is an **identity-lifecycle security control**. The goal is to reduce privileges lacking legitimate ongoing need, shrink attackers’ opportunities to exploit stale credentials, and produce **evidence** that discovery, evaluation, disabling/revocation, and verification genuinely operate.

The problem cannot be reduced to “if no login for 90 days, delete the account.” An account might:

- Never log in interactively yet still **be actively used via tokens, API keys, or workload identities**.
- Be reserved solely for emergencies—such as a **break-glass account**—and therefore rarely log in.
- Be intentionally abandoned by staff yet remain inside **admin groups** or hold valid **refresh tokens**.
- Be disabled in an application while retaining **rights in the IdP, VPN, cloud IAM, or database**.
- Hold personal data or exam submissions requiring retention even when login access must end.

Thus **“unused” is a risk-management signal, not a rule to blindly delete every account**.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **inactive**, **dormant**, **never used**, **orphaned**, **stale privileged**, **disabled**, and **deleted accounts**.
2. Identify appropriate data and criteria to detect unused accounts across **IdP, applications, cloud, and machine-to-machine systems**.
3. Build policies and access-control baselines by account type, risk level, duration, and approver authority.
4. Design workflows for **discover → validate → review → disable/revoke → verify → retain/delete/reactivate**.
5. Implement, test, and evaluate controls using Java/Spring Security, SQL, and IAM integration examples.
6. Link **risk → requirement → control → assessment → evidence → finding → remediation → residual risk** to sustain continuous security assurance.

> **Principle:** Having a list of “accounts with no login in 90 days” is only **candidate-detection evidence**. Access revocation cannot be concluded without evidence of disabling, revoking tokens/keys/sessions, and testing related access paths.

## 2. Why do unused accounts create risk?

Access should exist **only while legitimate need and approval remain**. Neglected accounts are rarely monitored by users: emails/devices may no longer be controlled; MFA enrollments grow stale; passwords are reused or breached; privileged roles remain inherited; sessions or tokens may stay valid. Such accounts become **latent attack surfaces**.

| Scenario | Risk-creating condition | Potential consequence | Related controls |
| --- | --- | --- | --- |
| **Former learner keeps access** | Educational relationship ended without revoking access. | Reads old class materials, personal data, or exams. | Account lifecycle, entitlement reviews, disable/deprovision. |
| **Offboarded employee** | IdP locked late or local admin account unrevoked. | Unauthorized document access or grade/config edits. | Event-driven offboarding, cross-system reconciliation. |
| **External guest** | Invitation lacked expiry; sponsor skipped review. | Third-party access outlasts contract. | Guest expiry, sponsor attestation, access revocation. |
| **Long-unused admin** | High privileges remain active; old credentials. | Admin takeover, IAM edits, code deployment. | Privileged-account reviews, MFA, disabling/revocation. |
| **Service account without workload** | Keys stay active; broad cloud/storage rights. | Leaked credentials exploited for lateral movement. | Workload inventory, key usage analysis, staged revocation. |
| **Orphaned account** | No owner/sponsor, no access approver. | Ungoverned, unmonitored standing access. | Ownership reconciliation, escalation, removal. |

### Two recurring risk scenarios

**RISK-STALE-01 – learner account:** Someone who graduated or left long ago still holds an active account able to view shared submissions and materials. If the password leaks, attackers can sign in and read data the person no longer needs.

**RISK-STALE-02 – technical account:** A service account for a retired grade-import job still holds cloud keys with object storage write access. If keys sit in old config copies, attackers can use them without interacting with any human account.

These two risks are **not** handled identically: assess user accounts via login activity, business relationships, and sessions; assess service accounts via dependencies, token/key usage, owners, IAM privileges, and revocation impact.

## 3. Terms to distinguish precisely

| Term | How identified | What must NOT be inferred |
| --- | --- | --- |
| **Inactive account** | No policy-defined activity recorded within a timeframe. | Does not automatically mean compromised or immediately deletable. |
| **Dormant account** | Exists yet rarely/never used, typically past a meaningful inactivity threshold. | Does not imply high privilege; risk depends on scope. |
| **Never-used account** | Created/provisioned with no confirmed matching activity yet. | `lastLogin = null` is insufficient: telemetry may be missing or account newly created. |
| **Orphaned account** | Lacks valid owner/sponsor/link to active human or workload. | May still be active; does not always have an old `lastLogin`. |
| **Stale entitlement** | Unneeded permission/role even though the account stays active. | Users logging in daily can still retain old admin rights. |
| **Disabled/suspended account** | Blocked from authentication/authorization by a mechanism. | Does not prove all sessions, tokens, API keys, and side apps are revoked. |
| **Deprovisioned account** | Access/rights removed from apps or systems per procedure. | Does not necessarily erase user data or full identity records. |
| **Deleted account** | Identity removed per rules, possibly non-recoverable. | Does not authorize deleting academic records or audit logs. |
| **Disabled but still entitled** | Login blocked in one place yet groups/policies/credentials remain elsewhere. | Cannot report “fully revoked” without cross-checking. |
| **Break-glass account** | Identity preserved for recovery when normal mechanisms fail. | Rare login may be **by design**; must be controlled differently. |

**Clarify what “activity” means:** successful authentication, active session use, token refresh, API request, workload execution, cloud key use, or manager attestation of need. These signals **do not substitute for each other**.

## 4. Defining scope: where do accounts live?

On a learning platform, one identity may span IdP, Spring Boot apps, databases, storage, CI/CD, and outsourced services. First build an **identity inventory**:

| Source | Identity examples | Data to reconcile | Primary manager? |
| --- | --- | --- | --- |
| **IdP / directory** | Staff, SSO learners, admins, guests. | Enabled, sign-in activity, MFA, groups, credential age, owner. | IAM/Identity team. |
| **Local application accounts** | Users logging directly into Spring Boot. | Status, last successful login, roles, tenant, business relation. | Application owner. |
| **Cloud IAM** | Human federation, IAM users, workload identities, access keys. | Effective policies, key activity, account usage, trust policies. | Cloud/Platform owner. |
| **CI/CD and source control** | Bots, deploy identities, collaborators, service connections. | Last job/credential use, repo memberships, owners, scopes. | DevSecOps/Engineering. |
| **Database and infrastructure** | DB logins, bastion/VPN/OS accounts. | Active sessions, grants, source hosts, owners, last auth. | DBA/SRE/Infrastructure. |
| **SaaS and third party** | Guest accounts, vendor support, support portals. | Sponsors, contract end dates, app usage, current access. | Third-party/business owner. |
| **App authorization store** | Roles, class assignments, tenant memberships. | Entitlement last used, class/course status, revocation. | Product/application owner. |

An **SSO** account may have no local password while the app retains local profiles and permissions. **Disabling in the IdP** must coordinate with **sessions/tokens, local assignments, and downstream apps**, never assuming all access paths stop instantaneously.

### Minimum identity inventory fields

| Attribute | Purpose |
| --- | --- |
| Stable account/identity ID; source system | Avoid confusion when usernames/emails change or are reused. |
| Account type and environment | Distinguish human, privileged, service, break-glass, guest, test. |
| Business owner/sponsor and technical owner | Who confirms existence need and who executes revocation. |
| Joiner/mover/leaver or contract/project state | Whether business need has ended. |
| Created/activated/last-interactive-login timestamps | Assess lifecycle and never-used likelihood. |
| Last non-interactive use, token/key use, workload binding | Evaluate machine accounts and non-interactive paths. |
| Effective roles, groups, IAM policies, active tokens | Assess privilege and risk scope. |
| Account state and last policy decision | Know if under review, disabled, deleted, or excepted. |
| Data source, observation window, and freshness | Distinguish “inactive” from “missing data.” |

Never store passwords, raw access tokens, reset tokens, or active secrets in inventory tables. Required security references are stored as **access-controlled pointers**.

## 5. Why `lastLogin` is insufficient to detect unused accounts

`lastLoginAt` is convenient yet carries major limitations:

1. **Login source:** Local app timestamps differ from IdP SSO; apps may not see every IdP auth event.
2. **Interactive vs. non-interactive:** API token refreshes, jobs, service principals, or background tasks operate without interactive login.
3. **Recording lag:** Replication/log pipelines lag, timestamps mis-record, or migrations wipe dates.
4. **Failed logins:** Repeated wrong attempts **are not valid user activity**; they may signal attacks.
5. **Provisioned apps:** Frequent IdP logins do not prove a user still needs access to every legacy app/role.
6. **Live sessions:** No new login occurs while sessions/tokens keep working; define “use” per policy.
7. **Newly created accounts:** `null` may reflect a brand-new invitation rather than 90 days of neglect.
8. **Break-glass:** Low usage can be desired; never apply ordinary human account rules.
9. **Telemetry false positives:** A collector losing read rights or a provider changing API semantics can blank out “last used” en masse.
10. **Compromise signs:** “Recent login” could be an attacker; never auto-renew privileges solely on login.

### Picking the right “activity signals” per target

| Account type | Primary signals | Supplemental signals | Never decide solely on |
| --- | --- | --- | --- |
| **Human local** | Verified successful login. | Enrollment/HR status, session activity, ongoing need. | A single undefined timestamp column. |
| **Human SSO** | IdP sign-in data **plus** app activity if needed. | Provisioning/SCIM status, entitlement usage. | Local `lastLogin` un-updated by SSO. |
| **Privileged admin** | Privileged activity and attestation. | MFA, PAM/JIT eligibility, change tickets. | “Logged in yesterday” implies admin still needed. |
| **Service/workload** | Credential/key usage, workload runs, resource bindings. | Secrets manager, pipelines, scheduled/seasonal usage. | Last interactive login. |
| **Guest/vendor** | Sponsor, contract, project end date, and access times. | Vendor assurance, access reviews. | Recent login alone suffices to retain access. |
| **Break-glass** | Drills, readiness checks, account state, custody. | Usage alerts, stored credential protection. | Auto-disable rule for non-login. |

**A credible assessment states definition, source, observation window, and limitations** for each data type. “Last interactive sign-in from IdP in past 90 days, snapshot at 00:00 UTC, excluding non-interactive sessions” beats “90 days inactive.”

## 6. Risk assessment: not all accounts carry equal risk

Prioritization reflects exploitability, privilege level, reachable data, exposure surface, and business criticality.

| Factor | Analysis question | Meaning |
| --- | --- | --- |
| **Current rights** | Read-only course viewer or grade/IAM editor? | High privileges raise compromise impact. |
| **Exposure** | Internet, VPN, bastion, or service endpoint login? | Different auth and attack paths. |
| **Authenticator** | MFA/phishing-resistant MFA, stale password, long-lived API key? | Affects exploitation difficulty. |
| **Business relationship** | Active learner or graduated; active vendor contract? | Is existence still justified? |
| **Owner state** | Sponsor, team, workload, runbook, backup owner present? | Ownerless accounts impede verification and removal. |
| **Data sensitivity** | Access to exams, PII, grades, secrets? | Confidentiality/integrity impact tier. |
| **Session/credential lifetime** | How long do tokens/keys/sessions stay valid? | Does disabling actually stop access? |
| **Monitoring coverage** | Are accesses from this account logged and detectable? | Assessment reliability and investigation capability. |

**Hypothetical example:** An unused production admin account at 45 days may warrant earlier review than a learner account unused for 180 days due to differing privilege and impact. Yet an unused break-glass account at 180 days may be **healthy state**, needing drills and separate monitoring.

Likelihood/impact scales must derive from **organizational risk methodology**; never turn inactivity days into a universal risk score.

## 7. Building policies and thresholds by account type

An **inactive-account policy** should clearly specify verifiable elements:

- **Scope:** identity sources, account types, environments, permission classes, and exclusions.
- **Activity definition:** what counts as “in use,” precedence when data conflicts, lag, and data quality.
- **Thresholds:** when to start review, notify, disable, strip rights, or deprovision.
- **High-risk triggers:** offboarding, contract end, lost sponsor, compromise detection, or credential leaks may demand **immediate** handling rather than waiting for inactivity.
- **Review/approval:** who confirms need, who executes, when risk owners decide.
- **Exceptions:** account classes exempt from standard thresholds, compensating controls, expiry, and monitoring.
- **Session and key handling:** impact on active tokens, refresh tokens, API keys, group memberships, shared access.
- **Evidence:** discovery reports, review decisions, execution logs, verification tests, and retention.
- **Notification/appeal:** non-leaking notice channels, secure verification/reactivation workflows.
- **Retention:** login rights end while records/audits persist per approved obligations.

### Illustrative thresholds, NOT mandatory standards

| Account group | Illustrative *review* mark | Next action | Notes |
| --- | --- | --- | --- |
| Standard local learner | 90 days without fitting activity. | Confirm course state, notify, then disable if eligible. | Terms, leaves of absence, or seasonal usage exist. |
| Staff using SSO | 30–60 days without app or privilege use. | Manager attestation and access review; check HR status. | **Leavers** must follow offboarding events, never wait here. |
| Privileged admin | 30 days without privileged action or risk-cadence review. | Verify need, consider JIT/PAM, disable excess entitlements. | Rarely used accounts may be JIT or governed backups. |
| Guest/vendor | Contract/project end date **or** 30–60 days unused. | Sponsor attestation, revoke when need ends. | Contract expiry often outweighs sign-in activity. |
| Service account | By dependency/inventory and job schedule. | Review owner, usage, staged revocation/testing. | Never apply human login thresholds. |
| Break-glass | Exempt from generic inactivity thresholds. | Periodic drills and access reviews; alert on use. | **Governed** exception, not exempt from oversight. |

**All day counts in the table are pedagogical examples**, not default mandates from NIST/ISO nor legal advice. Organizations set thresholds via risk appetite, internal rules, contracts, academic calendars, and operational impact.

## 8. Control lifecycle: from detection to verified revocation

Unused account management is a continuous loop, not a one-off script:

```mermaid
flowchart TD
    A["Inventory identities, rights, and activity sources"] --> B["Classify accounts and check data quality"]
    B --> C["Identify inactive/orphan/stale candidates"]
    C --> D{"Business relation and owner still valid?"}
    D -- "No" --> E["Priority review / offboarding / containment"]
    D -- "Yes or unclear" --> F["Owner/sponsor attestation and notice"]
    F --> G{"Justified to retain?"}
    G -- "Yes" --> H["Record rationale, review expiry, compensating controls"]
    G -- "No" --> E
    E --> I["Disable/revoke/deprovision per playbook"]
    I --> J["Verify: logins, tokens, sessions, roles, keys, downstream"]
    J --> K{"All access paths blocked?"}
    K -- "No" --> L["Finding / remediate / retest"]
    L --> I
    K -- "Yes" --> M["Evidence, retention, monitoring, lifecycle"]
    H --> M
    M --> A
```

**Emergency risk paths**—such as detecting an offboarded employee still holding admin logins—may require immediate disable/containment per policy. Sending warning emails beforehand is not mandatory if it enables abuse; review/notification flows must **differentiate by risk and context**.

### Management states should stay explicit

| State | Meaning | What must be proven |
| --- | --- | --- |
| `ACTIVE` | Account remains allowed per policy. | Owner and need conditions remain confirmed. |
| `INACTIVE_CANDIDATE` | Data suggests non-use; needs review. | Signal defined with source and observation window. |
| `REVIEW_PENDING` | Awaiting owner/sponsor confirmation. | Assigned reviewer, deadline, escalation on silence. |
| `EXCEPTION_APPROVED` | Valid reason to keep, with expiry and authorized approver. | Risk/approval, compensating controls, next review. |
| `DISABLE_REQUESTED` | Request sent to authority/source of truth. | Request ID, API response, retry and event handling. |
| `DISABLED_VERIFIED` | Proof of disablement across in-scope access paths. | IdP/app status, tokens/keys/sessions, negative tests. |
| `DEPROVISIONED` | Groups/roles/entitlements stripped per scope. | Reconciled downstream apps, IAM grants, owner approvals. |
| `DELETED/ARCHIVED` | Identity or data subsets removed/retained under control. | Retention and data-obligation approvals. |
| `REACTIVATION_PENDING` | Request to re-enable access under verification. | Identity proofing, authorization, MFA, owner approval. |

Systems may name states differently; what matters is **never confusing “candidate detected” with “access shut off,” or “disabled” with “data erased.”**

## 9. Account discovery, identity reconciliation, and ownership

Strong detection starts by **finding all accounts capable of access**, not merely one admin console’s list.

### Lists to reconcile

1. **Identity sources of truth:** HR/student information systems, vendor contract registries, workload registries.
2. **IdP/directory:** accounts, guest identities, groups, MFA, last sign-ins, disable states.
3. **Applications:** local users, roles, school/class assignments, API tokens, active sessions.
4. **Cloud/CI/CD:** IAM users/roles, access keys, service connections, deploy keys, tokens.
5. **Infrastructure/DB:** database users, VPN, bastion, SSH keys, local admin accounts.
6. **Providers/SaaS:** guest accounts managed by third parties or invited by the organization.

Never join records solely by email/username. Emails change, names collide, student IDs recycle, or users hold **multiple identities**. Use stable identity IDs, sourced mappings, deduplication rules, and **uncertainty flags**.

### Orphaned accounts differ from inactivity

A bot account may run daily yet **lack a valid owner**. If its owner left or the job switched teams, it still demands review because:

- Nobody is accountable if credentials leak.
- Nobody knows whether IAM scope remains justified.
- No rotation/revocation process or incident contact exists.
- Privileges could mask unauthorized operations.

Thus **orphan detection** requires ownership data, CMDB/workload registries, and HR/contract lifecycles—not logins alone.

## 10. Data quality and “no activity”

In security assurance, **absence of evidence is not automatically evidence of absence**. Zero recorded logins may mean the user never signed in—or that telemetry collection failed.

| Quality check | Question | Action if unmet |
| --- | --- | --- |
| **Coverage** | Do all tenants/regions/identity sources appear in inventory? | Mark missing sources `NOT_VERIFIED`; add connectors. |
| **Timestamp semantics** | Interactive login, token use, or record update? Clear timezone? | Publish definitions; normalize timezones. |
| **Freshness** | When did the connector last sync? Is the log pipeline lagging? | Monitor connector health and delayed events. |
| **Identity mapping** | Are accounts matched accurately between IdP and apps? | Use stable IDs; manual review for conflicts. |
| **Revocation evidence** | Can effective state be read from target systems? | Never say “revoked” when requests are merely queued. |
| **Completeness** | Do service accounts show token/key use, guests show sponsors, admins show role inventories? | Gather extra data sources and owner reviews. |
| **Tamper/retention** | Can logs be altered, lost, or kept shorter than required windows? | Protect logs, clarify limits and trustworthiness. |

**Example:** SIEM retains logs 30 days while policy requires checking 90 days of inactivity. Without reliable `lastSuccessfulLoginAt` in the IdP or other history, concluding “no login for 90 days” **lacks sufficient evidence**. Mark `INSUFFICIENT_ACTIVITY_HISTORY` and add sources rather than bulk-disabling accounts.

## 11. SQL detection example – generating review candidates only

Suppose `user_accounts` stores `created_at`, `last_interactive_login_at`, `account_type`, `status`, `business_owner_id`, and `last_activity_source_check_at`. The SQL below illustrates **filtering candidates needing review**, not auto-deleting accounts.

```sql
-- Illustrative SQL; adapt identifiers, types and time handling to your DB.
-- :cutoff: approved inactivity review cutoff in UTC
-- :minimum_observation_at: required latest successful telemetry sync

SELECT id,
       account_type,
       business_owner_id,
       created_at,
       last_interactive_login_at,
       last_activity_source_check_at,
       status
FROM user_accounts
WHERE status = 'ACTIVE'
  AND account_type = 'HUMAN_LOCAL'
  AND last_activity_source_check_at >= :minimum_observation_at
  AND (
       (last_interactive_login_at IS NOT NULL
          AND last_interactive_login_at < :cutoff)
       OR
       (last_interactive_login_at IS NULL
          AND created_at < :cutoff)
  );
```

**Critical limitations:**

- These are **candidates** per local data; they do not prove the user is absent from IdP, other apps, or other credentials.
- `null` filtered by `created_at` could reflect missing telemetry or unfinished invitations; review is still needed.
- `last_activity_source_check_at` must signify a successful sync; a recent timestamp from a failing job **does not prove completeness**.
- Never use the SQL above as default logic for machine, privileged, guest, or break-glass accounts.
- Automated queries must minimize read/write scope, enforce authorization, and be audited.
- Never convert this `SELECT` straight into `DELETE` or `UPDATE status='DISABLED'` without fitting policy, reviews, approvals, and tests.

### Filtering by effective permissions

Sensitive privileges can linger even on active accounts. Therefore, maintain a separate report: an **entitlement inventory** linking account ID, group, role, resource, and owner—assessing “roles no longer needed” rather than only “accounts not logging in.” Otherwise teams miss **very active accounts retaining old admin rights**.

## 12. Java/Spring Boot example: detecting without reckless auto-locking

Suppose an app manages local accounts. A scheduled job creates **review candidates** only; owners/engines execute disable decisions via workflows. This reduces accidentally locking out learners on leave or seasonal users.

### 12.1. Candidate generation service

```java
// Java/Spring Boot pseudocode: interfaces, repositories, entities defined by project.
@Service
public final class DormantAccountReviewService {
    private final AccountRepository accounts;
    private final AccountReviewRepository reviews;
    private final Clock clock;

    public DormantAccountReviewService(
            AccountRepository accounts,
            AccountReviewRepository reviews,
            Clock clock) {
        this.accounts = accounts;
        this.reviews = reviews;
        this.clock = clock;
    }

    @Transactional
    public int discoverHumanLocalCandidates(Duration approvedInactivityPeriod) {
        Instant now = clock.instant();
        Instant cutoff = now.minus(approvedInactivityPeriod);
        int created = 0;

        // Only accounts with a validated, fresh activity source are returned.
        for (Account account : accounts.findHumanLocalInactivityCandidates(cutoff)) {
            if (account.isPrivileged()
                    || account.isBreakGlass()
                    || account.hasApprovedException(now)) {
                continue; // Handled in separately governed review flows.
            }

            // Deduplicate by account ID + review policy version; do not disable.
            if (reviews.openIfAbsent(
                    account.getId(),
                    "HUMAN_LOCAL_INACTIVITY_POLICY_V1",
                    "REVIEW_PENDING",
                    now)) {
                created++;
            }
        }
        return created;
    }
}
```

**Pseudocode, not production-ready code.** `AccountRepository` must genuinely apply **fresh telemetry** and account-scope predicates; `hasApprovedException` must verify **approvers, expiries, and scopes**. `openIfAbsent` needs idempotency under concurrency, and every action needs auditing. Special accounts are not “skipped forever,” but routed to **dedicated reviews** with owners and evidence.

**Never assume every candidate should be disabled:** Jobs must weigh business state, rights, and notice/recovery plans before deciding. Conversely, offboarding events or compromised credentials trigger **urgent workflows** without waiting for this job.

### 12.2. Enforcing disabled state on authentication paths

If an application **manages local authentication itself**, disabled status must be enforced right at authentication. Example check at the identity/auth layer:

```java
// Illustrative pseudocode within an authentication provider/service.
public AuthenticatedPrincipal authenticateLocal(
        String username, String rawPassword) {
    Account account = accounts.findByUsername(username)
        .orElseThrow(() -> genericAuthFailure());

    if (!account.isEnabled()) {
        throw genericAuthFailure(); // Do not disclose account state to client.
    }

    if (!passwordEncoder.matches(rawPassword, account.getPasswordHash())) {
        throw genericAuthFailure();
    }

    return trustedPrincipalFactory.fromAccount(account);
}
```

This snippet **excludes** rate limiting, MFA, generic timing controls, token/session issuance, auditing, user-enumeration defenses, dependency failures, and brute-force policies. With Spring Security, prefer properly configured **`UserDetails.isEnabled()` and authentication providers** rather than hand-rolling auth inside controllers.

More importantly: **blocking new logins does not necessarily invalidate already-issued sessions or access tokens**. Under stateless JWTs, resource servers may keep honoring unexpired tokens unless revocation, short lifetimes, or authorization freshness checks exist by design. Disable plans must verify downstream access paths.

### 12.3. When signing in via SSO/IdP

Do not build local password checks just to “manage unused accounts.” Source account disablement/enablement usually happens at the **IdP or proper authority**; apps must verify tokens, sessions, local entitlements, SCIM/provisioning events, and app-specific login activity. Every system needs owners and evidence.

## 13. DFD diagram: account discovery and disablement flow

A data flow diagram for unused account management illustrates **data paths and accountability boundaries**:

```mermaid
flowchart LR
    HR["E1: HR / Student / Contract source"] -->|"F1: Relationship and end dates"| REC["P1: Identity reconciliation"]
    IDP["E2: IdP / Directory"] -->|"F2: Account + sign-in + role"| REC
    APP["E3: Application inventory"] -->|"F3: App activity / entitlements"| REC
    CLOUD["E4: Cloud / CI / service inventory"] -->|"F4: Key, workload use"| REC
    REC -->|"F5: Candidate + confidence"| RISK["P2: Classification and risk rules"]
    RISK -->|"F6: Review tasks"| REV["P3: Owner / Sponsor review"]
    REV -->|"F7: Decision + approval"| WF["P4: Access lifecycle workflow"]
    WF -->|"F8: Approved disable / revoke"| IAM["E5: Identity and entitlement authorities"]
    IAM -->|"F9: Effective access state"| VERIFY["P5: Reconciliation / negative tests"]
    VERIFY -->|"F10: Evidence + findings"| EVD[("D1: Assurance evidence store")]
    WF -->|"F11: Decision audit"| EVD
```

### Critical trust boundaries

- **HR/academic sources → IAM workflow:** Business states are sensitive data; authenticate sources and handle duplicate/bad updates. Never let spoofed webhooks trigger mass lockouts.
- **IdP/app/cloud → reconciliation:** Each connector defines “last activity” differently, with varying read permissions and lag.
- **Reviewer/sponsor → decision:** Who has authority to declare an account still needed? A manager must not keep an account contrary to mandatory policy.
- **Workflow → authority:** Automation executing disables/revocations needs least privilege, scope, idempotency, and audits.
- **Authority → verification:** An API returning “accepted” does not mean access is **effectively revoked** across all systems; read back state and test.
- **Evidence store:** holds audit decisions, data lineage, and sensitive identity metadata; enforce protection, retention, and authorization.

A documented DFD only supports threat modeling. Proof of operating controls must come from appropriate **tests, configs, and observations**.

## 14. How do disable, suspend, revoke, deprovision, and delete differ?

Procedures must specify **exact technical actions** rather than one vague word like “lock.”

| Action | Goal | What may still remain |
| --- | --- | --- |
| **Disable authentication account** | Block new logins via that auth source. | Issued sessions, tokens, permission groups, app-local accounts, API keys. |
| **Suspend app access** | Deny operations inside one app. | IdP account, access to other apps, cloud keys, VPN. |
| **Revoke sessions/tokens** | Stop ongoing access via active credentials. | Other long-lived keys, group memberships, or legacy local auth. |
| **Remove entitlements** | Strip roles, groups, class/tenant rights, cloud grants. | Identity itself may remain usable for other apps. |
| **Revoke access key/secret** | Block one specific machine credential. | Other keys/tokens, other workload identities. |
| **Deprovision app account** | Remove app access and bindings. | Source identity and legitimate business data requiring retention. |
| **Delete identity** | Remove identity record per lifecycle rules. | Legally retained audits/records, backups per retention; never blindly purged. |
| **Archive account data** | Preserve data safely without allowing login. | Data-protection obligations, access reviews for authorized viewers. |

### Why inspect every layer?

An admin account disabled in the IdP may still hold a CI deploy key and a SaaS API token. If the objective is **revoking production access**, the IdP showing `enabled=false` proves only part of it—insufficient to conclude all access stopped.

Some mechanisms lack **instant revocation** for self-contained tokens; define **maximum lingering validity**, session invalidation/re-auth policies, and extra mitigations. Never report “access revoked immediately” when technology cannot guarantee it.

## 15. Sample access-control baseline for inactive accounts

IDs below are **internal pedagogical proposals**. In real products, organizations must establish applicability, thresholds, authority, and assessment criteria.

| ID | Target requirement/control | Verification criteria |
| --- | --- | --- |
| **IAC-01** | All in-scope accounts inventoried, typed, and mapped to authorities. | Reconcile IdP/app/cloud/CI; track discovery rate and out-of-inventory items. |
| **IAC-02** | Each account has an owner/sponsor or clear orphan-handling rule. | Review ownerless identities and escalations. |
| **IAC-03** | Activity sources, data quality, and inactivity periods defined per account type. | Data dictionary, freshness checks, rule versions. |
| **IAC-04** | Human dormant/never-used accounts detected via approved rules. | Synthetic old/new/null cases and false-positive reviews. |
| **IAC-05** | Privileged, service, guest, and break-glass accounts have dedicated flows. | Never skipped indefinitely; owners, reviews, and evidence exist. |
| **IAC-06** | Leavers/expired contracts handled by events and applicable SLAs. | Event-trigger tests, tickets, disable timestamps, downstream checks. |
| **IAC-07** | Keep/disable/revoke decisions have authorized reviewers. | Attestations, approvals, rationales, SLAs, expiries. |
| **IAC-08** | Disable applied at right authorities; sessions/tokens/keys/entitlements handled per policy. | Effective-state reconciliation + negative access tests. |
| **IAC-09** | Disable mechanism supports retry/idempotency, failure detection, and escalation. | Failure injection, queue/retry logs, alert delivery. |
| **IAC-10** | Secure reactivation with identity verification and least-privilege re-granting. | Negative tests, MFA/recovery, role reviews, audits. |
| **IAC-11** | Data and audits retained/purged per retention/privacy rules. | Data lifecycle decisions, record retention, permission reviews. |
| **IAC-12** | Evidence/findings/exceptions carry owners, build/policy/versions, review periods, expiries. | Assurance register, test reports, decision records, exception expiries. |
| **IAC-13** | Monitor accounts used after inactivity or disablement. | Alerts/tests on reactivation, denied auth, token anomalies. |
| **IAC-14** | Identity/connector changes trigger re-evaluating rules and evidence. | Change-impact assessments, regression tests, data reconciliation. |

**No universal 30/90-day threshold exists in this table.** Controls must be **tailored to risk**, and “passing” criteria judged within approved scope.

## 16. Specifics of service accounts, workload identities, and access keys

Machine accounts typically **have no interactive login**. Thus `lastInteractiveSignIn = null` **is never** a disable criterion.

### Evidence sources for workloads

| Source | Usable data | Limitations |
| --- | --- | --- |
| CI/CD job history | Which jobs used which service connections, and when. | Workloads may run outside CI. |
| Cloud access key last-used | When credentials issued requests. | Reflects only keys/paths providers log. |
| IAM trusts/bindings | Where principals can assume roles or use keys. | Having bindings does not prove workloads still run. |
| Schedulers/cron/runbooks | Weekly/monthly/quarterly/annual jobs. | Jobs may fail or lack owners; schedules do not prove execution. |
| Secret manager access logs | Which users/apps read credentials. | Reading a secret does not prove successful use. |
| Network/API audits | Which resources principals/tokens called. | Missing logs or bad identity mapping causes false negatives. |
| Workload inventory/CMDB | Which services need identities and why. | Can go stale unless reconciled with deployments. |

### Staged revocation workflow for service accounts

1. **Identify:** account ID, owner, current rights, keys/tokens, workloads, and dependencies.
2. **Observe:** cross-check multiple usage sources, covering rare cycles (e.g., quarterly close).
3. **Confirm:** owner confirms whether job stays needed or retired; prioritize pruning excess rights.
4. **Plan:** schedule change window, functional checks, rollback plan, on-call incident contacts.
5. **Revoke with limited blast radius:** revoke scoped keys/credentials under change control.
6. **Verify:** active jobs keep running if needed; revoked credentials truly fail; other permissions reconciled.
7. **Clean up:** purge secrets from stores/configs, strip leftover roles/bindings, manage audit retention.
8. **Record:** evidence, owner, change ID, residual risk, review.

**Never bulk-revoke** merely because a key showed zero activity for 30 days: a final-exam batch job may run only a few times a year. Equally, never retain an admin key indefinitely “just in case.”

### Secrets are not accounts

One service account may hold **multiple** API keys or tokens. Disabling an account, revoking one key, and stripping a role are separate actions. Controls must inventory at **credential and permission granularity**; checking only account status misses independent keys/paths.

## 17. Administrative, backup, and break-glass accounts

**Privileged accounts** demand tighter governance because compromise impact is severe. An “unused” admin account does not behave like a regular user account:

| Type | Risk or need | Priority control |
| --- | --- | --- |
| Rarely used personal admin | Special rights stay assigned when unneeded. | Revalidate privileges, use JIT/PAM if fitting, strip excess grants. |
| Shared admin account | Weak accountability, widely shared credentials. | Restrict/split accounts; audit and vault credentials; eliminate unneeded shared access. |
| Break-glass | Must survive normal IdP/MFA outages. | Clear owner, protected secrets, emergency drills, usage alerts, fitting least privilege. |
| Emergency vendor support | Deep access needed only during maintenance. | Time-bound access, sponsor approval, session recording per policy, revocation. |

**Especially for break-glass**, never auto-disable by `lastLoginAt`. Instead:

- Define **when it may be used** and its custodians.
- Store credentials in an appropriate protected system requiring approvals/access controls.
- Conduct **controlled drills** verifying the account works in emergencies; avoid accidental lockouts breaking recovery.
- Trigger alerts whenever used outside approved drills or incidents.
- Review privileges and rotate/secure credentials after every use and personnel change.

Separating policies does not exempt break-glass from checks; it is an **exception on activity criteria** with dedicated compensating controls and evidence.

## 18. Guest, vendor, and relationship-ended accounts

For partner and vendor guests:

- **Sponsors** must be internal individuals/roles able to confirm contracts, projects, and access needs.
- Accounts should carry **expected end dates** and explicit role/data/access bounds.
- When contracts end or sponsors depart, never wait for inactivity thresholds before reviewing.
- If an account keeps logging in frequently past contract expiry, **recent activity does not legitimize access**.
- For emergency support, consider short-lived grants with recorded approvals and post-session revocation.
- Reconcile guests across IdP, SaaS, cloud accounts, VPN, and apps, especially when access **bypasses the central IdP**.

### Example

An LMS integration vendor has a support account permitted to view submissions. The maintenance contract ends on day T, yet the account keeps logging in past T. **The immediate risk to assess** is sponsor/contract validity and data scope—not “account is active so not dormant.”

Third-party owners coordinate contracts and vendor-side evidence; IAM/app control owners enforce revocation; risk owners assess impact and decide exceptions.

## 19. Event-driven offboarding differs from inactivity detection

**Leaver/offboarding** is a **business event** altering eligibility for access. It must never depend on whether the user is still logging in.

| Situation | Priority trigger | Actions to verify |
| --- | --- | --- |
| Employee leaves | Verified HR status/effective date. | Disable at authority, strip privileges, revoke tokens/keys per scope. |
| Learner graduates/takes leave | Student information system state and academic policy. | Adjust learning rights, preserve valid records, allow approved data access. |
| Instructor changes classes | Assignment/role change. | Strip old class rights even with daily logins. |
| Vendor contract ends | Contract termination/sponsor event. | Revoke guest/VPN/SaaS access and check downstream. |
| Workload decommissioned | Service decommission/change record. | Revoke service identity/keys, purge rights and secrets, retain audits. |
| Cyclically unused account | Activity + review criteria. | Verify business state, then disable if policy mandates. |

**Access certification** checks whether rights remain needed, yet never replaces automated offboarding on explicit events. A finding of “departed staff retaining admin access” is a lifecycle control failure—not “only inactive 3 days” waiting for a 90-day mark.

## 20. Reactivation: re-enabling accounts must be a controlled decision

When learners return, instructors receive new duties, or workloads resume, enforce a safe **reactivation** workflow:

1. **Verify identity** and requester legitimacy via approved channels; never trust publicly guessable emails or student IDs alone.
2. **Confirm new purpose**, class/tenant/role, and expiry from business owner/sponsor.
3. **Check compromise indicators** if the account was disabled due to an incident or suspected breach.
4. **Re-initialize authenticators** per policy: reset credentials, enroll/re-verify MFA as needed; never restore previously revoked secrets.
5. **Re-grant least privilege**, avoiding “copy previous permissions” that revive old roles.
6. **Check session/token lifecycle**: never resurrect revoked tokens/refresh tokens or reopen legacy bypasses.
7. **Audit:** who requested, who approved, rationale, time, granted rights, identity, and evidence.
8. **Post-reactivation monitoring** to spot anomalies and close review cases properly.

### Failure example

Helpdesk reopens an account solely upon receiving an email from the old address without verifying identity. If that mailbox was hijacked, attackers seize the account. Conversely, accounts mistakenly locked for inactivity need **secure yet usable recovery** with SLAs and escalation to avoid disrupting exams or submissions.

**Reactivation does not mean rolling back all old permissions**; entitlements must be re-evaluated against current business state.

## 21. Assessing controls: design, implementation, and operating effectiveness

To conclude an inactive-account control passes, inspect at least three dimensions:

| Dimension | Question | Appropriate evidence |
| --- | --- | --- |
| **Design adequacy** | Do thresholds and account classes fit risk? Are service/break-glass excluded properly? Does reactivation exist? | Policy, risk assessment, architecture, owner reviews. |
| **Implementation** | Are connectors, rules, scripts, IAM APIs, and app checks built right? | Code/config reviews, rule versions, negative/edge tests. |
| **Operating effectiveness** | Does detection run regularly? Do reviewers respond? Do disablement and token revocation succeed? Are failures handled? | Job execution records, approvals/audits, downstream state tests, incident reviews. |

### Separating detection, decision, and execution

A system might:

- **Pass detection:** generates accurate candidate lists.
- **Fail review:** managers ignore attestations without escalation.
- **Pass IdP disable:** IdP returns disabled status.
- **Fail revocation:** app keeps honoring active access tokens or standalone API keys.

Therefore concluding “unused account revocation control PASSES overall” is **wrong**, even when certain sub-controls pass.

### Using assessment statuses

| Status | When to use |
| --- | --- |
| **PASS** | Evidence shows control meets criteria **within explicit scope/time window**. |
| **FAIL** | Evidence shows control violates requirements. |
| **NOT VERIFIED** | Lacks sufficiently reliable data or uninspected related paths. |
| **N/A** | Control genuinely inapplicable per account class/architecture, with reviewed rationale. |
| **EXCEPTION / ACCEPTED GAP** | Applicable control unmet, with authorized decision and expiry/conditions. |

Never flip FAIL to PASS because an exception was signed; never flip NOT VERIFIED to PASS simply because zero accounts were flagged.

## 22. Illustrative test suite for unused accounts

| Test ID | Controlled test scenario | Expected outcome |
| --- | --- | --- |
| **TC-IAC-01** | Human local account with successful login before cutoff and complete telemetry. | Flagged as candidate per rule; never auto-disabled outside workflow. |
| **TC-IAC-02** | Newly created user, never logged in, before review threshold. | Not misclassified as dormant. |
| **TC-IAC-03** | Never-used user past policy mark with reliable source data. | Routed to never-used review with owner and deadline. |
| **TC-IAC-04** | IdP SSO account active while app-local `lastLogin` is empty. | Not disabled on local timestamp alone; app activity/access assessed right. |
| **TC-IAC-05** | Service account with no interactive login yet quarterly job runs. | Routed to fitting review workflow; never bulk-auto-disabled. |
| **TC-IAC-06** | Break-glass account with no login for 180 days. | Exempt from human auto-disable; retains drills/owner/alerts. |
| **TC-IAC-07** | Vendor account past contract end yet signed in yesterday. | Contract event triggers review/revocation per policy. |
| **TC-IAC-08** | HR reports employee leaving while account holds admin group. | Workflow runs within SLA, stripping rights across sources. |
| **TC-IAC-09** | Reviewer ignores request past deadline. | Escalates with clear audit state; never assumes retained need. |
| **TC-IAC-10** | Duplicate disable/retry events arrive concurrently. | Idempotent handling without lost audits or inconsistent states. |
| **TC-IAC-11** | IAM API accepts disable yet downstream app sync fails. | Failure detected, retried/escalated; never mislabeled `DISABLED_VERIFIED`. |
| **TC-IAC-12** | Disabled user attempts local and SSO login. | Denied on required paths; logs leak no unnecessary account state. |
| **TC-IAC-13** | Old access/refresh token used post-disable. | Behavior fits revocation policy; note self-contained token limits if any. |
| **TC-IAC-14** | Retired service’s cloud access key calls API. | Denied; verify related credentials handled. |
| **TC-IAC-15** | Account flagged inactive yet actually used via missing source. | Data gap detected and routed to review rather than mechanical disable. |
| **TC-IAC-16** | User requests reactivation with unverified identity. | Re-grant denied; zero data leaked. |
| **TC-IAC-17** | Legitimate learner reactivation post-leave. | Restores fitting current rights only; never revives old admin roles. |
| **TC-IAC-18** | Synthetic audit event and alert for disabled account usage. | Alert reaches right channel; event holds needed fields without tokens. |
| **TC-IAC-19** | Review evidence lacks source/timestamp; stale connector. | Rated `NOT VERIFIED`; never self-declared PASS. |
| **TC-IAC-20** | Retention exception expired. | Triggers review/escalation; never auto-renews. |

**All tests must use synthetic data/identities or authorized environments.** Never test disabling real admin accounts, customer guests, or production workloads without approved plans and impact controls.

### Critical negative tests

Do not stop at testing “disable API returns 200.” Verify **effective results**:

- Are new login requests rejected?
- Can active sessions still perform dangerous operations?
- Do refresh tokens/API keys/CI deploy tokens still work?
- Are group roles, database grants, and app-local entitlements removed as required?
- Do events and logs record decisions/approvers/actual state?
- When a connector fails, does it raise findings and escalations instead of silently marking PASS?

## 23. Evidence, audit trails, and secure storage

An **assurance package** for unused accounts may contain:

| Artifact | Contents | What to avoid |
| --- | --- | --- |
| **Policy/baseline version** | Scope, account types, thresholds, exception authority, effective date. | Unversioned policies or unassessed policy edits. |
| **Identity inventory snapshot** | Stable IDs, owners, account types, effective entitlements, data lineage. | Names/emails/PII spreading out of scope. |
| **Activity evidence** | Sign-in/use metadata, sources, lag, observation windows. | Concluding inactivity when sources are missing. |
| **Candidate/review report** | IDs, reasons, thresholds, reviewers, deadlines, statuses. | Aggregate totals untraceable to cases. |
| **Decision/approval records** | Who kept/disabled/revoked, rationale, policy, approval timestamps. | “Approved” without person and authority. |
| **Execution evidence** | IAM/SCIM/IdP API request refs, outcomes, retries, exceptions. | Logging raw tokens/secrets. |
| **Effective-state verification** | Account/group/key/token status readbacks, negative access tests. | Confusing “API accepted” with “fully revoked.” |
| **Finding/exception register** | Gaps, risk owners, remediation deadlines, retests, expiries. | Closing findings just because tasks were assigned. |
| **Operational metrics** | Connector health, overdue reviews, disable failures, reactivations. | “0 stale accounts” dashboard when jobs stopped running. |

### Evidence quality

Every artifact needs **exact system**, **exact account class**, **exact timestamp**, **trusted source**, **scope**, **methodology**, **actor/tool**, **result**, **completeness**, and **limitations**. An IdP screenshot lacking timestamps and tenants cannot prove all organizational accounts were handled.

**Privacy protection:** Records may hold terminated staff info, students, access timestamps, system privileges, and vendor ties. Apply data minimization, access control, retention, and data-request handling per applicable laws/policies. Never export real tokens, passwords, sensitive academic records, or unneeded personal data into reports.

## 24. Illustrative YAML for an inactive account control register

This template is **illustrative data**, not a mandatory system schema or lesson metadata YAML:

```yaml
controlId: CTRL-IAC-01
title: "Inactive and orphan account lifecycle"
controlVersion: "1.0-example"
frameworkReferences:
  - "Internal Access Control Baseline (approved version required)"
securityObjectives:
  - "Only identities with valid business need retain access"
riskIds:
  - RISK-STALE-01
  - RISK-STALE-02

scope:
  environment: production
  sources:
    - identity-provider
    - learning-platform-local-accounts
    - cloud-iam
    - ci-cd-service-connections
  activityDefinition: "Defined by identity type and policy version"
  excludedFromHumanRule:
    - break-glass
    - workload-identity

ownership:
  accountableControlOwnerRole: "iam-access-lifecycle-owner"
  implementationOwnerRole: "identity-platform-engineering"
  applicationOwnerRole: "learning-platform-service-owner"
  riskOwnerRole: "business-access-risk-owner"
  assessorRole: "security-assurance-assessor"
  evidenceCustodianRole: "security-evidence-custodian"

reviewRule:
  humanLocalCandidateAfterDays: 90 # Example only
  onStaleActivitySource: "DO_NOT_AUTO_DISABLE_ESCALATE"
  onMissingBusinessOwner: "CREATE_ORPHAN_REVIEW"
  onBreakGlass: "SEPARATE_READINESS_AND_USAGE_REVIEW"
  onLeaverEvent: "FOLLOW_EVENT_BASED_OFFBOARDING_POLICY"

workflow:
  candidate: "INACTIVE_CANDIDATE"
  review: "REVIEW_PENDING"
  execution: "DISABLE_REQUESTED"
  verified: "DISABLED_VERIFIED"
  onFailedPropagation: "FINDING_AND_RETRY_ESCALATION"

assessment:
  requiredTests:
    - TC-IAC-01
    - TC-IAC-05
    - TC-IAC-06
    - TC-IAC-11
    - TC-IAC-13
    - TC-IAC-19
  evidence:
    - "<inventory-snapshot-reference>"
    - "<activity-data-quality-report>"
    - "<review-approval-reference>"
    - "<effective-access-negative-test-reference>"
  lastAssessedAt: null
  currentResult: NOT_VERIFIED

exceptions: []
reassessment:
  dueAt: "<ISO-8601-date>"
  triggers:
    - "IdP/SCIM connector or sign-in logging change"
    - "New service account or cloud IAM provider"
    - "Leaver/offboarding failure or access-control incident"
    - "Inactivity policy, threshold or role model changed"
```

**Key point:** A control record with owners and rules yet `currentResult: NOT_VERIFIED` remains **unproven in effectiveness**. Mark PASS only when required assessments have sufficient basis across discovery data, attestations, and post-revocation access checks.

## 25. RACI: who decides whether accounts stay or go?

RACI: **R** – Responsible, **A** – Accountable, **C** – Consulted, **I** – Informed.

| Activity | IAM control owner | HR/Student/Vendor source owner | App/Cloud operator | Business sponsor/risk owner | Security assessor |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define access lifecycle policy and app thresholds | **A/R** | C | C | C | C |
| Update academic/HR/contract relationship sources | I | **A/R** | I | C | I |
| Detect unused/orphaned accounts | **A** | C | **R** | C | C |
| Confirm business need of specific account | C | C | I | **A/R** | I |
| Execute approved disable/revoke/deprovision | **A** | I | **R** | C | I |
| Assess effective access and test controls | C | I | C | I | **A/R** |
| Decide residual risk acceptance where allowed | C | C | C | **A/R** | C |
| Fix technical propagation/revocation failures | **A** | I | **R** | C | C |
| Approve reactivation by business need | C | C | R | **A** | C |

**This is an illustrative template**: real structures may separate business sponsors from risk owners; security policy owners may approve baselines; incident commanders hold containment authority during incidents. Never assume the IAM control owner can unilaterally **accept all residual risks**.

### Separating tasks from authority

- **IAM control owner:** maintains logic, source integrations, detection/revocation capability, and end-to-end evidence.
- **Application/platform owner:** disables, removes entitlements, and adjusts sessions/keys in their systems.
- **Business owner/sponsor:** confirms account or resource need; cannot bypass mandatory rules.
- **Risk owner:** receives residual risk reports; decides treatments/exceptions within authority.
- **Assessor/auditor:** reconciles requirements and evidence; assesses independently per risk.

## 26. Findings, exceptions, and risk acceptance

### Typical finding

> **FIND-IAC-03:** In inspection scope X, a vendor account had a contract end date prior to assessment time yet retained exam-access roles. The review workflow flagged the candidate yet never escalated after the sponsor failed to respond. Evidence includes contract state, role assignment, and workflow logs. Perform containment/revocation per policy, investigate post-end accesses, fix escalation, and retest.

**Never infer compromise** solely from lingering account rights; check access logs and context to evaluate actual events. However, out-of-policy access already stands as an independent finding.

### Exception record if allowed

| Field | Meaning |
| --- | --- |
| Exception ID / requirement | Which policy item is unmet. |
| Scope & account ID | Exact account, privilege, system, timeframe. |
| Rationale | Why access must remain despite inactivity. |
| Risk scenario & residual risk | Impact, likelihood, uncertainty, and acceptance tier. |
| Compensating controls | MFA, access bounds, JIT, audit/alerts, fitting owner reviews. |
| Approver | Authorized person/tier, never self-signed. |
| Effective/expiry | Approval timestamp, expiry, termination conditions. |
| Review & evidence | Compensating control evidence, reassessment triggers. |

Never convert `FAIL` to `PASS` because an exception exists. If an account must be revoked immediately per mandatory obligations, internal workflows cannot “accept” away that mandate.

## 27. Continuous assurance: what to monitor post-deployment?

One-time assessment is insufficient. Identity systems and user relationships shift constantly.

| Phase | Assurance activity | Evidence |
| --- | --- | --- |
| **Design** | Threat models and policies per account class, data sources, failure modes. | Scope/risk/design records. |
| **Implementation** | Verify discovery rules, IAM/SCIM workflows, permission scopes, reactivation. | Code/config reviews, tests. |
| **Pre-release** | Negative tests, exception handling, retry/failed propagation, false positives. | Test reports, policy/version, owner approvals. |
| **Post-deploy** | Reconcile identities and actual access states. | Effective-state evidence, sample checks. |
| **Operations** | Job/connector health, stale sources, overdue reviews, failed disables. | Metrics/alerts, runbook executions. |
| **Periodic review** | Reconfirm owners/sponsors, thresholds, break-glass readiness, third-party accounts. | Attestations, audit records. |
| **Incident/change** | Risk reassessment, containment, retesting post-error or IdP shift. | Incident/finding, change-impact reports. |

### Meaningful KPIs/KRIs

- **Account inventory coverage:** % of identity sources/accounts inventoried versus independent reconcilable sources.
- **Ownership coverage:** % of accounts with valid owners/sponsors, separating orphans.
- **Dormant candidates with timely review:** % handled within policy SLAs.
- **Overdue privileged/guest reviews:** count of overdue high-risk accounts.
- **Effective revocation coverage:** % of disablements verified across relevant access paths.
- **Failed propagation / retried actions:** count and age of failed or pending revocations.
- **Connector freshness:** % of telemetry sources meeting approved sync intervals.
- **Exception age/expiry:** overdue exceptions, missing approvers, missing compensating controls.
- **Unexpected use of disabled accounts:** token/key/session events showing potential bypass needing inquiry.
- **False-positive disable incidents:** mistaken lockouts disrupting exams/learning or ops.

**Never make “0 dormant accounts” the sole target**: it invites reckless deletion or log loss. What matters is **complete identification, justified handling, shrinking excess rights, and verified outcomes**.

### Triggers forcing reassessment

- Adding or changing IdP, SSO, SCIM provisioning, user sync, or student/HR lifecycle sources.
- Switching from local auth to external providers or changing last sign-in semantics.
- Adding new API key/token types, service accounts, CI runners, or cloud roles.
- Changing policies on learner leaves, guest sponsorship, account retention, or admin rights.
- Finding leavers still accessing, app IDORs, stale-token use, or credential breaches.
- Sensor/logging data loss or failing auth connectors.
- Automated disablements causing outages, false positives, or lost break-glass paths.
- Expiring exceptions, changing control owners, or shifting vendors or tenant boundaries.

## 28. Common mistakes and fixes

| Mistake | Why dangerous? | How to fix |
| --- | --- | --- |
| “No login 90 days, delete all accounts.” | Services, break-glass, learners on leave, and retention differ. | Classify accounts, review, and run staged revocations. |
| “`lastLogin = null` means definitely unused.” | May be newly created, SSO skipping local updates, or broken connectors. | Check creation dates, activity sources, telemetry health. |
| “Recent user login means old admin rights remain needed.” | Stale entitlements do not depend on logins. | Review roles/rights separately by business need. |
| “Disable in IdP revokes all privileges.” | Sessions, JWTs, cloud keys, and app-local access persist. | Reconcile effective access and token/key revocation. |
| “Machine accounts don’t log in so delete them.” | M2M uses tokens/keys; scheduled jobs run rarely. | Workload/key usage + owner/dependency reviews. |
| “Unused break-glass auto-locks.” | Can destroy recovery paths during outages. | Separate governed reviews/readiness drills/alerts. |
| “Leavers wait 90 days to disable.” | Offboarding is an urgent separate event. | Event-driven offboarding per SLA/policy. |
| “Provider has SOC 2 so guest accounts are clean.” | Customer tenant/guest access stays shared responsibility. | Shared-responsibility mapping and real tenant evidence. |
| “Disable API returned 200 so PASS.” | Propagation is async; tokens/keys may stay live. | Readbacks/negative tests, retries/escalations. |
| “Zero alerts on disabled accounts means zero use.” | Sensors lost coverage, rules disabled, or tokens unmonitored. | Test telemetry and synthetic alerts. |
| “Account exists so compromise occurred.” | Out-of-policy existence does not prove exploitation. | Separate entitlement findings from behavioral investigation. |
| “Account deleted so purge all learning data now.” | May violate retention or audit duties. | Separate identity lifecycle from data retention. |
| “Updating app DB status is enough.” | IdP, SaaS, roles, and sessions elsewhere may stay active. | Map sources of truth and downstream reconciliation. |
| “Auto re-enable when user emails.” | Email may be hijacked; old roles may be risky. | Verify identity, approve need, least privilege, audit. |

## 29. Scenario exercises and guided answers

### Scenario A – Newly created learner account

An account created two days ago has zero logins, `lastLoginAt = null`. A rule flags “null = dormant” and requests disablement.

**Question:** What went wrong?

**Hint:** Factor creation timestamp, invitation/enrollment state, telemetry sources, and approved never-used thresholds. Never lock unverified `null`s.

### Scenario B – Offboarded staff still logging in

HR confirms an instructor left yesterday, yet the IdP account stays active and was used this morning.

**Question:** Can we wait for inactivity thresholds?

**Hint:** No. Offboarding is a business event; execute per policy/SLA, assess post-effective-date accesses, check tokens, app roles, and incident response if needed.

### Scenario C – Job runs only at term end

A batch grading service account shows zero activity for three months, though docs state it runs at finals. Keys hold read/write on the exam-grade bucket.

**Question:** Should it be auto-disabled?

**Hint:** Never judge by time alone. Confirm owner, job schedule, least privilege, secret sources, and controlled tests; use staged revocation once retirement is confirmed.

### Scenario D – IdP disabled, JWT still accepted

An account is disabled in the IdP, yet an old access token keeps calling the submission-reading API until token expiry.

**Question:** How is the control assessed?

**Hint:** Compare against approved revocation criteria. If immediate blocking is required yet tokens still work, a gap exists; evaluate token TTLs, revocation/denylists or authorization freshness, session invalidation, and scoped retesting.

### Scenario E – Break-glass bulk-disabled

Automation sweeps inactive users at 90 days and disables recovery accounts after 120 days of non-use.

**Question:** Impact and remediation?

**Hint:** Risks losing recovery when normal IdP fails. Handle via incident/change control, verify recovery account readiness, separate policies, add guardrails, assign owners, and run negative classification tests.

### Scenario F – Sponsor departed

A vendor guest account remains active. The sponsor left, leaving no project confirmer; the account still logs in regularly.

**Question:** Is this dormant or orphaned?

**Hint:** Orphaned or missing valid sponsor despite recent activity. Verify contract and access, assign a new sponsor or revoke; never treat recent logins as authorization.

### Scenario G – Dashboard reports 100% handled

Dashboards show all candidates “disabled,” yet a SaaS connector stops at `DISABLE_REQUESTED` without reading back real status.

**Question:** Can we conclude PASS?

**Hint:** No. Separate submitted/accepted/effective/verified; inspect retries, user access, stale connectors, event logs, and log findings for unverified items.

### Scenario H – Learner returning from leave

A learner returns from leave, needing personal submission access without retaining old club-admin privileges.

**Question:** What is proper reactivation?

**Hint:** Verify identity, business need, grant least privilege for current courses/classes without restoring old roles; handle resets/MFA/sessions per policy and record audits.

## 30. Practice checklist and references

Before concluding unused-account controls satisfy **security assurance**, check:

1. **Scope:** covers IdP, app-local, cloud IAM, CI/CD, DB, SaaS, guest, human/service/break-glass?
2. **Identity:** stable IDs, account types, owners, sponsors, authorities, privilege tiers?
3. **Business need:** reconciled against HR, academic records, contracts, workload lifecycles?
4. **Activity:** interactive/non-interactive defined, observation windows, data lineage?
5. **Telemetry health:** connectors/logs complete, fresh, consistent, trustworthy?
6. **Risk:** classified privileges, data, exposure, authentication, and lockout impact?
7. **Policy:** thresholds and exceptions approved and differentiated by account type?
8. **Discovery:** candidate/never-used/orphan/stale entitlements identified with boundary tests?
9. **Review:** owners/sponsors perform attestations with deadlines, escalations, audits?
10. **Leavers:** event-driven offboarding separated from inactivity?
11. **Disable:** checked sources of truth and downstream identity states?
12. **Revocation:** verified sessions, tokens, access keys, groups, entitlements, app rights?
13. **Break-glass:** protected from mistaken bulk-disable; readiness drills and usage alerts?
14. **Service accounts:** checked dependencies, scheduled jobs, key usage, staged revocation, rollbacks?
15. **Reactivation:** identity verified and least privilege re-granted rather than mechanically restoring old roles?
16. **Data retention:** access deletion separated from record/audit retention and privacy protection?
17. **Evidence:** versions, timestamps, sources, scopes, reviewers, methods, effective-state outcomes?
18. **Findings:** propagation/telemetry flaws carry owners, remediation, retests, risk decisions?
19. **Monitoring:** alerts on stale connectors, overdue reviews, expired exceptions, post-disable use?
20. **Continuous:** triggers on changes to IdP/SCIM, apps, cloud, roles, providers, contracts, or threat models?

**Conclusion:** “Unused accounts” are an **access governance and identity lifecycle** problem, not deleting rows with old `lastLogin` values. Strong controls **identify the right accounts, verify ongoing need, revoke exact privileges, handle tokens/sessions/keys, verify outcomes, and preserve evidence**. For security assurance, value lies in **sound control design, real implementation, steady operations, and accountable risk decisions**.

### Directional references

- **NIST SP 800-53, Account Management (AC-2):** reference for account lifecycle requirements, creation/modification/disabling/monitoring, and accountability; verify **applicable versions and enhancements** if adopted into policy.
- **NIST SP 800-53, Least Privilege (AC-6) and Identification and Authentication family:** directional guidance for minimizing unneeded access and governing identities/authentication.
- **NIST SP 800-53A:** assessment methods examining controls via examine/interview/test and evidence.
- **NIST SP 800-37:** lifecycle risk management, continuous monitoring, and authorized decisions.
- **NIST Cybersecurity Framework (CSF):** asset governance, access control, identity protection, and risk monitoring outcomes; not a default list of inactivity timeouts.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security governance, identity/access management, joiner/mover/leaver, and operational accountability within an ISMS scope.
- **CIS Controls:** reference practices for account/privilege management, inventory, and access control per applicable version.
- **OWASP ASVS and Authentication Cheat Sheet:** authentication/session requirements, anti-bypass guidance, and testing support for local/SSO integrations.

Timeframes, SQL, Java, YAML, control IDs, and scenarios in this lesson are **pedagogical templates**, not proof a production system meets standards or claims of a legally binding universal threshold. When applying, reconcile organizational policies and obligations, assess real risks, assign owners, and **verify evidence in the exact target environment**.
