# Separating API Permissions from Host or Process Access Permissions

## A Workload Has Multiple Identity and Permission Layers

In Kubernetes, an application can simultaneously interact with the Kubernetes API, read configuration files inside a container, connect to a database, and run on a specific node. Each action passes through a different permission control layer. A ServiceAccount with permission to read Pods via the API does not automatically make a process run as root inside the container; conversely, a process running with UID 0 inside a container does not automatically have permission to call the Kubernetes API to read Secrets or delete Deployments.

To design security properly, distinguish at least three scopes:

1. **Kubernetes API permissions:** Who is authenticated and permitted to read, create, modify, or delete resources in the API server.
2. **Container process permissions:** Which UID/GID the process runs under, which files it can read/write, which Linux capabilities it holds, and how its syscalls are restricted.
3. **Node or host access permissions:** To what extent a workload can view or affect host resources; who can log in and administer the node operating system.

These scopes can relate to one another, but they do not replace one another. Kubernetes RBAC controls operations on API resources. The Linux kernel controls process permissions over files, processes, devices, and syscalls. Node login access is normally managed through IAM, SSH, OS accounts, and infrastructure administration processes. Networking, admission policies, and container isolation mechanisms add further layers of defense.

## Kubernetes API Permissions

When a client sends a request to the Kubernetes API server, the system processes it through a general sequence of controls:

1. **Authentication:** Identifies the caller from a client certificate, bearer token, OIDC, or cluster-configured mechanism.
2. **Authorization:** Checks whether that identity is permitted to perform the verb on the specific resource, namespace, and scope.
3. **Admission control:** Applies policies or valid mutations to the request after authentication and authorization, before persisting the object.
4. **API processing:** The API server performs schema checking, validation, and persists changes if the request is valid.

For example, an operator runs `kubectl get pods -n production`. `kubectl` uses credentials from kubeconfig or a configured authentication mechanism to send the request. The API server identifies the user and groups, then checks `get` permission on the `pods` resource in the `production` namespace. If permission is lacking, the request is denied even if the user can log into the machine running `kubectl`.

### User, Group, and ServiceAccount

Kubernetes can authenticate multiple types of identities:

- **User:** Typically represents a human or external system, authenticated via certificates, OIDC, or an integrated identity provider.
- **Group:** A collection of identities supplied by the authentication mechanism; RBAC can grant permissions to a group to manage multiple users together.
- **ServiceAccount (SA):** An identity for workloads or processes running in the cluster when they need to call the Kubernetes API.

A ServiceAccount is a namespaced object. For example, `report-reader` in the `analytics` namespace has the full identity `system:serviceaccount:analytics:report-reader`. When a Pod declares `serviceAccountName: report-reader`, API requests from the workload can authenticate under this identity if the Pod is provided with the corresponding credentials.

A ServiceAccount is not a Linux account inside the container. It does not determine which UID `id` returns in a shell, does not automatically grant file read permissions on a volume, and does not make a container root. Conversely, process UID/GID does not determine the API identity seen by the API server; the API server inspects request credentials, typically a ServiceAccount token or other credentials explicitly used by the application.

## RBAC Controls Actions on API Resources

Role-Based Access Control (RBAC) is the standard authorization mechanism in Kubernetes. RBAC pairs identities with permission sets through these objects:

- **Role:** Defines permissions within a single namespace.
- **ClusterRole:** Defines permissions usable cluster-wide or referenced within a namespace.
- **RoleBinding:** Binds a Role or ClusterRole to a user, group, or ServiceAccount in a single namespace.
- **ClusterRoleBinding:** Binds a ClusterRole to subjects cluster-wide.

An RBAC rule describes API groups, resources, verbs, and optionally `resourceNames`. For example, a workload that only needs to list Pods in its namespace can be granted `get`, `list`, and `watch` on the `pods` resource.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: analytics
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: analytics
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-pod-observer
  namespace: analytics
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: analytics
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

The RoleBinding above grants permissions only in the `analytics` namespace. The ServiceAccount does not have permission to modify Deployments, read Secrets, or access Pods in other namespaces simply because it can read Pods in this namespace. If a workload needs to view resources in multiple namespaces, design permissions explicitly, such as using a ClusterRole combined with RoleBindings in each required namespace where appropriate.

