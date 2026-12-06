# Managing Emergency Access, Revoking Access, and Operational Evidence

## 1. Why Is an Emergency Access Mechanism Needed?

In Kubernetes operations, incidents can demand faster intervention than standard access-provisioning workflows allow. For example, a production workload stops serving, a node becomes isolated, a certificate is about to expire, or a credential leaks. Responders may need to inspect Pod status, read logs, restore a Deployment, block a connection, or revoke an abused identity.

Without a pre-arranged mechanism, operations teams tend to fall back on shared administrative accounts, sharing kubeconfigs, granting temporary `cluster-admin` and forgetting to revoke it, or executing changes through channels that fail to record who did what. These shortcuts expand blast radius and make post-incident investigation difficult.

A sound emergency access mechanism must satisfy four requirements:

- **Fast:** Accountable personnel can obtain permissions quickly when emergency conditions are confirmed.
- **Scoped:** Permissions cover only the required namespaces, resources, and operations.
- **Time-bound and revocable:** Temporary permissions are removed after handling; compromised sessions and credentials are handled separately.
- **Evidenced:** Identity, justification, approval, actions, results, and timestamps can all be reconciled.

This is part of identity and access governance in workload orchestration. Kubernetes provides authentication, RBAC, ServiceAccounts, and auditing; the organization must add approval workflows, session management, evidence storage systems, and incident response procedures.

## 2. Distinguishing Standing Access and Emergency Access

Standing access is granted for a person or workload to perform recurring work. Emergency access (*break-glass access*) is activated only during an incident or pre-defined situation. Emergency access must never become a convenient bypass around change controls.

| Characteristic | Standing Access | Emergency Access |
| --- | --- | --- |
| Purpose | Daily role-based work | Incident response or service recovery |
| Duration | Follows access grant and review cycles | Short, tied to a specific incident or task |
| Scope | Follows job responsibilities | Sufficient only for specific response actions |
| Activation | Per approved groups and roles | Requires request, justification, and approval or defined emergency mechanism |
| Monitoring | Periodic audits and continuous monitoring | Detailed auditing, alerting, and mandatory post-incident review |
| Termination | Role change or leaving the organization | Revoked immediately upon task completion or expiration |

Not every incident requires cluster administrative privileges. Someone who only needs to inspect logs of `orders-api` in the `production` namespace should not be granted permission to modify every resource across the entire cluster. Always start from the actions needed, then select the corresponding RBAC permissions.

## 3. Break-Glass and Just-in-Time Access

Two patterns are commonly combined:

- **Break-glass:** A fallback mechanism to restore administrative access when normal authentication or access-granting processes fail. These accounts or credentials are strictly protected, rarely used, and every activation triggers alerts.
- **Just-in-Time (JIT) access:** Grants permissions for a short window after the user verifies identity, states a reason, and meets approval conditions. The system automatically revokes permissions when the window expires or the task finishes.

JIT suits day-to-day incident response because permissions are issued per task. Break-glass is the contingency fallback when SSO, the access broker, or standard provisioning workflows are down. Both mechanisms must be designed separately, yet both use individual identities, MFA, auditing, and scope restrictions.

### 3.1. JIT Access Activation Workflow

A reference workflow:

1. The responder logs in via IdP/SSO using personal identity and MFA.
2. Creates a request linked to an incident ID, describing symptoms, namespace, workload, and planned actions.
3. An authorized approver or incident commander confirms scope and duration.
4. An access broker or automation adds the user to an appropriate IdP group or creates a temporary RoleBinding.
5. The responder obtains short-lived credentials, accesses the target cluster, and verifies permissions via `kubectl auth can-i`.
6. Operations are recorded in audit logs; critical commands and outcomes are linked to the incident.
7. Upon completion, the system deletes temporary permissions, terminates the administrative session, and records the revocation timestamp.
8. A reviewer reconciles the request, approval, audit events, and outcomes afterward.

For severe incidents, organizations may allow on-call responders to self-activate access when waiting for approval is impossible. Even then, clear activation criteria, immediate alerts, and independent post-incident review are required. "Emergency" never means "unrecorded."

### 3.2. Kubernetes RBAC Does Not Automatically Expire RoleBindings

RoleBindings and ClusterRoleBindings have no built-in TTL field to auto-expire. Adding annotations such as `expiresAt` only stores metadata; the API server does not automatically delete the binding at that timestamp.

