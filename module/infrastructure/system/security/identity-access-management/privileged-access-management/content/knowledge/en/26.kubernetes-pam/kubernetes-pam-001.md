# Cluster-admin role

An engineer needs to view the logs of a Pod but is issued a kubeconfig with cluster-wide administrative privileges. A pipeline only deploys into a single namespace, yet its ServiceAccount is bound to `cluster-admin`. These two decisions make initial work move faster, but turn an operational mistake or a leaked credential into an incident that can affect many applications.

In Privileged Access Management (PAM), `cluster-admin` must be treated as a privilege with a broad blast radius. Good governance is not only knowing who holds a role with that name, but also identifying which paths grant them privileges, when they may use them, what additional privileges they can create, and how to revoke them after the task.

This lesson explains the meaning of `cluster-admin` in Kubernetes RBAC and how to govern this privilege according to least privilege, JIT/JEA, credential lifecycle, and audit evidence. The example manifests and commands below are for learning in an authorized environment; cluster names, namespaces, and groups are illustrative.

## 1. Learning objectives

After this lesson, you can:

- Distinguish ClusterRole, ClusterRoleBinding, RoleBinding, and the role named `cluster-admin`.
- Evaluate the effective administrative privileges of users, groups, and ServiceAccounts.
- Identify paths that achieve equivalent privileges even when the name `cluster-admin` does not appear.
- Design task-scoped permissions instead of granting cluster-wide administrative privileges.
- Bring temporary privilege elevation, credential protection, auditing, and revocation into a single workflow.
- Verify privileges with targeted checks and real requests, rather than looking at a single manifest.

## 2. Correctly understanding RBAC names and objects

`ClusterRole` is an object kind that describes permissions. `cluster-admin` is the name of a default ClusterRole with very broad permissions. Not every ClusterRole is an administrative privilege; a custom ClusterRole may only allow reading a few resource types.

A RoleBinding or ClusterRoleBinding associates a permission set with a subject such as a User, Group, or ServiceAccount. Therefore, a role definition alone does not tell you who is allowed to use that role.

According to Kubernetes documentation, a cluster-level binding to `cluster-admin` grants the ability to administer resources across the entire cluster; a RoleBinding applies permissions within the scope of the binding's namespace. RBAC is additive and has no deny rules to subtract permissions already received. [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The relationship can be read in this direction:

```text
Authenticated credential
         |
         v
Username, groups, or ServiceAccount
         |
         v
Bindings applying to the subject
         |
         v
Referenced roles
         |
         v
RBAC permissions on specific resources and scopes
```

### 2.1. Why inspect the binding?

Suppose two groups both reference a ClusterRole that reads Pods:

- Group A receives it via a RoleBinding in the `billing-prod` namespace.
- Group B receives it via a ClusterRoleBinding.

The permission definition is identical, but the applied scope is different. Thus, the statement "this group has a ClusterRole" is not enough to conclude whether the permissions are broad or narrow.

A RoleBinding does not turn a cluster-scoped resource into a namespaced resource. When analyzing permissions on Nodes, ClusterRoles, or other cluster-scoped objects, you must inspect the exact grant path for that resource type.

### 2.2. Names can be misleading

A role named `support-reader` can still contain broad permissions. A custom role not named `cluster-admin` can also grant wildcards across many APIs.

Conversely, a principal that does not appear directly in a binding can still receive permissions through a group provided by the authentication system.

You must inspect the contents, subjects, group sources, and scope. Do not classify based solely on role names, usernames, or a "read-only" label in internal documentation.

## 3. Blast radius of cluster-wide administrative privileges

Someone with broad API administrative permissions can impact multiple layers:

| Layer | Example impacts to consider |
| --- | --- |
| Workload | Change the image, command, Pod configuration, or objects that create Pods |
| Configuration data | Read or modify Secrets and ConfigMaps according to effective permissions |
| Authorization | Modify roles, bindings, ServiceAccounts, or delegation paths |
| Cluster operations | Affect cluster-scoped resources and multiple namespaces |
| Control mechanisms | Modify admission or controller configurations if corresponding permissions exist |
| Supply chain | Modify components that automatically deploy and maintain resources |
| Evidence | Affect log-collection components within the scope of control |

