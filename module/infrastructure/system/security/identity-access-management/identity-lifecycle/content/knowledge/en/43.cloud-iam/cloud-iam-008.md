# Cloud access review

**Chapter:** Cloud IAM  
**Topic:** Cloud access review  
**Context:** Identity lifecycle management under **Joiner–Mover–Leaver (JML)**; coordinating HRIS, Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, workload identities, auditing, and preventing residual access.

## 1. What is a cloud access review?

A **cloud access review** is an owner-driven, evidence-backed process to determine whether **existing cloud resource access held by a human or workload remains appropriate, approved, and within necessary limits**. The process does not stop at sending forms to managers; decisions must be recorded and changes **executed and verified** at actual authorization systems.

Example: An engineer who previously operated payment services transfers to a data team. The IdP account updated groups, yet the person still holds an administrative role in a production AWS account. The review must detect that role, determine the permission is no longer valid, revoke the exact grant path, and prove the person no longer holds that administrative privilege.

In multi-cloud environments, permissions span multiple layers:

- Sign-in permissions via **IdP/SSO** and directory groups.
- **AWS IAM Identity Center permission set assignments**, IAM roles, policies, and trusts.
- **Azure RBAC role assignments**, group permissions, inherited scopes, and Microsoft Entra identities.
- **Google Cloud IAM allow policy bindings**, roles, conditions, and impersonation rights.
- Resource-based policies, cross-account/cross-tenant links, cloud-local accounts, guests, and third parties.
- **Managed identities, service accounts, workload federation**, access keys, or automation secrets.
- Issued tokens/role sessions; policies may not immediately halt every existing session.

**Ultimate objective:** Not merely "a manager clicked confirm," but **valid permissions are retained, unneeded permissions are revoked, exceptions are governed, and outcomes are proven at target clouds**.

### 1.1. Expected learner outcomes

After this lesson, learners will be able to:

1. Distinguish **access review**, **access certification**, **access request**, **audit log review**, and **effective permission analysis**.
2. Inventory all identities, resources, entitlements, and grant paths requiring review.
3. Design periodic and event-driven **Joiner–Mover–Leaver** campaigns prioritized by risk.
4. Understand key differences across AWS, Azure/Microsoft Entra, and Google Cloud.
5. Structure Keep, Revoke, Modify, or Exception decisions with approvals, deadlines, and accountable owners.
6. Automate **desired – assigned – effective access** reconciliation, curbing privilege accumulation and escalation.
7. Gather audit-ready evidence without exposing tokens, secrets, or unnecessary data.

## 2. Distinguishing review, certification, and revocation

| Activity | Question | Output |
| --- | --- | --- |
| **Access request/approval** | Should new permissions be granted? | Approval or denial prior to provisioning |
| **Provisioning/deprovisioning** | How are changes applied at the target? | Roles, bindings, groups, or accounts modified |
| **Access review** | Does existing access remain necessary and properly scoped? | Decision with owner and justification |
| **Access certification/attestation** | Which authorized party attests to access status based on what evidence? | Auditable attestation record |
| **Permission analysis** | What can a subject actually do, including indirect paths? | Effective permission analysis results |
| **Audit/event review** | When were permissions used or altered? | Traces and risk signals |
| **Reconciliation** | Does cloud state match desired state? | Discrepancies, remediation actions, readbacks |
| **Incident response** | If credential/access compromise is suspected, what must be blocked immediately? | Containment actions and investigation |

**Access reviews do not replace immediate JML deprovisioning.** Someone leaving today must not retain access waiting for next month's review campaign. Periodic reviews serve as an added layer catching drift, excess permissions, or missed access paths.

**Do not equate "revocation requested" with "revoked."** If a decision is Revoke while the assignment persists in the cloud, the control is incomplete. If the assignment is gone yet another role or resource policy grants equivalent access, further evaluation is required.

### 2.1. Identity-centric or resource-centric access reviews?

There are at least two complementary perspectives:

- **Identity-centric:** What permissions does one person or service account hold across clouds? Useful for Mover/Leaver, privilege accumulation, and reviewing a principal's full footprint.
- **Resource-centric:** Which humans or workloads can access a dataset, secret, subscription, project, or production environment? Useful for system owners and sensitive data.

Viewing only one angle creates blind spots. A partner granted direct access on a bucket will not appear in IdP group reports; conversely, someone holding permissions across many accounts requires a global review to spot separation-of-duties conflicts.

## 3. Data architecture for cloud access reviews

A high-quality campaign must know **identity sources**, **approved permissions**, **assigned permissions**, **practically usable permissions**, and **evidence sources**.

~~~mermaid
flowchart TD
    HR["HRIS / contractor registry<br/>Status and JML"] --> IGA["IGA / Review orchestrator<br/>Desired access and approvals"]
    OWN["Service catalog / CMDB<br/>Resource and workload owners"] --> IGA
    IDP["IdP / Directory / SCIM<br/>Users, groups, memberships"] --> COL["Entitlement collectors"]
    AWS["AWS IAM + Identity Center<br/>Roles, assignments, trusts"] --> COL
    AZ["Azure RBAC + Entra<br/>Role assignments, groups"] --> COL
    GCP["Google Cloud IAM<br/>Bindings, impersonation"] --> COL
    WK["Workload registry<br/>Service accounts, CI, keys"] --> COL
    COL --> NORMAL["Normalize principals + grants<br/>Scope, source, conditions"]
    NORMAL --> IGA
    IGA --> REV["Accountable reviewer<br/>Keep / Revoke / Modify / Exception"]
    REV --> EXEC["Provisioning / Cloud IAM APIs<br/>Execute changes"]
    EXEC --> VERIFY["Readback + effective-access checks"]
    VERIFY --> AUD["Audit evidence / SIEM"]
    VERIFY --> IGA
~~~

This diagram is a logical model. No single API or tool enumerates every **effective permission** completely across all three clouds. Combine appropriate sources, inheritance models, and provider-specific limitations.

### 3.1. Minimum inventory for an entitlement

