# Cloud policy

**Chapter:** Cloud IAM  
**Lesson:** Cloud policy  
**Scope:** Designing, applying, evaluating, auditing, and maintaining cloud resource access policies across the **Joiner–Mover–Leaver (JML)** identity lifecycle; connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, and residual access controls.

## 1. What is a cloud policy?

A **cloud policy** is a set of rules governing how an organization uses, configures, or accesses resources on a cloud platform. Within **Identity and Access Management (IAM)**, a cloud policy primarily expresses **which principal is allowed or denied which action on which resource, under what conditions**. Organizational governance policies can also impose broader constraints on how resources are created and operated.

For example: engineers may read application logs in development but may not delete production logs; a deployment pipeline may only use the staging deployment role; a service account may only read a designated data store. These rules must exist as policies that can be inspected, traced, modified, and revoked.

Crucially, **a policy is distinct from an identity and a role**:

- **Identity / principal:** Which person or workload is making the request?
- **Authentication / SSO:** How did the subject prove its identity?
- **Role / entitlement:** Which role or permission was assigned to the subject?
- **Policy:** Which rules allow, deny, or restrict the use of permissions?
- **Resource scope:** Does the rule take effect at the organization, account, subscription, project, or specific resource level?
- **Governance / lifecycle:** Who approves, who owns, and when must the policy or attached permissions be reviewed and revoked?

Someone who **successfully signs in via SSO** is not guaranteed permission to read a resource; IAM still evaluates policies. Similarly, when an employee leaves, **locking the IdP** blocks new sign-ins but does not guarantee that grants, tokens, sessions, or trust paths have been immediately revoked.

### 1.1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish IAM access policies from resource governance policies and sign-in policies.
2. Read and design principal – action – resource – context – effect conditions conceptually.
3. Describe typical policy layers and permission boundaries in AWS, Azure, and Google Cloud.
4. Combine policies with RBAC/ABAC, IdP, SSO, provisioning/SCIM, service accounts, and workload federation.
5. Integrate policy and permission changes into Joiner–Mover–Leaver, detecting **privilege accumulation** and residual access.
6. Establish **policy-as-code**, review, impact analysis, deployment, and audit evidence workflows.

## 2. Classifying cloud policies to avoid confusion

The term "cloud policy" is broad. When discussing or submitting a change request, specify **which type of policy** is meant.

| Policy type | Question addressed | Example |
| --- | --- | --- |
| **IAM access policy** | Which actions can a principal perform on a resource? | Allow reading objects only in one bucket |
| **Trust / federation policy** | Which external identity or principal is trusted to assume permissions? | Only pipelines from an approved repository can assume the deployment role |
| **Resource-based policy** | Who can access a specific resource and under what conditions? | A bucket allows a role in a partner account to read objects |
| **Role assignment / IAM binding** | Which permission set is bound to a principal at which scope? | Operations group receives Reader on a dev project |
| **Organization guardrail / restriction policy** | Which actions or configurations are restricted across a broad scope? | Block creating resources in unapproved regions |
| **Conditional access / sign-in policy** | What authentication or context must be met at sign-in? | Require strong MFA for administrators |
| **Configuration / compliance policy** | Does a resource meet configuration standards? | Mandate logging or encryption per policy |
| **Data access / application policy** | Who can interact with data or functions inside an application? | Only approved roles may view sensitive data |

**A configuration compliance policy does not necessarily grant access permissions.** For instance, Azure Policy governs resource state, whereas Azure RBAC manages operational permissions on resources. Likewise, enforcing MFA in the IdP affects sign-in without automatically creating an IAM binding in Google Cloud.

### 2.1. How do policy, role, and entitlement connect?

~~~mermaid
flowchart TD
    HR["HRIS / identity source"] --> LC["Identity Lifecycle / IGA<br/>JML + approvals"]
    LC --> IDP["IdP / Directory<br/>Users, groups, attributes"]
    IDP --> FED["SSO / Federation<br/>SAML, OIDC"]
    FED --> P["Principal / cloud session"]
    LC --> GRANT["Provisioning / entitlement management"]
    GRANT --> IAM["Role, assignment, binding, trust"]
    P --> EVAL["Cloud IAM policy evaluation"]
    IAM --> EVAL
    POL["Access policy + restrictions<br/>action, resource, condition"] --> EVAL
    EVAL --> RES["Cloud resources / APIs"]
    EVAL --> LOG["Audit logs / monitoring"]
    LC --> LOG
~~~

This diagram shows logical relationships; individual providers differ in naming, evaluation order, and policy types. Real deployments may also use dedicated APIs or linking mechanisms instead of SCIM for cloud IAM.

## 3. Components of an access policy

An IAM rule can be described using these elements:

| Component | Content | Audit question |
| --- | --- | --- |
| **Principal** | User, group, role, service account, or workload principal | Which subject is governed? Is it a stable identifier? |
| **Effect** | Allow or Deny when supported by the platform for that rule type | Does the rule grant or block permission? |
| **Action / Permission** | Protected API operation or behavior | Read-only, or also modify, delete, and administer IAM? |
| **Resource** | Protected resource; may include wildcards or parent scopes | Which resources are affected by the policy? |
| **Condition** | Required context or attributes | Are there environment, time, tag, or request-origin limits? |
| **Scope / Attachment** | Where the policy/role/binding is attached | Does it inherit to other accounts/projects/resources? |
| **Owner / rationale** | Business justification, approver | Who is authorized to retain or modify the policy? |

