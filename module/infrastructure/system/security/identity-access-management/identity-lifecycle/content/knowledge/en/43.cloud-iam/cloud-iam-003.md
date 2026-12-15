# Cloud role

**Chapter:** Cloud IAM  
**Topic:** Cloud role  
**Scope:** Designing, assigning, using, reviewing, and revoking roles for accessing cloud resources within the **Joiner–Mover–Leaver (JML)** identity lifecycle.

## 1. What is a cloud role and what problem does it solve?

A **cloud role** is a construct in an **Identity and Access Management (IAM)** system used to group or represent a set of access permissions. Depending on the provider, a role may be **an entity assumed by a principal to receive permissions for a session** (e.g., an AWS IAM role), or **a set of permissions assigned to a principal at a resource scope** (e.g., an Azure RBAC role, a Google Cloud IAM role). What they share is that a role expresses **which actions are permitted on which resources**, rather than granting isolated permissions piecemeal to each employee.

For example, an operations support team needs to view logs for the payment service in production. Instead of granting each person administrative privileges over the entire cloud account, the organization defines a **PaymentLogReader** role that allows reading logs only within the necessary scope and assigns it to personnel whose job requires it. When someone transfers teams or leaves the company, those associated permissions must be reviewed and revoked.

A cloud role is a foundational component of **Role-Based Access Control (RBAC)**, yet a role cannot prove who a user is on its own and does not automatically expire when HR data changes. The entire process must connect:

- **Identity source:** HRIS, partner management system, or workload registry; determines subjects and valid status.
- **IdP/SSO:** Authenticates users; can issue SAML assertions or OpenID Connect (OIDC) tokens for federation.
- **Provisioning/SCIM:** Synchronizes accounts and groups in supported target systems; may assist with permission mapping depending on integration.
- **Cloud IAM:** Evaluates roles, policies, scopes, trusts, and conditions upon resource access.
- **Identity Governance / Lifecycle:** Manages Joiner–Mover–Leaver, approvals, audit evidence, and reviews of residual access.

After this lesson, you should be able to distinguish roles from users/groups/policies, describe role mechanisms in AWS, Azure, and Google Cloud, design a role catalog following **least privilege**, explain how roles flow through JML steps, and verify that stale permissions are genuinely invalidated.

## 2. Distinguishing role, principal, policy, and assignment

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Identity** | Which person or workload exists in the system? | Employee with ID EMP-3021; application's service account |
| **Principal** | Which subject is making the request and being evaluated by IAM? | User, role session, workload principal |
| **Credential/session** | How did the subject prove identity, and for what duration? | SSO session, short-lived token, managed identity |
| **Permission** | Which atomic operation is permitted? | View logs, read object, deploy application |
| **Policy** | Which rule allows or denies under what conditions and scope? | Rule allowing only log reads on the dev project |
| **Role** | Which permission set or role entity represents an access responsibility? | PaymentLogReader, DeploymentOperator |
| **Group** | Which collection of principals manages membership? | Platform team group at the IdP |
| **Role assignment/binding** | Who is granted which role, at which scope? | Platform group assigned Reader on a resource group |
| **Trust/assume-role relationship** | Which source principal is allowed to receive permissions through a role? | CI/CD pipeline trusted to assume a deployment role |
| **Entitlement** | What effective access rights are currently granted to a principal? | Group membership, role assignment, IAM binding, access grant |

**A role is not synonymous with a group.** A group aggregates members; a role expresses access capabilities or a set of permissions. One group may receive multiple roles; one role may be used by multiple groups or principals. **A role is not synonymous with a policy**: on some platforms a role has policies attached to it, while on others the role itself is a collection of permissions referenced by a binding.

**A defined role does not mean a user has those permissions.** You must examine whether the principal is assigned/permitted to assume the role, the role's scope, conditions, and other policy layers. Conversely, deleting a role assignment in one place does not prove the principal lost all equivalent access if other bindings or access paths remain.

### 2.1. Three layers of authorization decisions

~~~mermaid
flowchart TD
    A["User / workload identity"] --> B["Authentication: IdP, federation, token"]
    B --> C["Principal recognized by cloud IAM"]
    C --> D["Role / group / trust / assignment"]
    D --> E["Permissions + scope + conditions"]
    E --> F{"Does IAM allow the request?"}
    F -->|Yes, not blocked by deny or other limits| G["Execute operation on resource"]
    F -->|No| H["Access denied and logged"]
    I["JML / IGA / access review"] -.-> D
    J["Organization-level policies / boundaries"] -.-> E
~~~

The diagram depicts logical controls, not a fixed policy evaluation order across all providers. Some systems feature **explicit denies**, organization-level restrictions, inherited permissions, or resource policies. You must understand how these layers combine to evaluate **effective permissions**.

### 2.2. Principal – action – resource – context thinking