| Field | Content to store | Why it is needed |
| --- | --- | --- |
| Stable principal ID | Human/workload ID in authoritative source | Avoid relying on mutable emails or names |
| Principal type | Employee, contractor, guest, service account, workload | Select the right owner and review flow |
| Issuer/source | IdP, tenant, CI OIDC issuer, or cloud-local | Know authentication and revocation paths |
| Target ID | AWS account, Azure subscription, GCP project/resource | Identify exact boundary |
| Resource scope | Organization/folder/project/resource group/resource | Spot inherited or overly broad permissions |
| Role/policy/permission ID | Attached permission set | Assess function and risk |
| Grant source | Direct, group, nested group, trust, resource policy | Know where to apply revocation |
| Conditions/expiration | Context, JIT, duration | Assess remaining validity |
| Business justification | Tasks and business purpose | Answer whether access is still needed |
| Owner and reviewer | Service/data owner and attesting reviewer | Curb rubber-stamping approvals |
| Source approval/event | Ticket, Joiner/Mover/Leaver, contract | Provide trustworthy decision origin |
| Last used (if available) | Activity signal from available sources | Spot excess access; insufficient alone to decide |
| Verification status | State after applying decision | Separate review from execution |

Protect the entitlement inventory because it reveals IAM structure, sensitive resources, and potential abuse paths.

### 3.2. Stable identifiers and stale data

Emails, display names, and titles can change. For humans, correlate **employee ID + issuer + subject** per authoritative data; for workloads, use **workload ID + owner + issuer/subject or cloud principal ID**. Never merge two principals merely due to matching emails or names.

Reviews must also record the **snapshot timestamp** of entitlements. If inventory was collected yesterday yet a role changed this morning, reviewers need visibility or warnings about post-snapshot changes to avoid certifying obsolete states.

## 4. Desired, assigned, and effective access

These three layers must never be conflated:

1. **Desired access:** Permissions authorized by the organization based on human/workload status, duties, approvals, scope, and duration.
2. **Assigned access:** Group memberships, role assignments, IAM bindings, policies, trusts, keys, or direct grants currently configured.
3. **Effective access:** Actions a principal is actually allowed to execute after accounting for inheritance, denies, conditions, resource policies, sessions, and service rules.

An assigned grant currently blocked by a policy remains **configuration requiring inventory**; it could become active if guardrails change. Conversely, removing one direct grant is insufficient if permissions remain via groups or impersonation.

### 4.1. Discrepancy calculation model

~~~text
Principal = (issuer, stableSubject, identityType)
Grant = (principal, roleOrPermission, resourceScope, grantSource, conditions)

Desired = entitlementsFromApprovedBusinessPolicy(principal)
Assigned = entitlementsDiscoveredAtCloudTargets(principal)

CandidateStale = normalize(Assigned) - normalize(Desired)
CandidateMissing = normalize(Desired) - normalize(Assigned)

For each candidate:
    evaluateInheritanceAndAlternativePaths()
    validateBusinessContextAndRisk()
    decideActionAndRecordOwner()
    applyChangeAtCorrectTarget()
    verifyActualAndEffectiveAccess()
~~~

This is **business pseudocode**, not a formula deriving full effective access. A `Reader` role on a project differs in scope from the same role name at the organization level; identical permissions can arise via multiple paths; some policies evaluate runtime conditions.

### 4.2. Indirect access must be made visible

Easily overlooked paths:

- Nested groups or out-of-sync IdP memberships.
- Parent-scope roles inherited down to child resources.
- Centralized permission sets/assignments paired with target-account IAM roles.
- Resource-based policies granting cross-account access.
- Service account impersonation or permission to assume another role.
- Principals able to edit policies/roles or read secrets containing powerful credentials.
- Guests, cloud-local users, and external identities absent from HRIS.
- Temporary sessions issued before role/trust revocation.

Reviews must inspect **privilege escalation paths**, not only roles named Administrator, Owner, or Editor.

## 5. When should reviews be conducted?

Reviews include both **periodic** and **event-driven** cycles. Cadence should follow risk and governance requirements rather than forcing one schedule onto all permissions.

| Subject | Common triggers | Priority level |
| --- | --- | --- |
| Privileged admin in production | Frequent reviews, post-elevation or post-incident | Very high |
| Modify IAM, trust, secrets, keys | Short cycles and after configuration changes | Very high |
| Cross-tenant/cross-account access | When contracts or trusts change; periodic review | High |
| Guests/contractors | Contract end date, sponsor change, review cycle | High |
| Workloads with production access | When repo, issuer, owner, service, or environment changes | High |
| Employees changing groups/roles | Immediately upon Mover effective time | Based on affected permissions |
| Offboarding employees | Immediately upon Leaver effective time, prioritizing blocking access | Urgent |
| Scoped dev read-only access | Periodic per policy | Lower |
| Ownerless accounts/projects | Upon orphan detection or organizational change | High |

Internal examples might schedule **monthly** reviews for production admin privileges, **quarterly** for sensitive access, and **semi-annually** for lower-tier access. These are **policy illustrations**, not mandatory frequencies across all compliance standards. Set real schedules based on risk, commitments, and applicable legal/audit requirements.

### 5.1. JML event-driven reviews cannot wait for schedules

**Joiner:** After granting access, check recipient, scope, approvals, and unneeded permissions.  
**Mover:** Upon duty change, recompute desired access; revoke old permissions and review new ones before or concurrently with granting.  
**Leaver:** Block authentication/re-issuance and revoke target cloud permissions immediately per procedure; retrospective reviews verify no overlooked access paths remain.

Other review-triggering events: resource owner changes, workload migrations, CI repository restructuring, trust policy edits, credential exposure, partner contract completion, or resource data-classification changes.

## 6. End-to-end access review process

~~~mermaid
flowchart TD
    S["Define scope, timing, and objectives"] --> I["Inventory principals, resources, grants, and owners"]
    I --> N["Normalize and classify risk"]
    N --> R["Assign appropriate reviewers + context"]
    R --> D{"Decision"}
    D -->|Keep| K["Confirm justification, scope, and next review date"]
    D -->|Revoke| X["Revoke at exact grant source"]
    D -->|Modify| M["Narrow/adjust role, scope, duration"]
    D -->|Exception| E["Approve exception with owner + expiry"]
    X --> V["Read back cloud state and effective access"]
    M --> V
    E --> V
    K --> A["Store evidence and monitor changes"]
    V --> Q{"Result achieves desired state?"}
    Q -->|Yes| A
    Q -->|No| F["Remediation failure / escalation"]
    F --> V