These components form a general model. Not every provider puts **Principal** or **Deny** fields inside the same policy document; many platforms express principals through separate assignments/bindings.

### 3.1. Conceptual policy example

~~~yaml
# Provider-neutral pseudocode: DO NOT apply directly to AWS/Azure/GCP
policyId: learning-dev-log-read
description: Allow Learning team to read logs in development environment
principal:
  type: group
  id: learning-developers
effect: allow
actions:
  - logs.list
  - logs.read
resources:
  - project: learning-dev
    service: learning-api
conditions:
  identityStatus: active
  environment: dev
owner: learning-platform
reviewCadence: quarterly
~~~

The example captures business intent to be translated into concrete syntax. Real IAM engines might **not directly evaluate** an `identityStatus` attribute from HRIS or an arbitrary `environment` source. To rely on an attribute in a security condition, verify that the platform provides it, trusts it, and updates it on time.

### 3.2. Least privilege: minimal access along three dimensions

**Least privilege** must consider simultaneously:

1. **Actions:** Only required APIs; separate reading logs from deleting logs and modifying IAM.
2. **Resources:** Only assigned accounts, projects, buckets, secrets, or services.
3. **Time/context:** Time-bound access, session constraints, environment, identity, or relevant conditions if supported by the platform.

For instance, `storage.objects.read` on one reporting bucket has a much smaller scope than project-wide administration. A policy with few actions attached at the organization level can still be overly broad.

### 3.3. Avoid uncontrolled wildcards

Wildcards can appear in actions, resources, or conditions depending on the provider. A rule amounting to "all actions on all resources" carries wide scope and needs extraordinary justification; it should never be the baseline for users, CI/CD, or workloads.

When minimum permissions are not yet known, start from concrete tasks, test in a controlled environment, and narrow the scope. Never use an Administrator policy as a template and randomly delete a few actions without understanding escalation paths.

## 4. How does Cloud IAM evaluate policies?

A safe mental model is **no permission until granted by the platform's mechanism**. On a request, IAM checks the principal, resource, action, and effective rules. However, **how Allow, Deny, inherited permissions, and restrictive policies combine differs across providers**.

A conceptual model:

~~~text
request = {principal, action, resource, context}

if authenticationOrCredentialInvalid(request):
    reject

candidateRules = findApplicableRules(request)
decision = providerSpecificEvaluation(candidateRules)

if decision == PERMIT:
    performActionAndAudit()
else:
    rejectAndAudit()
~~~

This is pseudocode to illustrate the flow, not a substitute for the official evaluation algorithm of AWS IAM, Azure RBAC, or Google Cloud IAM.

### 4.1. Implicit deny and explicit deny

**Implicit deny** is the outcome when no valid allow path exists under the platform's evaluation model. **Explicit deny** is an active denial rule, typically carrying special precedence in systems that support it. In AWS, an applicable explicit deny generally blocks access even when an allow exists. Google Cloud also supports dedicated **IAM deny policies** within supported scopes.

Do not mechanically apply "Deny always wins" to every policy document of every provider: for example, **Azure RBAC deny assignments** have specific management mechanisms and targets rather than an arbitrary Deny field inside every role definition.

### 4.2. Assigned permissions are not necessarily effective permissions

A role assignment may be configured yet blocked by a guardrail, condition, another policy, session lifetime, or data-plane service authorization. Conversely, a user may receive access via a path other than the assignment you inspected—such as nested groups, inherited permissions, resource policies, or the ability to impersonate a stronger principal.

Therefore, distinguish:

- **Desired access:** Access approved by the enterprise based on duties and identity status.
- **Assigned access:** Permissions actually attached in the cloud or linked sources.
- **Effective access:** Permissions permitted by IAM after evaluating policy layers, scopes, conditions, and context.

A policy is safe only when all three states are verified in real context.

## 5. AWS: IAM policy layers

AWS offers multiple policy types serving distinct purposes. When troubleshooting a denied request or reviewing residual access, identify **which layer the policy sits in**.

| AWS mechanism | Primary role | Points to note |
| --- | --- | --- |
| **Identity-based policy** | Attaches permissions to an IAM user, group, or role | Constrains actions/resources/conditions; IAM roles are commonly used for federated users and workloads |
| **Resource-based policy** | Attaches access rules directly to supported resources | Can allow eligible principals in another account; inspect both principal and resource |
| **Role trust policy** | Defines which principals can assume a role | Trust alone does not decide everything the role can do |
| **Permissions boundary** | Caps maximum permissions of an identity carrying the boundary | A boundary **does not grant** permissions on its own |
| **AWS Organizations Service Control Policy (SCP)** | Caps maximum permissions for principals/accounts within supported governance scope | An SCP **does not grant** permissions; has specific exceptions and evaluation semantics |
| **Session policy** | Further constrains a temporary session's permissions | Cannot expand permissions beyond the session's underlying permissions |
| **Tag/condition-based controls** | Constrains access by IAM-supported context | Verify tag source and whether the principal can modify tags |

For a single principal, IAM may evaluate several policy types simultaneously. **Policies across layers do not always add permissions simply**: some layers create Allow paths, while others impose boundaries or Deny rules. Special cases such as resource-based access, root, and service-specific authorization must be checked against exact service documentation during implementation.

### 5.1. Trust policy and permissions policy differ

Suppose a deployment pipeline via OIDC federation wants to use role `staging-deployer`.

