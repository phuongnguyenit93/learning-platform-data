# Separating Deployment and Privilege Provisioning

## Learning Objectives

After this lesson, you can:

1. Explain why **separation of duties (SoD)** must separate software deployment activities from privilege granting, modification, and revocation activities.
2. Identify **indirect privilege escalation** paths that allow an account seemingly limited to deployment to control high-privilege resources or identities.
3. Define the roles of code authors, release approvers, CI/CD services, IAM/RBAC administrators, security teams, and audit systems.
4. Design application change workflows and permission change workflows with **independent control points**, least privilege, default deny, and traceability.
5. Evaluate emergencies, dependency failures, post-deployment configuration drift, and negative authorization testing before putting an architecture into production.

## 1. Opening scenario: a deploy token can become an admin token

A SaaS platform deploys its services via a CI/CD pipeline. The development team has a service account `ci-deployer`, initially introduced as being only for updating application versions. During incident troubleshooting, that account was granted additional permissions to create IAM roles, edit Kubernetes RoleBindings, read secrets, and modify network policies.

If the pipeline credentials are compromised, an attacker can:

1. Deploy an application version containing malicious code.
2. Switch the service account used by the application to a more privileged account.
3. Modify that account's permissions or create a new broad-scoped role.
4. Use the new permissions to access customer data, secrets, and other operational components.
5. Alter logging configuration or delete evidence if the same identity also holds permissions over the audit system.

Even if the current application code checks user permissions properly, this **deployment control path** can become a way to bypass every application-layer protection.

The principle of **separating deployment and privilege provisioning** establishes a boundary: an identity permitted to roll out **approved artifacts** into a deployment scope must not inherently hold permissions to **create, modify, or self-elevate privileges** in the same system. Likewise, someone authorized to change IAM, RBAC, or security policies should not arbitrarily release code and disable all checks.

> **Architectural question:** If a single pipeline token or operations account is compromised, can an attacker simultaneously replace the running code and modify all mechanisms protecting that code?

If yes, the system is concentrating too much capability within a single trust boundary.

## 2. What is separation of duties in practice?

**Separation of duties** is the practice of dividing sensitive actions across independent principals or control points so that no single principal can complete an entire high-risk action chain alone.

For example, changing production data access permissions may require one party to **propose**, another party to **review**, and a **policy enforcement** mechanism that cannot be altered by the proposer. The degree of separation depends on risk and operational capacity.

Related but distinct concepts:

| Concept | Purpose | Example |
| --- | --- | --- |
| **Least privilege** | Each principal has only necessary permissions | Pipeline can only update service A in namespace A |
| **Separation of duties** | No single principal controls an entire sensitive action chain | A deployer cannot grant new IAM permissions to themselves |
| **Two-person rule / four-eyes** | A sensitive action must pass two independent authorized people | Production permission changes require distinct proposer and approver |
| **Just-in-time access** | High privileges exist only for an approved duration | Engineer receives config-remediation access for 30 minutes |
| **Defense in depth** | Multiple control layers prevent one failure from causing full compromise | Review, deployment-time policy, and runtime permission limits |
| **Auditability** | Verifies who changed what and when | Log request, approval, deploy, and permission change events |

**Splitting identities does not automatically create independence.** If the same person can sign into two accounts and self-approve, or one CI token can modify both approval rules and releases, using two account names fails the control objective.

Nor does SoD mean every release must be manually approved by two people. For low-risk changes, teams can rely on verified rules, automated policies, and narrow permissions. For production administrative privileges, security policy changes, or access to highly sensitive data, independent checks and explicit approvals typically need to be stricter.

## 3. Which assets and operations must be separated?

To design properly, first list **capabilities that can form a full compromise chain**:

| Capability | Legitimate change | Consequence if combined without proper controls |
| --- | --- | --- |
| **Propose code** | Fix document processing logic | Malicious code enters a release |
| **Approve release** | Confirm artifact is eligible for production | Code author bypasses all review |
| **Deploy workload** | Update permitted service image | Attacker-controlled image pushed to sensitive environment |
| **Grant/edit permissions** | Create roles, edit IAM/RBAC, change DB privileges | Self-elevate privileges or grant privileges to newly deployed code |
| **Modify network and admission** | Edit ingress, workload admission policies | Open new paths, bypass trust boundaries |
| **Manage secrets/keys** | Grant usage or rotate secrets | Read cross-scope keys, impersonate services |
| **Manage CI/CD** | Edit workflows, runners, variables, deploy environments | Swap artifact sources, alter deploy identities, or skip checks |
| **Audit administration** | Edit log retention configs with approval | Erase traces of changes or attacks |
| **Backup/restore** | Create, verify, and restore backups | Delete primary data along with recovery capability |

