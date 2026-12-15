# Workload role

**Chapter:** Cloud IAM  
**Topic:** Workload role  
**Scope:** Designing, provisioning, using, monitoring, and revoking roles for applications, service accounts, virtual machines, containers, CI/CD pipelines, and non-human identities in cloud environments. Placed within the **Joiner–Mover–Leaver (JML)** identity lifecycle model, connecting IdP, SSO, SCIM, RBAC/ABAC, auditing, and reducing residual access.

## 1. What is a workload role?

A **workload** is a running program or automated task: an API server, batch job, container, serverless function, virtual machine, Kubernetes application, or deployment pipeline. Workloads must call APIs and access cloud resources without an interactive human user on every request.

A **workload role** is how permissions are organized and granted **for a workload's identity**. Specific names and mechanisms vary by platform:

- **AWS:** Workloads typically use an **IAM role** and obtain **temporary credentials** via the execution environment or Security Token Service (STS). A role carries a trust policy and permissions policies.
- **Microsoft Azure:** Workloads can use a **managed identity** or service principal, receiving **Azure RBAC role assignments** at a subscription, resource group, or resource.
- **Google Cloud:** Workloads use a **service account** or federated workload principal; permissions are granted via **IAM role bindings** on a project or resource. Some flows allow service account impersonation.
- **Kubernetes:** Workloads use a Kubernetes **ServiceAccount** for in-cluster identity; cloud access usually requires an additional link/federation to a cloud principal or role. Kubernetes RBAC and cloud IAM are **two separate authorization systems**.

Example: an order-processing API needs to read a database connection secret, publish events to a queue, and write to a designated bucket. The workload role should allow only these three task groups in the appropriate environment. It **does not need** permission to create IAM administrators, delete all objects, or read secrets of other applications.

In the **Identity Lifecycle** module, a workload role must be examined across the entire **Joiner – Mover – Leaver** flow:

1. **Joiner:** Workload is registered, deployment origin verified, owner attached, and minimal permissions granted.
2. **Mover:** Workload changes repository, environment, team, resources, runtime, or duties; old permissions and trusts are revoked.
3. **Leaver:** Workload is retired, service deleted, or integration expires; role bindings, credentials, and invalid access paths are disabled and verified.

**Learning objectives:** Distinguish workload identity, role, trust, and credential; choose authentication mechanisms with minimal reliance on static keys; author least-privilege requirements; operate roles across AWS/Azure/Google Cloud/Kubernetes; and build JML flows and audit evidence for non-human identities.

## 2. Objects to distinguish

| Object | Role | Example |
| --- | --- | --- |
| **Workload** | Running code or automated task | Payment API, cron job, CI pipeline |
| **Workload identity** | Identity recognizing the workload at runtime/issuer | Service account, managed identity, workload principal |
| **Principal** | Subject evaluated by IAM on a request | Role session, Azure managed identity, Google service account |
| **Role** | Entity or permission set used to authorize | AWS IAM role, Azure RBAC role, Google IAM role |
| **Trust / federation** | Rules deciding which identity source may receive or exchange for permissions | OIDC issuer + subject; IAM role trust policy |
| **Permission / policy** | Specific actions, resources, and conditions | Read one secret, write to one queue |
| **Credential** | Proof used to call an API or obtain a session | Short-lived token, STS credentials, certificate |
| **Role binding / assignment** | Links a principal to a role at a specific scope | Managed identity holding Storage Blob Data Reader |
| **Workload owner** | Unit accountable for the identity's purpose and lifecycle | Platform Team, service owner |
| **JML event** | Registration, modification, or termination event of a workload | Create service, switch repo, retire app |

**Do not equate role with identity:** A service account can be assigned multiple roles. A single role can be used by multiple services, though attaching a shared broad role to unrelated workloads makes scoping and traceability harder. In AWS, an IAM role often acts simultaneously as the session principal and holds trust/permission policies; in Azure/Google Cloud, a role is usually a permission set assigned to a principal via an assignment/binding.

**Do not equate authentication with authorization:** A valid token proves origin or identity per trust policy; actual request execution depends on the target cloud's role/policy.

### 2.1. Example access request

A pod of the reporting service needs to read an object in a reporting bucket:

~~~text
Workload: reporting-api
Runtime identity: pod's service account
Federation: workload proven by an approved issuer
Cloud principal: reporting-reader
Role: read objects in bucket reporting-dev
Credential: short-lived token/session
Request: storage.read(reporting-dev/object-123)
Decision: cloud IAM evaluates action + resource + principal + conditions
~~~

If the pod authenticates properly yet the role only permits reading a different bucket, the request must be denied. If the role allows reading every bucket, the policy is overly broad for its purpose even though pipeline authentication is completely valid.

## 3. Why do workload identities need their own lifecycle?

Human identities typically have HRIS as their event source. Workloads lack HR records; they are created and changed by deployments, repositories, workflows, CMDBs, service catalogs, and system owners.

Triggers worth tracking:

| Event | Authoritative data | IAM impact |
| --- | --- | --- |
| New service created | Service catalog, approved deployment request | Create principal, select role, establish trust |
| Scheduled job added | Service workflow/owner | Grant independent permissions if duties differ |
| Promotion from dev to production | Environment change process | Approve production role and separate trust |
| Owning team changed | Service ownership/CMDB | Transfer owner, review and adjust scope |
| Repository or CI branch changed | Repo registry, pipeline config | Update subject/conditions in trust |
| Cloud account/project migration | Migration plan | Grant permissions on new target, revoke old target |
| Third-party integration closed | Contract/integration registry | Revoke federated principal, roles, and credentials |
| Application retired | Decommission ticket | Revoke roles, bindings, keys, trusts, and verify |

When a developer leaves the company, **the application workload may still need to operate**. Human Leaver workflows must transfer ownership and inspect credentials that person created/managed; do not automatically delete application identities if the service remains valid.

### 3.1. Two related yet independent lifecycles

- **Workload lifecycle:** Requested → Registered → Active → Changed/Migrating → Retiring → Retired.
- **Role definition and assignment lifecycle:** Draft → Approved → Active → Reviewed → Replaced/Revoked; specific assignments carry owner, scope, effective date, and end date.

When one workload retires, a shared role definition need not be deleted automatically. However, **all entitlements granted specifically to that workload must be reviewed and revoked**. If no valid principals still use the role, it can enter role retirement per organizational policy.

## 4. Cloud access architecture using workload roles

