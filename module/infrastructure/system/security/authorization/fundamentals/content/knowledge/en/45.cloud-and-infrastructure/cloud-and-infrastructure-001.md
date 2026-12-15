# Cloud IAM Authorization: Authorizing Cloud Infrastructure Resources

## 1. Objectives and Position in the Module

**Cloud Identity and Access Management (IAM)** is the set of mechanisms for identifying principals, granting permissions, setting conditions, and controlling operations on cloud resources. For example: a workload may read an object in storage but may not delete the bucket; an employee may deploy applications in a staging environment but may not modify administrative permissions in the production environment.

In the **Cloud and Infrastructure** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, Cloud IAM directly applies the **subject – action – resource – context** model. Learners must distinguish **authentication** (verifying the subject) from **authorization** (deciding whether to permit an action) and apply RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and vulnerability testing.

After this lesson, learners can:

- Identify **principal, identity, role, permission, resource, scope, policy, trust**, and contextual conditions.
- Distinguish authorization at the cloud **control plane** from the **data plane**, and Cloud IAM from application business authorization.
- Compare the core concepts of **AWS IAM**, **Azure RBAC**, and **Google Cloud IAM**.
- Grant **least privilege** to humans, workloads, CI/CD, and service-to-service communication; avoid long-lived passwords and access keys when appropriate identity/federation solutions exist.
- Understand how allow grants, constraints, conditions, and deny mechanisms combine; detect privilege escalation and cross-account/project/tenant access vulnerabilities.
- Design tests and audits that verify permissions effectively behave as intended.

## 2. The Permission Model in the Cloud

A request is typically described as:

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY
~~~

| Component | Question | Example |
| --- | --- | --- |
| **Principal / subject** | Who or which workload is sending the request? | Identity of the document management API |
| **Action** | Which cloud API operation is requested? | s3:GetObject, storage.objects.get, read blob |
| **Resource** | Which resource does the operation target? | Object in a bucket, secret, VM, queue |
| **Context** | What are the additional constraints? | Tenant, resource tag, environment, time, request context |
| **Policy** | Which permissions and limits are in effect? | Role assignment, allow/deny policy, condition |
| **Decision** | Is it ultimately permitted to execute? | ALLOW or DENY |

**Authentication** confirms identity; having a valid identity is not sufficient for authorization. **Authorization** further depends on action, resource, scope, and conditions. A cloud provider only knows the principals and attributes supplied in its IAM model; it does not automatically know end-user roles in a SaaS application unless the application has a trustworthy mechanism to pass context.

~~~mermaid
flowchart LR
    S[User or workload] --> A[Authentication / federation]
    A --> P[Verified principal]
    P --> Q[Cloud API: action + resource]
    Q --> I[Evaluate policy, scope, context]
    I -->|ALLOW| O[Cloud operation]
    I -->|DENY| X[Deny]
    O --> L[Audit log]
    X --> L
~~~

### 2.1. Control Plane and Data Plane

- **Control plane** manages resources/configuration: creating VMs, assigning roles, editing network rules, configuring storage. Some management permissions can lead to privilege escalation or indirect data access.
- **Data plane** operates on data inside a resource: downloading objects, reading secret values, sending messages, querying tables. Many clouds distinguish data-plane permissions from management-plane permissions.
- **Network controls** such as firewalls, private endpoints, or security groups restrict connectivity; they complement IAM but do not prove the caller is authorized to perform an action.
- **Application authorization** evaluates user roles, tenant, ownership, and the state of each business object. It remains mandatory even when the backend has Cloud IAM permissions to read storage.

For instance, an Azure role that manages storage configuration does not automatically grant permission to read blob contents via data-plane authorization. Conversely, a principal permitted to modify role assignments, retrieve account keys, or alter trust may indirectly hold broader capabilities than the role name suggests. It is necessary to analyze **effective permissions**, including the ability to delegate permissions or impersonate services.

## 3. Principal, Role, Policy, and Scope

### 3.1. Human and Workload Identities

