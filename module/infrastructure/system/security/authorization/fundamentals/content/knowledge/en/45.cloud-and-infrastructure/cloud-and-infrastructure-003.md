# Identity Policy: Managing Identity Permissions in Cloud and Infrastructure

A report export service running in the cloud needs to read files from object storage. If the development team attaches `storage:*` permissions across all buckets "to avoid permission errors," a vulnerability in the application can turn into the ability to read or delete data across multiple tenants. Conversely, if the system only checks Cloud IAM without checking **which end user is allowed to export which report**, the workload—even when scoped to the right bucket—can still be abused to export another user's documents within the same tenant.

An **identity policy** is a policy that defines **which actions an identity (principal) is allowed to request on which resources, under what conditions**. Across cloud platforms, this term typically refers to an **identity-based access policy** attached to a user, group, role, service account, or workload identity; exact naming and policy-combination mechanisms depend on the provider.

This lesson belongs to the **Cloud and Infrastructure** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We use the **subject–action–resource–context** model, separate authentication from authorization, and combine RBAC, ABAC, object/tenant scoping, server-side enforcement, policy management, auditing, and access vulnerability testing. The emphasis is on applying **least privilege** to both infrastructure and application layers.

## 1. What Questions Does an Identity Policy Answer?

Suppose the cloud has the following identities:

- `developer-alice`: an employee deploying applications.
- `reports-reader`: a role used by the reporting service.
- `export-worker`: a workload processing background jobs.
- `ci-deployer`: an identity for the deployment pipeline.
- `tenant-a-admin`: an administrative role in the tenant A application.

The fifth identity **does not necessarily** exist in Cloud IAM. `tenant-a-admin` may be a **business** role stored in the application database, whereas `reports-reader` is an **infrastructure** role with permission to read a bucket. The two authorization domains must not be conflated.

A cloud identity decision typically takes the form:

~~~text
Subject:  workload/role "reports-reader"
Action:   storage.objects.get
Resource: bucket "company-reports", object "tenants/A/report-123.csv"
Context:  environment, project/account, tags, source identity,
          time, verified conditions
Decision: ALLOW or DENY per the semantics of the corresponding IAM system
~~~

To access the right document, the application must also evaluate a **separate** decision:

~~~text
Subject:  user "An", active membership in tenant A
Action:   report.download
Resource: report-123, tenant=A, owner=An, classification=internal
Context:  role, ACL, status, step-up requirements if any
Decision: ALLOW or DENY per business policy
~~~

**Cloud IAM permitting a workload to call an infrastructure API does not prove the end user is permitted to receive the contents of that resource.** The two permission layers must align while having distinct responsibilities.

## 2. Distinguishing Policy Types Before Designing

| Type | Where Typically Attached? | Primary Question |
|---|---|---|
| **Identity-based policy** | Cloud user, group, role, service account, or workload principal | Which actions can this identity request on which resources? |
| **Resource-based policy** | Bucket, key, queue, secret, or supporting resource | Which principals may access this resource under what conditions? |
| **Trust policy / federation rule** | Role or identity provider federation setup | Which principals **are allowed to assume/obtain** the target identity? |
| **Organization guardrail** | Organization, account, project, folder, or control plane | What is the organizational permission ceiling/action boundary? |
| **Permission boundary/session restriction** | Identity/session per platform capability | To what extent are effective permissions further capped? |
| **Application authorization policy** | Product PDP/PEP, ACL, or database | May the user/service perform the business operation on this object/tenant? |

Depending on the platform, multiple policies combine under different rules. Never write an `identity allow OR resource allow` formula and assume it holds for every cloud. You must understand the service's semantics and constraints such as explicit denies, organization policies, permission boundaries, session policies, resource policies, and relevant conditions.

**Two useful general principles:** without a valid grant, permission is not granted (*default deny*); an effective deny constraint must not be overridden because an allow exists elsewhere. However, how effective grants/denies are determined is specific to each IAM system.

### Authentication vs. Authorization

- **Authentication:** verifies which identity the caller actually is; for example, a workload obtains a token from metadata/identity federation and the cloud verifies the token.
- **Authorization:** checks action and resource against policies applicable to the authenticated principal.
- **Enforcement:** the API, control plane, or service actually blocks unauthorized operations. A `DENY` log entry is meaningless if the code still returns data.

A validly signed token only proves certain identity/session attributes per contract; it does **not** implicitly grant account administration, reading every secret, or modifying every report.

## 3. The Subject–Action–Resource–Context Principle in the Cloud

