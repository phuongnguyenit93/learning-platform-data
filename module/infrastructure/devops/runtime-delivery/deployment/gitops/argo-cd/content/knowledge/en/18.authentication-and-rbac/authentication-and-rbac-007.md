# Restricting Exec, Logs, and Child Resource Operations on Need

Someone allowed to view an Application's status does not necessarily need to read all logs, open a shell inside a container, or delete a Pod to troubleshoot an incident. These needs carry different impacts and scopes, even though they all appear inside Argo CD's same resource tree.

Permission design should start from operational duties: what to observe, on which applications, whether runtime mutations are required, and when those permissions are revoked. Do not use a single generic operations role with every action just so every button in the UI stays active.

This lesson belongs to the **Authentication and RBAC** chapter of module **DEVOPS_ARGO_CD**, focusing on separating logs/exec permissions, scoping update/delete for resources beneath an Application, and verifying those boundaries in the lab.

## 1. Separate Need Levels Before Writing Policies

| Need | Argo CD capability to evaluate | What does not need automatic granting |
|---|---|---|
| View status, resource tree | `applications/get` | `logs`, `exec`, or live edits |
| Read logs for investigation | `applications/get` and scoped `logs/get` | Container terminal |
| Run diagnostics inside container | `applications/get` and scoped `exec/create` | Editing Application or deleting workloads |
| Delete a Pod so controller recreates it | Scoped fine-grained resource `delete` | Deleting Application or all kinds |
| Restart Deployment via action | Specific resource action | All resource actions or broad `update` |
| Intentionally edit a live object | Scoped fine-grained resource `update` | All fields/objects in the application |

This classification locks down requirements. Effective permissions must still be cross-checked against default policy, other groups/roles, and version configuration.

### Write a reviewable responsibility statement

For example: "The support group can read logs of Application `catalog-api-staging`, does not need a terminal, and cannot edit/delete the Application."

This statement makes selecting resource/action/object clearer than a request to "grant support permissions." If another capability must be added, record the reason and added scope rather than opening wildcards for the entire role.

## 2. Logs Permission Is Separate from Reading Applications

Example log-reader role for one app:

```csv
p, role:catalog-log-reader, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-log-reader, logs, get, catalog-staging/catalog-api-staging, allow
g, org:catalog-support, role:catalog-log-reader
```

The object here is `project/Application` in the control plane Application CR model. It is not `namespace/Pod`.

Current server code reads the Application with a permission check and additionally checks `logs/get` when handling Pod logs. This is why both capabilities must be distinguished. [Pod logs API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/application.go).

### Query filters are not permission boundaries

Example targeted read command:

```bash
argocd app logs catalog-api-staging --container api --tail 50 --since-seconds 600
```

Selecting container, line count, and time window reduces the data viewed. They do not turn an app-wide policy into a policy allowing only one container or only 50 lines.

The CLI supports these query filters depending on version. [argocd app logs](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_logs/).

### Logs can contain data requiring reader restrictions

Workload logs can contain business data or sensitive values logged accidentally by the application. Read-only access does not mean everyone should view that content.

Do not rely on the UI masking Kubernetes Secret data to assume sensitive strings logged by the application itself are masked the same way. Classify applications and investigation needs before opening logs across an entire project.

## 3. Exec Is Runtime Execution Permission

Example terminal role for a single app:

```csv
p, role:catalog-terminal, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-terminal, exec, create, catalog-staging/catalog-api-staging, allow
g, org:catalog-runtime-operators, role:catalog-terminal
```

The current web terminal checks Application read access, `exec/create` permission, and the Pod's relationship to the application before opening a session. [Terminal handler](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/terminal.go).

### App scope is not command scope

An `exec/create` policy does not express an allow-list like "can only run `id` and read one file." Anyone with a shell can execute within the container's runtime privileges and access whatever resources the container can reach.

Naming a role `readonly-terminal` does not create a read-only terminal. A read-only root filesystem or non-root container also does not automatically prevent all network, CPU, mounted data, or environment credential impacts.

### Permissions can follow workload credentials

If a Pod has a ServiceAccount token or other credentials, execution inside the container may allow using whatever capabilities those credentials grant. Therefore, you must review the target workload, not just Argo CD policies.

Kubernetes provides ServiceAccount and automatic token-mounting mechanics; those configurations belong to the Pod's runtime. [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