Not every action is guaranteed to succeed in every cluster. Admission configurations, permissions in external systems, and characteristics of managed Kubernetes services may impose additional limits.

What must be understood is that a broad privilege creates many impact options and many opportunities to create residual permissions. Therefore, the risk is not merely "being able to delete a Deployment."

### 3.1. Kubernetes permissions and cloud permissions are two different layers

Administering the Kubernetes API does not automatically mean owning the cloud account. Conversely, a cloud principal with cluster management or access-mapping permissions can create a path into Kubernetes.

When evaluating a cluster on the cloud, you must examine all of the following:

- Identities and permissions accessing the Kubernetes control plane.
- Cloud mechanisms mapping principals into the cluster.
- Permissions to modify cluster configuration or recover administrative paths.
- Workload identities linked to cloud systems.
- Permissions on nodes, storage, backups, and encryption keys.

A group without a direct ClusterRoleBinding does not prove it cannot obtain administrative privileges if it still controls another grant path.

### 3.2. In-container privileges are not the same concept

The `root` user inside a container is not another name for `cluster-admin`.

Risk depends on Pod configuration, mounts, workload identity, node access permissions, and other controls. A Pod not running as root can still be very sensitive if it holds a high-privilege ServiceAccount token. Likewise, a cluster administrator account should not be evaluated solely by the container user ID it creates.

PAM analysis must connect the API identity to execution capabilities and accessible data, rather than equating every concept of "admin."

## 4. Authentication, authorization, and admission

Three questions must be separated clearly:

1. **Authentication:** Which principal does the request belong to?
2. **Authorization:** Is that principal allowed to request the action on the corresponding resource?
3. **Admission and related checks:** Does the operation content satisfy the applicable conditions?