~~~

### 6.1. Phase 1 — Campaign setup

Clearly define:

- Target clouds/tenants/accounts/subscriptions/projects, roles, and sensitivity levels.
- Which humans or workloads are in scope; how external principals are handled.
- Inventory/snapshot timestamp and completion deadline.
- Data/resource owners, reviewers, and decision executors.
- Rules for missing owners, unresponsive reviewers, or disputes.
- Mandatory evidence required before campaign closure.

Avoid vague lists saying "cloud access" without **scope and permission types**; reviewers will not know what they are actually attesting to.

### 6.2. Phase 2 — Collection, normalization, and prioritization

Collectors must pull permissions from the right systems: IdP/groups, provider-specific IAM, resource policies, and relevant workload identities. Then consolidate records onto the same stable principal ID without **losing grant source or scope**.

Risk prioritization factors: production, sensitive data, IAM mutation rights, external trusts, long-lived credentials, privileged sessions, time since last review, and separation-of-duties conflicts.

### 6.3. Phase 3 — Accountable decision-making

Reviewers need to see **executable roles and actions**, not cryptic role names alone. They must know:

- Which person or workload is this, and are they still active?
- Where does the permission originate, and which systems/data does it affect?
- Does this subject have a specific duty requiring this permission?
- Does the permission exceed needed scope or duration?
- Are there **Separation of Duties (SoD)** conflicts or indirect escalation paths?
- If revoked, which services risk disruption and what is the handover plan?

For elevated permissions, require an **independent reviewer** or secondary approval per policy. Never let a principal self-certify their own privileged permissions.

### 6.4. Phase 4 — Controlled execution

Common decisions include:

| Decision | Meaning | Next action |
| --- | --- | --- |
| **KEEP** | Permission matches current need and scope | Record justification, owner, next review/expiry |
| **REVOKE** | No longer needed or unapproved | Remove membership/assignment/binding/trust/key at authoritative source |
| **MODIFY** | Access needed yet overly broad | Adjust role, resource scope, conditions, or lifetime |
| **EXCEPTION** | Cannot adjust immediately for valid reason | Document risk, mitigations, owner, approver, deadline |
| **ESCALATE** | Missing context or disputed/urgent | Route to appropriate authority; keep status incomplete |

**Silence must never automatically default to KEEP.** If a reviewer does not respond, policy must define reminders, escalation, and risk-mitigation steps for sensitive permissions. For critical workloads, do not auto-delete permissions risking production outages without checking dependencies; equally, high-risk access must not persist indefinitely out of fear of disruption.

### 6.5. Phase 5 — Verification and closure

After REVOKE/MODIFY:

1. Read back IAM configuration at target clouds.
2. Confirm whether direct, group, inherited-scope, or trust access paths remain.
3. Check effective access using provider tools or permitted test cases.
4. Handle issued sessions/tokens per actual mechanics; note limits if immediate revocation is unsupported.
5. Store timestamped evidence, target system, result, and executor.
6. Close as complete only when verification policy is met; exceptions must carry owner and deadline.

## 7. Who should be the reviewer?

| Role | What they can confirm | Limits of responsibility |
| --- | --- | --- |
| **Line manager** | Does the employee still perform duties needing access? | May not understand detailed IAM actions/resources |
| **Application owner** | Does the workload or user need access for the application? | Cannot unilaterally waive security risks |
| **Data owner** | Are data processing purpose and access level valid? | Needs an IAM specialist to explain technical scope |
| **Cloud platform owner** | Do role/scope align with architecture and operations? | Cannot guess every individual's business need |
| **Security/IAM reviewer** | Privilege escalation, trusts, SoD, and policy drift | Cannot infer every product team's business duties |
| **Third-party sponsor** | Does the guest/partner retain valid need and contract? | Cannot self-grant beyond approved scope |
| **Workload owner** | Is the service still running, its dependencies, and machine permissions? | Needs cloud collectors to verify actual permissions |

**Reviewers must hold authority and sufficient context.** For sensitive production permissions, use two-stage attestation: business/data owner confirms need; IAM/security confirms technical scope and risk.

### 7.1. Handling missing owners

An ownerless account or service account is **an issue to remediate**, not a reason to skip review. You can:

1. Trace account creation origin, audit logs, and service catalogs.
2. Assign an interim owner under approved governance authority.
3. Restrict permissions/risk while verifying dependencies.
4. Update the inventory and last review date.
5. If no valid workload remains, perform controlled decommission/deprovisioning.

Avoid keeping permissions "because we don't know who uses it," especially for privileged roles, service account keys, or cross-account trusts.

## 8. AWS: reviewing permissions across accounts and organizations

AWS offers numerous grant paths. A campaign inspecting only **IAM users** misses IAM roles, IAM Identity Center, federation, cross-account access, and resource policies.

### 8.1. Objects to inspect

| AWS object | What to review |
| --- | --- |
| **IAM Identity Center** | Users/groups, AWS account assignments, permission sets, and account scopes |
| **IAM roles** | Trust policies, identity-based permissions, who can assume the role |
| **IAM users and access keys** | Are users still needed; do keys have owners/rotation? |
| **Identity-based policies** | Action/resource wildcards, IAM mutation permissions, conditions |
| **Resource-based policies** | Permissions granted to external principals/accounts on supported services |
| **AWS Organizations / SCP** | Which guardrails cap permissions; never mistake SCPs for grants |
| **Sessions/role assumptions** | Issued STS sessions, source identity, and expiration |
| **Workload identities** | EC2 instance profiles, Lambda/ECS/EKS roles, CI/CD federation |
| **Root/break-glass** | Protection, usage controls, and dedicated review procedures |

Removing a **permission set assignment** in IAM Identity Center does not eliminate other permission paths inside an account. When removing membership, still check direct role trusts, local IAM users, and grants outside IAM Identity Center.