~~~yaml
# Pseudocode: NOT directly deployable AWS IAM policy JSON
role: staging-deployer
trust:
  trustedIssuer: ci-approved.example
  allowedAudience: expected-sts-audience
  allowedSubject:
    repository: example-org/learning-api
    environment: staging
permissions:
  allow:
    - action: deployment.update
      resource: staging-learning-api
    - action: artifact.read
      resource: staging-artifacts
restrictions:
  noProductionScope: true
~~~

**Trust** answers "which pipeline can obtain a role session?"; **permissions** answers "what can the session do?". Issuer, audience, and subject constraints must be expressed using the exact IdP/OIDC type and AWS-supported condition keys; never treat keys in this pseudocode as standard AWS syntax.

If trust states "any repository in the organization may assume," an unapproved pipeline could obtain credentials. If permissions still allow administering production, a compromised staging pipeline could impact environments beyond staging. Both sides must be bounded.

### 5.2. Example AWS policy in JSON

The example below illustrates the **structure** of an identity-based policy using fictional ARNs and actions chosen for a sample system; verify actions, resource types, and ARNs before deployment:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadSpecificLogEvents",
      "Effect": "Allow",
      "Action": [
        "logs:DescribeLogStreams",
        "logs:GetLogEvents"
      ],
      "Resource": "arn:aws:logs:ap-southeast-1:111122223333:log-group:/apps/learning/dev:*"
    }
  ]
}
~~~

This policy is **purely a structural example** and does not guarantee every permission needed to browse logs in the UI or satisfy every application API. In AWS, check whether each action supports resource-level permissions, valid ARNs, conditions, and supporting permissions; use appropriate analysis/simulation tools before applying to production.

### 5.3. CloudTrail, Access Analyzer, and inspection tools

AWS provides API event logging and access analysis tools such as **CloudTrail** and **IAM Access Analyzer**. During reviews:

- Identify which policies/roles are used by principals or trust which principals.
- Check for broad permissions, cross-account access, and public access paths where supported by resources.
- Inspect IAM events related to creating/modifying policies, trusts, roles, and credentials.
- Use permission usage telemetry to propose tightening scope, but do not treat **infrequent appearance in logs** as proof a permission is definitely no longer needed.
- Verify post-revocation state in target accounts, especially active temporary sessions.

## 6. Azure: RBAC, Azure Policy, and Conditional Access

In the Microsoft ecosystem, three mechanisms include "policy" or access rules in their domain yet serve different purposes:

| Mechanism | What does it govern? | Example |
| --- | --- | --- |
| **Azure RBAC** | Operations a principal may perform on Azure resources via role assignments at a scope | SRE team receives Reader on a resource group |
| **Azure Policy** | Rules governing Azure resource state/configuration | Audit or block creating resources that violate baseline |
| **Microsoft Entra Conditional Access** | Sign-in/access conditions at the IdP when supported capabilities and configurations are met | Require MFA or compliant device when accessing an app |

**Azure Policy does not grant Azure RBAC roles.** A policy requiring encryption or restricting locations does not give an employee permission to view resources. Likewise, Entra Conditional Access does not replace removing role assignments for a departing employee.

### 6.1. Azure RBAC role definitions and assignments

An assignment expresses:

~~~text
roleAssignment = (securityPrincipal, roleDefinition, scope)
~~~

A **role definition** contains permitted management and/or data operations per the role structure. **Scope** may be a management group, subscription, resource group, or resource. Permissions can inherit from parent scopes under Azure RBAC mechanics.

Example:

~~~yaml
# Business description, not Azure deployment syntax
principal: group:learning-developers
role: Reader
scope: subscription:dev-sub/resourceGroup:rg-learning-dev
approvedBy: learning-platform-owner
~~~

A Reader assignment on a resource group differs in scope from Reader across an entire subscription. When investigating residual access, query **both directly attached assignments and inherited assignments**.

### 6.2. Azure Policy: configuration guardrails

Azure Policy uses definitions, assignments, and appropriate governance effects to evaluate or enforce rules on resources. For example, an enterprise wants new production resources to carry a cost tag or reside in an approved region.

~~~yaml
# Fictional governance objective, not an Azure Policy definition JSON
policyObjective: prod-resource-governance
scope: production-subscription
rules:
  - requireTag: costCenter
  - allowedRegions:
      - southeastasia
  - requireApprovedResourceTypes: true
response:
  onViolation: evaluate-or-enforce-per-approved-design
~~~

For effects such as `audit`, `deny`, `modify`, or `deployIfNotExists` (where supported), understand the impact and the permissions an assignment's managed identity might require. Do not switch a rule from evaluation mode to blocking production without testing its impact on existing resources and pipelines.

### 6.3. Azure RBAC conditions and deny assignments

Azure supports **role assignment conditions** for supported scenarios and services; not every permission supports the same condition types. **Deny assignments** have specific semantics and governance controls, commonly tied to platform-managed features. You cannot assume any administrator can freely write an arbitrary Deny expression on any role assignment.

A principal blocked by an applicable deny assignment or restriction can be denied even when an Allow role assignment exists. When evaluating permissions, examine **role, scope, inheritance, conditions, denies, and target data plane**.

## 7. Google Cloud: allow, deny, and organizational governance

A **Google Cloud IAM allow policy** is a set of **bindings** associating principals with **roles** on an organization, folder, project, or supported resource. Roles contain permission sets. To read or modify resources, IAM evaluates effective bindings and relevant restrictions.

### 7.1. Allow policies and IAM Conditions

Illustrative example:

~~~yaml
# Simplified policy model, not guaranteed deployable verbatim
resource: projects/learning-dev
bindings:
  - role: roles/logging.viewer
    members:
      - group:learning-ops@example.org
~~~

This binding illustrates a group receiving a log-viewer role at project scope, while actual permissions still depend on other policies and service configurations. Using **IAM Conditions**, conditions based on supported attributes/context can be added; verify resource types, permissions, and supported expressions prior to deployment.

### 7.2. IAM deny policies and Organization Policy

Google Cloud provides **IAM deny policies** to block specified permissions within supported scopes and principal/permission types. **Organization Policy Service** enforces **constraints** governing organizational resource behavior. These two mechanisms differ from IAM allow bindings:

- **IAM allow policy:** Grants access paths via role bindings.
- **IAM deny policy:** Blocks permissions per supported rules and scopes.
- **Organization Policy:** Constrains resource configuration/usage via constraints; does not assign IAM roles.
- **Principal Access Boundary (when used):** An additional mechanism restricting which resources a principal can access per platform model and support.

For example, a group holds the Editor role on a dev project, yet an organization-level constraint prevents certain infrastructure configurations. When aggregating permissions, read **the right policy layer** and understand whether that layer decides permissions or configuration constraints.

### 7.3. Service accounts and impersonation

In Google Cloud, a **service account** is a principal that can be assigned roles to access resources. If a user or workload holds permission to create credentials for or impersonate a service account, they can obtain permissions under that identity within its allowed scope.

This creates an **indirect privilege escalation path**. When an employee changes roles or leaves the company, check both bindings on that person and permissions to use privileged service accounts. Do not inspect only roles bound directly to the user's email.

## 8. RBAC, ABAC, and policy conditions

**Role-Based Access Control (RBAC)** organizes permissions into roles and assigns them to principals by job duty. **Attribute-Based Access Control (ABAC)** incorporates attributes of the principal, resource, or request into authorization decisions. Cloud IAM can combine both models depending on the provider.

### 8.1. RBAC example

The `learning-developers` group receives the `DevLogReader` role on the dev project. When an employee switches teams, the JML workflow updates memberships and entitlements at the target cloud. Its advantage is manageable group-based governance, though direct grants and inherited permissions outside groups must still be reviewed.

### 8.2. ABAC example using governed attributes

~~~yaml
# Neutral pseudocode; use only where provider supports this attribute source
principal:
  team: learning
  status: active
resource:
  team: learning
  environment: dev
request:
  action: logs.read
decision:
  allowWhen:
    - principal.status == active
    - principal.team == resource.team
    - resource.environment == dev
~~~

Points to clarify:

1. **Attributes must be trustworthy:** Do not allow principals to self-label `owner` on sensitive resources if that tag grants extra permissions.
2. **Authoritative update source:** Team or role changes from HRIS/IGA must propagate to the IdP and cloud on time.
3. **Maintain separation of duties:** Whoever changes authorization-deciding attributes should not self-approve sensitive permissions.
4. **Test edge cases:** Missing, incorrect, or expired attributes; untagged or re-tagged resources.
5. **Old permissions still require revocation:** ABAC applies only to rules actually evaluated; direct grants elsewhere may remain intact.

### 8.3. A conditional policy is not a trust policy

A condition stating "only when `resource.environment=dev`" does not specify **who is trusted to assume the role**. For federated or OIDC workload identities, authenticate issuer/audience/subject first; then check permissions and scope. Missing either layer can create an unauthorized access path.

## 9. Cloud policies in Joiner–Mover–Leaver

A policy may **persist long-term as an organizational rule**, whereas entitlements applied to a person or workload must change on JML events. Distinguish the **policy definition lifecycle** from the **lifecycle of permissions derived from the policy**.

| Phase | Input data | Impact on policies/entitlements | Completion check |
| --- | --- | --- | --- |
| **Joiner** | Valid identity, role, unit, owner, effective date | Select standard role/policy, grant minimal approved assignment or trust | Principal can perform required work with no unexpected broad permissions |
| **Mover** | Change of group, project, environment, sensitivity tier | Recompute desired access, revoke grants tied to old role, grant new scoped permissions | No stale bindings/roles/trusts remain outside approved exceptions |
| **Leaver** | Offboarding, contract termination, eligibility revocation | Lock IdP, revoke assignments, resource access, credentials, and sessions as supported | No unauthorized access paths remain at target clouds; evidence recorded |

### 9.1. Joiner: select the right policy before granting access

For example, employee **Lan** (identity ID `EMP-4017`) joins Learning Backend. HRIS confirms the record and effective date; IGA consults the role catalog. Lan is granted **DevLogReader** on `learning-dev`, with no production deployment privileges.

Control flow:

1. Verify identity and approving owner.
2. Identify needed duties, actions, and resources.
3. Use a vetted role/policy or put a new policy through review.
4. Bind the role/entitlement to the exact principal and scope via IdP groups or cloud APIs.
5. Verify permitted actions succeed and out-of-scope actions are denied.
6. Log audit data: source event, ID, policy/version, grant, approver, and outcome.

### 9.2. Mover: recompute both desired and actual access

Lan transfers from Backend to Data Analytics. New policies may allow reading analytics data in development, while backend deployment access is no longer needed.

If the workflow only **adds new permissions**, Lan retains old ones, creating **privilege accumulation**. Mandatory Mover steps:

- Determine **desired access** from the new role and active exceptions.
- Query **actual grants** including group memberships, assignments/bindings, identity-based policies, resource policies, trusts, and inherited permissions.
- Revoke unapproved grants and resolve **Separation of Duties (SoD)** conflicts.
- Grant new permissions with exact role/scope per approval.
- Verify effective access at target clouds and record execution status.

**Note:** A policy shared across dozens of employees should not be deleted just because Lan changed teams. Remove Lan's individual entitlement. Modify the policy definition only if business requirements or risk analysis change.

### 9.3. Leaver: address all access paths

When Lan leaves the company, the process must:

1. Disable sign-in at the IdP and sync target account states via available integrations.
2. Revoke permissions bound via groups, direct grants, role assignments, IAM bindings, trusts, or relevant resource policies.
3. Inspect cloud-local accounts, guests, and linked third-party accounts.
4. Disable/revoke remaining access keys, personal tokens, secrets, or credentials; rotate shared credentials if needed.
5. Handle issued sessions/temporary credentials: invoke supported revocation mechanisms, shorten lifetimes where feasible, and document cases that must await expiration.
6. Transfer ownership of critical service accounts, pipelines, resources, and policies if the person was an owner.
7. Read back permission state and run authorized access verification tests; retain technical evidence.

A revoke API returning success **does not prove all permissions are gone**. Determine whether permissions persist via inherited policies, independent credentials, or old sessions.

### 9.4. SCIM synchronization and cloud permissions

**SCIM** is typically used to manage users/groups and attributes in supported services. **SSO** authenticates users. **Cloud IAM policies** govern actions on resources. Do not conflate these three concepts:

| Task | Typically responsible component |
| --- | --- |
| Authentication and sign-in conditions | IdP, SSO, MFA, Conditional Access |
| Create/update/disable users/groups in supported services | SCIM or provisioning APIs |
| Grant/revoke cloud permissions | Cloud IAM role assignments, bindings, policies/trusts via API or integrations |
| Compare approved vs actual access | IGA/lifecycle + inventory/reconciliation |
| Record audit evidence | Logging, audit, SIEM, or JML system |

When a cloud does not support SCIM for the target authorization object, the JML system must use alternative tools/integrations while maintaining a way to inspect actual state.

## 10. Policies for workloads and service accounts

Cloud IAM does not serve human accounts alone. An application, container, VM, function, service account, or CI/CD pipeline also requires its own identity and task-scoped policy.

| Workload | Common identity model | Key policy rule |
| --- | --- | --- |
| Compute running on AWS | IAM role/instance profile and temporary credentials | Minimal actions/resources, no hardcoded access keys |
| Application on Azure | Managed identity + RBAC assignment | Permit access only to exact required services/resources in scope |
| Workload on Google Cloud | Service account or Workload Identity Federation | Review bindings and impersonation permissions |
| External CI/CD | OIDC federation where supported | Trust constrains issuer, audience, repository, branch, environment |
| Legacy system using secrets | Keys in secret manager with owner and rotation | Expiration, leak monitoring, least privilege, and migration plan |

### 10.1. Policy must also constrain source identity

Suppose a pipeline deploys only to staging. If the policy grants narrow deployment permissions yet **trust** permits any repository in the organization to assume the role, an unintended pipeline can still obtain permissions. Verify:

- The token-signing issuer and signature verification mechanism.
- The token audience matching the corresponding exchange system.
- Subject/claims proving the allowed repository, workflow, branch, or environment where supported by the provider.
- Session permissions scoped solely to staging, without implicit production access.
- Credential lifetime, alerts, and audit logging for deployment operations.

### 10.2. Workload policy lifecycle

**Joiner:** Register workload with owner, purpose, and environment; create principal and policy via workflow/IaC.  
**Mover:** When a pipeline changes repository, an application changes project, or a workload changes owner, update trusts/scopes and revoke old credentials or policies.  
**Leaver:** When a workload retires, delete related bindings/trusts/credentials and verify no valid API access paths remain.

Do not tie an application's operational credentials to a **personal user**; that person leaving must not break production operations or leave unauthorized access behind.

## 11. Privileged policies and preventing escalation

Policies capable of modifying IAM, creating roles, managing keys, altering trusts, reading secrets, or modifying production pipelines must be controlled as **privileged access**. A principal without a role named "Administrator" can still manufacture admin permissions if permitted to edit policies or impersonate stronger principals.

### 11.1. Indirect privilege escalation paths

| Capability in policy | Risk | Control |
| --- | --- | --- |
| Modify policies or assign roles | Self-granting permissions beyond job duties | Separate IAM administration duties, independent approval, policy boundaries |
| Modify role trust | Allowing external parties to assume powerful roles | Control and audit trust changes; restrict authorized editors |
| Mint tokens/impersonate service accounts | Acting under a high-privilege principal | Restrict impersonation and audit token-issuance sessions |
| Read workload secrets | Using credentials to access outside direct role | Minimal secret-read scope, rotation, and monitoring |
| Modify production pipelines or IaC | Injecting changes or using pipeline role | Branch protection, reviews, separate approvers and deployers |
| Disable logging/monitoring | Concealing activity after gaining privileges | Guardrails, separate permissions, and independent log storage |

**Separation of Duties (SoD)** must be evaluated at the level of **end capability**. For example, an access approver should not self-grant administrative rights; someone authorized to modify production pipelines may indirectly wield the pipeline's permissions.

### 11.2. Time-bound permissions and approvals

For high-risk operations, apply **just-in-time access**, **Privileged Identity Management (PIM)**, or PAM workflows where supported by platform and architecture:

1. Principal is eligible per policy.
2. Request states justification, ticket, and resource scope.
3. Independent approver reviews when required.
4. Strong authentication and appropriate device controls.
5. Permissions granted for a defined duration.
6. Revoke and verify upon expiration or task completion.
7. Log session, IAM changes, and operational outcomes.

Emergency **break-glass** access needs a controlled path when IdP/SSO fails, dedicated protection mechanisms, and usage alerts. Do not use it for routine daily operations.

## 12. Policy-as-code: managing changes like source code

**Policy-as-code** stores policy definitions and reproducible changes in version control, typically paired with Infrastructure as Code (IaC), validation pipelines, and approval workflows. The goal is reducing untraceable manual console edits and detecting policy drift.

### 12.1. Safe policy change workflow

~~~mermaid
flowchart TD
    R["Permission request<br/>principal + action + resource + owner"] --> D["Author policy / role binding in code"]
    D --> V["Syntax and structural validation"]
    V --> S["Semantic analysis<br/>wildcards, scope, privilege escalation"]
    S --> T["Test required Allow/Deny behavior"]
    T --> A["Review + approval"]
    A --> P["Controlled deployment"]
    P --> C["Readback + actual verification"]
    C --> O["Audit + drift monitoring"]
    C -->|Error| X["Remediate/rollback per plan"]
    X --> D
~~~

Each stage should produce corresponding evidence:

- **Proposal:** Business rationale, account/project/subscription ID, principal, owner, duration.
- **Change:** Reviewable diff, author, ticket ID, policy version.
- **Checks:** Linter/validator output, broad-permission analysis, allow and deny behavioral tests.
- **Approval:** Resource/data owner, plus IAM/security for high risk.
- **Deployment:** Deploying identity, scope, timestamp, API response.
- **Verification:** Readback config, effective access, or supported simulator results.
- **Operations:** Out-of-band change logs, drift detection, and access review timestamps.

### 12.2. Pre-deployment impact assessment

For policies that can block access (denies, guardrails, new conditions), assess the **blast radius**: which users, workloads, accounts, and APIs are affected. Use simulation/audit modes or small-scope testing where supported by the provider.

For example, before blocking resource creation in unapproved regions, check whether test-environment pipelines, managed automation services, and existing resources require updates. Rollbacks must be prepared and controlled because reversing an incorrect policy carelessly can create a vulnerability if it overly widens permissions.

### 12.3. A meaningful policy test suite

For the requirement "Developers can only read logs in the dev project," test scenarios must include at least:

| Test case | Expected result |
| --- | --- |
| Valid principal reads dev project logs | Allow |
| Valid principal deletes dev logs | Deny |
| Valid principal reads production logs | Deny |
| Principal outside approved group reads dev logs | Deny |
| Expired token/credential attempts operation | Rejected |
| Principal switches teams, old grant revoked, attempts reading dev logs | Deny |
| Principal uses direct grant path outside group | Detected and remediated per policy |

Do not write tests that merely assert a policy file contains the string `"Allow"`; test **what access is actually permitted or denied** across business scenarios.

## 13. Detecting policy drift and residual access

**Policy drift** is divergence between the approved desired configuration and the actual configuration in the cloud—for instance, an administrator editing a policy directly in the console without updating the repository/IaC.

**Residual access** is permission remaining when an identity, role, or workload is no longer eligible; it can arise from drift, provisioning failures, direct grants, unintended trusts, or unexpired sessions.

### 13.1. Reconciling desired vs actual

~~~text
event = getAuthorizedLifecycleEvent(identityId)
targets = discoverAllRelevantCloudTargets(identityId)

for target in targets:
    desired = calculateApprovedAccess(identityId, target)
    actual = enumerateAssignmentsPoliciesTrustAndCredentials(identityId, target)
    staleGrants = normalize(actual) - normalize(desired)

    for grant in staleGrants:
        revokeWithAudit(grant)

    effective = verifyAccessUsingSupportedMethods(identityId, target)
    if effectiveMatchesPolicy(effective, desired):
        markVerified(event, target)
    else:
        escalateWithOwner(event, target, effective)
~~~

This is **conceptual pseudocode**. Simple set subtraction is valid only after fully normalizing principal, source group, role, scope, conditions, and expiration. An organization-level role is not equivalent to an identically named role on one project. **Effective access** may not be fully enumerable via a single API; combining IAM analysis and controlled access testing is sometimes necessary.

### 13.2. Sources to inspect

| Access source | Residual access indicator |
| --- | --- |
| IdP and linked groups | User changed teams yet remains in group granting old role |
| Direct IAM assignments/bindings | Permissions remain bound to principal despite group removal |
| IAM policies/trusts | Another role still allows the source principal or issuer to assume access |
| Resource policies | Bucket/secret/database still permits an invalid principal or account |
| Cloud-local identities | SSO-independent user or key remains active |
| Service account impersonation | Departed/moved user retains path to use a broad service account |
| Credentials/sessions | Unexpired token or key; session not appropriately revoked |
| Policy drift | Direct edits lacking approval or absent from IaC |

### 13.3. Do not confuse a request with an outcome

A workflow should distinguish statuses:

~~~text
REQUESTED   Permission grant or revocation request created
APPROVED    Authorized party approved
APPLIED     Target system reported change success
VERIFIED    Readback/effective-access query confirmed requirements met
FAILED      Change or verification failed
EXCEPTION   Exception with owner, rationale, and remediation deadline
~~~