| Component | Description | Example |
|---|---|---|
| **Subject/principal** | User, role, service/workload identity, federated principal | Role `tenant-a-report-reader` |
| **Action** | Specific API operation or defined permission | `GetObject`, `secrets.read`, `iam.role.assign` |
| **Resource** | Cloud object with type and canonical ID/ARN/path | Bucket/prefix, secret, queue, VM |
| **Context** | Policy conditions from trusted sources | Resource tags, principal tags, account, identity assertion, time |

An identity policy should reflect **exact least privilege**. For instance, a reader only needs to read objects; there is no natural reason to grant `PutObject`, `DeleteObject`, bucket management, or role creation permissions.

**Action scope and resource scope are two independent dimensions.** A policy with very narrow actions but overly broad resources still causes data leaks; a policy with narrow resources but `*` action may allow deletion or configuration changes. Both must be reviewed.

For actions that must apply to `*` because the cloud service does not support resource-level permissions for them, `*` cannot automatically be treated as a syntax error. You must determine the exact scoping capabilities of the action, combine conditions, organizational guardrails, role separation, and call-flow controls. **Never use "this API requires Resource:*" as an excuse to grant unrelated actions.**

## 4. End-to-End Example: `export-service` in a Multi-Tenant System

Suppose there are three layers:

1. **User An** submits a `report.export` request for report `report-42` belonging to tenant A.
2. **The `export-service` API** verifies An has active membership and permission to export this specific report.
3. **The export worker** is assigned a cloud identity with permissions only to read necessary data and write export files to a restricted storage scope.

~~~mermaid
flowchart TD
    U[User An / tenant A] --> API[Export API / Application PEP]
    API --> AUTH[Policy decision: subject, action, report, tenant]
    AUTH -->|DENY| BLOCK[Block request + audit]
    AUTH -->|ALLOW| JOB[Queue: job with scope and provenance]
    JOB --> W[Export worker / workload identity]
    W --> IAM[Cloud IAM: role and policy]
    IAM -->|Grant appropriate infrastructure permissions| STORE[Object storage / secret / queue]
    IAM -->|DENY| FAIL[Do not execute infrastructure API]
    W --> DB[Repository with tenant + object scope]
    API --> LOG[Audit decision / requestId]
    W --> LOG
~~~

A valid authorization path must simultaneously satisfy:

- **Application:** An is allowed to request exporting `report-42` in tenant A per RBAC/ABAC/ACL, not merely holding a valid token.
- **Workload:** the worker is genuinely an identity permitted to process jobs, not a caller sending `role=export-worker` in the request body.
- **Infrastructure:** the workload only has read/write permissions on the necessary buckets, prefixes, queues, and secrets.
- **Data:** SQL/search/export queries only select the report and records within the authorized tenant/scope.
- **Timing:** permission remains valid at worker execution time if business policy requires recheck/revocation.
- **Auditing:** identifies both the **initiating user** and the **executing workload**, rather than treating the workload ID as the sole business subject.

Separating Cloud IAM identity policies from application authorization policies prevents *confused deputy* flaws: a worker with broad cloud permissions being used to read data on behalf of an insufficiently privileged caller.

## 5. Designing Least Privilege for Identity Policies

Before writing rules, map out the actual tasks:

| Identity | Required Actions | Resource Scope | Should Not Have |
|---|---|---|---|
| API server | Receive/send export messages | Designated export queue | Deleting all queues, reading all secrets |
| Export worker A | Receive jobs, read valid data, write file A | Queue and tenant A prefix or equivalent narrow scope | Reading tenant B prefix, self-assigning additional roles |
| CI deployer | Deploy artifacts into approved environment | Target account/project/workload only | Unrestricted organization administration |
| Log collector | Write logs to designated sink | Approved sink and namespace | Reading business data objects |
| Human operator | View health and restart service per responsibility | Corresponding workload and environment | Reading secrets or exporting PII unnecessarily |
| Incident responder | Controlled emergency permissions | Specific actions, tenants, and duration | Long-lived permissions without approval |

Design workflow:

1. **Inventory:** list machine/human identities, where they run, and their owners.
2. **Map task → API:** derive actual required actions from code and service docs, not by guessing from permission group names.
3. **Scope resources:** specific account/project, bucket, path/prefix, secret, queue, key.
4. **Add conditions:** when cloud-supported and context data is trusted, restrict principal tags, resource tags, network, or environment.
5. **Separate environments:** dev/staging/prod have separate principals and resources; never reuse prod keys in development.
6. **Separate admin roles:** people/CI permitted to publish policies do not automatically get all data permissions.
7. **Test DENY:** operations outside the task must fail.
8. **Observe actually used permissions:** refine based on audits, without blindly narrowing or widening without review.