An access request can be represented conceptually:

~~~text
canAccess(principal, action, resource, context)
    = identityIsValid(principal)
      AND sessionOrCredentialIsValid(principal)
      AND applicablePolicyAllows(principal, action, resource, context)
      AND NOT blockedByApplicableRestrictions(...)
~~~

This is **conceptual pseudocode**, not an algorithm replacing a provider's IAM engine. "Identity is still active" is an important signal, yet not every cloud service queries HRIS at API call time. Hence, grant/revocation workflows must execute at the IdP and target cloud systems while also accounting for already-issued sessions or credentials.

## 3. Two lifecycle perspectives for a role

When speaking of "cloud role lifecycle management," separate two things:

1. **Role definition lifecycle:** Designing permissions, approving, publishing, versioning, reviewing, and retiring a role. For example, updating a `LogReader` role when an application migrates to a different logging service.
2. **Role entitlement lifecycle:** Granting a role when needed, modifying scope/role upon job transfer, and revoking it when no longer needed or when an employee leaves.

These two lifecycles are related but distinct. **Deleting a role definition** when one employee leaves can disrupt everyone else using that role. In a Leaver event, you typically revoke **the assignments/bindings, trusts, and credentials associated with that person**, while a shared role remains intact as long as the enterprise still needs it.

### 3.1. Sample governance record for a role

| Field | Content to manage | Illustrative example |
| --- | --- | --- |
| Role ID | Stable technical ID | cloud.role.payment-log-reader |
| Display name | Clear functional name | Payment Log Reader |
| Purpose | Tasks supported by the role | Investigating payment service errors |
| Provider and scope | Where the role applies | AWS account prod-payments / log resources |
| Permissions | Allowed actions and resources | Read-only access to required logs |
| Eligible principals | People or workloads allowed to receive it | Payment Operations team |
| Owner | Accountable for role contents | Platform Security |
| Approver | Authorization basis for granting | Payment Service Owner |
| Conditions | MFA, device, environment, duration if supported | Elevated access capped to on-call window |
| Risk level | Sensitivity of permissions | Medium |
| Version/review | Change history and review cadence | v2, quarterly review |
| Status | Draft, active, deprecated, retired | active |

Role names should reflect business meaning and scope. Avoid vague names like "SuperUser2" or "AllDeveloper" when the role actually grants write access to production data. Clear names help owners confirm actual need during reviews.

## 4. Roles in AWS IAM

An **AWS IAM role** is an IAM identity with a **trust policy** defining who can assume the role and **permissions policies** determining what a session assuming the role can do. Eligible principals can use **AWS Security Token Service (STS)** to obtain temporary credentials. A role differs from an IAM user: a role generally does not have a static login password or long-term access keys directly attached like an IAM user.

### 4.1. Trust policy and permissions policy must remain distinct

| Component | Question answered | Example |
| --- | --- | --- |
| **Trust policy** | Who is allowed to assume the role and under what conditions? | An identified CI/CD role, or an OIDC issuer with a matching subject |
| **Permissions policy** | Once assumed, which actions can this session take on which resources? | Writing artifacts to a deployment bucket |
| **Session policy/tags** | Are there additional session restrictions or context? | Session permission cap, environment tags |
| **SCP / permissions boundary and related constraints** | How are maximum permissions bounded within the account/organization? | Prohibiting certain admin actions even if the role policy is broader |

Illustrative deployment model (pseudocode, **not a JSON policy ready for direct deployment**):

~~~yaml
role:
  name: app-staging-deployer
  account: staging-app
trust:
  issuer: approved-ci-provider
  audience: expected-cloud-token-audience
  subject:
    repository: example-org/app
    environment: staging
permissions:
  allow:
    - action: application.deploy
      resource: staging-service
    - action: deployment-artifact.read
      resource: staging-artifacts
session:
  lifetime: short
owner: application-platform
~~~

This example illustrates **controlling both source identity and permission scope simultaneously**; it does not imply AWS IAM understands those YAML keys verbatim. In a real system, OIDC trust conditions must use claim keys and condition operators supported by AWS for each issuer, and actions/resources must use exact API names and ARNs.

### 4.2. Users assuming roles and IAM Identity Center

Enterprises commonly have employees sign in via IdP/SSO and select granted roles across AWS accounts. **AWS IAM Identity Center** can use **permission sets** to provision account access; the system creates and manages the corresponding IAM roles in target accounts. Administrators must distinguish centralized permission sets/assignments from the actual IAM roles and policies inside an account.

For example, the IdP group **finance-auditors** is authorized to use a read-only permission set on finance accounts. When an employee leaves the group, deprovisioning/synchronization and assignment updates must be verified—including direct grants or local accounts outside the centralized model.

### 4.3. Cross-account assume role

A workload in AWS account A needs to read data from AWS account B. Design typically requires:

1. Identify the valid source principal in A.
2. Configure the target role's trust policy in B to allow only the exact source principal, with required conditions.
3. Ensure the source side has permission to perform the assume-role operation where required by evaluation rules.
4. Restrict the target role's permissions to allowed resources and actions.
5. Record owners on both sides, duration, and re-verify when the collaboration changes.

**Trust allowing role assumption does not mean the role has account-wide admin permissions.** Execution permissions depend on the role's policies, applicable boundaries, and resource policies. When ending an integration, revoke both trust/grant paths and handle issued sessions or credentials per platform capabilities.

## 5. Roles in Microsoft Azure

**Azure Role-Based Access Control (Azure RBAC)** manages access to Azure resources by assigning a **role definition** to a **security principal** at a **scope**.

~~~text
Azure RBAC assignment
    = (security principal, role definition, scope)
~~~

For example, a Microsoft Entra ID user group is assigned the **Reader** role on a resource group. The group gains read access to resources within that scope per the role's capabilities, including inheritance down to child resources; users do not implicitly gain equivalent access on other subscriptions.

| Azure concept | Meaning |
| --- | --- |
| **Role definition** | Collection of actions, notActions, and corresponding data permissions per role structure |
| **Built-in role** | Azure-provided role, such as Reader, Contributor, Owner |
| **Custom role** | Organization-defined role when built-in roles are too broad or lack specific permissions |
| **Role assignment** | Association of principal + role definition + scope |
| **Scope** | Management group, subscription, resource group, or resource |
| **Data plane vs management plane** | Resource management permissions differ from service data read/write permissions; inspect separately |

**Microsoft Entra directory roles** (e.g., directory administration roles) are a separate role system from Azure RBAC on resources. Do not equate IdP/tenant administration with access to every resource in a subscription, even though certain elevation paths or special administrative mechanisms may exist and must be controlled.

### 5.1. Inherited permissions and scope

An assignment at a management group/subscription can span multiple resource groups; an assignment on a single resource applies only to that assigned scope. Thus, "grant Contributor to the development team" is incomplete without specifying the scope.

The **Owner** role can manage access within its scope and therefore carries higher risk than roles that only manage ordinary resources. When using **Privileged Identity Management (PIM)** as supported and configured, organizations can enforce time-bound activation, approvals, and additional authentication requirements for eligible roles.

### 5.2. Conceptual Azure role assignment example

~~~yaml
# Business pseudocode, not an Azure API format
principal: group:platform-developers
roleDefinition: Reader
scope: subscription:sub-learning/resourceGroup:rg-learning-dev
approval: standard-role-policy
reviewOwner: platform-team
expiresOn: review-required
~~~

**Changing groups in the IdP alone does not guarantee all direct Azure role assignments have disappeared.** During Mover/Leaver, query permissions across relevant scopes, including inherited permissions, direct assignments, and data services with their own authorization mechanisms.

## 6. Roles in Google Cloud IAM

In **Google Cloud IAM**, a role is a **collection of permissions**; a principal is granted a role via an **IAM allow policy binding** on an organization, folder, project, or supported resource. A binding may include members and conditions (IAM Conditions) depending on policy and service support.

Common Google Cloud role types:

- **Basic roles:** Owner, Editor, Viewer; generally broad and require careful consideration because permissions may exceed minimum need.
- **Predefined roles:** Roles provided by Google Cloud for specific services or functions; usually a good starting point.
- **Custom roles:** Organization-defined permission sets, useful when predefined roles are broader than needed and the permissions are supported in custom roles.

### 6.1. Roles and bindings in Google Cloud

~~~yaml
# Illustrative YAML model explaining IAM bindings; verify API syntax before deployment
resource: projects/analytics-dev
bindings:
  - role: roles/logging.viewer
    members:
      - group:analytics-ops@example.org
~~~

This example illustrates the concept: the `analytics-ops` group is bound to the log-viewing role on project `analytics-dev`. **Group and project names are fictional.** Verify exact roles, scopes, conditions, and effective inheritance policies in actual deployment.

Do not describe Google Cloud IAM roles as if every user must "assume a role" in the exact AWS STS style. Google Cloud's core model is **binding a role to a principal on a resource**; for workloads, mechanisms such as **service account impersonation** or **Workload Identity Federation** exist to obtain permissions granted to a target identity.

### 6.2. Service accounts and impersonation permissions

A service account is a distinct principal that can be granted resource permissions. A human or workload holding permission to impersonate a service account can act as that identity within its granted permissions; permissions to mint tokens or use a service account must be reviewed as a privilege escalation path.

For example, a pipeline is allowed to use a deployment service account for the staging project, not the production service account. When the pipeline is deleted, revoke related trusts and bindings; if another principal still holds impersonation rights, removing only the pipeline link is insufficient to declare the target identity safely governed.

