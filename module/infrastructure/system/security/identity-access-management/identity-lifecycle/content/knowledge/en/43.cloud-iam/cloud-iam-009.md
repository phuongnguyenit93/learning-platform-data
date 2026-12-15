# Cloud privilege escalation

**Chapter:** Cloud IAM  
**Topic:** Cloud privilege escalation  
**Scope:** Identifying, preventing, detecting, reviewing, and remediating direct or indirect privilege escalation paths on AWS, Microsoft Azure, and Google Cloud; tied to the **Joiner–Mover–Leaver (JML)** identity lifecycle.

> This lesson focuses on **defensive design, permission assessment, and auditing**. Scenarios describing privilege escalation capabilities serve as risk models for review, not exploitation procedures. Verification is performed strictly on authorized accounts, resources, and environments.

## 1. What is cloud privilege escalation?

**Privilege escalation** occurs when a principal (user, application, or workload) can obtain permissions **beyond its approved scope** via IAM configurations, trust relationships, credentials, service accounts, pipelines, or other cloud environment components.

Example: an engineer's account is permitted only to manage development applications, yet holds permission to edit the deployment configuration of a workload running under an identity with production administrative privileges. That person could then affect the production environment **indirectly**, even though no direct role on their account is named Administrator.

Distinguish two cases:

1. **Authorized elevation:** An on-call operator requests production incident-response privileges, is approved, strongly authenticated, time-bound, and audit-logged; this is legitimate administration when compliant with policy.
2. **Unauthorized privilege escalation:** A subject grants itself extra permissions, abuses an overly broad trust path, or alters a high-privilege component without approval.

Cloud privilege escalation is an **Identity and Access Management (IAM)** problem because effective authority is not defined by a role name alone. It depends on **who controls roles, policies, credentials, source code, identity-bearing resources, and session conditions**.

### 1.1. Learning objectives

After this lesson, learners will be able to:

- Distinguish direct access, indirect access, effective permissions, and permissions capable of leading to other permissions.
- Identify risk groups such as IAM policy edits, trust edits, impersonation, credential management, high-privilege workload deployment, and cross-account/cross-tenant access.
- Understand key differences across AWS IAM, Azure RBAC/Microsoft Entra, and Google Cloud IAM.
- Design **least privilege, separation of duties (SoD), RBAC/ABAC, JIT/PAM** controls, and secure federation.
- Connect these controls to **Joiner–Mover–Leaver** workflows for employees, partners, and service accounts.
- Propose defensive tests, detection signals, incident response steps, and audit evidence.

## 2. Foundational concepts

| Concept | Meaning | What to inspect |
| --- | --- | --- |
| **Identity** | Identity governed from HRIS, IdP, cloud, or workload registry | Is it valid, owned, and active in its lifecycle? |
| **Principal** | Requesting subject evaluated by IAM | Can be a user, role session, service account, or managed identity |
| **Role** | Entity or permission set per provider model | Which actions can it take, on which resources? |
| **Permission / policy** | Rule allowing, denying, or restricting actions | Does it allow administering permissions or credentials? |
| **Trust** | Rule deciding which identity/issuer may assume or use permissions | Does it accept overly broad source principals? |
| **Role assignment / IAM binding** | Links a principal to a role at a scope | Direct or inherited? What is the expiration? |
| **Credential/session** | Proof used to exercise permissions for a timeframe | Can it be refreshed, revoked, and traced? |
| **Impersonation / role assumption** | Source principal acts as another principal/role when permitted | Does the target principal hold stronger permissions? |
| **Effective access** | Actual permissions after evaluating policy layers and conditions | Are there indirect paths to greater privileges? |
| **Entitlement** | Access rights currently granted to an identity | Does it match job duties and JML status? |

**Assigned roles** do not always equal **effective permissions**: deny policies, permissions boundaries, scopes, or conditions can block operations. The converse matters just as much: a principal without a direct Administrator role can still **gain administrative control via indirect paths**.

### 2.1. Example of direct access vs indirect access

A principal holds:

- Direct permission: read logs of the Analytics service.
- Additional permission: edit configuration of the Analytics production deployment pipeline.
- That pipeline uses a workload identity able to update the production application.

In a privilege graph, pipeline-edit capability creates an **indirect influence path** to the workload's permissions. This signals the need to check **pipeline edit rights, approvals, code reviews, CI environments, trusts, and the workload identity's permissions**.

Never automatically conclude that anyone who can edit a repository holds every permission of the pipeline: it still depends on branch protection, workflow approvals, OIDC conditions, runner isolation, and actual deployment mechanics. Still, treat it as a **potential permission path** requiring analysis.

## 3. Privilege graph: from principal to sensitive actions

A useful security review model is the **privilege graph**. Nodes represent principals, groups, roles, credentials, services, and resources; edges represent capabilities to assign roles, assume roles, modify policies, use service accounts, or alter workload configs.

~~~mermaid
flowchart TD
    U["Source user / workload"] --> G["Group / direct IAM grant"]
    G --> R["Role with direct permissions"]
    R --> API["Permitted Cloud APIs"]
    R --> P["Capability to alter IAM policies/trusts"]
    R --> S["Capability to use a workload identity"]
    R --> C["Capability to access sensitive credentials"]
    P -.-> HIGH["High-privilege principal / role"]
    S -.-> HIGH
    C -.-> HIGH
    HIGH --> PROD["Sensitive production operations"]
    GUARD["Least privilege, boundaries, deny, approvals, JIT"] -.-> P
    GUARD -.-> S
    GUARD -.-> C
~~~

Dashed edges indicate **capability to form an access path** requiring inspection, not that IAM automatically allows every transition.

### 3.1. Four questions of an assessment

1. **What does the principal currently hold?** Identity, groups, roles, policies, resource access, and credentials.
2. **What can the principal change?** IAM grants, trusts, workload configurations, service accounts, secrets, pipelines.
3. **If changed, what are the resulting permissions?** Which privileges does the target principal or workload hold that the source was not approved for?
4. **Which controls genuinely block that path?** Independent approvals, scopes, conditions, denies, runtime isolation, deployment integrity, or provider mechanisms?

An assessment that only counts roles without answering question two routinely misses escalation paths.

### 3.2. Three layers to separate

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is requesting? | IdP, MFA, SAML, OIDC, instance identity |
| **Authorization** | Which requests are permitted? | AWS IAM policies, Azure RBAC, Google Cloud IAM |
| **Control plane / delegation** | Who can alter identities, permissions, or executing workloads? | Edit trust, assign roles, administer CI/CD |

Effective defense must cover all three. Strong SSO with overly broad policies remains risky; narrow policies with a compromised pipeline or workload identity can still cause incidents.

## 4. Taxonomy of privilege escalation paths

| Risk category | Configuration indicator | Potential impact |
| --- | --- | --- |
| **Policy mutation** | Principal can edit/attach policies to itself or a used role | Opens actions/resources beyond approved permissions |
| **Role/assignment administration** | Can assign higher roles to users, groups, or service principals | Acquires or transfers elevated permissions |
| **Trust expansion** | Can alter issuer/principal conditions allowed to assume a role | Lets unapproved origins obtain credentials/roles |
| **Impersonation/delegation** | Can act as a high-privilege service account/role | Bypasses direct limits on the source principal |
| **Credential minting** | Can create keys, tokens, or secrets for a stronger identity | Sustains access outside normal paths |
| **Workload configuration control** | Can deploy/edit code or runtime using a strong identity | Affects resources using the workload's permissions |
| **CI/CD supply-chain control** | Can alter workflows/repositories/runners holding a cloud role | Exercises pipeline permissions outside approved process |
| **Cross-account/cross-tenant trust** | Trust or resource policy accepts overly broad external sources | Opens access across organizational boundaries |
| **Resource policy manipulation** | Can alter ACLs/policies of buckets, keys, secrets, services | Creates access paths to data or other principals |
| **Recovery/break-glass misuse** | Emergency credentials lack owners, reviews, or alerts | Bypasses routine approval workflows |

