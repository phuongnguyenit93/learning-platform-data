# Kubernetes exec session

A Kubernetes exec session is an execution of a command inside a running container through the Kubernetes API. A session may run a single command and exit, or open an interactive connection for an operator to work inside a shell.

In Privileged Access Management (PAM), exec permission must be treated as access to the application's execution environment. Anyone holding this permission can reach files, network connections, data, and credentials that processes inside the container are allowed to use. Therefore, "lacking permission to read Secrets via the Kubernetes API" is not enough to conclude that person cannot access secrets already placed into the container.

This lesson focuses on scoping permissions, conditional session opening, monitoring, recording evidence, and session termination. Cluster names, Pods, principals, and grants in examples are hypothetical. Manifests illustrate design; do not apply them directly to production without verifying versions, authentication mechanisms, and actual operational workflows.

## 1. Learning objectives

After this lesson, you can:

- Distinguish exec from log reading, attach, port-forward, and debug containers.
- Explain the boundary between Kubernetes identity and container process identity.
- Design `pods/exec` permissions scoped to the required namespace and Pod.
- Recognize limits that RBAC does not provide by itself.
- Combine PAM grants, time-bound credentials, and connection-path controls.
- Distinguish API audits, session stream recordings, and runtime telemetry.
- Test blocking new sessions, terminating open sessions, and handling residual impacts.

## 2. What does exec actually do?

### 2.1. One-shot commands and interactive shells

`kubectl exec` syntax allows selecting a Pod, container, and command. Stdin and TTY options support interactivity; a container may be chosen by default if the user does not specify one. In a PAM workflow, explicitly specify the container to avoid acting on the wrong target. [kubectl exec reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_exec/).

Example in an authorized lab cluster:

~~~sh
kubectl --context lab-pam -n billing-lab exec billing-api-7c89d6f4b5-k9m2q -c app -- id
~~~

This is a request to run the `id` program inside the `app` container. It does not need an interactive shell.

If the container has an appropriate shell and the task allows it:

~~~sh
kubectl --context lab-pam -n billing-lab exec -it billing-api-7c89d6f4b5-k9m2q -c app -- sh
~~~

After opening a shell, subsequent commands typed by the user stay within the session's interactive stream. Each command typed inside the shell should not be treated as a new `pods/exec` request.

### 2.2. Not SSH into the node

Exec goes through Kubernetes API and execution components to start a process inside the container. It is not synonymous with SSH login to the host server.

However, impact depends on container configuration. A container with strong privileges, sensitive volumes, or host-resource access has a different boundary than a restricted container.

Do not use the phrase "only inside the container" as justification to grant access without evaluating the execution environment.

### 2.3. Two distinct identities

There are at least two identity layers:

| Layer | Meaning |
| --- | --- |
| API-calling identity | Person or ServiceAccount authenticated and granted exec permission by Kubernetes |
| Process identity | UID, GID, or OS account used to run processes inside the container |

Pod or container security context governs attributes such as process user and group. It does not automatically turn the operator's Kubernetes username into a separate OS account inside the container. [Security context for Pods and containers](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

If multiple people exec into the same container under the same UID, application logs recording only the UID cannot distinguish them. A correlation chain back to the session and API identity is required.

### 2.4. An exec session can use the workload's permissions

Inside the container, there may exist:

- Mounted or environment-injected Secrets.
- Database credentials.
- ServiceAccount tokens when issued to the workload.
- Mechanisms for obtaining cloud credentials.
- Application certificates.
- Data on volumes.
- Connections to internal services.

Actual accessibility still depends on OS permissions and how the application is deployed. However, when building a PAM inventory, evaluate these paths rather than looking solely at the caller's Kubernetes API permissions.

## 3. When should exec be used?

### 3.1. Start from the diagnostic question

Before opening a session, determine:

- What needs to be known?
- Can it be obtained from metrics, traces, logs, or existing diagnostic APIs?
- Does code really need to run inside the container itself?
- Is interactivity needed, or only one defined command?
- Could sensitive data be output?
- Can the work be done on a replica or test environment?

For example, checking the deployed version can often rely on metadata or purposefully designed endpoints. Do not grant a shell just to read information observable through a narrower path.

### 3.2. Distinguishing operational capabilities

