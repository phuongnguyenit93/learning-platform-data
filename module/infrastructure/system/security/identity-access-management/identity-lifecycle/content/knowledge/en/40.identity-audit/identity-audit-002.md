# Audit Scope in IAM: Defining the Scope for Identity Lifecycle and Access Audits

## 1. What Is Audit Scope?

**Audit scope** in **Identity and Access Management (IAM)** is the set of **subjects, systems, activities, controls, evidence data, time period, and organizational boundaries** included in an audit or a structured monitoring program. It clearly answers: **what is being audited, where, for whom, during which period, against which criteria, and what lies out of scope**.

For example, a request to "audit Q4 access rights" is not clear enough. An audit scope can be written more specifically:

> Review all production access rights to the payment application belonging to org-a during the defined period, covering employees, contractors, guests, service accounts, OAuth clients, local accounts, and privileged access; inspect Joiner–Mover–Leaver events, requests/approvals, provisioning/deprovisioning, SoD, recertification, related tokens/credentials, along with evidence of effective access and overdue revocation cases.

This scope still needs to specify **start/end dates, target systems, data sources, control owners, testing methods, exception handling, and evidence limitations**.

**Audit scope does not mean collecting all logs.** A program that ingests terabytes of logs yet fails to examine **local accounts, implicit permissions from nested groups, still-valid JWTs, or ownerless service principals** can still miss serious IAM risks.

In the **Security — Identity Access Management — Identity Lifecycle** module, audit scope must be framed within the **Joiner–Mover–Leaver (JML)** model, connecting **HRIS/sponsorship sources, IAM/IGA, IdP/SSO/MFA, SCIM, RBAC/ABAC/PBAC, service/workload identities, privileged access, tokens, auditing, and reducing residual access**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **audit scope**, audit objective, audit criteria, audit log, access review, and reconciliation.
2. Define populations of **human, non-human, device, privileged, guest, and delegated identities**.
3. Select systems, tenants, resources, timeframes, and critical control points based on risk.
4. Analyze **expected, assigned, effective, and used access** along with evidence quality.
5. Link JML events, requests/approvals, SoD, recertification, tokens/credentials, and deprovisioning.
6. Build a source inventory, control matrix, evidence contract, sampling strategy, and traceability.
7. Detect **coverage gaps**, unverifiable data, and conclusion boundaries.
8. Plan audits, write findings, track remediation, and verify that access is blocked at target systems.

## 2. Audit Objectives Determine Scope

An audit should not start with "let's export all IdP data." First, define the **audit objective** and **audit criteria**.

| Objective | Primary Question | Example Evidence |
| --- | --- | --- |
| **Identity completeness** | Do all accounts have valid subjects and entitlement sources? | HRIS, directory, account inventory, correlation |
| **Joiner control** | Are accounts and entitlements provisioned after proper verification/approval? | Joiner events, role approvals, target state |
| **Mover control** | Are old permissions removed when duties change? | Assignment deltas, revoke records, negative tests |
| **Leaver control** | Is access cut off on time upon departure? | Termination events, token/session revokes, target Deny |
| **Least privilege** | Does current access exceed actual need? | Role/ACL, access model, resource owners |
| **SoD** | Can one person complete a sensitive transaction chain alone? | Static roles, transaction actors, approval logs |
| **Privileged access** | Who has admin rights, for how long, and how is it used? | PAM/JIT sessions, permissions, target audits |
| **Non-human identity governance** | Do bots/service principals have valid owners, permissions, and credentials? | Service catalog, vault, CI/CD, cloud IAM |
| **Access recertification** | Do reviewers have proper authority and is remediation actually completed? | Review decisions, evidence, target readback |
| **Audit reliability** | Are logs and evidence sufficient, authentic, and tamper-resistant? | Pipeline health, integrity, retention, gap metrics |

An audit may cover multiple objectives, but must **explicitly list each control objective** to avoid overly broad conclusions. Auditing **Leaver compliance** does not automatically prove **MFA effectiveness** or **SoD in payment transactions** if those conditions have not been tested.

## 3. How Audit Scope Differs from Logging, Access Review, and Monitoring

| Concept | Role | Conclusion Level |
| --- | --- | --- |
| **Audit scope** | Defines boundaries of subjects, time, criteria, evidence | States what can be tested and concluded |
| **Audit logging** | Records events with timestamp, actor, and result | Is an evidence source, not itself a conclusion |
| **Access review/recertification** | Owners confirm retention/revocation of access | An activity/control within the audit scope |
| **Account reconciliation** | Compares expected vs. assigned/observed target rights | Detects drift, supports proving remediation |
| **Security monitoring/SIEM** | Detects anomalous signals in near real time | Provides alerts/cases and investigation points |
| **Internal audit/assurance** | Evaluates control design and effectiveness against criteria | States findings, limitations, and recommendations |
| **Risk assessment** | Evaluates likelihood/impact of risks | Helps prioritize audit scope, does not replace testing |

For example, **a reviewer clicking REVOKE** does not prove a role was removed. **SCIM returning HTTP 200** does not prove JWTs/PATs were invalidated. **SIEM having no alerts** does not prove the system has no residual access.

To go from audit scope to reliable conclusions, one must **control evidence sources, verify execution, and recognize observability limits**.

## 4. Dimensions That Must Be Specified When Defining Scope

| Scope Dimension | Question to Lock Down | Example |
| --- | --- | --- |
| **Organization/tenant** | Which legal entities, tenants, environments? | org-a production, excluding lab org-b |
| **Identity population** | Which types of principals? | Employee, contractor, guest, service principal |
| **Account systems** | Which IdP, cloud, SaaS, DB, local OS? | IdP-A, ERP-SaaS, billing DB |
| **Resource/action** | Which permissions and resources? | READ/WRITE/ADMIN on payment API |
| **Lifecycle events** | Joiner/Mover/Leaver, expiry, disable, transfer? | Termination and role removal |
| **Control activities** | Approval, MFA, SoD, review, logging? | Four-eyes approval, quarterly recertification |
| **Credential/token** | Which keys, tokens, sessions are involved? | OAuth grants, PAT, mTLS certificates |
| **Time window** | Audit period and effective cutoffs? | Oct 1–Dec 31 in specified timezone |
| **Evidence sources** | Where is the data, who has authority? | HRIS events, target ACL, PAM audit |
| **Risk/materiality** | Which assets/conditions take priority? | Production, finance, sensitive data |
| **Execution method** | Full population or sampling? | 100% Leavers with admin, sample common roles |
| **Exclusions/limitations** | What is not evaluated and why? | Legacy SaaS does not support session readback |

**Scope must have a version, owner, and approver.** When adding a major application mid-period or changing an authoritative source, record change control instead of silently altering the denominator of results.

## 5. Scope by Entity: Identity, Account, Person, and Relation

One person can have multiple accounts across multiple systems; one account does not necessarily map one-to-one to one person. Therefore, **identity population** cannot be defined solely by the user count in an IdP.

| Entity | Meaning | Typical Audit Check |
| --- | --- | --- |
| **Person** | Identified human subject | Deduplication and verified identity |
| **Employment relation** | Specific relationship with organization/project | Start/endAt, sponsor, organization, role basis |
| **IAM identity** | Logical identifier in IAM | Correlation, lifecycle state |
| **IdP account** | Principal at the identity provider | Authentication, MFA, group membership |
| **Target account** | User in SaaS/DB/local OS | Local role, direct ACL, target active state |
| **Delegated account** | Permissions delegated by someone within a scope | Delegation chain, expiry, approver |
| **Shared/technical account** | Shared account or account for automation | Accountable owner, session actor attribution |

For example, an employee has account **lan@org-a** and administrative account **lan-admin@org-a**. A scope counting only "users with email in HRIS" easily misses the related admin account. Conversely, two accounts with the same display name may not be the same person if **issuer/tenant** differs.

**Linkage must be checked using stable IDs, source authority, and confidence.** Uncertain identity correlation must be marked **UNKNOWN/UNVERIFIED**, not merged automatically to make reports look complete.

## 6. Scope by Subject Type: Human and Non-Human

| Population | Example | Easily Missed Risks |
| --- | --- | --- |
| **Employee** | Full-time staff | Role accumulation after Mover |
| **Contractor** | Contracted worker | Sponsor/contract expired but access remains |
| **Guest/external partner** | Collaborator from another tenant | Guest accounts/tokens not reviewed |
| **Intern/temporary staff** | Short-term personnel | Access endAt not enforced |
| **Privileged human account** | Admin/superuser | Indirect permissions, privileged sessions, and SoD |
| **Service account** | svc-report-exporter | Former owner Leaver, static secret |
| **Service principal/OAuth client** | M2M integration | Client credentials, overly broad scope/trust |
| **Managed/workload identity** | VM, Kubernetes pod, CI/CD job | Cloud roles and workload federation |
| **Device identity** | Laptop, IoT gateway | Cert/device trust remaining after device loss |
| **Emergency/break-glass identity** | Recovery administrator | Exceptions, insufficient audit, standing privilege |