| Subject | Purpose | Appropriate Controls |
| --- | --- | --- |
| Employee/administrator | Console administration and infrastructure changes | SSO/federation, MFA, task-based permissions, temporary privilege elevation |
| Backend API | Reading storage, sending to queues, or fetching secrets | Workload identity / managed identity, narrow resource scope |
| Batch worker | Processing exports, backups, housekeeping | Dedicated identity per job; restricted access and lifetime |
| CI/CD pipeline | Deploying artifacts and infrastructure | Federation bound to verified repo/branch/environment, short-lived credentials |
| External partner | Cross-account/project integration | Explicit trust on principal, action, condition, expiration, and audit |
| Break-glass principal | Recovery when primary administration fails | Dedicated protection/auditing workflow, controlled usage |

Every microservice should not share a single all-powerful principal. Separating identities per workload reduces the **blast radius** and makes revocation and tracing operation origins during incidents easier.

### 3.2. Scoped and Inheritable Permissions

A role name alone is insufficient to describe permissions: the same **Reader** role assigned at a subscription, a resource group, or an individual resource results in different scopes.

| Cloud | Resource Hierarchy (Example) | Key Characteristics |
| --- | --- | --- |
| AWS | Organization / OU / account; ARN of each resource | Combined identity/resource policies and guardrails; organizational SCPs limit permissions, not role assignments |
| Azure | Management group → subscription → resource group → resource | Role assignments typically inherit down to child scopes; data actions/deny must be evaluated separately |
| Google Cloud | Organization → folder → project → resource | Allow policies on resources/ancestors can be inherited; deny/boundaries have their own mechanisms |

**RBAC** binds permissions to a role, then assigns the role to a principal within a scope. **ABAC** uses conditions/attributes for additional constraints; for example, only allowing updates to resources tagged `environment=dev` when the workload satisfies supported conditions. Not every service, permission, or policy type supports the same set of conditions.

### 3.3. Principle of Least Privilege

A well-defined grant must specify: *which principal*, *which action*, *which resource*, *which conditions*, *for how long*, and *who can grant/revoke that permission*.

**Avoid wildcards whenever possible:** many policies permit generic actions or resources for quick deployment, but this expands access to existing and future resources. Splitting roles by read/write/admin operations and by environment or tenant is the first step in reducing risk.

## 4. Comparing Three Common IAM Platforms

The platforms share common concepts, but **their permission evaluation algorithms and policy combination rules differ**. Never apply a single allow/deny formula across all three.

| Aspect | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Workload identity | IAM role/session and federation | Managed identity, service principal, workload federation | Service account, workload identity federation |
| Basic permission grant | IAM identity-based/resource-based policy | RBAC role assignment at a scope | Allow-policy binding of a role to a principal |
| Additional constraints | Explicit deny, permission boundary, session policy, SCP, and applicable guardrails | Deny assignments, role assignment conditions when supported | IAM deny, principal access boundary, and org policy per each mechanism's semantics |
| Scope | ARN, conditions, and account boundaries | Management group/subscription/resource group/resource | Organization/folder/project/resource |
| Audit examples | CloudTrail and service logs | Azure Activity Log, relevant resource logs/Entra audit | Cloud Audit Logs |
| Permission investigation tools | IAM Access Analyzer, simulator, API testing | Access control (IAM), role assignments, and permission checks | IAM Policy Troubleshooter, policy analysis |

Feature names, built-in roles, and per-API behaviors may change. Before production deployment, cross-check provider/service documentation and verify effective permissions directly on the target resource to be protected.

### 4.1. AWS IAM: Statements, Trust, and Effective Permissions

A typical AWS IAM policy describes **Effect**, **Action**, **Resource**, and **Condition**. For roles, a **trust policy** defines which principals are allowed to assume the role; a **permissions policy** defines what the role/session can do after assuming it.

Illustrative policy for a workload that only reads objects under tenant A's prefix in a bucket:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadTenantAObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::example-documents/tenant-A/*"
    }
  ]
}
~~~

This policy **only grants one allow** for `s3:GetObject` on the specified ARN set. It does not automatically grant `s3:ListBucket`, `PutObject`, `DeleteObject`, role modification, or access to tenant B objects. This is not the full effective permission picture: other policies may grant more, resource policies may restrict, and other guardrails may still block.

Key points to remember about AWS evaluation:

1. Typically, **if there is no matching allow, the request is denied** (implicit deny).
2. An applicable **explicit deny** overrides an allow.
3. Identity-based policies, resource-based policies, permission boundaries, session policies, and organizational policies have distinct combination rules; do not assume all of them are a simple union or intersection.
4. AWS Organizations **Service Control Policies (SCP)** cap maximum permissions in member accounts subject to the SCP, **and do not grant allow permissions themselves**. Other governance layers such as resource control policies can affect evaluation when configured.
5. Cross-account access also depends on trust, resource/identity permissions, and service-specific sharing mechanisms.
6. S3 Block Public Access, bucket policies, and KMS key policies/grants can cause an operation to fail even when the principal has the allow statement above.

For objects encrypted with a customer-managed KMS key, the reader may also need decrypt permissions and an appropriate key policy. Therefore, testing a single IAM statement cannot replace testing API calls against the real resource.

### 4.2. Azure RBAC: Principal × Role Definition × Scope

In Azure, a **role assignment** binds a principal to a role definition at a specific scope. A broad scope can make the role effective across many child resources; many services distinguish management **Actions** from data **DataActions**.

Conceptual example:

~~~text
Principal: Managed identity of documents-api
Role:      Storage Blob Data Reader
Scope:     Storage account documentsprod
Purpose:   API can read blobs at the assigned scope, subject to other conditions
~~~

- Management-plane **Reader** or **Contributor** roles should not be equated with permission to read blob/secret contents.
- Assigning a role at the subscription level is usually broader than assigning at the storage account level; choose the smallest scope that serves the use case.
- **Microsoft Entra directory roles** and **Azure resource RBAC** control different administrative domains; do not infer that a directory admin role equals permission over every resource.
- Managed identities help avoid storing static secrets, but the principal still needs a properly scoped role assignment.
- Role assignment conditions and deny assignments have support and creation-source limitations; carefully verify service behavior rather than assuming every permission supports conditions identically.

### 4.3. Google Cloud IAM: Role Bindings and Inherited Policies

Google Cloud uses **principals**, **roles** composed of permissions, and **allow-policy bindings** on resources. Policies can be inherited from ancestors; conditions, deny policies, principal access boundaries, and organization policies have their own mechanisms and semantics.

Example:

~~~text
Principal: serviceAccount:documents-api@sample-project.iam.gserviceaccount.com
Role:      roles/storage.objectViewer
Scope:     Bucket used for application documents
Goal:      Appropriate object read access; does not implicitly grant write/delete
~~~

If the role is assigned at the **project** instead of the bucket, the scope can extend to many buckets in the project. You must inspect the specific permissions of the role and policies attached to the resource/ancestors. For workloads outside Google Cloud, **Workload Identity Federation** supports using external identities to obtain short-lived credentials under configured trust, reducing the need to issue long-lived service-account keys.

## 5. Combining Cloud IAM with Multi-Tenant Application Authorization

Suppose a SaaS system manages documents for **tenant_A** and **tenant_B**. Data is stored in object storage. Alice is an editor in tenant A; Bob is a viewer in tenant A; Mallory is an editor in tenant B. A backend API uses a workload identity to read/write storage.

~~~mermaid
flowchart TD
    U[User from tenant A or B] --> API[Documents API]
    API --> AUTHN[Authenticate user token]
    AUTHN --> AP[App authorization: subject / action / document / tenant]
    AP -->|DENY| STOP[403 or 404, do not call storage]
    AP -->|ALLOW| WI[Backend workload identity]
    WI --> IAM[Cloud IAM: workload / cloud action / object]
    IAM -->|DENY| ERR[Cloud permission error]
    IAM -->|ALLOW| DB[(Object storage)]
~~~

There are **two distinct authorization decisions**:

1. **Application:** Is Alice authorized to read document `doc_A1`? Must verify the user token, active membership, actual tenant of the document, ownership, and RBAC/ABAC policies.
2. **Cloud:** Is the `documents-api` service authorized to call the API to fetch the object at the corresponding path? Cloud IAM evaluates the **workload** identity, action, and cloud resource.

If the backend has permission to read both tenant prefixes, Cloud IAM does not automatically know that Alice must not read tenant B's documents. An endpoint that trusts a user-supplied ID and fetches the object using a powerful workload identity can introduce **Broken Object Level Authorization (BOLA/IDOR)** even while Cloud IAM is functioning properly.

### 5.1. Storage and Identity Layout Patterns