Two capabilities from different categories can interact dangerously. For instance, an account holding only `deployment:update` might be able to edit every field of a workload, swap images, change the service account, mount arbitrary secrets, and run commands inside pods. In that case, a nominal "deploy" permission grants the ability to **indirectly use another workload's privileges**.

Therefore, you must evaluate **effective privilege**: what a principal can actually accomplish across all call paths and dependencies, rather than only reading role names in IAM or RBAC.

## 4. Architecture separating the release flow and privilege-provisioning flow

One way to organize this is creating two flows with distinct responsibilities, both constrained by production baselines and policies:

```mermaid
flowchart TD
    DEV["Developer<br/>proposes code"]
    REV["Code review and build<br/>immutably identified artifact"]
    REL["Release approver / policy<br/>confirms artifact + environment"]
    PIPE["Scoped deploy identity<br/>deploys within scope"]
    ENV["Runtime workload<br/>restricted service account"]
    REQ["Permission change request<br/>with justification and scope"]
    SEC["Security / IAM approver<br/>independent verification"]
    IAM["IAM/RBAC management identity<br/>not used as runtime identity"]
    GUARD["Admission / policy enforcement<br/>checked at apply time"]
    AUDIT[("Audit store with separate permissions")]

    DEV --> REV --> REL --> PIPE --> GUARD --> ENV
    REQ --> SEC --> IAM --> GUARD
    PIPE -. "Deploy event" .-> AUDIT
    IAM -. "Privilege change event" .-> AUDIT
    REL -. "Approval evidence" .-> AUDIT
    SEC -. "Approval evidence" .-> AUDIT
```

Both flows may share a change management system, but **execution identities**, **policy-editing permissions**, and **approval conditions** must be separated enough that no single party can disable the remaining protective layers.

### 4.1. Distinguishing data plane and control plane

- **Data plane** runs business operations: handling requests, reading/writing data, exporting reports, running workers.
- **Control plane** manages the conditions under which the data plane operates: deployments, identity provisioning, permission changes, network configuration, keys, policies, and observability.

The **deploy** path is part of the control plane because it can replace the program running in the data plane. The **privilege-provisioning** path is also in the control plane because it determines what that program is allowed to do. If both sit under one all-powerful token, an attacker only needs to compromise one point to replace code and expand access scope.

### 4.2. Illustrative responsibility matrix

| Role | Propose code | Approve release | Deploy approved | Grant/edit IAM/RBAC | Change security policy | Delete audit |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Developer | Yes | Per policy, no self-approval of own change | Not directly in production | No | No | No |
| Release approver | Optional | Yes, per independence rules | Does not need IAM rights | No | No | No |
| Deploy service identity | No | No | Only granted scope | No | No | No |
| IAM/Security operator | Not by default | Not by default | Not by default | Scoped, follows workflow | Within area of responsibility | Not by default |
| Policy administrator | As assigned | Not by default | Not by default | Scoped | Controlled and approved | Not by default |
| Audit administrator | No | No | No | No | Not by default | Controlled retention actions only |

This is a **sample matrix**, not a mandatory org chart. A small company may have to combine human roles, yet still needs to separate **execution identities and control conditions** for high-risk actions. If one person holds two roles, prevent them from granting themselves privileges and deploying without independent evidence or control points.

## 5. The hard part: deploy permissions can become indirect privilege provisioning

This is the issue commonly missed when teams say "the pipeline has no IAM permissions, so it is safe."

### 5.1. Kubernetes: editing a Deployment is not necessarily a narrow privilege

An identity allowed to create/update a `Deployment` in a namespace may be able to:

- Pick an image containing arbitrary code to run under the workload's identity.
- Choose the workload's `serviceAccountName`, if the environment does not restrict it.
- Request mounting certain secrets or volumes readable by the pod.
- Configure security settings, networking, volumes, or other API-permitted attributes.
- Create pods running with the privileges of a higher-scoped service account, if appropriate preventive controls are missing.