These are **defensive inspection categories**, not proof a system is exploitable. Actual risk depends on how the provider evaluates permissions, scope, conditions, target roles, and edit capabilities on related components.

### 4.1. Vertical and horizontal escalation

**Vertical escalation** is rising to a higher privilege tier—for example, from reading logs to administering IAM. **Horizontal escalation** is crossing boundaries between principals or resources at a comparable tier under different owners—for instance, workload A accessing workload B's credentials.

In cloud environments, horizontal access can become vertical escalation if the accessed peer principal carries a stronger role. Analyze **target identities and permission scopes**, rather than merely classifying behavior labels.

## 5. Pitfall: assessing permissions solely by role name

A role named **Reader** does not reveal full risk without knowing scope, actual permissions, data rights, conditions, and alternate grant paths. Similarly, a role named **Deployer** may permit modifying a production environment bound to a high-privilege managed identity.

### 5.1. Capability risk matrix

| Capability | Points to verify |
| --- | --- |
| Read metadata | Does it expose structure or sensitive data? Is scope overly broad? |
| Read secrets | Does the secret grant credentials for a stronger principal? |
| Create/modify workloads | What identity does the workload carry? Who can change runtime identity? |
| Assign/modify roles | Can the principal manufacture permissions for itself? |
| Edit IAM trust | Can it add unapproved issuers/principals? |
| Create service account keys | What permissions does the service account hold? Who holds and rotates keys? |
| Alter Git workflows or runners | Can it trigger production deployment roles? |
| Alter logging configuration | Can it conceal permission-change activity? |

Assess **combinations of permissions**. A permission to manage workloads may be valid on its own, and a permission to use a privileged identity may be valid in another context; combining both on one principal can open unintended escalation paths.

### 5.2. Desired, assigned, and effective access

~~~text
desiredAccess  = permissions approved per duties and JML status
assignedAccess = permissions attached via roles, groups, bindings, trusts, policies
effectiveAccess = executable permissions after evaluating scope, conditions, denies
potentialEscalationPaths = ability to alter or use other principals/permissions

ReviewResult = compare(
    desiredAccess,
    assignedAccess,
    effectiveAccess,
    potentialEscalationPaths
)
~~~

This is **conceptual pseudocode**, not a multi-cloud permission solver. A role blocked by a guardrail remains an assigned grant needing governance; if the guardrail changes, the grant can become active.

## 6. Trust, federation, and permission-expansion risks

**Federation** lets an IdP or workload issuer provide identity proof so the cloud issues sessions or maps principals. Weakly constrained trust increases the set of subjects able to receive a strong role even when permissions policies remain untouched.

### 6.1. Trust conditions to understand

- **Issuer:** Which source issued the token/assertion?
- **Audience/recipient:** Which service was the proof issued for?
- **Subject:** Which person/workload is described?
- **Additional claims:** Repository, branch, environment, tenant, group, or other attributes.
- **Credential validity:** Signature, expiration, and appropriate correlation/replay controls.
- **Cloud role mapping:** Which principal is bound/permitted to assume which role at which scope?

**A validly signed token does not equate to eligibility to assume a role.** Evaluate issuer, audience, subject, and trust conditions per provider mechanics, while securing the token-issuing system and attribute sources.

### 6.2. Workforce and workload have distinct risk paths

| Workforce federation | Workload federation |
| --- | --- |
| Users authenticated via IdP/SSO, SAML, or OIDC | Jobs/Pods/runtimes authenticated via issuer or managed identity |
| Risks from bad group mappings, expired guests, missing MFA | Risks from broad repo/branch/environment rules, in-runtime tokens, compromised runners |
| JML driven by HRIS/contractor registry | JML driven by service catalog, repositories, and deployment registry |
| Permissions aligned with job duties and approvals | Permissions aligned with service/pipeline tasks |
| User sessions must be handled after Leaver | Workload credentials must be revoked upon retirement |

When a person changes groups, never update only the IdP group and assume direct cloud role assignments vanished. When a pipeline switches repositories, never grant new trust while leaving old trust intact indefinitely.

### 6.3. Confused deputy in cross-account access

A third-party service trusted by customers to act on behalf of multiple organizations may inadvertently execute requests in the wrong tenant context unless customers are distinguished. In suitable AWS cross-account relationships, an **external ID** can help mitigate confused deputy risks. This is a **trust and context validation** measure, not a replacement for least privilege on the target role.

## 7. AWS: permission groups requiring special review

In AWS, permissions can originate from identity-based policies, resource-based policies, IAM role trusts, STS sessions, and boundary layers such as permissions boundaries or **AWS Organizations Service Control Policies (SCPs)**.

**SCPs and permissions boundaries do not grant permissions on their own.** They set caps under supported evaluation models. Where applicable, an **explicit deny** blocks actions even when an Allow exists elsewhere. However, AWS effective permissions have specific nuances; consult official IAM analyzers and documentation matching the service and principal type.

### 7.1. Policy and role administration

Capabilities to alert on when held by principals without IAM administration duties:

| AWS IAM capability group | Audit question |
| --- | --- |
| Create/edit policies or change default policy version | Can the principal expand permissions of a role it uses? |
| Attach/detach managed policies or inline policies | Can it grant extra rights to itself or a controlled principal? |
| Edit a role's trust policy | Can it widen which principals can assume the role? |
| Change permissions boundary | Can it remove a permission-capping layer? |
| Manage group/role membership | Can it add unauthorized users/workloads to high-privilege groups? |
| Manage credentials | Can it create or rotate access keys of another privileged principal? |

Do not treat every IAM administration permission as anomalous. Platform Security may require them to operate; the key is **scope, subject, approval, separation of duties, and change evidence**.

### 7.2. IAM roles, `iam:PassRole`, and execution services

In AWS, **`iam:PassRole`** is the permission governing passing a role to a supported AWS service. If a principal can both configure/launch an eligible compute resource and pass it a high-privilege role, assess whether the workload can exercise that role's permissions.

**Key accuracy point:** `iam:PassRole` **is not a standalone API event**. Monitoring must inspect service APIs that create/update resources carrying a role field, related IAM actions, and role usage events, rather than waiting for a CloudTrail event literally named `PassRole`.

Control layers:

1. Restrict which roles a principal may pass using supported resources and conditions.
2. Restrict which services or environments can receive the role.
3. Restrict who can create/modify workloads using privileged roles.
4. Record approval when attaching production roles to resources.
5. Inspect both the workload's identity and the deployer's role.

Do not conclude `iam:PassRole` alone grants every permission of the role; evaluate the ability to create/control the target service and how the identity is actually used.

### 7.3. AssumeRole, role chaining, and trust

**AssumeRole** or SAML/OIDC federation can issue **temporary credentials** for a role when the source principal qualifies. Paths from a low-privilege principal to a high-privilege role must be checked via:

- The target role's trust policy.
- Source principal permissions under required evaluation rules.
- Session policies, boundaries, and applicable limits.
- Intermediate grant paths or chained roles.
- Accompanying resource-based policies or cross-account access.