### Verbs Are Not Linux Permissions

Common verbs include:

| Verb | Meaning on the API |
|---|---|
| `get` | Read a single object by name |
| `list` | List objects within the granted scope |
| `watch` | Watch changes to objects |
| `create` | Create a new object |
| `update` | Replace/update an object |
| `patch` | Partially update an object |
| `delete` | Delete an object |
| `deletecollection` | Delete a collection of objects, if supported by the API resource |
| `bind`, `escalate`, `impersonate` | Special permissions related to binding roles, escalating privileges, or impersonating identities |

`get pods` permission allows reading Pod objects via the API. It does not allow opening a shell into the container. Shell access normally goes through the `pods/exec` subresource; viewing logs goes through `pods/log`. Similarly, reading a Secret via the API is a permission on the `secrets` resource, whereas a process reading a Secret file mounted in a container is runtime filesystem access.

```bash
# Check permissions of the current identity
kubectl auth can-i get pods -n analytics
kubectl auth can-i list pods -n analytics
kubectl auth can-i get secrets -n analytics

# Check permission to access the exec subresource
kubectl auth can-i create pods/exec -n analytics

# Check permission to view logs
kubectl auth can-i get pods/log -n analytics
```

`kubectl auth can-i` checks API permissions for the identity the client is currently using. It does not check container UID/GID, file permissions on the node, NetworkPolicy, or SSH login permissions to the node.

### RoleBinding and ClusterRoleBinding Differ in Scope

A RoleBinding always grants permissions in the namespace where the RoleBinding exists, even when it references a ClusterRole. A ClusterRoleBinding grants the ClusterRole's permissions cluster-wide. Therefore, a ClusterRole only describes a set of rules; the actual scope depends on the binding using it.

For example, a ClusterRole with read-only Pod permissions can be bound separately into needed namespaces using RoleBindings. This allows rule reuse while still restricting access scope. If a ClusterRoleBinding is used, the identity is granted Pod read permissions across every namespace where the rule applies.

Do not grant `cluster-admin` to an application just to fix a minor permission error. Identify the exact API group, resource, verb, and namespace needed, and grant only the minimum required permissions.

## ServiceAccount Tokens and Workload API Calls

A Pod can receive ServiceAccount credentials to call the Kubernetes API. In modern Kubernetes versions, tokens are typically supplied via a projected volume with an expiration time and renewed by kubelet via the TokenRequest mechanism. Tokens should not be treated as static passwords that exist indefinitely.

If an application does not need to call the Kubernetes API, disable automatic token mounting:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-runtime
  namespace: production
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      serviceAccountName: web-runtime
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/web:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

Disabling automount on the ServiceAccount or Pod prevents the default token from being automatically mounted into the Pod. The application could still use another credential if separately configured; disabling automount does not automatically block network paths to the API server. NetworkPolicy or firewalls can provide additional network connection controls.

If a workload genuinely needs to call the API, create a dedicated ServiceAccount and grant only necessary permissions via Role/RoleBinding. For example, a Deployment using `report-reader` above can declare:

```yaml
spec:
  serviceAccountName: report-reader
  containers:
    - name: reporter
      image: registry.example.com/reporter:1.2.0
```

If `automountServiceAccountToken: false` is not set on the ServiceAccount or Pod, the token is mounted automatically per the cluster's default configuration. The application can use the token and CA bundle in the projected volume for TLS verification and API calls. If a token is needed for a specific audience or lifetime, a projected service account token with appropriate configuration can be used; never copy tokens to logs or bake them into images.

## Process Permissions Inside the Container

Once a container starts, the Linux kernel enforces process permissions based on UID, GID, supplementary groups, file permissions, capabilities, and other protection mechanisms. These attributes are not controlled by Kubernetes RBAC.

For example, a process running as UID 10001 can only read files belonging to a matching group or permission mode. If a configuration file inside the image is readable only by root, an application running non-root may fail at startup. This is a filesystem permission error, not a missing `get` permission on the Kubernetes API.