## 7. Building a role catalog by job function

An effective role catalog should reflect **specific job duties**, granular enough to limit permissions without creating thousands of unmaintainable roles. Designers should start from tasks, resources, and context before selecting built-in or custom roles.

### 7.1. Design process

1. **List tasks:** E.g., view logs, read metrics, deploy to staging, restore backups, rotate secrets, modify IAM.
2. **Identify principal categories:** Regular employees, SREs, applications, CI/CD, contractors, partners, auditors.
3. **Identify resources and environments:** Account/subscription/project, resource group, database, bucket, service, production vs. development.
4. **Determine minimum operations:** Read, write, delete, manage permissions; note that a single API call may require supporting permissions.
5. **Check separation of duties:** Should one person both approve and deploy? Can a permission create or assign higher privileges?
6. **Select roles:** Prefer built-in roles with appropriate scope; use custom roles when built-in roles exceed need and the platform supports it.
7. **Define owner, approver, duration:** Document who can receive the role, where, why, and when it is reviewed.
8. **Test:** Verify required actions are permitted and sensitive out-of-scope actions are denied.

### 7.2. Example role matrix

| Business role | Target audience | Scope | Typical actions | Boundaries |
| --- | --- | --- | --- | --- |
| DevLogReader | Developer/SRE | Team's dev project | Read logs and metrics | No IAM administration or reading secrets |
| StagingDeployer | Approved pipeline | One service's staging | Deploy new versions | Trust bound to repository and environment |
| ProdIncidentViewer | On-call responder | Production logs/metrics | View telemetry for investigation | Restricted session, no service changes |
| ProdOperatorElevated | Approved on-call responder | One production service | Approved incident remediation actions | Strong MFA, time-bound, audited, approved |
| CloudIAMAuditor | Security auditor | Approved audit scopes | Read IAM policies and change history | Cannot assign roles or modify policies |
| SecretRotator | Automation | Managed group of secrets | Rotate secret versions per workflow | Cannot read other secrets or modify roles |

These are **sample business roles**, not standard role names in AWS, Azure, or Google Cloud. Implementation must map them to specific policies, permission sets, assignments, or bindings.

### 7.3. Combining RBAC with ABAC and conditions

**RBAC** grants permissions by role; **Attribute-Based Access Control (ABAC)** evaluates attributes of the principal, resource, or context. The two models can work together:

~~~yaml
# Conditional pseudocode, not directly applicable to a cloud provider
role: log-reader
principal:
  employmentStatus: active
  department: platform
resource:
  environment: dev
  owningTeam: platform
decision:
  allowWhen:
    - principal.employmentStatus == active
    - principal.department == resource.owningTeam
    - resource.environment == dev
~~~

ABAC requires attributes from trusted sources updated in a timely manner. If a user can self-edit a `team=platform` tag on a resource, relying on that tag as a security condition can open a privilege escalation bypass. Attributes do not replace detecting and revoking directly assigned roles.

## 8. Cloud roles in Joiner–Mover–Leaver

**Joiner–Mover–Leaver** keeps entitlements aligned with a user's actual status. The objective is not merely updating group lists: after each event, **desired access** must be compared against **actual access** at the relevant target clouds.

| Event | Input preconditions | Actions on roles and entitlements | Completion evidence |
| --- | --- | --- | --- |
| **Joiner** | Verified identity, valid status, job duties, effective date | Select minimal role; approve; assign via approved group/assignment/binding or trust | Principal performs required tasks and holds no out-of-scope permissions |
| **Mover** | Change of role, team, project, environment, or sensitivity level | Recompute roles; revoke old entitlements; grant new roles; resolve conflicting permissions | Old permissions verified revoked, new permissions properly scoped |
| **Leaver** | Offboarding, contract end, account suspension | Block sign-in; revoke all revocable assignments/bindings, trusts, keys, and sessions | No identified access paths remain; target results recorded |

### 8.1. Joiner: from job duties to role

For example, a new engineer joins the Platform team. HRIS confirms ID **EMP-3021**, manager, and start date. IAM determines the Platform Developers group receives log-read and dev-deployment roles on the exact project. If that person requires production access, the workflow must enforce additional approval and an appropriate expiration.

Information to record: stable identity ID, source event, account/project/subscription ID, role ID, scope, owner, grant justification, approval, effective time, expiration if applicable, request ticket, and post-provisioning verification evidence.

Sharing the job title "Software Engineer" **does not automatically** grant every employee production write permissions. The role catalog and policies must differentiate environments, services, and job obligations.

### 8.2. Mover: revoke before old permissions become residual

Someone transfers from Payment Operations to Analytics. Merely adding the `DataReader` role for the new environment leaves them with operational access on the old payments account. This condition is **privilege accumulation**.

Proper Mover workflow:

1. Receive the change event with effective date from HRIS or an authoritative source.
2. Recompute valid roles/assignments for the new duties and any active approved exceptions.
3. Query current roles across relevant cloud accounts, projects, subscriptions, nested groups, local principals, and trusts.
4. Revoke invalid permissions while coordinating the ordering of new grants to minimize business disruption and **Separation of Duties (SoD)** conflicts.
5. Verify effective access at target systems, including permissions inherited or obtained through alternate paths.
6. Record temporary exception grants with an owner and expiration date, preventing exceptions from becoming permanent.

**Important:** A role name may stay the same while the scope changes. "Reader on a dev project" and "Reader on the organization" are not equivalent. Reconciliation must compare role, principal, and scope together.

### 8.3. Leaver: revoking a role does not automatically end every session

When an employee leaves, the IdP typically locks the identity to block new sign-ins. However, cloud access may persist via:

- Direct role assignments/bindings across multiple accounts or projects.
- Nested groups or roles granted through secondary accounts.
- Cloud-local accounts not properly linked to the IdP.
- Long-lived credentials, API keys, or tokens held by that person.
- Sessions/temporary credentials issued before revocation.
- Permissions used by that person to impersonate service accounts or assume other roles.

Execute Leaver in controlled order: disable source identity, revoke entitlements per target, address credentials/sessions per provider mechanisms, transfer ownership of service accounts or pipelines owned by that person, and verify final state. **An already-issued session may not terminate immediately just because the underlying assignment changed**; exact revocation behavior depends on the provider, token lifetime, and service mechanisms.

### 8.4. Do not delete shared roles when one person leaves

Suppose the **PlatformLogReader** role serves 40 engineers. If one engineer leaves, the right action is removing that principal from the paths granting the role (groups, assignments, trusts, or bindings). Deleting the role definition disrupts the remaining 39 engineers and can break automation.

Retire a role definition only when **the entire organization no longer needs it** or a replacement role exists, with a migration plan for all dependent principals and post-migration permission verification.

## 9. Provisioning, SSO, SCIM, and role mapping

When enterprise identity systems manage cloud access, distinguish these flows:

| Component | Primary role | What cannot be assumed automatically |
| --- | --- | --- |
| **IdP** | Stores users, groups, attributes; authenticates and enforces sign-in policies | Does not automatically assign exact roles in every cloud account |
| **SSO via SAML/OIDC** | Transfers authentication proof to relying parties | Does not mean accounts are provisioned or old sessions revoked |
| **SCIM** | Manages users/groups via API in supported systems | Not a universal API for creating every cloud role/assignment |
| **IGA/JML workflow** | Approvals, desired-access calculation, orchestration of grants/revocations | A successful request should not be treated as proof of target execution |
| **Cloud IAM** | Applies roles/policies/trusts/scopes for resource access | Not always automatically aware of HR status |
| **Reconciliation** | Reads back actual permission state and detects drift | Cannot rely solely on sent request history |

### 9.1. Role update flow after an HR change

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant L as Lifecycle / IGA
    participant ID as IdP / Groups
    participant C as Cloud IAM
    participant A as Audit / Reconciliation
    HR->>L: Mover: business role changed
    L->>L: Determine desired entitlements
    L->>ID: Update attributes and membership
    L->>C: Revoke old grants, apply approved grants
    C-->>L: API result
    L->>C: Read back assignments, roles, scopes, and trusts
    C-->>L: Actual entitlements
    L->>A: Compare actual vs desired
    alt No permission drift
        A-->>L: Verified
    else Drift or error detected
        A-->>L: Escalate + controlled retry
    end
~~~

One system may use IdP membership sync to grant roles indirectly; another must call cloud IAM APIs directly. **Design must explicitly identify the source of each entitlement and how it is revoked at the target**, without assuming SCIM handles everything.

### 9.2. Idempotency and partial failures

In automated JML, a request may succeed in AWS while failing in Azure. Therefore:

1. Maintain correlation keys per event, identity, and target to prevent duplicate assignments on retry.
2. Track explicit statuses: `pending`, `applied`, `verified`, `failed`, or `exception`.
3. Mark `verified` only after reading permissions back from the target cloud.
4. Prioritize alerts for failures revoking production/privileged roles.
5. Assign an owner to resolve exceptions, with a remediation deadline and documented reason.

If a source event is replayed, the workflow must not create two divergent grant paths. If a cloud target is unresponsive, the state must reflect **unverified**, never assumed safe.

## 10. Privileged roles, time-bound access, and elevation

A role with permissions to modify IAM, access secrets, delete backups, disable audit logs, or administer the organization carries high risk. **Privileged Access Management (PAM)** and mechanisms such as JIT/just-in-time elevation or PIM help limit duration and increase control.

An elevated access process should include:

- **Eligibility:** Who is eligible to request the role and at which scope?
- **Reason:** What task, ticket/incident, and for how long?
- **Approval:** Who confirms independently when risk requires it?
- **Strong authentication:** Phishing-resistant MFA where feasible and appropriate device policies.
- **Activation:** Permissions active for a bounded window with session/audit logging.
- **Expiration/revocation:** Permissions revoked upon timeout or status change.
- **Verification:** Reconcile relevant assignments, grants, and sessions after conclusion.

For example, an on-call responder normally holds **read-only production** access. During a severe incident, they request **ProdOperatorElevated** for a specific service for 45 minutes, approved per procedure. When time expires, elevated permissions must terminate and be verified.

### 10.1. Indirect privilege escalation paths

A principal without an `Administrator` role can still be dangerous if permitted to:

- Create or modify roles/policies and grant themselves permissions.
- Assign high roles to other principals.
- Impersonate a service account with strong permissions.
- Modify trust policies to let external principals assume roles.
- Read secrets/credentials belonging to privileged workloads.
- Modify deployment automation/pipelines holding production roles.

**Role risk evaluation must inspect permissions that lead to other permissions**, not just the role name or permission count.

### 10.2. Break-glass roles

Emergency accounts or roles keep operations running if IdP/SSO or routine provisioning fails. Design must define:

- Accountable custodians and how emergency access factors are secured.
- Activation conditions, alerting, and complete audit trail of every use.
- Separation from routine daily access, restricted to authorized personnel.
- Controlled usability testing and post-activation review.

Do not use emergency access as a permanent workaround for an inadequately designed role catalog.

## 11. Roles for service accounts and workloads

Cloud IAM is not only for employees. A service, VM, container, function, or CI/CD pipeline needs an appropriate role to call APIs. A **workload identity** should be an independently managed principal with a clear owner and permission scope.

| Scenario | Grant approach to consider | Controls |
| --- | --- | --- |
| VM/compute in AWS | Instance profile attached to IAM role, receiving temporary credentials via platform | Per-workload role, least privilege, no long-lived keys |
| Workload in Azure | Managed identity + Azure RBAC role assignment at needed scope | Owner, scope, permissions not exceeding application need |
| Service in Google Cloud | Service account assigned appropriate IAM roles | Impersonation controls, service account keys, and owner |
| External CI/CD | OIDC/Workload Identity Federation where suitable | Restrict issuer, audience, subject, repository/branch/environment |
| Legacy integration using static secrets | Secret manager, rotation, and expiration workflow | Secret exposure, sharing, orphan owner, lifetime limits |

**Do not run production applications using a developer's personal account.** When that person leaves the company, the application may break or their secret may linger in the pipeline. Workloads need dedicated identities and roles with transferable ownership.

JML lifecycle for workloads:

- **Joiner:** Register workload, owner, and purpose; create principal, role/trust, and audit logging through approved workflows/IaC.
- **Mover:** When changing teams, projects, repositories, or environments, update trusts and roles, revoke old permissions, and verify.
- **Leaver:** When a service/pipeline retires, revoke bindings, trusts, credentials, and keys, and confirm no valid access paths remain.

A role no longer used by an application should be evaluated for revocation; **do not rely solely on recent API call counts**, because scheduled jobs may run infrequently while still legitimately needing permissions.

## 12. Role reviews and residual access

In IAM auditing, distinguish:

- **Desired access:** Valid entitlements per job function, identity status, policy, approvals, and work scope.
- **Assigned access:** Role assignments, bindings, memberships, policies, or trusts actually configured.
- **Effective access:** Actual evaluated permissions after accounting for inheritance, denies, boundaries, resource policies, and relevant conditions.

The following example is **pseudocode**, not code to run directly on AWS/Azure/GCP:

~~~text
sourceEvent = getAuthorizedLifecycleEvent(identityId)
targets = discoverAccountsAndProjects(identityId)

for target in targets:
    desired = calculateApprovedEntitlements(identityId, target)
    actual = enumerateCurrentGrantsAndTrust(identityId, target)
    stale = normalize(actual) - normalize(desired)

    for grant in stale:
        revokeGrant(grant)

    verify = evaluateRemainingEffectiveAccess(identityId, target)
    if verify.matchesDesiredAccess:
        recordVerified(sourceEvent, target)
    else:
        createEscalation(sourceEvent, target, verify.diff)
~~~

Set subtraction is meaningful only after normalizing **principal, role, scope, conditions, duration, and grant source**. A binding at the organization level and a binding at a project level are not equivalent even with the same role name. Inherited or group-granted permissions must be evaluated using provider-appropriate methods.

### 12.1. Sample access review report