| Design Pattern | Benefits | Risks and Constraints |
| --- | --- | --- |
| One bucket, prefix per tenant | Simple, fewer resources | API must enforce tenant/object checks; cloud policy should restrict by prefix where suitable |
| Separate bucket per tenant | Easier separation of policies/logs/lifecycle | More resources to manage; app must still verify user |
| Separate workload identity per tenant group/task | Reduces principal blast radius | Server must map the true tenant before selecting identity |
| Separate account/project/subscription for high-sensitivity tenants | Clearer organizational and operational boundaries | Complex provisioning, audit, billing, and cross-account trust |

Choose the model based on security requirements, scale, and operational capability. Regardless of the model chosen, **every user request must be authorized at the API/service** before reading/writing data. A cloud role never replaces object/tenant-level authorization in the product.

### 5.2. Confused Deputy Vulnerability

A highly privileged service (the deputy) can be manipulated into acting on behalf of an unauthorized caller. For example, a user submits a request body specifying a role, tenant, bucket, or object key, and the backend uses a broad role to read the requested document without verifying the object.

**Prevention:**

1. Authenticate the caller, load the true resource from the server, and check subject–action–resource–context before using cloud credentials.
2. Do not allow callers to choose which role to assume, target bucket, secret path, or action outside a business allowlist.
3. Restrict trust relationships between accounts and services. For third-party AWS integrations, consider the `ExternalId` condition when appropriate for the confused deputy model.
4. Propagate a correlation/request ID for auditing and linking user activity with cloud events without logging raw tokens/secrets.
5. Use a least-privilege identity per task type; an export job generally does not need permission to assign IAM roles to others.

## 6. Federation, Trust Policies, and Temporary Credentials

**Authentication across trust domains** determines who can become a workload principal. **Authorization** then determines what that workload can do. The two steps are related but cannot substitute for one another.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD or workload
    participant IdP as Identity provider
    participant STS as Cloud token / STS
    participant API as Cloud API
    CI->>IdP: Request identity token
    IdP-->>CI: Token with signed claims
    CI->>STS: Exchange/assume role per trust
    STS->>STS: Verify issuer, audience, subject, trust conditions
    STS-->>CI: Short-lived cloud credentials
    CI->>API: Call action with cloud credentials
    API->>API: Check permissions by resource, scope, context
    API-->>CI: Allow or deny
~~~

**Do not check only the issuer:** with OIDC-based workload federation, you must bind **audience, subject, and appropriate claims** supported by the provider. For instance, a CI/CD trust intended only for a specific repository, branch, and environment must be constrained using the provider's corresponding syntax/mechanism. If trust allows any repository with the same issuer, an attacker can attempt to assume the role from an untrusted pipeline.

**Short-lived credentials** limit the window of misuse if leaked, but do not replace least privilege and revocation. Token expiration does not mean auditing can be skipped; issuing a single high-privilege token remains a risk.

### 6.1. Authorizing Workloads in Kubernetes

Pods/workloads often need to obtain an identity from the cluster and exchange it for cloud permissions. Systems may use federation or Kubernetes identity integration:

- AWS: IAM roles for Kubernetes service accounts or platform pod identity mechanisms.
- Azure: workload identity/managed identity suited to the runtime environment.
- Google Cloud: Workload Identity Federation for GKE or equivalent federation configuration.

The key requirement is that the **Kubernetes service account ↔ cloud principal** mapping must restrict the namespace, service account, and appropriate trust conditions. Do not grant the same broad principal to every pod simply because they run on the same node. Container boundaries, network policies, and secret isolation remain complementary control layers.

### 6.2. Delegation and Privilege Escalation Permissions

A principal might not yet have data-read permissions, but if it is permitted to:

- Create or modify policies and assign permissions to itself.
- Assume/pass a high-privilege role to a service.
- Update the code/configuration of a workload that holds data permissions.
- Read private keys/secrets or obtain tokens of another principal.
- Modify bucket/key policies or logging configurations to hide actions.

then the **effective risk** can exceed the initial list of data-read actions. Therefore, reviews must not stop at checking `GetObject` or list object permissions; they must examine **privilege escalation** paths, trust conditions, and the ability to alter the execution platform.

## 7. Common Cloud IAM Mistakes