To implement JIT, an external mechanism must be responsible for:

- Creating the RoleBinding when the request is approved.
- Recording the incident ID, requester, approver, and expiration timestamp.
- Deleting the RoleBinding on schedule or when the incident closes.
- Detecting and alerting on expired bindings that remain undeleted.
- Handling failures if automation or the API server is unavailable.

An access broker may manage time-bound IdP group membership; a controller may create and delete bindings; or a PAM workflow may issue short-lived credentials. Whichever method is used, verify effective permissions both after granting and after revocation.

## 4. Designing Responder Identities

Every responder should use an individual identity linked to the organization's identity system. Never share a single kubeconfig or `admin` account across a team because audits cannot attribute who took an action.

A typical model includes:

- **Identity Provider (IdP):** Authenticates users, enforces MFA, and issues time-bound tokens.
- **Permission groups:** Represent roles such as `incident-observers`, `production-responders`, or `cluster-recovery-admins`.
- **Kubernetes authenticator:** Verifies OIDC tokens, client certificates, or the cluster platform's authentication mechanism.
- **RBAC:** Maps authenticated users/groups to permissions on resources and namespaces.
- **PAM/access broker:** Manages requests, approvals, JIT, credentials, and administrative sessions.

Group names in the IdP must map consistently to `subjects.kind: Group` in RoleBindings or ClusterRoleBindings. Never grant permissions based on arbitrary group strings supplied by clients; groups must originate from a trusted authentication source and be verified by the authenticator.

### 4.1. Using Short-Lived Credentials

Prefer OIDC tokens or short-lived credentials issued after MFA. Kubeconfig can use an `exec` credential plugin to obtain tokens from the IdP or access broker when needed. Avoid storing client certificates or long-lived admin tokens in home directories, repositories, tickets, or shared machines.

Expiring tokens limits how long stolen credentials can be used, but does not replace revoking RBAC permissions. Conversely, deleting a RoleBinding does not necessarily eliminate already-issued tokens. Both layers must be managed: authentication (credentials/sessions) and authorization (RBAC).

### 4.2. Fallback Break-Glass Accounts

Fallback accounts must be protected separately from daily identities:

- Store credentials in PAM or a controlled secret vault; if an offline backup copy is required, enforce sealing and inventory procedures.
- Require MFA or an equivalent strong verification mechanism where supported by the platform.
- Allow only a designated set of accountable personnel to activate it.
- Every use must generate an alert and an incident record.
- Periodically test accessibility and revocation capability; testing must not expose credentials.
- After use, rotate credentials if compromise risk exists and inspect associated sessions/tokens.

Never keep a non-expiring `cluster-admin` kubeconfig on a personal laptop "for emergencies." If the platform does not support immediate revocation of individual client certificates, plan certificate lifetime limits and response procedures for lost credentials.

## 5. Selecting Least-Privilege Permissions for Each Response Scenario

Required permissions depend on the objective. Example scenarios:

| Scenario | Potentially Needed Permissions | Permissions to Avoid Unless Needed |
| --- | --- | --- |
| Observe Pods and events | `get`, `list`, `watch` on Pod, Deployment, ReplicaSet, and Event | `create`, `patch`, `delete` |
| Read container logs | `get` on `pods/log` and Pod viewing permissions | `pods/exec`, `pods/attach` |
| Restart a workload | Automation parameterized by Deployment name or controlled update permission | `patch` on all Deployments in the namespace |
| Isolate a workload at network layer | Approved NetworkPolicy change workflow | Permission to edit all NetworkPolicies in the cluster |
| Troubleshoot a node | Permissions on node resources and corresponding infrastructure systems | Unbounded `cluster-admin` |
| Revoke leaked credentials | Permissions on the exact Secret or secret manager per rotation workflow | Reading all Secrets in the namespace/cluster |

A seemingly minor permission can still open a broad access path. For example, permission to create Pods or edit Pod templates can allow creating a new container that mounts Secrets in the same namespace. `pods/exec` permission can allow reading files, environment variables, or running commands with container privileges. `patch` on a Deployment can swap images, commands, volumes, or ServiceAccounts. Treat these as high-impact permissions.