A permission unused in logs **does not always prove it is safe to remove**, as there may be rare paths or incident recovery operations. Evaluate both functional requirements and operational scenarios.

## 6. Example Identity-Based Policy in AWS IAM

The example below uses **valid AWS IAM-style JSON policy structure** for illustration. Bucket, tenant, and role names are fictional; this is not a policy applied or tested in a real account.

Problem: a dedicated role for tenant A's worker should only read objects at prefix `tenants/tenant-a/` of bucket `example-company-reports`.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOnlyTenantAReportObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": [
        "arn:aws:s3:::example-company-reports/tenants/tenant-a/*"
      ]
    }
  ]
}
~~~

This policy does **not** grant `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket`, or IAM administration permissions. Nor does it decide An's permissions on `report-42` in the application.

Reading the policy across dimensions:

- **Subject:** the role to which the identity-based policy is attached; not placed in a `Principal` field of this identity-based statement.
- **Action:** only `s3:GetObject`.
- **Resource:** objects in the exact bucket and prefix.
- **Effect:** conditional ALLOW within AWS's full permission evaluation model, not meaning other guardrails/denies are ignored.
- **Context:** this sample sets no conditions. Valid conditions can be added per required action/resource.

**Key limitation:** the IAM policy above does not prevent a worker from taking content it legitimately read and returning it to an unauthorized user if API code is buggy. Cloud IAM prefixes protect the infrastructure boundary, whereas authorization in the API/repository protects **ownership, ACLs, tenant membership, and report status**.

### Why Avoid Broad Wildcards?

A very dangerous example for a worker that only needs to read reports:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:*",
      "Resource": "*"
    }
  ]
}
~~~

It expands S3 permissions far beyond reading one prefix, including actions capable of altering data and configuration depending on service mechanics. Never use it as a "temporary fix for AccessDenied errors."

When conditions such as principal/resource tags are needed, **tag modification permissions** must be protected. If a workload can set `tenant_id=tenant-b` on its own identity or a resource to satisfy a rule, ABAC will be bypassed. Tags are authorization data only when tag creation/modification processes are controlled and provenance is trustworthy.

### Notes on Interpreting Cloud Policies

AWS IAM includes identity-based policies, resource-based policies, session policies, permissions boundaries, and organization/account limits such as SCPs, along with explicit deny and evaluation nuances depending on principal/resource types. **Never interpret a standalone Allow file as "the operation is guaranteed permitted"** without knowing all policies and request context.

Do not apply the JSON above verbatim to GCP, Azure, Kubernetes, or internal ABAC engines. Action names, principal sources, inheritance, and permission combination differ across platforms.

## 7. Identity Policy vs. Trust Policy and Assume-Role Permissions

A workload may need to **assume a role** instead of embedding long-lived credentials. There are at least two separate questions:

1. **Who is allowed to assume this role?** This is the trust/federation relationship.
2. **Once assumed, what can the role do?** This is the permissions/identity policy applying to that session or identity.

A **simulated trust rule example, not native configuration of any cloud**:

~~~json
{
  "role": "tenant-a-export-worker",
  "trustedIssuer": "https://identity.example.invalid",
  "requiredAudience": "cloud-sts",
  "requiredSubject": "system:serviceaccount:tenant-a:export-worker",
  "allowedPurpose": "read-tenant-a-report-objects"
}
~~~

In real implementations, you must use the exact fields and semantics of the provider; `allowedPurpose` above is merely explanatory metadata and **does not automatically become an IAM condition**.

**Overly broad trust causes privilege escalation:** if any service account or external principal can assume a powerful role, the identity policies inside that role can be abused even if the role's actions are resource-scoped. With OIDC/federation, constrain issuer, audience, subject, namespace/repository/branch, or trusted claims per supported mechanisms; never rely on a workload name self-asserted by the caller.

### Role Chaining and Delegated Permissions

For example, service A is granted permission to call service B, and B holds a role to read all reports. If B only verifies that "A is a valid workload" without knowing which user made the request, B easily becomes a *confused deputy*.

A secure system must explicitly define:

- **Technical actor:** which service A, B, or worker executes.
- **On-behalf-of subject:** which user initiated, if any.
- **Action/tenant/resource scope:** only permitted actions and objects.
- **Grant provenance:** where delegation was granted, by whom, and whether it remains valid.
- **Authority ceiling:** a workload must not escalate itself from `read` to `delete`.
- **Audit chain:** never collapse initiator and executing service into one identity.