~~~mermaid
flowchart TD
    SRC["Service catalog / IaC / CI-CD<br/>Workload ID, owner, lifecycle"] --> GOV["Identity Lifecycle / IGA<br/>Approvals, JML, desired access"]
    GOV --> PROV["Provision role, trust, binding<br/>Via API or IaC"]
    SRC --> RUN["Runtime / pipeline<br/>VM, Pod, Function, CI job"]
    RUN --> ISS["Trusted identity source<br/>Managed identity or OIDC issuer"]
    ISS --> EX["Federation / token exchange<br/>Verify token and trust"]
    EX --> CREDS["Cloud principal + temporary credential"]
    CREDS --> IAM["Cloud IAM<br/>Role, policy, scope, conditions"]
    PROV --> IAM
    IAM --> RES["Cloud resources<br/>Storage, Queue, DB, Secret"]
    GOV --> REC["Reconciliation / audit"]
    ISS --> REC
    EX --> REC
    IAM --> REC
~~~

This model illustrates **identity, trust, permissions, and lifecycle sources**; not every runtime needs a standalone token exchange service. Managed identities or instance roles may receive credentials directly from platform-managed endpoints/agents.

### 4.1. Typical steps

1. Workload is deployed with a defined runtime identity.
2. Runtime obtains identity proof from a trusted source or cloud-managed metadata service.
3. If using federation, the cloud validates issuer, signature, audience, subject, expiration, and trust conditions.
4. Platform issues a short-lived session/credential or recognizes the configured principal.
5. Workload calls cloud APIs; IAM evaluates permissions, resource scope, conditions, and applicable limits.
6. System logs token exchange/role assumption, API usage, and permission changes as supported.
7. Lifecycle process compares desired access against actual access, resolves drift, and revokes permissions when the workload changes.

**Security boundary:** Runtime proving "correct workload" does not equate to permissions over all resources. Trust determines **who can assume the role**, while permissions determine **what that role can do**.

### 4.2. Who is allowed to create workload roles?

Creating roles, assigning permissions, and modifying trusts are sensitive actions because they can lead to privilege escalation. Separate responsibilities:

- **Service owner:** Defines duties, required data access, and risk tier.
- **Cloud IAM/security owner:** Approves permissions, trusts, and critical exceptions.
- **Platform/automation:** Deploys roles/assignments per policy and logs audit records.
- **Workload runtime:** Receives only credentials and executes approved operations.
- **Reconciliation:** Reads back roles/permissions at target systems for verification.

A pipeline should not simultaneously grant itself IAM Administrator privileges and deploy with them without independent controls.

## 5. Workload identities and credentials: prefer short-lived

How credentials are obtained directly affects workload role risk.

| Model | How it works | Risks to monitor |
| --- | --- | --- |
| **Managed identity / instance role** | Cloud runtime supplies identity/temporary credentials to the workload | Overly broad role; SSRF/metadata endpoint abuse; shared runtime across workloads |
| **OIDC workload federation** | Workload presents a token signed by an issuer to exchange for cloud credentials | Trust missing issuer/audience/subject constraints; unprotected issuer |
| **Kubernetes projected service account token** | Runtime provides a token with configured audience and lifetime | Token read/stolen inside pod; overly broad role bindings |
| **Service account impersonation** | Source principal permitted to obtain tokens for target service account | Impersonation permissions opening privilege escalation paths |
| **Long-lived client secret / access key** | Application carries standalone secret/key to call APIs | Exposure, missing rotation, persistence after workload stops |
| **Machine certificates / mTLS where suitable** | Certificate authenticates workload or communication channel | Certificate issuance/revocation, private key protection, trust boundaries |

**Prefer platform-managed identities and short-lived credentials** whenever supported. This reduces embedding static secrets in repositories, container images, or CI/CD configurations. Nevertheless, short-lived tokens remain sensitive credentials: if stolen within their validity window, they can be abused unless adequately protected.

### 5.1. Mandatory fields in trust

For OIDC/JWT federation, design validation for:

- **Issuer (`iss`):** Trusted source, typically paired with configured signing keys and metadata.
- **Audience (`aud`):** Token issued for the exact consumer/token exchange endpoint.
- **Subject (`sub`):** Specific workload, repository, environment, or runtime identity.
- **Expiration (`exp`) and related timestamps:** Reject expired tokens or tokens outside valid windows.
- **Signature:** Trust only tokens validly signed for the issuer using accepted algorithms.
- **Additional claims:** Rely only on claims guaranteed by the issuer and verifiable by the cloud provider.

**Never validate a JWT by merely decoding its payload.** Payloads can be forged, whereas authenticity depends on signatures and trust relationships. Never assume every CI issuer enforces identical semantics for `repository`, `ref`, or `environment` claims.

### 5.2. Short-lived credentials do not fix overly broad trust

If a role allows every pipeline in an organization to obtain credentials, unapproved pipelines can continuously exchange tokens for new sessions. You must simultaneously **shorten credential lifetime**, **tighten conditions to obtain credentials**, and **narrow the credential's permissions**.

## 6. AWS: IAM roles for workloads

An **AWS IAM role** has two core parts:

1. **Trust policy:** Determines which principal/service/issuer may assume the role and under what conditions.
2. **Permissions policy:** Defines which API actions on which resources a role session may perform.

Workloads typically use **temporary credentials** supplied by runtime mechanisms or **AWS STS**. Additional constraints such as permissions boundaries, Service Control Policies (SCPs), session policies, or resource policies can affect effective permissions per AWS semantics.

### 6.1. Workloads on AWS EC2, Lambda, and managed services

- **EC2 instance profile:** Attaches a role to an EC2 instance; software on the instance obtains temporary credentials via the metadata service under configured protections.
- **Lambda execution role:** Function executes with permissions granted by the role. Separate roles for functions with differing requirements.
- **Other compute services:** Have service-specific task roles, service roles, or execution roles; distinguish **service control** permissions from **application runtime** permissions.

Do not embed IAM user access keys into images or source code instead of instance/task/execution roles where the platform provides suitable role mechanisms.

### 6.2. EKS and Pod permissions

On Amazon EKS, models such as **IAM Roles for Service Accounts (IRSA)** or **EKS Pod Identity** link Kubernetes workloads to IAM roles via supported mechanisms. The aim is avoiding all Pods sharing the node instance role's permissions.

When configuring:

1. Select a dedicated Kubernetes namespace and ServiceAccount for the workload needing permissions.
2. Configure trust so only the approved runtime identity can receive the role.
3. Attach a sufficiently narrow permissions policy for needed APIs and resources.
4. Restrict permissions to modify Pods, ServiceAccounts, and configurations capable of altering principals.
5. Verify no unintended access paths exist via node roles, metadata endpoints, or another identity.

**Risk:** If a Pod can read node credentials or spoof a stronger ServiceAccount, service-level role isolation breaks down. Kubernetes RBAC, admission policies, and runtime configuration must work alongside IAM.

### 6.3. Workloads outside AWS via OIDC

CI/CD or external systems can use OIDC tokens to assume IAM roles via **AssumeRoleWithWebIdentity**, provided suitable issuer and trust are configured.

~~~yaml
# Business requirement PSEUDOCODE, NOT AWS IAM trust policy JSON
role: reporting-staging-deployer
source:
  issuer: ci-issuer-approved
  audience: cloud-token-exchange
  subject:
    repository: org/reporting-api
    environment: staging
destination:
  account: reporting-staging
permissions:
  - deploy: reporting-staging
  - read-artifact: reporting-release-artifacts
constraints:
  productionAccess: forbidden
  credentialDuration: short
owner: platform-reporting
~~~

In real AWS deployments, trust must use **supported condition keys, ARNs, and claim mappings** per issuer, while permissions must use valid action and resource names. This structure is solely for design discussion and review.

### 6.4. Cross-account roles

A workload in account A may need to access resources in account B. Verify:

- Are the source principal and owner in A valid?
- Does the target role's trust in B accept only approved source principals?
- Does the source side hold assume-role permission where required?
- Do target role permissions in B permit only specific resources?
- Is there a **confused deputy** risk when a third party acts on behalf of multiple customers? Where appropriate, enforce context-distinguishing conditions such as an external ID per AWS models.
- When the collaboration ends, how are trusts, assignments, and issued sessions handled?

A role with exact trust yet overly broad permissions remains dangerous. Conversely, a read-only permission with trust open to any external principal still fails identity control requirements.

## 7. Azure: Managed identity, service principal, and RBAC

Azure grants resource permissions via **Azure RBAC role assignments** with three elements:

~~~text
roleAssignment = (securityPrincipal, roleDefinition, scope)
~~~

A workload principal can be a **managed identity** or a properly configured service principal/application. The **role definition** specifies actions/data actions; the **scope** can be a management group, subscription, resource group, or resource.

### 7.1. System-assigned and user-assigned managed identities

| Type | Characteristics | When suitable |
| --- | --- | --- |
| **System-assigned managed identity** | Tied to the lifecycle of one supported Azure resource; when deleted, the attached identity is typically deleted per service mechanics | A single app/resource needing an isolated identity with simple ownership |
| **User-assigned managed identity** | A standalone Azure resource that can be assigned to multiple supported resources | Workloads with legitimate shared-identity needs or independent lifecycle management |

**Warning:** Sharing a user-assigned identity means all workloads using that identity receive the same permissions. Never attach one high-privilege managed identity to all applications merely for deployment convenience.

### 7.2. Least-privilege grant example

An API needs to read objects from one storage account. The architecture can:

1. Attach a dedicated managed identity to the API.
2. Assign an appropriate **Azure RBAC data role** at the target storage/blob scope.
3. Do not grant Owner or Contributor across the entire subscription if the API only reads data.
4. Verify required read operations succeed and unintended write/delete actions are denied.
5. Record the identity owner, change ticket, and review cadence.

**Distinguish management plane and data plane:** Having resource administration permissions does not imply the right data access permissions, and reading data does not imply permission to modify IAM.

### 7.3. AKS Workload Identity and federation

In supported scenarios, **Microsoft Entra Workload ID on AKS** uses a Kubernetes ServiceAccount and projected OIDC token to federate to a configured identity/application. A **federated identity credential** constrains trust using issuer, subject, and audience.

Flow:

~~~mermaid
sequenceDiagram
    participant P as Pod / Kubernetes ServiceAccount
    participant K as AKS OIDC Issuer
    participant E as Microsoft Entra ID
    participant M as Azure Managed Identity / App
    participant R as Azure Resource API
    P->>K: Obtain projected service account token
    K-->>P: Signed OIDC token
    P->>E: Exchange token per federated credential
    E->>E: Verify issuer + subject + audience
    E-->>P: Token for target identity
    P->>R: Call API with appropriate token
    R->>R: Evaluate RBAC / data-plane permissions
    R-->>P: Allow or Deny
~~~

This diagram is conceptual; exact SDK libraries, identity types, and token exchange mechanics depend on service configuration. Never treat having a federated credential as automatically holding RBAC roles across resources.

### 7.4. Mover/Leaver on Azure

When a workload switches namespaces, repositories, tenants, or environments, **old subject/issuer mappings** must be reviewed for revocation. When a workload stops, review:

- Is the managed identity or service principal still valid?
- Are direct and inherited RBAC assignments still needed?
- Which federated identity credentials still allow obtaining tokens?
- Do previously created application secrets/certificates still exist?
- Does the resource have a new owner or dependencies needing handover?

Deleting a Pod does not necessarily delete a user-assigned managed identity and its RBAC assignments, as they have independent lifecycles.

## 8. Google Cloud: service accounts and workload identity

Google Cloud IAM assigns **roles** to **principals** via allow policy bindings on resources. Workloads typically use **service accounts** or **federated principals**, obtaining credentials differently depending on execution environment.

### 8.1. Service accounts and role bindings

A service account represents an application or workload. It can be assigned roles to read a bucket, publish to a Pub/Sub topic, or access other services at the appropriate scope.

~~~yaml
# Illustrative binding model, not a substitute for actual deploy commands
resource: projects/reporting-dev
bindings:
  - role: roles/storage.objectViewer
    members:
      - serviceAccount:reporting-runtime@example-project.iam.gserviceaccount.com
~~~

The example merely shows structure for explanation. Exact roles, permitted resources, and binding scopes must be verified per service; never assume assigning Object Viewer at the project level is minimal when only one bucket is needed.

### 8.2. Workload Identity Federation outside Google Cloud

**Workload Identity Federation** can trust tokens from external sources via a **workload identity pool/provider**, attribute mappings, and conditions. Depending on the model, the workload can:

- Receive IAM access directly as a federated principal on supported resources; or
- Be authorized to **impersonate a service account**, thereby using that service account's permissions.