**Do not assume SCIM User/Group is the entire identity universe.** Many cloud service principals, PATs, database accounts, and appliance identities do not go through SCIM.

If an audit focuses solely on employee identities, explicitly state that **NHI/guest/device identities are out of scope** rather than claiming the organization audited all access rights.

## 7. Identifying Authoritative Source Systems

Audit accuracy depends on **who is the source of truth for which field**:

| Information | Common Authority | Should Not Be Inferred From |
| --- | --- | --- |
| **Active employee** | HRIS or authorized HR source | Latest IdP activity |
| **Contractor/guest sponsor** | Contract registry, sponsor workflow | Guest having logged in successfully |
| **Job/organization assignment** | HRIS/project authority | Remaining old IdP groups |
| **Service owner** | Governed service catalog/CMDB | Latest key creator |
| **Principal/credential status** | Cloud IAM, vault, CA/PKI, issuer | Logs from an unrelated API |
| **Role/ACL at target** | SaaS, DB, cloud resource | Approval in IGA |
| **Token validity** | Issuer + resource server per contract | Decoding JWT payload alone |
| **Device posture** | Authoritative MDM/attestation verifier | Client self-asserted header compliant=true |
| **Session/action result** | App/API/PAM/resource server | Portal approval alone |

**A source may be authoritative for one attribute yet not the entire identity state.** For instance, HRIS determines the Leaver date, IdP determines account disabled, and the resource server determines whether old tokens are actually rejected.

Establish **source owner, collection method, extractedAt, sourceVersion, coverage, and expected update latency** for each source.

## 8. Scope by Joiner–Mover–Leaver

Each JML phase has **different control objectives and trails**:

| Phase | Minimum Audit Scope to Consider | Example Finding |
| --- | --- | --- |
| **Joiner** | Source verification, startAt, account creation, birthright roles, approvals, MFA enrollment | Production access granted before start date |
| **Mover** | Role/assignment delta, old-role revoke, new-role approval, target reconciliation | Person moving Atlas → Nova still holds AtlasAdmin |
| **Leaver** | Termination effectiveAt, user disable, group/role/ACL revoke, session/token/PAT handling | JWT/PAT still ALLOW after cutoff |
| **Rejoiner** | Account reactivation, identity match, old credentials/roles | Restoring old roles no longer valid |
| **Concurrent relations** | One person has multiple valid relationships | Accidentally deleting org-b rights when Leaver org-a |

**JML audits must verify effective permissions**, not just signed tickets. Events may arrive late or out of order; scope must include **replay/regrant and status readback**.

### Key Question

An employee who is a Leaver on time in HRIS and disabled in IdP may still possess a **local SaaS account, OAuth refresh grant, or offline-validated access token**. An audit scope covering only HRIS and IdP is insufficient to conclude "all access has been revoked".

## 9. Joiner: Audit Scope for Initial Identity and Access Provisioning

For Joiners, the audit should inspect:

1. **Originating source:** Is the HRIS/contractor system or sponsor workflow trustworthy?
2. **Identity proofing:** Was the person verified and duplicate identities avoided?
3. **Account provisioning:** By which actor and when was the account created at IdP/target?
4. **Birthright mapping:** Were permissions calculated accurately per organization/job/role policy?
5. **Access request:** Do sensitive permissions have approval from an authorized approver?
6. **SoD and least privilege:** Are there toxic combinations immediately upon provisioning?
7. **MFA/SSO:** Is onboarding assurance required according to the resource?
8. **Effective date:** Were usable roles avoided prior to startAt?
9. **Reconciliation:** Do target roles/ACLs match approved entitlements?
10. **Audit evidence:** Are eventId, sourceVersion, and target readback present?

**Do not assume "account created" means "access was provisioned properly".** An account may exist prior to the start date for device setup while still needing privileged/data access blocked until the policy date.

## 10. Mover: Audit Scope for Changes in Access and Responsibilities

Mover is where **residual access** commonly arises because systems only add new roles without removing old ones.

Example:

~~~text
Before Mover: Atlas ReportEditor, FinanceInvoiceCreator
After Mover expected: Nova ReportViewer

Audit targets:
    Old project role Atlas: REVOKED?
    FinanceInvoiceCreator: REVOKED?
    NovaViewer: APPROVED and correctly scoped?
    Local SaaS roles: UPDATED?
    OAuth/PAT scopes: STILL VALID?
    Resource API old action: DENY?
~~~

Scope should include **temporary transfers, dual-hatting, and rollbacks**. An overlap window may be acceptable if it has approval/risk controls and an end date; do not automatically classify every overlap as a violation, nor leave overlaps open-ended.

Controls to test include **source events, role deltas, workflow approvals, provisioning, session/cache propagation, and effective permissions**.

## 11. Leaver: Audit Scope for Provable Revocation

A full Leaver audit goes beyond comparing:

~~~text
HRIS termination = TRUE
IdP disabled = TRUE
~~~

Instead, it must check:

| Layer | Evidence |
| --- | --- |
| **Leaver source** | employmentRelationId, effectiveAt, reason category |
| **IAM/IGA** | Deprovision plan and entitlement delta |
| **IdP/SSO** | Account/session/grant state |
| **SCIM/SaaS** | Target account, group, role, and direct ACL |
| **OAuth/token** | Refresh grant, non-expired access tokens, and revocation policy |
| **PAM/JIT** | Privileged leases, elevated sessions, break-glass rights |
| **Device/credential** | PAT, SSH keys, certs, local users, device trust within scope |
| **NHI ownership** | Which bots/services were previously owned by that person |
| **Target enforcement** | Negative access tests within audit scope |

**Termination time at the source differs from execution time at the target.** Calculate **time-to-disable, time-to-revoke, and time-to-verified-deny** separately.

**SCIM active=false, HTTP 200, or an IGA ticket CLOSED does not prove all APIs reject old tokens.** If the target does not support reading tokens/sessions, the audit must note the limitation and compensating controls based on risk.

## 12. Rejoiners, Duplicate Accounts, and Concurrent Relationships

One person can leave and return, hold two concurrent contracts, or change names/emails. Scope should examine:

- **Stable personId** and relationId, without merging solely by email.
- **Source** verifying whether this is a rejoiner or a new person.
- Whether the **account reactivation path** bypasses approval/SoD.
- Whether **old groups, local SaaS roles, PATs, device bindings** are inadvertently restored.
- Whether **old reviewer approvals** remain valid when job/tenant has changed.
- Whether **conflicts** between old and new roles are detected.
- Whether a **Leaver in org-a** mistakenly deletes an org-b relationship that is still ACTIVE.

Scoping audits by **identity relation** helps avoid both **over-revocation** and **under-revocation**. "Account has a new email" does not prove all old permissions were separated from the person.

## 13. How Do Access Requests and Approval Workflows Fit in Scope?

If the objective is to check the validity of access grants, the audit needs to link:

~~~text
Request -> Business justification -> Approver authority
    -> Decision -> SoD/Policy evaluation -> Provisioning
    -> Target readback -> Effective access
~~~

Attributes to prove:

| Control | Question |
| --- | --- |
| **Requester/beneficiary** | Who requested, who actually receives access? |
| **Resource owner** | Does the approver have authority for the resource/tenant? |
| **Independence** | Is there prohibited self-approval or SoD conflict? |
| **Time window** | Is the approval timely and still valid when provisioned? |
| **Scope exactness** | Does the target grant match the exact approved role/action/resource? |
| **Source status** | Does the recipient have ACTIVE employment/sponsorship at grant time? |
| **Emergency/exception** | Is there an approved exception process and compensating controls? |
| **Closure evidence** | Does actual access match the decision? |

**An approval may be valid at 09:00 yet no longer valid when the provisioning worker runs at 11:00**, if the beneficiary underwent Mover/Leaver or the role catalog materially expanded permissions. Scope should include revalidation checks prior to grant.

## 14. RBAC: Roles, Hierarchy, and Effective Permissions

For **Role-Based Access Control (RBAC)**, the audit must examine more than role names:

- **Role definitions and versions**: which permissions are attached?
- **Direct assignments** and approval/expiry.
- **Nested groups, inherited roles, and dynamic groups**.
- **Resource scope/tenant/environment**.
- **Privileged role eligibility vs. activation**.
- **Delegation and ability to impersonate/assign other roles**.
- **Separation of Duties toxic combinations**.
- **Target-specific permissions** differing between IdP and application.

Example:

~~~text
IdP: role ReportViewer
Nested group: FinanceOperators -> BillingAdmin
SaaS direct ACL: ExportAllReports

Effective capability:
    READ, EXPORT, MANAGE_BILLING in relevant scope
~~~

**Role name "Viewer" does not prove read-only access**, and removing a group in the IdP does not automatically prove a SaaS direct ACL disappeared. Audits must trace **permission paths**, then inspect **explicit denies/conditions** to avoid overstating conclusions.

## 15. ABAC/PBAC: Auditing Decision Logic, Not Just Roles

**Attribute-Based Access Control (ABAC)** uses subject/resource/action/environment attributes; **Policy-Based Access Control (PBAC)** organizes decisions in policies evaluated by a **PDP** and enforced by a **PEP**.

