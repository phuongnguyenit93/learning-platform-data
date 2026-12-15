# Namespace admin role

## Lesson objectives

After this lesson, you can:

- Distinguish Role, ClusterRole, RoleBinding, and ClusterRoleBinding when granting permissions in a namespace.
- Explain namespace administrative privileges and the limits that cannot be inferred solely from a role name.
- Identify risks from modifying workloads, reading Secrets, using ServiceAccounts, and further delegating permissions.
- Choose between an admin role and a role serving a specific task.
- Design temporary privilege grants, verify effective permissions, revoke access, and retain evidence.

## 1. Namespace admin is an administrative scope

A **namespace admin role** is a permission set allowing an identity to manage resources within a namespace. Kubernetes has a default ClusterRole named **admin**, though organizations can also build custom roles for specific administrative needs.

Distinguish the business term "namespace administration" from a specific RBAC object. A custom role named namespace-admin has no inherent permissions beyond its declared rules and any other permissions already granted to the identity.

For example, the Payments team manages workloads in the payments-prod namespace. They need to deploy, check health, and troubleshoot applications. That does not automatically create a need to administer nodes, grant cluster-wide permissions, or access another team's namespace.

### 1.1. A namespace is not an absolute boundary

Namespaces help organize and scope many API resources. They do not automatically provide complete network, runtime, data, or external-identity isolation.

A PAM design must evaluate all of the following:

- Direct permissions on the Kubernetes API.
- The ability to modify workloads to use other permissions or data.
- Which ServiceAccounts workloads can use.
- Cloud or external-service credentials workloads can obtain.
- Applied admission, runtime, and network controls.

The name "namespace admin" only describes the starting point of privilege analysis; consequences can extend beyond initial API operations.

### 1.2. Distinguishing scope from trust level

Someone with broad permissions in a namespace holding sensitive applications must be trusted proportionally to the data and identities there. Do not place components with vastly different trust levels into the same namespace and then rely solely on a smaller role to claim they are fully isolated.

## 2. Four RBAC objects to understand

| Object | Role in design |
|---|---|
| Role | Holds permission rules within a single namespace |
| ClusterRole | Holds rules that can be reused or applied at cluster scope depending on the binding |
| RoleBinding | Binds subjects to a same-namespace Role or a ClusterRole, granting permissions in the binding's namespace |
| ClusterRoleBinding | Binds subjects to a ClusterRole across the entire cluster |

**A ClusterRole does not mean every usage grants cluster-wide permissions.** How it is bound determines the corresponding grant scope.

For example, a RoleBinding in payments-prod referencing the ClusterRole admin grants permissions in payments-prod. Using a ClusterRoleBinding for the same ClusterRole yields a much broader scope.