**Constraining both source principals and target service account permissions** is critical. If a federated workload can impersonate a service account holding broad roles, assigning a narrow direct binding to the source workload alone is insufficient.

### 8.3. Workload Identity Federation for GKE

GKE provides **Workload Identity Federation for GKE**, allowing Kubernetes workloads to use principals linked with Google Cloud IAM and reducing the need to place service account keys into Pods. Configuration may grant permissions directly to the Kubernetes principal or link to an IAM service account per supported mechanisms.

When designing, determine:

1. Permitted cluster, namespace, and Kubernetes ServiceAccount.
2. Target Google Cloud principal or service account.
3. Roles/bindings on the exact project or resource.
4. Permissions to modify Kubernetes ServiceAccounts/Pods in the cluster.
5. Potential for other workloads to spoof or unintentionally share the identity.

**Kubernetes ServiceAccount** and **Google Cloud IAM service account** are two distinct objects despite sharing "service account" in their names. The link between them is a governed relationship requiring inspection and revocation upon change.

### 8.4. Avoid creating service account keys unless required

File-based service account keys are long-lived credentials easily copied onto laptops, images, or repositories. Prefer runtime/federation-issued credentials. If legacy systems force key usage:

- Store in a secret manager instead of committing to Git.
- Limit lifetime, assign an owner, rotate, and enforce expiration dates per policy.
- Monitor usage and detect orphan keys.
- Maintain a plan to migrate off static keys once supported.

## 9. Kubernetes: ServiceAccount, RBAC, and cloud roles

Kubernetes has its own IAM mechanism. A **ServiceAccount** is an identity for processes running inside a Pod; Kubernetes RBAC **Role/ClusterRole** and **RoleBinding/ClusterRoleBinding** govern calling the **Kubernetes API**, without automatically granting access to AWS S3, Azure Storage, or Google Cloud Storage.

### 9.1. Two independent authorization planes

| Question | Kubernetes RBAC | Cloud IAM |
| --- | --- | --- |
| Can the Pod read a ConfigMap in the namespace? | Relevant | Not directly |
| Can the Pod create a Deployment in the cluster? | Relevant | Not directly |
| Can the Pod read an AWS S3 bucket? | Not directly | Relevant |
| Can the Pod read an Azure Key Vault secret? | Not directly | Relevant |
| Can the Pod write to a Google Cloud Storage bucket? | Not directly | Relevant |

A ServiceAccount with narrow Kubernetes API permissions can still possess a broad cloud IAM role if federation is misconfigured. Conversely, the smallest cloud role does not prevent a Pod from altering the Kubernetes API if cluster RBAC is overly broad.

### 9.2. Minimal ServiceAccount example

~~~yaml
# Illustrative Kubernetes resource; cloud role federation requires separate config
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reporting-api
  namespace: reporting-dev
automountServiceAccountToken: false
~~~

In this example, automatic ServiceAccount token mounting is disabled. If the workload needs a token for workload federation, you must **configure a projected token with an appropriate audience and lifetime** or use platform/SDK-specific mechanisms. Never copy this configuration verbatim and expect every federation flow to work automatically.

Commonly needed Kubernetes controls:

- Use dedicated ServiceAccounts for workloads with distinct duties.
- Restrict who can modify ServiceAccounts, Pods, admission webhooks, and deployments.
- Never attach sensitive cloud roles to a namespace's `default` ServiceAccount.
- Reduce the ability to read other Pods' credentials or node metadata.
- Minimize unnecessary service account tokens and never store tokens in logs/images.
- Review bindings when namespaces, clusters, or workloads change owners.

### 9.3. Do not confuse Pod identity with isolation

Assigning a dedicated role to a Pod is one IAM control layer; **it does not guarantee complete isolation** if the node, container, network, or CI control plane is compromised. Preventing privilege escalation also requires container security configurations, cluster permissions, network policies, runtime hardening, and proper secret management.

## 10. CI/CD workload roles and OIDC federation

CI/CD pipelines are high-risk workloads: they can deploy applications, read artifacts, alter configurations, and sometimes assume production roles. Using **OIDC federation** replaces long-lived access keys with short-lived credentials, yet trust must constrain the exact job.

### 10.1. Both layers must be secure

**Identity/trust layer:** Issuer, audience, repository, branch/tag, workflow/environment, or other issuer-guaranteed attributes must match.

**Authorization layer:** The role may deploy only the right service, environment, resources, and actions; never implicitly grant IAM administration or access across all accounts.

Example permission matrix:

| Workload | Trusted source | Role | Scope | Forbidden permissions |
| --- | --- | --- | --- | --- |
| Build job | CI of approved repo | ArtifactPublisher | Dev registry | Production administration |
| Staging deploy | Approved staging workflow | StagingDeployer | Staging account | Reading production secrets |
| Production deploy | Environment with approval | ProdServiceDeployer | One production service | Granting IAM Administrator |
| Security scan | Scanner with owner | ReadOnlyScanner | Approved repos/artifacts | Deleting or modifying resources |

### 10.2. Example trust and conditions to test

~~~yaml
# OIDC constraint pseudocode; not a specific provider policy
trust:
  issuer: https://ci.example.org
  audience: cloud-sts
  subject:
    repository: org/learning-api
    environment: staging
role:
  name: learning-staging-deployer
  scope: staging-service
  allowedActions:
    - deploy-approved-release
    - read-artifact
session:
  shortLived: true
owner: learning-platform
~~~

Required test cases:

1. Token from the right repo, right environment, unexpired → allowed to obtain role.
2. Token from another repo, even in the same organization → must be denied.
3. Token intended for a different audience → must be denied.
4. Expired token, invalid signature, or unknown issuer → must be denied.
5. Valid workload uses the role to read an out-of-scope production secret → must be denied.
6. After trust deletion, new tokens from old jobs cannot exchange for new sessions.
7. Sessions issued before revocation are handled per actual lifetime/revocation mechanics.

You do not need forged tokens in production to test; use controlled environments, simulators, and approved scenarios.

### 10.3. Prevent privilege escalation via pipelines

If users can edit production workflows, they can run code in an environment holding deployment roles. Hence, enforce **branch protection, code reviews, environment approvals, and separation of approvers and deployers** according to risk level.

Permissions on the Git repository and CI configuration are part of the **workload role usage path**, even though cloud IAM does not directly govern repository write access.

## 11. Designing roles for least privilege and RBAC/ABAC