Audit scope should include:

| Component | Issues to Check |
| --- | --- |
| **Policy Administration Point (PAP)** | Who changes, approves, publishes, and rolls back policies? |
| **Policy Decision Point (PDP)** | Which policy/version does the decision use? |
| **Policy Enforcement Point (PEP)** | Do APIs/DBs/gateways actually block Denied requests? |
| **Policy Information Point (PIP)** | Do attributes come from trusted sources, fresh enough, and right tenant? |
| **Resource attributes** | Are owner, classification, project, and sensitivity accurate? |
| **Subject attributes** | Employment, sponsor, device posture, role, workload owner |
| **Environment/context** | Time, JIT lease, network, authentication assurance |
| **Decision cache** | Are old Permits still used after Mover/Leaver? |

A control example:

~~~text
ALLOW APPROVE_INVOICE(invoice) IF
    subject.employmentStatus == ACTIVE
    AND subject.organizationId == invoice.organizationId
    AND subject.hasRole("InvoiceApprover", invoice.costCenter)
    AND invoice.createdByIdentityId != subject.identityId
    AND session.authenticationAssuranceMeetsPolicy
    AND noHigherPriorityDeny
~~~

**PDP returning Permit does not prove the endpoint enforced the check accurately**, especially if batch APIs, background jobs, or local admin paths bypass the PEP. Audits need to test **positive/negative outcomes at the resource server**.

## 16. Identity Provider, SSO, and MFA in Audit Scope

For **IdP/SSO/MFA**, scope may include:

- Identity registration, account enable/disable, and recovery.
- Authentication policies and groups requiring **phishing-resistant MFA** for sensitive actions.
- Authenticator enrollment, removal, and reset.
- Authentication successes/failures, risky sign-ins, session issuance.
- Federation configuration: issuer, audience, trust, certificates.
- Session revocation, sign-out, and step-up policies.
- Guest/federated identities and mappings from external issuers.
- Privileged IdP administration/consent changes.

**Successful SSO does not automatically prove valid app authorization**, and **successful MFA does not prove SoD or least privilege**. Audit scope must distinguish **authentication assurance** from **resource permission**.

If the IdP is unavailable, **emergency access** may take a fallback path; the audit needs to examine **fallback identities, sessions, logs, and post-use review**, not just primary IdP login logs.

## 17. SCIM Provisioning and Deprovisioning in Audit Scope

**SCIM 2.0** is often used to sync **Users/Groups** between an authoritative system and a Service Provider. Audits should check both **intent** and **execution outcomes**:

| Item | Evidence to Review |
| --- | --- |
| **Create** | Request origin, externalId mapping, HTTP result, target id |
| **Update/PATCH** | Attribute delta, before/after role/group membership |
| **Deactivate** | active=false or equivalent behavior per target contract |
| **Delete** | Retention policy and deletion semantics at Service Provider |
| **Retry/idempotency** | No duplicate accounts created or old access re-granted |
| **Error/timeout** | 409 conflict, 429, 5xx, unknown outcomes, and reconciliation |
| **Direct target changes** | Local permissions granted outside SCIM |
| **Post-provision readback** | Actual Account/Group and effective access |

**SCIM success does not mean OAuth refresh tokens, PATs, sessions, or SaaS local ACLs were revoked**, as these mechanisms typically reside outside core SCIM. Sensitive Leaver audit scope must extend to **target token/session policies**.

SCIM User/Group is also **not an inventory of all machine identities**; service principals or certificate lifecycles may fall outside the standard and require other data sources.

## 18. OAuth/OIDC, Token, and Credential Audit Scope

For token-using applications, audits must distinguish:

| Object | Risks/Questions |
| --- | --- |
| **OIDC ID token** | Does the client validate issuer/audience/signature/exp properly, or confuse it with an access token? |
| **OAuth access token** | Scope/audience/exp, sender constraint, and resource authorization |
| **Refresh token/grant** | Rotation, inactivity/absolute TTL, revocation, token family reuse |
| **Client secret/certificate** | Owner, expiry, storage, rotation, and compromised keys |
| **PAT/API key** | Long-lived access outside IdP, lastUsed, and revocation |
| **JIT/PAM token/lease** | Does it exceed the approved window? |
| **Token introspection/cache** | Is active state fresh enough after revocation? |
| **JWT signing key/JWKS** | Issuer trust, key rotation, alg allowlist, and overlap |
| **Machine/workload federation** | Issuer, subject, audience, and role trust scope |

**JWT exp is only a time limit**, not evidence of prior revocation. Audit scope needs to define **revocation SLA, mechanisms to block old tokens, and actual Deny at the API**.

**Do not store raw access/refresh tokens or private keys as audit evidence.** Substitute token references/jti when reliable and available, scope/exp metadata, decision logs, and evidence of authorized permission testing.

## 19. Non-Human Accounts and Workload Identities

An audit relying solely on HRIS can miss many high-privilege principals:

| Subject | Appropriate Evidence |
| --- | --- |
| **Service account** | Owner, purpose, role, vault secret, target account |
| **Cloud service principal** | IAM policy, trust/assume role, credential metadata |
| **Managed identity** | Workload binding, permissions, resource scope |
| **CI/CD bot** | Repository/branch/environment trust, deploy roles |
| **Kubernetes ServiceAccount** | Namespace, RoleBinding/ClusterRoleBinding, token projection |
| **RPA/integration user** | Bot account, shared credentials, SaaS ACL |
| **Device/machine certificate** | CA issuance, owner, revocation, active trust |
| **Recovery automation** | Emergency trigger, privileged scope, audit |

Audits must establish **active owners, service catalog purpose, access expectations, and credential lifecycles**. An owner becoming a Leaver does not prove the workload must be immediately deleted, but **shared secrets or the former owner's access** must be handled according to risk.

**Managed/federated identity does not mean least privilege** if trust allows any repository to assume an admin role. Reviews must check both **permission policies and trust subjects**.

## 20. Device Identity and Device–Person–Access Relationships

Devices can serve as signals in conditional access, yet have their own lifecycle:

- **Device registration** and proof of possession/attestation if needed.
- **MDM/UEM enrollment** and posture freshness.
- **Device certificates/keys** along with expiry/rotation/revocation.
- **Custodian/owner** and handover upon user Mover/Leaver.
- **Lost/stolen/suspended/retired** lifecycle events.
- **SSO sessions and local app tokens** on the device.
- **PEP validation** when accessing sensitive resources.

A device that is **REGISTERED** yet **NONCOMPLIANT** does not automatically qualify for access; revoking a device certificate may not terminate all existing sessions immediately. Audit scope for **device-bound access** needs to read registry, MDM, PKI, and resource servers.

**Do not use serial number/MAC address alone as cryptographic identity proof.** They can be altered or spoofed; PoP/attestation also only proves claims within the checked scope.

## 21. Privileged Access, PAM/JIT, and Break-Glass

**Privileged access** typically carries higher risk due to the ability to change roles, read secrets, or disable monitoring. Audit scope must include:

1. **Privileged inventory:** all admin roles/accounts, standing grants, and eligibility.
2. **Approval and activation:** who approved, per which ticket/policy, and what scope?
3. **Authentication assurance:** sufficiently strong auth, step-up when required.
4. **PAM/JIT lease:** start/end, maximum duration, session binding.
5. **Command/API/session evidence:** which sensitive actions were executed?
6. **SoD:** can an operator self-grant privileges and delete logs?
7. **Emergency path:** is break-glass properly designed, restricted, and post-reviewed?
8. **Credential creation:** were PATs/API keys/long-lived sessions generated during the session?
9. **Revoke and verify:** lease expiration must remove rights at the target.
10. **Independent review:** another party verifies results per policy.

**A PAM video recording does not automatically cover APIs, automation, or direct access bypassing the gateway.** If an audit claims "all privileged actions are monitored", there must be tests/coverage for **all possible access paths**.

## 22. Segregation of Duties, Exceptions, and Compensating Controls

Auditing **SoD** must examine:

- **Static SoD:** which conflicting roles can one identity hold simultaneously?
- **Dynamic SoD:** can two conflicting steps be performed on the **same transaction**?
- **Approval independence:** can a requester self-approve?
- **Effective capability:** do indirect roles, impersonation, or service accounts create bypass paths?
- **Exception:** does it have a risk owner, scope, TTL, and independent approval?
- **Compensating control:** is it actually enforced, at the right frequency, and audited?
- **Expiry/remediation:** do expired exceptions still retain conflicting rights?

For example, holding both **InvoiceCreator** and **InvoiceApprover** may be a static conflict; if the backend workflow blocks **actor == invoice.createdBy**, self-approval risk on transactions is mitigated via dynamic SoD. The audit must check **behavior at the transaction level**, not just group names.

**An approved exception does not erase the underlying SoD risk.** Some policies have hard denies that cannot be waived; the audit must distinguish **approved controlled exceptions** from **unapproved violations**.

## 23. How Does Access Recertification Fit in Scope?