In reviews, separate **configured trust** from **whether a session can actually assume the role**. Controlled testing or provider analysis tools should confirm effective behavior.

### 7.4. Access keys and credential management

Long-lived IAM user access keys create residual exposure if the creator leaves or a repository is deleted. Prefer roles/STS and runtime-managed identities where appropriate; still constrain source principals, target roles, and scope for temporary credentials.

If a principal can manage keys of a high-privilege identity, treat it as an escalation risk path and apply strict access control. Never record keys, session tokens, or secret access keys in audit logs.

### 7.5. AWS workload reviews

EC2 instance profiles, Lambda execution roles, ECS task roles, EKS IRSA/Pod Identity, and CI/CD web identity all require review:

| Component | Inspection |
| --- | --- |
| Instance/task/execution role | Does the app truly need all actions/resources? |
| Role trust | Can only approved runtimes/services/issuers receive the role? |
| Deployment permissions | Who edits code/config of workloads carrying this role? |
| Metadata endpoint | Can workloads inadvertently access node/instance credentials? |
| Cross-account delegation | Do trust scope and owner match the contract? |
| Audit | Are role assumptions and configuration edits logged and monitored? |

## 8. Azure: RBAC, Microsoft Entra, and workload identities

In Azure, a **role assignment** links a security principal, role definition, and scope. Permissions can inherit from management group, subscription, or resource group down to child resources.

~~~text
Azure RBAC assignment
    = (principal, roleDefinition, scope)

Inspect simultaneously:
    Management-plane permissions
    Data-plane permissions
    Roles inherited from parent scopes
    Conditions / deny assignments where supported
    Permissions in Microsoft Entra and related application systems
~~~

**Microsoft Entra directory roles** and **Azure RBAC roles** are separate role systems, despite certain governance links or flows between them. Never treat Global Administrator, Owner, Contributor, and User Access Administrator as equivalent.

### 8.1. Role assignment administration

Principals able to create/modify Azure RBAC role assignments in sensitive scopes must be governed as high privilege. **Owner**, **Role Based Access Control Administrator**, or **User Access Administrator** (per scope and conditions) carry authorization-management power. Never grant these merely for a workload to read data or deploy a standard service.

During reviews:

- Which principals can manage assignments at this scope?
- Are role assignments constrained by conditions or PIM/JIT?
- Who can grant permissions to themselves or workloads they control?
- Are permissions inherited from a broader parent scope than intended?
- Are role assignments created/deleted outside approved IaC workflows?

### 8.2. Contributor is not synonymous with Owner

Azure **Contributor** can manage many resources within its scope yet generally **cannot directly assign Azure RBAC roles** like Owner. However, depending on the service and specific permissions, modifying app/compute configurations can interact with workload identities, data, or high-privilege execution mechanisms.

Therefore, neither assume "Contributor gets every role" nor claim "Contributor poses zero privilege escalation risk." Analyze **resources carrying managed identities, deployment mechanisms, and attached identity permissions**.

### 8.3. Managed identities and service principals

A **system-assigned managed identity** generally shares the lifecycle of one resource. A **user-assigned managed identity** has an independent lifecycle and can be used across multiple supported resources.

Defensive questions:

1. Who can attach or swap identities on the resource?
2. Which RBAC roles and scopes does the attached identity hold?
3. Who can modify code, configurations, or extensions of workloads using that identity?
4. Do applications/service principals hold valid client secrets, certificates, or federated credentials?
5. When the workload retires, do RBAC assignments and user-assigned identities remain?

**Sharing one broad user-assigned managed identity across multiple services** widens blast radius. Separating identities by duty makes isolation and revocation easier.

### 8.4. Microsoft Entra applications and federation

Permissions to create/edit application credentials, service principals, or federated identity credentials can affect authentication paths of privileged apps. Reviews must connect **Entra identity administration rights** with **the service principal's Azure roles and resource access**.

Do not assume an Entra app-admin right automatically manages every Azure resource; the actual risk path depends on **the target application/service principal's real permissions** and directory governance rights.

### 8.5. Privileged Identity Management and Conditional Access

**Microsoft Entra Privileged Identity Management (PIM)** supports eligibility, time-bound activation, approvals, and conditions for supported roles. **Conditional Access** enforces authentication, device, or sign-in context rules per configuration.

**PIM/JIT does not replace least privilege** and does not automatically invalidate every already-issued token when an activation window ends. Inspect role assignments, session lifetimes, refresh behavior, and target service behavior.

## 9. Google Cloud: IAM bindings, service accounts, and delegation

Google Cloud IAM uses **role bindings** on an organization, folder, project, or supported resource to grant permissions to principals. Beyond direct roles, inspect **IAM Conditions, deny policies, Organization Policy constraints**, and other applicable boundaries.

### 9.1. Permissions to modify IAM policies

If a principal can alter IAM policies on critical resources, check whether it can grant new roles to a controlled principal. Policy-management rights must be isolated from workloads that only need to read logs.

Review:

- Scope of `setIamPolicy`: organization, folder, project, or resource?
- Can the principal add/remove bindings and escalate roles?
- Are policy versions, conditions, and guardrails protected?
- Who approves and deploys policy changes via IaC?
- Are policy updates logged and read back post-change?

### 9.2. Service account impersonation

This is a major indirect path. A source principal may hold permission to **mint tokens for or impersonate a service account** via supported mechanisms. When assessing, examine:

1. Source principal's permissions to perform the specific impersonation action.
2. Roles/bindings held by the target service account.
3. Resource scopes and conditions of target permissions.
4. Who can grant or modify impersonation rights.
5. Logs of token issuance and API calls made under the target identity.

**Service Account Token Creator** and **Service Account User** carry distinct meanings. **Service Account User** supports scenarios like attaching/running a workload as a service account; it **does not equate** to minting access tokens like Token Creator. Still, if a principal can also configure a workload running under that service account, an indirect path arises requiring review.

### 9.3. Creating service account keys

User-managed service account keys can persist long-term and be copied outside the cloud. If a principal without credential administration duties can mint keys for a high-privilege service account, that risk must be addressed.

Defensive measures:

- Restrict who can manage service account credentials.
- Prefer attached identities, workload federation, or short-lived impersonation tokens where supported.
- Apply constraints/guardrails limiting key creation if permitted by organizational policy.
- Detect new keys, recording owner, purpose, and rotation lifecycle.
- Review the target service account's permissions, not only who can create keys.

### 9.4. Google Cloud Workload Identity Federation

External workloads can be trusted via pools/providers, attribute mappings, and conditions. Depending on configuration, principals receive direct access or impersonate service accounts.

If trust covers an overly broad set of source workloads or relies on manipulable claims, unapproved principals can obtain target permissions. Reviews must constrain **issuer, audience, subject, attribute conditions, principal sets, and binding scopes**, with testing confirming invalid origins are rejected.

### 9.5. Permission inheritance and denies

An organization-level `Viewer` binding spans far wider than the same role on one specific project. **Deny policies** and organizational constraints can block permissions where supported, yet denies/constraints **never grant** entitlements.

Permission analysis outputs must identify effectively active policies rather than merely counting roles on a single project.

## 10. Kubernetes and cloud IAM boundaries

Kubernetes has its own **ServiceAccount** and **RBAC** controlling the Kubernetes API. Cloud IAM uses provider-specific principals/roles/bindings. When a Pod runs in EKS, AKS, or GKE, workload identity mechanisms can link a ServiceAccount to cloud permissions.