## 8. Workload Identity Over Long-Lived Secrets

In modern cloud systems, services can typically obtain **short-lived credentials** via runtime-bound identities or federation instead of storing static access keys in images, Git, or config maps.

Platform-dependent options include:

- AWS: workload roles, instance/task roles, or OIDC federation when deployed in supported environments.
- Google Cloud: service accounts and appropriate Workload Identity Federation models.
- Microsoft Azure: managed identities or supported workload federation.
- Kubernetes: a ServiceAccount is a **Kubernetes API** identity that can be linked to a cloud role via federation mechanisms.

A conceptual diagram:

~~~mermaid
sequenceDiagram
    participant W as Workload export-worker
    participant ID as Workload identity / OIDC
    participant STS as Cloud token service
    participant API as Cloud storage API

    W->>ID: Request short-lived assertion
    ID-->>W: Assertion bound to workload identity
    W->>STS: Request temporary credentials for trusted role
    STS->>STS: Verify issuer / audience / subject / trust rules
    STS-->>W: Time-bounded credentials if valid
    W->>API: Read object per identity policy
    API->>API: Evaluate permissions on action/resource/context
    API-->>W: Permitted data or access denied
~~~

Benefits and limitations:

- Reduces risk of leaking **long-lived secrets** in repositories or images.
- Credentials expire and can be bound to workload identity.
- Does not prevent abuse if the process itself is compromised while credentials remain valid.
- Leaked credentials can still be reused within their validity period and provider conditions.
- Requires revocation/rotation procedures, permission minimization, auditing role assumptions, and protecting assertion sources.
- A valid token granting cloud permissions **does not replace** end-user tenant/object checks.

**Never put cloud tokens, secret access keys, kubeconfigs, or OIDC assertions into logs/telemetry.** Effective observability uses `requestId`, restricted principal references, action, resource scope, and decision—without recording raw credentials.

## 9. Kubernetes ServiceAccount, Role, and RoleBinding

Kubernetes uses **RBAC to control permissions to call the Kubernetes API**. Use a `ServiceAccount` as the workload identity, then bind a `Role` in the namespace with only the required verbs/resources.

Illustrative example for a workload that needs to **read only ConfigMap `report-job-settings` in namespace `tenant-a`**:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-job-reader
  namespace: tenant-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-report-job-settings
  namespace: tenant-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-job-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-report-job-reader
  namespace: tenant-a
subjects:
  - kind: ServiceAccount
    name: report-job-reader
    namespace: tenant-a
roleRef:
  kind: Role
  name: read-report-job-settings
  apiGroup: rbac.authorization.k8s.io
~~~

Points to understand:

- A Role in namespace `tenant-a` scopes Kubernetes API permissions to that namespace under Kubernetes RBAC semantics.
- `resourceNames` restricts the rule to the named ConfigMap for verb `get`.
- A ServiceAccount **has no inherent permissions** when created; the RoleBinding grants permissions from the chosen Role.
- The example only grants `get`, without `list`, `update`, `delete`, or `create`.
- Never use an overly broad `ClusterRoleBinding` when only namespace-local permission is needed.

**A Kubernetes namespace is not a complete tenant security boundary.** Containers, networking, nodes, storage, admission, workload identity federation, and runtime configurations all require corresponding controls. Kubernetes RBAC also **does not check** permissions to view business reports stored in the application database.

Kubernetes RBAC is fundamentally an `allow` permission model without IAM-style DENY rules; lacking an ALLOW means permission is not granted. Do not assume every policy engine shares the same allow/deny precedence or resource matching.

## 10. Multi-Tenant: Cloud Policy and Tenant Policy Must Defend Together

A company can organize tenants using several models:

| Model | Advantages | Risks to Address |
|---|---|---|
| **One account/project/subscription per tenant** | Clear infrastructure admin boundary, separate guardrails | Still needs object authz within tenant, managing many accounts |
| **Shared account, role/bucket/prefix per tenant** | Cost-efficient and simpler deployment | A misconfiguration or overly broad role can cross tenants |
| **Shared workload + tenant-scoped database access** | Easy to scale to many tenants | PEP/repository must enforce tenant on every request |
| **Hybrid by sensitivity level** | Critical tenants isolated separately | Hard to maintain consistency across models |

There is no single choice for every product; the decision depends on isolation needs, compliance, operational scale, and cost. Whether accounts are separated or not, the application still must verify:

~~~text
principal.userId (authenticated)
AND membership(principal, requestedTenant) is active
AND resource.tenantId == verifiedTenantId
AND policy.allows(subject, action, resource, context)
AND repository queries/writes preserve corresponding scope
~~~