When a Leaver event is in `APPLIED` state while a direct role assignment or independent credential remains, the event is **not complete**. If a temporary session cannot be invalidated immediately, record the limitation, risk mitigations, and actual expiration time.

## 14. Practical scenario: role transfer and leftover policy

Suppose an enterprise runs the Learning application across three environments:

- **learning-dev:** Engineers can view logs and deploy for testing.
- **learning-staging:** CI/CD pipeline deploys after passing review.
- **learning-prod:** Only approved on-call responders hold incident-response permissions.

Employee **Lan**, ID `EMP-4017`, initially belongs to Learning Backend. Each environment resides in its own cloud boundary per organizational architecture.

### 14.1. Joiner

The JML workflow verifies Lan is active in HRIS, creates/syncs the IdP account, and adds her to Learning Developers. Through standard policy, Lan receives `logs.read` in `learning-dev`. Lan cannot modify IAM or use production deployment roles.

Check results:

~~~text
EMP-4017 + logs.read + learning-dev     -> ALLOW
EMP-4017 + logs.delete + learning-dev   -> DENY
EMP-4017 + deploy + learning-prod       -> DENY
~~~

This is expected business behavior, not literal output from a specific cloud API.

### 14.2. Mover

Lan transfers to Data Analytics. New desired access allows reading a classified dataset in `analytics-dev`, removing `learning-dev` log-reading access.

The system updates the IdP group properly, yet a **direct assignment** for Lan remains in `learning-dev` in the cloud. Furthermore, a previously created log bucket resource policy still references the old principal. Checking only groups would falsely mark the workflow complete.

~~~mermaid
flowchart LR
    HR["HRIS: Mover"] --> DES["New desired access"]
    DES --> IDP["IdP group updated"]
    IDP --> AUD["Reconciliation"]
    GR["Leftover direct role assignment"] --> AUD
    RP["Leftover resource policy"] --> AUD
    AUD --> FIX["Revoke grant and update policy"]
    FIX --> VERIFY["Verify effective access"]
    VERIFY --> DONE["Verified + evidence"]
~~~

Once the direct grant and invalid resource policy path are removed, the system re-verifies access is denied and logs the approver, resource ID, before/after state, timestamp, and outcome.

### 14.3. Leaver

Later, Lan leaves the company. The IdP disables the account; target clouds revoke remaining roles/bindings. Auditors check related IAM, trusts, sessions, and credentials. If Lan owned a pipeline, ownership is transferred and shared credentials rotated where needed.

Example audit record (fictional data):