Thus, **simply forbidding the pipeline from editing RoleBindings** is not enough to prevent indirect privilege escalation. You must evaluate the effective privileges of the pods the pipeline can create or modify.

Protective layers can include:

1. **Namespace/workload scoping:** the pipeline only deploys the assigned application and region; no cluster-wide permissions.
2. **Constrained service accounts:** policy prohibits arbitrarily picking privileged workload identities or switching identities outside an approved allowlist.
3. **Policy/admission at apply time:** block privileged workloads, mounting disallowed resources, or configurations breaking the baseline.
4. **Secret and network limits:** workloads cannot read arbitrary secrets, call the control plane, or reach out-of-purpose data zones.
5. **Artifact constraints:** releases accept only artifacts built/reviewed via a trusted release path with clear identification.
6. **Anti-bypass restrictions:** the deploy identity cannot edit policies, admission controllers, or administrative roles to skip checks.

**Important note:** Even with the guardrails above, someone able to deploy **arbitrary code** into a workload that holds data-read permissions can still abuse that workload's legitimate privileges to read or exfiltrate data within that scope. SoD between deploy and IAM **reduces the ability to expand privileges**, but does not automatically prevent malicious code from abusing privileges the application already possesses. Protect source code, artifacts, networks, data permissions, and runtime behavior.

### 5.2. Cloud IAM: "pass role" or identity-attachment permissions

In some cloud services, deployment operations need to **attach or delegate a role** to a workload. This permission may be represented by mechanisms such as `iam:PassRole`, selecting a service principal, or attaching an identity to a resource.

If the deploy identity can attach **any role**, it can create workloads running with administrative roles even without directly editing IAM policies. Typically required measures include:

- Restricting the exact roles allowed to be attached, environments, and target services.
- Preventing the pipeline from creating, editing, or escalating attachable roles.
- Inspecting identity/role changes in manifests and at the deployment API.
- Protecting foundational high-privilege roles with separate workflows.

Implementation details depend on the provider and service used; do not assume every deployment API enforces role attachment the same way.

### 5.3. CI/CD: someone editing workflows can hijack the deploy identity

Even if pipeline runtimes use short-lived tokens, if someone can edit a workflow or protected deployment branch and immediately run it with production permissions, they can turn the pipeline into a command-execution tool using deploy privileges.

Therefore, protect **pipeline definitions**, runner configurations, secrets, release conditions, and branch-editing permissions. Independent approval must bind to **specific artifacts and configurations**; if code or configuration changes post-approval, deployment eligibility must be re-evaluated.

## 6. Secure deployment workflow pattern

Example of a production release:

1. **Propose change:** developer submits a change with impact description, including code, manifests, configuration, and workload permission requests if any.
2. **Technical review:** inspect behavior, dependencies, secrets, permission changes, and attack surface; privilege changes follow a separate approval flow.
3. **Traceable build:** the build system produces an immutably identified artifact (e.g., digest), recording source, build configuration, and relevant checks.
4. **Policy evaluation:** scan manifests **after rendering/overlays**; check service account, roles, ingress, volumes, network, and security invariants.
5. **Release approval:** authorized person or mechanism confirms **exact artifact, target environment, and deployment scope**.
6. **Deploy with dedicated identity:** pipeline receives scoped/time-bound credentials; deploys only permitted workloads without adding IAM/RBAC privileges.
7. **Admission/runtime enforcement:** the target system continues validating effective configuration; critical policies cannot be modified or bypassed by the pipeline.
8. **Post-deployment verification:** verify actual state, workload identity, and authorization behaviors; record evidence in audit logs.

### 6.1. Sequence diagram

```mermaid
sequenceDiagram
    participant D as Developer
    participant R as Review/Release Gate
    participant B as Build System
    participant P as Deploy Pipeline
    participant C as Cluster/Cloud API
    participant A as Audit

    D->>R: Propose code + manifest
    R->>R: Review change, check SoD and baseline
    R->>B: Authorize release build
    B-->>R: Artifact digest and build provenance
    R->>R: Approve artifact, environment, and scope
    R->>P: Approved release
    P->>C: Request deploy using narrowly scoped identity
    C->>C: Verify permissions + admission/policy
    alt Valid
        C-->>P: Deploy accepted
        P->>A: Log artifact, identity, change, and outcome
    else Invalid
        C-->>P: Reject change
        P->>A: Log rejection event
    end
```