For **Access Recertification**, auditing does not just count how many reviewers clicked:

| Step | What Must Be Proven |
| --- | --- |
| **Campaign population** | Were the right identities/entitlements included in the review? |
| **Snapshot quality** | Were permissions and owners at capture time reliable? |
| **Reviewer routing** | Who had authority and independence per risk/tenant? |
| **Decision** | Do KEEP, REVOKE, MODIFY, EXCEPTION have clear reasons? |
| **Escalation** | Were deadlines/timeouts handled per policy? |
| **Remediation** | Were REVOKE/MODIFY executed at the target? |
| **Verification** | Do post-change effective rights match expected? |
| **Evidence** | Decisions, source/version, actor/time, target readback |

A campaign with 100% completion where **all items are KEEPed in seconds** may signal rubber-stamping, not proof that access is appropriate. Conversely, many unexecuted REVOKE decisions cannot be counted as access removed.

## 24. Distinguishing Expected, Assigned, Effective, and Used Access

This is a critical distinction when defining scope:

| Access Layer | Question | Evidence |
| --- | --- | --- |
| **Expected** | What access should an identity have per duties/approvals? | HR/project/service catalog, access model |
| **Assigned** | Which roles/groups/ACLs are configured at the target? | Cloud IAM, SaaS roles, database GRANTs |
| **Effective** | Under current conditions, what can the identity actually do? | Resource policies, PDP/PEP, tokens/sessions, negative tests |
| **Used** | Which permissions have been observed in use? | API/audit/session/job telemetry |

Example:

~~~text
Expected:  READ Atlas reports
Assigned: READ Atlas reports + WRITE billing
Effective: READ Atlas; WRITE billing blocked by an explicit deny
Used:     READ Atlas regularly, no WRITE billing observed

Audit finding:
    Assigned WRITE billing exceeds expected access,
    despite current deny and no observed usage.
~~~

**Absence of usage** does not prove excess access is harmless; DR jobs might run quarterly or logs might be incomplete. **Absence of effective Allow** on one endpoint also does not prove all other paths are blocked.

To conclude access was revoked, scope must state **which targets and actions were verified**, not merely compare roles in the IdP.

## 25. Scope by Organization, Tenant, Environment, and Data Classification

An identity may hold permissions across multiple organizations, cloud accounts, or environments. Scope needs to bind:

- **Legal entity, organizationId, and tenantId**.
- **Production/staging/development**, avoiding using dev data to draw prod conclusions.
- **Cloud account/subscription/project/namespace**.
- **Data classification** such as public, internal, sensitive, personal data.
- **Application/service boundaries** and resource owners.
- **Regional/data residency constraints** if obligations apply.
- **External delegation/cross-tenant trust**.

For example, a Leaver in org-a does not automatically permit deleting all org-b permissions of the same person if the org-b relationship remains valid. Conversely, a service principal holding a role in org-b while only serving org-a must be scoped for **cross-tenant risk**.

When auditing personal or sector-regulated data, **confirm applicable legal/contractual obligations with relevant specialists**, rather than applying one generic retention rule or legal scope across all regions.

## 26. Time Scope: Period, Cutoff, Snapshot, and Event Window

IAM auditing involves several distinct kinds of time:

| Milestone | Meaning | Risk If Ignored |
| --- | --- | --- |
| **Audit period** | Timeframe under inspection | Missing relevant events before/after the period |
| **Event effectiveAt** | When a business event takes effect | Confusing HR data entry time with actual Leaver date |
| **eventTime** | When the source reports the action occurred | Clock skew between systems |
| **receivedAt/ingestedAt** | When the collector receives/records the event | Mistaking late events for newly occurring ones |
| **Snapshot asOf** | Permissions at a point in time | Permissions changed after the snapshot |
| **Approval validFrom/validUntil** | When the grant decision is valid | Provisioning access after approval expired |
| **Token exp/session end** | Lifespan of credential/session | Old JWT still ALLOWs after Leaver |
| **VerifiedDenyAt** | When testing proves access cut off | Missing actual residual exposure duration |

### Period Boundary Example

The audit period is **2026-10-01 00:00 to before 2027-01-01 00:00** in the organization's timezone. A Leaver with **effectiveAt 12-31 23:55** whose target revocation occurs at **01-01 00:20** must be tracked across the period boundary to evaluate SLA, even though completion occurred in the next period.

**Do not cut off the evidence chain right at period end and conclude "not revoked" or "compliant"** without subsequent observation time. Scope may include a **follow-up window** for events originating in-period, transparently documented.

Normalize timestamps to **UTC/Instant with offset** while preserving business timezones and **source clock skew** if measured. A client-sent timestamp is less trustworthy than one recorded by the target system or collector.

## 27. Designing Scope Based on Risk and Materiality

**Risk-based scoping** prioritizes areas with the greatest likelihood or impact of control failure; it does not mean omitting lower-risk groups from the inventory.

| Risk Dimension | High-Risk Examples |
| --- | --- |
| **Privilege** | Global admin, policy editor, secret reader, impersonation |
| **Data sensitivity** | Financial, personal data, production credentials |
| **Access exposure** | Cross-tenant trust, external guests, public APIs |
| **Lifecycle fragility** | Expiring contractors, owner Leavers, orphaned accounts |
| **Control weakness** | SCIM missing direct ACLs, no target readback |
| **Credential risk** | Long-lived PATs, shared passwords, static secrets |
| **Change velocity** | Frequently changing roles, many Movers, dynamic pipelines |
| **System criticality** | Billing, payments, IAM control plane, recovery tools |
| **Previous findings** | Regrants, SoD bypasses, late remediation |
| **Visibility limitation** | Missing audit sources, unknown real user of shared accounts |

**Materiality** must be defined by objective and organization: e.g., a read-only account in a test environment differs from **a service principal capable of self-granting production access**. No universal scoring model fits every enterprise.

**Omitting hard-to-audit subjects due to missing logs is the wrong scoping direction.** A major gap is itself a finding or assurance limitation to report, often raising priority rather than being silently excluded from scope.

## 28. Full Population or Sampling?

Testing methods may include:

- **100% population (full-population test):** checks every item in scope; suited for automated queries and critical groups.
- **Risk-based/targeted sampling:** selects privileged cases, exceptions, overdue Leavers, or anomalies.
- **Random/statistical sampling:** selects randomly from a sufficiently reliable population, with stated methodology and assumptions.
- **Stratified sampling:** divides by tenant, role, identity type, application, or risk tier, then samples within each stratum.
- **Event-driven selection:** selects cases occurring in-period matching target conditions.
- **Walkthrough/control design testing:** traces an execution chain from request to target to verify control design adequacy.

Illustrative example, not a regulatory standard:

~~~text
Population:
    4,000 user/access-change events
    120 privileged grants
    75 Leaver events

Test design:
    - 100% privileged grants and Leaver events via automated control checks
    - Risk-based detail inspection of failure/UNKNOWN cases
    - Stratified sample of user changes by app, role, and organization
~~~

**Compliance of the entire population cannot be concluded from a convenience sample.** If using statistical sampling, define population, selection method, period, margin of error, and confidence per audit design; do not apply a flat "10% is enough" rule universally.

When an **exception/failure occurs in a sample**, handle it per a plan to expand testing or assess impact, rather than dismissing it as "just one case".

## 29. Population Completeness: Where Does the Conclusion Denominator Come From?

A serious issue in IAM audits is an **incomplete population**. Exporting a user list only from the IdP may miss local DB users or unlinked cloud principals.

A completeness verification program needs to:

1. **Inventory target systems** from CMDB/service catalogs and business process scope.
2. **Reconcile account sources** across IdP, IGA, cloud IAM, SaaS, DB, OS, CI/CD, vault, and PKI.
3. **Compare principal identifiers** by issuer, tenant, accountId, and identity type.
4. **Compare totals and changes** across sources/periods.
5. **Identify duplicates, orphaned, unlinked, and deleted-but-present**.
6. **Check export filters**, e.g., does filtering only ACTIVE accounts exclude disabled Leavers needing audit?
7. **Compare against telemetry and provisioning logs** to spot identities appearing at targets yet absent from inventory.
8. **Record gaps and confidence levels**, without altering the denominator to make results look better.

### Example

~~~text
IdP principals in scope:       1,250
SaaS local accounts:           1,312
Cloud service principals:         94
Inventory correlation:
    1,216 linked to human identities
       65 linked to service/workload owners
       81 need investigation

Cannot conclude "100% of IAM accounts reviewed" merely because
1,250/1,250 IdP principals have a review checkbox.
~~~

Raw totals across systems cannot simply be summed into a unique identity count because **one identity can have multiple accounts**; present both **account-level denominators** and **identity-level denominators**.

## 30. Scope × Control × Evidence Matrix

An **audit coverage matrix** helps reveal where evidence is missing:

| Control Objective | Population | Authoritative Source | Target Evidence | Test |
| --- | --- | --- | --- | --- |
| Joiner matches startAt | New employees | HRIS + IGA | IdP account + SaaS role | No ALLOW before startAt |
| Mover removes old roles | In-period Movers | Project/HR authority | Group/ACL/token state | Old action DENY |
| Leaver cuts access | Leavers + expired guests | HRIS/sponsor | IdP, SCIM, PAT, SaaS API | Deadline to effective Deny |
| Self-approval SoD | Finance roles | SoD policy | Transaction actor/audit | Creator cannot self-approve |
| Privileged JIT | Admin identities | PAM policy/approval | Session + target role/action | Role expired, audit complete |
| NHI owner | Service principals | Service catalog | Cloud/vault/CI/CD | Owner and role remain appropriate |
| MFA assurance | Sensitive access groups | Authentication policy | IdP/SSO sessions | Step-up matches action |
| Recertification | High-risk entitlements | IGA campaign | Target role readback | REVOKE actually completed |
| Device access | Managed devices | MDM/registry | Device cert + PEP logs | Lost/suspended device DENY |

The matrix should include **coverage status, owner, extractedAt, policy version, limitations, and reviewer**. If a row only has ticket approval without target state, mark **PARTIAL**, not PASS.

## 31. Control Assertions: Existence, Completeness, Validity, and Timeliness

An audit may use different **assertions (claims requiring verification)**:

| Assertion | Question | Example Check |
| --- | --- | --- |
| **Existence** | Does the recorded permission/account actually exist? | Target principal readback |
| **Completeness** | Are any principals, grants, or events missing? | Inventory reconciliation |
| **Validity/authorization** | Does access have valid basis and approval? | Owner/approver check |
| **Accuracy** | Do role/scope/tenant match the decision? | Requested vs. provisioned delta |
| **Timeliness** | Were grant/revocation within policy milestones? | EffectiveAt vs. verifiedAt |
| **Occurrence** | Did the action actually occur or was it only requested? | Action result/operationId |
| **Integrity** | Was data modified/deleted without authorization? | Source provenance, retention/integrity checks |
| **Attribution** | Which actor/workload does the event belong to? | Verified identity, PAM session, token/client mapping |
| **Segregation** | Is required independent checking present? | Reviewer and transaction actor |
| **Effectiveness** | Does the control stop improper paths at the target? | Negative authorization tests |

**A control may be well-designed yet fail to operate effectively.** For instance, documentation requires Leavers to be revoked within a timeframe, yet the connector continually times out leaving target roles active. Scope should test both **design effectiveness** and **operating effectiveness**, per agreed audit objectives.

## 32. Out-of-Scope Items Must Be Transparently Stated

**Exclusion** is a justified boundary decision, not a way to polish results.

Examples:

| Out of Scope | Potentially Valid Reason | Action to Record |
| --- | --- | --- |
| Non-production test tenants | Auditing production access only | List exact tenants and exclusions |
| New systems post period-end | Inactive during audited period | Add to next period's audit scope if needed |
| SaaS vendor lacks session export | Technical evidence unavailable | Mark assurance gap, evaluate other controls |
| Unnecessary private HR data | Personal data minimization | Collect only needed relation/status metadata |
| Low-risk apps outside thematic review | Risk-based plan | Keep in inventory and other audit plans |

**Exclusion differs from limitation**: omitting a dev app from scope is a design decision; whereas an in-scope production app where **effective access cannot be read** is a limitation to report. Never rename a limitation as an exclusion after seeing bad data.

Any significant scope change should have a **change record, risk owner/approver, and impact on conclusions**.

## 33. Process for Defining Audit Scope

~~~mermaid
flowchart TD
    A["Define audit objective and criteria"] --> B["Inventory business services/tenants"]
    B --> C["Identify identity population and permission paths"]
    C --> D["Classify risk/materiality"]
    D --> E["Select control objectives: JML, access, SoD, PAM, NHI"]
    E --> F["Map source authority and target evidence"]
    F --> G{"Coverage, permissions, and integrity sufficient?"}
    G -->|"No"| H["Record gap/limitation, add evidence or compensating controls"]
    H --> G
    G -->|"Sufficient within limits"| I["Lock period, population, sampling, exclusions"]
    I --> J["Owner approves scope/version"]
    J --> K["Collect snapshots and test controls"]
    K --> L["Reconcile, findings, and effective-access verification"]
    L --> M["Report assurance and limitations"]
    M --> N["Follow up remediation by risk level"]
~~~

**Scope is defined before testing to reduce bias**, though it may be updated when unlisted systems or population gaps are discovered. Every change must record rationale, timestamp, and impact on outcomes.

An audit cycle need not turn every unknown into known immediately; unresolved **limitations** must remain clearly stated in the report.

## 34. Evidence Contract: Agreement on Required Data

For each source, an **evidence contract** can be documented:

~~~yaml
sourceId: iam-prod-target-accounts
system: billing-saas
organization: org-a
environment: production
sourceOwner: finance-platform
collectorRole: audit-readonly
auditPeriod:
  startInclusive: "2026-10-01T00:00:00+07:00"
  endExclusive: "2027-01-01T00:00:00+07:00"
expectedFields:
  - targetAccountId
  - principalType
  - tenantId
  - accountState
  - assignedRoles
  - roleAssignmentVersion
  - observedAt
integrityControl:
  type: verified-export-checksum-and-provenance
collectionStatus: PENDING
coverage: UNKNOWN
privacyClass: CONFIDENTIAL
~~~

This is **sample YAML for the lesson**, not a product schema or live system configuration. It specifies:

- Source and accountable owner.
- **Read-only** query permissions for auditing.
- Time boundaries and filter conditions.
- Required fields, version/schema, and missing data detection.
- Integrity/retention/access restrictions.
- Collection status and assurance.

Do not request exporting **passwords, private keys, raw tokens, OTP seeds, or full HR files**. Missing critical fields must be represented as **UNKNOWN**, rather than filled with desired values.

## 35. Audit Event Schema for Scoping

A general schema may contain:

| Group | Fields | Purpose |
| --- | --- | --- |
| **Event identity** | eventId, eventType, schemaVersion, sourceSystem | Distinguish events and sources |
| **Actor** | actorIdentityRef, actorType, delegatedActorRef | Attribute acting person/workload |
| **Beneficiary** | subjectIdentityRef, employmentRelationRef | Who is impacted by the access change |
| **Target** | tenantId, resourceId, targetAccountId | Scope of modified access |
| **Time** | eventTime, receivedAt, effectiveAt | Establish ordering and latency |
| **Authority** | requestId, approvalId, policyVersion | Why action was permitted |
| **Delta** | before/after role, scope, status ref | How access changed |
| **Result** | requested, accepted, applied, denied, unknown | Separate intent from outcome |
| **Correlation** | correlationId, traceId, sourceEventId | Link JML chains across systems |
| **Evidence** | sourceVersion, collectionHashRef, confidence | Prove provenance and limitations |

Example:

~~~json
{
  "eventId": "audit-iam-2026-0482",
  "eventType": "LEAVER_ACCESS_REVOKE_VERIFICATION",
  "sourceSystem": "identity-audit-service",
  "correlationId": "leaver-case-482",
  "actorIdentityRef": "iam-reconciliation-worker",
  "subjectIdentityRef": "iam-user-482",
  "employmentRelationRef": "emp-org-a-482",
  "tenantId": "org-a",
  "targetSystem": "billing-saas",
  "targetAccountRef": "saas-account-882",
  "requestedAction": "REVOKE_BILLING_APPROVER",
  "sourceEffectiveAt": "2026-11-23T10:00:00+07:00",
  "targetReadbackAt": "2026-11-23T10:04:00+07:00",
  "effectiveAccessResult": "DENY_VERIFIED_IN_TEST_SCOPE",
  "policyVersion": "leaver-revoke-v9",
  "sourceVersion": "hris-evt-2026-984",
  "testScope": "billing-api/org-a/approve",
  "limitations": ["OTHER_API_SESSIONS_NOT_OBSERVABLE"]
}
~~~

The example is a **custom-designed schema**, not a SCIM/OIDC standard format. **DENY_VERIFIED_IN_TEST_SCOPE** limits the conclusion to the tested API; it does not prove all applications Denied access.

## 36. Correlation, Lineage, and Evidence Provenance

In distributed IAM, an HRIS event may pass through IGA, IdP, SCIM connectors, and target applications. Audit scope must link the chain:

~~~mermaid
flowchart LR
    H["HRIS / sponsor event"] --> I["IAM/IGA expected access"]
    I --> A["Approval / policy / SoD"]
    A --> P["Provisioning / SCIM / target API"]
    P --> T["IdP, SaaS, cloud/DB assigned rights"]
    T --> R["PDP/PEP / token / effective rights"]
    H --> E["Audit evidence store"]
    I --> E
    A --> E
    P --> E
    T --> E
    R --> E
    E --> V["Independent auditor / control owner"]
    V --> F["Finding, remediation, and follow-up"]
~~~

Useful references:

- **sourceEventId**: originating event, versioned.
- **requestId/approvalId**: decision basis.
- **grantId/targetAccountId**: actual permission affected.
- **correlationId/traceId**: workflow grouping.
- **operationId**: async job, separating HTTP 202 Accepted from completion.
- **evidenceRef/hash/collectedAt**: provenance of the audit record.