~~~json
{
  "eventId": "JML-LEAVER-0417",
  "identityId": "EMP-4017",
  "eventType": "leaver",
  "source": "HRIS",
  "target": "learning-dev",
  "policyReference": "learning-dev-log-read",
  "operation": "revoke_stale_entitlements",
  "status": "verification_pending",
  "approvedChange": "IAM-2026-0417",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

The `verification_pending` status is **not proof of revocation**. Only after checking cloud target state can the system mark `verified` or record `exception`/`failed` with a remediation owner.

### 14.4. Should a shared policy be deleted?

Do not delete the `learning-dev-log-read` policy if other engineers still validly use it. Separate the **policy definition** from **Lan's assignment**. Conversely, if a policy was created solely for a retired integration, retire the policy and revoke all dependent paths through a verified change process.

## 15. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Granting `Action: "*"`, `Resource: "*"`, or Administrator to automation | Compromised workload gains broad control | Dedicated role, minimal actions/resources, short-lived credentials |
| Checking only role name, ignoring scope | "Reader" attached at organization level instead of project | Check principal – role – scope – conditions upon approval |
| Checking only IdP groups | Misses direct grants, local users, and resource policies | Inventory permissions across all target clouds |
| Overly broad federation trust | Tokens from unapproved sources can receive roles | Constrain issuer, audience, subject, and environment |
| Using user-editable tags as security conditions | Subject manipulates attributes to bypass controls | Govern attribute sources, restrict tag-editing permissions |
| Treating SCP/permissions boundaries as granting mechanisms | Misinterprets Allow/Deny and fails investigations | Distinguish which layers grant vs constrain |
| Confusing Azure Policy with Azure RBAC | Baseline exists without controlling principals | Separate governance policies from IAM role assignments |
| Confusing ID tokens with access tokens | API validates wrong token audience and purpose | Validate exact token type, issuer, audience, and lifetime |
| Reviewing policy definitions without reviewing assignments | Well-written role is assigned to the wrong people | Review entitlements by person, owner, scope, and expiration |
| Deleting shared roles/policies when one person leaves | Disrupts other users and services | Revoke the specific principal's assignments/credentials |
| Trusting a successful revoke API call means safe | Other permissions or sessions persist | Read back actual/effective access and store results |
| Editing production console outside version control | Policy drift and missing audit trail | Policy-as-code, change monitoring, and reconciliation |
| Using long-lived static keys for CI/CD | Leaked secrets or persistence after pipeline retirement | Federation, secret manager, rotation, and owner |
| Skipping Deny tests | Policy allows needed operations while remaining overly broad | Test both desired Allow paths and mandatory Deny paths |

## 16. Operational and audit metrics

| Metric | How it is used |
| --- | --- |
| **Percentage of policies with owner, purpose, and review cadence** | Evaluates governance over the policy catalog |
| **Count of overly broad policies or roles** | Prioritizes narrowing wildcards and privileged permissions |
| **Stale grants after Mover/Leaver** | Measures residual access per target cloud |
| **P95 entitlement revocation time** | From JML event effective time to verified revocation |
| **Percentage of JML completed VERIFIED** | Avoids counting merely sent or partially applied requests |
| **Policy drift events count** | Identifies out-of-band edits or configuration divergence |
| **Percentage of time-bound privileged access** | Measures control over high privileges |
| **Cross-account/federation trusts lacking owners** | Detects unintended access paths |
| **Unreviewed service accounts/keys count** | Reduces orphan credentials and residual workload access |
| **Percentage of policy changes with test results** | Measures change workflow quality |

Measure across **provider, production/non-production environment, principal type, and permission sensitivity**. A residual IAM-modification permission in production is far graver than a restricted read role in a sandbox.

### 16.1. Audit evidence to retain

- JML event source and stable identity ID; status and effective date.
- Policy/role/binding ID, version, scope, principal, owner, and approver.
- Before/after contents and change rationale, ticket, and policy validation results.
- Executing person/automation, timestamp, API response, and operation logs.
- Readback results, effective-access checks, and verification timestamp.
- Exceptions, impact scope, remediation owner, deadline, and closure history.
- Investigation data retained under appropriate retention policies and access controls.

Do not log raw tokens, private keys, or secrets merely to generate evidence. Record identifiers/metadata sufficient to trace changes while protecting sensitive log data.

## 17. Practice exercises and self-check questions

### Exercise 1: Development resource read-only policy

Requirement: A development team needs to read logs for an application in a dev project and must be blocked from reading production logs.

Draft a business policy specification covering principal, actions, resources, conditions, owner, review period, and Allow/Deny test cases. Then select the corresponding mechanism in the target cloud provider, and explain how transfers to another team are handled.

**Hint:** IdP group membership is only one grant path; check direct grants, inherited permissions, and resource policies. Expected outcomes must allow required tasks and deny out-of-scope actions.

### Exercise 2: Does an SCP grant permissions?

An AWS account has an SCP allowing a set of actions, yet the user's role lacks an identity policy for those operations. An administrator claims the SCP already granted access.

**Answer:** That conclusion is incorrect. An SCP sets maximum permission boundaries within supported scopes and **does not create Allow permissions** for a principal. Valid permission paths from relevant policies are required, without being blocked by applicable limits or explicit denies.

### Exercise 3: Azure Policy and Azure RBAC

A production subscription has an Azure Policy requiring the `costCenter` tag. An auditor needs to view VM configurations without modifying or deleting VMs. Can we just create an Azure Policy to grant them permissions?

**Answer:** No. Azure Policy governs resource state; you need an appropriate Azure RBAC role assignment at the approved scope—for example, an appropriate read permission—and then verify write actions are denied.

### Exercise 4: Deleted pipeline with lingering trust

An old CI/CD repository was disabled, yet the cloud role still trusts an overly broad issuer/subject; another repository can obtain valid tokens.

**Remediation:** Narrow or delete the unneeded trust, revoke related credentials, check role permissions, and run access tests per procedure. Closing a pipeline's lifecycle must cover workload policies and trusts.

### Exercise 5: Policy drift in production

An IaC pipeline defines a log-reading role. An engineer edited the role in the console to add log-deletion permissions. A subsequent Mover event reconciled only group membership.

**Question:** Is the system safe?

**Answer:** No. Detect the drift against the approved policy, investigate who edited/used the new permission, restore or update via an approved workflow, reconcile effective access, and retain audit records.

## 18. Cloud policy design and operations checklist

1. **Right policy type:** Are you addressing IAM access, trust, guardrails, Conditional Access, or resource configuration?
2. **Right principal:** Is there a stable identity ID, owner, and authoritative source for the human/workload?
3. **Right actions:** Are permissions restricted to required tasks; have escalation paths been checked?
4. **Right resource/scope:** Specify exact account, subscription, project, and resources; review inherited permissions.
5. **Right conditions:** Use only attributes/context with trusted sources and cloud-provider enforcement support.
6. **Right trust:** For federation, constrain issuer, audience, principal, and appropriate subject/claims.
7. **Right JML:** Joiner grants approved permissions; Mover revokes old access; Leaver handles all related access paths.
8. **Right workloads:** Service accounts, managed identities, and pipelines have policies and lifecycles independent of employees.
9. **Right approvals:** Sensitive permissions have owners, business rationale, reviews, and expirations.
10. **Right change process:** Policy-as-code, syntax/semantic checks, Allow/Deny tests, review, and rollback.
11. **Right verification:** Configuration readback and effective-access checks; monitor drift and per-target deployment errors.
12. **Right auditing:** Record executor, before/after diff, actual outcomes, exceptions, and revocation evidence.

## 19. Summary

**Cloud policies** express and enforce cloud resource access rules, yet each platform has distinct policy types and layers. **AWS IAM** combines identity/resource policies, trusts, and limits such as permissions boundaries or SCPs; **Azure** separates Azure RBAC from Azure Policy and Entra Conditional Access; **Google Cloud** uses IAM allow bindings alongside applicable deny and organizational constraint mechanisms.

In identity lifecycle management, policies must connect to **trusted identity sources**, **IdP/SSO/SCIM or provisioning mechanisms**, **RBAC/ABAC** permission organization, and **service account/workload** lifecycles. Every **Joiner–Mover–Leaver** event must result in the correct permission state at target clouds. Specifically, to reduce **residual access**, detect policy drift, invalid grants/trusts, and active credentials and sessions; declare completion only when **actual permissions are verified with audit evidence**.