Note: having an artifact digest or signature **does not prove the code has no vulnerabilities or malware**. Those mechanisms identify the artifact and protect release-path integrity; code review and runtime privilege limits remain necessary.

### 6.2. Where should guardrails sit?

| Stage | Key checks | Why this layer alone is insufficient |
| --- | --- | --- |
| Pull request | Code review, manifest review, independent approver | Can still deploy via another path or edit runtime directly |
| Build | Provenance of source, dependencies, artifacts, and build config | Source-authentic artifact is not guaranteed safe in behavior |
| Release | Approve exact artifact and environment | Deploy account permissions may still be too broad |
| Cloud/cluster API | IAM/RBAC, admission, role/workload limits | A high-privilege administrator can modify the policy itself |
| Runtime | Auth, authz, network, data, and secrets limits | Does not fully stop malicious code deployment if pipeline is compromised |
| Audit/monitoring | Detect unauthorized deploys, role edits, policy bypasses | Does not replace prevention before damage occurs |

## 7. Permission granting and changes must be separated from releases

Changing a service's permissions can be a legitimate requirement when adding a new integration. Do not turn this into an excuse to grant the pipeline direct IAM-editing privileges.

A permission-provisioning flow may look like:

1. **Workload owner proposes:** specifies application identity, actions, resources, environment, purpose, and duration needed.
2. **Risk assessment:** checks access paths, trust boundaries, sensitive data, least privilege, and permissions usable for escalation.
3. **Independent approval:** policy owner or authorized party reviews the privilege change; requests cannot be self-approved unless policy permits.
4. **Execution by provisioning identity:** the IAM/RBAC management system applies the approved policy, scoped to allowed changes.
5. **Verify effective privileges:** confirm the target account has only necessary permissions, with no extra wildcards or cross-tenant/cross-environment access.
6. **Monitor and revoke:** log decisions, detect drift, and review permissions no longer needed.

### 7.1. Example of a well-specified permission request

| Field | Example |
| --- | --- |
| Principal | `invoice-exporter-prod` |
| Environment | Production, invoice export service |
| Action | `storage:read` |
| Resource | Invoice prefix of the tenant assigned to the job, enforced at storage or via grants |
| Duration | Short-lived per-job grant, not permanent read keys for all buckets |
| Justification | Authenticated invoice export task with business request |
| Assessment | Verify tenant boundaries, egress, data types, volume, and expiration |
| Approval | Authorized data policy administrator |
| Evidence | Final policy, valid read test, and unauthorized read test |

When a privilege cannot be scoped per tenant directly in cloud IAM, the documentation must specify **verifiable compensating controls** at the application or data-access layer and state the residual risk.

### 7.2. Avoiding permission grants via deployment edits

A `Deployment` manifest attaching a new service account **can be a security change**, even if IAM/RBAC files did not change. Therefore, release policy must recognize changes to:

- `serviceAccountName`, annotations related to cloud identity or workload permissions.
- Secret/volume access permissions and outbound connectivity paths.
- Images or commands able to execute code using an existing privileged identity.
- Roles attachable via cloud APIs when creating or updating resources.

For operations that can cross this boundary, the system should require corresponding policy and permission review before deployment.

## 8. Illustrating SoD policy checks at the approval point

The TypeScript snippet below is **pseudocode for approval decisions**, not a complete production authorization component. `VerifiedIdentity` inputs and review evidence must come from trusted identity/workflow systems; clients must never supply an approver name and treat it as valid.

```ts
type VerifiedIdentity = {
  subjectId: string;
  roles: string[];
};

type ChangeRequest = {
  changeId: string;
  proposerId: string;
  artifactDigest: string;
  targetEnvironment: "staging" | "production";
  requestedPermissionChanges: boolean;
};

type Approval = {
  approverId: string;
  changeId: string;
  artifactDigest: string;
  targetEnvironment: string;
  status: "APPROVED" | "REJECTED";
};

function canRelease(
  deployActor: VerifiedIdentity,
  change: ChangeRequest,
  approval: Approval
): boolean {
  const reviewedArtifactMatches =
    approval.changeId === change.changeId &&
    approval.artifactDigest === change.artifactDigest &&
    approval.targetEnvironment === change.targetEnvironment;

  const independentApproval =
    approval.approverId !== change.proposerId &&
    approval.status === "APPROVED";

  const deployerAllowed =
    deployActor.roles.includes("scoped-deployer") &&
    !deployActor.roles.includes("iam-policy-admin");

  return reviewedArtifactMatches &&
    independentApproval &&
    deployerAllowed &&
    !change.requestedPermissionChanges;
}
```