| Audit data | Why it is needed |
| --- | --- |
| Principal ID, identity type, source status | Distinguish employees, partners, guests, and service accounts |
| Role/permission set ID and version | Know the exact permission set under evaluation |
| Account/project/subscription and resource scope | Avoid missing broad or inherited access |
| Grant source | Group, direct, federation, resource policy, impersonation |
| Role owner and business owner | Ensure an authorized person validates business need |
| Approval basis, effective time, and expiration | Eliminate overly long-lived temporary access |
| Usage telemetry if available | Helps spot excess permissions; requires context |
| Review decision and execution outcome | Separate "revocation requested" from "revoked" |
| Target verification status | Prove no unintended access paths remain |

### 12.2. Review statuses must carry clear meaning

~~~text
REQUESTED    Grant/revocation request pending processing
APPROVED     Business decision recorded
APPLIED      API or change task reported success
VERIFIED     Target read back and desired state confirmed
FAILED       Operation failed with remediation action
EXCEPTION    Exception with clear owner, reason, and expiration
~~~

Only **VERIFIED** indicates technical evidence that the target state satisfies verification criteria. When old sessions cannot be revoked immediately, the report must document the lag or expiry window and risk mitigation controls.

## 13. End-to-end scenario: engineer moves from Dev to SRE

Suppose a company has a centralized IdP and three environments: **learning-dev**, **learning-staging**, and **learning-prod**. Employee **Minh**, internal ID **EMP-3021**, starts as a developer on the Learning product.

### 13.1. Joiner

HRIS confirms Minh joined. IGA creates or links the IdP account and assigns the dev group. The organization approves **DevLogReader** and **DevDeployer** exclusively in `learning-dev`. Minh can view logs and deploy to dev, but cannot modify production IAM.

### 13.2. Mover

Minh transfers to SRE, needing production observability and the ability to obtain temporary incident-response privileges. The new desired access is standing **ProdIncidentViewer**; **ProdOperatorElevated** can only be activated with approval and a time limit. The workflow must revoke dev deployment roles if no longer needed by the new job, while reviewing any residual direct assignments or active role sessions.

~~~mermaid
flowchart LR
    HR["HRIS: Mover"] --> D["Compute desired roles"]
    D --> OLD["Revoke DevDeployer when no longer needed"]
    D --> NEW["Grant ProdIncidentViewer"]
    NEW --> ELEV["ProdOperatorElevated: JIT + approval only"]
    OLD --> CHECK["Read back actual IAM"]
    NEW --> CHECK
    ELEV --> CHECK
    CHECK --> AUD["Verified / Exception + Audit"]
~~~

### 13.3. Leaver

When Minh leaves the company, the IdP locks the account on the effective date. The system revokes role assignments/bindings across environments, checks group and direct access, handles credentials/sessions per provider, and transfers ownership of automation Minh managed. The **ProdIncidentViewer** role definition remains intact if other SREs still use it.

Illustrative audit record:

~~~json
{
  "eventId": "JML-MOVER-0207",
  "identityId": "EMP-3021",
  "eventType": "mover",
  "target": "learning-dev",
  "role": "DevDeployer",
  "scope": "project:learning-dev",
  "operation": "revoke_assignment",
  "approvalReference": "ROLE-CHANGE-0207",
  "status": "verification_pending",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

The **verification_pending** status means permissions have not yet been confirmed invalidated. Only after reading back cloud IAM and verifying no assignments or equivalent access paths remain does the workflow transition to `verified`, storing the timestamp and evidence.

### 13.4. Why a role name alone is insufficient

Suppose both dev and prod have a role named **Reader**, yet assigning it at the organization scope gives Minh far broader access than intended. Reconciliation must use **role identifier, provider, scope, and grant source**. Documentation claiming "removed Reader in dev" is insufficient if Minh still inherits Reader from the organization.

## 14. Design mistakes and how to avoid them

| Mistake | What can happen | Control measure |
| --- | --- | --- |
| Overly broad role or granted at parent scope | User accesses data and services outside job duties | Select minimal permissions and assign at narrow scope |
| Adding only new roles after Mover | Previous team permissions accumulate | Compute desired vs actual, revoke old roles with verification |
| Relying solely on IdP groups | Misses direct role assignments, local users, or resource policies | Inventory all permission sources at target clouds |
| Allowing overly broad principal trust | External actors can assume roles or use workload principals unexpectedly | Lock down issuer/audience/subject, principals, and appropriate conditions |
| Taking IAM modification rights lightly | Users self-escalate or grant roles to others | Separate IAM administration, restrict policy mutations |
| Using static keys for roles/workloads | Keys stay alive after creator leaves | Short-lived credentials/federation, rotation, and clear owner |
| Deleting role definition when one person leaves | Disrupts many other users or workloads | Revoke specific assignments; keep shared roles if still needed |
| Trusting a successful revoke API call is enough | Actual access persists due to sync failure, caching, or alternate paths | Read back and verify effective permissions |
| Ignoring already-issued sessions | Permissions persist until token/session expiry | Appropriate revocation mechanisms, time limits, and alerts |
| No role owner | No one accountable for review, approval, and retirement | Role catalog, owners, and mandatory review cadence |
| Confusing Azure roles with Entra roles | Misapproving directory/resource administrative rights | Document separate permission models and check scope |
| Checking only IAM roles, ignoring data-plane access | IAM allows calling the service while data layer retains separate access, or vice versa | Inspect permissions at both management plane and data plane |

## 15. Cloud role governance metrics

| Metric | Meaning and interpretation |
| --- | --- |
| **Stale role assignments count** | Entitlements persisting after status or duty changes |
| **P95 role revocation time after Leaver** | Interval from Leaver effective time until target verifies revocation |
| **Percentage of privileged roles with expiry/review** | Control over elevated privileges versus indefinite grants |
| **Principals with escalation paths** | Includes IAM mutation, role impersonation, trust, and sensitive secrets |
| **Percentage of roles with owner and purpose description** | Role catalog quality for approvals and reviews |
| **Percentage of JML events VERIFIED** | Rate of events with actual target reconciliation results |
| **Unused or duplicate roles count** | Opportunity to slim catalog and reduce errors |
| **Percentage of workloads using short-lived credentials** | Progress reducing dependency on long-term access keys/secrets |

Metrics should be segmented by **production/non-production, human/workload, privilege level, and provider**. A stale privileged role in production must take priority over a restricted read role in a sandbox.

## 16. Practice exercises

### Exercise 1: Designing a minimal role

Requirement: An audit team needs to view IAM configurations and related logs in a production environment, without modifying policies or deploying code.

Identify eligible principals/groups, resource scope, readable roles/permissions, approver, authentication method, duration, and how to verify write permissions are denied.

**Hint:** An "Owner/Administrator" role is too broad. Look for service- and scope-specific read-only roles; verify whether reading sensitive data falls outside audit objectives.

### Exercise 2: Finding residual access

An employee recently transferred from Team A to Team B. The IdP removed them from Team A's group, yet a production Azure subscription still holds a **direct Contributor assignment** and a Google Cloud project still holds an **inherited IAM binding**.

**Question:** Can the Mover event be marked complete?

**Answer:** Not yet. Determine which entitlements remain valid, revoke unapproved permissions across target scopes, verify remaining effective permissions through other grant paths, and record post-revocation evidence.

### Exercise 3: Role for a CI/CD pipeline

A pipeline only deploys to staging yet uses an access key with administrative rights over the entire cloud account. Propose a better configuration.

**Suggested answer:** Use a dedicated deployment principal/role, preferring OIDC federation or a platform-managed identity to issue short-lived credentials; constrain issuer/audience/subject to match the repository and environment; restrict permissions strictly to deployment tasks on staging resources; manage owner, logs, and revocation lifecycle when the pipeline is deleted.

## 17. Practical checklist when granting or revoking cloud roles

1. **Identification:** Know the exact principal, stable identity ID, and identity type.
2. **Need:** Role has a job description, owner, and approval basis.
3. **Scope:** Clearly specify AWS account, Azure subscription/resource scope, or Google Cloud project/resource.
4. **Least privilege:** Choose minimal permissions; inspect indirect privilege escalation paths.
5. **Trust:** For federation/assume role, constrain principal, issuer, audience, and conditions.
6. **Authentication:** Enforce appropriate SSO/MFA or workload federation/managed identity.
7. **Duration:** Sensitive permissions favor session/expiration limits and reviews.
8. **JML:** Joiner grants exact roles; Mover revokes old roles; Leaver handles assignments, trusts, credentials, and sessions.
9. **Execution:** Synchronize via API/SCIM where supported, retry safely, and record per-target errors.
10. **Verification:** Read back actual permissions; retain evidence and owners for all exceptions.
11. **Workloads:** Service accounts, pipelines, and CI/CD roles have owners and lifecycles independent of employees.
12. **Auditing:** Maintain history of role definitions, recipients, approvals, changes, reviews, and revocations.

## 18. Summary

**Cloud roles** group permissions into manageable roles, though representations differ by provider: an **AWS IAM role** is an entity with trust and permissions policies usually assumed for temporary credentials; an **Azure RBAC role** is a permission set assigned to a principal at a scope; and a **Google Cloud IAM role** is a permission set granted via IAM bindings on resources.

In identity lifecycle management, you must manage both **role definitions** and **principal entitlements**. Connecting HRIS, IdP, SSO, SCIM/provisioning, RBAC/ABAC, and cloud IAM ensures **Joiner–Mover–Leaver** events lead to accurate resource permissions. An organization can conclude residual access has been reduced only when invalid role assignments, bindings, trusts, and credentials have been revoked, **actual permissions are verified**, and audit evidence is recorded.