### 8.2. Related tools and signals

**AWS IAM Access Analyzer** assists with policy analysis and access findings per tool capabilities—such as external access, policy validation, or supported access analyses. **CloudTrail** supplies API and IAM change trails when logging is properly configured.

**Last accessed / recent usage data** helps prioritize reviews yet is never absolute proof a permission is never needed: log completeness, recorded action types, observation windows, and workload schedules can leave gaps. Do not delete a disaster-recovery job's role merely because it had no events for a few weeks.

### 8.3. Example AWS cross-account access

A partner holds an IAM role in their account trusted to assume a data-reading role in your enterprise AWS account. Reviews must answer:

1. Are the partner and contract still valid?
2. Which source principals can assume, and is the trust overly broad?
3. Which actions/resources does the target role permit?
4. Is there a third-party differentiation control preventing **confused deputy** where context requires it?
5. Can other sources assume the same role or share the same resource policy?
6. If the decision is REVOKE, who edits trust and checks active sessions?

Deleting an employee group in the corporate IdP **does not revoke** cross-account trusts granted to partners.

## 9. Azure/Microsoft Entra: access reviews and Azure RBAC

In Microsoft environments, distinguish three layers:

- **Microsoft Entra ID:** Identities, groups, guests, applications, and supported governance/access-review features.
- **Azure RBAC:** Security principal role assignments at management group, subscription, resource group, or resource.
- **Service and data-plane permissions:** E.g., storage data-read permissions or application-managed permissions; review via dedicated mechanisms.

### 9.1. Microsoft Entra access reviews

**Microsoft Entra ID Governance / access reviews** support access attestation across groups, applications, and certain privileged administration scopes depending on product, configuration, and licensing. Never assume an Entra access review campaign automatically enumerates, evaluates, and revokes all direct Azure RBAC assignments and data permissions.

Where organizations use this mechanism, campaigns can assign managers, owners, or designated reviewers to inspect eligible memberships/assignments with outcome tracking and decision enforcement. Exact capabilities and auto-apply behavior depend on object type and configuration.

### 9.2. Azure RBAC by scope

~~~text
Azure RBAC assignment
    = (principal ID, role definition ID, scope)

Common scopes:
    management group
      -> subscription
        -> resource group
          -> resource
~~~

A **Reader** role on a resource group differs from Reader across a whole subscription; assignments at parent scopes inherit downward to resources. Reviews must:

- Capture full principal ID, role ID, and scope.
- Separate directly assigned permissions from inherited permissions.
- Distinguish **Azure RBAC roles** from **Microsoft Entra directory roles**.
- Separate management-plane permissions from data-plane permissions.
- Check assignment conditions, deny assignments, or applicable constraints where supported.
- Review principals capable of modifying IAM or assigning roles to others.

### 9.3. Managed identities and service principals

A **system-assigned managed identity** usually shares its lifecycle with one resource. A **user-assigned managed identity** has an independent lifecycle and can be shared across resources. Deleting an app may leave user-assigned identities and RBAC assignments intact.

Workload reviews must examine: owner, consuming apps, role scopes, federated identity credentials, remaining client secrets/certificates, source principal permissions, and self-assignment/escalation capabilities.

### 9.4. Guests and partners

Guest accounts require a **sponsor**, access rationale, resource scope, and contract end date. Never treat a partner still authenticating at their own IdP as a reason to retain an RBAC role. Target-tenant access must be approved by data/resource owners and revoked once no longer needed.

## 10. Google Cloud: reviewing IAM bindings and access boundaries

Google Cloud typically grants permissions through **IAM allow policy bindings**: roles attached to principals at organization, folder, project, or supported resources. Account for parent-scope permissions, conditions, deny policies, and applicable organizational constraints.

### 10.1. Objects to review

| Google Cloud object | Question |
| --- | --- |
| **IAM allow binding** | Which principal holds which role, at which scope? |
| **Basic/predefined/custom roles** | Does the role exceed minimal permissions? |
| **IAM Conditions** | Do conditions genuinely constrain scope and time as intended? |
| **Inherited bindings** | Do folder/organization roles cascade down into projects? |
| **IAM deny / organization constraints** | Which permissions/configs are blocked; do not mistake restrictions for grants |
| **Service accounts** | Owners, data roles, and workloads using this identity |
| **Service account impersonation** | Who can mint credentials or act under a stronger service account? |
| **Workforce/workload federation** | Pools/providers, issuers, attribute mappings, principals, and IAM bindings |
| **Service account keys** | Are static keys still needed, with owners and rotation? |

### 10.2. Analysis tools

Features within **Google Cloud Policy Intelligence** (such as Policy Analyzer and IAM Recommender, subject to support and current access capabilities) can help uncover permission paths or suggest trimming permissions. Evaluate suggestions in business context: rarely used roles may protect emergency tasks or infrequent scheduled jobs.

A binding at the project level must not be evaluated in isolation from bindings inherited from folders/organizations. Likewise, a narrow direct role does not rule out a principal **impersonating** a powerful service account.

### 10.3. Example service account via CI/CD

An external pipeline is allowed to impersonate a service account to deploy to staging. During review, inspect:

- Which OIDC issuer and subject/environment are trusted?
- Which service accounts can the source principal impersonate?
- Which project roles/bindings does the target service account hold?
- When a repository is renamed or retired, are trusts and bindings updated/deleted?
- Do static keys for the same service account exist outside federation?

**Deleting a pipeline does not automatically revoke service account IAM bindings.** Manage principal, role, and trust lifecycles separately.

## 11. Permissions via IdP, SSO, SCIM, and groups

In enterprise architectures, HRIS supplies HR status; IdP manages users/groups; SSO handles sign-in; SCIM or provisioning APIs sync users/groups in supported services; and cloud IAM assigns roles and evaluates permissions.

### 11.1. Why IdP-only reviews are insufficient

A principal may:

- Belong to a group mapped to a role.
- Hold a direct role assignment in the cloud.
- Possess a cloud-local user or independent access key.
- Be permitted via a bucket's resource policy.
- Hold permission to assume roles, impersonate service accounts, or use partner accounts.
- Retain a session issued prior to group removal.