A good role starts from **tasks**, then defines actions/resources/conditions. Never copy an Administrator role as a default template for workloads.

### 11.1. Task and permission matrix

| Workload | Needs to do | Target role | Avoid granting |
| --- | --- | --- | --- |
| Reporting API | Read one reporting bucket | Object reader on exact bucket/scope | Project-wide Storage Admin |
| Payment worker | Send messages to one queue | Queue producer for target queue | Account-wide Queue Admin |
| Notification service | Read one secret and send email via API | Secret reader + exact service API action | Permission to read all secrets |
| Backup job | Write backups to designated target | Backup writer with data-protection policies | Permission to disable logging or modify IAM |
| CI staging deployer | Deploy approved build | Staging-scoped service deployer | Production Owner/Admin |
| Security inventory job | Read IAM metadata | Read-only role for inventory | Permission to assign/edit roles |

Beyond permissions, inspect **scope and duration**. An organization-wide read role can be riskier than a narrow write role on a single test resource.

### 11.2. RBAC and ABAC

**RBAC** grants permissions via roles: e.g., a `QueueProducer` role for a worker. **ABAC** uses principal, resource, and context attributes where supported by the platform: e.g., resources tagged `team=analytics` accessed by workloads also belonging to `team=analytics`.

~~~yaml
# ABAC pseudocode, not for direct use with a cloud provider
principal:
  workloadId: reporting-api
  team: analytics
  environment: dev
resource:
  team: analytics
  environment: dev
request:
  action: reports.read
decision:
  allowWhen:
    - principal.team == resource.team
    - principal.environment == resource.environment
    - request.action == reports.read
~~~

ABAC depends on **trusted attribute sources**. If a workload can self-modify resource labels or trusted claims to elevate permissions, ABAC conditions can be bypassed. Security-deciding attributes must be governed by an authoritative party.

### 11.3. Especially dangerous permissions

When reviewing workload roles, do not inspect permission counts alone. These actions can enable privilege escalation:

- Creating/editing roles or policies, or self-assigning higher roles.
- Modifying trust to let other principals assume a role.
- Impersonating a service account with administrative rights.
- Reading or exporting secrets containing credentials of strong principals.
- Editing pipelines/IaC executed by a production principal.
- Disabling logging/monitoring or altering security configurations.
- Creating long-lived keys for other service accounts or users.

A workload role with "only 5 permissions" can still be critically dangerous if 1 of those permissions allows minting credentials for a privileged account.

## 12. Joiner–Mover–Leaver for workload roles

Identity lifecycles apply beyond employees. For workloads, the **authoritative source** can be a service catalog or registry synced from infrastructure/CI/CD. Permissions must reflect actual workload status.

| Phase | Inputs | IAM actions | Completion evidence |
| --- | --- | --- | --- |
| **Joiner** | Workload ID, owner, purpose, runtime, environment, approved request | Create identity, trust, minimal role/binding, select credential | Workload executes required tasks; out-of-scope permission tests denied |
| **Mover** | Change of owner, runtime, repository, namespace, environment, resources | Recompute desired access, update trusts and bindings, revoke old permissions | No unapproved access paths from old role/environment remain |
| **Leaver** | Retire service, delete pipeline, end integration contract | Revoke trusts/role bindings, disable identity/keys, handle sessions and owner dependencies | Target rejects unexpected access; audit recorded |

### 12.1. Joiner: workload onboarding

A new service should have a complete record before receiving permissions:

1. **Stable Workload ID** and product/service name.
2. **Primary and backup owners** accountable for security and operations.
3. **Runtime** (EC2, Lambda, AKS/GKE/EKS, Azure Function, CI pipeline, external service).
4. **Issuer/identity source** and how the exact workload is proven.
5. **Justified action/resource list**; dev/staging/prod environments.
6. **Trust/role mapping**, scope, start date, and review/expiration date.
7. **Logging and verification** of least privilege.

Example service catalog entry:

~~~yaml
# Lifecycle governance metadata example, not a cloud API
workloadId: learning-api-staging
application: learning-platform
ownerTeam: platform
backupOwnerTeam: sre
runtime: kubernetes
environment: staging
sourceRepository: org/learning-api
identity:
  provider: workload-federation
  subject: namespace:learning-staging/serviceaccount:learning-api
access:
  - action: secrets.read
    resource: learning-staging/database-password
  - action: queue.send
    resource: learning-staging/events
reviewCadence: quarterly
state: active
~~~

Every permission-deciding field must be verified against the live system. Metadata has no enforcement power on its own: provisioning must translate it into cloud IAM configuration and verify that configuration.

### 12.2. Mover: workload changes

Events that trigger Mover: changing owning team, cluster, namespace, repository, environment, account, or authentication method.

Example promoting a service from staging to production:

- Current staging permissions apply only to staging.
- Production roles must be approved under their own risk tier.
- Trust must bind the production runtime identity, not share an overly broad issuer/subject with staging.
- After migration, revoke unneeded staging permissions and inspect old keys and issued sessions.
- If running concurrently in both environments during transition, exceptions require an owner, expiration, and revocation plan.

**Common mistake:** Adding grants in the new account without deleting grants in the old account. This increases exploitable surface if the workload is ever compromised.

### 12.3. Leaver: retiring a workload

The retirement workflow should:

1. Confirm the service/pipeline is stopped with no remaining dependencies or unmigrated data.
2. Close new token issuance paths: delete invalid trusts or federated credentials.
3. Remove related role assignments/IAM bindings, impersonation permissions, and resource policies.
4. Disable/delete the workload's identity where appropriate; revoke and rotate related static secrets/keys.
5. Inspect issued sessions and temporary credentials per provider mechanics.
6. Read back target cloud state; log exceptions for any unexpired sessions.
7. Preserve logs and evidence per policy before deleting the environment housing logs.

When retiring a workload, **do not delete shared role definitions** if other services legitimately use the same permissions. Revoke the **specific assignments/trusts/credentials** of the retired workload.

### 12.4. How does a human Leaver affect workloads?

If an engineer listed as a pipeline owner leaves the company, HR JML must trigger an **owner transfer** and review related assets. A legitimate pipeline continues operating under its new owner; API keys or tokens held by the departing engineer must be evaluated for rotation/revocation. Avoid leaving workloads unowned or dependent on personal accounts of departed personnel.

## 13. Inventory and owners for non-human identities