In particular, **a tenant ID from a URL, header, or job payload is a request**, not proof the user is authorized in that tenant. Cloud identity policies can restrict a worker to prefix A, yet do not prove the caller belongs to tenant A.

### Final Query Constraint at the Data Layer

Illustrative SQL per policy: user has role `editor` or `admin`, active membership, may only edit drafts they own.

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND d.deleted_at IS NULL
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Parameter `$3` must be the server-verified tenant, `$4` the trusted user ID, and `$5` the target version to edit. This is an example **of application authorization**, not a Cloud IAM policy. If ACL/ABAC or other delegated permissions exist, conditions in the PDP and SQL must be designed consistently and tested.

If `UPDATE` returns 0 rows because owner, status, membership, or version changed, **never report success** simply because the gateway/cloud role permitted the database connection.

## 11. Permissions Bound to Humans, Roles, and Services: Avoid One Shared Principal

A common trap is using **the same powerful cloud role** for the API server, export worker, migration tool, dashboard, and batch jobs to save configuration effort.

Consequences:

- An API vulnerability can read or delete data needed only by migrations.
- Cloud audits show only one role, making business actions hard to distinguish.
- Workloads lose the ability to limit incidents by blast radius.
- Role rotation or revocation impacts the entire system.
- No boundaries exist between dev/staging/prod or across tenants.

Better design:

1. Separate principals by **workload and function**, not merely by application group.
2. Distinguish `read`, `write`, `delete`, `admin`, and `role-assignment` with explicit actions.
3. Use federation/managed identities and short-lived credentials.
4. Control role-assumption permissions and the ability to self-edit policies.
5. Assign role ownership: who maintains it, change process, incident handling.
6. Audit both the **infrastructure principal** and the **business caller** via correlation.

A workload may need access to multiple tenants for a legitimately delegated task. That is not a reason to always use an all-powerful role: design brokers, tenant-specific roles, short-lived sessions, or scoped data access per platform capabilities, alongside delegation-source controls.

## 12. IAM Privilege Escalation: Risk Is Not Limited to `Action: "*"`

There are "indirect administrative" permissions allowing an actor to elevate its own or another workload's privileges. Conceptual examples:

- Editing identity policies or attaching stronger roles to the active principal.
- Allowing trust policy edits to add an actor-controlled principal.
- Creating/updating a deployment to run a workload under a high-privilege service account.
- Passing a powerful role/service account to an attacker-controlled service (*pass role / act as*).
- Reading/writing secrets or tokens of a privileged principal.
- Modifying the CI pipeline, artifacts, or authorization service code.
- Changing principal/resource tags used for ABAC decisions.
- Disabling auditing, changing log retention, or concealing permission changes.

These permissions must be treated as **privilege escalation paths**, even if the action name contains neither `admin` nor `*`. Beyond the action itself, inspect **which targets the actor can select** and whether they can cause another service to act on their behalf.

### Separation of Duties

Someone authorized to propose policies should not self-approve and publish every privileged change in production. Changes like role creation, new assume-role paths, trust edits, or expanding resource scopes require independent review, negative tests, and auditing.

A dedicated break-glass workflow may exist for emergencies, but needs authenticated identity, narrow scope, time bounds, required approval/step-up, and auditing. **Break-glass is not a `disableAuthorization=true` config flag.**

## 13. Infrastructure as Code and Policy Review

Identity policies should be stored in version control and CI/CD workflows even when the cloud engine provides an admin console.

**Illustrative** Terraform example for an AWS IAM policy reading objects by prefix:

~~~hcl
data "aws_iam_policy_document" "tenant_a_read_reports" {
  statement {
    sid       = "ReadTenantAReportObjects"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = [
      "arn:aws:s3:::example-company-reports/tenants/tenant-a/*"
    ]
  }
}

resource "aws_iam_policy" "tenant_a_read_reports" {
  name   = "tenant-a-read-reports"
  policy = data.aws_iam_policy_document.tenant_a_read_reports.json
}
~~~

Creating an IAM policy **does not automatically attach it to any role**; attachment/binding and trust relationships must be designed separately. Real deployments also need provider configuration, deploy permissions, role lifecycle/ownership, and actual bucket state. The code merely illustrates bringing policy definitions into review.

### CI Control Gates