Removing membership from an IdP group resolves only **one grant path**. Review outcomes must reconcile against target clouds.

### 11.2. SCIM is not an inventory tool for every IAM entitlement

**SCIM** primarily creates, updates, and disables users/groups in supported systems. SCIM can be part of provisioning, yet is not a universal API to automatically modify **every** AWS IAM trust, Azure RBAC assignment, or Google Cloud IAM binding.

Where a cloud does not sync the target entitlement type via SCIM, IGA must invoke dedicated authorization connectors/APIs and then read back target state.

### 11.3. Role mapping and ABAC attributes

Reviews need visibility into mappings from groups/attributes to cloud roles:

~~~yaml
# Policy pseudocode, not directly deployable config
source:
  identityType: employee
  group: platform-readers
target:
  cloud: azure
  scope: resource-group:platform-dev
  role: Reader
governance:
  owner: platform-team
  approval: standard-access-policy
  reviewCadence: risk-based
~~~

When permissions rely on attributes such as department, project, or environment, know which source updates those attributes and whether principals can edit them to gain permissions. Reviewing ABAC goes beyond inspecting roles: review **the attributes and conditional policies** producing access.

## 12. Access reviews for workloads and service accounts

**Non-human identities** often lack a direct line manager like employees, yet can hold extensive production permissions and survive long after a service stops. Never exclude them from access reviews just because they are absent from HRIS.

### 12.1. Workload lifecycle sources

Authoritative sources include service catalogs, CMDBs, repositories, CI/CD systems, deployment registries, or approval workflows. A record needs:

| Field | Purpose |
| --- | --- |
| Workload ID and cloud principal ID | Ties technical identity to service |
| Primary and backup owners | Assigns accountability for review/remediation |
| Runtime / repository / environment | Confirms the workload still exists |
| Issuer/subject or identity metadata | Verifies issued trusts |
| Cloud account/project/subscription | Defines exact boundary |
| Roles, bindings, policies, impersonation | Full set of actual access paths |
| Credential type, TTL, key age | Separates short-lived credentials from static keys |
| Last deployment / usage | Reference signal, not decisive proof |
| Lifecycle state and retirement date | Triggers workload Mover/Leaver |

### 12.2. Reviewing a CI/CD pipeline

A pipeline deploying only to staging should not hold production IAM modification roles. Reviewers must check **both sides**:

1. **Trust:** OIDC issuer, audience, subject, repository, branch/environment, and who can edit the pipeline.
2. **Permissions:** Which actions/resources the target role allows; can it impersonate a stronger principal?

If a repository was archived yet trust still allows the whole CI organization to assume the role, that is **residual access** regardless of short token TTL. Revoke trust and target access when no longer needed, and verify new tokens cannot obtain out-of-scope sessions.

### 12.3. When a workload-owning employee leaves

An engineer's Leaver event may require **transferring service account and pipeline ownership**, inspecting access keys they managed, and reviewing workflow edit permissions. Legitimate services should keep running via dedicated identities. **Never keep using a departed employee's personal tokens** just to avoid application disruption.

### 12.4. Do not automatically delete shared roles

If service A retires, typically revoke A's specific role bindings, trusts, and credentials. Do not delete a role definition validly used by services B and C. Conversely, if a role is no longer needed by any valid subject/application, route it into role retirement after dependency analysis.

## 13. Privileged access and indirect privilege escalation

Risk is not limited to roles named Owner/Administrator. These capabilities require high-risk reviews:

| Capability | Why it is especially sensitive |
| --- | --- |
| Edit IAM policies, roles, trusts, or assignments | Principal can grant itself new permissions |
| Create access keys/service account tokens | Can mint credentials acting as a strong subject |
| Impersonate service accounts or assume privileged roles | Creates indirect privilege escalation path |
| Read production application secrets | Can reuse credentials of other workloads |
| Modify CI/CD workflows or production IaC | Can execute code under deployment roles |
| Delete backups, alter audit logging | Impedes recovery and investigation |
| Administer identity providers or high-privilege groups | Alters who qualifies to receive permissions |
| Grant cross-account/cross-tenant access | Opens access from external trust domains |

### 13.1. Separation of Duties (SoD)

**SoD** prevents one principal from controlling conflicting functions—such as both self-approving and executing high-risk production changes. Reviews must examine **combinations of permissions**, not just individual roles in isolation.

For example, someone authorized both to approve IAM Administrator requests and to edit the group receiving Administrator holds conflicting capabilities capable of bypassing approval controls.

### 13.2. Privileged Identity Management, JIT, and break-glass

Privileged access should use time-bound, approved, MFA-enforced, audited mechanisms where supported. Distinguish **JIT access** (time-bound entitlement lifecycle) from **temporary credentials** (time-bound session proof); review both.

**Break-glass** accounts or emergency roles are rarely used yet remain valid in recovery architectures. Never auto-revoke solely because `last used` is zero; maintain owners, activation policies, periodic tests, and per-use logging.

## 14. Reviewing third-party and external user access

Partners and contractors may integrate via SAML/OIDC, guest accounts, workforce federation, or cross-account trusts. Risk arises when a contract expires while the source principal still authenticates or target permissions remain unremoved.

An external identity access review should verify:

1. **Internal sponsor** remains active and accountable.
2. **Partner organization** and trusted identity source.
3. **Specific purpose:** project, data, support ticket, contract.
4. **Minimal scope and role**, avoiding organization-wide grants when one resource suffices.
5. **Start/end dates**, review date, and agreement status.
6. **Revocation evidence** when the sponsor changes, contract ends, or principal exits eligible groups.

Do not rely completely on promises that "the partner will disable their departed staff." The cloud-owning enterprise needs internal Leaver triggers and target revocation mechanisms.

## 15. Conditional ABAC reviews and inherited policies

With **Attribute-Based Access Control (ABAC)**, permissions arise from conditions over principal, resource, and request attributes—for example, allowing a workload to read data when its team matches the resource's owner-team label.