When the goal is solely reading logs or status, granting only those capabilities avoids opening an unnecessary execution path.

## 4. Separating Feature Flags, Argo CD RBAC, and Kubernetes Permissions

For the terminal to work, multiple conditions are needed beyond a single policy line:

```mermaid
flowchart TD
    A[Identity authenticated] --> B[applications/get and exec/create]
    B --> C[Web terminal enabled]
    C --> D[Pod/container in scope and running]
    D --> E[Appropriate Kubernetes API connectivity and permissions]
    E --> F[Shell exists in container and is permitted by config]
```

These are conditions to verify, without promising every implementation evaluates them in this exact diagram order.

Feature configuration snippet:

```yaml
data:
  exec.enabled: "true"
  exec.shells: "sh"
```

Only edit in the installation's owning source and apply/reload per version instructions. Do not enable it on a shared system just to run a single permission test.

Official documentation notes that feature flags, shells, and Kubernetes permission requirements can vary by version/execution path. [Web-based Terminal](https://argo-cd.readthedocs.io/en/stable/operator-manual/web_based_terminal/).

### Shell allow-list is not a command allow-list

`exec.shells` selects which shells Argo CD tries when starting a session. Once a shell opens, what it can run depends on runtime; removing `bash` from the list does not make `sh` read-only.

If organizational requirements dictate running only a predefined diagnostic operation, consider a reviewed workflow or action instead of granting an interactive shell.

### Do not open broad cluster permissions over a terminal error

An error may stem from a container lacking a shell, a non-running Pod, a proxy dropping the connection upgrade, or the executing identity lacking API permissions. Identify the failing layer before editing Roles/ClusterRoles.

Kubernetes permissions for the server/target credential should be designed by namespace and installation model. Do not copy a cluster-wide wildcard `apiGroups` rule before identifying the required request.

## 5. Fine-Grained Update/Delete of Child Resources

Update/delete requests for resources beneath an Application use the action format:

```text
<action>/<group>/<kind>/<namespace>/<name>
```

Example allowing Pod deletion in one namespace belonging to the right app:

```csv
p, role:catalog-pod-recycler, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-pod-recycler, applications, delete//Pod/catalog-staging/*, catalog-staging/catalog-api-staging, allow
```

Reading the two scopes:

| Component | What it restricts |
|---|---|
| Object `catalog-staging/catalog-api-staging` | Application evaluated for permission |
| `delete//Pod/catalog-staging/*` | Operation, API group, kind, namespace, and resource name |

The empty group of Pod produces `//`. `v1` is Pod's `apiVersion`, not an API group to place here.

### Choose specific names or justified prefixes

Pod names generated by Deployments change dynamically. If using a pattern, document why the pattern covers only the intended Pods while keeping the Application object specific.

Do not use `delete/*` to avoid dealing with dynamic names. That pattern can cover other resource kinds besides Pods.

Example updating a specific ConfigMap, if a workflow genuinely requires it:

```csv
p, role:diagnostic-config-editor, applications, update//ConfigMap/catalog-staging/diagnostic-flags, catalog-staging/catalog-api-staging, allow
```

This permission restricts object identity; it is not a policy restricting edits to a single data key. If field-level restrictions are needed, use a design/policy capable of expressing that requirement.

## 6. Check Inheritance Configuration Before Concluding Scope

The fine-grained default in newer versions separates Application `update`/`delete` from child resource `update`/`delete`. Older versions or options preserving inheritance can behave differently.

Field to inspect per version:

```text
server.rbac.disableApplicationFineGrainedRBACInheritance
```

When evaluating child resource requests, current server code follows different branches depending on the inheritance setting. [Live resource permission handling](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/application.go).

### Do not test only the allowed path

If the design allows deleting Pods but not deleting the Application, test each separately:

```text
applications / delete / project/app
applications / delete//Pod/namespace/name / project/app
applications / delete/apps/Deployment/namespace/name / project/app
```

These three requests mean different things. One successful Pod deletion does not prove the other two permissions are denied.

### Application deletion has its own lifecycle

Granting Application `delete` can permit cascading deletion depending on app configuration/finalizers. Do not use a child-resource deny as a data protection mechanism when the same principal holds another path to delete the Application.

Similarly, retention annotations like Prune/Delete for sync paths or Application cleanup do not replace policies for direct resource deletion. Permission limits must be verified against the exact request being used.

### Read globs across all components

Argo CD glob matching does not treat `/` as a filesystem separator. Include full group/kind/namespace/name and test lookalike strings that must be blocked.

Fine-grained syntax, inheritance changes, and glob notes are described in [RBAC — Fine-grained Permissions](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#fine-grained-permissions-for-updatedelete-action).

## 7. Resource Actions Can Fit Better Than Broad Edit Permissions

If the need is restarting a Deployment via a provided action, it can be expressed as:

```csv
p, role:catalog-restarter, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-restarter, applications, action/apps/Deployment/restart, catalog-staging/catalog-api-staging, allow
```

This is permission to invoke a named action, distinct from updating any Deployment or any field in the app.

However, the object remains the Application. For this action form, do not append namespace/Deployment name to the action path assuming you created a newly supported instance-level restriction.

### Actions require reviewing both content and scope

Depending on its definition, an action can modify resources or create related resources. Granting `action/*` is not equivalent to granting only restart.

Verify which actions exist in your version and what changes they perform. [Resource Actions](https://argo-cd.readthedocs.io/en/stable/operator-manual/resource_actions/).

If one app contains multiple workloads yet only one workload may be operated on, reconsider Application boundaries or a dedicated controlled workflow. Do not assume every granular restriction requirement can be expressed in a short RBAC string.

## 8. Live Mutations Must Reconnect to Git

A resource edit via UI or action can make live state differ from desired state. When self-heal or the next sync runs, Argo CD may restore the declared configuration per corresponding policy.

That does not mean live changes have no impact. A scale, restart, or patch can affect workloads before reconciliation runs again.

| Need | Handling approach to define |
|---|---|
| Permanent config change | Edit declarative source and review/sync |
| Temporary diagnostic operation | Scoped role/action, log purpose and time |
| Emergency mitigation via live patch | Record actual change and bring final state back to owning source |
| Delete Pod so controller recreates it | Review availability and consumer impact before operating |

Do not grant broad `sync` to fix an `exec` error; likewise, do not grant broad `update` just because a desired action is not yet supported.

### Revoking permissions and ending sessions are two checks

When removing terminal permission, verify new session-open requests are blocked and assess already-open sessions per your version's actual behavior. Do not assume a fresh `can-i` fully describes the state of all existing connections.

For temporary access, record owner, scope, end time, and revocation verification method. Naming a group "temporary" does not create an automatic expiration mechanism.

## 9. Role Matrix by Operational Need

A starting breakdown:

| Role | `get` Application | `logs/get` | `exec/create` | Delete Pod | Update app |
|---|---|---|---|---|---|
| `metadata-reader` | Yes | Not granted | Not granted | Not granted | Not granted |
| `log-reader` | Yes | Yes on needed app | Not granted | Not granted | Not granted |
| `terminal-operator` | Yes | Per separate need | Yes on needed app | Not granted | Not granted |
| `pod-recycler` | Yes | Per separate need | Not granted | Yes by kind/ns/name | Not granted |

"Not granted" refers to the role being designed. A user's total permissions may still come from other global/default/project roles.

### Default readonly may already grant broad logs

Do not use built-in `readonly` as a base and sprinkle random denies trying to turn it into a metadata-only role. Read your version's default policy and built-in permissions; default permissions have their own effective rules.

A smaller config in a new role does not reduce existing broad permissions. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Objects by Application namespace

Examples in this lesson use `project/app` for Applications in the control plane. If an Application CR sits in another namespace per the corresponding feature, the object may be `project/application-namespace/app`.

The namespace inside a child-resource action is the target resource's namespace; the namespace in the object identity is where the Application CR lives. Do not swap these two positions.

## 10. Lab: A Workload Emitting Logs and Providing a Shell to Observe

Use a dedicated Argo CD instance and `access-lab` namespace for practice. Prepare reader/log-reader/terminal identities via a working authentication mechanism; do not use an admin session to stand in for the roles.

In this lesson, the lab administrator deploys the workload and provisions baseline permissions. Role testers only run operations they have been granted. Do not attach business Secrets or automatic ServiceAccount tokens to the lab workload.

### 10.1. Deployment manifest

In path `labs/runtime-access` of the lab repository:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: access-demo
  namespace: access-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: access-demo
  template:
    metadata:
      labels:
        app: access-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - while true; do echo access-lab-heartbeat; sleep 10; done
          resources:
            requests:
              cpu: 5m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
```

The sample image uses a specific tag from the official image list; real environments can use an admin-verified mirror/digest. [Official BusyBox image metadata](https://raw.githubusercontent.com/docker-library/official-images/master/library/busybox).

These runtime settings reduce the lab's reliance on filesystem write permissions or credentials. They do not turn `exec` into a read-only capability in the RBAC sense.

### 10.2. Lab Project and Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: access-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: access-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: access-demo
  namespace: argocd
spec:
  project: access-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/runtime-access
  destination:
    server: https://kubernetes.default.svc
    namespace: access-lab
```

Replace repository with your real source; the target namespace is pre-provisioned. The allow-list includes child kinds observed in the lab model.

The lab administrator commits/pushes, creates project/Application, reviews, and syncs. Confirm the Deployment/Pod is running and logs show the heartbeat string before running permission tests.

### 10.3. Declare three independent roles

Lab-specific policy excerpt:

```yaml
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:lab-metadata, applications, get, access-lab/access-demo, allow
    p, role:lab-logs, applications, get, access-lab/access-demo, allow
    p, role:lab-logs, logs, get, access-lab/access-demo, allow
    p, role:lab-terminal, applications, get, access-lab/access-demo, allow
    p, role:lab-terminal, exec, create, access-lab/access-demo, allow
    g, org:lab-metadata-readers, role:lab-metadata
    g, org:lab-log-readers, role:lab-logs
    g, org:lab-terminal-operators, role:lab-terminal
```

Group values must match the prepared lab identities. The default role in the example has no extra broad policies. Do not overwrite a shared system's RBAC with this stripped-down snippet.

## 11. Lab: Verifying Logs and Exec Separately

### 11.1. Verify identity before each test group

Use a dedicated session/context logged into the right group, not overridden by another automation token. Read user info and query permissions:

```bash
argocd account get-user-info
argocd account can-i get applications access-lab/access-demo
argocd account can-i get logs access-lab/access-demo
argocd account can-i create exec access-lab/access-demo
argocd account can-i delete applications access-lab/access-demo
argocd account can-i update applications access-lab/access-demo
```

`can-i` does not perform actual delete/update operations. [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Expectations per lab role:

| Role | Read app | Read logs | Open exec | Delete/update Application |
|---|---|---|---|---|
| `lab-metadata` | Allow | Deny | Deny | Deny |
| `lab-logs` | Allow | Allow | Deny | Deny |
| `lab-terminal` | Allow | Deny | Allow | Deny |

If results differ, investigate effective permissions and identity before trying runtime checks. Do not add wildcards to force the table to match.

### 11.2. Test logs with role `lab-logs`

```bash
argocd app logs access-demo --container observer --tail 5
```

Record the heartbeat string and confirm the role lacks terminal access. Repeat the logs request under the metadata role to verify policy denial without needing to open a shell to prove logs permissions are right.

If `can-i` allows yet no logs appear, inspect the Pod/container, running state, tail/time filters, and Kubernetes API permissions of the execution path. Do not treat every empty output as an RBAC error.

### 11.3. Prepare terminal at the lab platform layer

The administrator verifies feature flags, shells, and Kubernetes permissions/connectivity per installation method/version. If the feature is not enabled for the lab, RBAC verification remains valid, though runtime terminal operation cannot yet be concluded to work.

Do not grant a broad ClusterRole to testers to bypass a server-path error. Argo CD principal permissions and the identity the server uses toward the cluster are two separate layers.

### 11.4. Test terminal with role `lab-terminal`

In the UI, open the lab's exact Application/Pod/container `observer` and run simple observation commands:

```sh
id
pwd
echo terminal-lab-ok
exit
```

Record that the session opened and closed on the intended workload, without reading environment/credentials or out-of-scope data. Do not edit files, install tools, or generate load to verify terminal access.

Next, verify `lab-logs`/`lab-metadata` roles cannot open a terminal through the corresponding path. A missing UI button is not full evidence; check permission results and actual responses when needed.

### 11.5. Test out-of-scope objects using permission queries

```bash
argocd account can-i get logs access-lab/another-app
argocd account can-i create exec another-project/access-demo
```

The goal is catching accidental widening of app/project scope. You do not need to create or access another team's workloads to test this boundary.

## 12. Lab: Testing Child Resource Permissions Without Deleting Real Workloads

Prepare a local test policy or admin-reviewed lab role:

```csv
p, role:lab-pod-recycler, applications, get, access-lab/access-demo, allow
p, role:lab-pod-recycler, applications, delete//Pod/access-lab/*, access-lab/access-demo, allow
```

Build a matrix of requests that must evaluate differently:

| Resource/action/object | Role expectation |
|---|---|
| `applications / delete//Pod/access-lab/access-demo-example / access-lab/access-demo` | Allow per pattern |
| `applications / delete/apps/Deployment/access-lab/access-demo / access-lab/access-demo` | Deny |
| `applications / delete//Pod/another-lab/example / access-lab/access-demo` | Deny |
| `applications / delete / access-lab/access-demo` | Deny |
| `applications / update/apps/Deployment/access-lab/access-demo / access-lab/access-demo` | Deny |

Use a policy checker or suitable lab identity, for example:

```bash
argocd account can-i 'delete//Pod/access-lab/access-demo-example' applications access-lab/access-demo
argocd account can-i 'delete/apps/Deployment/access-lab/access-demo' applications access-lab/access-demo
argocd account can-i delete applications access-lab/access-demo
```

The example Pod name only tests matching; a `can-i` result does not prove that Pod exists or belongs to the app's resource tree.

### If runtime Pod deletion testing is needed

This is an optional step strictly for a lab workload whose impact has been approved. Record the Pod/UID beforehand, expect the controller to spin up a new Pod, and note potential downtime for a single-replica app.

Do not use force delete, do not delete the Deployment, and never use this exercise to operate on production. Afterward, verify the new Pod, confirm the Deployment remains intact, and check reconciliation status.

The lesson's primary goal is met by the non-destructive matrix; you do not need real deletions just for a "success" screenshot.

### Ending lab permissions

Revoke temporary groups/roles or credentials via the path used to grant them, then verify fresh requests. Close terminal sessions and confirm the state of related connections per system mechanics.

Record remaining lab resources and the revocation owner. Do not elevate an observer role to admin to clean up the lab; cleanup can be performed by a properly scoped lab admin identity.

## 13. Troubleshooting Errors and Maintaining Need-Based Permissions

| Observation | What to read before changing permissions |
|---|---|
| Can view app but logs are blocked | `logs/get` on the right object and effective permissions |
| Logs permitted yet return empty | Container, time/tail, Pod state, and runtime API permissions |
| Exec denied | `applications/get`, `exec/create`, and actual identity |
| `can-i` exec allows yet terminal does not open | Feature flag, Pod/container, shell, transport, and Kubernetes permissions |
| Terminal reaches beyond intended scope | Object identity, app grouping, and other broad policies |
| Only wanted restart yet can edit more | Specific action vs. `update`/`action` wildcards |
| Can delete Pods and can also delete Application | Inheritance, default/global role, or where app `delete` was granted |
| Live patch reverts to old source | Sync/self-heal and whether desired source was updated |
| Removed group yet active session persists | Claims/session/connections and session termination process |
| Policy reverted unexpectedly | Which Helm/Kustomize/GitOps source owns RBAC |

### Recording sufficient evidence

Keep subject/role, Application, action, resource identity, timestamp, and result. Do not attach tokens or sensitive log contents just to prove a user has access.

If terminal actions must be audited, verify what the audit/logging system actually captures. A session-open event is not by itself a full transcript of every command and byte inside the session.

### Reviewing when application runtime changes

An `exec` role previously approved for a credential-free workload may need re-review once the Pod gains Secrets, a privileged ServiceAccount, or new data access paths.

Similarly, bundling multiple workloads into a single Application can widen logs/exec scope since objects are Application-based. Application organization decisions should be evaluated alongside runtime access policies.

## 14. Target Outcomes

You should be able to pick the right observation or mutation capability for each task, write separate logs/exec policies, and verify child-resource update/delete using accurate actions/objects and inheritance settings.

Well-scoped permissions still need verification against workload runtime, aggregate policies, and the Kubernetes execution path. With a verification matrix and sound revocation procedures, operations teams can investigate applications without granting a broad permission set just to keep every UI button enabled.