| Control surface | Example questions |
| --- | --- |
| Kubernetes RBAC | Who can create/edit Pods or attach ServiceAccounts in the namespace? |
| Admission and runtime | Who can run privileged containers, mount host paths, or read tokens? |
| Workload federation | Which issuer/subject maps to which cloud role? |
| Cloud IAM | Can the Pod's role read secrets/buckets or edit IAM? |
| Node/metadata boundary | Can Pods unexpectedly reach credentials assigned to nodes/instances? |
| Deployment control | Who can modify Pod image, command, environment, and service account? |

A Pod whose Kubernetes RBAC only reads ConfigMaps **can still hold a broad cloud role** if cloud trust is misconfigured. Conversely, a read-only cloud role does not prevent a Pod from modifying the Kubernetes API if Kubernetes RBAC is overly broad.

### 10.1. Risk by capability

**Permission to deploy/edit Pods** is sensitive in namespaces running workloads with strong cloud identities. **Permission to modify ServiceAccounts or annotations/federation configs** can also swap the identity a workload assumes if other control planes allow it.

Items to verify:

- Use dedicated ServiceAccounts for applications with different duties.
- Never grant broad cloud permissions to default ServiceAccounts.
- Restrict who can edit Deployments, Pods, ServiceAccounts, and admission policies.
- Protect projected tokens, metadata endpoints, and node credentials.
- Separate sensitive production workloads from development or untrusted workloads.
- Inspect cloud IAM bindings and Kubernetes RBAC independently.

### 10.2. Platform-specific integration

- **AWS EKS:** IRSA or EKS Pod Identity per supported mechanisms.
- **Azure AKS:** Microsoft Entra Workload ID and federated identity credentials in matching scenarios.
- **Google Kubernetes Engine:** Workload Identity Federation for GKE, using direct principals or linked service accounts per supported architecture.

Never copy one provider's configuration onto another. Read exact token/trust mechanics and target environment scopes during implementation.

## 11. CI/CD and infrastructure-as-code: indirect access paths

CI/CD systems typically hold power to **deploy, create resources, modify IAM, or control production workloads**. Anyone able to alter workflows or source code executed by a pipeline can influence the permissions that pipeline wields.

### 11.1. Access path model

~~~mermaid
flowchart LR
    USER["User with repository write access"] --> BRANCH["Branch / workflow changes"]
    BRANCH --> CI["CI/CD runner"]
    CI --> TOKEN["OIDC token / workload identity"]
    TOKEN --> TRUST["Cloud federation trust"]
    TRUST --> ROLE["Deployment role with cloud permissions"]
    ROLE --> PROD["Production service / IaC resource"]
    APPROVAL["Branch protection + review + environment approval"] -.-> BRANCH
    BOUNDARY["IAM least privilege + trust conditions"] -.-> TRUST
    AUDIT["Run audit + role assumption logs"] -.-> CI
~~~

This path can be blocked by reviews, protected branches, environment approvals, runner isolation, and trust conditions. Hence, **evaluate and test control layers** rather than assuming anyone with read or PR rights can wield deployment roles.

### 11.2. CI/CD review questions

1. Are workload roles for build, staging, and production separated?
2. Does trust properly constrain issuer, audience, subject, repository, and branch/environment?
3. Who can modify workflows, reusable workflows, runner images, variables, and secrets?
4. Which jobs require independent approval before receiving production credentials?
5. Does the pipeline hold IAM modification permissions without limits and reviews?
6. Are legacy robot accounts or old keys lingering outside OIDC federation?
7. When a repo changes owners or is archived, is trust revoked?

### 11.3. Sample policy requirement

~~~yaml
# Business policy pseudocode for CI/CD, not a provider IAM file
workload:
  id: analytics-staging-deployer
  repository: org/analytics-api
  environment: staging
identity:
  mode: oidc-federation
  trustedIssuer: approved-ci-provider
  expectedAudience: cloud-token-exchange
role:
  purpose: deploy-only-analytics-staging
  allowedScope: analytics-staging
  forbiddenCapabilities:
    - manage-cloud-iam
    - read-production-secrets
    - grant-privileged-roles
governance:
  owner: analytics-platform
  codeReviewRequired: true
  productionApprovalSeparate: true
~~~

These fields represent requirements that must be translated into concrete configurations; listing them in a repository YAML confers no security on its own.

## 12. Credentials, tokens, and sessions: escalating via another identity

Credentials include access keys, certificate private keys, OAuth access/refresh tokens, AWS STS session credentials, or secrets containing service login material.

**Reading a privileged credential** creates an access path independent of the reader's direct role. Risk depends on token type, audience, resource, lifetime, and usability.

### 12.1. Protection rules

- Prefer managed identities, workload identity federation, and short-lived credentials where supported.
- Never place keys/tokens into source code, images, logs, crash dumps, or CI artifacts.
- Separate **secret read** permissions from **secret administration** and **IAM change** permissions where feasible.
- Restrict who can create, rotate, or download credentials of privileged identities.
- Record owner, creation origin, expiry, last use, and rotation schedule for any still-needed credentials.
- Maintain workflows to block re-issuance and handle issued credentials/sessions on human/workload Leaver.

### 12.2. Short-lived does not equal absolutely safe

Stolen temporary credentials remain usable while unexpired. If trust or the source identity is compromised, an unauthorized actor can keep minting new credentials repeatedly. Therefore combine:

1. Protecting source/issuer and runtime.
2. Constraining trust and permissions.
3. Bounding TTL to match the task.
4. Revoking entitlements and keys/sessions per provider capabilities.
5. Monitoring role assumptions, token issuance, and anomalous API actions.

### 12.3. Do not treat revoking one grant as revoking every session

A session issued prior to role/group/trust changes can continue until expiration or service-specific blocking. For emergency Leaver events, identify which credential types exist and each provider's invalidation options; clearly document risk if immediate revocation is unavailable.

## 13. Least privilege and separation of duties

**Least privilege** must consider **actions, resources, scope, principals, trust, conditions, and duration**. Small permissions on one specific resource differ vastly from the same permissions granted across an entire organization.

### 13.1. Design matrix

| Business role | Permissions to allow | Permissions to avoid |
| --- | --- | --- |
| DevLogReader | View dev app logs at specific scope | Edit IAM or read production secrets |
| StagingDeployer | Deploy one staging service | Administer entire subscription/account |
| ProdIncidentViewer | Read metrics/logs for incidents | Assign high roles or disable auditing |
| JITProdOperator | Approved actions within incident window | Standing privileges or out-of-service access |
| IAMPolicyAuditor | Read policies, trusts, bindings, and change history | Modify/grant IAM |
| WorkloadSecretReader | Read secrets needed by that workload itself | Read secrets of all applications |
| KeyRotationAutomation | Rotate keys under protected workflow | Mint credentials for out-of-scope principals |

Role names in this table are **business examples**, not necessarily standard provider role names.

### 13.2. Separation of Duties (SoD)

SoD prevents a single subject from simultaneously controlling conflicting operations. Examples:

- Whoever requests production access does not self-approve that access.
- Whoever approves IAM changes cannot unilaterally bypass review on their own edits.
- A deployment workload does not grant Owner to its own service principal.
- A CI runner administrator does not implicitly control production cloud trust.

Effective SoD must inspect **indirect paths**: if someone cannot assign roles directly yet can edit the pipeline wielding that role, duty separation may fail its intent.

### 13.3. Permission boundaries, denies, and organization guardrails

Organization- or principal-level limits reduce blast radius if a role/policy is accidentally broad. Still distinguish:

- **Allow grants:** Rules creating valid access paths.
- **Deny/restriction:** Rules blocking or capping permissions within supported scopes.
- **Role scopes/conditions:** Resource, context, and time bounds.
- **Identity and CI controls:** Blocking unapproved origins from obtaining or exercising permissions.

Guardrails do not replace trimming underlying permissions. A broad role "currently blocked by a deny" still needs review because modifying the deny later exposes that access.

## 14. RBAC and ABAC in preventing privilege escalation

**Role-Based Access Control (RBAC)** organizes permissions by job function; **Attribute-Based Access Control (ABAC)** evaluates attributes of principals, resources, or requests per provider-supported mechanisms.

### 14.1. RBAC is not an automatic guarantee

A sound role catalog should include:

- Name and business purpose.
- Permission set, resource scope, and environment.
- Eligible humans/groups/workloads.
- Owner, approver, and access review cadence.
- Risk classification and conflicting roles or duties.
- Usage conditions, JIT/expiry where needed.

If a "Developer" role gets padded with production IAM editing rights, RBAC functions technically yet **role design fails security**.

### 14.2. ABAC requires trustworthy attributes

~~~yaml
# ABAC rule pseudocode, not deployed verbatim in cloud
principal:
  status: active
  team: analytics
  environment: dev
resource:
  ownerTeam: analytics
  environment: dev
request:
  action: logs.read
allowWhen:
  - principal.status == active
  - principal.team == resource.ownerTeam
  - principal.environment == resource.environment
  - request.action == logs.read
~~~

**Authorization-deciding attributes require protected sources.** If a principal can alter resource tags or workload claims itself to satisfy conditions, ABAC can open unapproved permission paths.

Moreover, not every cloud IAM queries HRIS status in real time. JML events must update groups/attributes/grants and **reconcile** promptly.

## 15. Privileged Access Management and approved elevation

In production operations, certain tasks legitimately require elevated rights. **PAM, PIM, Just-In-Time (JIT)**, or time-bound approval workflows provide governed, auditable elevation paths.

### 15.1. Valid elevation flow

~~~mermaid
sequenceDiagram
    participant U as Operator
    participant I as IdP / MFA
    participant P as Privileged access workflow
    participant A as Resource owner / approver
    participant C as Cloud IAM
    participant L as Audit
    U->>P: Request role + resource + reason + duration
    P->>A: Approve per risk level
    A-->>P: Approved or Denied
    P->>I: Verify strong auth per policy
    I-->>P: Authentication satisfied
    P->>C: Activate time-bound permission
    C-->>U: Appropriate session/entitlement
    C->>L: Log changes and permission usage
    P->>C: Revoke upon expiry or stop
    C->>L: Readback and verification status
~~~

Not every provider uses identical APIs or JIT mechanics; the diagram illustrates governance logic.

### 15.2. Principles

1. Define **who is eligible** rather than granting standing rights to all staff.
2. Record business reason and ticket/incident.
3. Require independent approval when risk warrants it.
4. Enforce MFA, device posture, or session conditions where supported.
5. Grant minimal permissions by resource and duration.
6. Log actions executed while elevated permissions are active.
7. Revoke entitlements, check surviving sessions/credentials, and save evidence.

**Ending a JIT window does not necessarily invalidate all issued tokens instantly.** Manage credential/session lifecycles separately.

### 15.3. Break-glass

Emergency accounts or roles keep operations running if IdP/SSO or central provisioning fails. They require independent controls, credential protection, alerts on every use, and periodic reviews.

Never turn break-glass into a daily access channel or bypass logging. Infrequent usage is normal; never delete automatically merely due to low last-used counts.

## 16. Joiner–Mover–Leaver for users and privileged access

Privilege escalation directly ties to lifecycle governance. When an identity's duties change, **the ability to receive or manufacture high privileges** must update accordingly.

| Event | What to verify | Actions |
| --- | --- | --- |
| **Joiner** | Verified person, valid job role, and valid approval? | Grant minimal roles; never grant privileged rights by default |
| **Mover** | After changing team/project, are old trusts, IAM admin, or service account impersonation still needed? | Revoke old roles and indirect paths, resolve SoD, grant exact new access |
| **Leaver** | Which IdP/accounts/keys/sessions/trusts still allow access? | Disable source, revoke grants and credentials, verify per target |

### 16.1. Joiner: never infer privileges from generic titles

A newly hired Software Engineer does not implicitly need Owner across an entire AWS account/Azure subscription/Google Cloud project. Roles must derive from **actual duties, scope, and approvals**.

Permissions to edit IAM or impersonate high-privilege service accounts require explicit justification; never grant them automatically via broad groups merely because SSO sign-in succeeded.

### 16.2. Mover: prevent privilege accumulation

For example, an employee moves from Platform Security to Data Analytics. Adding `DataReader` without removing `IAM Policy Administrator` leaves old permissions intact for direct or indirect use.

Workflow:

1. Receive Mover event from HRIS/authoritative source.
2. Compute **desired access** for the new position.
3. Query direct grants, group grants, inherited roles, cross-account trusts, impersonation, keys, and pipeline edit rights.
4. Revoke old entitlements; resolve SoD and conflicting permissions.
5. Inspect issued credentials/sessions per provider capabilities.
6. Read back actual permissions; mark VERIFIED or record an owned exception.

### 16.3. Leaver: block re-issuance and address old sessions

When an employee departs, disabling the IdP to block new sign-ins may be insufficient. Search for:

- Lingering direct role assignments or bindings.
- Cloud-local IAM users and standalone access keys.
- Guest accounts, external federations, or cross-account privileges.
- Permissions to impersonate service accounts or assume roles.
- Secrets/keys held by that person.
- Temporary sessions issued before the Leaver timestamp.
- Repositories, pipelines, or workloads with personal ownership needing handover.

**Never delete shared role definitions** simply because one person leaves. Revoke that person's specific permissions while keeping the role serving remaining eligible principals.

## 17. Joiner–Mover–Leaver for workloads

Workloads lack HRIS; authoritative sources include service catalogs, CMDBs, CI/CD registries, Kubernetes environments, or integration management systems.

### 17.1. Workload Joiner

Before creating roles for a new service:

- Have a **stable workload ID**, primary and backup owners.
- Define runtime, issuer, subject, and environment.
- Define minimal actions/resources.
- Inspect capabilities to edit trusts/policies, obtain credentials, or impersonate.
- Prefer managed identities/federation to minimize static secrets.
- Attach appropriate session-issuance and API action logging.
- Test negative cases before production.

### 17.2. Workload Mover

Workloads can switch repositories, owners, cloud projects, runtime identities, or promote from staging to production. Mover must:

1. Grant new-environment access per corresponding approval.
2. Replace trust based on the new issuer/subject.
3. Revoke grants in the old scope if no longer needed.
4. Time-box parallel runs and document an exception owner.
5. Verify no out-of-scope credentials or impersonation remain.

### 17.3. Workload Leaver

When a pipeline is archived or a service retires, delete/revoke **role assignments, IAM bindings, trusts, federated credentials, keys, and dedicated identities** where appropriate, and inspect issued sessions.

**Deleting a Pod, VM, or repository does not delete all cloud IAM permissions.** For example, user-assigned managed identities, Google Cloud service accounts, and IAM roles can outlive the original workload.

### 17.4. When a workload-owning employee leaves

If an engineer departs while the application remains running, transfer ownership and review personal permissions on Git/CI/Cloud. Workloads should use **dedicated identities**, independent of employee access keys. If personal credentials were previously used, migrate, rotate/revoke, and prove no access paths remain for the departed employee.