**Meaning:** The normal deployment path accepts only approved artifacts and environments, requires an approver different from the proposer (for changes requiring this control), and does not perform IAM/RBAC modifications itself.

**Limitations of the pseudocode:**

- Comparing `approverId !== proposerId` only ensures distinct identifiers, not necessarily two independent people or approval paths. Real systems must verify approval authority, identity, authenticity, and evidence expiration.
- A `requestedPermissionChanges` flag may fail to reflect **indirect** privilege changes via service accounts, secrets, images, or runtime configuration. Rendered manifests and actual permissions must be evaluated.
- This function is not the only place permitted to reject: IAM, admission, policy engines, and resource APIs must still enforce limits.
- Pipeline permissions must also be checked against **specific environments and resources**, not just role names.
- Approval evidence must be invalidated when artifacts or scope change; expired or revoked requests must be rejected.

### 8.1. Pseudocode for enforcement-point invariants

```text
WHEN a workload change is submitted to production:
    REQUIRE:
      - caller is authorized to deploy the exact workload in the exact environment
      - artifact belongs to an approved release
      - final manifest adds no privileges beyond baseline
      - service account belongs to the permitted list/scope
      - workload requests no prohibited privileged capabilities
      - caller lacks permission to edit or disable policies checking itself
    IF any mandatory evidence is missing:
      REJECT the sensitive change and log an appropriate event

WHEN an IAM/RBAC change is submitted:
    REQUIRE:
      - provisioning identity belongs to a separately managed group/authority
      - change has request and approval commensurate with risk level
      - new policy does not expand permissions beyond approved scope
      - proposing person/account does not self-grant privileges
    IF requirements are not met:
      REJECT and record audit trail
```

This is **policy pseudocode** that must be translated into rules suited to IAM, Kubernetes admission, or the specific infrastructure's policy engine. Crucially, every rule must be enforced on all paths capable of producing changes, including direct operations outside the pipeline.

## 9. Special case: deploying arbitrary code into a workload with sensitive permissions

Separating deploy permissions from IAM provisioning permissions is necessary, but **does not eliminate the risk of deployed code abusing the workload's legitimate privileges**.

Suppose `document-api` is legitimately allowed to read private customer data via a DB account. If an attacker can deploy arbitrary code into `document-api`, the new code can use the workload's credentials to read whatever data that account is permitted to read. The pipeline IAM lacking `admin` does not stop this behavior.

Therefore, inspect the attack path:

```mermaid
flowchart TD
    X["Loss of control over<br/>repository or pipeline"]
    I["Deploy image containing malicious code"]
    W["Workload runs with<br/>legitimate identity"]
    DB["Reads data that<br/>workload is granted"]
    IAM["Attempts to escalate IAM/RBAC permissions"]
    A["Review artifacts and<br/>protect build sources"]
    B["Block changing role/service account<br/>and policies at deployment"]
    C["Scope workload permissions<br/>by resource/tenant"]
    D["Restrict egress,<br/>monitor and respond"]

    X --> I --> W --> DB
    W --> IAM
    A -. "Reduces likelihood" .-> I
    B -. "Prevents privilege expansion" .-> IAM
    C -. "Limits data exposure" .-> DB
    D -. "Reduces abuse" .-> DB
```

Enforce least privilege on **both the deploy identity and runtime identity**, protect artifacts, restrict data-read permissions at the storage or data-service layer, and use multiple independent defense layers.

If a workload legitimately needs to read across all tenants, that account remains a sensitive asset requiring deeper review, infrastructure isolation, and stricter release-path controls. Never read the label `read-only` and conclude the permission is low risk: reading all sensitive data can still cause massive harm.

## 10. Secure-by-default principles and error handling

SoD must behave predictably when approvals, policy engines, or identity services are unavailable.