Whenever possible, use parameterized automation rather than granting general resource modification rights. For instance, an action to "restart Deployment `orders-api` in `production`" can be executed by an input-validated, audited workflow instead of granting `patch` on all Deployments to on-call responders.

## 6. RBAC Example for Emergency Observation Access

Suppose responders need to observe Pods, Deployments, ReplicaSets, Events, and read logs in the `production` namespace. They do not yet need to modify workloads or open container shells.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: incident-observer
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: incident-4821-observer
  namespace: production
  annotations:
    incident.example.com/id: "INC-4821"
    access.example.com/reason: "Investigate elevated API errors"
subjects:
  - kind: Group
    name: production-responders
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: incident-observer
```

The RoleBinding above grants permissions to the `production-responders` group within one namespace. Annotations tie the binding to the incident but do not create automatic expiration. The access broker or JIT workflow must delete the binding when finished.

Example verification and revocation commands:

```bash
# Check Pod read permission
kubectl auth can-i list pods \
  --as=alice@example.com \
  -n production

# Check log read permission
kubectl auth can-i get pods/log \
  --as=alice@example.com \
  -n production

# Confirm the group does not have exec permission
kubectl auth can-i create pods/exec \
  --as=alice@example.com \
  -n production

# Revoke temporary binding when the incident closes
kubectl delete rolebinding incident-4821-observer -n production
```

The name `alice@example.com` is illustrative; impersonation depends on the authenticator and caller permissions. When RBAC grants permissions through groups, verify the real identity and group claims mapped by the authenticator. Deleting a binding only revokes permissions granted by that binding; other RoleBindings or ClusterRoleBindings may still grant similar permissions.

## 7. Cluster-Wide Permissions and High-Impact Operations

Some emergency operations exceed namespace scope, such as cordoning/draining nodes, inspecting or restoring cluster-scoped resources, handling StorageClasses, or changing admission configuration. These operations may require a ClusterRole and ClusterRoleBinding.

A RoleBinding can reference a ClusterRole while still limiting scope to the RoleBinding's namespace. Only a ClusterRoleBinding attaches cluster-wide permissions to a subject. Therefore, check the binding kind carefully before granting access.

Do not assign `cluster-admin` to everyone on the response team. Separate roles by operation:

- Observer: reads status and logs within a namespace.
- Workload responder: performs defined recovery operations.
- Node responder: operates on nodes following infrastructure procedures.
- Cluster recovery administrator: broader permissions, used only when the control plane or cluster resources require recovery.

If `cluster-admin` is unavoidable, tie the grant to a specific request, the shortest possible duration, MFA, live monitoring, and post-incident review. `cluster-admin` can read or modify almost any resource, including Secrets and RBAC; it can create a takeover path across the entire cluster.

## 8. Revoking Access: Handle Both RBAC and Identity

Revoking access is not just deleting a single RoleBinding. Identify every source granting permissions and every credential that may still be valid.

### 8.1. Revoking RBAC Permissions

Basic steps:

1. Delete temporary RoleBindings or ClusterRoleBindings created for the incident.
2. Remove the user from the emergency IdP group.
3. Check other bindings that might grant the same permissions via user, group, or ServiceAccount.
4. Verify effective permissions with `kubectl auth can-i` for the corresponding principal and namespace.
5. Check any automation accounts or tokens created during incident response.

Example:

```bash
# Find RoleBindings in the namespace
kubectl get rolebindings -n production

# Inspect the binding and attached subjects
kubectl describe rolebinding incident-4821-observer -n production

# Delete temporary binding
kubectl delete rolebinding incident-4821-observer -n production

# Verify permissions were removed (assuming no other binding grants them)
kubectl auth can-i list pods \
  --as=alice@example.com \
  -n production