| Capability | What it does | What needs separate governance |
| --- | --- | --- |
| Read logs | Fetches container logs | Sensitive data may reside in logs |
| Exec | Starts a process inside the container | Executes code with capabilities of the target environment |
| Attach | Connects to an already-running process | Interacts with that process's streams |
| Port-forward | Opens a forwarding path to a port | Can reach administrative or data services |
| Ephemeral debug container | Adds a diagnostic environment per allowed mechanism | Permissions, image, and access level require evaluation |
| Node debug | Diagnostics at node level | Higher blast radius than work inside one container |

Permission for one capability should not automatically pull in all others. In particular, do not add node-debug or workload-editing permissions just to work around a missing shell in an image.

### 3.3. Minimal images may lack diagnostic tools

Not every container has `sh`, `bash`, `id`, `tar`, or network utilities. A command failing because a program is missing does not prove RBAC permissions are wrong.

If additional tools are needed, use an approved, managed diagnostic approach. Do not by default allow installing packages, editing running images, or putting arbitrary debug images into production.

## 4. Kubernetes permission scope for exec

### 4.1. The pods/exec subresource

Access to exec is a permission on the `pods/exec` subresource, distinct from ordinary Pod read permissions. Kubernetes RBAC uses `resource/subresource` names to represent these permissions. RBAC grants permissions additively; a narrow Role does not remove broad permissions already granted through another binding. [Using Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

When evaluating a principal, review all effective permissions, including groups the principal belongs to and related bindings.

### 4.2. Watch protocol and version differences

Do not simplify this into a rule like "exec always needs the exact same verb on every cluster."

Streaming paths may use WebSocket or another protocol depending on client and server. The `AuthorizePodWebsocketUpgradeCreatePermission` feature gate, when enabled, requires `create` permission for WebSocket upgrades to subresources such as `pods/exec`. Thus, HTTP GET for a handshake does not mean read-only permission suffices in every configuration. [Kubernetes Feature Gates](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/).

The design must:

- Record client and API server versions.
- Verify feature gates or behavior supported by managed providers.
- Test the actual streaming path.
- Add only the confirmed necessary verbs.
- Monitor audits by subresource, rather than relying on a single fixed verb.

Do not grant wildcards just to avoid understanding why the current client was denied.

### 4.3. RoleBindings and namespace scope

A RoleBinding binds a role to subjects within its namespace; the referenced role may be a namespaced Role or a ClusterRole. That does not turn a RoleBinding into permissions across all namespaces. [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

For tasks in a single namespace, prefer an explicit namespace boundary over granting a broad ClusterRoleBinding and hoping operators pick the right target themselves.

### 4.4. Restricting by Pod name

Kubernetes supports `resourceNames` for `pods/exec`; top-level `create` name-restriction limits do not apply the same way to this subresource. [Restricting resources by name in RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

However, a Pod name is not a UID. In PAM design, consider Pod replacement or name reuse, especially when grants outlive workload lifecycles.

Name-based RBAC also does not restrict:

- Which container inside the Pod.
- Commands and arguments.
- Whether TTY is enabled.
- Session duration.
- Data read inside the container.
- Network connections from the process.

Those boundaries require other mechanisms if mandatory.

## 5. Narrow RBAC example for a lab Pod

### 5.1. Illustrative Role

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pam-exec-billing-session-019
  namespace: billing-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["billing-api-7c89d6f4b5-k9m2q"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec"]
    resourceNames: ["billing-api-7c89d6f4b5-k9m2q"]
    verbs: ["create"]
~~~

The Role allows reading metadata of the specified Pod and `create` permission on the exec subresource under the tested client path assumption. If the real stack checks additional verbs, verify and add only the exact scope, rather than granting all verbs by default.

The manifest does not grant Pod listing, reading Secrets, reading logs, editing workloads, or RBAC administration permissions. Even so, exec can still reach data the container is allowed to use.

### 5.2. Binding to a session identity

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pam-exec-billing-session-019
  namespace: billing-lab
  annotations:
    pam.example.com/grant-id: "GRANT-2841"
    pam.example.com/expires-at: "2026-11-26T14:30:00+07:00"
subjects:
  - kind: User
    name: "pam:session:session-019"
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pam-exec-billing-session-019
  apiGroup: rbac.authorization.k8s.io
~~~

The User name must match an identity produced by a real authentication mechanism. This manifest does not create a user account or issue credentials for that principal.

The annotations in the example are only PAM-convention metadata. They do not cause the RoleBinding to expire automatically. If annotations coordinate revocation, a controller or workflow must enforce, monitor, and verify cleanup.

### 5.3. What the example does not yet guarantee

The RBAC example does not yet form a complete PAM product. It does not yet:

- Validate the business request.
- Perform step-up authentication.
- Approve.
- Restrict to the `app` container inside the Pod.
- Restrict to the exact approved Pod UID.
- Record the session stream.
- Disconnect upon expiration.
- Revoke other bindings.
- Prevent credential use outside monitored paths.

Those requirements must be assigned to concrete enforcement components.

## 6. PAM workflow for an exec session

### 6.1. Proposed state machine

~~~text
REQUESTED
    -> APPROVED
    -> GRANT_ACTIVE
    -> SESSION_OPEN
    -> SESSION_CLOSING
    -> SESSION_CLOSED
    -> ACCESS_CLEANUP_VERIFIED
~~~

States are also needed for denial, expiration before opening, connection failure, recorder loss, and cleanup failure.

Do not use a single `completed` state to obscure differences between "user closed terminal," "stream closed," and "permissions revoked."

### 6.2. Request contents

A request should specify:

- Human or workload identity.
- Reason and work ticket reference.
- Explicitly identified cluster.
- Namespace.
- Pod name, UID, and target container.
- Single-command or shell mode.
- Intended capability needed.
- Time window and maximum duration.
- Owner and approver if required by policy.
- Monitoring, recording, and interruption-handling conditions.

Recording only a Deployment name may be insufficient if the system picks an arbitrary replica. When opening the session, resolve the target by rule and re-verify approved scope.

### 6.3. Example business grant

~~~yaml
grantId: GRANT-2841
requester: operator-017
purpose: Chan doan ket noi cua Billing API
target:
  clusterId: cluster-lab-01
  namespace: billing-lab
  podName: billing-api-7c89d6f4b5-k9m2q
  podUid: pod-uid-example-019
  containerName: app
session:
  mode: interactive
  maximumDurationSeconds: 900
  recordingRequired: true
approval:
  reference: CHG-2841
  state: approved
~~~

This is an illustrative PAM schema, not a built-in Kubernetes object. Every mandatory attribute must map to an actual verification or enforcement mechanism.

If the gateway cannot verify the container or UID as required by design, it should not report that it restricted those exact attributes.

### 6.4. Re-verify immediately before opening the stream

Between approval and connection, the Pod may have:

- Been deleted and recreated.
- Changed owner or been replaced by another deployment.
- Restarted a container.
- Left an executable state.
- Changed the environment the task targeted.

Cross-check the current target against the grant per policy. If there is a time gap between check and connection, evaluate target-substitution risk and how to minimize that gap.

Do not treat a UI UID lookup as an atomic lock for a subsequent name-based exec request.

### 6.5. Session-scoped permissions and credentials

Time-bound credentials, temporary bindings, and a controlling proxy can be combined. Manage all of:

- Permission to open new sessions.
- Credential lifetime.
- Refresh capability.
- Existing bindings.
- Open streams.
- Effective permissions granted elsewhere.

A short-lived credential that refreshes automatically without bounds after the task ends fails the intended JIT lifecycle.

## 7. Choosing the right connection path

### 7.1. Direct access with temporary permissions

The user receives a time-bound credential and calls the API server directly.

Advantages can include compatibility with existing tools and fewer components on the path. However, understand capabilities for session recording, time limits, and dropping open streams.

Do not promise recording or command control if the architecture only provisions a RoleBinding and hands out a kubeconfig.

### 7.2. Through a PAM gateway or broker

~~~text
User
    |
    v
PAM Gateway: authentication + grant + target verification
    |
    v
Session control / recorder
    |
    v
API server: Kubernetes authentication and authorization
    |
    v
Kubelet / runtime
    |
    v
Target container
~~~

A gateway can support task-based checks, time management, and stream recording if the product genuinely supports them. These capabilities must be tested on both interactive and non-interactive paths.

A gateway that only issues credentials and lets clients connect directly does not see stream contents.

### 7.3. Avoiding gateway bypass paths

If the goal requires all execs through a recorder, check:

- Do users hold other credentials permitting direct exec?
- Can the API endpoint be called outside the managed path?
- Does a broad group still hold equivalent permissions?
- Are there old kubeconfigs or shared ServiceAccounts?
- Are there separate node, kubelet, or runtime access paths?
- Can other tools open the same subresource without passing through the gateway?

A single network architecture need not fit every cluster. However, prove that out-of-band paths do not break claimed guarantees.

### 7.4. The broker is a privileged asset

The broker needs enough permissions to provision or execute approved sessions, yet should not have unrestricted access on every cluster for convenience.

If impersonation or delegation mechanisms are used, restrict which principals and scopes the broker may represent. Do not treat an identity header sent by a client as proof.

Audits must preserve requester, broker principal, and effective identity, rather than logging only a shared ServiceAccount for everyone.

## 8. JEA and command restrictions

### 8.1. RBAC is not a shell command filter

Kubernetes RBAC can allow `pods/exec`, yet does not decide the list of commands typed inside a shell. API permissions and command policy are two distinct layers. [Securing production debugging in Kubernetes](https://kubernetes.io/blog/2026/03/18/securing-production-debugging-in-kubernetes/).

If requirements permit only one specific diagnostic, consider:

- Diagnostic tools with narrow APIs.
- A one-shot operation with verified executable and arguments.
- Separately managed operational Jobs.
- A gateway that understands and controls actions within actual capability.
- Diagnostic environments separated from production data when appropriate.

Do not label something "read-only exec" merely because the user promises not to modify anything.

### 8.2. Command-string allowlists easily fail

Allowing only a program name is insufficient if that program can:

- Spawn a shell or subprocess.
- Read arbitrary files.
- Write files or open network connections.
- Load user-controlled scripts, plugins, or configurations.
- Evaluate executable expressions.

If a shell is placed on an allowlist, checking only the initial command usually fails to constrain subsequent actions.

Policies should describe capabilities needed for the job and suitable enforcement points. Argument validation must follow program semantics, not just string concatenation or blocking a few characters.

### 8.3. Read permissions still carry impact

A read command can print credentials, customer data, or internal information to the terminal. The recording then becomes a sensitive copy.

Do not let users run commands dumping the entire environment or entire filesystem just to check one parameter. Prefer diagnostics with minimal necessary output.

### 8.4. Container hardening helps reduce impact

Evaluate process identity, capabilities, privilege escalation, mounts, filesystems, and appropriate runtime boundaries. Pod Security Standards describe control levels for Pod configurations; they do not replace controlling who can open sessions and for what purpose. [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

A container not running as root can still read data or use credentials accessible to the application account. Do not treat non-root as a guarantee that all exec operations are harmless.

## 9. API audits and session recording

### 9.1. Three distinct evidence sources

| Source | Can help determine | Should not be assumed to include |
| --- | --- | --- |
| API audit | Principal, target, subresource, context, and request result per configuration | Everything typed inside a shell |
| Stream recording | Input/output data observed by the recorder | Background processes and out-of-band side effects |
| Runtime telemetry | Processes, syscalls, or activities supported by sensors | Initiating human identity without a correlation chain |

An API log recording the initial `sh` launch is not a history of all subsequent commands. A terminal video also does not prove every effect of processes inside the container.

### 9.2. Limits of API audits

Kubernetes audits have Metadata, Request, and RequestResponse levels along with request stages. Metadata does not record request or response bodies; policies evaluate by first matching rule. Choosing a higher level should not be interpreted as automatically providing a terminal recorder. [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Test actual fields captured for exec sessions on the target cluster. Do not infer coverage solely from audit level names.

### 9.3. Illustrative policy fragment

~~~yaml
- level: Metadata
  resources:
    - group: ""
      resources:
        - "pods/exec"
~~~

This is only one rule element to integrate into a managed policy, not a complete policy replacing cluster-wide configuration.

Do not restrict the rule to a single verb if the goal is capturing every exec path supported by the cluster. Consider rule ordering so an earlier rule does not drop critical events.

Metadata does not mean completely non-sensitive data. URIs, resource names, or initial arguments can carry information that should not be public. Avoid passing secrets directly in command arguments.

### 9.4. Correlating audits with in-container activity

To link runtime behavior back to callers, real correlation mechanisms are required. Proximity in time and same Pod name are insufficient when multiple sessions coexist.

Kubernetes designs for propagating exec audit IDs also highlight the gap between API-server identity and runtime telemetry. Support must be verified by deployed versions and components, not assumed on every cluster. [Exec session identity propagation design](https://www.k8s.dev/resources/keps/6035/).

In operations, record the confidence level of correlation: direct by identifier, rule-based with assumptions, or unlinked.

### 9.5. Recording must cover modes requiring governance

Test separately:

- TTY and non-TTY.
- With stdin and without stdin.
- One-shot commands and shells.
- Reconnections.
- Different clients.
- Supported streaming protocols.
- Streams with binary data.
- Sessions with multiple output channels.

Do not treat a browser-based shell recording demo as proof that all exec requests are fully recorded.

If recording is mandatory, define behavior when the recorder fails to initialize or stops mid-session.

## 10. Minimum evidence for a session

### 10.1. Before opening

- Authenticated identity.
- Work ticket and grant ID.
- Policy or approval decision.
- Cluster, namespace, Pod, and container.
- Pod UID and target details at check time.
- Effective permissions and grant method.
- Duration and recording requirement.

### 10.2. During the session

- Session ID.
- Effective principal.
- Open timestamp.
- Linkable audit IDs.
- Recorder status.
- Target changes or connection errors.
- Critical actions observed by sources.
- Extension or revocation decisions.

### 10.3. Upon closure

- Close timestamp and reason.
- Whether the stream closed or the client merely disconnected.
- Status of permission to open new sessions.
- Binding and credential cleanup.
- Recording location with appropriate integrity checks.
- Remaining side effects needing handling.
- Post-review results and exceptions.

Example normalized PAM event:

~~~json
{
  "event": "kubernetes_exec_session_closed",
  "sessionId": "session-019",
  "grantId": "GRANT-2841",
  "requester": "operator-017",
  "clusterId": "cluster-lab-01",
  "namespace": "billing-lab",
  "podName": "billing-api-7c89d6f4b5-k9m2q",
  "podUid": "pod-uid-example-019",
  "containerName": "app",
  "closeReason": "grant_expired",
  "streamState": "closed",
  "newExecAccess": "denied_verified",
  "recordingState": "stored",
  "cleanupState": "verified"
}
~~~

This is a proposed PAM business event, not a native Kubernetes record. Populate `verified` states only when corresponding checks have occurred.

## 11. Revoking and terminating open sessions

### 11.1. Distinct tasks requiring separate management

~~~text
Preventing new sessions
    differs from
Closing existing streams
    differs from
Stopping processes and handling created impacts
~~~

Deleting bindings or expiring credentials should not be assumed to guarantee established streams drop immediately. Test stack behavior and have a connection-management component if policy requires time-based disconnection.

### 11.2. Time limits at the right points

You may need:

- Grant expiration in the PAM system.
- Credential expiration.
- Session duration limits at the gateway.
- Appropriate idle timeouts.
- Mechanisms blocking refresh.
- Controllers cleaning up bindings.
- Alerts on cleanup failure.

An `expires-at` annotation only describes intent without an enforcing component. An expired token only addresses part of the access lifecycle.

### 11.3. Closing the stream does not undo actions

During a session, a user may have:

- Modified files on a volume.
- Started background tasks.
- Sent data out.
- Created connections to other systems.
- Used workload credentials.
- Altered application data.

Do not assume losing a terminal stops every process or reverts side effects. Inspect and remediate according to incident scope.

Restarting or replacing the Pod also does not fix data written to persistent volumes or copied credentials. Recovery decisions must be based on actual impact.

### 11.4. Do not treat deleting a Pod as the default logout button

Deleting a production Pod can cause disruption and does not resolve side effects outside the Pod.

Designs need a termination path suited to the session management system. If response measures require replacing or stopping workloads, follow a runbook with impact assessment and corresponding authority.

### 11.5. Checking remaining permissions

After revocation, check:

- Can the principal obtain new credentials?
- Can a new exec be opened to the same or another Pod?
- Were temporary bindings cleaned up for the exact object?
- Are broad permissions held via groups or other bindings?
- Does the gateway automatically reopen streams?
- Are old sessions or processes still running?

Revoking one binding is insufficient if the principal still holds equivalent capabilities elsewhere.

## 12. Equivalent permission paths to inventory

### 12.1. Modifying or creating workloads

Permissions to create or modify workloads can create access paths to other resources and identities in the namespace. Kubernetes RBAC good practices highlight risks from workloads using ServiceAccounts, mounting Secrets, and related resources. [Good practices for Kubernetes RBAC](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Thus, someone barred from exec who can still edit images, commands, or privileged workloads may retain equivalent or broader impact capability.

### 12.2. Paths outside the managed exec API

Review separately permissions for:

- Node access.
- Kubelet or runtime access.
- Using debug containers.
- Attach.
- Port-forward.
- Creating jobs capable of reading the same volumes.
- Editing administrative tools or gateways.
- Administering RBAC and authentication mechanisms.

Not every environment has every path. Inventories must rely on actual configuration, not infer from a standard command checklist.

### 12.3. Break-glass

If emergency exec access is needed when the main PAM fails:

- Use dedicated identities, not untraceable shared accounts.
- Define activation conditions.
- Limit clusters and duration as feasible.
- Store evidence on an appropriate independent path.
- Revoke and reconcile after use.
- Test periodically.

Break-glass should not become a routine path to skip approvals or recording.

## 13. Checking permissions and behavior in the lab

### 13.1. Confirming context and Pod

Before testing, verify kubeconfig targets the right cluster and namespace. You can read the lab Pod's UID with a read-only command:

~~~sh
kubectl --context lab-pam -n billing-lab get pod billing-api-7c89d6f4b5-k9m2q -o jsonpath='{.metadata.uid}'
~~~

Compare the result with the approved target. This is a pre-operation check, not an automatic UID lock for subsequent requests.

### 13.2. Checking authorization

`kubectl auth can-i` supports checking actions, resources, and subresources. It helps verify API permissions, yet does not replace real connection tests and checking other PAM layers. [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Example:

~~~sh
kubectl --context lab-pam -n billing-lab auth can-i create pods/billing-api-7c89d6f4b5-k9m2q --subresource=exec
~~~

Test another Pod as well to confirm name-based boundaries if that is the chosen design.

Do not use a broad admin account to test and then infer that restricted users behave the same way. If using impersonation in administrator tests, understand `impersonate` permissions and ensure context reflects the exact subject under test.

### 13.3. End-to-end testing

After permission checks, try a benign command on a lab container with suitable tools. Verify:

- Grant decision.
- Correct Pod and container.
- Stream works.
- Audit is captured.
- Recording matches mode if mandatory.
- Closure and cleanup.

A `yes` result from `can-i` does not prove the recorder works or no bypass paths exist.

## 14. Acceptance testing matrix

| Scenario | Expected result |
| --- | --- |
| Valid grant, right target, conditions met | Opens session within designed scope |
| No grant yet calling gateway | Denied |
| Principal calls API directly outside mandatory path | Blocked per access model |
| Change namespace | Does not open session outside scope |
| Change Pod name | Restricted per RBAC or enforcing policy |
| Same Pod name but UID changed | Handled per target policy, not treated as the old object |
| Select another container in same Pod | Controlled at designed layer, not attributed to Pod-level RBAC |
| Use another client or streaming protocol | Still meets required authorization and recording |
| Grant expired before opening | Does not issue or open new session |
| Grant expires while stream is open | Gateway enforces published termination behavior |
| Binding deleted while session is open | Check new sessions and old stream separately |
| Recorder fails to initialize | Executes mandatory policy or defined exception |
| Recorder lost mid-session | Clear handling behavior and status evidence exist |
| Run non-TTY command | Not missed just because it is not an interactive terminal |
| Two people enter one Pod concurrently | Audits and recordings are not misattributed |
| Pod or container restarts | Does not automatically reconnect to new target outside conditions |
| Principal holds another broad binding | Effective permissions exceeding design detected |
| User drops network | Distinguishes client disconnect from completed cleanup |

Failures due to missing executables, non-running containers, or network errors do not prove authorization properly denied the request. Each negative test must identify its expected failure reason.

## 15. Practice exercise: Billing diagnostic session

### 15.1. Context

Billing API experiences internal connectivity errors. The on-call team currently uses a shared kubeconfig with exec permissions across multiple namespaces.

Change requirements:

- Each session is traceable to a specific individual.
- Only the `app` container of an approved Pod may be accessed.
- Sessions are time-bound.
- No direct Secret-reading or workload-editing permissions are granted for this task.
- API audits and recordings exist as required.
- Mechanisms exist to terminate streams and verify revocation.
- A plan exists for handling Pod replacement.

### 15.2. Design deliverables

1. Diagram of identities, gateway, and API path.
2. Grant schema with cluster, namespace, Pod, UID, and container.
3. Appropriate Role and binding, plus remaining limitations.
4. Mechanisms enforcing container selection and session duration.
5. How direct paths bypassing recording are prevented.
6. Plan for protecting credentials and kubeconfigs.
7. Chain of audits, recordings, and correlation.
8. Runbook for revocation, stream termination, and cleanup.
9. Test matrix with expected outcomes.
10. Break-glass procedure if the primary system is unavailable.

### 15.3. Questions to answer

- If a user changes the container option, which component blocks it?
- If a Pod is recreated with the same name, how does the grant handle it?
- If a user opens two sessions, how do limits and recording apply?
- If a binding is deleted yet the stream keeps running, who closes the stream?
- If processes inside the container stay running after the stream closes, how are they detected?
- If workload credentials may have been exposed, where must they be evaluated and revoked?
- If old shared kubeconfigs still exist, what guarantees remain in the new workflow?

An acceptable solution pairs every guarantee with an enforcement point and a verification test. Never substitute an annotation, role name, or operator promise for a control mechanism.

## 16. Common mistakes and corrections

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Granting cluster-admin for diagnostic convenience | Scope goes far beyond exec needs | Use task-scoped permissions and check effective permissions |
| Treating exec as read-only permission | Can execute code and use workload resources | Evaluate capabilities inside the container |
| Removing pods/exec from only one Role | Permissions may persist from other bindings | Review all principals and groups |
| Logging API audits and claiming full session recording | Lacks evidence of full session contents | Design a recorder and state limits |
| Using Pod name as a durable identifier | Can access replacement objects | Check UID and policy when target changes |
| Setting expiration annotations without a controller | Temporary permissions become stale standing access | Enforce cleanup and monitor failures |
| Using regex to block a few dangerous commands | Fails to restrict full shell capability | Choose narrow operations and proper enforcement points |
| Token expiration reported as session closed | Stream may not have terminated | Manage and test existing connections |
| Deleting Pods as default logout | Causes disruption and fails to revert external effects | Use proper termination mechanisms and response runbooks |
| Storing secret-containing output in broad-access recordings | Creates another data leak source | Limit output and protect recordings |

## 17. Operational metrics

Useful metrics:

- Number of principals still holding standing exec permissions.
- Percentage of sessions linked to an individual or workload and a grant.
- Percentage of sessions with a verified specific target.
- Number of sessions opened outside mandatory paths.
- Recording success rate across session modes.
- Number of sessions in unknown state after interruption.
- Time from revocation decision to inability to open new sessions.
- Stream termination time against policy.
- Number of temporary bindings not cleaned up on time.
- Break-glass post-review completion rate.
- Number of cases where Pod replacement altered the access target.
- Retest rate after client, API server, or gateway changes.

Denominators and scope must be clear. "100% of execs recorded" is meaningful only if it covers all clients, protocols, non-TTY modes, and paths within the guarantee.

## 18. Self-check questions

**Without get Secret permission, is it safe to grant exec?**

No. The container may already hold data or credentials its processes are permitted to use.

**Does RBAC by Pod name restrict container and command?**

No. Those requirements need another enforcement layer if they are mandatory boundaries.

**Can one verb always be assumed for exec across every cluster?**

Do not assume. Cross-check client, server, protocol, and actual feature gates.

**Is RequestResponse a terminal recorder?**

Do not treat it as one. Verify actual captured data and design dedicated recording for session streams.

**Do expiration annotations make RoleBindings auto-expire?**

No. Annotations in the examples are metadata only; an enforcing component and cleanup checks are required.

**Does revoking permission to open new execs prove old streams closed?**

No. Check new permissions and existing connections separately.

**Does closing a stream revert modified files or copied credentials?**

No. Impacts must be investigated and handled separately.

**Why also examine Pod-creation and workload-editing permissions?**

They can create paths to identities, data, and execution environments even when direct exec paths are restricted.

A well-governed Kubernetes exec session needs an explicit target, dedicated identity, just-enough permissions, enforced session lifecycle, and evidence aligned with observability capabilities. In PAM, RBAC is part of that boundary; stream control, credentials, in-container data, and equivalent access paths determine the rest.