1. **Syntax/schema:** validate against provider format, actions, and resource types.
2. **Static analysis:** detect wildcards, IAM/role/secret manipulation permissions, public access, tag mutation, overly broad trust.
3. **Policy simulation/testing:** verify positive cases and critical DENYs; note simulators have limits and do not replace real testing.
4. **Permission diff:** distinguish privilege reductions from **DENY → ALLOW** changes; require stricter review for expansions.
5. **Independent review:** workload owner and security reviewer for high-impact permissions.
6. **Artifact provenance:** control module/provider versions, sources, and CI permissions.
7. **Controlled deployment:** deploy to staging or test environment first, canary where appropriate.
8. **Post-deploy verification:** verify effective permissions, cloud audits, drift, and rollback paths.

A Terraform plan stating "will update IAM policy" may not directly show all impacts via policy inheritance, resource policies, and trusts elsewhere. Review **effective permissions**, not only text diffs.

## 14. Backend Service Example Combining Cloud IAM and Application PEP

An export worker with a role to read tenant A's prefix **still** must verify the job is legitimately authorized to run. Illustrative TypeScript sample:

~~~typescript
type Principal = {
  userId: string;  // Identity verified by authentication
};

type Job = {
  id: string;
  requestedTenantId: string;
  reportId: string;
  initiatedByUserId: string;
  authorizationReference: string;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ready" | "archived";
};

interface AuthorizationService {
  canExport(args: {
    initiatedByUserId: string;
    tenantId: string;
    report: Report;
    authorizationReference: string;
  }): Promise<"ALLOW" | "DENY">;
}

async function runExportJob(
  job: Job,
  dependencies: {
    verifyJobOrigin(job: Job): Promise<boolean>;
    reportRepo: ScopedReportRepository;
    authz: AuthorizationService;
    storage: TenantScopedStorage;
    audit: AuditWriter;
  }
) {
  // Queue payload is untrusted data until verified.
  if (!(await dependencies.verifyJobOrigin(job))) {
    throw new UnauthorizedJobError();
  }

  const report = await dependencies.reportRepo.findInTenant(
    job.requestedTenantId,
    job.reportId
  );
  if (!report || report.status !== "ready") {
    throw new ResourceNotVisibleError();
  }

  // PDP must use current membership/ACL/policy per contract,
  // never trusting a role sent inside the job. If authz unavailable: fail closed.
  const decision = await dependencies.authz.canExport({
    initiatedByUserId: job.initiatedByUserId,
    tenantId: job.requestedTenantId,
    report,
    authorizationReference: job.authorizationReference
  });
  if (decision !== "ALLOW") {
    throw new ForbiddenError();
  }

  // Storage adapter uses real workload identity verified by the cloud.
  // Underneath, Cloud IAM must still block out-of-scope prefixes.
  const result = await dependencies.storage.writeExport({
    tenantId: report.tenantId,
    reportId: report.id
  });

  await dependencies.audit.exportCompleted({
    jobId: job.id,
    tenantId: report.tenantId,
    reportId: report.id
  });

  return result;
}
~~~

**Code limitations:** interfaces/exceptions are illustrative only. In production, authorization and data loading must bind to an appropriate snapshot, version, or transaction. Success event emission and object storage write outcomes must be confirmed; if mandatory auditing requires durability/atomicity, use an outbox or consistent workflow rather than assuming external calls always succeed.

An infrastructure identity policy permitting the workload to read/write prefix A **does not replace** `verifyJobOrigin`, `findInTenant`, or `canExport`. Conversely, a sound application PEP does not replace locking down bucket, secret, and queue access.

## 15. Common Identity Policy Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using broad `Action: "*"`, `Resource: "*"` to fix permission errors | Workload can operate beyond its task | Enumerate needed actions/resources, separate roles |
| Sharing the same role across all environments | Dev compromise impacts prod | Separate identities, policies, and accounts/projects |
| Trusting any subject from an identity provider | Any valid workload can assume the role | Match specific issuer/audience/subject |
| Trusting principal tags editable by the workload | Self-assigning another tenant's tag to bypass ABAC | Protect tag management permissions and identity source |
| Auto-granting permissions from AccessDenied logs | Arbitrary and persistent over-privileging | Review real actions, test DENY, require approval |
| Cloud IAM allow while service skips object-level authorization | BOLA/IDOR or cross-tenant export | Business PEP + scoped repository |
| Treating Kubernetes namespace as sole tenant boundary | Cross-access via network/storage/runtime | Defense in depth, runtime policies, and data scoping |
| CI has IAM edit permissions and self-approval | Privilege escalation through pipeline | Separation of duties and branch protection |
| Worker trusts `tenantId`, `initiatedBy` in queue | Confused deputy | Verify provenance/grant, check permissions at execution |
| Role has broad pass/act-as permissions | Running workloads under stronger identities | Restrict target roles/services and conditions |
| Keeping static access keys in Git/images | Credential leaks hard to revoke | Workload identity, short-lived credentials, rotation |
| Treating short-lived token as authorizing all objects | Missing business action/resource constraints | Separate authn, cloud authz, and app authz |
| Testing only Allow policies | Fails to catch tenant/role/resource bypasses | Positive + negative + mutation tests |
| Trusting stale role claims after membership revocation | Continued unauthorized access | Current permission source, revision/invalidation |
| Metrics/logs contain raw tokens or sensitive policy inputs | Leaking credentials and resource data | Redaction, minimal logging, and log access control |
| Reviewing identity policy without resource/trust/org guardrails | Wrong effective permissions | Analyze effective permissions per platform |