Kubernetes allows declaring security contexts at both Pod and container levels:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-worker
  namespace: production
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.com/worker:1.5.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir: {}
```

In this example, the process runs with UID/GID 10001, the root filesystem is read-only, and all default Linux capabilities are dropped. The application only writes to the separately declared `/work` volume. `RuntimeDefault` instructs the runtime to apply its default seccomp profile. The image must support running as non-root and application directories must have appropriate permissions; otherwise, the container may fail to start.

### UID, GID, and Volume Permissions

- `runAsUser` sets the UID of the process inside the container.
- `runAsGroup` sets the primary GID.
- `supplementalGroups` adds supplementary groups to the process.
- `fsGroup` can help grant group ownership permissions to mounted volumes as supported by the volume plugin; exact ownership or permission changes depend on the volume type and CSI driver.
- `readOnlyRootFilesystem` prevents processes from writing to the container's root filesystem; a separate volume must be mounted for writable directories.

If an application needs to write to `/var/lib/app`, create a volume and mount it at the right location rather than running the entire container as root. For existing volumes, inspect directory owner, group, and mode to determine the required `runAsUser`, `runAsGroup`, or `fsGroup`. Never use `chmod 777` as a default fix because it opens broad access to all users.

### Linux Capabilities and Privilege Escalation

Linux capabilities break down privileges traditionally associated with root. For example, `NET_BIND_SERVICE` allows binding privileged ports; `SYS_ADMIN` covers many sensitive operations. Containers do not need most default capabilities for typical web applications. Drop all capabilities and add back specific ones only when there is a clear technical justification.

`allowPrivilegeEscalation: false` prevents processes inside the container from gaining additional privileges through mechanisms such as setuid binaries or file capabilities; this field does not replace running non-root and dropping capabilities. `privileged: true` creates a container with substantially broader access to the host and should generally be treated as a tightly controlled exception.

## Node and Host Access Permissions

Containers run on nodes but are isolated by mechanisms such as Linux namespaces, cgroups, capabilities, seccomp, and Linux Security Modules (such as AppArmor or SELinux depending on the system). Actual isolation depends on runtime configuration, kernel, CNI/CSI, and permissions granted to the Pod.

A container running as UID 0 does not automatically equate to root access on the host. However, settings that weaken isolation boundaries can open paths to node resources. Settings that require careful scrutiny include:

- `privileged: true`: Grants broad privileges to the container and can allow access to devices or sensitive kernel operations.
- `hostPath`: Mounts a path from the node filesystem into the container; mounting sensitive paths such as `/`, `/etc`, `/var/lib/kubelet`, or runtime sockets can expose data or allow tampering with the host.
- `hostPID: true`: Allows the Pod to share the host's PID namespace, exposing node processes and potentially increasing interference capabilities depending on other permissions.
- `hostNetwork: true`: Uses the node's network namespace, altering network boundaries and how certain network policies apply.
- `hostIPC: true`: Shares the host's IPC namespace.
- Device mounts and sensitive capabilities: Can allow access to devices or kernel operations beyond application needs.

These privileges are not substitutes for API permissions. A Pod lacking `get secrets` permission can still pose a risk if the Pod creator is allowed to mount Secrets into the container; a container without a ServiceAccount token can still impact the host if run privileged or mounting an administrative socket. Control RBAC alongside admission policies and security contexts.

Node login permissions via SSH, console, or cloud administration tools are managed at the infrastructure layer. A Kubernetes Role does not grant SSH access to servers. Conversely, node login access does not automatically grant Kubernetes API administrative permissions, though someone with root access on a node can interfere with kubelet, the container runtime, or local data depending on configuration. Organizations must separately manage node operator identities, SSH keys, IAM, auditing, and break-glass procedures.

## Pod Creation and Exec Can Indirectly Expand Permissions

When evaluating RBAC, do not look only at resource read permissions. An identity may lack `get secrets` yet still hold permission to create Pods in a namespace. If admission policies permit, that user can create a Pod referencing a Secret and run a process to read the mounted data. Similarly, Pod creation permission can allow selecting a ServiceAccount with higher API permissions, using `hostPath`, or requesting privileged settings if no policy blocks them.

Consequently, `create` permissions on `pods`, `deployments`, `jobs`, or workload controllers can carry higher risk than they appear. Evaluate a user's ability to control Pod templates, choose ServiceAccounts, mount Secrets, mount sensitive volumes, and specify security contexts. Pod Security Admission at the `restricted` level or equivalent admission policies can block dangerous configurations; policies must be applied appropriately per namespace with approved exceptions.

`create` permission on the `pods/exec` subresource allows executing commands inside a container. Someone with this permission can read files the container process can read, use mounted credentials, and interact with the application. Exec permission does not automatically grant root or host access, but it can expose application data or ServiceAccount tokens inside the container. Grant exec permissions only to teams needing operational support and log activities under audit policies.

`get`/`list`/`watch` permissions on Secrets also require caution: Secret data returned via the API can contain credentials. In addition, someone with permission to create or update Pods can indirectly use Secrets via volumes or environment variables without directly reading Secret objects through the API. This is why RBAC and admission control must be designed together.

## Permission Layer Comparison Table

| Question | Primary Control Mechanism | Verification Example |
|---|---|---|
| Who may read Deployments in a namespace? | Authentication and Kubernetes RBAC | `kubectl auth can-i get deployments -n production` |
| Can the workload call the API to list Pods? | ServiceAccount token and RBAC | `kubectl auth can-i list pods --as=system:serviceaccount:analytics:report-reader -n analytics` |
| Which UID/GID does the process run as? | Container `securityContext` and image | `kubectl exec ... -- id` |
| Can the process read configuration files? | Unix file mode, owner/group, mounts, and LSM | `kubectl exec ... -- ls -l /path` |
| Which syscalls or capabilities does the container have? | Capabilities, seccomp, AppArmor/SELinux | Check Pod `securityContext` and runtime policies |
| Can the Pod mount host paths or run privileged? | RBAC allowing Pod creation, admission policy, and Pod security context | Check Pod spec, Pod Security Admission, and policies |
| Who can SSH into the node? | IAM, SSH certificate/key, OS accounts, and auditing | Check platform node administration procedures |
| Can the Pod connect to the database? | NetworkPolicy, firewall, TLS, and database permissions | Check routing, policies, and database authentication |

API check commands do not replace process or node checks. Conversely, running `id` inside a container does not tell you whether the ServiceAccount has `list pods` permission.

## Example Combining Minimal API Permissions and Restricted Process Permissions

A worker only needs to read ConfigMaps to fetch configuration lists, does not need to modify resources, and needs no node permissions. You can grant a Role limited to reading ConfigMaps in the `analytics` namespace, attach it to a dedicated ServiceAccount, and run the container as non-root:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: analytics
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: analytics
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: analytics
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: analytics
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configmap-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-sync
  namespace: analytics
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-sync
  template:
    metadata:
      labels:
        app: config-sync
    spec:
      serviceAccountName: config-reader
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sync
          image: registry.example.com/config-sync:1.0.0
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
```