## 18. Access reviews from a privilege escalation perspective

Cloud permission reviews should answer not only "is this role needed?" but also **"which other permissions can this role lead to?"**.

### 18.1. Minimum review record

| Field | Content |
| --- | --- |
| Principal ID / type | Employee, contractor, service account, workload |
| Identity source | HRIS, IdP, cloud-local, issuer, or workload registry |
| Role, scope, grant source | Direct, group, inherited, trust, or resource policy |
| Sensitive permissions | Edit IAM, assign roles, mint keys, impersonate, edit workloads/CI |
| Indirect permission paths | Target role/identity/workload and conditions |
| Resource sensitivity | Production, sensitive data, secrets, logging/backup |
| Business owner / security reviewer | Who confirms business need and assesses risk |
| Decision / approval | KEEP, MODIFY, REVOKE, EXCEPTION with rationale |
| Remediation state | REQUESTED, APPLIED, VERIFIED, or FAILED |
| Session/credential handling | Revoked or remaining validity window |
| Evidence | Config diffs, IAM readbacks, permitted tests, and audit logs |

### 18.2. Risk-based reviews

- **Very high:** IAM policy mutation, role assignment administration, production trust edits, credential minting, impersonation of high-privilege principals.
- **High:** Production CI/CD edits, sensitive cross-account trusts, reading secrets holding credentials, modifying workloads carrying strong identities.
- **Medium:** Limited write access in test environments or non-sensitive internal data.
- **Lower:** Read-only roles narrowly scoped to low-sensitivity data.

These are illustrative tiers, not mandatory quantitative standards. A read-only permission can still be very sensitive if the resource holds protected data.

### 18.3. Never use last-used as sole evidence

A privileged role supporting disaster recovery may be rarely used yet still required by an approved runbook. Conversely, a role used daily may still be overly broad. Combine **purpose, owner, scope, escalation potential, and usage evidence**.

## 19. Detecting privilege escalation via logs

Good monitoring detects **permission changes** and **post-change permission usage**, rather than focusing solely on failed logins.

### 19.1. AWS signals

| Event group | Investigation questions |
| --- | --- |
| Role trust policy change | Which new principal/issuer can now assume the role? |
| Policy creation/edit/default version swap | Which extra actions/resources did the role or user receive? |
| Policy attachment or group membership change | Did a new principal gain elevated privileges? |
| IAM access key creation/rotation | Which identity owns the key, with what owner and approval? |
| STS role assumption | Do source principal, target role, and session context match expectations? |
| APIs creating/editing resources accepting execution roles | Who attached the role to the service, and what can that role do? |
| Logging/security guardrail edits | Are there signs of concealment or permission widening? |

**CloudTrail** logs many relevant API actions per logging config, yet absence of events does not prove absence of access. For **`iam:PassRole`**, monitor service APIs carrying role fields and IAM associations rather than searching for a standalone `PassRole` event.

### 19.2. Azure/Microsoft Entra signals

- Role assignments created, modified, or deleted in sensitive scopes.
- Changes to PIM eligibility/activation or privileged role administration.
- Creation/modification of application/service principal credentials or federated credentials.
- Managed identities attached to workloads or altered in configuration.
- High-RBAC workloads/deployments modified by unusual principals.
- Conditional Access policy or directory-admin permission changes.
- Anomalous changes across Azure Activity, resource logs, and Entra sign-in/audit logs.

Link **directory identities, service principals, and Azure resource scopes** to see full permission paths instead of reading one isolated log source.

### 19.3. Google Cloud signals

- IAM policy bindings altered on sensitive projects/folders/organizations or resources.
- Service account impersonation rights granted to new principals.
- Service account key creation or access token minting events via supported APIs.
- Expanded Workload Identity Federation providers/attribute mappings.
- Service accounts or workloads calling APIs outside approved activity patterns.
- Changes to organization constraints or related security policies.

Collect **Cloud Audit Logs**, IAM Credentials API events, and policy data per supported log/service types. Never assume all token-usage events log at equal granularity.

### 19.4. Correlation matters more than a single event

Example sequence worth investigating:

~~~text
T0: A principal that rarely administers IAM receives role-editing rights.
T1: Trust or permissions on a production role change.
T2: The production role is assumed or a workload holding it is modified.
T3: APIs touch sensitive resources outside deployment windows.

Actions:
  Cross-check change tickets, owners, approvals, JML events.
  Inspect source principal and target permissions.
  Determine whether behavior was authorized.
  Record evidence and respond per risk tier.
~~~

An administrative change may be completely legitimate. A detection is an **investigation signal**, not an automatic conclusion of compromise.

## 20. Defense in depth

**Defense in depth** layers independent controls so that if one layer errs, escalation paths remain hard to form or quick to detect.

### 20.1. Control matrix

| Layer | Required control | Risk reduced |
| --- | --- | --- |
| Identity source | Authoritative HRIS/registry, owners, and JML state | Orphan/departed identities keeping privileges |
| Authentication | Suitable SSO/MFA, trusted OIDC issuers | Principal spoofing |
| Role/policy | Least privilege, narrow scope, custom roles when needed | Overly broad actions/resources |
| Trust/federation | Strict issuer, audience, subject, and conditions | Unapproved workloads/partners receiving permissions |
| Privileged access | JIT/PAM/PIM, approvals, and time limits | Standing high privileges |
| SoD | Separate requests, approvals, and IAM execution | Self-escalation across task chains |
| IaC/policy-as-code | Diff reviews, linters, protected pipelines | Uncontrolled direct IAM edits |
| Runtime/CI | Pod isolation, metadata protection, runner hardening | Credential theft from privileged workloads |
| Guardrails | Provider-appropriate denies/boundaries/org constraints | Limits blast radius of bad grants |
| Detection/audit | Centralized logs, correlation, and alerts | Undetected privilege escalation |
| Reconciliation | Compare desired, assigned, effective, readbacks | Residual access after Mover/Leaver |

### 20.2. Choosing verifiable controls

A policy stating "only grant least privilege" must translate into testable checks:

1. Which roles are permitted in production?
2. Who can assign or modify them?
3. What are the exact scope/resource conditions?
4. Which principals hold impersonation or credential management rights?
5. Which changes require peer review?
6. How are direct grants outside the IdP detected?
7. On a REVOKE decision, which API is called and what evidence proves access is gone?

Without concrete answers, controls remain declarative and hard to audit.

## 21. Policy-as-code and defensive testing

IAM policies, trusts, and role assignments should be governed via **Infrastructure as Code (IaC)** or equivalent controlled workflows where suitable. Diffs let reviewers see which principals or scopes a change opens.

### 21.1. Change workflow

~~~mermaid
flowchart TD
    R["Permission grant/edit request"] --> Q["Define principal, role, action, resource, trust"]
    Q --> D["Policy/IaC diff"]
    D --> L["Lint + dangerous-permission analysis"]
    L --> T["Test Allow/Deny and indirect paths"]
    T --> A["Independent approval by risk"]
    A --> P["Controlled deployment"]
    P --> V["IAM readback + effective access"]
    V --> M["Monitor drift, changes, and sessions"]
    V -->|Error| F["Rollback/remediate per procedure"]
    F --> D
~~~

### 21.2. Required tests