## 16. Testing Identity Policies and Application Boundaries

To test thoroughly, set up **two tenants A/B**, separate principals and roles, a least-privileged workload, and several objects with different owners/ACLs.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | Worker A reads object in granted prefix | Cloud ALLOW if no other deny/guardrail applies |
| 2 | Worker A reads object in tenant B prefix | Cloud DENY |
| 3 | Worker A calls delete object API when only granted `GetObject` | Cloud DENY |
| 4 | Worker A attempts to create or attach a new IAM role | Cloud DENY |
| 5 | Dev developer uses identity to access prod bucket | DENY per environment boundary |
| 6 | Another workload tries to assume role A when subject mismatches trust rule | DENY |
| 7 | Assertion has wrong issuer/audience/expired | Does not receive credentials |
| 8 | ServiceAccount without RoleBinding tries to read ConfigMap | Kubernetes API DENY |
| 9 | ServiceAccount with RoleBinding gets one ConfigMap | ALLOW for that exact object |
| 10 | Same ServiceAccount tries to list all Secrets in namespace | DENY |
| 11 | Principal changes principal tag aiming to become tenant B | Does not self-elevate; tag edit blocked |
| 12 | Service A has IAM bucket access but user Alice requests Bob's report export | Application DENY |
| 13 | Tenant A admin tries to export tenant B documents via shared worker | DENY at application and data scope |
| 14 | Job payload spoofs `initiatedBy=admin` | Not trusted as authorization proof |
| 15 | User's membership revoked after enqueue | Job obeys execution-time/revocation policy |
| 16 | Report owner changes while worker executes | Guard/version prevents unauthorized action |
| 17 | Cloud role lacks required permission | Proper AccessDenied; does not fall back to broad role |
| 18 | Identity policy expands resource to `*` | CI/review flags and requires approval |
| 19 | Trust policy expands to all service accounts | Security test/static check alerts |
| 20 | Policy bundle or resource config drifts from IaC | Drift detected and investigated |
| 21 | Network bypasses gateway to call internal service directly | Service still authenticates principal and object permission |
| 22 | Cached result from tenant A accessed by identity/user B | Never returns cross-tenant data |
| 23 | PIP/PDP errors when preparing export | Fail closed, do not send file |
| 24 | Missing or invalid token | 401 on authn-required API; never auto-assigns a role |
| 25 | Role revoked/restricted while session still valid | Behavior matches platform and policy revocation guarantees |
| 26 | Logs/audit after a blocked request | Minimal principal/action/resource/scope recorded, no credential leak |

### Layered Testing

1. **Static/IaC:** syntax, wildcards, trust, principal tag controls, session/role boundaries, resource scope.
2. **Cloud IAM evaluation:** positive/negative on real actions/resources or simulator with verified limits; isolated test account.
3. **Kubernetes RBAC:** Role/RoleBinding, namespace, resourceName, verbs, and workload identity federation.
4. **Application integration:** same cloud role but two users with different owners; different objects/tenants; all APIs, GraphQL, workers, exports.
5. **Database/repository:** queries or mutations enforce tenant/owner/version; DENY causes no side effects.
6. **End-to-end:** policy/role changes, revocation, credential rotation, rollout, and rollback; verify security regressions.
7. **Audit:** correlate cloud principal with business user/job without logging tokens, secrets, or sensitive data.

In multi-policy systems, never treat a simulator returning ALLOW as final proof. Understand other policies that may apply and test in a controlled sandbox environment without running destructive tests on production resources.

## 17. Auditing, Monitoring, and Infrastructure Permission Incident Response

To investigate an object storage operation, you need at least:

- **Cloud principal** executing the API call: which role/session/workload.
- **Operation and target:** action/resource invoked.
- **Identity provenance:** which workload or federation received credentials, if provided by the system.
- **Application:** `requestId`, `jobId`, initiating user, and verified tenant processed.
- **Authorization:** policy/version or application decision trace when needed.
- **Outcome:** cloud API allowed/denied and business job committed/not committed.