The hardest challenge in workload IAM is often **not knowing every existing identity and who is accountable**. Non-human identities created in consoles, pipelines, test environments, or by third-party apps are easily forgotten.

### 13.1. Recommended inventory fields

| Field | Meaning |
| --- | --- |
| Workload ID and identity/principal ID | Stable link key between registry and cloud target |
| Runtime type | EC2, Pod, function, CI job, external workload |
| Owner and backup owner | Person/team accountable for JML and reviews |
| Repository, artifact, deployment | Source operational evidence |
| Issuer, subject, trust reference | Identifies who can receive credentials |
| Role/binding and scope | Actual permission set bound to the workload |
| Credential type and expiration | Distinguishes static keys from time-bound sessions |
| Environment, sensitive data | Evaluates risk and priority |
| Created date, last used, last review | Detects unneeded permissions |
| Decommission ticket and status | Proves lifecycle termination |

Do not use a single individual's email as the **sole owner**. Use a stable accountable group alongside a real point of contact and an owner-change process.

### 13.2. Detecting orphan workload identities

An identity holding IAM permissions with no registry entry, repository, or service owner is an **orphan identity** signal. Remediation steps:

1. Gather roles, trusts, keys, usage logs, and dependent resources.
2. Trace creation origin/owner through deployment history and IAM changes.
3. If a valid workload remains, onboard it into the registry and tighten permissions to actual need.
4. If no longer needed, perform a controlled, verified retirement.
5. If credential compromise is suspected, trigger incident response per risk level.

Last-used timestamp is a signal, **not sole proof**: cron jobs may run quarterly, and disaster-recovery systems may run rarely while still requiring governance.

## 14. Protecting credentials, tokens, and sessions

### 14.1. Artifact types requiring governance

- **Role session / STS temporary credentials:** Time-bound, used to call APIs under a role.
- **OIDC token:** Proves source/identity for sign-in or token exchange per permitted purpose.
- **Service account access token:** Authorizes API evaluation under a service account identity.
- **Static access key / client secret / certificate private key:** Can persist long-term; requires secure storage and rotation.
- **Refresh token (if used by the mechanism):** Can obtain new access tokens; risk profile differs from short-lived access tokens.

**Never write raw bearer tokens, access keys, private keys, or assertions into logs** merely for audit purposes. Record credential IDs, principal/session correlation IDs, issuer, timestamps, resources, and outcomes.

### 14.2. Revoking permissions and handling sessions

During Leaver, deleting role assignments or blocking an issuer stops **new grants**. Yet **already-issued sessions** can continue functioning until expiration or revocation via supported tooling.

~~~mermaid
sequenceDiagram
    participant J as Workload Lifecycle
    participant I as Issuer / Runtime
    participant C as Cloud IAM / STS
    participant R as Resource API
    J->>I: Retire workload / block new token issuance
    J->>C: Remove trusts, role bindings, grants
    C-->>J: Changes applied
    J->>C: Check active sessions/credentials
    alt Revocable per platform
        J->>C: Revoke or restrict sessions
    else Not immediately revocable
        J->>J: Record expiration + mitigate risk + monitor
    end
    J->>R: Verify effective permissions via permitted tests
    R-->>J: Verification result
    J->>J: VERIFIED or EXCEPTION
~~~

**A successful revoke request does not mean actual permissions are gone.** When sessions cannot be terminated immediately, document validity limits, exception owner, and risk-tier mitigations.

### 14.3. Credential rotation and trust changes

Rotation must keep services running while preventing old keys from living indefinitely:

1. Issue new credentials per policy.
2. Update consumers in a controlled manner.
3. Verify services operate with the new credentials.
4. Disable old credentials after the approved transition window.
5. Confirm old keys are no longer used and log audit records.

For federation, maintain an **issuer key/certificate rollover** procedure to swap signing keys safely, avoiding outages or accidentally trusting invalid sources.

## 15. Common attacks and misconfigurations

| Risk | Manifestation | Mitigation |
| --- | --- | --- |
| **Overly broad role** | Service reads all secrets, edits IAM, or uses Admin | Minimal actions/resources/scope, role reviews |
| **Unrestricted subject trust** | Any pipeline from the same issuer can assume the role | Precisely constrain subject, audience, claims, and issuer |
| **Credentials in Git/images** | Access keys copied and lingering long-term | Federation/managed identity; secret scanning and rotation |
| **Sharing identities across apps** | Hard to revoke individually or distinguish in audits | Per-workload identity/role, minimize sharing |
| **Privileged default ServiceAccount** | Any Pod gains unintended permissions | Dedicated KSA, tighten RBAC and IAM bindings |
| **Broad service account impersonation** | Workload obtains permissions of a stronger principal | Restrict impersonation and review target permissions |
| **Metadata endpoint abuse** | Workload steals node/instance credentials unexpectedly | Harden runtime/network/IMDS and isolation |
| **Unauthorized CI workflow edits** | Editor hijacks deployment role via pipeline | Branch protection, approvals, and code reviews |
| **Vague cross-account trust** | Third party accesses via unintended paths | Specific principal, anti-confused-deputy conditions where needed |
| **Unrestricted token audience** | Tokens meant for another system are accepted | Validate `aud` and claims for exact purpose |
| **Orphan workloads** | Roles/keys linger after service retirement | Inventory, owners, deprovisioning, and readback |
| **Skipping IAM readback after Mover** | Permissions in old environment persist | Reconcile desired/actual/effective access |
| **Conflating Kubernetes and cloud permissions** | Cluster RBAC treated as sufficient to protect buckets/secrets | Inspect both IAM layers |
| **Believing keyless means completely immune** | Stolen temporary tokens still work within TTL | Narrow trust, short TTL, hardened runtime |

### 15.1. Preventing confused deputy

A third-party system authorized to assume roles on behalf of multiple customers could be tricked into accessing another customer's resources if trust fails to distinguish request context.

Where supported, enforce **principal and customer/request context** constraints—such as an **external ID** in AWS third-party cross-account relationships. This is an additional control for that trust type, not a substitute for narrowing the role's permissions.

## 16. Reconciling desired access and effective access

A complete JML system must know:

- **Desired access:** Approved permissions for the workload given its current duties and state.
- **Assigned access:** Existing roles, policies, trusts, bindings, impersonation paths, and credentials.
- **Effective access:** Actions actually executable after cloud IAM evaluates policies, conditions, and boundaries.

Pseudocode example:

~~~text
event = getAuthorizedWorkloadLifecycleEvent(workloadId)
targets = discoverCloudAccountsProjectsAndTrust(workloadId)

for target in targets:
    desired = calculateApprovedEntitlements(workloadId, target)
    actual = enumerateRoleTrustBindingsKeysAndSessions(workloadId, target)
    stale = compareNormalizedAccess(actual, desired)

    for grant in stale:
        revokeWithAudit(grant)

    verification = evaluateEffectiveAccessWithSupportedMethods(workloadId, target)
    if verification.matchesApprovedState:
        markVerified(workloadId, target, event)
    else:
        raiseExceptionWithOwner(workloadId, target, verification)
~~~

This pseudocode illustrates business logic. Normalize across **principal, issuer, subject, role, resource scope, conditions, duration, and inherited permissions**. An IAM role in another account may share a name while holding different actual permissions. Checking effective permissions requires simulators and/or provider-permitted testing.

### 16.1. Easily missed grant paths

1. Roles directly assigned to the workload principal.
2. Permissions obtained via service account impersonation.
3. Cross-account role trusts or resource-based policies.
4. Misconfigured Kubernetes ServiceAccount bindings to cloud roles.
5. Old credentials/keys no longer used in new source yet still active.
6. Azure user-assigned managed identities surviving after original resource deletion.
7. CI provider trusts spanning the entire organization instead of specific workflows.
8. Cloud sessions issued prior to trust deletion.
9. Permissions inherited from parent projects, folders, management groups, or accounts.
10. Workloads holding fallback local accounts or secrets in third-party systems.

### 16.2. Request and outcome statuses

~~~text
REQUESTED   Permission grant/change/revocation requested
APPROVED    Approved per policy
APPLIED     API/config change reported success
VERIFIED    Actual permissions at target match desired state
FAILED      Execution or verification errored
EXCEPTION   Exception accepted by owner with remediation deadline
~~~

An event in **APPLIED** state is insufficient to declare residual access eliminated. Another binding elsewhere or an old session may persist. Store **VERIFIED** evidence, or an **EXCEPTION** with accountable remediation.

## 17. Policy-as-code, reviews, and workload role testing

Defining roles/trusts via **Infrastructure as Code (IaC)** or policy-as-code reduces drift from manual console edits.

### 17.1. Change workflow

~~~mermaid
flowchart TD
    A["Workload owner proposes permissions"] --> B["Specify principal, trust, action, resource"]
    B --> C["Create IaC / policy-as-code change"]
    C --> D["Lint, validate, privilege analysis"]
    D --> E["Test allow/deny and blast radius"]
    E --> F["Review and approve"]
    F --> G["Deploy via controlled pipeline"]
    G --> H["Target readback + verify effective access"]
    H --> I["Monitor logs / drift / access reviews"]
    H -->|Mismatch| X["Log error, controlled rollback/remediation"]
    X --> C
~~~

Policy reviews must inspect **two change categories**:

- **Trust changes:** Who will be allowed to receive sessions/credentials?
- **Permissions changes:** Once a session is obtained, what additional actions can the principal execute?

A change merely adding one repository to trust can authorize many eligible workloads without touching the permissions policy. Changing a role from a specific bucket to a wildcard expands access for existing workloads without touching trust.

### 17.2. Meaningful test suite

| Scenario | Expected result |
| --- | --- |
| Workload with right issuer/subject/audience assumes role | Allowed if unexpired |
| Workload from another issuer | Denied |
| Workload with wrong subject | Denied |
| Workload with expired token or invalid signature | Denied |
| Right principal reads approved resource | Allowed |
| Right principal edits IAM out of scope | Denied |
| Right principal accesses out-of-scope production | Denied |
| Workload after Mover uses old trust | Can no longer obtain new sessions |
| Retired workload attempts exchanging new token | Denied |
| Role revoked while old session remains live | Detected and handled per provider TTL/revoke mechanics |

Tests should verify **permission outcomes**, not just check whether a file contains an Allow or Deny string. Where production cannot be tested directly, use simulations, staging environments, and proper change controls.

## 18. Practical scenario: from development to production and retirement

An enterprise manages the **Learning Report API** service via Kubernetes and cloud IAM. The Platform team owns the app; CI/CD deploys to staging and production. The service needs to read report objects and write logs.

### 18.1. Joiner

Platform registers workload **learning-report-api** with owner, namespace, repository, and staging environment. The deployment pipeline gets its own role; the runtime API gets a separate workload identity.

| Principal | Purpose | Granted permissions |
| --- | --- | --- |
| learning-report-api-runtime | Running application | Read staging report bucket, write telemetry |
| learning-report-api-deployer | CI/CD | Deploy staging service, read approved artifacts |
| platform-engineer | Human operator | View logs per personal permissions; request separate elevation when needed |

Separating **deployment identity** from **runtime identity** is vital: the API needs no deploy permissions, and the pipeline needs no user-data read permissions merely to deploy code.

### 18.2. Mover

The application promotes to production. The organization creates an appropriate target role and approves necessary production data reads; production CI trust binds the protected workflow and environment. Once production deployment succeeds, unneeded staging grants are revoked per plan.

Suppose an old trust still permits an experimental repository to assume the staging role. Even though that role lacks production access, that trust is residual access requiring remediation and verification.

### 18.3. An engineer leaves

The engineer who wrote the pipeline leaves the company. HRIS emits Leaver for that individual; IdP disables the user, removes personal Git/CI/Cloud rights, and reviews tokens they managed. **The workload keeps running** under its own identity; ownership transfers to a valid group. If a personal access key had ever been used in the pipeline, rotate or eliminate it immediately based on risk.

### 18.4. Workload Leaver

A new product replaces Learning Report API. The decommission workflow revokes runtime and pipeline roles/bindings/trusts, disables old secrets, inspects related accounts/projects, and stores evidence. Do not mark complete merely because the Deployment and Pod were deleted.

Illustrative fictional audit record:

~~~json
{
  "eventId": "WORKLOAD-JML-2026-0042",
  "workloadId": "learning-report-api",
  "eventType": "leaver",
  "source": "service-catalog",
  "target": "learning-production",
  "principal": "learning-report-api-runtime",
  "operation": "revoke-role-and-trust",
  "status": "verification_pending",
  "owner": "platform-team",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

**verification_pending** means the request was recorded but lacks proof that actual permissions were revoked. Only when target readback passes does the event become `VERIFIED`, or `EXCEPTION` if live sessions/credentials require monitoring.

### 18.5. Residual permissions illustration

~~~mermaid
flowchart TD
    A["Service catalog: Workload retired"] --> B["Desired access = none"]
    B --> C["Revoke trusts and role bindings"]
    C --> D["Read back AWS/Azure/GCP targets"]
    D --> E{"Any grants or credentials remain?"}
    E -->|No| F["Check effective access / sessions"]
    E -->|Yes| G["Additional revocation, key rotation"]
    G --> D
    F --> H{"Desired state achieved?"}
    H -->|Yes| I["VERIFIED + Audit"]
    H -->|No| J["EXCEPTION + Owner + Deadline"]
    J --> F
~~~

## 19. Monitoring, auditing, and metrics

### 19.1. Logs to collect

| Log | Purpose |
| --- | --- |
| Workload registration/owner changes | Know identity origin and lifecycle |
| Role/trust creation and policy diffs | Know who expanded or narrowed permissions |
| Federation token exchange | Know issuer, source principal, target role, and outcome |
| IAM role assumption / principal access | Detect unusual role usage |
| Cloud API audit | Determine accessed actions and resources |
| Credential creation/rotation/revocation | Detect lingering keys and new secrets |
| JML events and approvals | Link technical changes to business justification |
| Reconciliation verification | Prove actual state at targets |

Use correlation IDs, workload IDs, role/session IDs, and resource IDs to link events. **Never store raw credentials** in logs.

### 19.2. Metrics to track

| Metric | Meaning |
| --- | --- |
| **Percentage of workload identities with owners** | Detects orphan identities |
| **Percentage of roles assigned at minimal scope** | Evaluates least privilege |
| **Percentage of workloads using short-lived credentials** | Tracks progress eliminating static keys |
| **Overly broad roles/trusts count** | Finds sources able to receive unintended privileges |
| **P95 workload deprovisioning time** | From retirement effective time to VERIFIED |
| **Stale grants after Mover/Leaver** | Measures residual access |
| **Privileged workload principals count** | Prioritizes reviewing escalation paths |
| **Percentage of JML events VERIFIED** | Prevents mistaking API success for completion |
| **Unrotated or ownerless credentials count** | Detects overly long-lived secrets/keys |
| **Out-of-IaC role/trust changes count** | Tracks policy drift |

Segment metrics by provider, production/non-production environment, workload type, owner, and privilege tier. A CI role able to edit production IAM deserves higher priority than a restricted test-data reader.

## 20. Workload role implementation checklist

1. **Right identity:** Every workload has a stable ID, owner, and authoritative creation source.
2. **Right runtime:** Identify VM, Pod, function, pipeline, or external workload and corresponding issuer.
3. **Right trust:** Validate issuer, audience, subject, signature, token lifetime, and appropriate conditions.
4. **Right permissions:** Roles restrict actions/resources/scope to duties, avoiding unnecessary IAM modification rights.
5. **Environment separation:** Staging and production maintain distinct identities/roles/trusts aligned with risk boundaries.
6. **Duty separation:** Runtime identity and deployment identity stay independent when needs differ.
7. **Secure credentials:** Prefer federation/managed identities; eliminate static keys where feasible.
8. **Secure Kubernetes:** Review ServiceAccounts, RBAC, token projection, and cloud role mappings.
9. **Prevent escalation:** Inspect impersonation, trust edits, secret reads, and pipeline modification permissions.
10. **Authoritative JML:** Trigger Joiner/Mover/Leaver from service catalog, CI, CMDB, or approved workflows.
11. **Controlled owner changes:** Departing personnel leave no unowned workflows or personal credentials behind.
12. **Mandatory readbacks:** Compare desired/actual/effective access after every change and upon retirement.
13. **Policy-as-code:** Review trusts and permissions, test allow/deny cases, and monitor drift.
14. **Auditing:** Log source, owner, approval, role ID, scope, credential metadata, and VERIFIED state.
15. **Clear exceptions:** Unrevocable sessions/credentials carry an owner, expiry date, and risk mitigations.

## 21. Self-check exercises

### Exercise 1. API using an employee's access key

**Scenario:** A production API uses an AWS access key generated from an engineer's personal IAM user. The engineer leaves the company.

**Analysis:** This is an incorrect lifecycle dependency. Migrate to a workload-bound role/credential (e.g., suitable service execution role or federation), tighten permissions, transfer ownership, revoke the personal key, and verify the application operates with the new identity.

### Exercise 2. Workload identity has a valid token yet is denied the role

**Scenario:** A CI token is validly signed and unexpired; trust allows only the `staging` environment, yet the job issues a token for `dev`.

**Expected result:** The token is denied per trust conditions. A valid signature does not mean subject/claims match policy.

### Exercise 3. Service account with impersonation permissions

**Scenario:** A federated workload has a very narrow log-reading binding, yet is allowed to impersonate a Google Cloud service account holding Editor.

**Analysis:** The workload has a broader indirect access path than its direct binding suggests. Review and restrict impersonation rights and the target service account's roles.

### Exercise 4. Kubernetes RBAC and cloud IAM

**Scenario:** A Pod has Kubernetes RBAC allowing only ConfigMap reads, yet the Pod can still delete objects in cloud storage.

**Explanation:** Kubernetes RBAC governs the Kubernetes API, whereas deleting cloud objects is decided by cloud IAM. Inspect cloud roles/bindings, trusts, and the identity received by the Pod.

### Exercise 5. Retiring a pipeline

**Scenario:** A repository was archived; the federated cloud role still trusts the entire CI/CD organization and has no owner.

**Remediation:** Close invalid trusts and assignments, check other dependent jobs, revoke keys, inspect active sessions, and store target cloud readback results.

## 22. Summary

**Workload roles** organize permissions for applications and automation rather than humans. Depending on the platform, access is expressed via **AWS IAM roles**, **Azure RBAC assignments for managed identities/service principals**, or **Google Cloud IAM role bindings for service accounts/federated principals**. With Kubernetes and CI/CD, add a binding layer connecting **runtime identity – issuer – trust – cloud principal**.

In identity lifecycle management, workload security combines **IdP/federation or source identity**, **RBAC/ABAC and least privilege**, **short-lived credentials**, **ownership governance**, **workload JML**, and **actual-access reconciliation**. **Joiner–Mover–Leaver** events complete only when invalid roles, trusts, bindings, keys, and sessions are addressed at target clouds, **residual access is verified, and audit evidence is recorded**.