**A client-provided correlationId header is not authorization evidence.** Connectors must bind to verified actors/identities and states from authoritative sources.

Do not link events solely by username or proximity in time if there is a risk of confusing people. **UNKNOWN_CORRELATION** is a valid status when reliable link keys are absent.

## 37. Evidence Integrity, Provenance, and Chain of Custody

An audit scope can be complete as a list, yet conclusions remain weak if logs can be modified/deleted by the very privileged operators under review.

Appropriate controls include:

1. **Source identity and authenticated collection**, not trusting dumps altered by the audited party without verification.
2. **Collection timestamp and source version**, preserving original snapshots.
3. **Append-only/retention-protected storage** where supported.
4. **Hashes/checksums, digital signatures, or signed checkpoints** as required.
5. **Separation of duties** among privileged operators, log administrators, and reviewers.
6. **Tamper evidence/gap detection**, monitoring ingestion and clock skew.
7. **Viewer access control and auditing** of the evidence store itself.
8. **Documented chain of custody** when evidence supports special investigations.

**Hashing a file does not prove its source contents were complete or accurate.** If an operator exports only 10 of 100 accounts and signs the hash, hash verification only proves those 10 accounts did not change after export. Hence **population completeness and source provenance** are needed alongside integrity checksums.

## 38. Privacy, Data Security, and Retention

Identity audits may contain **employment history, sign-in metadata, device IDs, IPs, resource names, access decisions, and action logs**. Collection must have a **purpose, authorized viewers, and necessary bounds**.

| Data Type | May Be Needed | Should Be Avoided |
| --- | --- | --- |
| **HR status** | employmentRelationId, start/end, organization | Full unrelated personal HR files |
| **Identity mapping** | Stable IDs, issuer/tenant, link provenance | Personal ID numbers when unnecessary |
| **Access rights** | Roles, permissions, scope, approvals | Business data inside user records |
| **Tokens** | Token references, issuedAt/exp, scope, outcome | Raw access/refresh tokens |
| **Credentials** | Secret/certificate metadata, owner, rotation | Passwords, private keys, OTP seeds |
| **PAM sessions** | Session ID, action category, recordingRef | Broadcasting recordings containing secrets |
| **Audit logs** | Actor, action, resource, result, correlation | Full request bodies containing PII if unnecessary |

**Retention has no single number for every organization.** It must follow applicable regulations, contracts, audit objectives, data classification, and internal policies; **legal hold** may be established by an authorized party. Do not assume "retain forever is safe".

**RBAC/ABAC also applies to audit viewers.** An auditor authorized to view scoped evidence does not automatically gain access to read sensitive data across all tenants.

## 39. When Data Sources Are Missing, Failing, or Late

A source lacking logs, connector timeouts, or an API returning partial data constitutes an **evidence limitation**. Absence of data cannot be used to assert absence of access or events.

| Situation | Reasonable Classification | Handling |
| --- | --- | --- |
| Collector missed logs for two hours | **EVIDENCE_GAP** | Check buffers/target audits, measure lag, preserve gap |
| SaaS export returns only ACTIVE accounts | **POPULATION_INCOMPLETE** | Include relevant disabled/deleted accounts for period |
| SCIM connector timeout | **TARGET_STATE_UNKNOWN** | Readback before retry/conclusion |
| HRIS event arrives late | **LATE_SOURCE_EVENT** | Preserve effectiveAt and receivedAt, recalculate SLA accurately |
| User has two accounts with ambiguous mapping | **IDENTITY_LINK_UNVERIFIED** | Investigate, do not mis-merge permissions |
| Token issuer revoked but API still ALLOWs | **ENFORCEMENT_FAILURE** | Investigate cached JWT/grant and PEP |
| PAM recording missing segment | **SESSION_EVIDENCE_PARTIAL** | Check independent target actions/logs |
| Audit row missing approver | **AUTHORITY_UNVERIFIED** | Inspect source workflow before concluding |

Statuses such as **PASS, FAIL, NOT_APPLICABLE, INDETERMINATE, UNKNOWN, and NOT_TESTED** need clear definitions. **NOT_APPLICABLE** means the control truly does not apply per criteria; **NOT_TESTED/UNKNOWN** indicates lack of testing or evidence, not equivalent to PASS.

## 40. Process for Executing an IAM Audit Within Approved Scope

An execution plan may follow these steps:

1. **Scope approval:** lock objective, criteria, population, tenant, timeframe, exclusions, risk, and owner.
2. **Source mapping:** record authoritative sources for relations, roles, accounts, credentials, sessions, actions.
3. **Read-only evidence collection:** collect with least privilege, storing snapshots/source metadata.
4. **Population reconciliation:** reconcile IdP/IGA against target apps, cloud, local accounts, and NHIs.
5. **Risk stratification:** prioritize privileged, Leaver, SoD, orphaned, cross-tenant, and risky tokens.
6. **Control design test:** check whether policies/workflows define the control properly.
7. **Operating effectiveness test:** verify events and permissions operated properly during the period.
8. **Target effective-access validation:** perform negative tests on authorized test resources.
9. **Evidence challenge:** reconcile logs, events/versions/times, and explain conflicting data.
10. **Findings:** state criteria, condition, impact, cause, evidence, and limitations.
11. **Remediation plan:** assign owner, priority, expected change, and verification.
12. **Report/sign-off:** publish true scope checked, inconclusive parts, and outcomes.
13. **Follow-up:** verify remediation/rights after changes; do not close solely because tickets completed.

Each step may be supported by automation, yet **audit leads and control owners** remain accountable for methodology appropriateness and conclusions.

## 41. Pseudocode for Building Audit Population and Recording Coverage

This pseudocode illustrates design, not a directly executable API:

~~~text
buildAuditPopulation(scope, authoritativeSources, targetSources):
    requireApprovedScopeVersion(scope)
    inventory = []

    for source in authoritativeSources + targetSources:
        result = collectReadOnlySnapshot(
            source,
            scope.timeWindow,
            scope.tenants,
            scope.identityTypes
        )
        recordCollectionProvenance(
            sourceId=source.id,
            extractedAt=result.extractedAt,
            sourceVersion=result.version,
            filters=result.filters,
            completeness=result.completeness
        )

        if result.failed or result.partial:
            createCoverageGap(
                source.id,
                scope,
                reason=result.failureOrPartialReason
            )

        inventory.addAll(result.validRows)

    correlated = correlateWithVerifiedNamespaces(
        inventory,
        keys=["issuer", "tenant", "accountId", "principalType"]
    )

    for item in correlated:
        if item.identityLinkAmbiguous:
            item.status = UNVERIFIED_IDENTITY_LINK

    expectedPopulation = deriveExpectedCoverageFromServiceInventory(scope)
    gaps = compareExpectedVsObservedSources(expectedPopulation, correlated)
    publishPopulationWithCoverageAndLimitations(correlated, gaps)
    return correlated
~~~

Key point: **do not filter items with detected problems out of the denominator.** For instance, an unowned principal is a review subject needing handling, not an "invalid record" to discard.

## 42. Pseudocode for Evaluating a Control Assertion

~~~text
evaluateLeaverRevocation(case, scope):
    relation = loadAuthoritativeEmploymentRelation(case.relationId)
    if not relation.hasTerminationWithinScope(scope):
        return NOT_APPLICABLE_TO_THIS_CONTROL

    targetAccounts = resolveCorrelatedTargetAccounts(relation, scope.targets)
    if targetAccounts.mappingAmbiguous:
        return UNKNOWN_IDENTITY_CORRELATION

    findings = []

    for account in targetAccounts:
        expected = expectedAccessAfterTermination(relation, account)
        observed = readCurrentTargetState(account)

        if observed.unavailable:
            findings.add(UNVERIFIED_TARGET_STATE)
            continue

        if observed.permissionsConflictWith(expected):
            findings.add(RESIDUAL_ASSIGNED_ACCESS)

        test = performAuthorizedNegativeAccessCheck(
            account,
            scope.testResourcesFor(account),
            scope.verifiedCutoffTime
        )

        if test.cannotRun:
            findings.add(UNVERIFIED_EFFECTIVE_ACCESS)
        else if test.allowedUnexpectedly:
            findings.add(RESIDUAL_EFFECTIVE_ACCESS)
        else:
            recordScopeLimitedDenyEvidence(test)

    return summarizeByControlAndCoverage(findings)
~~~

**Avoid using a Leaver's real account for unauthorized testing.** Negative tests must be designed using **test principals, test resources, permission simulation, or authorized checks**. Do not replay real tokens or access production without approval.

**A "VERIFIED" conclusion applies only to the read and tested access scope.** If an API does not support session/JWT readback, record the limitation instead of assuming all requests will Deny.

## 43. From Audit Finding to Remediation and Verification

A solid finding should link:

| Element | Content |
| --- | --- |
| **Criterion** | Predefined control rule or obligation |
| **Condition** | Observed state and data sources |
| **Cause** | Verified root cause or hypothesis under investigation |
| **Risk/impact** | How it could lead to fraud, data exposure, residual access |
| **Population/scope** | How many items, tenants, apps, time window affected |
| **Evidence** | Event IDs, snapshot/source versions, readback/operation refs |
| **Limitation** | Missing data, unchecked permissions, confidence level |
| **Action** | Narrow permissions, fix mapping, rotate/revoke, add logging |
| **Owner/due date** | Accountable person and deadline |
| **Verification** | Expected target state and proof method |

Example:

~~~text
Finding: F-IAM-2026-021
Criterion: Leaver access must be revoked within approved SLA
Condition: SaaS direct ACL remained assigned after HR effectiveAt
Evidence: HR event H-92, SaaS role readback R-18, authorized test T-03
Scope: org-a/billing production, one affected relation
Risk: Residual ability to approve sensitive invoices
Action: Revoke ACL, review SCIM sync and access cache, reconcile other targets
Owner: Billing Platform + IAM
Status: REMEDIATION_PENDING
Close only when: target rights and relevant effective access verified
~~~

If the cause is only a hypothesis, record **CAUSE_UNCONFIRMED** rather than asserting a connector bug before verification. A **risk owner** may approve an authorized exception under clear conditions, but that does not erase the finding's history.

## 44. KPIs and Measures of Audit Scope Quality

| KPI | Meaning | Interpretation Warning |
| --- | --- | --- |
| **Source inventory coverage** | Share of target systems with in-scope data | Incomplete CMDB skews denominator |
| **Account correlation coverage** | Share of target accounts mapped to identity/owner | Do not force-merge uncertain mappings |
| **Population completeness gaps** | Number of subject groups lacking sufficient evidence | Do not count UNKNOWN as PASS |
| **Control test coverage** | Control assertions tested per scope | 100% checklist does not prove effectiveness |
| **Privileged/Leaver coverage** | How much of high-risk groups were inspected | Consider indirect access/NHI |
| **Access review decision quality** | Decisions with justification and reviewer authority | Bulk KEEP may indicate rubber-stamping |
| **Time to verified revocation** | From cutoff to proven effective Deny | Do not measure only SCIM PATCH dispatch |
| **Unverified-remediation ratio** | Changes without target readback | UNKNOWN is a finding/limitation |
| **Residual-access findings** | Cases where non-expected access remains | Classify assigned vs. effective |
| **SoD exception coverage** | Exceptions with approval/controls/expiry and audit | Exception does not mean zero risk |
| **Log integrity/gap rate** | Share of missing, delayed, or suspect-tampered events | Do not equate silence with safety |
| **Repeat-finding rate** | Controls continuing to fail post-remediation | Must fix systemic causes |

### Example Formulas

~~~text
Observed system coverage =
    number of in-scope target systems with valid evidence
    / total target systems identified in approved scope

Verified revocation rate =
    number of revoke remediations with passing target readback and effective checks
    / total revoke remediations requiring verification in scope

Unverified account-link ratio =
    number of target accounts with UNKNOWN identity/owner correlation
    / total collected in-scope target accounts
~~~

Publish **denominator definitions, data period, source coverage, and PASS conditions**. A high dashboard percentage does not prove zero remaining risk, especially if hard-to-observe apps were excluded from the denominator.

## 45. Anti-Patterns When Defining Audit Scope

| Anti-Pattern | Risk | Improvement |
| --- | --- | --- |
| "Full IAM audit" but only exporting IdP users | Misses local accounts/NHI/PAT | Multi-source inventory, scope matrix |
| Checking only ACTIVE accounts | Misses disabled/Leavers needing checks | Include lifecycle states and effective windows |
| Reviewing approvals only | Misses target access differing from decisions | Readback + resource enforcement |
| Inspecting direct roles only | Misses hierarchies, trust, direct ACLs | Permission path analysis |
| Treating no-usage as no-access | Misses unused rights/telemetry gaps | Separate assigned/effective/used |
| Treating all approved access as valid | Overprivilege or SoD may exist | Independent risk/least-privilege tests |
| Concluding passed upon SCIM success | Tokens/sessions/local ACLs still work | Reconciliation and negative tests |
| Undefined timezone/cutoff | Wrong Leaver/Mover SLAs | EffectiveAt and source/received timestamps |
| Sampling only from pre-built reports | Population bias | Source reconciliation and documented sampling |
| Auditing humans only, omitting workloads | Ownerless M2M admins | NHI/workload/device inventory |
| Letting audited parties export/edit their own logs | Non-independent evidence | Source-authenticated collection/SoD |
| Silently excluding sources lacking data | Overly broad assurance claims | Report limitations and risk owners |
| Collecting raw tokens for "full evidence" | Creates credential leakage | Metadata, tokenRef, privacy controls |
| Closing findings when ticket CLOSED | Access remains active | Verified target state and Deny action |
| Using current policy version for old events | Wrong historical conclusions | Retain historical policies/versions |
| Not verifying reviewer authority | Self-approval/rubber stamping | Authority and SoD checks |

**Audit scope is a commitment regarding conclusion boundaries.** Hiding data limitations or changing scope after seeing outcomes undermines report value, even if tools report zero errors.

## 46. IAM Audit Scope Test Suite

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Scope claims full IAM yet lacks local DB accounts | Report population gap, do not PASS overall |
| T02 | Employee has two accounts: IdP and admin | Both mapped accurately to person/relation |
| T03 | Service principal has no HR owner | Remains in NHI scope with finding |
| T04 | Audit export pulls only ACTIVE accounts | Detect missing disabled/Leavers |
| T05 | Leaver prior to period end, revoke occurs after period | Follow-up window checks SLA |
| T06 | HR eventTime and receivedAt differ | Compute cutoff per source effectiveAt |
| T07 | Mover Atlas → Nova retains Atlas direct ACL | Finding: residual assigned access |
| T08 | Old JWT still calls API after Leaver | Finding: residual effective access |
| T09 | SCIM deactivate succeeds yet PAT still ALLOWs | Do not conclude deprovisioning complete |
| T10 | Reviewer self-approves own admin role | SoD violation/exception check |
| T11 | Token has wrong audience yet unexpired exp | API verifier Denies |
| T12 | Low IdP role, nested group grants admin | Scope identifies effective permission path |
| T13 | ABAC policy Denies in UI yet batch API Permits | Integration test catches PEP gap |
| T14 | NHI has narrow cloud role yet wildcard trust | Finding on trust overbreadth |
| T15 | Break-glass via local admin outside PAM | Scope records bypass path and extra evidence |
| T16 | PAM video complete yet lacks API action logs | Do not claim coverage of all actions |
| T17 | Device LOST, cert still accepted by VPN | Finding on trust/revocation |
| T18 | Guest contract expired yet account active | Review sponsor/endAt and access |
| T19 | Reviewer Leaver yet late approval callback arrives | Invalid authority or revalidation |
| T20 | Target connector times out on revoke | Status UNKNOWN, retry with readback |
| T21 | Person holds org-a and org-b employment | Do not wrongly delete valid org-b rights |
| T22 | Event from another tenant shares username | Do not mis-merge identities |
| T23 | Evidence snapshot lacks extractedAt | Flag freshness/traceability gap |
| T24 | Random sample drawn from inventory missing systems | Do not declare population-complete |
| T25 | Control has design doc only, no operating logs | Do not mark effectiveness PASS |
| T26 | Collector outage of 2 hours | Record evidence gap, reconcile source buffers |
| T27 | Auditor has permission to modify source logs | Check integrity/SoD and independence |
| T28 | Key rotation completed yet OrgAdmin role remains | Least-privilege finding persists |
| T29 | Campaign 100% KEEP despite many excess roles | Review quality fails per evidence |
| T30 | REVOKE ticket closed yet target still assigns role | Not VERIFIED_CLOSED |
| T31 | Leaver has old approval regranting post-revoke | Finding on event ordering/state version |
| T32 | Account name differs between app and IdP | Correlate by stable ID, source/tenant |
| T33 | Policy version changed after snapshot | Revalidate conclusion/keep historical version |
| T34 | Device registered yet MDM NONCOMPLIANT | Conditional access scope evaluated separately |
| T35 | Source lacks session revocation visibility | Report limitation, do not infer complete |
| T36 | Raw refresh token appears in evidence | Redaction/security incident per playbook |
| T37 | Audit tested demo/test tenant yet reports production | Detect scope mismatch |
| T38 | New system added mid-period | Scope change with reason/time and owner |

**Testing should use authorized environments and resources**; do not use real Leaver accounts or leaked tokens to perform unauthorized access. For dangerous actions, use **policy simulation, test principals, and controlled endpoint tests**.

## 47. Practical Scenario: Auditing Access to a Payment System

**Context:** Organization **org-a** wants an IAM audit for its production payment system over one quarter. The service has a centralized IdP, SCIM provisioning, OAuth APIs, cloud IAM, and a legacy integration bot. Several employees transferred projects and one contractor reached contract end.

### 47.1. Defining Objective and Scope