| Mistake | Scenario | Consequence and Remediation |
| --- | --- | --- |
| Wildcard actions/resources | Document-reading workload granted account/project-wide admin permissions | Restrict actions, resources, scope; split roles per workload |
| Assigning roles at too broad a scope | Reader role granted at subscription/project for a task needing one bucket | Assign at the smallest scope; review inherited permissions |
| Trusting identity while skipping policy | Valid cloud token causes API to allow automatically | Every action must check authorization; Cloud IAM and app authorization must be independent |
| Overly broad federation trust | Any pipeline with the same issuer can assume the deployment role | Bind subject/audience/repository/branch/environment |
| Long-lived static credentials | Service account key/secret stored in repository or image | Prefer workload identity/federation; manage lifecycle, rotation, and revocation |
| Principal can self-escalate | Workload allowed to attach policies or pass higher roles | Restrict IAM management, role passing/impersonation, inspect escalation graph |
| Missing tenant/object checks in API | Backend has broad storage access, caller swaps `documentId` | Server loads real object and verifies tenant/membership/ownership before calling cloud |
| Omitting conditions or denies | Role has allow on all resources of the same type | Use appropriate conditions and guardrails; verify effective permissions |
| Misunderstanding management/data plane | Contributor assumed able to read all secrets | Separate control/data permissions; test actual APIs |
| Stale permission cache | Role removed but API still uses old PERMIT decision | Design TTL/invalidation and revocation window; test revocation scenarios |
| Failed operations without audit | No link between user request and cloud action | Log audits in app and cloud, safely store request ID/actor/action/resource |
| Evaluating via UI only | Console hides button so API assumed uncallable | Send test requests via API/CLI using the restricted principal |

**Fail closed:** if attributes are missing, trust is invalid, no matching policy exists, or a dependency errors so permissions cannot be confirmed, the system **must not allow by default**. Distinguish authentication errors, authorization denials, and dependency failures to return and audit the accurate cause.

## 8. Building Policies and Cloud Permissions Through a Controlled Process

Cloud IAM changes continuously as resources are created, releases deployed, employees added, or partners onboarded. A sound process ties policies to business requirements and testing evidence.

### 8.1. From Requirements to Policy

Suppose a thumbnail service needs to download images from an input bucket and write processed images to an output bucket.

**Permission requirements:**

| Subject | Required Action | Required Resource | Disallowed |
| --- | --- | --- | --- |
| thumbnail-worker | Read input objects | Configured `raw-images` prefix only | Reading secrets, other tenants' objects |
| thumbnail-worker | Write output objects | Configured `thumbnails` prefix only | Deleting buckets, writing system logs |
| deployment-pipeline | Update service and role per approved permissions | Assigned environment/service only | Assigning broad admin roles or modifying production arbitrarily |
| incident-operator | Read logs for diagnostics | Relevant application logs | Modifying customer data or deleting audit logs |

Process:

1. **Define separate principals** per workload/function and environment.
2. **Enumerate actually needed API actions**; distinguish read, write, list, delete, and IAM management.
3. **Restrict resources** via ARN/scope/resource binding or other provider-supported mechanisms.
4. **Add conditions** when semantics are clear, attribute sources are trusted, and the service supports them.
5. **Control trust**: who can assume/impersonate the principal, which tokens are accepted, and from which environments.
6. **Review effective permissions** across all relevant policy layers, organization guardrails, data-plane rules, and key policies.
7. **Run tests for ALLOW and DENY**, retain results, deploy via reviewed changes, and monitor audits.

### 8.2. Infrastructure as Code (IaC)

Policies/role bindings should be managed through suitable IaC (such as Terraform, CloudFormation, or Bicep) for review, comparison, and reproducibility. Avoid manual changes that leave source out of sync.

Illustrative example defining permissions using an intermediate structure:

~~~yaml
principal: documents-api-prod
permissions:
  - action: object.read
    resource: documents/tenant-A/*
    environment: production
  - action: queue.publish
    resource: document-events-prod
denied:
  - action: iam.grantAdmin
  - action: object.delete
~~~

**This is an analytical model**, not IAM/Terraform syntax accepted by any provider. Actual implementations must translate into the specific provider's policy and resource identifiers; do not assume the `denied` section is supported identically across clouds.

Review policy: any permission expansion, especially **DENY → ALLOW** transitions, must state the principal, resource, business justification, duration, and approver. Never auto-approve a privilege-expanding policy simply because a pipeline passed syntax checks.

## 9. Testing Cloud IAM Authorization

Testing must verify **effective access**, i.e., actual outcomes using real principals in a test environment, rather than just reading role names or seeing an allow statement in a policy.

### 9.1. Testing Matrix

| Scenario | Expected Result | Permission Layer Tested |
| --- | --- | --- |
| API workload reads authorized tenant A object | ALLOW | Identity, action, resource, policy |
| Same workload deletes object when given read-only | DENY | Least privilege |
| Same workload reads out-of-scope tenant B object | DENY | Object/prefix isolation |
| Dev deploy principal tries to modify prod | DENY | Environment/scope |
| Principal has bucket read permission but wrong KMS key | DENY or missing key permission error | Resource + encryption permissions |
| Federation token has valid issuer but wrong audience/subject | Cannot assume role/obtain credentials | Trust |
| App viewer calls API to download another tenant's object | DENY before backend downloads object | App-level tenant/object authorization |
| Role revoked while credentials/cache still valid | Behavior conforms to specified validity/revocation bounds | Identity lifecycle |
| Policy has explicit deny applicable to action | DENY despite another allow | Provider-specific deny precedence |
| Unable to fetch required attributes for evaluation | Do not grant permission | Fail-closed |
| Pipeline attempts escalation to assign admin | DENY | Privilege escalation |
| Export/batch endpoint uses broad credentials | Only app-authorized data | Delegated access |

### 9.2. Three Layers of Verification

**Layer 1 – Static review:** use policy linters, IaC scanners, access analyzers, and internal rules to detect wildcards, public access, broad trusts, wrong scopes, missing encryption conditions, or privilege escalation paths. These tools assist review; they do not guarantee all vulnerabilities are caught.

**Layer 2 – Simulation/analysis:** use provider effective-permission tools when they support the relevant actions/resources/policies. Simulators may not fully model all resource policies, service settings, or live state; always read tool limitations.

**Layer 3 – Integration test:** in an isolated test cloud environment, obtain credentials via the intended trust/federation, send one allowed request and one denied request to the real API. Assert the response, resource state, audit records, and dependent key/secret paths. Especially verify data-plane operations.

### 9.3. Control Test Examples

Given role `documents-api` reading tenant A's prefix:

~~~text
Case A: documents-api -> GET object tenant-A/report.pdf
Expected: allowed if other policy/key layers also permit.

Case B: documents-api -> DELETE object tenant-A/report.pdf
Expected: denied (no delete permission and no other allow).

Case C: documents-api -> GET object tenant-B/report.pdf
Expected: denied (outside granted scope and no other allow).

Case D: bob (tenant A app viewer) -> PATCH doc_A1 through app
Expected: app denies, DB/object unchanged.

Case E: alice (tenant A) -> GET doc_B1 through app
Expected: blocked even if API holds broad storage access credentials.
~~~

For negative tests, fixtures must guarantee that positive cases succeed and the target resource exists. If a request is rejected due to an expired token while you intended to test tenant scope, the test has not proven tenant isolation. Check reason codes/audits and vary one attribute per case whenever possible.

### 9.4. Permission Changes and Revocation Latency

An IAM change does not necessarily take immediate effect across all services, active sessions, or caches. You must understand **eventual consistency**, credential lifetimes, policy caches, token sessions, and system revocation requirements.

- For sensitive operations, determine the required freshness level and suitable verification/revocation mechanisms.
- When removing a role or binding, test **the time from permission change until new requests are denied** under stated conditions; do not implicitly promise instant revocation if the provider does not guarantee it.
- Long-lived policies/credentials and PERMIT caches must have TTLs or invalidation strategies matching their risk.
- Never "resolve" cloud permission errors by granting temporary admin rights without review and revocation.

## 10. Auditing, Operations, and Incident Response

**Cloud audits** typically log caller/principal, action, resource, timestamp, and outcome according to supported logging levels. **App audits** should log the authenticated user, tenant, document/action, policy version, allow/deny result, and correlation ID. Combining both sources enables tracing:

~~~text
User Alice -> GET /documents/doc_A1 -> app authorization ALLOW
             -> workload documents-api -> object storage GET
             -> cloud IAM ALLOW -> response
~~~

For a denied request, no domain action should succeed. However, a **DENY audit** should still be recorded.

**When AccessDenied/PERMISSION_DENIED occurs:** identify the actual caller (principal and session), exact action, full resource, scope, conditions, timestamp, policy version, organization/account, and guardrail layers. Do not blindly assign a wildcard role to clear the error; missing data-plane, trust, or KMS permissions have different root causes and must be fixed at the right layer.

**When overly broad permissions are discovered:** scope affected principals/roles, identify issued credentials, revoke or narrow permissions per procedure, inspect audit logs, and verify post-fix that no excess effective permissions remain. Retain decision records and change-review evidence.

## 11. Practice Lab: IAM for a Document System

**Scenario:** a SaaS application has two tenants. The backend reads documents from object storage. An export worker runs separately, and CI/CD pipelines deploy to staging and production environments. Users may only view/edit documents based on role, ownership, and tenant.

Perform the following in an **isolated test environment**:

1. List four principals: backend, export worker, staging deployer, and production deployer. Define the exact actions and resources required for each principal.
2. Choose a bucket/prefix or per-tenant resource model. Explain how the backend still enforces user permissions per document even when Cloud IAM permits the workload to read storage.
3. Write a provider-specific policy or binding for the backend to **read** documents at the smallest scope; explicitly state what permissions are not granted.
4. Design CI/CD trust: issuer, audience, subject, and repository/branch/environment conditions. Verify that an untrusted pipeline cannot obtain production deployment credentials.
5. Create a decision table of at least 10 cases, covering both allow and deny, including cross-tenant, wrong resource, role escalation, KMS/data plane, and revocation.
6. Use the provider's analysis tools to check the policy, then test against real APIs in a sandbox; compare results with the decision table.
7. Broaden one permission and use diff/review to demonstrate that the privilege expansion is detected; restore the original restriction.
8. Record audit trails from user request to cloud operation without storing raw tokens, keys, secrets, or sensitive document contents.

**Pass criteria:** each workload has a distinct identity with fewer privileges than admin, negative tests are denied, tenant B data does not leak through tenant A endpoints, CI/CD trust restricts to valid sources, and audits sufficiently link actor/action/resource without leaking credentials.

### Self-Check Questions

**1. The backend has cloud permission to read the entire bucket; can Alice read every document in the bucket?** No. The backend must check Alice's membership, tenant, ownership, and object attributes at the application layer.

**2. Can a management-plane Reader role be used to infer permission to read blob contents?** No. Check the specific data-plane roles and permissions.

**3. Does granting an allow to an AWS role guarantee the API call will succeed?** No. Explicit denies, organizational guardrails, resource policies, KMS, and service conditions can still block; conversely, other policies might grant broader access.

**4. Why prefer federation for workloads over static keys?** Short-lived credentials and conditional trust reduce risks from storing/distributing long-lived keys; least privilege, auditing, and revocation processes are still required.

**5. Why must permissions to create roles or pass/impersonate roles be reviewed like data permissions?** Because they can open paths to more powerful principals, enabling indirect data access or bypassing controls.

**6. Is a cross-tenant test receiving DENY because of a wrong-audience token sufficient?** No. A valid token authorized for same-tenant objects is needed; only vary the tenant/resource and verify the denial reason.

## 12. Conclusion

Cloud IAM enforces **subject – action – resource – context** at the infrastructure layer through principals, roles/policies, scopes, conditions, and multiple guardrail layers. Secure design must coordinate **identity authentication, cloud resource authorization, server-side application data authorization, tenant boundaries, and auditing**. Across AWS, Azure, and Google Cloud, it is essential to understand exact provider evaluation semantics rather than inferring from role names alone. Applying least privilege, using workload identities/federation, testing allows and denies on real APIs, reviewing escalation paths, and auditing permission changes keep systems sound as they scale.

### References

- [AWS IAM — Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [AWS IAM — Security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
- [Azure RBAC — Overview](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview)
- [Azure RBAC — Understand role definitions](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-definitions)
- [Google Cloud IAM — Overview](https://cloud.google.com/iam/docs/overview)
- [Google Cloud IAM — Allow policy overview](https://cloud.google.com/iam/docs/allow-policies)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
