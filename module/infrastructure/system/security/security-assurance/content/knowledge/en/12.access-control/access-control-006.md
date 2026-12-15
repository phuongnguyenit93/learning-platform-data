# Permission review – Reviewing and recertifying access rights

## Learning objectives

After this lesson, you will be able to:

- Explain **permission review**, **access recertification**, **entitlement review**, and the difference between viewing a permission list and verifying **actual effective permissions**.
- Define the review scope: users, service accounts, groups, roles, resources, actions, tenants, administrative privileges, temporary access, and indirect access paths.
- Design the workflow **collect data → normalize permissions → reconcile need → decide retain/modify/revoke → execute → re-verify → archive evidence**.
- Apply **least privilege**, **need-to-know**, **separation of duties (SoD)**, and **joiner–mover–leaver (JML)** lifecycle rules to review outcomes.
- Schedule periodic and event-triggered reviews; resolve incomplete data, unsuitable approvers, ownerless permissions, or rights that cannot be revoked immediately.
- Build evidence records demonstrating control effectiveness within a **security assurance** program, linked to security requirements, tests, audits, findings, remediation, and residual risk assessments.
- Practice analyzing permissions in a multi-tenant Java/Spring Boot service and writing verification tests after permission changes.

## 1. What is permission review, and why is it more than viewing roles?

**Permission review** is the controlled evaluation of **which actions a subject should still be allowed to perform on which resources, under which conditions, at the given time and environment**. Outcomes must lead to an **accountable decision** and, where needed, a verifiable permission adjustment.

For example, an employee moves from operations to analytics. Previously they needed production configuration edit access; now they only need dashboard view rights. Permission review must identify direct/indirect grant paths, obtain authorized confirmation of the new need, revoke no-longer-valid rights, and verify that config edit rights **truly cease to be effective**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely “having a quarterly review process,” but **having reasonable evidence that the system meets security objectives**. Reviews connect risk analysis, requirements, and security controls to **real-world testing, audits, findings, remediation, and continuous security assurance**.

An access review can be **completed on schedule yet ineffective**: for example, a reviewer signs off the entire list unaware of implicit group rights, or asks to revoke yet old tokens remain accepted. Therefore, distinguish **activity completed**, **decision quality**, and **post-action permission outcome**.

### Terms to distinguish

| Term | Core question | Example |
| --- | --- | --- |
| **Identity / principal** | Who/what is granted access? | Employee, contractor, service account, workload identity |
| **Authentication** | How is the subject’s identity verified? | SSO/MFA login, workload token |
| **Authorization** | Is a specific action on a resource permitted? | User A may export report R belonging to tenant A |
| **Entitlement / permission** | Which right or capability is granted by policy? | `report:export`, object storage write access |
| **Role** | Group of permissions supporting a function or duty | `REPORT_VIEWER`, `REPORT_ADMIN` |
| **Direct grant** | Permission assigned directly to a principal | User granted access to a specific bucket |
| **Inherited / indirect access** | Rights arriving via groups, role hierarchies, federation, or delegation | User in group holding production deploy rights |
| **Effective permission** | Resulting actual rights after evaluating all policies, conditions, and precedence | User can read data during work hours in tenant A |
| **Provisioning / deprovisioning** | Granting or revoking access per request/event | Adding user to group; removing rights upon offboarding |
| **Permission review / recertification** | Re-evaluating whether existing rights remain appropriate | Owner decides to retain or revoke an existing grant |
| **Access request** | Requesting new or modified access | Requesting report view access for 30 days |
| **Access control test** | Testing whether allow/deny behavior works properly | User A is denied editing report B |

**Having a permission listed in IAM does not prove it is usable**, due to conditions, deny policies, sessions, tenant boundaries, or application authorization layers. Conversely, **having no direct grant** does not prove a user lacks access, because rights may be inherited or delegated.

## 2. Which objectives and risks does permission review protect?

Permission review is especially effective at curbing **privilege creep over time** and spotting mismatches between job roles and granted permissions.

| Risk scenario | Cause/condition | Potential consequence | Review objective |
| --- | --- | --- | --- |
| Transferred staff keeps production rights | JML fails to revoke all indirect grants | Config edits, data exposure, or out-of-duty transaction edits | Remove unneeded rights |
| Ended contractor keeps active account | Missing owner/expiry, multiple identities | Unauthorized access post-contract | Verify account lifecycle and expiries |
| Service account holds `storage:*` | Shared role or overly broad grant for deploy convenience | Huge blast radius if workload compromised | Scope down rights by resource/action |
| Staff both creates and approves payouts | Conflicting roles, missing SoD | Fraud or errors lacking independent check | Detect and resolve functional conflicts |
| User holds tenant-wide report read role | Role mapping ignores resource ownership | Access to other customers’ data | Reconcile object-level rights and tenant policies |
| Break-glass account keeps active session long-term | Emergency access unrevoked post-incident | Standing privileged path outside workflow | Review every grant and post-use state |
| Admin holds rights via nested groups | Reviewer sees direct rights only | Misses path to sensitive data | Discover all effective grant paths |

Yet review does not replace enforcement. Even legitimately retained permissions still require **authentication, per-request authorization, data protection, logging, and monitoring**. If an API suffers from *broken object level authorization*, a group-review campaign alone will not fix that bug.

### Design principles

- **Least privilege:** grant only needed rights across appropriate resources, actions, and durations.
- **Need-to-know:** access only information needed for assigned responsibilities, especially sensitive data.
- **Default deny:** never auto-grant extra permissions without valid allow rules; every exception follows policy.
- **Separation of duties:** duties enabling self-approval or abuse should not concentrate on one actor when risk demands segregation.
- **Time-bound access:** temporary privileges need expiry and revocation mechanisms once purpose ends.
- **Traceability:** granter/approver, justification, timestamp, scope, and outcome remain traceable.

“Fewer permissions” is not automatically better if it breaks critical business operations or forces account sharing. Decisions must align rights with **verified need** while managing availability and operational risk.

## 3. Scope of a permission review campaign

### 3.1. Principal types never to omit

1. **Employees:** IdP, application, database, cloud, and operational tool accounts.
2. **Contractors, vendors, and partners:** contract-tied rights, sponsors, end dates, tenants, and responsible teams.
3. **Admin/break-glass accounts:** special privileges, identity owners, grant durations, and usage trails.
4. **Service accounts/workload identities:** CI runners, Kubernetes service accounts, cloud roles, machine-to-machine tokens, and cron jobs.
5. **Shared or legacy technical accounts:** need accountability plans and retirement where traceability fails.
6. **External/federated identities:** access via SSO, group federation, multi-tenant customers, or inter-org trust.
7. **Non-human secrets:** API keys, app credentials, and certificates capable of representing another identity.

Never use the **HR roster** as the sole population: HR typically omits bot accounts, workloads, external accounts, or rights inherited via cloud federation.