In this example, the ServiceAccount defines the identity when the worker calls the API; the Role/RoleBinding limits API permissions to reading ConfigMaps in the `analytics` namespace; `securityContext` restricts the process's Linux permissions. There is no permission to read Secrets, modify Deployments, access other namespaces, or use `hostPath`. If the worker does not need to call the API after startup, configuration can be switched to mounting the ConfigMap and disabling token automounting to eliminate API credentials from the Pod.

## Permission Troubleshooting Workflow

When a workload receives `Forbidden`, `Permission denied`, or cannot access a resource, first determine which layer caused the error:

1. **API `401 Unauthorized` error:** Check credentials, expired tokens, issuer/audience, kubeconfig, or authentication configuration.
2. **API `403 Forbidden` error:** Identify the user/ServiceAccount received by the API server, namespace, verb, resource, and RBAC bindings.
3. **Filesystem `Permission denied` error:** Check UID/GID, owner, mode, `fsGroup`, mount paths, read-only filesystem, and LSM.
4. **Connection error:** Check NetworkPolicy, firewall, DNS, routing, TLS, and authentication permissions at the target service.
5. **Host/device-related error:** Check `hostPath`, devices, capabilities, privileged mode, seccomp, and admission policies.

The following commands help observe configuration and identity:

```bash
# View ServiceAccounts and related bindings
kubectl get serviceaccount -n analytics
kubectl get role,rolebinding -n analytics

# Check API permissions of the ServiceAccount
kubectl auth can-i list configmaps --as=system:serviceaccount:analytics:config-reader -n analytics
kubectl auth can-i get secrets --as=system:serviceaccount:analytics:config-reader -n analytics

# View ServiceAccount and securityContext of the Pod
kubectl get pod -n analytics -l app=config-sync -o yaml

# Check UID/GID and file permissions inside the container
kubectl exec -n analytics deploy/config-sync -- id
kubectl exec -n analytics deploy/config-sync -- ls -ld /tmp
```