An **illustrative** event structure:

~~~json
{
  "eventType": "export.authorization",
  "requestId": "req-421",
  "jobId": "job-117",
  "initiatedBy": "user-An",
  "executingPrincipal": "role-tenant-a-export-worker",
  "verifiedTenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "report-42",
  "policyVersion": "reports-v5",
  "decision": "ALLOW",
  "outcome": "job-enqueued"
}
~~~

**Do not collapse `job-enqueued` into `export-completed`.** When the worker runs, log the corresponding outcome; a successful cloud `GetObject` does not mean the export was saved and the user received the link. For DENY or policy evaluation errors, never log a false business success.

### Signals Requiring Alerts

- A workload begins calling IAM/secret/role actions it never used before.
- A role normally reading only prefix A shows accesses to B or repeated `AccessDenied` across tenants.
- Trust policies or administrative principal tags change outside approved pipelines.
- CI deployer is granted IAM administrative permissions beyond need.
- Spikes in assume-role frequency, session duration, or trusted principals.
- Cloud API ALLOW while application audit for the same job records DENY.
- Successful mutation/update without an authorization decision and verified tenant.

**AccessDenied alone does not prove an attack**: it could be a misdeployment, expired credential, unsynchronized rollout, or misconfiguration. Cross-check command origin, purpose, and change timing; never automatically broaden policies just to silence alerts.

## 18. Identity Policy Operational Checklist

- [ ] Clearly separate **cloud identity policies, resource policies, trust policies**, and **application authorization**.
- [ ] Maintain an inventory of human/workload principals, owners, environments, and intended purposes.
- [ ] Every identity policy restricts actions and resources per least privilege; any wildcard has justification and guardrails.
- [ ] Role/federation trusts restrict issuer, audience, and verified subject/claims.
- [ ] Protect permissions to edit principal/resource tags and critical ABAC attributes.
- [ ] Use workload/managed identities and short-lived credentials instead of static secrets where supported.
- [ ] Separate service principals for API/worker/deploy/migration; reduce blast radius across tenants and environments.
- [ ] Kubernetes Roles/RoleBindings grant only required verbs, resources, and namespaces.
- [ ] Never equate Cloud IAM ALLOW or mTLS with user permission over every object.
- [ ] Application PEP checks subject–action–resource–context, tenant membership, owner/ACL/ABAC on the server.
- [ ] Repository/SQL, caches, batches, and workers preserve tenant/object boundaries even on failover or cache hits.
- [ ] IaC/Git reviews, policy diffs, CI tests, and independent approvals for privilege-expanding changes.
- [ ] Build negative tests for cross-tenant access, role assumption, tag spoofing, pass-role, secret access, and unneeded permissions.
- [ ] Audit both cloud principal and initiating user without logging raw credentials.
- [ ] Establish rotation/revocation procedures, drift detection, incident response, and controlled break-glass.

### Self-Check

1. Why does a cloud role having `s3:GetObject` not prove a user can view every report in the bucket?
2. How does an identity-based policy differ from a resource-based policy and a trust policy?
3. How are "role has permission to read a prefix" and "workload is allowed to assume that role" two independent conditions?
4. In the AWS IAM JSON example, what are `Action`, `Resource`, and `Effect` restricting?
5. Why is a `tenant_id` principal tag unsafe if the workload itself can edit its tags?
6. Does a Kubernetes RoleBinding allowing a ServiceAccount to read a ConfigMap grant permission to read tenant documents in a database?
7. What permissions besides `Action:"*"` can lead to privilege escalation?
8. Why should the same powerful infrastructure role not be shared across the API server, CI, migrations, and export worker?
9. A worker has cloud permissions to write files in tenant A, but a user-submitted job payload specifies a tenant B report. What checks are needed?
10. When editing a policy in IaC, why must you examine trusts, resource policies, and guardrails outside the identity policy file?
11. How does an ownership change or membership revocation affect application decisions even if the cloud role has not changed?
12. Why must cloud principal audits and application initiating-user audits be correlated via `requestId`/`jobId`?

**Remember:** **Identity policies** restrict permissions of **infrastructure identities**, but multi-tenant security additionally requires **business permissions by caller, action, object, and context**. Build least privilege for users/workloads/service accounts, control trusts and escalation paths, manage policies via reviewed IaC, use short-lived credentials, enforce tenant/object rules on the server and database, and test both **Cloud IAM** and **application authorization**.