RBAC is an additive permission model, with no deny rules to subtract permissions granted by another binding. [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 2.1. Binding namespace differs from subject namespace

A ServiceAccount has its own identifying namespace. The namespace field in a subject identifies which ServiceAccount it is, not a scope limit on the binding's permissions.

Therefore, a ServiceAccount in an operational tools namespace can be granted permissions in payments-prod via a RoleBinding in payments-prod. If granted via a ClusterRoleBinding, the ServiceAccount belonging to one namespace does not narrow permissions down to that namespace.

When reviewing manifests, read the binding kind, metadata.namespace, roleRef, and subjects together.

### 2.2. An identity can receive permissions through multiple paths

Sources to inventory include direct bindings, identity groups, ServiceAccounts, cluster-platform management permissions, and other configured authorization mechanisms.

Deleting one RoleBinding only removes one grant path. It does not prove the identity lost permissions if other bindings or group memberships remain.

## 3. What does the default ClusterRole admin mean?

The ClusterRole admin is designed to grant namespace administration through a RoleBinding. By default documentation, it grants read/write access to most namespaced resources and management of Roles and RoleBindings; it does not include write access to ResourceQuotas or the Namespace itself as full-spectrum administration. Default roles can also receive additional rules via aggregation. [User-facing roles description](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#user-facing-roles).

Do not memorize a resource list and assume it holds across every cluster. Inspect the Kubernetes version, actual rules, extensions, aggregation, and organization-applied changes.

### 3.1. admin differs from cluster-admin

Both names contain "admin" but serve different purposes. Do not use cluster-admin instead of designing namespace scope merely because it is easy to configure.

A grant decision must specify:

- Role kind and role name.
- Actual rules at the time of approval.
- Binding kind.
- Target namespace and cluster.
- Other permissions held by the subject.
- Controls outside RBAC.

### 3.2. Lacking direct cluster permissions can still cause major impact

Permission to modify production workloads can alter running code and how workloads use data. Thus, "no node administration" does not mean "not dangerous."

PAM must evaluate impact on resources, not just count cluster-scoped permissions.

## 4. Example of granting admin in one namespace

The following manifest illustrates a broad grant decision for a group in a defined namespace. Use only when the group is authorized to administer this scope and related safeguards have been reviewed.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-namespace-administrators
  namespace: payments-prod
subjects:
  - kind: Group
    name: team-payments-namespace-admins
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: admin
  apiGroup: rbac.authorization.k8s.io
~~~

The group name is only an example. The authentication system must actually supply that group identifier; creating a RoleBinding does not create the group or its members.

Manifest analysis:

1. RoleBinding is a namespaced object.
2. payments-prod is where permissions are granted.
3. The subject is a group recognized by the authentication system.
4. roleRef references the existing ClusterRole admin.
5. Actual rules come from the role, not from the RoleBinding's name.

The RoleBinding schema has subjects and roleRef; roleRef cannot be changed to another role through a normal update. When changing the referenced role, an appropriate binding-replacement plan is needed. [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

This manifest has no built-in expiration and does not represent an approval workflow. Those are additional responsibilities of the PAM layer or privilege management system.

## 5. When should a narrower role be used?

If the need is only to update one Deployment and view Pod status, granting admin may be broader than necessary.

A task-specific role can separate:

- Status-viewing permissions.
- Permissions to modify a set of workloads.
- Log-reading permissions.
- Container interaction permissions.
- Secret access permissions.
- Permissions to delegate privileges to others.

### 5.1. Example role to update one Deployment

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-api-config-updater
  namespace: payments-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["payments-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-api-change-operators
  namespace: payments-prod
subjects:
  - kind: Group
    name: team-payments-change-operators
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: payments-api-config-updater
  apiGroup: rbac.authorization.k8s.io
~~~

This is a lesson-built example illustrating scoping by resource and object name. It is not a complete security policy for every application.

Rules use API groups, resources, verbs, and resourceNames; the Role schema describes those fields. [Role API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-v1/).

### 5.2. Deployment-editing permission is still very sensitive

The role above does not restrict editing to a single configuration field. Anyone permitted to update the Deployment can change many parts of the object allowed by the API and admission, including the Pod template.

Therefore, restricting the Deployment name is not equivalent to allowing only one approved configuration variable to change. If the task should only modify certain fields, an appropriate checking mechanism is needed, such as a specialized workflow or an independently managed admission policy.

This is why you cannot measure risk simply by counting resources in a role.

### 5.3. Do not add wildcards to fix every Forbidden error

When permissions are missing, identify the exact resource, subresource, API group, and verb of the request. Then decide whether that permission is necessary.

Adding an asterisk for all resources and verbs may solve an immediate error, but it expands both current permissions and access to resources added in the future.

## 6. Privilege expansion paths to evaluate

### 6.1. Permission to create or modify workloads

Someone modifying workloads can affect data, configuration, and the identity used by the workload. If allowed to create arbitrary Pods, they can reach many resources in the same namespace or the permissions of any ServiceAccount the Pod is permitted to use.

Kubernetes warns that namespaces do not create a strong trust boundary between objects when a principal can broadly create workloads. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

The PAM design implication is that indirect permissions must be reviewed, not just direct operator API requests.

### 6.2. Secrets are not only exposed via get

Secret read permissions must be evaluated alongside list, watch, and the ability to make workloads use Secrets. Someone without direct read permissions can still access values through a workload if they control how the workload uses the secret.

Kubernetes documentation emphasizes the danger of Pod-creation permissions combined with Secrets. [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Do not place system-wide administrative credentials into a namespace where a team is only permitted narrow application administration. If they can make a workload use that credential, the intended boundary can be broken.

### 6.3. Powerful ServiceAccounts in the same namespace

A ServiceAccount is an identity for workloads or automation. It can hold Kubernetes permissions and, in some integrated architectures, permissions to systems outside the cluster. [ServiceAccount documentation](https://kubernetes.io/docs/concepts/security/service-accounts/).

When reviewing namespace admin, ask:

- Which ServiceAccounts exist in the namespace?
- Where is each ServiceAccount granted permissions?
- Who can select or change the identity for workloads?
- Are there links to cloud credentials or identities?
- Which systems control these relationships?

Do not let a powerful ServiceAccount become a bypass path missed by user inventories.

### 6.4. Roles and RoleBindings can create residual permissions

Someone holding temporary admin may be able to re-grant permissions they are authorized to delegate to another identity in the namespace.

Kubernetes has anti-escalation checks when creating or modifying roles and bindings, but those checks do not prohibit delegating permissions the creator already possesses. Special verbs bind and escalate must also be managed separately. [Privilege escalation controls in RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#privilege-escalation-prevention-and-bootstrapping).

Therefore, granting admin via JIT and simply deleting the initial binding is insufficient if the user created another valid grant path.

### 6.5. Controllers and extension resources

A namespace may contain custom resources processed by controllers with strong permissions. Evaluate the impact of creating or modifying custom resources rather than relying on an API name that looks harmless.

Example design questions: does the controller accept an out-of-namespace resource reference? Who is allowed to edit templates or deployment targets? What conditions are verified on the backend?

Do not assume every controller is vulnerable. The goal is to identify where namespace admin privileges can impact a more broadly authorized component.

## 7. RBAC must coordinate with admission and platform controls

RBAC primarily decides whether a principal may perform a verb on a resource within a scope. It does not replace all checks on Pod contents or configuration consequences.

### 7.1. Pod Security Admission

Pod Security Admission has enforce, audit, and warn modes. Enforce can reject violating Pods; audit and warn do not stop that Pod simply because of a warning or audit annotation. [Pod Security Admission documentation](https://kubernetes.io/docs/concepts/security/pod-security-admission/).

Identify the actual policy and exemptions. Do not call a namespace protected just because it carries a warn label.

### 7.2. Protecting the guardrails' own configuration

If the person meant to be restricted can change admission configurations, exemptions, or protective controllers, the guardrail may fail to meet its goal.

Separate application operators from those managing platform controls proportional to risk. Check permissions to edit Namespace objects from all sources, not just a single RoleBinding.

### 7.3. Network, resources, and runtime are different layers

Traffic controls, resource limits, storage, and runtime isolation address different risk groups. They do not neutralize a leaked privileged credential by themselves.

When evaluating namespace admin, document which layer enforces each limit and who can change it. That is more useful than a generic statement like "the namespace is isolated."

## 8. Checking effective permissions before and after granting

The commands below are verification examples in an authorized environment. Do not make cluster changes solely to illustrate the lesson.

### 8.1. Checking with real identities

~~~sh
kubectl --context=training-cluster auth can-i patch deployments.apps/payments-api -n payments-prod
kubectl --context=training-cluster auth can-i list secrets -n payments-prod
kubectl --context=training-cluster auth can-i get nodes
kubectl --context=training-cluster auth can-i list pods -n another-team
~~~

Replace context and namespace with approved test targets. Results depend on all existing permissions, not just the manifests in this lesson.

With the narrow role in section 5, the expectation is that only the designed task is allowed. If a broad check still returns yes, find the source granting extra permissions.

### 8.2. Subresource checks and tool limits

Subresources can be checked when the tool version supports the corresponding syntax:

~~~sh
kubectl --context=training-cluster auth can-i get pods --subresource=log -n payments-prod
kubectl --context=training-cluster auth can-i create pods --subresource=exec -n payments-prod
~~~

A single check only evaluates the described request; it does not prove every client flow uses the same verb. Cross-check actual requests when diagnosing a specific operation.

kubectl auth can-i supports permission checks and impersonation options. Using impersonation requires appropriate authority; supply exact identity and groups when simulating a context. [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Do not grant broad impersonation permissions to an entire team just for testing convenience.

### 8.3. A yes result does not prove the operation will complete

Being authorized does not guarantee the object exists, inputs are valid, admission accepts it, quota suffices, or controllers succeed.

Evidence should be separated into:

- Allowed to call the API.
- API accepts the change under relevant checks.
- System reaches the desired business state.

Do not use can-i as sole evidence for all three.

## 9. Designing JIT for namespace admin

### 9.1. RoleBindings do not have built-in expiration clocks

Standard RoleBindings do not provide an expiration field to auto-revoke on a business schedule. If an organization attaches annotations like expires-at, the annotation only has operational meaning when a trusted component enforces it.

Do not confuse token expiration with permission expiration. A valid token can receive different permissions; an expired token can be refreshed if the grant path remains open.

### 9.2. Choosing a model suited to the task

Design options include:

- Granting a narrow task role during a change window.
- Activating a temporary group or access capability through the identity system.
- Creating a request-specific binding via a privilege management controller.
- Granting access through a broker with verified identity and limits.

These are architectural options, not default RBAC JIT features. Every model must prove when granting, extending, and revoking take effect.

### 9.3. Protecting the grantor

A privilege-granting controller is a privileged asset. Restrict which clusters, namespaces, and target roles it can manage, and who can change its configuration.

If the grantee can modify the request, change the expiration, or disable cleanup, a "temporary" label holds no control value.

### 9.4. Temporary privileges need a practical end state

A runbook must specify:

1. Conditions preventing new grants or renewals.
2. How the granting binding or group is handled.
3. How new API requests are verified.
4. Interactive sessions requiring handling.
5. Credentials, workloads, and permissions created during the window.
6. Exceptions requiring ongoing tracking.

If granting the admin role, there must be a plan to reconcile spawned bindings or access paths. For tasks that do not need authorization management, roles without RBAC-management capabilities are usually easier to control.

## 10. Reference workflow for a single grant

### Step 1: Lock identity and target

Record the individual identity, cluster ID or stable target identifier, namespace, and environment. Do not use a local context name alone as an audit-system identifier.

### Step 2: Determine need

List actions and resources. Check whether admin is truly needed or a smaller role suffices.

For workload edits, also evaluate Secrets, ServiceAccounts, volumes, and integrations the workload can use.

### Step 3: Approve

Approvers evaluate scope and duration. High-consequence work may require a separate change plan, not just access approval.

### Step 4: Record initial state

Save metadata for roles, bindings, relevant memberships, and permission-check results. Do not export Secret contents or credentials as evidence.

### Step 5: Grant and verify

Create the change through an authorized management system. Verify required tasks are allowed, out-of-scope tasks remain denied, and the right identity is using the privileges.

### Step 6: Monitor

Observe sensitive actions and changes to RBAC, credentials, and workloads. When job scope changes, re-evaluate instead of informally expanding privileges.

### Step 7: Revoke and reconcile

Revoke at the proper grant source, check permissions from a real context, compare changes against the plan, and handle residual access.

### Step 8: Close the record

Conclude completion only when permissions and related consequences have clear statuses. If unverified parts remain, record an owner and remediation deadline.

## 11. Revocation is more than deleting one binding

### 11.1. Check all remaining grant sources

An identity can still hold permissions via groups or other bindings. Because RBAC is additive, a new narrow role does not remove old broad permissions.

Verify using the actual intended identity context. If groups live inside issued credentials, changing membership at the identity source may not immediately alter existing credentials; handling depends on the authentication mechanism.

### 11.2. Active sessions and new requests differ

Deleting a grant path affects authorization decisions for subsequent requests. Do not assume it immediately terminates all open exec, port-forward, watch connections, or initiated tasks.

Runbooks must check active sessions and apply appropriate handling if risk warrants. Do not use a single `can-i` result of `no` to conclude all interactive channels are closed.

### 11.3. Spawned permissions and data need separate handling

Items that can persist after the window include:

- RoleBindings or other subject changes.
- Issued or copied credentials.
- New workloads, Jobs, or Pod template changes.
- Read data or created exports.
- Changes in external systems performed by workloads.

Do not delete an entire namespace to revoke a user. Reconcile exact objects and consequences according to the plan.

### 11.4. Preventing management tools from recreating privileges

If GitOps or automation still declares a binding, manual deletion may only be temporary. The desired-state source and revocation workflow must align.

Similarly, cleanup must identify the exact binding owned by the request. An object deleted and recreated should not be blindly processed just by matching names; check metadata and conditions suited to the design.

## 12. Scenario: temporary admin, yet permissions remain

The Payments team receives admin in payments-prod to resolve an incident. During that time, a member creates an extra RoleBinding for an automation account to continue the work.

The JIT system deletes the initial binding upon expiration and reports success. The automation account still holds permissions through the new binding.

### 12.1. Why were initial controls insufficient?

The system only tracked the first grant path. It did not account for namespace admin's ability to further delegate within allowed scope.

Anti-escalation mechanisms do not automatically forbid re-granting permissions the creator already has. This is a delegation-scope and lifecycle-management issue.

### 12.2. Redesign

You can combine:

1. Using a task role without RBAC management if the incident does not require delegation.
2. Controlling binding changes with appropriate workflows and admission.
3. Protecting policies so grantees cannot modify them.
4. Linking every permission change during the window to a request.
5. Reconciling final effective permissions, not just the existence of the initial binding.
6. Verifying automation or GitOps does not recreate revoked permissions.

Do not treat scanning annotation names as sufficient if privileged users can create objects without those annotations.

### 12.3. Appropriate reporting

> The initial JIT binding has been revoked. A new binding created during the change window was detected. The record remains open until purpose verification, handling of the automation account's permissions, and checking remaining grant paths are completed.

Reporting reflects effective permissions rather than merely reporting a successful cleanup operation.

## 13. Auditing and protecting evidence

Kubernetes auditing can record request metadata or additionally bodies depending on policy. Metadata includes information such as caller, timestamp, resource, and verb; logging bodies can expose sensitive data. [Kubernetes Auditing documentation](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 13.1. Actions worth watching

Based on risk, observe:

- Creating, modifying, or deleting Roles and RoleBindings.
- Changing subjects or membership sources.
- Creating and modifying sensitive workloads.
- Accessing Secrets or creating credentials.
- Exec, interactive sessions, and related activities.
- Changing admission or protective mechanisms.
- Denials outside expected scope.

API audits are not by themselves a record of every command run inside a container. If interactive session evidence is needed, an appropriate mechanism must exist and have its limits verified.

### 13.2. Linking evidence

| Information | Purpose |
|---|---|
| Person and identity source | Attribute accountability to an individual |
| Cluster and namespace | Identify the actual target |
| Role and rule version | Understand granted permissions |
| Binding or group source | Identify the grant path |
| Request, approval, and duration | Prove legitimate purpose |
| Actions and outcomes | Reconcile execution |
| Post-revocation check | Prove final permissions |
| Exceptions and owner | Avoid overlooking open items |

### 13.3. Do not turn audits into a secret leak source

Avoid placing Secrets, tokens, private keys, or kubeconfigs containing credentials into tickets and routine logs. If manifests must be stored for reconciliation, evaluate sensitive fields and access controls on the archive.

Protect audit logs where namespace admins cannot delete or alter all evidence about themselves. Also check who has permission to change receiver configuration and retention periods.

## 14. Verification matrix

| Objective | Required check |
|---|---|
| Correct namespace | Tasks in target namespace allowed; other namespaces disallowed unless per policy |
| No unneeded cluster permissions | Check nodes, cluster-scoped RBAC, and additional grant sources |
| Correct tasks | Distinguish resources, subresources, verbs, and object names |
| No unexpected paths to strong identities | Review workloads, ServiceAccounts, and integrations |
| Real expiration | Once window ends, new requests lose special permissions per design |
| No residual permissions | Reconcile bindings, groups, credentials, and created changes |
| Guardrails effective | Check admission and permissions to modify policies |
| Complete evidence | Link requests to actions and revocation outcomes |

Denial tests are required, not just tests for permitted work. Impactful cases should be tested with simulated resources and data in an appropriate environment.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Thinking ClusterRole always grants cluster-wide | Wrong choice or misunderstanding of binding | Read both binding kind and namespace |
| Thinking ServiceAccount namespace limits all permissions | Misses permissions via ClusterRoleBinding | Check actual grant scope |
| Using admin for every incident | Adds workload-editing and delegation permissions | Design task-specific roles |
| Assuming not reading Secrets prevents getting secrets | Misses paths through workloads | Evaluate indirect permissions |
| Placing strong ServiceAccounts in namespaces with untrusted users | Can open paths to higher privileges | Separate and control identity usage |
| Granting a narrow role while forgetting old broad bindings | Broad permissions remain due to additivity | Inventory all grant sources |
| Attaching expiration annotations without enforcement | Permissions do not auto-revoke | Use managed lifecycle and testing |
| Deleting only the initial JIT binding | Misses permissions created during the window | Reconcile changes and final permissions |
| Thinking can-i checks all admission | Wrong conclusion about completion ability | Separate authorization and system outcomes |
| Thinking deleting a binding drops all sessions | Interactive channels may remain | Check and handle sessions separately |
| Enabling only warn or audit for Pod policies | Violations may still be accepted | Verify appropriate enforcement mode |
| Logging full Secrets as evidence | Creates another leak source | Store metadata and appropriately sanitized data |

## 16. Practice

### Exercise 1: Reading binding scope

A RoleBinding in payments-prod references the ClusterRole admin and binds a ServiceAccount belonging to ops-tools.

Identify the namespace of the granted objects and the identifying namespace of the ServiceAccount. Explain what changes if a ClusterRoleBinding is used.

### Exercise 2: Replacing admin with a task role

Someone only needs to view Pods and update the payments-api Deployment during a maintenance window.

Design a narrow role, list permissions intentionally withheld, and analyze the remaining risk because the Pod template can be modified. State additional mechanisms if only one specific field may be modified.

### Exercise 3: Analyzing residual permissions

During a JIT window, a user creates an extra binding for a ServiceAccount. Cleanup only deletes the initial binding.

Identify the evidence to inspect, conditions for handling the new binding, and how to prevent automation from recreating the permissions. Do not use namespace deletion as the default solution.

### Exercise 4: Checking revocation

After permissions expire, can-i returns no, yet a previously opened exec session still needs evaluation.

Distinguish permissions to call new APIs from already-open interactive channels. Write a verification runbook and report what cannot be proven.

### Exercise 5: Evaluating trust boundaries

A namespace contains both ordinary applications and a workload with broad permissions to systems outside the cluster.

Evaluate the consequences when the application team is granted namespace admin. Propose how to separate workloads, identities, and management permissions so boundaries better match trust levels.

## 17. Key takeaways

Namespace admin limits an API administrative scope, yet remains a strong privilege over workloads, data, and identities within that scope. Indirect permissions and further-delegated permissions must be included in the PAM inventory.

A good design picks the right binding kind, uses task roles when sufficient, protects admission, and controls permission lifecycles. Completing revocation requires evidence of final effective permissions and spawned access paths, not merely a notice that a binding was deleted.