```

In large clusters, query both ClusterRoleBindings and RoleBindings in related namespaces. Deleting one binding does not guarantee permissions disappear if the subject still receives permissions from another group or binding.

### 8.2. Revoking Sessions and Credentials

RBAC checks permissions on API requests; it is not a mechanism to terminate active sessions. An established `kubectl exec`, port-forward, or streaming connection may persist after a RoleBinding is deleted, depending on connection type and component handling. Terminate sessions via bastion/PAM, close administrative connections, and inspect remaining open sessions.

For credentials:

- **OIDC/SSO tokens:** Invalidate the session or account at the IdP per platform capabilities; already-issued tokens may remain valid until expiration if the API server does not perform online revocation checks.
- **Client certificates:** Revocation depends on the CA and authenticator mechanism. Not all clusters have CRLs or per-certificate revocation; if a certificate cannot be revoked individually, follow CA procedures, replace credentials, and constrain issuance lifetimes.
- **ServiceAccount tokens:** Use short-lived tokens and revoke via the issuing mechanism. Deleting or replacing a ServiceAccount can disrupt workloads using it; distinguish operator tokens from workload identities.
- **Cloud/workload identities:** Revoke IAM/federation permissions at the provider, modify trust policies, or rotate related credentials.
- **Secrets/API keys/passwords:** If potentially exposed during incident response, rotate at the target system, update consumers, and verify old credentials are invalidated.

Log the exact timestamps of RBAC deletion, group removal, token invalidation, and session closure separately. Never declare access completely revoked based solely on deleting a RoleBinding.

### 8.3. Handling Indirectly Granted Permissions

A principal can gain permissions through multiple sources: IdP groups, direct RoleBindings, ClusterRoleBindings, inherited cloud platform permissions, or impersonation rights. When revoking, audit every permission path, especially `impersonate`, `bind`, and `escalate` in RBAC. Those verbs can allow users to assume other identities or create higher-privileged bindings if not tightly controlled.

## 9. Kubernetes Auditing: Recording Who Did What

The Kubernetes API server supports auditing to record requests passing through the API. Audit events can contain:

- Caller identity, groups, and impersonation details if present.
- Timestamp and request processing stage.
- Verb, API group, resource, subresource, namespace, and object name.
- Source IP address and user agent.
- Response status code and request status.
- Certain annotations added by authenticators or admission plugins.

Auditing answers who called the API, on which resource, with which action, and with what outcome. It does not automatically record every action inside an application or every command typed inside a shell session.

### 9.1. Audit Levels

An audit policy selects the detail level logged for each request group:

| Level | Recorded Content | Notes |
| --- | --- | --- |
| `None` | No audit event generated | Do not use for sensitive actions requiring traceability |
| `Metadata` | Request and object metadata without request/response bodies | Typically suitable for tracking Secrets without copying Secret values into audit logs |
| `Request` | Metadata and request body | Can log sensitive data if requests contain Secrets or credential configs |
| `RequestResponse` | Metadata, request body, and response body | Highest risk for sensitive resources; select with extreme caution |

For Secrets, generally prefer `Metadata`. Logging request or response bodies can place credential values directly into logs. Audit logs must be protected as a sensitive data store.

### 9.2. Example Audit Policy for Sensitive Operations

The abbreviated example below illustrates logging metadata for operations on Secrets and interactive Pod subresources:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  - level: Metadata
    resources:
      - group: ""
        resources:
          - "pods/exec"
          - "pods/attach"
          - "pods/portforward"
  - level: Metadata
    resources:
      - group: "rbac.authorization.k8s.io"
        resources:
          - "roles"
          - "rolebindings"
          - "clusterroles"
          - "clusterrolebindings"
  - level: Metadata
```

This is a policy example, not a complete production configuration. Production audit policies must be designed with rule ordering, exclusions for noisy harmless requests, and appropriate log levels per resource. The API server uses the first matching rule; a broad rule placed earlier can prevent more specific rules below from taking effect. On managed Kubernetes services, audit configuration may be managed via control plane settings or provider audit integrations.

### 9.3. Audit Limitations for `exec` Sessions

Auditing can record requests to open `pods/exec`, `pods/attach`, or `pods/portforward`, including identity, Pod, namespace, and request metadata. However, once an interactive shell session is established, Kubernetes audit logs do not record every keystroke or every command entered inside that session.

When evidence of executed commands is required, use a bastion/PAM with session recording, terminal recording, or command logging in a managed environment. Provide appropriate notice and govern access to session recordings since they can also contain sensitive data.

## 10. Preserving Operational Evidence

Incident evidence must be sufficient to reconstruct the sequence of events without leaking additional credentials. Never rely solely on screenshots or responder recollections.

Categories of evidence to collect:

1. **Identity:** User, group, ServiceAccount, authentication method, MFA, and permission grant source.
2. **Approval:** Incident ID, justification, requester, approver, scope, and duration.
3. **Audit events:** Request, resource, verb, namespace, object name, source IP, user agent, response code, and timestamp.
4. **Cluster state:** Manifests, Pod conditions, Deployment/ReplicaSet revisions, Events, and node status at relevant timestamps.
5. **Application and system logs:** Container, control plane, node, gateway, IdP, and secret manager logs as relevant.
6. **Administrative sessions:** Bastion/PAM or terminal recordings if `exec`, SSH, or external admin tools were used.
7. **Outcomes:** Changes performed, service state before/after, revoked permissions, and rotated credentials.

### 10.1. Protecting Integrity and Timestamps

- Synchronize time across control plane, nodes, IdP, bastion, and logging systems using a trusted time source.
- Store audit logs outside the cluster under response; responders should not have permission to alter or delete their own evidence.
- Use storage with access controls, retention, and immutability per organizational policy.
- Record checksums or use platform integrity features when exporting evidence bundles.
- Record collection timestamp, collector identity, source, and any data transformations.
- Restrict access to evidence because logs, manifests, and session recordings can contain sensitive information.

Kubernetes Events help understand recent state, yet have limited retention and do not replace audit logs. Pod logs can also be lost when Pods or nodes are deleted if they have not been shipped to centralized logging.

### 10.2. Collecting State Without Altering the Scene

When investigating, prefer read-only queries and export data to a controlled evidence store. Example:

```bash
# Record timestamp and current identity
date -u
kubectl auth whoami

# Collect workload status
kubectl get pods -n production -o wide
kubectl get deployments,replicasets -n production -o yaml
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Collect logs of a designated container
kubectl logs <pod-name> -n production -c <container-name> --timestamps

# Collect Deployment revision history
kubectl rollout history deployment/orders-api -n production
```

These commands can return configs or logs containing sensitive data; filter and protect outputs before sharing. Never run `kubectl get secrets -o yaml` to assemble a routine evidence bundle. If a Secret is directly involved, record metadata and audit events first; access Secret values only when approved for investigation with corresponding safeguards.

## 11. Incident Response Workflow from Activation to Post-Incident Review

A consistent workflow helps responders act quickly while enabling other teams to reconstruct events afterward:

```mermaid
flowchart TD
    A[Incident detected] --> B[Create incident and define scope]
    B --> C[Personal authentication and MFA]
    C --> D[Request JIT / break-glass]
    D --> E[Approve or activate per emergency rules]
    E --> F[Grant narrow permissions and short-lived credentials]
    F --> G[Verify permissions and perform actions]
    G --> H[Collect audits, logs, and state]
    H --> I[Restore service and verify]
    I --> J[Revoke RBAC, credentials, and sessions]
    J --> K[Post-incident review, reconcile evidence, and improve]
```

### 11.1. Before Taking Action

- Confirm the incident ID, incident commander, and impact scope.
- Specify cluster, namespace, workload, and required actions.
- Verify personal identity, MFA, and credential source.
- Check existing permissions to avoid duplicate or over-scoped grants.
- Prepare an evidence storage location and confirm audit/log collection is active.

### 11.2. During Operations

- Use the lowest permissions sufficient for the goal; escalate in steps if needed.
- Prefer read-only commands for diagnosis before mutating state.
- Make one controlled change at a time and record justification, command or workflow, and outcome.
- Avoid deleting Pods, PVCs, Secrets, or Events before assessing impact on data and evidence.
- If `exec`, SSH, or direct node operations are required, use a session-recorded channel.
- If leaked credentials are discovered, switch to isolation and rotation procedures; never paste credential values into tickets or logs.

### 11.3. After Operations

- Verify SLOs, Pod status, Endpoints, nodes, and application metrics.
- Delete temporary RoleBindings/ClusterRoleBindings and remove JIT group membership.
- Close administrative sessions and invalidate tokens/credentials as supported by the system.
- Rotate credentials that were exposed or at risk of exposure.
- Preserve evidence, outcomes, revocation timestamps, and any exceptions.
- Conduct an independent post-incident review, determine root cause, and update runbooks.

## 12. Scenario Example: Handling Anomalous Access

Suppose an alert detects a ServiceAccount in the `production` namespace unexpectedly reading multiple Secrets. Responders need to determine scope, halt further access, and preserve evidence.

A structured response sequence:

1. Create an incident and record the detection timestamp.
2. Query audit events for `get`, `list`, `watch` requests on Secrets; identify user/ServiceAccount, namespace, source IP, user agent, and response codes.
3. Inspect RoleBindings, ClusterRoleBindings, and related groups to locate the permission grant source.
4. If activity is ongoing, isolate the workload or revoke bindings/credentials per an approved plan; avoid deleting Pods before collecting needed state unless keeping them running escalates risk.
5. Identify Secrets potentially read and rotate credentials at the target systems. Do not merely re-encode Base64 or recreate the object if the underlying credential remains valid.
6. Check application logs, connections to target services, and secret manager audits to determine whether credentials were used.
7. Remove unnecessary permissions, terminate sessions, verify remaining permissions, and archive the evidence bundle.
8. Review afterward whether root cause was overly broad RBAC, a shared ServiceAccount, Pod creation permissions, node compromise, or stolen credentials.

In this scenario, removing `get secrets` stops subsequent API calls by that principal, yet does not revoke credentials already read. Credentials must be rotated or invalidated at the target systems. If the principal still holds permission to create Pods or modify workloads, also evaluate indirect access paths to Secrets.

## 13. Reviewing and Drilling Emergency Access

Emergency access is trustworthy only when tested. Conduct drills on a schedule and after major changes to IdP, RBAC, control plane, or PAM tooling.

Review items:

- Is the list of personnel authorized to activate break-glass still accurate?
- Do MFA, fallback credentials, and recovery procedures work if the primary IdP fails?
- Are Roles/ClusterRoles properly scoped with no excess permissions?
- Are JIT bindings deleted on schedule? Are alerts triggered when overdue?
- Do audit logs record sufficient metadata and ship outside the cluster?
- Are `exec`/SSH sessions recorded via PAM or bastion?
- Can responders check permissions before and after operations?
- Can evidence be retrieved, integrity-verified, and retained for the required period?
- Can credential rotation complete without causing downtime?

Periodically review `cluster-admin`, `impersonate`, `bind`, `escalate`, Pod creation/modification, and Secret read permissions. These permissions can have impacts far beyond routine observation.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing an admin account | Cannot identify who took an action | Individual identities, MFA, and per-user auditing |
| Granting `cluster-admin` to the whole on-call team | Excessively broad blast radius | Separate roles and grant JIT by operation |
| Assuming RoleBindings auto-expire | Temporary permissions remain after incident | Automation must delete bindings and alert when overdue |
| Deleting only the RoleBinding and declaring access revoked | Active tokens or open sessions may remain valid | Revoke RBAC, identity sessions, credentials, and open sessions |
| Relying solely on Kubernetes Events | Evidence may be incomplete or expired | Use audit logs, centralized logs, and session recording |
| Logging `RequestResponse` for all Secrets | Audit logs may capture credentials | Use `Metadata` for Secrets and protect logs |
| Assuming audits record every command in `exec` | No evidence of interactive commands | Use PAM/bastion session recording |
| Granting `pods/exec` for "faster diagnosis" | Can read data and credentials inside containers | Check logs/metrics first; gate `exec` behind special procedures |
| Deleting Pods or PVCs before preserving data | Loss of state and forensic data | Collect evidence first, assess impact, then mutate |
| Failing to rotate read credentials | Attackers continue using old credentials | Invalidate or rotate at target systems |

## 15. Self-Check Questions

1. How does break-glass differ from standing access and JIT access?
2. Why does a RoleBinding not auto-expire even with an `expiresAt` annotation?
3. Why must RBAC, credentials, and active sessions all be handled when revoking access?
4. What indirect risks to Secrets can Pod creation, Deployment modification, and `pods/exec` introduce?
5. Does a RoleBinding referencing a ClusterRole grant cluster-wide permissions? When is a ClusterRoleBinding needed?
6. What data detail separates audit level `Metadata` from `Request` and `RequestResponse`?
7. Why are `pods/exec` audit logs insufficient to know every command typed inside an interactive shell?
8. What evidence must be collected to reconstruct an emergency access activation?
9. If a Secret has been read, why is removing RBAC permissions alone insufficient to resolve the incident?

Managing emergency access requires combining individual identities, strong verification, short-lived grants, least-privilege RBAC scope, revocation of both permissions and sessions, and verifiable evidence preservation. When procedures are prepared and drilled, operations teams can respond rapidly while maintaining control and post-incident accountability.