### 3.2. Permission layers to assess

| Layer | Examples | Risk when inspecting only one layer |
| --- | --- | --- |
| IdP / directory | Groups, app assignments, SSO sessions | Misses local app roles |
| Cloud/IAM | Roles, policies, trust relationships, resource grants | Misses direct resource grants or delegations |
| Kubernetes / platform | ClusterRole/RoleBindings, namespaces, workload identities | Misses cross-namespace or cluster-admin rights |
| Application | `REPORT_VIEWER`, `EXPORT_ADMIN`, tenant policies | Misses rights inferred from business data/relations |
| Database / storage | Table roles, DB grants, object/bucket policies | Services with direct read paths bypass the app |
| CI/CD / source control | Repo pushes, release approvals, prod deploys | Non-prod paths can lead to production changes |
| Secret manager / KMS | Reading secrets, decrypting, policy edits, key rotation | Key read rights unlock multiple assets |
| SaaS / vendor | Workspace admins, data exports, API integrations | Rights outside central IAM go unreviewed |
| API tokens / sessions | Scopes, expiries, revocations, refresh tokens | Removing groups leaves old tokens active |

### 3.3. Selecting a sound, reproducible population

A campaign must specify:

- **As-of time:** snapshot point in time, plus how subsequent deltas are handled.
- **Asset scope:** which services, accounts, tenants, namespaces, databases, and environments.
- **Principal population:** identities holding direct or indirect rights to in-scope assets.
- **Entitlement population:** which permissions/actions, including resources and grant conditions.
- **Source data:** IdP, cloud IAM, app DBs, service catalogs, HR/vendor, secret registries, inventories.
- **Source of truth & discrepancies:** if HR marks offboarded while IdP remains active, how is it handled?
- **Owners:** who explains business need for entitlements, and who executes revocations?
- **Exclusions:** out-of-scope privilege types and who approved exclusions.

**Never treat an empty list as “no risky permissions”** before confirming collectors hold adequate read rights for the population. This is a common source of false assurance.

## 4. Effective permissions: what reviewers must truly understand

Effective permissions result from a **specific authorization mechanism**, not a universal group-summing formula across every product.

### 4.1. Granting paths

~~~mermaid
flowchart LR
    USER["User / workload"] --> DIRECT["Direct grant"]
    USER --> GROUP["Group / nested groups"]
    USER --> ROLE["Role / role hierarchy"]
    USER --> DELEGATE["Delegation / federation"]
    DIRECT --> ENGINE["Policy evaluation per entitlement source"]
    GROUP --> ENGINE
    ROLE --> ENGINE
    DELEGATE --> ENGINE
    RESOURCE["Resource policy / ACL / tenant"] --> ENGINE
    CONTEXT["Session, device, time, deny, conditions"] --> ENGINE
    ENGINE --> DECISION{"Effective allow / deny / unknown"}
    DECISION --> ASSET["Asset and action"]
~~~

**Example:** User A has no direct `EXPORT_REPORT` grant, yet belongs to `FinancePowerUsers`, which inherits `REPORT_ADMIN` carrying data export rights. Reports listing only direct grants miss this.

Conversely, a user holds `REPORT_ADMIN`, yet a resource policy denies exporting tenant B’s data. Never conclude the user can export tenant B solely from the role name. When certainty is needed, reviewers must **check effective policies, conditions, and actor/resource/action tests**.

### 4.2. RBAC, ABAC, and resource relationships

| Model | Common permission sources | Permission review questions |
| --- | --- | --- |
| **RBAC** | Roles → permissions; users/groups → roles | Who holds which roles, and have role permissions changed? |
| **ABAC** | Actor, resource, environment, and action attributes | Are attributes/policies accurate, or have policies over-widened? |
| **ReBAC / object relationship** | Ownership, membership, sharing, or delegation links | Is the user still an owner/member of the report or project? |
| **ACL / resource policy** | Grants attached directly to individual resources | Are there unneeded public or external grants? |
| **Cloud IAM policy evaluation** | Identity policies, resource policies, boundaries, denies, sessions, and platform conditions | Which rights apply under current config, and which evaluator/logic is needed? |

Some platforms enforce **explicit denies, permission boundaries, session constraints, contexts, or resource-based policies**. Never take the union `permission A ∪ permission B` and call it “effective permissions” when platforms apply complex precedence/conditions. Use platform-native effective-permission evaluators or behavioral testing, and document method limitations.

### 4.3. Can “unused permissions” be deleted automatically?

Last-used data helps prioritize, yet cannot drive automatic decisions alone:

- DR or break-glass accounts may be **rarely used yet vital during incidents**.
- Incomplete usage logs can mislead conclusions.
- Indirect usage via workloads or delegation may not credit the originating identity.
- Quarterly/annual tasks will not appear within a 30-day window.
- Permissions may persist only because HR records lagged behind an internal transfer.

Therefore, “unused for 90 days” should be a **review signal** per policy, not proof that rights must always be auto-revoked. Weigh owners, business duties, data reliability, and operational plans.

## 5. End-to-end permission review process

A credible campaign includes these phases and checkpoints.

### Step 1 — Define objectives and decision principles

Document control objectives, asset scope, risk tiers, priority permissions, reviewer authority, completion deadlines, exception criteria, and policy versions. Example: “All production customer-data read privileges must be confirmed by business owners and remain within duty scope, including indirect grants.”

### Step 2 — Capture snapshots from relevant sources

Extract data accurate to time, environment, and identity, covering:
- Active, locked, offboarded, or contract-ended identities.
- Direct grants, group memberships, nested groups, role inheritance.
- Resource policies, tenant/project rights, workload accounts.
- Grant/edit timestamps, approvers, original tickets.
- Usage telemetry and coverage limits.
- Special sessions/tokens able to sustain access post-revocation.

Snapshots need **IDs, timestamps, collectors, query/config versions, scopes, and counts**. Dumping CSVs without context is hard to reproduce and prone to omissions.

### Step 3 — Normalize identities and entitlements

One human may own multiple identities, technical accounts, or per-environment accounts; never merge solely by display name. Use **stable IDs** and verified owner links. Represent rights as **principal → action → resource → conditions → grant path** instead of “user has role A.”

Example review item:

~~~text
principal: uid-42
identity_owner: Business-Unit-X
environment: production
action: report:export
resource: tenant-A/reports/*
grant_path: idp-group:finance-leads -> application-role:REPORT_EXPORTER
grant_origin: CHG-0142
conditions: "only own-tenant reports"
last_verified_at: <TIMESTAMP>
~~~

### Step 4 — Assess risk and prioritize

Prioritize permissions that:
- Administer IAM, secrets, KMS, production, databases, and CI/CD.
- Allow exporting sensitive data, cross-tenant access, or public sharing.
- Stem from broad groups, wildcards, delegations, or ownerless accounts.
- Are expired, mismatched with current roles, violate SoD, or tie to incidents/findings.
- Could chain into multi-system attack paths.

Organizations may use internal risk scores, yet scores do not replace path and effective-policy analysis. A `READ_ONLY` role stays high-risk if it reads all customer records.

### Step 5 — Route decisions to authorized reviewers

Reviewers need **business context**, effective permission lists, people/resource owners, grant rationales, expiries, and usage status. Never dump thousands of cryptic role codes expecting “Approve all” in minutes.

Decisions should include:

| Decision | Meaning | Next step |
| --- | --- | --- |
| **RETAIN** | Access remains needed in current scope | Record rationale, reviewer, next review date |
| **REVOKE** | Need ended or unauthorized | Revoke along actual grant path; verify loss of access |
| **MODIFY** | Still needed but action/resource/time must tighten | Adjust rights, run positive/negative tests, re-review |
| **INVESTIGATE** | Unclear owner, grant path, purpose, or data gaps | Track as finding/unknown; gather evidence |
| **EXCEPTION** | Valid process justification to retain deviation temporarily | Authorized risk decision, compensating controls, expiry |
| **NOT_APPLICABLE** | Out of scope per clear rules | Document basis and exclusion approver |

**Never treat “reviewer silence” as “RETAIN”** unless policy explicitly defines that mechanism with proper safeguards. Sensitive rights require escalation upon non-response, not indefinite default renewal.

### Step 6 — Check SoD and conflicting privileges

Retaining two roles separately may look reasonable yet fail when combined:

| Permission 1 | Permission 2 | Combined risk |
| --- | --- | --- |
| Create new vendor | Approve payout to vendor | One actor can create and disburse funds unchecked |
| Write sensitive code | Self-approve and deploy to prod unchecked | Logic altered and shipped unreviewed |
| Create privileged IAM roles | Self-approve/grant roles to self | Unapproved privilege escalation |
| Modify log retention | Delete audit records in same system | Conceal own actions from investigation |

Depending on context, SoD may use **preventive policies**, **dual approval**, or **monitored detective controls**. When small teams must share duties, record risk decisions, compensating controls, and review deadlines rather than claiming conflicts vanished.

### Step 7 — Execute provisioning/revocation and track failures

IAM/platform/application teams apply edits via tickets, guarding against wrong actors, wrong assets, or wrong environments. Some rights require multi-layer removal: group memberships, local roles, DB grants, secrets/keys, persistent sessions, API tokens, or resource ACLs.

Work records must state:
- **Work item/change ID**, executor, and approval authority.
- Adjusted grant paths and timestamps.
- System errors or sync delays needing retries/escalation.
- Whether active tokens/sessions retain effect.
- Post-change positive/negative permission test evidence.

“Removed user from group” is insufficient if the app caches roles, tokens carry still-valid old claims, or direct grants remain.

### Step 8 — Re-verify effective permissions

This step separates permission review from a **signature-collection exercise**. After revoking or modifying:
1. Pull updated permission states from authoritative sources.
2. Inspect **remaining grant paths**, including other groups/roles.
3. Test behavior with **authorized test** accounts and resources.
4. Check cache, session/token, and propagation timing effects.
5. Confirm legitimate users can still perform necessary duties.
6. Record outcomes, environment, version, actors, and limitations.

A permission may vanish from a role table while a **direct grant** still permits access. Retests must prove the **true objective**: unauthorized actions are denied.

### Step 9 — Log findings, exceptions, and residual risk

Unremediated deviations, missing info, unclear owners, or failed tests must become findings/issues with risk assessments and owners. An approved exception permits interim operation yet **does not flip technical status from FAIL to PASS**.

### Step 10 — Review campaign quality and set triggers for next time

Reconcile starting/ending populations, post-snapshot new grants, executed-decision ratios, unverified revocations, ownerless grants, and privileged trends. Use insights to improve JML, provisioning, RBAC/ABAC policies, and automated checks.

~~~mermaid
flowchart TD
    A["Define scope, requirements, and reviewers"] --> B["Snapshot identities + grant paths + resources"]
    B --> C{"Data sources/population sufficiently reliable?"}
    C -- "No" --> U["INCONCLUSIVE / investigate missing data"]
    U --> B
    C -- "Yes" --> D["Determine effective permissions and risks"]
    D --> E["Reviewer: retain / modify / revoke / investigate"]
    E --> F["Execute changes along grant paths"]
    F --> G["Verify effective permissions and security behavior"]
    G --> H{"Results meet criteria?"}
    H -- "No" --> I["Finding, remediation, retest, risk decision"]
    I --> F
    H -- "Yes" --> J["Evidence, sign-off, owners, and review triggers"]
~~~

## 6. Reviewers: who should hold decision authority?

Not every IAM administrator knows whether **access remains needed by the business**. Conversely, business owners understand need yet may not grasp how wide technical roles reach. Both viewpoints must combine.

| Role | Responsibility | What not to assume |
| --- | --- | --- |
| **Resource/Data Owner** | Decides who needs which actions on data/assets and for how long | Knows every IAM grant path automatically |
| **Line Manager / Sponsor** | Confirms person’s current job role, contract, and duties fit | Holds authority to approve every sensitive entitlement |
| **IAM / Platform Owner** | Explains entitlements, effective policies, applies edits, collects evidence | Holds authority to accept business risk alone |
| **Application Owner / Tech Lead** | Explains business roles, object authorization, and integration paths | Reviewing one app role covers storage rights |
| **Security / AppSec / SOC** | Assesses risk, SoD, privileged access, and control effectiveness; aids detection | Confirms business need for every user alone |
| **Risk Owner / Approval Authority** | Decides treatment or residual risk acceptance per policy | An acceptance means access is safe |
| **Audit / Assessor** | Evaluates review completeness, effectiveness, evidence, and remediation | Signed checklists alone suffice for conclusions |

For highly sensitive privileges, check **conflicts of interest**: users must not self-approve their own access; sensitive-grant executors must not self-approve everything; unavoidable overlaps must be documented with compensating controls.

### Condensed RACI example

| Activity | Data Owner | Manager | IAM/Platform | Security | Assessor |
| --- | --- | --- | --- | --- | --- |
| Define required permissions | **A** | C | R/C | C | I |
| Confirm identity and need | C | **R/A** | C | I | I |
| Export and explain effective rights | C | I | **R/A** | C | I |
| Approve retain/revoke on assets | **R/A** | C | C | C | I |
| Execute revocations | I | I | **R/A** | C | I |
| Verify outcomes by risk | C | I | R | R/C | A when independence needed |

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. This is illustrative; organizations must assign **one accountable person/group per decision**, avoiding haphazardly merging roles with distinct approval authorities.

## 7. Review cadences and out-of-cycle triggers

No fixed “every permission reviewed every 90 days” schedule fits all organizations. Cadence must reflect actual requirements, risk levels, rate of change, assets, and obligations.

| Privilege group | Illustrative scheduling approach | Out-of-cycle triggers |
| --- | --- | --- |
| Routine internal app rights | Periodic review per risk plan and owner | Role transfer, duty change, data classification shift |
| Production privileged access | Tighter cadence per policy, change monitoring | Special privilege grant, incident, trust/policy edit, owner departure |
| Break-glass and JIT elevation | Review **every usage/grant**, plus lifecycle monitoring and periodic checks | Emergency use, prolonged session, revocation failure, ownerless |
| Service/workload identities | Periodic review plus on code, policy, dependency, or data-flow changes | CI runner privilege change, new bucket use, leaked secret |
| External/contractors | Contract-bound expiry; review on subject and asset changes | Contract end, sponsor change, new vendor access |
| Data exports / cross-tenant access | Review by sensitivity, major changes, and periodic schedule | New export endpoint, sharing, tenant boundary shift |
| SoD-sensitive roles | Review post-change and periodically; check conflicts | User gains conflicting role, approval workflow edit |

Key point: **periodic reviews do not replace JML event-driven deprovisioning**. When an employee leaves today, access should not wait until the next scheduled review if policy requires prompt removal.

### Review schedules and periods must specify

- Population cutoff date and reviewer time window.
- Decision due date, execution due date, and retest deadline.
- Calendar unit (calendar month, quarter, 90 days…) and timezone.
- Rule for handling new permissions granted between snapshot and sign-off.
- Escalation rules, backup reviewers, and overdue exception handling.
- Retention period for review outcomes and evidence per policy.

“Quarterly” does not automatically mean “strictly every 90 days” or “finished once reminder emails go out.”

## 8. Translating permission reviews into testable security requirements

A policy stating “all access must be reviewed” is too vague to evaluate. Write observable criteria.

| Requirement ID | Illustrative requirement | Check/evidence |
| --- | --- | --- |
| **REQ-PR-01** | Every principal with in-scope production rights enters review population, including indirect paths | Reconcile IdP, IAM, apps, service identities; check completeness |
| **REQ-PR-02** | Each entitlement has an authorized owner/reviewer and decisions carry rationale | Sample review records, authority mappings, sign-offs |
| **REQ-PR-03** | Unneeded privileges are revoked/scoped within approved SLAs | Tickets, policy/group diffs, execution timestamps |
| **REQ-PR-04** | Post-revocation, unauthorized access paths are blocked across verified scope | Negative actor/resource/action tests, session/token checks |
| **REQ-PR-05** | Special/break-glass access is bounded and reviewed after use | Elevation records, expiries, and audit trails |
| **REQ-PR-06** | SoD-sensitive roles create no unaddressed or unapproved conflicts | Rule matrices, conflict reviews, exceptions, risk decisions |
| **REQ-PR-07** | Each campaign preserves population snapshots, criteria versions, outcomes, and reviewers | Evidence registers, source snapshots, statuses |
| **REQ-PR-08** | Material role membership/policy edits trigger policy-based reassessment | Change events, tickets, alerts, and out-of-cycle reviews |

**Never substitute “100% of reviewers clicked Approved” for passing control evidence.** If reviewers lack info to understand entitlements, or 30 ownerless service accounts were dropped from the population, claiming “all access checked” misrepresents scope.

## 9. Practical example: accounts and permissions in a multi-tenant reporting system

### Architecture

The `report-service` application is written in Java/Spring Boot, using an IdP for tokens, application-level role mappings, and an export worker writing reports to object storage. Users belong to tenants A/B; customer support admins and service accounts generate CSVs.

~~~mermaid
flowchart LR
    U["User / Support / Service Account"] --> IDP["IdP / JWT / Groups"]
    IDP --> API["Spring Boot Report API"]
    API --> AUTH["Authorization: actor + tenant + resource"]
    AUTH --> DB[("Reports Database")]
    API --> Q["Export Queue"]
    Q --> W["Export Worker Identity"]
    W --> DB
    W --> ST[("Object Storage")]
    IAM["IAM / Role / Resource policy"] --> W
    AUD["Permission review + evidence"] -. "Assess IdP/App/IAM" .-> IDP
    AUD -. "Assess storage permissions" .-> IAM
~~~

### Illustrative review dataset

| Principal | Grant path | Actual rights to verify | Context | Proposed decision |
| --- | --- | --- | --- | --- |
| **U-01** | Group `TENANT_A_REPORT_VIEWER` | Read tenant A reports | Tenant A staff, still needs views | RETAIN if policy and scope verified |
| **U-02** | Group `SUPPORT_GLOBAL` → role `REPORT_ADMIN` | Export multi-tenant data | Transferred out of support team | REVOKE or MODIFY; check other tokens/roles |
| **SA-03** | Export worker cloud role | Read multiple buckets/datasets | Only serves per-tenant exports | MODIFY per least privilege, check effective rights |
| **U-04** | Direct grant `REPORT_EXPORTER` | Export tenant A | Contractor contract ended | REVOKE, check IdP and local grants |
| **BG-01** | Emergency admin | Edit configs, access system | Incident response only | Review expiry/process; do not auto-revoke if valid DR control |
| **U-05** | Nested group granting deploy rights | Deploy production | Manager thought U-05 only viewed logs | INVESTIGATE; clarify grant path and owner |

A `REPORT_ADMIN` grant does not prove the user can read reports across all tenants. Reviewers must inspect **effective authorization** in the app and storage. Conversely, if an API lacks object-level checks, revoking a risky role **does not fix the technical root cause**; open a separate finding and test authorization logic.

### Turning reviews into action chains

**For U-02**, the Data Owner decides cross-tenant export is no longer needed. IAM removes U-02 from the group; the app owner checks for leftover local roles; Ops checks active tokens/sessions and API paths; assessors use an authorized test account to verify `POST /api/reports/export` on tenant B test data is denied.

**For SA-03**, do not just keep it “because the worker needs to run.” Scope the IAM role to exact permitted buckets/prefixes/actions, check storage-layer limits, and test that the worker completes valid jobs while being denied out-of-scope reads.

### Consequence of incomplete reviews

Management might mark “all permissions certified,” yet U-02 retains a usable refresh token, or SA-03 still reads all buckets. If an attack path remains, **assurance claims remain unproven** despite signed review sheets. That is why post-revocation testing matters as much as keep/revoke decisions.

## 10. SQL example: pulling review data, never equating it to effective permissions

Suppose an app has tables `users`, `user_roles`, `roles`, `role_permissions`, and `permissions` in its own schema. The query below illustrates **direct role grants in app RBAC only**, excluding nested groups, role hierarchies, external IAM, deny policies, or tenant constraints.

~~~sql
-- Illustrative hypothetical schema; adapt to actual data model.
SELECT
    u.id AS principal_id,
    u.username,
    r.id AS role_id,
    r.code AS role_code,
    p.code AS permission_code,
    ur.granted_at,
    ur.grant_ticket_id
FROM users u
JOIN user_roles ur
    ON ur.user_id = u.id
JOIN roles r
    ON r.id = ur.role_id
JOIN role_permissions rp
    ON rp.role_id = r.id
JOIN permissions p
    ON p.id = rp.permission_id
WHERE u.status = 'ACTIVE'
ORDER BY u.id, r.code, p.code;
~~~

**This query is insufficient to conclude effective permissions** because:

- Rights via IdP groups, nested groups, federation, or local overrides may not reside in this database.
- A permission code does not describe resource owners/tenants or time conditions.
- Filtering only `ACTIVE` may omit locked accounts still holding tokens, grants, or needing proof of revocation.
- One permission may arrive via multiple roles; removing one role may not remove the permission.
- Storage/cloud policies can operate independently of app roles.
- The query shows a point-in-time snapshot, not all changes across the period.

Extracted data must be **protected**, classified, access-restricted, and retained appropriately. Never export secrets, raw credentials, or unneeded personal data into review documents.

## 11. Java 17 example: flagging grants for review

A review helper service can flag grants unobserved in usage for a long time or expired. This code **flags candidates for prioritized review**; it does not auto-revoke privileges or declare unused grants invalid.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PermissionReviewCandidate {
    public enum Flag {
        EXPIRED,
        NO_OWNER,
        STALE_USAGE,
        NEEDS_CONTEXT_REVIEW,
        NO_SIGNAL
    }

    public record Grant(
            String principalId,
            String resourceId,
            Instant expiresAt,
            Instant lastObservedUseAt,
            boolean ownerKnown,
            boolean usageTelemetryComplete) {}

    public static Flag classify(
            Grant grant, Clock clock, Duration inactivityThreshold) {
        Objects.requireNonNull(grant, "grant");
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(inactivityThreshold, "inactivityThreshold");

        if (inactivityThreshold.isZero() || inactivityThreshold.isNegative()) {
            throw new IllegalArgumentException("Threshold must be positive");
        }

        Instant now = clock.instant();
        if (grant.expiresAt() != null && !now.isBefore(grant.expiresAt())) {
            return Flag.EXPIRED;
        }
        if (!grant.ownerKnown()) {
            return Flag.NO_OWNER;
        }
        if (!grant.usageTelemetryComplete()) {
            return Flag.NEEDS_CONTEXT_REVIEW;
        }
        if (grant.lastObservedUseAt() == null) {
            return Flag.NEEDS_CONTEXT_REVIEW;
        }
        if (!grant.lastObservedUseAt().isAfter(now.minus(inactivityThreshold))) {
            return Flag.STALE_USAGE;
        }
        return Flag.NO_SIGNAL;
    }
}
~~~

Points to remember:

- `EXPIRED` here signals only **metadata expiry**, not proof that tokens/sessions lost access.
- `NO_OWNER` is a data/governance gap needing investigation; never assume the account creator is the owner without verification.
- `NEEDS_CONTEXT_REVIEW` prioritizes cases with incomplete telemetry; “no observed access” does not equal “unused.”
- `STALE_USAGE` does not justify auto-revoking break-glass or DR accounts.
- `NO_SIGNAL` does not prove a grant is valid, safe, or SoD-compliant. It merely states **no signal fired under these screening rules**.

Sample JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PermissionReviewCandidateTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);
    private final Duration threshold = Duration.ofDays(90);

    @Test
    void expiredGrantIsFlaggedAtBoundary() {
        var grant = new PermissionReviewCandidate.Grant(
                "u-01", "r-01",
                Instant.parse("2026-11-28T00:00:00Z"),
                Instant.parse("2026-11-27T00:00:00Z"),
                true, true);
        assertEquals(PermissionReviewCandidate.Flag.EXPIRED,
                PermissionReviewCandidate.classify(grant, clock, threshold));
    }

    @Test
    void missingUsageTelemetryIsNotProofOfInactivity() {
        var grant = new PermissionReviewCandidate.Grant(
                "u-01", "r-01", null, null, true, false);
        assertEquals(PermissionReviewCandidate.Flag.NEEDS_CONTEXT_REVIEW,
                PermissionReviewCandidate.classify(grant, clock, threshold));
    }

    @Test
    void oldObservedUseIsOnlyAReviewSignal() {
        var grant = new PermissionReviewCandidate.Grant(
                "u-01", "r-01", null,
                Instant.parse("2026-01-01T00:00:00Z"), true, true);
        assertEquals(PermissionReviewCandidate.Flag.STALE_USAGE,
                PermissionReviewCandidate.classify(grant, clock, threshold));
    }

    @Test
    void ownerMissingMustBeInvestigated() {
        var grant = new PermissionReviewCandidate.Grant(
                "u-01", "r-01", null,
                Instant.parse("2026-11-27T00:00:00Z"), false, true);
        assertEquals(PermissionReviewCandidate.Flag.NO_OWNER,
                PermissionReviewCandidate.classify(grant, clock, threshold));
    }
}
~~~

This candidate-screening logic is testable with sample data. It **does not replace** effective-policy evaluators, verify business correctness, confirm revocation outcomes, or approve permissions. Production jobs also need auditing, approvals, concurrency control, data protection, and exception handling.

## 12. Post-review testing: solid evidence versus signatures

An effective review campaign includes **acceptance tests** for newly revoked, narrowed, or critical entitlements.

| Test ID | Check | Expected outcome |
| --- | --- | --- |
| **PR-T01** | User A keeps role to view tenant A reports | Still views valid reports per policy |
| **PR-T02** | User A lacks tenant B export right | Tenant B export/download denied, zero data returned |
| **PR-T03** | User’s group revoked while old session/token remains | Post-revoke access obeys approved latency and revocation rules |
| **PR-T04** | Export permission persists via another nested group | Remaining grant path detected; do not report full revocation |
| **PR-T05** | Service account should read only bucket A | Reads A successfully; reading bucket B denied |
| **PR-T06** | Role conflict to create and approve same transaction | Policy blocks or triggers compensating controls as designed |
| **PR-T07** | Ended contractor holds old API token | Token can no longer invoke out-of-scope actions post-handling |
| **PR-T08** | Break-glass granted during incident then expired | Special access revoked/controlled with trails and approval |
| **PR-T09** | IAM snapshot missing permissions due to collector failure | Never mark PASS; report INCONCLUSIVE or FAIL per criteria |
| **PR-T10** | Rights modified right after review snapshot | Delta handling/event-triggered review runs or limitation noted |

### Checking authorization in Spring Boot

In a Spring Security app, `hasAuthority("REPORT_EXPORT")` protects **function-level** access. Final decisions also depend on **which tenant owns the report** and **the subject’s relationship to it**. Role reviews do not replace object-level checks.

Business example (assuming custom repositories and policy services):

~~~java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

@Service
public class ReportExportService {
    private final ReportRepository reports;
    private final ReportPolicy policy;

    public ReportExportService(ReportRepository reports, ReportPolicy policy) {
        this.reports = reports;
        this.policy = policy;
    }

    public byte[] export(Authentication actor, long reportId) {
        Report report = reports.findById(reportId)
                .orElseThrow(() -> new AccessDeniedException("Not allowed"));

        if (!policy.mayExport(actor, report)) {
            throw new AccessDeniedException("Not allowed");
        }

        // Returned payload is generated per policy;
        // never let client-supplied privileges drive this decision.
        return report.toCsv();
    }
}
~~~

This snippet assumes `ReportRepository`, `ReportPolicy`, and `Report` exist with matching signatures; **it is not standalone runnable code**. `ReportPolicy.mayExport` must enforce trusted policies (identity, role, tenant, owner, action, conditions), not just match a client-sent tenant header. When actors are revoked, ensure authorization decisions reflect effective state per design.

### Verifying off-app revocation paths

An API test returning 403 **does not prove** the user lost read access via databases, storage, backup APIs, CI runners, or secondary accounts. Assurance claims must state **exact scope**: “revoked export access via `report-api` and tested listed paths,” rather than “user cannot access any data” without checking the entire system.

## 13. Auditable permission review records and traceability

A record reading only “Reviewer = A, Status = Approved” lacks context. Audits must reconstruct **who held what rights, why needed, what was decided, and whether it was executed and verified**.

### From risk to evidence

~~~text
RISK-PR-01: Cross-tenant export rights linger after role transfer
    -> OBJ-CONF-01: Protect data confidentiality across tenants
    -> REQ-PR-03: Unneeded rights must be revoked on time
    -> CTRL-PR-01: Permission review and JML-driven revocation
    -> TEST-PR-01: Verify loss of access across roles/groups and export API
    -> EV-PR-01: Snapshot, decisions, IAM changes, negative tests, reviewer
    -> FIND-PR-01: Inherited path still allows export (if detected)
    -> RETEST-PR-01: Revoke remaining path, verify actual access
    -> RISK-REVIEW-01: Residual risk, exceptions, and next decision
~~~

### Campaign record YAML template

Values inside `<...>` are placeholders; this illustrative YAML **is not executed evidence**:

~~~yaml
campaign_id: PR-CAMPAIGN-001
control_id: CTRL-PR-01
module: SECURITY_SECURITY_ASSURANCE
title: "Production privileged and report-data access review"
environment: production
assessment_period:
  starts_at: "<ISO_8601_UTC>"
  ends_at: "<ISO_8601_UTC>"
as_of_time: "<SNAPSHOT_TIMESTAMP>"
owner: "<CONTROL_OWNER>"
risk_owner: "<AUTHORIZED_RISK_OWNER>"
scope:
  assets: ["report-api", "export-worker", "object-storage"]
  principals: ["human", "contractor", "workload", "break-glass"]
  entitlements: ["report:read", "report:export", "iam:admin"]
source_evidence:
  - system: "idp"
    snapshot_ref: "<IDP_GROUPS_AND_APP_ASSIGNMENTS>"
    completeness_check_ref: "<IDP_CONNECTOR_HEALTH>"
  - system: "application"
    snapshot_ref: "<ROLE_GRANTS_AND_TENANT_MAPPING>"
    completeness_check_ref: "<APP_POPULATION_VALIDATION>"
  - system: "cloud-iam"
    snapshot_ref: "<EFFECTIVE_POLICIES_AND_RESOURCE_PERMISSIONS>"
    completeness_check_ref: "<IAM_DISCOVERY_VALIDATION>"
population:
  principals_in_scope: "<COUNT>"
  entitlements_in_scope: "<COUNT>"
  exclusions: "<APPROVED_EXCLUSIONS>"
review_policy_version: "<APPROVED_VERSION>"
review_due_at: "<DUE_TIME>"
status: "<IN_PROGRESS_PASS_FAIL_INCONCLUSIVE_OVERDUE>"
decision_records_ref: "<PER_ENTITLEMENT_DECISIONS>"
remediation_records_ref: "<CHANGE_AND_REVOKE_TICKETS>"
verification_refs:
  - "<POST_REVOKE_POLICY_SNAPSHOT>"
  - "<NEGATIVE_AUTHORIZATION_TEST_REPORT>"
  - "<SESSION_TOKEN_REVOKE_VALIDATION>"
reviewer_signoff_ref: "<AUTHORIZED_REVIEWER_DECISION>"
findings: ["<OPEN_FINDING_IDS>"]
limitations: "<MISSING_SOURCES_OR_UNTESTED_PATHS>"
next_reassessment_trigger: "<DATE_CHANGE_OR_INCIDENT>"
~~~

### Per-grant decision record

~~~yaml
review_item_id: PR-ITEM-014
campaign_id: PR-CAMPAIGN-001
principal_id: "<STABLE_PRINCIPAL_ID>"
principal_type: human
identity_owner: "<CONFIRMED_MANAGER_OR_SPONSOR>"
resource_id: "tenant-A/reports"
action: "report:export"
grant_paths:
  - "<ROLE_GROUP_PATH_1>"
  - "<DIRECT_GRANT_OR_OTHER_PATH_IF_ANY>"
effective_permission_result: "<ALLOW_DENY_CONDITIONAL_UNKNOWN>"
business_justification: "<WHY_ACCESS_IS_NEEDED>"
risk_classification: "<APPROVED_RISK_CLASS>"
reviewer_id: "<AUTHORIZED_DATA_OWNER>"
reviewed_at: "<ISO_8601_UTC>"
decision: "<RETAIN_MODIFY_REVOKE_INVESTIGATE_EXCEPTION>"
decision_reason: "<EXPLICIT_RATIONALE>"
change_ticket: "<CHANGE_ID>"
implementation_result: "<APPLIED_FAILED_PENDING>"
post_change_verification: "<TEST_OR_POLICY_RESULT_ID>"
exception_ref: "<IF_APPROVED>"
outstanding_issue: "<FINDING_IF_ANY>"
next_review_trigger: "<DATE_OR_MATERIAL_CHANGE>"
~~~

Never store passwords, secrets, raw access tokens, or real report contents in YAML evidence. Store records with proper access controls, retention schedules, integrity controls, and change history.

### Three evidence layers

| Layer | Artifacts | What it cannot prove alone |
| --- | --- | --- |
| **Design evidence** | Review process, role catalog, SoD policy, schedule, and RACI | Does not prove reviews or revocations ran |
| **Execution evidence** | Population snapshots, decision records, sign-offs, tickets, and IAM changes | Does not prove post-change effective permissions |
| **Operating-effectiveness evidence** | Actual grants, negative tests, token/session checks, runtime policies, drift monitoring | Does not cover uninspected sources/paths or the future |

Conclusions need **timestamps, versions, environments, populations, reviewers, and limitations**. If a review covered 80% of accounts, state the missing 20%; never turn observed completion into “100% of the organization reviewed.”

## 14. Review outcomes and control statuses differ

| Status | Meaning | Reporting rule |
| --- | --- | --- |
| **PASS** | Sufficient in-scope evidence shows review and required actions met criteria | State population, period, and verification |
| **FAIL** | Wrong/unrevoked access found or review failed requirements | Finding, owner, deadline, and retest |
| **INCONCLUSIVE** | Missing source, owner, data, decision, or test scope to conclude | Never auto-mark PASS; investigate cause |
| **NOT_RUN** | Mandatory activity has not executed | Track schedule, escalate |
| **OVERDUE** | Missed approved review or remediation deadline | Report delay, assess gap impact |
| **EXCEPTION_APPROVED** | Approved deviation acceptance within defined scope/timeframe | Never alters technical FAIL/INCONCLUSIVE status |
| **REVOKE_PENDING** | Revocation decided yet execution unverified | Never report “access removed” |
| **REVOKED_VERIFIED** | Post-change tests confirm in-scope access is denied | Attach evidence, conditions, and time |

**Critical scenario:** reviewer decides `REVOKE` on Monday, IAM applies it Tuesday, yet tokens stay valid until Friday. For risks requiring prompt post-revoke blocking, this window is an **exposure gap** to assess. Never use decision sign-off dates as access-end dates without proof.

### Retain decisions also need verification

Even when reviewers select `RETAIN`, verify retained access neither exceeds need nor causes SoD conflicts. “Manager approved ADMIN role” does not prove ADMIN fits the asset and actions. Wildcard or global rights warrant explicit scope explanation and dedicated review.

## 15. Scenarios causing false assurance

### 15.1. Incomplete input data

An IAM collector loses permission to list nested groups and returns 0 members. Dashboards display “No privileged rights pending review.” Proper handling: check **connector health, expected counts, population deltas, query permissions, and independent sources**; mark INCONCLUSIVE or FAIL per criteria rather than assuming zero risk.

### 15.2. Indirect granting paths

Review removes `REPORT_EXPORTER` role from a user who remains in group `FINANCE_POWER` holding the same action. Never mark `REVOKED_VERIFIED` until checking **every grant path**.

### 15.3. Lingering credentials and sessions

An app uses JWTs carrying roles in claims. If a directory role is removed while the app honors old access tokens until expiry, reviews must account for **revocation/session models**, propagation latency, and countermeasures when risk demands rapid cutoff. Never assume an IdP edit invalidates all issued tokens simultaneously.

### 15.4. Ownerless service accounts

A service account named `integration-temp` has queried live data for months with no confirmed owner. Investigate actual workloads and dependencies; tighten privileges or isolate per risk decisions. **Never blindly delete** credentials that could cause severe outages, yet never keep them forever out of fear either.

### 15.5. Self-approval or bulk approval

If privileged holders can click “Approve all” for themselves, SoD and independence collapse. If record counts are too high for real scrutiny, improve **entitlement descriptions, business grouping, automated rule checks, risk tiering, and sound sampling**—never turn clicking into control proof.

## 16. Finding and remediation management

A permission review finding needs at least: ID, principal, resource/action, grant path, environment, risk scenario, owner, observed behavior, violated rule, discovery date, remediation due date, risk decision, and post-fix verification criteria.

Example workflow:

~~~mermaid
flowchart TD
    A["Finding: unneeded grant or SoD violation"] --> B["Confirm owner, blast radius, and effective rights"]
    B --> C["Assess risk, priority, and mitigation plan"]
    C --> D["Approve change/revoke or exception"]
    D --> E["Execute across all relevant grant paths"]
    E --> F["Verify effective permissions + API/storage behavior"]
    F --> G{"Results meet criteria?"}
    G -- "No" --> H["Keep finding open, remediate more, retest"]
    H --> E
    G -- "Yes" --> I["Archive evidence, reviewer signoff, residual risk"]
    I --> J["Close finding with basis, update review triggers"]
~~~

When signs suggest unauthorized usage, coordinate revocation with **incident response** to preserve evidence and determine impact scope. A `REVOKE` ticket does not replace abuse investigation if logs show prior data downloads.

### Comparing three distinct decisions

- **Revoke/modify entitlement:** alters the technical permission state.
- **Accept residual risk:** governance decision for remaining risk within authority.
- **Close finding:** concludes closure criteria are met by evidence, or handled appropriately per policy.

Never use “exception exists” to automatically mark a non-compliant permission as “fixed.”

## 17. Continuous permission review in development and operations

Permission reviews must not operate detached from releases and daily operations. Changes invalidating prior results include:

| Trigger | What to reassess | Evidence |
| --- | --- | --- |
| Joiner / mover / leaver | Newly granted, changed, or revoked rights per duty | HR/sponsor events, IAM changes, verification |
| New role or expanded role permissions | Who gained indirect rights; any new conflicts? | Role diffs, group memberships, permission tests |
| New API/export route or action | Did old roles automatically inherit the new action? | API contracts, policy mappings, negative tests |
| Tenant/resource ownership changes | Do users stay inside tenant boundaries? | Relationship/ACL data, authorization tests |
| IAM trust, federation, or CI/CD edits | Cross-env rights, shared credentials, or deploy rights? | IAM snapshots, effective permission tests |
| Secret/token leak or session compromise | Revoke/rotate, privilege scope, and usage investigation | Incident timelines, revoke/rotation logs |
| Admin/break-glass elevation | Right person/duration, logged and post-reviewed? | JIT grants, expiries, privileged events |
| Audit finding or control FAIL | Broaden review beyond discovered item, fix, and retest | Finding IDs, changes, verification |
| Data classification or obligation changes | Tighten rights on more sensitive assets? | Data owner reviews, updated policies |
| Periodic per risk plan | Source data complete; rights still needed? | Full/differential snapshots, sign-offs, exceptions |

A **scheduled access certification** should pair with **continuous change monitoring** and **event-driven deprovisioning**; checking only once a quarter lets mis-provisioned access linger for weeks.

### Metrics to track without misinterpreting

| Metric | Useful for measuring | Does not prove |
| --- | --- | --- |
| **Review completion rate** | Share of records decided on time | Effective rights are all appropriate |
| **Population coverage** | Share of principals/entitlements with data and owners | No hidden rights outside catalog |
| **Revoke verification rate** | Share of revocations verified for actual effect | Retained permissions are all safe |
| **Time to revoke** | Delay from trigger/decision to effective removal | No lingering out-of-scope tokens/sessions |
| **Orphan/unknown-owner access** | Rights lacking accountable owners | All other grants are justified |
| **Overdue privileged/SoD exceptions** | Deviations needing escalation | Low exception count means low risk |
| **Evidence freshness** | Whether evidence matches current state | Fresh evidence equals PASS |
| **Grant path visibility** | Traceability of direct/inherited/delegated rights | Soundness of business decisions |

Never set a KPI to “revoke as many rights as possible.” That disrupts work and pushes users to share accounts. Aim for **right people, right tasks, right resources, right time, and proven evidence**—not maximizing closed tickets.

## 18. Practical exercise: multi-tenant production review campaign

**Context:** an organization runs a Spring Boot API managing customer orders and reports. During review, it finds:

- **U-100:** an employee moved to Sales yet stays in `FINANCE_ADMIN`, granting full report export.
- **U-101:** a contractor’s contract ended three weeks ago; IdP account is disabled yet prior API tokens remain unverified for expiry.
- **SA-200:** a CSV export worker holds read rights across multiple out-of-duty buckets.
- **U-102:** user needs tenant A reports, yet `REPORT_VIEWER` permits queries without verifying the right tenant.
- **BG-01:** break-glass account unused for six months, still needed for approved recovery plans.
- **Collector:** review tool exports only direct app roles; lacks nested group or IAM resource policy data.

### Tasks

1. Write a **risk scenario** for each issue detailing asset, actor, privilege path, and consequence.
2. Identify **missing population** and explain why “100% reviewed” cannot be signed off.
3. Classify **RETAIN, REVOKE, MODIFY, INVESTIGATE, or EXCEPTION** for the grants and explain who holds decision authority.
4. Design at least **six tests** covering effective access, cross-tenant, tokens/sessions, bucket permissions, nested groups, and break-glass.
5. Propose **event-triggered and periodic review checkpoints** for user access, privileged access, and service accounts.
6. Structure pre- and post-remediation audit evidence, including snapshots, decisions, changes, retests, limitations, and reviewers.
7. If ops cannot immediately revoke SA-200’s bucket rights, specify exception/compensating control requirements and residual risk reporting.

### Sample solution guide

| Case | Guided decision | Key evidence |
| --- | --- | --- |
| **U-100** | REVOKE/MODIFY unneeded access; inspect other indirect groups | Owner review, group removal, negative export test |
| **U-101** | INVESTIGATE/REVOKE lingering access and tokens; assess incident risk if abused | IdP/session/token checks, API negative tests, revoke logs |
| **SA-200** | MODIFY to needed privileges; map dependencies before changing | Effective IAM policy, allow/deny bucket tests, deployment |
| **U-102** | Separate **broken object-level authorization** finding from role review; fix code/policy and retest | Cross-tenant negative tests, PR, runtime deployment |
| **BG-01** | Do not delete merely for low use; confirm owner, process/expiry, and necessity | DR/runbook approval, grant/revoke drills, emergency-use audits |
| **Collector** | INCONCLUSIVE for full effectiveness claims; add group/IAM sources and completeness checks | Connector health, inventory cross-checks, source snapshots |

**SA-200 handling note:** if keeping broad access temporarily, identify affected assets, extra safeguards (e.g., network/tenant isolation, access monitoring), how they are tested, authorized approver, expiry, and remediation plan. **Actual privileges remain broad**; never mark least privilege PASS merely because an exception exists.

### Advanced question

A user’s `REPORT_ADMIN` role is revoked in the IdP. The user can still download reports because a worker-generated download URL remains valid. Is this a **permission review**, **authorization**, **session/token lifecycle**, or **storage access** issue?

**Guidance:** it can span **multiple layers simultaneously**. Review detects and requests entitlement revocation; authorization and storage URL mechanisms govern use of issued download paths; TTL and revocation policies dictate remaining exposure. Remediation must cover the full harm path and technical obligations, not only removing an IdP role.

## 19. Common mistakes

| Misconception | Why dangerous? | Proper practice |
| --- | --- | --- |
| “Review sign-off means access is safe.” | Rights may not yet be revoked or tested | Track decisions through actual state and retest |
| “Inspecting direct roles is enough.” | Misses nested groups, policies, delegations, and local grants | Map effective grant paths and check completeness |
| “Disabling an offboarded user voids all tokens.” | Tokens/sessions and service credentials have separate lifecycles | Verify real usability against approved revocation mechanisms |
| “Permissions unused for 90 days must be deleted.” | DR and break-glass are rarely used; usage logs may have gaps | Treat as review signal; verify business need |
| “Fast Approve All hits 100% KPI.” | Contextless decisions overlook risky grants | Supply entitlement meaning, risk, and authorized owners |
| “READ_ONLY role name guarantees low risk.” | May read all sensitive data | Evaluate resources/actions/tenants and blast radius |
| “IAM policy says Allow so access works.” | Denies/boundaries/contexts and app policies alter outcomes | Use platform evaluation semantics and test |
| “Removing one group removes all access.” | Multiple grant paths and secondary accounts may exist | Check effective permissions post-change |
| “Valid retained rights need no app tests.” | Broken authorization can bypass permissions entirely | Run negative tests by actor, resource, and action |
| “Zero risky accounts in scan means none exist.” | Collector lacked rights or failed empty | Reconcile sources and health; use INCONCLUSIVE |
| “Approved exception means least privilege passes.” | Acceptance is risk governance, not changed permissions | Track gap status and residual risk separately |
| “Quarterly review replaces JML.” | Leavers/movers need event-driven handling | Pair event-driven deprovisioning with periodic reviews |
| “Revoke ticket Done closes the finding.” | Tokens, IAM sync, and storage ACLs may stay open | Actual-state verification and full-scope testing |
| “One review lasts forever.” | Staff, roles, data, APIs, and environments constantly change | Event-driven reassessment, schedules, and audit trails |

## Key takeaways

- **Permission review is evidence-backed evaluation and recertification of access**, not collecting signatures or exporting role lists.
- Look across **principal → grant path → action → resource → conditions → effective access**, including nested groups, service accounts, cloud resource policies, sessions, and object-level grants.
- The right workflow is **complete population → suitable reviewers → decisions → execution → actual-state verification → archived evidence**.
- **Least privilege and SoD** must be evaluated for both individual permissions and combinations, especially in production, privileged accounts, and cross-tenant rights.
- A **REVOKE decision is not REVOKED_VERIFIED**; actual post-change outcomes allow scoped conclusions.
- When source data is missing or owners are unclear, mark **INCONCLUSIVE/FAIL per criteria**—never default to PASS or drop items from the population.
- Permission review sits in the security assurance chain **risk → requirement → control → test → evidence → finding → remediation/retest**, with schedules, event triggers, owners, accountability, and clear risk decisions.