In Kubernetes, admission occurs after the request has been allowed at the authorization step. Therefore, an authorization allow decision does not guarantee that every change payload will be accepted. [Kubernetes authorization model](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

### 4.1. Do not use admission to justify overly broad permissions

An organization may have a policy blocking certain risky Pod configurations. That is not a reason to grant `cluster-admin` to every pipeline.

You must check who can modify the policy, bindings, controllers, or enforcement configuration of that control itself. A safeguard that the protected principal can disable on its own has clear limits.

### 4.2. A Forbidden error must be analyzed at the right layer

When a user encounters an error, determine:

- Was the credential authenticated?
- What are the actual username and groups?
- Are the target cluster and namespace correct?
- Which action and subresource are being checked?
- Which permission is missing for the legitimate task?
- Is there a policy or another mechanism causing the denial?

Do not react to every error by adding `cluster-admin`. A log-reading error might only need the appropriate permission for the log subresource; cluster-wide administrative privileges take away the opportunity to determine the true requirement.

## 5. Why must PAM also govern equivalent paths?

Searching for bindings referencing `cluster-admin` is a useful inventory step, but it is not enough.

A principal can have very strong capabilities through:

- A custom role containing many wildcards.
- The ability to assign or modify permissions beyond the intended scope.
- Impersonation permissions for a high-privilege principal.
- The ability to create workloads using a sensitive ServiceAccount.
- Permission to modify a controller running under a high-privilege identity.
- Write access to configuration sources that a privileged GitOps controller will apply.
- Permission to issue credentials or control authentication components through another path.

These are paths to analyze against the actual configuration, rather than claiming every permission in the list always leads to cluster-wide administration.

### 5.1. RBAC management permissions have anti-escalation checks, but remain sensitive

Kubernetes has checks when creating or modifying roles and bindings. Verbs such as `escalate` and `bind` relate to allowing those corresponding checks to be bypassed. Therefore, you must examine both permissions to manipulate RBAC objects and special verbs granted; do not conclude that merely creating a RoleBinding always allows binding any arbitrary permission. [Role and binding creation limits](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#privilege-escalation-prevention-and-bootstrapping).

For PAM, delegation permission is a form of privilege. When granted to an automated system, you must determine which roles it may assign, to which subjects, in which scope, and under which approval evidence.

### 5.2. The system:masters group requires separate evaluation

Kubernetes warns that members of `system:masters` can bypass RBAC checks; removing a RoleBinding or ClusterRoleBinding does not revoke that capability. Do not treat this group merely as an ordinary group bound to a broad role. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Therefore, do not place ordinary users or operational credentials into this group for convenience. If it exists in a bootstrap or recovery path, you must protect the credential and understand the mechanism to terminate its usability.

### 5.3. Controllers and GitOps

If a controller has very broad permissions, someone allowed to modify configurations trusted by the controller can cause the controller to make changes on their behalf.

You must check the source repository, applied branch, who is allowed to modify manifests, review mechanisms, and controller scope. Permission to merge into an administrative directory can be as critical as a direct binding.

When revoking a grant, you must also inspect the declarative source. A binding deleted manually can be recreated by the controller if the desired state still contains it.

## 6. Inventorying effective permissions

A privilege inventory should trace from a person or workload to all relevant grant paths.

### 6.1. Information to record

| Component | Content to identify |
| --- | --- |
| Cluster | Stable identifier, environment, owner |
| Principal | User, group, ServiceAccount, or other administrative identity |
| Authentication source | IdP, workload credential, certificate, or configured mechanism |
| Binding | Name, kind, namespace if applicable, and subjects |
| Role | Permission contents and configuration management source |
| Purpose | Task requiring the permission, accountable person |
| Lifecycle | Standing or temporary, expiration and revocation mechanism |
| Evidence | Grant record, verification, usage audit |

Do not store tokens, private keys, or kubeconfigs containing credentials in the inventory table just to link identities.

### 6.2. Some read commands for inspection

The following commands are examples for someone with inventory permissions in the `lab-pam` learning environment:

```bash
kubectl --context=lab-pam get clusterrole cluster-admin -o yaml
kubectl --context=lab-pam get clusterrolebindings -o yaml
kubectl --context=lab-pam get rolebindings --all-namespaces -o yaml
```

They help read the RBAC configuration present. The results still need to be correlated with actual groups, custom roles, GitOps sources, and authentication mechanisms.

Do not post all inventory results in public channels. Group names, principals, and permission structures can also be sensitive internal information.

### 6.3. Do not edit default roles to address a single grant

If the issue is that a group is granted overly broad access, you must inspect that group's exact binding or grant source. Editing the `cluster-admin` definition can affect many principals and is not the standard way to restrict a single person.

Default objects also have Kubernetes-specific management behavior. Changes must be evaluated together with cluster configuration, rather than treating them as an internal policy editable at will.

## 7. Designing job-scoped permissions

Before choosing a role, write the task as a concrete sentence:

> The on-call engineer needs to view Pod status and logs for the billing application in the billing-prod namespace to handle an incident.

That sentence does not require managing Nodes, other applications' Secrets, admission, or cluster-wide RBAC.

A way to decompose this:

| Task | Permission scope to start designing |
| --- | --- |
| Observe application health | Read necessary objects and logs in the assigned namespace |
| Modify deployments | Modify assigned workloads with corresponding deployment constraints |
| Adjust replica counts | Permissions suited to scaling operations, not default full Pod-editing permissions |
| Handle application networking | Necessary networking resources within the application scope |
| Administer cluster components | Cluster-level permissions for the platform team per approved tasks |
| Recover authorization configuration | Sensitive administrative path with separate controls and evidence |

The table is only a starting point. For example, permission to modify a workload may allow choosing an image, identity, or mount; you must evaluate data accessibility and the workload's privileges after the change.

JEA in this context means providing just enough administrative capability. Not only reducing policy line count, but reducing the actual actions and scope that can be impacted.

### 7.1. Example of observation permissions in one namespace

The manifest below describes a dedicated role for learning purposes, with the `team:billing:observe` group properly mapped by the authentication system:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: billing-observer
  namespace: billing-prod
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: billing-observer-team
  namespace: billing-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: billing-observer
subjects:
  - apiGroup: rbac.authorization.k8s.io
    kind: Group
    name: team:billing:observe
```

This example does not grant extra permissions to read Secrets, open a shell inside a Pod, or modify bindings. That does not mean a subject who already has broad permissions from elsewhere will be restricted by this role.

Logs and Pod information can still contain sensitive data. When granting read permissions, you must classify the content and limit recipients appropriately, rather than equating "read-only" with "risk-free."

### 7.2. Namespaces do not replace the full isolation model

A namespace is an important management scope, but you must inspect access paths through ServiceAccounts, workloads, controllers, shared resources, and cluster-level permissions.

If multiple mutually untrusted tenants exist, broader isolation requirements must be evaluated. Do not use a narrow RoleBinding as the sole evidence that all data and execution paths between tenants have been separated.

## 8. Separating human and workload permissions

### 8.1. Users need accountable identities

Avoid distributing a shared administrative kubeconfig to the entire team. When multiple people use the same principal, API audits struggle to distinguish the actor without a reliable supplementary correlation mechanism.

Prefer individual identities through a managed authentication mechanism. PAM must link the requester, approval, duration, and actual activity.

A kubeconfig is an access configuration that can contain or reference credentials. A filename `read-only.yaml` does not prove the permissions inside; nor should that file be treated as harmless documentation that can be shared freely.

### 8.2. Purpose-built ServiceAccounts

A billing deployment pipeline does not need to use the cluster administrator's emergency identity. Use a dedicated principal so it can be scoped and revoked per job.

Kubernetes supports time-bound ServiceAccount tokens and mechanisms for projecting tokens into Pods; long-lived tokens carry risk if leaked. Choose the mechanism suited to the workload instead of copying a long-lived administrative token into CI. [ServiceAccount identities](https://kubernetes.io/docs/concepts/security/service-accounts/).

A short-lived credential does not turn an overly broad permission into least privilege. While valid, the token can still perform any action granted to the principal.

### 8.3. The role of a vault

A vault or secret store can protect credentials, control checkouts, and support lifecycle management. However, storing a `cluster-admin` credential in a vault does not automatically narrow its permissions.

You need to know who can retrieve the credential, who can modify vault policies, where the secret is delivered, and whether the recipient can create other credentials or bindings during the session. Both the storage location and the execution permissions on the cluster must be governed.

## 9. When is cluster-admin actually needed?

There are cluster administration tasks that cannot be completed with namespace operational permissions. For example, recovering a cluster-level RBAC configuration or handling a broad-scope platform component may require high administrative privileges.

The grant decision should answer:

1. What is the specific action?
2. Why are current permissions insufficient?
3. Can a narrower functional role satisfy it?
4. Which clusters and resources are impacted?
5. Who executes, who approves, and for what duration?
6. How are permissions verified and terminated?

There is no need to turn every task into a new role if management overhead outweighs the benefit. However, choosing a broad permission must be justified by the task and blast radius, not by the convenience of an existing kubeconfig.

### 9.1. Separating daily work from cluster administration

Platform team members can still use low-privilege identities for routine observation and elevate privileges when performing cluster tasks.

This reduces the risk that a mistyped-context command or an unreviewed script immediately runs with full privileges. Administrators should not have to keep every terminal in an elevated state for normal work.

### 9.2. Tools for executing narrow tasks

A routine task can be exposed through a narrow administrative tool, such as requesting an adjustment to a validated parameter or triggering a defined recovery workflow.

In that case, the tool's backend is still a privileged principal. You must authenticate the requester, validate scope on the server side, and prevent clients from passing arbitrary manifests or commands that turn a narrow function into general administrative control.

The tool must also emit audits linking the requester to the executing principal. Simply logging "the controller modified the resource" is not enough to know who initiated it.

## 10. JIT provisioning with a clear lifecycle

A reference flow:

```text
Requester
     |
     v
Verify task, cluster, and scope
     |
     v
Approve based on impact level
     |
     v
Issue appropriate grant or binding
     |
     v
Monitor usage within window
     |
     v
Revoke and verify remaining permissions
```

Information to attach to a request includes the receiving subject, cluster, permission set, reason, change or incident record, start time, and expiration time.

A ticket ID is only a reference. The server or an authorized person must verify approval status and scope, rather than trusting an `approved: true` field sent by the client.

### 10.1. Standard bindings do not automatically get a TTL just by adding annotations

The standard ClusterRoleBinding schema has metadata, roleRef, and subjects; a self-defined annotation for an expiration time does not create a revocation mechanism. For permissions to expire, a component must enforce the lifecycle and verify actual revocation. [ClusterRoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-binding-v1/).

The following example is only **illustrative metadata**, not a complete grant:

```yaml
metadata:
  annotations:
    access.example.org/request-id: "INC-example-318"
    access.example.org/expires-at: "2026-01-12T04:00:00Z"
```

Without a corresponding controller or management mechanism, this timestamp is just data. Do not report that permissions expire automatically without verifying that behavior.

### 10.2. The provisioning component is also privileged

A broker allowed to grant high privileges can become a major point of impact. You must protect the broker's identity, inputs, approval sources, and permissions to modify configuration.

Do not assume a simple RBAC policy can restrict every field inside a binding, such as the exact subjects allowed to be added. If the design requires constraining request contents, an appropriate enforcement layer must exist and be tested.

You must monitor expired grants that have not been revoked, controller failures, and declarative configurations that could recreate grants. A periodic job is not enough if nobody detects when it stops running.

### 10.3. Credential lifetime and permission lifetime differ

The credential authenticating a principal and the binding granting permissions to that principal are two separate parts.

An unexpired token may no longer hold old permissions if the grant path has been properly removed. Conversely, an existing binding can grant permissions again when the subject obtains a new credential or rejoins the corresponding group.

JIT design must manage both lifecycles, plus any sessions or credentials created while elevated privileges were held.

## 11. Verifying permissions with can-i and real requests

`kubectl auth can-i` helps check an action within the request context. Impersonation options require corresponding impersonation permissions; testing under another name does not prove that person's login chain works properly. [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Example checking the current subject in a learning environment:

```bash
kubectl --context=lab-pam auth can-i list pods --namespace=billing-prod
kubectl --context=lab-pam auth can-i get pods --subresource=log --namespace=billing-prod
kubectl --context=lab-pam auth can-i get secrets --namespace=billing-prod
kubectl --context=lab-pam auth can-i create clusterrolebindings.rbac.authorization.k8s.io
```

In the observer design above, the first two checks are expected to be allowed; the last two are expected to be denied **if the principal has no additional permissions from another path**.

### 11.1. Check each critical action

Do not ask one overly broad question and assume you understand all permissions.

Build a task-based checklist:

- Can it read the necessary resources?
- Can it cross into other namespaces?
- Can it read Secrets?
- Does it have permissions on sensitive subresources?
- Can it modify roles, bindings, or cluster-scoped objects?
- Can it create or modify workloads using a stronger identity?

Authorization check results do not replace testing appropriate behavior in an authorized environment. A request may still be rejected by admission; a multi-step operation may require more APIs than expected.

### 11.2. Also verify authentication

Impersonating a subject in tests can be useful for administrators, but it must accurately reflect the applicable groups and context.

A test using a username without the groups provided by a real token may produce results different from actual operation. Conversely, manually adding a privileged group to a test does not prove the person actually belongs to that group.

Critical cases must be tested through the real login path. Do not grant users extra impersonation permissions just so they can run a test written for administrators.

### 11.3. Keep cluster and context accurate

Specifying a context in tests reduces confusion, but the context name is still a client-side configuration. Operators must know which target it points to and which principal it uses.

Do not verify by printing raw credentials. Do not copy configuration output containing tokens or private keys into test records.

## 12. Revoking permissions: what must be considered?

A high-privilege session can create things that persist after the initial binding is removed.

### 12.1. Direct and indirect permissions

When ending a task:

- Remove or end the temporary grant at the proper management source.
- Cross-check other bindings for the principal and groups.
- Check changes to related roles or groups.
- Review newly created principals, credentials, and delegation paths.
- Verify that GitOps configurations do not unintentionally restore the grant.
- Retest critical actions under the appropriate identity and context.

A new low-privilege role does not subtract permissions from an existing high-privilege role. If a person still belongs to a privileged group, deleting a binding bearing their individual name may not have the intended effect.

### 12.2. Existing credentials and sessions

Authentication mechanisms have different expiration and revocation behaviors. Disabling an account in the IdP should not be taken as proof that all issued credentials immediately become unusable.

You need to know which credentials are in use, where they are verified, their lifetimes, and response steps upon compromise. For private keys or credentials with special access capabilities, there must be a response plan aligned with actual cluster mechanisms.

Do not assume Kubernetes has a User object that, once deleted, resolves every authentication mechanism.

### 12.3. Already-started connections and jobs

A newly denied authorization request does not prove every open connection or created task has stopped.

You must consider interactive sessions, watch streams, processes inside workloads, and jobs triggered during the privileged window. Terminating these activities must be designed and verified according to actual mechanisms, rather than inferred solely from removing a binding.

### 12.4. Residuals on the cluster and external systems

High privileges can copy Secrets, change images, modify controllers, or issue credentials for other systems. Revoking Kubernetes permissions does not pull back a Secret that was already read or automatically revert a change already made.

If abuse is suspected, handle the data, workloads, related identities, and evidence. Do not end an investigation solely because the original principal no longer holds `cluster-admin`.

## 13. Auditing and usage evidence

An evidence chain must connect:

```text
Requesting person / workload
  → approval and grant
  → API identity
  → operations on objects
  → outcome
  → revocation and post-review
```

Kubernetes auditing has different recording levels; request metadata differs from recording full request or response bodies. Choose an appropriate scope, especially when operations may involve Secrets or sensitive data. [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 13.1. Activities to watch closely

Important signals may include:

- Creating or modifying bindings to broad administrative permissions.
- Modifying the contents of high-privilege roles.
- Granting permissions to groups or ServiceAccounts outside their intended purpose.
- Creating credentials or principals during an administrative session.
- Using impersonation outside an approved workflow.
- Reading sensitive data or unusually impacting multiple namespaces.
- Modifying controllers, admission, or evidence-collection components.
- Using recovery credentials outside a confirmed incident.

Signals must be reconciled against legitimate work. An administrator handling an incident may perform many operations; the task is to verify scope and accountability, not merely count requests.

### 13.2. Protecting evidence

A collector running inside a cluster may be affected by cluster administrators. Evaluate the path delivering audits to storage, permissions at the destination, and the ability to alter collection configuration.

Separating administrative domains or evidence custody can help reduce a principal's ability to hide all activity. The degree of separation must consider cloud permissions, storage repositories, encryption keys, and high-level accounts.

Do not describe the API audit as a complete record of every command run inside a container. Observing execution activity requires layers suited to the goal while controlling sensitive data that may appear in logs.

### 13.3. Linking with PAM

PAM records should record the cluster, receiving principal, role or grant, approver, duration, and revocation evidence.

If a broker performs changes using its ServiceAccount, a link to the initiator must be stored. An audit showing only the broker's identity without linking evidence weakens accountability.

## 14. Recovery privileges and break-glass

A recovery path may require high administrative privileges when RBAC itself or normal access gateways fail.

The design must answer:

- Under which situations is it activated?
- Where do the identity and credential reside?
- Does it depend on the failing system?
- Who receives permissions and who supervises?
- Which recovery operations are allowed?
- How is evidence recorded and custody restored?

Do not use recovery credentials for daily deployments. If a credential has special capabilities, such as passing through a path that cannot be revoked solely by bindings, that limitation must be explicitly documented in the custody and response plan.

Periodically test recovery capability using authorized scenarios. Being able to log in is not enough; confirm you can perform representative recovery tasks and terminate permissions as designed.

## 15. Practical scenario: deployment pipeline with cluster-wide privileges

An enterprise has three namespaces: billing, inventory, and platform. The billing pipeline uses a ServiceAccount bound to `cluster-admin` because deployment manifests previously encountered Forbidden errors.

### 15.1. Analyzing real requirements

The pipeline's task is to update billing workloads according to reviewed configurations. List the exact resource types, actions, and namespaces the workflow uses.

Distinguish between:

- Routine application deployment.
- Installing or modifying cluster-level components.
- Creating identities and granting permissions for workloads.
- Administering namespaces or shared policies.

If an application deployment also modifies cluster-level RBAC, evaluate separation of duties. Do not retain cluster-wide privileges for a pipeline just because an administrative file was once placed in the same directory.

### 15.2. Alternative design

You can use a dedicated deployment principal for billing, grant only the permissions genuinely needed in the corresponding scope, and control workload contents.

Platform resources are governed by a separate change path. Permissions to modify repositories, CI secrets, and runner configurations must also be reviewed because they affect the deployment principal.

When modifying manifests, check the ability to use other ServiceAccounts, data mounts, and image impact. A role that only edits Deployments still needs to be evaluated based on what those Deployments can create.

### 15.3. Verified transition

1. Document current permission paths and credentials.
2. Create a new permission design based on identified tasks.
3. Test deployment in an authorized environment and on authorized resources.
4. Verify that out-of-scope actions are denied.
5. Update source configurations so old permissions are not recreated.
6. Revoke broad bindings and handle credentials as needed.
7. Monitor denials, failed tasks, and signs of residual permissions.

There is no need to copy the `cluster-admin` credential to the new runner to test the narrow role. Keep the test context and change-management context separate so results are meaningful.

## 16. Acceptance test suite

| Scenario | What must be proven |
| --- | --- |
| Observer reads Pods and logs in the right namespace | Completes legitimate task |
| Observer reads Secrets or opens a shell | Has no permissions beyond design |
| User switches target namespace or cluster | Does not carry permissions over to ungranted scopes |
| Subject receives an extra binding via a group | Inventory detects additive permissions |
| Custom role has a wildcard added | Change is identified and evaluated |
| RBAC manager attempts to exceed delegation scope | Control mechanism works properly |
| Pipeline selects a sensitive ServiceAccount | Design constraints prevent or control the behavior |
| User edits GitOps source of a powerful controller | Permissions on configuration sources are governed accordingly |
| JIT grant expires | Revocation mechanism actually runs and leaves evidence |
| Revocation controller fails | Detection, handling, and known risk limits exist |
| Binding removed while declarative source still has grant | Prevents unintended recreation of permissions |
| Session or task opened before revocation | Handled according to designed termination mechanism |
| Recovery credential holder uses it outside an incident | Signals and investigation workflow exist |
| Administrator modifies audit pipeline | Appropriate controls and evidence exist |
| Post-review after high-privilege usage | Detects residual bindings, credentials, or workloads |

Tests must align with assigned permissions. Use a learning environment or test resources for impactful actions. There is no need to delete real objects or read real Secrets to prove an authorization design.

## 17. Self-applied exercise

You inherit a cluster with the following conditions:

- The support group is bound to `cluster-admin` to view logs.
- The billing pipeline shares a kubeconfig with administrators.
- A GitOps controller has high privileges, yet many people can modify its repository.
- Temporary grants carry an expiration annotation without a revocation component.
- Operations only checks permissions using assumed usernames, without testing the real login path.

Create a remediation plan:

1. Map paths from humans and workloads to effective permissions.
2. Identify which tasks need namespace permissions and which need cluster-level permissions.
3. Separate identities, credentials, and permissions by purpose.
4. Design temporary privilege grants with a verifiable revocation mechanism.
5. Specify positive tests and requests that must be denied.
6. Identify evidence to link the initiator to API execution.
7. Point out residuals to check after an elevated-privilege session.

A good answer explains where permissions come from and where they are enforced. Simply renaming a role or storing a kubeconfig in a vault does not fully solve the problem.

## 18. Completion criteria

`cluster-admin` governance meets its objective when you can demonstrate:

- Understanding roles, bindings, subjects, and scope rather than merely searching for a permission name.
- Inventorying direct permissions as well as groups, controllers, GitOps, and external management paths.
- Routine permissions designed around tasks and required data access.
- Humans and workloads using identities and credentials with clear ownership.
- High administrative privileges granted only with justification, scope, and an appropriate lifecycle.
- JIT enforcing time limits, detecting failures, and verifying revocation.
- Audits linking requests, principals, operations, outcomes, and permission closure.
- Recovery paths safeguarded, rehearsed, and separated from routine operations.
- End-of-session checks covering permissions, credentials, connections, and residual changes.

`cluster-admin` is a major administrative capability of Kubernetes. Bringing it under PAM means making clear who can use that capability, for what task, in what scope, and what evidence shows that the privilege has ended. That is the foundation for maintaining cluster operability while reducing impact when humans, workloads, or credentials encounter an incident.