| Case | Typical fail-secure behavior | Mistake to avoid |
| --- | --- | --- |
| Release approval evidence not found | Do not deploy sensitive production changes | Treating missing evidence as approved |
| Artifact changed after approval | Require re-evaluation of artifact/scope | Reusing old approval for new code |
| Admission policy fails or cannot evaluate | Reject changes subject to mandatory policies, alert and troubleshoot | Turning off policies so the pipeline goes "green" |
| Request attaches role outside allowlist | Reject change or route to independent privilege workflow | Allowing the pipeline to self-elevate |
| Deploy account JIT privileges expire | Require a new grant per policy | Falling back to a long-lived admin token |
| IAM service disrupted | Do not execute unverified privilege changes | Allowing uncontrolled permission grants |
| Runtime active, release blocked | Continue serving in a known-safe state if appropriate | Halting all unrelated functions unnecessarily |
| Emergency incident handling needed | Use defined and audited emergency workflow | Permanently opening admin access for all engineers |

Blocking new deployments when security policies cannot be verified does not mean stopping all current traffic. The architecture should distinguish **security-state modification decisions** from **continuing to serve legitimate functionality**.

## 11. Break-glass and emergency changes must not erase SoD boundaries

During severe production incidents, waiting through the entire standard workflow may not be feasible. However, **break-glass** access paths must be pre-designed mechanisms, not a shared, perpetual `root` account.

An emergency mechanism must define:

1. **Activation criteria:** incident conditions, recovery goal, environment, and resource scope.
2. **Verified identity:** who activates it and who is authorized to request; avoid shared credentials with unknown owners.
3. **Scope and duration:** only necessary permissions, explicit expiration; means to revoke and verify revocation.
4. **Independent monitoring:** fire alerts to parties not directly executing, store trails resistant to tampering/deletion by the emergency account itself.
5. **Post-hoc review:** confirm relaxed permissions, ingress, roles, and configs have been revoked or converted into approved changes.
6. **Drills:** test that the emergency path still works when primary dependencies fail, without turning into a permanent bypass route.

When an emergency account covers both deploy and IAM, that is a **residual concentration risk** requiring dedicated management through least access, verifiability, alerts, and appropriate safeguards. Do not describe a system as having "absolute separation of duties" if such an overarching privilege path exists.

## 12. Threat scenarios to test before deployment

| Compromised or failing point | What might an attacker try? | Boundary to block or narrow | Verification evidence |
| --- | --- | --- | --- |
| CI/CD token leaked | Create IAM admin role, edit cluster RBAC | Deploy identity IAM lacks role create/edit rights | Test calling IAM/RBAC APIs is rejected |
| CI/CD token leaked | Deploy pod with privileged service account | Admission and workload identity policies | Request changing serviceAccount is blocked |
| Workflow editor | Skip tests, swap artifact post-approval | Branch/workflow protection, artifact-bound approval | Changing digest invalidates approval |
| Abusive reviewer | Self-approve own change | Verify independent actor, prevent self-approval | Test same identity proposing/approving is blocked |
| IAM operator compromised | Grant app access across all tenants | Scope approvals, limit IAM management permissions | Out-of-scope role attempt rejected/logged |
| Developer edits Helm overlay | Open network/secret mounts without touching policy files | Inspect final rendered manifest, admission | Non-compliant manifest config is blocked |
| Deploy account used off-hours | Use old credential to deploy without release | Token TTL, scope, and release checks | Expired token / invalid release rejected |
| Admin edits policy outside pipeline | Disable admission, raise roles, open ingress | Separate policy permissions, drift detection, and audit | Alerts and actual-state reconciliation |
| Runtime credential leaked | Read secrets or DB outside duties | Workload, network, and data boundaries | Unauthorized access test fails |
| Audit service fails | Change permissions without mandatory trail | Durable recording policy or reject sensitive action | Fault-injection test and handling outcome |

**Negative authorization tests** are especially critical: prove an identity **cannot** perform harmful out-of-duty actions, even when calling APIs directly instead of going through the admin UI.

### 12.1. Self-check for privilege bypass paths

Pick a specific pipeline token and answer:

- How many environments, services, namespaces, or cloud accounts can it deploy to?
- Can it choose or swap service accounts, roles, secrets, images, and entry commands?
- Can it edit policies protecting the pipeline itself or its workloads?
- Can it alter artifact sources, workflows, or approval criteria?
- Can it delete logs and backups to cover its tracks?
- If the token leaks, where can it be revoked and how long until effective access stops?

Perform the same check on the IAM provisioning identity: can that identity deploy code itself, edit workflows, alter admission, read the data plane, or delete audit trails?

## 13. Post-deployment drift: SoD must be verified continuously

A well-designed permission matrix can degrade over time:

- Pipeline granted temporary `admin` to fix an incident and never revoked.
- New service account attached to a `Deployment` without updating the permission model.
- RoleBinding modified directly in the cluster outside Git/IaC.
- Approval rule altered to allow self-approval or skip production review.
- Release token reused longer than necessary.
- Audit-read and audit-delete permissions merged into the same operations identity.

Therefore, reconcile three layers:

1. **Security baseline:** what are the invariants, e.g., deploy identity cannot modify its own IAM/RBAC rights?
2. **Desired state:** what permissions are currently approved in the repository/policy/secret manager?
3. **Actual state:** do live IAM/RBAC, role bindings, tokens, approval rules, and running workloads actually match?

Beyond comparing configs, inspect **effective privileges**: a service account without an admin role that can launch pods using admin credentials is still an escalation path. All elevated exceptions require an owner, expiration, and revocation evidence.

### 13.1. Recovering when drift is detected

If a pipeline is discovered holding out-of-scope admin rights, first evaluate whether credentials might have been used to create roles, modify workloads, change policies, or access data. Scope down permissions and invalidate credentials appropriately, investigate actions taken, and restore the system to an approved configuration.

Do not simply edit the role name in Git and call it done, because live IAM permissions, active tokens, running pods, secrets, and logs may still diverge from declarative configs. For abrupt changes, remediate under controlled steps so availability or data is not broken.

## 14. Sample Architecture Decision Record (ADR)

```text
ADR-026: Separate Deployment Privileges from Production IAM/RBAC Provisioning

Context:
- CI/CD deploys document-api and preview-worker.
- Workloads hold access to private documents across multiple tenants.
- If a pipeline token is compromised and can self-modify privileges, an attacker
  can expand scope from deployment to administrative control and data access.

Decision:
- Deploy identity may only update designated workloads.
- Do not grant permissions to create/edit IAM roles, RoleBindings, or admission
  policies to the deploy identity.
- Constrain workload service accounts/identities via policy at target APIs;
  block unauthorized identity swaps, secret mounts, and baseline violations.
- Privilege changes go through a separate request flow and independent approval.
- Releases bind to approved artifact digests, environments, and scopes.
- Deploy permissions and admin grants have bounded scope and duration.
- Deploy, privilege-grant, and policy-change events are written to an audit store
  that the deploy account cannot arbitrarily modify or delete.

Options considered:
- Grant one full-privilege role to the pipeline for both deployment and provisioning.

Why not chosen:
- A single pipeline token could both swap code and create new permissions,
  turning into a system-wide compromise point.

Trade-offs:
- Feature changes needing new permissions may require two coordinated flows.
- Requires operating admission/policy enforcement and drift monitoring.

Acceptance tests:
- Deploy identity cannot create/edit IAM/RBAC or policies.
- Deploy identity cannot attach out-of-scope privileged service accounts.
- Changing artifact after approval invalidates the release.
- Scoped IAM changes via the approved workflow continue to work.
- Drifted permissions can be detected and revoked.

Residual risks:
- Malicious code deployed to a workload can still abuse that workload's
  legitimate permissions; data, network, and artifact sources must be protected.
- Emergency accounts and highest-tier infrastructure admin rights require separate controls.
```

## 15. Lab exercise: checking SoD for a payment system

### Prompt

An enterprise operates a payment API and reconciliation service. Current state:

```text
Developer → Pull Request → CI/CD → Production
                                 ├─ Updates payment-api image
                                 ├─ Edits payment-api IAM role
                                 ├─ Edits Kubernetes RoleBinding
                                 └─ Changes audit policy if needed

CI/CD account: full production namespace access,
can attach any service account and edit IAM roles.

Release approver: the same developer who authored the change.
Deploy command: uses an overwritable image tag.
Special privileges: granted during an incident, no revocation expiration set.
```

**Requirements:**