~~~yaml
# Policy pseudocode, not directly usable on AWS/Azure/GCP
principal:
  status: active
  team: analytics
  workload: reporting-api
resource:
  environment: dev
  ownerTeam: analytics
request:
  action: reports.read
allowWhen:
  - principal.status == active
  - principal.team == resource.ownerTeam
  - resource.environment == dev
~~~

Reviews must confirm:

- Which attribute source is authoritative? Who may modify it?
- On human/workload Mover, are attributes updated and synced on time?
- Can resource tags be self-modified by the principal to gain broader access?
- Do other allow policies bypass this condition?
- How do parent-scope permissions or denies/guardrails affect the outcome?

**A tag editable by a workload itself must never be treated as an independent security basis certifying that workload's permissions.**

## 16. Handling review decisions and exceptions

Campaigns typically involve multiple concurrent outcomes; separate **business decision**, **execution status**, and **verification result**.

### 16.1. State model

~~~text
OPEN             Awaiting reviewer decision
DECIDED_KEEP     Approved to retain, with reason and expiration
DECIDED_REVOKE   Decision to remove permission
DECIDED_MODIFY   Decision to narrow/adjust permission
EXCEPTION        Exception with owner, risk acceptance, and deadline
APPLY_PENDING    Change currently executing
APPLIED          Cloud API reported change success
VERIFIED         Readback/effective access meets verified criteria
FAILED           Change or verification failed
ESCALATED        Requires additional authority to resolve
~~~

**APPLIED** does not prove effective access changed properly. Furthermore, a multi-grant campaign completes only once **every in-scope item** has a decision and revocations are verified or valid exceptions tracked.

### 16.2. What does a valid exception require?

For example, temporary admin access must stay extended to handle an ongoing incident. An exception must record:

- Exact permission, principal, resource scope, and specific risk.
- Business justification, ticket, requester, and authorized approver.
- Mitigations such as MFA, action restrictions, and session monitoring.
- Exception end date and mandatory action upon expiration.
- Monitoring owner, re-review timestamp, and closure evidence.

Never leave open-ended "unknown" or "to avoid breaking things" exceptions for sensitive production permissions.

### 16.3. Reviews must not break services

When a role has not been used recently, before revoking:

1. Check task schedules (backups, disaster recovery, quarterly batches).
2. Identify workload dependencies and owners.
3. Propose replacing broad roles with narrower permissions if possible.
4. Execute changes under controlled rollout, rollback capability, and monitoring.
5. Verify required actions continue working while out-of-scope actions are denied.

Safety does not mean deleting every permission missing from logs. Good reviews balance **reducing excess privileges** with **preserving legitimate business capabilities**.

## 17. Automation and idempotent remediation

Review automation scales across thousands of entitlements, yet **critical decisions require appropriate evidence and approvals**. Never build a system that auto-revokes production blindly, ignoring owners, concurrent changes, or dependencies.

### 17.1. Workflow pseudocode

~~~text
campaign = createReviewCampaign(scope, snapshotTime, riskPolicy)
entries = collectAndNormalizeEntitlements(campaign.scope)

for entry in entries:
    identity = resolveStablePrincipal(entry)
    owner = resolveResponsibleReviewer(entry.resource, identity)
    approved = calculateDesiredAccess(identity, entry.resource)
    actual = queryActualGrants(entry.resource, identity)
    risk = classifyRisk(entry, actual, approved)

    decision = requestAndValidateReview(owner, entry, risk)
    recordDecisionWithEvidence(campaign, entry, decision)

    if decision in {REVOKE, MODIFY}:
        if targetStateChangedSinceSnapshot(entry):
            refreshAndReapproveIfNeeded(entry)
        applyIdempotentChange(entry, decision)
        verify = readBackAndAssessEffectiveAccess(entry)
        if verify.matchesApprovedState:
            markVerified(entry, verify)
        else:
            recordExceptionWithOwnerAndDeadline(entry, verify)
    else if decision == KEEP:
        scheduleNextReview(entry)
    else:
        escalateForResolution(entry)
~~~

This is system design pseudocode. Implementation must handle **pagination, rate limits, eventual consistency, concurrency, retries, and automation permissions** per provider.

### 17.2. Consistency safeguards

- **Idempotency:** Resubmitting the same decision must not create duplicate entitlements or unintended changes.
- **Optimistic concurrency:** Check whether grants/policies changed since the snapshot; avoid accidentally deleting newly approved grants.
- **Target-specific readback:** Read back the exact modified account/project/subscription.
- **Partial failure:** Azure succeeding while AWS fails must record per-target status; never mark the whole campaign successful.
- **Bounded retries:** Use backoff and escalation; never retry infinitely under admin rights.
- **Auditability:** Link source event, review decision, API call, and verification result.
- **Separation of duties:** Automation holds only the permissions needed to execute approved operations.

### 17.3. When effective access cannot be determined precisely

Sometimes tooling surfaces only **assigned grants** without deriving full resource conditions or live sessions. Never record VERIFIED based on unverified assumptions. Record **verification coverage**, unsupported paths, API limits, and accountable exceptions—especially critical for cross-account trusts, resource policies, and impersonation rights.

## 18. Audit evidence and privacy

A valid review record must show **who attested to what access, why, on which resources, when, and how the target system actually changed**.

### 18.1. Example audit record

~~~json
{
  "reviewId": "CLOUD-REVIEW-2026-Q4-0132",
  "sourceEvent": "JML-MOVER-0132",
  "principalId": "EMP-7316",
  "principalType": "employee",
  "target": {
    "provider": "aws",
    "resourceScope": "account:payments-production",
    "role": "payments-incident-operator"
  },
  "grantSource": "direct-account-assignment",
  "reviewer": "payments-service-owner",
  "decision": "REVOKE",
  "reason": "Transferred to analytics team, no longer holds production duties",
  "decisionAt": "2026-11-23T08:10:00Z",
  "execution": {
    "status": "APPLIED",
    "appliedAt": "2026-11-23T08:12:00Z"
  },
  "verification": {
    "status": "PENDING",
    "checkedAt": null
  }
}
~~~