Impersonation with `--as` requires the caller to hold the corresponding `impersonate` permission. If you lack this permission, test using the active identity or ask an administrator to run the check. `kubectl auth can-i` returning `yes` only confirms authorization for the simulated request; it does not prove the live Pod holds a valid token, has network connectivity to the API server, or that the application is using the right ServiceAccount.

## Permission Design Principles

- **Separate ServiceAccounts per workload:** Each application or functional group should have its own identity; avoid sharing the default ServiceAccount with broad permissions.
- **Do not mount tokens unnecessarily:** Set `automountServiceAccountToken: false` on Pods or ServiceAccounts when the application does not call the Kubernetes API.
- **Grant least-privilege RBAC:** Grant only required verbs, resources, API groups, and namespaces; avoid `cluster-admin`, `*` wildcards, and broad ClusterRoleBindings.
- **Evaluate workload creation permissions:** Permission to create Pods/Deployments/Jobs can indirectly allow using Secrets, ServiceAccounts, or sensitive host configurations if admission does not restrict them.
- **Run as non-root:** Set specific UID/GID, `runAsNonRoot`, drop capabilities, and disable privilege escalation where supported by the application.
- **Restrict the filesystem:** Use a read-only root filesystem, mount writable volumes only where needed, and assign file permissions for the required group.
- **Restrict host access:** Avoid `privileged`, sensitive `hostPath`, `hostPID`, `hostIPC`, and `hostNetwork` unless clearly required.
- **Enforce admission policies:** Use Pod Security Admission or equivalent policies to prevent workloads from exceeding permitted privilege levels.
- **Manage nodes separately:** Restrict SSH/IAM access, audit administrative operations, and protect kubelet/container runtime.
- **Review periodically:** Audit RoleBindings, ClusterRoleBindings, ServiceAccount tokens, exec permissions, and workloads with special `securityContext` configurations.

## Comprehensive Scenario

Suppose a development team requests a worker that reads the list of Pods to synchronize metadata, without needing to manage nodes. The proper design is to create a dedicated ServiceAccount, a Role with only `get`/`list`/`watch` on Pods in the application's namespace, and a corresponding RoleBinding. The worker uses a projected token to call the API, runs as non-root with a restricted filesystem, and mounts no host paths.

If the worker reports `Forbidden`, inspect RBAC and the ServiceAccount first. If the API `Forbidden` is resolved but the worker reports it cannot read `/var/lib/app/config.json`, inspect UID/GID and file permissions. If the worker can reach the API but cannot connect to the database, inspect NetworkPolicy, DNS, TLS, and database credentials. Each error belongs to a different permission layer and requires evidence from the right layer.

If a user has permission to create Pods in the namespace, also inspect admission policies: can that user select another ServiceAccount, mount Secrets, or request `hostPath`? Limiting RBAC to reading Pods is not enough if workload creation permissions allow creating a Pod with dangerous settings. Similarly, granting `pods/exec` to people who do not need runtime support can expose data the process is allowed to read.

Separating API permissions from process and host permissions reduces the blast radius when a credential or container is compromised. A sound design clearly establishes which identity calls the API, which UID/GID the process runs as, what resources it needs to read/write, and which parts of the node it can reach. When RBAC, `securityContext`, admission policies, NetworkPolicy, and node administration work together, workloads can perform their exact functions with just enough privilege.