1. Point out at least **four paths** by which a leaked pipeline token can lead to privilege changes, data access, or covering tracks.
2. Propose a responsibility assignment table for developer, release approver, deploy identity, and IAM operator.
3. Redraw the deployment flow, pinpointing exact check points for artifacts, approvals, privilege grants, and admission.
4. Explain why removing IAM-edit permissions while still allowing `serviceAccountName` changes is insufficient protection.
5. Propose a break-glass process with time limits, auditing, and revocation.
6. Write at least **three negative tests** and **one positive test** proving the design is both secure and deployable.

### Reference solution approach

Dangerous paths include direct IAM edits, changing RoleBindings, attaching workloads to high-privilege service accounts, deploying malicious code using runtime legitimate privileges, and disabling/altering audits. Mutable tags allow running artifacts that may not match the approved version.

The revised design should use two flows: reviewed and immutably identified release artifacts, deploy identity deploying only workloads within granted scope; IAM/RBAC changes via separate requests with independent approval and target API enforcement. Admission blocks attaching out-of-scope privileged identities and baseline-breaking workload configs. Audits for both flows are independently protected.

Example **negative tests**:

- Use deploy identity to call IAM role creation or RoleBinding edit APIs: must be rejected.
- Submit manifest switching `payment-api`'s service account to a privileged account: must be rejected by admission/policy.
- Change artifact digest after approval: cannot deploy with the old approval.

Example **positive test**: deploy a reviewed and approved `payment-api` version while preserving permitted workload identity and privileges; deployment succeeds, recording the exact artifact and change trail.

Tests should run in test environments or controlled workflows, verifying results **against the actual enforcement system**, not merely the pipeline notification page.

## 16. Architecture review checklist

- [ ] Actions classified: code proposal, review, release, deploy, privilege provisioning, policy modification, secret management, and audit.
- [ ] Deploy identity holds only permissions necessary for the exact workload, environment, and duration.
- [ ] Deploy identity cannot grant itself IAM/RBAC, edit policies protecting it, or delete audits.
- [ ] Checked **indirect** escalation paths via service accounts, workload-attached roles, images, pods, secrets, and networking.
- [ ] Workload runtime identity is also scoped by action, resource, and tenant.
- [ ] Production privilege changes go through a separate process with appropriate approvers and evidence.
- [ ] Approval rules prevent self-approval for high-risk actions; approver identity and authority are verified.
- [ ] Approval binds to artifact, scope, and environment; changing artifacts or permissions requires re-evaluation.
- [ ] Source, workflows, runners, secrets, and deploy environments are protected from unauthorized edits.
- [ ] Admission and target APIs enforce policies even when changes arrive via direct CLI calls.
- [ ] When policy/approval cannot be verified, sensitive changes fail securely (rejected).
- [ ] Logged, privilege/time-bounded, and post-hoc-reviewed break-glass path exists.
- [ ] Drift detection compares approved configuration against live IAM/RBAC and workloads.
- [ ] Ran negative authorization tests, service account swap tests, wrong-artifact deploy tests, and revocation tests.
- [ ] Residual risks, shared dependencies, and deploy-velocity trade-offs are recorded in an ADR.

## 17. Self-check questions

1. Why can a pipeline with deploy permissions but no `iam:CreateRole` permission still pose a privilege escalation risk?
2. Is naming deploy and IAM accounts differently enough to guarantee separation of duties?
3. What must happen if someone modifies an artifact after a release has already been approved?
4. Why is policy at admission/target APIs important even when CI already ran configuration checks?
5. What is the difference between permissions of the **deploy identity** and permissions of the **runtime identity**?
6. If a code author can edit the pipeline workflow to skip reviews, which SoD layer failed?
7. During an emergency, how can you enable recovery while keeping privileges scoped and retaining evidence?
8. What tests prove a deploy account **cannot** self-escalate privileges?

**Key takeaway:** **Separating deployment and privilege provisioning reduces the chance that one identity controls both running code and the boundaries protecting that code.** SoD must be enforced through effective privileges, risk-appropriate independent review, uniquely identified artifacts, enforcement at deployment points, least-privilege workloads, and checks for indirect escalation paths. Combined with secure defaults, defense in depth, fail-secure handling, and drift monitoring, an incident in CI/CD or an operations account is far less likely to escalate into full system compromise.