**This is fictional data**, not raw AWS API fields or records. `verification.status = PENDING` indicates **completion cannot yet be concluded**, even though the revocation operation reported success.

### 18.2. Evidence to retain

| Evidence type | Example |
| --- | --- |
| Initial snapshot | Principal/role/scope/grant source at campaign start |
| Business basis | Duties, contract, JML ticket, owner |
| Decision trail | Reviewer ID, decision, rationale, timestamp |
| Additional approvals | Approvals for high privileges or exceptions |
| Change trail | Modified API/config, actor/automation, status |
| Readback | Actual permissions post-change, check timestamp |
| Effective-access evidence | Analysis, simulation, or permitted test results |
| Session/credential handling | Revoked/re-issuance blocked, remaining TTL/exceptions |
| Closure | VERIFIED, FAILED, or EXCEPTION status and owner |

Retain logs per approved data and audit policies; restrict log access proportionally to sensitivity. **Never store raw access tokens, passwords, access keys, refresh tokens, private keys, or raw SAML assertions** in review evidence.

### 18.3. Security boundaries and data minimization

Reviewers do not need to read every personal field in HRIS. Supply only employment status, business team, owner, and data required to make the decision. Restrict access to privilege reports; prevent a review campaign from exposing secret structures, privileged account lists, or customer data to unauthorized readers.

## 19. Practical scenario: Mover and orphan workload

A company runs the Learning application across AWS, Azure, and Google Cloud across three scopes:

| Scope | Function | Owner |
| --- | --- | --- |
| AWS account `payments-production` | Production transaction service | Payment Platform |
| Azure resource group `analytics-dev` | Analytics and testing | Data Platform |
| Google Cloud project `audit-reporting` | Curated log reporting | Security Operations |

Employee **Minh**, identity ID **EMP-7316**, is transferring from Payment Platform to Data Platform. Meanwhile, pipeline **learning-report-exporter** stopped operating yet its service account remains.

### 19.1. Pre-review snapshot

| Principal | Discovered permission | Grant source | Initial assessment |
| --- | --- | --- | --- |
| EMP-7316 | PaymentIncidentOperator in AWS production | Direct assignment | No longer matches new duties |
| EMP-7316 | Reader in analytics-dev | Data group | May keep if justified by work |
| EMP-7316 | IAM viewer in GCP audit-reporting | Old group binding | Check owner; appears excess |
| learning-report-exporter | Read objects and impersonate service account in GCP | Federation + IAM binding | Retired workload; must revoke |

**Never assume** a `Reader` role is always harmless: broad scope, inherited rights, or access to sensitive data can still make it risky.

### 19.2. Reviewers make decisions

The Payment owner confirms Minh changed teams and chooses **REVOKE** for production access. The Data owner confirms Reader in the dev resource group remains needed with limited scope and chooses **KEEP**. The Security owner checks GCP permissions and decides **REVOKE** if unneeded. The Platform owner confirms the pipeline retired, authorizing deletion of invalid trusts and service account impersonation.

### 19.3. Remediation and verification

~~~mermaid
sequenceDiagram
    participant H as HRIS / Service catalog
    participant G as Review orchestrator
    participant O as Business / resource owner
    participant C as Cloud IAM target
    participant A as Audit
    H->>G: Mover and workload retirement
    G->>C: Query actual grants/trusts
    C-->>G: Entitlements + scopes
    G->>O: Assign permissions for review with risk context
    O-->>G: Keep / Revoke / Modify
    G->>C: Revoke invalid grants and trusts
    C-->>G: API applied
    G->>C: Readback + check effective access
    C-->>G: Actual outcome
    G->>A: VERIFIED or EXCEPTION with evidence
~~~

After execution, check remaining access via inherited scopes and alternate grant paths. If a cloud session issued prior to Mover remains live, document handling and expected expiration instead of equating assignment removal with instant session termination.

### 19.4. Changes occurring mid-review

Suppose the team granted Minh an approved new permission after snapshot time. Automation must not blindly diff two stale snapshots and accidentally revoke the new grant. Verify **event origin and entitlement version** before applying changes. If the new access is valid, the reviewer re-confirms actual scope.

### 19.5. Final outcome

The Mover and workload retirement events are considered resolved from a control standpoint only when:

- Invalid old permissions are revoked at each target cloud.
- The workload holds no unintended federation/impersonation paths.
- Retained permissions have clear justification and owners.
- Sessions/tokens that cannot be invalidated immediately are governed and monitored.
- Readback/verification results and exceptions carry audit evidence.

## 20. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Exporting only IdP user lists | Misses cloud-local users, direct roles, and cross-account trusts | Collect actual grants across target clouds |
| Showing reviewers only role names | Cannot understand actual scope and actions | Display principal – role – resource – conditions – risk |
| Manager certifies all of their own access | Lacks independence, especially for high privileges | Assign independent authoritative reviewers by risk |
| No response defaults to Keep | Stale access persists indefinitely | Escalation, deadlines, and clear default handling policies |
| Removing group without readback | Direct/inherited permissions may persist | Reconcile at target and check effective access |
| Marking complete on HTTP 200 | Sync errors, policy drift, or live sessions missed | Separate APPLIED from VERIFIED |
| Using last-used as sole revocation criterion | Removes legitimate batch job, DR, or break-glass access | Combine owner, purpose, and task schedules |
| Excluding workloads/service accounts from campaigns | Orphan keys/roles lack accountability | Dedicated workload registry, owners, and reviews |
| Using one reviewer across all clouds | Misunderstands another provider's RBAC and scopes | Route to exact resource/data/IAM owners |
| Confusing SCP/deny with granted permissions | Misjudges effective permissions | Distinguish Allow layers from restriction layers |
| Ignoring service account impersonation | Principals retain indirect escalation paths | Analyze both source and target principals |
| Open-ended exceptions | Privileged access persists uncontrolled | Owners, approvals, expirations, and closure tracking |
| Running only periodic reviews disconnected from JML | Leavers wait until next review cycle | Event-driven revocation plus verification reviews |
| Failing to handle grants changed post-snapshot | Automation accidentally deletes valid new permissions | Concurrency/version checks and re-approval |
| Completing reviews without saving evidence | Cannot prove access was revoked | Decision trails, change logs, and readbacks |