| Test scenario | Expected result |
| --- | --- |
| Developer reads approved dev logs | Allow |
| Developer modifies production IAM trust | Deny |
| Staging workload accesses production secrets | Deny |
| Workload from unapproved OIDC subject/issuer | Receives no cloud credentials |
| Read-only user attempts assigning high role | Deny |
| Valid pipeline deploys matching staging service | Allow |
| Dev pipeline attempts using production identity | Deny |
| Mover with old permissions revoked | Old grant paths gone |
| Leaver with lingering cloud-local key | Detected and handled, never VERIFIED |
| Role/session surviving after revoke | Status accurately recorded and handled per supported TTL/revoke |

Never execute destructive tests or live escalation exploits in production. Use **policy simulation, staging, test principals, and read-only APIs** within authorized bounds; any configuration-altering test must pass review with a rollback plan.

### 21.3. Drift and out-of-band changes

A policy can be edited directly in the cloud console, causing IaC to diverge from real state. Compare **desired config** against **actual config**, alert on sensitive edits, identify actor/ticket, and reconcile back to approved state. Never auto-rollback blindly while an authorized incident response or emergency change is underway.

## 22. Responding to suspected privilege escalation incidents

When signals indicate a principal gained unexpected privileges, separate **immediate containment** from **full investigation**:

1. **Determine scope:** Source principal, target principal/role, account/subscription/project, data, and actions used.
2. **Preserve evidence:** IAM config snapshots, audit logs, CI runs, IdP events, STS/token metadata; never put raw secrets in tickets.
3. **Verify approvals:** Was there a change ticket, JIT activation, valid approver, or approved emergency event?
4. **Reduce risk:** Revoke unauthorized grants/trusts, block compromised source identities or workloads, and constrain permissions using provider tools.
5. **Handle credentials:** Disable/rotate static keys; address active sessions/temporary credentials per supported mechanics.
6. **Check other paths:** Direct roles, groups, resource policies, impersonation, service account keys, CI pipelines, cross-account trusts.
7. **Verify:** Read back cloud IAM and confirm permissions are no longer usable within permitted checks.
8. **Fix root causes:** Update role catalog, trusts, owners, SoD, CI controls, or JML bugs; add tests and alerts.

**Never assume every session died immediately** upon removing a role assignment. Cases where instant revocation is impossible must have an owner, token expiry, and explicit mitigations.

### 22.1. Incident decisions are not final lifecycle decisions

Responders may temporarily lock a critical workload to protect systems. Post-incident, owners and the IAM team must define the **long-term desired permission state**, restoring legitimate services with clean identities rather than reusing potentially compromised credentials.

## 23. End-to-end scenario: from read access to an indirect escalation path

Suppose a company operates **Learning Platform** across three clouds:

- AWS account for production backend.
- Azure subscription containing development environments and a deployment-managing pipeline.
- Google Cloud project for data reporting.

Employee **An**, identity ID **EMP-8402**, transfers from Platform Operations to Data Analytics. Concurrently, pipeline **learning-staging-deployer** switches repositories and a reporting workload retires.

### 23.1. Initial state

| Principal | Discovered permissions | Risk |
| --- | --- | --- |
| EMP-8402 | Read AWS production logs | Possibly temporarily valid during handover |
| EMP-8402 | Able to edit Azure pipeline config using a production deployment identity | Indirect permission path needing review |
| EMP-8402 | Read Google Cloud `analytics-dev` data | Likely needed for new duties |
| learning-staging-deployer | Trust for OIDC subjects of both old and new repos | Broader role-assumption surface than intended |
| learning-report-exporter | Can impersonate a data service account despite workload retirement | Non-human residual access |

Names and permissions in the table are **fictional data**. Never conclude compromise without checking actual permissions, approvals, and compensating controls.

### 23.2. Mover review

IGA receives Mover from HRIS. New desired access allows An to read `analytics-dev` data without retaining standing control over production pipelines. The Platform owner must assess pipeline edit permissions and approval protections.

Workflow decisions may choose:

- **KEEP** appropriate read access in `analytics-dev`.
- **REVOKE** production pipeline edit access if unneeded in the new role.
- **MODIFY** AWS log-reading access to a time-bound grant if handover remains valid and approved.
- **ESCALATE** if An is found to hold an unregistered IAM Administrator path.

After every decision, query target clouds again. Changing IdP groups does not prove direct IAM bindings or CI edit rights disappeared.

### 23.3. Fixing CI/CD trust

The pipeline migrated to a new repository. Platform updates subject/conditions while revoking the old repository's trust once migration finishes. Verification checks that tokens from unapproved sources are rejected for new sessions; existing sessions are handled per TTL and revocation capabilities.

### 23.4. Retiring the reporting workload

Workload `learning-report-exporter` stopped. Related impersonation rights and service account bindings should be removed if no valid owner or dependency remains. If the service account is shared by another workload, do not delete blindly; determine which principals legitimately need access and separate scopes if necessary.

### 23.5. Verification flow

~~~mermaid
flowchart TD
    E["HRIS Mover + workload lifecycle changes"] --> DES["Compute desired access"]
    DES --> INV["Collect direct/inherited grants + trusts + CI controls"]
    INV --> RISK["Analyze direct/indirect permission paths"]
    RISK --> REV["Business owner + IAM/Security review"]
    REV --> FIX["Remove old grants, narrow trusts, update owners"]
    FIX --> CHECK["Cloud readback + negative tests"]
    CHECK --> Q{"Any unapproved permissions remain?"}
    Q -->|Yes| EX["EXCEPTION / FAILED + owner"]
    EX --> FIX
    Q -->|No| VERIFIED["VERIFIED + audit evidence"]
~~~

### 23.6. Illustrative audit record