Objective: determine whether identities are provisioned appropriate access, Movers/Leavers are revoked promptly, all privileged principals have owners/approvals, and residual access is detected.

| Dimension | Scope Decision |
| --- | --- |
| **Tenant** | org-a |
| **Environment** | production payments |
| **Population** | Employees, contractors, guests, admins, service accounts, OAuth clients |
| **Systems** | HRIS, IGA, IdP, SCIM billing SaaS, payments API, cloud IAM, vault |
| **Controls** | JML, request/approval, least privilege, SoD, PAM, token revoke |
| **Period** | Selected quarter with follow-up for end-of-period events |
| **Risk priority** | Global admins, payment approvers, NHI/PATs, and Leavers |
| **Exclusion** | Non-production sandbox; explicitly state results do not apply to sandbox |

### 47.2. Building Population from Multiple Sources

Suppose:

~~~text
HRIS relations in scope:             600
IdP accounts linked to people:      615
SaaS target accounts:               640
Cloud service principals:            24
Local emergency accounts:             2
Accounts with unverified linkage:    17
~~~

**These counts may overlap.** Do not add them up into "1,881 identities" because one person can hold multiple accounts, and cloud principals are a distinct category.

The auditor must account for the **17 unverified mappings**, rather than dropping them to report 100% matched.

### 47.3. Findings from Joiner and Mover

- A Joiner employee received the PaymentApprover role prior to effective startAt: check whether the role is usable before the valid date or denied by policy.
- A Mover employee shifting from Finance to Support retained a **direct SaaS ACL ApprovePayment** even though the IdP group was removed: this is **assigned-access drift**; test the API to determine effective exposure.
- Two reviewers self-approved their own privileged access: requires SoD/approval evidence.

### 47.4. Findings from Leaver and OAuth

A contractor had contractEndAt 10:00. IGA sent SCIM deactivate at 10:02, IdP disabled at 10:03, yet the API still accepted an **old PAT** on one endpoint at 10:06.

~~~text
Expected at cutoff: contractor cannot approve payments
Observed:
    HRIS/sponsor expired             = TRUE
    IdP disabled                     = TRUE
    SCIM deactivation accepted       = TRUE
    SaaS PAT status                  = ACTIVE
    Payment API action test          = unexpected ALLOW

Finding: RESIDUAL_EFFECTIVE_ACCESS
Close condition: PAT revoked and relevant API paths Deny verified
~~~

If policy specifies an SLA different from immediate cutoff, **evaluate against the exact approved deadline** when determining a violation. Even so, still-ALLOWED access is a signal needing review; do not mask it because SCIM returned success.

### 47.5. Non-Human Account and Indirect Privileges

Integration bot **svc-ledger-sync** has a former owner who is a Leaver, holds **BillingReader**, yet also has read permissions on administrator secrets in the vault. The audit requires:

1. Verifying whether the service is still running and which actions it needs.
2. Transferring ownership to a current team if the workload is valid.
3. Narrowing vault/role/trust and rotating credentials per risk.
4. Checking all related SaaS/API keys and running negative tests.
5. Recording a finding on **indirect privilege escalation** despite the Reader role name.

### 47.6. Reporting and Limitations

The conclusion may state:

> Within the org-a payments production scope and audited period, the program detected several discrepancies in Mover permissions, Leaver token revocation, and non-human identity ownership. Effective access verification was performed on the listed APIs. Sessions or target accounts not yet supporting readback are recorded as limitations and are not considered verified as revoked.

This is an **illustrative conclusion**, not an actual audit result of an organization.

## 48. Self-Check Questions

**Question 1: If an audit checks only employee accounts in the IdP, can it be called a full IAM audit?**

**Answer:** No. Other systems/accounts such as local SaaS, DB, cloud, NHI, PATs, devices, and guests must be included or explicitly declared out of scope.

**Question 2: Scope specifies December Leavers; a revocation occurs on Jan 1—can it be ignored?**

**Answer:** No, if it stems from a Leaver event within the period and relates to SLA. Use a follow-up window and clearly document the boundary.

**Question 3: Does 100% of access review items clicked KEEP prove access is valid?**

**Answer:** No. Reviewer authority, justification, risk/SoD, and effective-access evidence must be verified.

**Question 4: Why distinguish expected, assigned, effective, and used access?**

**Answer:** Because approved access can differ from assigned access; assigned access can be blocked by a Deny policy; usage logs do not cover all executable capabilities.

**Question 5: If an API key shows no usage logs for 90 days, can we conclude the key is harmless?**

**Answer:** No. It could be a rarely run DR job, missing telemetry, or a stolen credential not yet used; owner and scope review are required.

**Question 6: SCIM deactivated the account, yet an old JWT still ALLOWs on the API. Can the audit PASS?**

**Answer:** No. That is a residual effective access risk if past the cutoff criterion; token revocation/PEP must be checked and Deny proven.

**Question 7: Is "cannot read local account list" an exclusion or a limitation?**

**Answer:** If the system is inside approved scope, it is a **limitation/gap**. Do not reclassify it as an exclusion merely to avoid reporting a weakness.

**Question 8: Does a Deny test on API A prove access is gone on API B?**

**Answer:** No. Conclusions apply only to the tested endpoint/action/resource; document coverage and limitations.

## 49. Audit Scope Finalization Checklist

| Question | Required Evidence/Output |
| --- | --- |
| Are audit objectives and criteria stated? | Control objectives and policy references |
| Is there a scope owner/approver? | Approved scope version |
| Are organization, tenant, and environment selected? | Target inventory and scope filters |
| Are sensitive resources/actions listed? | Permission catalog and data classification |
| Are time period and cutoffs defined? | UTC/offset, effectiveAt, follow-up window |
| Are human/NHI/device/guest separated? | Population taxonomy and counts |
| Is IdP reconciled against local/cloud/SaaS accounts? | Account correlation and unknown mappings |
| Is source authority identified per attribute? | HRIS/CMDB/vault/IdP/target source map |
| Are Joiner start dates and birthright checked? | Source verification, account/role grant events |
| Is Mover old-role revocation checked? | Role deltas and target rights |
| Are Leaver sessions/tokens/PATs checked? | Source cutoff, revocations, and effective Deny |
| Is access request/approval workflow included? | Requester, approver, approval reason/scope |
| Are least privilege and role inheritance checked? | Expected vs. assigned/effective permissions |
| Are ABAC/PBAC/PDP/PEP included? | Policy versions, trusted attributes, and enforcement |
| Are static/dynamic SoD and exceptions checked? | Transaction actors, risk approvals, controls |
| Are privileged/PAM/emergency paths checked? | Session logs, JIT leases, direct API routes |
| Are OAuth/OIDC tokens and credentials checked? | Issuer, audience, expiry, grants, and revocation |
| Is SCIM target mapping evaluated? | User/Group/direct ACL readback |
| Are service principals/workload ownership included? | NHI inventory, role/trust/secret lifecycle |
| Are device registration/posture reviewed when relevant? | MDM/PKI/device security evidence |
| Is recertification effectiveness verified? | Reviewer authority, decisions, remediation status |
| Are sampling method and population denominator stated? | Full test/sample strategy and selection logic |
| Is a coverage matrix present? | Control × population × source × test |
| Are source, extractedAt, version, and confidence recorded? | Evidence contracts and lineage |
| Is unauthorized modification/deletion of evidence prevented? | Integrity controls, retention, and SoD |
| Is collection of sensitive data limited? | Data minimization and access controls |
| Is missing/partial evidence described? | Gaps, UNKNOWN/NOT_TESTED, and limitations |
| Is target readback ensured post-revocation? | Assigned rights and effective Deny in test scope |
| Are findings and remediation owners clearly reported? | Criterion/condition/risk/action/dueAt |
| Are KPIs and follow-up established? | Coverage, revoke latency, repeat findings |
| Is there change control for scope? | Versions, approvals, impact of changes |

## 50. Summary

**Audit scope** in IAM is a **predefined, justified, and verifiable boundary** specifying which identities, systems, permissions, events, time periods, and controls are evaluated. It is not merely a list of logs to export, but the **blueprint for meaningful audit conclusions**: establishing population, source authority, control criteria, sampling methodology, coverage, integrity, and evidence limitations.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** supply relationships and effective milestones; **IAM/IGA** manages expected rights, requests/approvals, and reviews; **IdP/SSO/MFA** handles authentication; **SCIM** syncs Users/Groups; **OAuth/OIDC, tokens, and credentials** have distinct lifecycles; **RBAC/ABAC/PBAC with PDP/PEP** determine and enforce access at resources; **non-human/service identities, devices, and privileged/PAM** carry distinct access paths that must be scoped appropriately.

A reliable audit must **distinguish expected, assigned, effective, and used access; reconcile all in-scope sources; record UNKNOWN instead of guessing; protect evidence and privacy; verify that access is actually blocked at target systems; and transparently disclose unverified areas**. When scope is properly defined and transparently verified, organizations gain a sound basis to reduce **excess privileges, SoD conflicts, orphaned accounts, and residual access** without mistaking "having run a report" for "having audited effectively".