## 21. Operational metrics and targets

| Metric | Meaning | Note |
| --- | --- | --- |
| **Coverage** | Percentage of in-scope accounts/projects/resources and principals inventoried | Do not count IdP identities alone |
| **On-time review completion** | Percentage of reviews decided before deadline | Not synonymous with remediation finished |
| **Verified remediation rate** | Percentage of REVOKE/MODIFY decisions verified at target | Count VERIFIED only, not APPLIED |
| **Stale grant count** | Invalid permissions still existing | Segment by privilege tier and environment |
| **P95 revoke time after Leaver** | From Leaver effective time until verified revoked | Segment by cloud and permission type |
| **Orphan principal rate** | Service accounts/guests/roles lacking valid owners | Prioritize privileged principals |
| **Privileged access review coverage** | Percentage of IAM mutation, secret, and prod admin roles reviewed | Include indirect paths |
| **Exception age** | How long exceptions remain open | Prevent overdue exceptions |
| **Policy drift count** | IAM edits outside approved sources | Requires inspection and recertification |
| **Reviewer disagreement / escalation** | Cases lacking context or disputed | Signals improvements needed in role catalog |
| **False-positive revoke / disruption** | Incorrect removals disrupting work or services | Measure to improve context and dependency data |
| **Repeat stale grants** | Old permissions reappearing after remediation | Check unfixed provisioning or grant sources |

A system boasting 100% review completion while production access marked Revoke remains unapplied **is not an effective review system**. Reports must present **decisions**, **execution**, and **verification** together.

## 22. Self-check exercises

### Exercise 1 — Mover updated IdP group

An employee transfers teams; the old IdP group was removed, yet an AWS IAM role still lets them assume via a different trust.

**Question:** Can the Mover event be certified complete?

**Answer:** Not yet. Determine whether that trust and permission path remain valid, revoke if unapproved, address old sessions as supported, and verify at the target AWS account.

### Exercise 2 — Azure Reader at which scope?

A reviewer sees a `Reader` role without seeing principal ID or scope. Someone argues it can be kept because the role is "read-only."

**Answer:** Insufficient information. You need role ID, scope, inherited permissions, data sensitivity, owner, and purpose. Reader at a parent scope can expose far more resources than an assignment on a dev resource group.

### Exercise 3 — Google service account unused recently

A service account is used solely for disaster recovery, so it does not appear in recent usage logs.

**Answer:** Do not automatically revoke. Confirm the DR runbook, owner, truly required permissions, credential protection, and testing schedule; tighten excess permissions or adjust after proper review.

### Exercise 4 — Reviewer selects Revoke yet campaign closes

A manager decides to revoke an Azure RBAC assignment. The permission-change API errors out, yet the campaign still displays Done.

**Answer:** Control failure. Separate decision from remediation, keep state as FAILED/ESCALATED, retry under control, and mark VERIFIED only when target Azure readback confirms permissions match desired state.

### Exercise 5 — Deleted pipeline

A CI/CD repository was archived, yet the Google Cloud federation provider still trusts the entire CI organization and the principal can still impersonate a service account with Editor.

**Answer:** Review trust, impersonation permissions, and the target service account's roles; revoke or narrow to exact scope, and verify token exchange and effective-access outcomes. Simply deleting the repo is insufficient.

### Exercise 6 — Production access exception

An engineer needs to keep admin rights for two extra days to resolve an incident, yet no expiration or clear approver is recorded.

**Answer:** Not yet a governed exception. Define minimal scope, independent approver, expiration, usage conditions, monitoring, and post-expiry verification.

## 23. Cloud access review implementation checklist

1. **Clear scope:** Accounts/subscriptions/projects, environments, principal types, and risk levels.
2. **Complete inventory:** Users, groups, roles, policies, trusts, resource grants, keys, service accounts, and external principals.
3. **Durable identifiers:** Link HRIS/IdP/workload registries via stable IDs and issuer/subject.
4. **Exact scopes:** Identify roles at organization, folder, subscription, resource group, or resource levels.
5. **Clear grant sources:** Direct, group-based, inherited, cross-account, impersonation, federation.
6. **Full context:** Job duties, owner, approval, sensitive data, start and expiration dates.
7. **Authoritative reviewers:** Business owners, data owners, security/IAM when needed; avoid self-attestation of privileges.
8. **Risk-based:** Dedicated controls for privileged, production, external, non-human, and break-glass access.
9. **Timely JML:** Joiner grants properly, Mover removes old access, Leaver revokes immediately without waiting for periodic reviews.
10. **Explicit decisions:** KEEP, REVOKE, MODIFY, EXCEPTION, or ESCALATE with rationale.
11. **No default Keep:** Ownerless permissions or overdue reviews must be remediated.
12. **Safe remediation:** Idempotent, checking post-snapshot changes and dependencies.
13. **Mandatory readbacks:** Query cloud state and effective access paths post-change.
14. **Sessions/credentials considered:** Never assume disabling IdP destroys every temporary credential.
15. **Time-bound exceptions:** Risk owner, approval, deadline, and mitigation plan.
16. **Safe evidence:** Record decisions, executors, timestamps, outcomes; never expose tokens/secrets.
17. **Feed back into design:** Fix root causes of excess permissions in role catalogs/provisioning rather than only cleaning up symptoms.

## 24. Summary

**Cloud access review** is the control loop verifying **the right human or workload – the right permissions – the right resources – at the right time** across AWS, Azure, and Google Cloud. It must encompass IdP/SSO/SCIM paths, role assignments, IAM bindings, trusts, resource policies, service accounts, workload federation, and indirect privilege escalation paths.

An effective process does not merely ask reviewers to click "Approve"; it connects **identity sources, JML state, entitlement inventories, accountable owners, decisions, remediation, and readbacks**. Within Joiner–Mover–Leaver, stale permissions must be revoked promptly rather than waiting for periodic review cycles. Outcomes carry audit value only when **actual permissions at target clouds are verified**, exceptions carry owners and deadlines, and all evidence is appropriately protected.