~~~json
{
  "eventId": "JML-MOVER-8402",
  "principalId": "EMP-8402",
  "eventType": "mover",
  "findingType": "potential-indirect-privilege-escalation",
  "source": "HRIS-and-IAM-review",
  "target": "azure-production-deployment",
  "riskPath": "repository-editor-to-privileged-workload",
  "decision": "REVOKE_OR_NARROW",
  "owner": "platform-security",
  "status": "verification_pending",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

This is a **fictional record**, not proof an incident occurred. **verification_pending** means unexpected paths are not yet confirmed eliminated. Read back, verify, and record the outcome accordingly.

## 24. Permission reconciliation and audit evidence

A complete workflow separates:

~~~text
REQUESTED   Permission grant/edit/revocation request created
APPROVED    Decision made per policy
APPLIED     API or target system reported change success
VERIFIED    Desired permission state verified at target
FAILED      Operation or verification failed
EXCEPTION   Risk remains with owner, deadline, and mitigations
~~~

**APPLIED is not VERIFIED.** Access may persist via groups, inherited roles, alternate trusts, resource policies, or already-issued sessions.

### 24.1. Reconciliation pseudocode

~~~text
event = getAuthorizedLifecycleEvent(principalId)
targets = discoverCloudTargetsAndTrustEdges(principalId)

for target in targets:
    desired = approvedEntitlements(principalId, target)
    actual = enumerateRolesBindingsTrustCredentialsAndCIPrivileges(principalId, target)
    paths = analyzePotentialPrivilegePaths(principalId, actual)

    findings = compareDesiredWithActualAndPaths(desired, actual, paths)
    decisions = obtainRiskApprovals(findings)
    applyIdempotentRemediation(decisions, target)

    verified = readBackAndAssessEffectiveAccess(target, principalId)
    if verified.matchesDesiredState:
        recordVerified(event, target, verified.evidence)
    else:
        recordExceptionWithOwnerAndDeadline(event, target, verified.diff)
~~~

This is **business pseudocode**, not a multi-cloud permission solver library. Path analysis must normalize principal, issuer, subject, role, scope, conditions, resource policies, inheritance, and provider evaluation semantics. Not every cloud offers APIs listing all live sessions; explicitly state evidence limitations.

### 24.2. Audit evidence to retain

| Evidence | Purpose |
| --- | --- |
| Source JML event + principal ID | Links HR/workload status |
| Before and after role/policy/trust | Proves permission scope changes |
| Business justification + approval | Distinguishes authorized from unauthorized actions |
| Resource scope + cloud target | Pinpoints exact impact |
| Actor and execution metadata | Shows which person or automation altered IAM |
| Cloud audit log references | Traces role assumptions, credential issuance, and API calls |
| Readback + effective state | Proves entitlements/grants changed |
| Token/session handling | Tracks revoked vs still-live credentials |
| Exception/risk owner | Assigns accountability when not fully resolved |

Never store raw tokens, secrets, or private keys in logs as evidence. Record correlation IDs, resource IDs, timestamps, and necessary metadata.

## 25. Operational metrics for privilege escalation risk management

| Metric | Meaning |
| --- | --- |
| **Principals able to modify IAM in production** | Size of group able to alter sensitive permissions |
| **Impersonation paths to privileged service accounts** | Exposure from indirect permissions |
| **Ownerless cross-account/cross-tenant role trusts** | Detects orphan trust relationships |
| **Percentage of privileged roles with JIT/expiry/review** | Control quality over high privileges |
| **CI/CD deployment roles with overly broad trust** | Risk of unintended workloads obtaining roles |
| **Long-lived service account keys or credentials** | Residual credential risk |
| **IAM policy drift events** | Changes outside approved sources |
| **P95 revocation time for privileged grants post-Leaver** | Speed resolving high-risk access |
| **Percentage of Mover/Leaver VERIFIED** | Verified by readback rather than API call alone |
| **Unresolved SoD conflicts** | Permission combinations permitting self-approval/deployment |
| **Percentage of escalation alerts investigated on time** | Detection and response effectiveness |
| **Recurring residual permissions** | Indicates provisioning or source-of-truth bugs |

Segment by **AWS/Azure/Google Cloud, production/non-production, workforce/workload, privilege risk, and owner**. A path able to administer production IAM outweighs a narrowly scoped sandbox read permission.

## 26. Self-check exercises

### Exercise 1. Deployer permissions

**Scenario:** An engineer can edit deployment configuration for an application running with a managed identity assigned Owner on a production subscription.

**Question:** Can we conclude the engineer only has Deploy rights and therefore poses no IAM administration risk?

**Answer:** No. Evaluate actual rights to alter/run the workload, the target identity's permissions, isolation/approval controls, and whether this combination creates an indirect impact path. Mitigations may include narrowing the managed identity's role, separating deployment identities, and protecting pipelines.

### Exercise 2. AWS `iam:PassRole`

**Scenario:** A monitoring report waits for an API event named `PassRole` in CloudTrail to detect roles attached to services.

**Answer:** Incorrect approach: `iam:PassRole` is a permission, not a standalone API operation. Monitor service APIs creating/updating resources referencing roles alongside permissions/trusts and role-usage logs.

### Exercise 3. Google Cloud Service Account User

**Scenario:** A reviewer claims every principal holding Service Account User can directly mint OAuth access tokens for that service account.

**Answer:** You cannot draw that conclusion directly. Distinguish permission to use/attach a service account in certain scenarios from token-minting rights (e.g., Token Creator), while also inspecting capabilities to deploy workloads running under that service account.

### Exercise 4. Contributor and Azure RBAC

**Scenario:** A principal holds Contributor on a resource group containing a workload running with a high-privilege user-assigned managed identity.

**Answer:** Contributor generally cannot assign Azure RBAC roles directly, yet you must still evaluate resource configuration permissions, workload identities, and abilities to alter code/runtime. Narrow identities, resource scopes, and deployment rights if needed.

### Exercise 5. Pipeline switches repositories

**Scenario:** CI/CD changed repositories; both old and new subjects remain trusted to assume the production role.

**Answer:** Once the transition window closes, the old trust is residual access. Verify dependencies, revoke old trust, inspect issued sessions, and test that tokens from the old repo cannot obtain new sessions.

### Exercise 6. Leaver with SSO disabled

**Scenario:** An employee leaves; IdP is disabled, yet a direct IAM role assignment and a key remain.

**Answer:** Leaver has not reached VERIFIED. Revoke the grant/key, check alternate paths, handle sessions as supported, and record target evidence.

### Exercise 7. Infrequently used break-glass

**Scenario:** A production emergency role has gone unused for 90 days. Should it be auto-deleted?

**Answer:** Not solely for non-use. Cross-check DR runbooks, owner, protection mechanisms, alerts, and periodic testing; retire only if approved need no longer exists.

## 27. Cloud privilege escalation control checklist

1. **Right identities:** Source and target principals have stable IDs, issuers, owners, and JML status.
2. **Direct access:** Review actions/resources/scopes/conditions, not role names alone.
3. **Indirect access:** Inspect IAM edits, trusts, role assignments, credentials, impersonation, deployments, and CI/CD.
4. **Trust:** Restrict issuer, audience, subject, external principals, and appropriate conditions.
5. **Service identities:** Managed identities/service accounts have minimal permissions and independent lifecycles.
6. **Credential rights:** Who creates/reads/rotates keys, tokens, or secrets of privileged principals?
7. **Separation of duties:** Requests, approvals, execution, and reviews are not controlled end-to-end by one principal on high-risk actions.
8. **JIT/PAM/PIM:** Sensitive production rights are time-bound, strongly authenticated, and audited where appropriate.
9. **CI/CD:** Repositories, branches, workflows, runners, environment approvals, and cloud roles are protected.
10. **Kubernetes:** Separate cluster RBAC from cloud IAM; restrict identity/Pod modification rights.
11. **Cross-boundary:** Accounts, tenants, partner trusts, and resource policies have owners and reviews.
12. **Guardrails:** Inspect denies/boundaries/org policies without using them to excuse omitting least privilege.
13. **Human JML:** Mover removes old access; Leaver revokes roles, keys, sessions, and direct grants.
14. **Workload JML:** Repository/owner/environment changes update trusts; retirement removes grants and credentials.
15. **Detection:** Log IAM edits, token issuance, role assumptions, deployments, and indirect privilege signals.
16. **Policy-as-code:** Diffs, negative test cases, approvals, and drift monitoring.
17. **Verification:** Read back target clouds and verify effective access after remediation.
18. **Audit/exceptions:** Retain complete evidence; sessions unrevocable immediately carry owners and deadlines.

## 28. Summary

**Cloud privilege escalation** is not merely assigning an Administrator role to a principal. Risk commonly emerges from **combinations of permissions**: modifying IAM policies or trusts, managing role assignments, using service accounts, minting credentials, altering workloads/CI/CD, or crossing cross-account/cross-tenant boundaries. AWS, Azure, and Google Cloud each have distinct mechanisms, yet all require evaluating **source identity – direct permissions – delegation paths – resource scope – execution conditions**.

In identity lifecycle management, **Joiner–Mover–Leaver** must revoke both old permissions **and indirect paths to obtain new privileges**. Combining IdP/SSO/SCIM or provisioning, RBAC/ABAC, least privilege, SoD, PAM/JIT, workload identities, policy-as-code, logging, and access reviews shrinks blast radius. Remediation is complete only when **actual permissions at target clouds are verified**, live credentials and sessions are addressed per provider capabilities, and any exceptions have owners and audit evidence.
