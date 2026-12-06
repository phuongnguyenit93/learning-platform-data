# Reducing Process Privileges and Avoiding Unnecessary Privileged Execution

## 1. Why Shouldn't Workloads Run as Root or Privileged by Default?

Containers package applications and libraries, yet a container remains a group of processes running on the node's kernel. A container is not a virtual machine with its own kernel. If processes inside a container hold excessive privileges, an application bug or vulnerability can enable access to resources the workload does not need, affecting other containers or the node.

In Kubernetes, Pod and container security configurations determine many runtime attributes: UID/GID, Linux capabilities, privilege escalation ability, filesystem write permissions, and syscall filters. These settings are typically placed in `securityContext`.

The principle is to grant only the privileges the process requires:

- Run with an unprivileged UID/GID.
- Disable self-privilege escalation when unnecessary.
- Drop default capabilities and add back only truly required privileges.
- Use a read-only root filesystem if supported by the application.
- Apply seccomp and appropriate access control mechanisms.
- Avoid privileged mode, host namespaces, hostPath, and host devices unless the workload has a clear operational requirement.
- Verify the actual privileges of processes inside the container, rather than inspecting manifests alone.

Privilege reduction does not replace image patching, kernel updates, secret management, RBAC, or NetworkPolicy. It is a defensive layer designed to limit impact when an application or container is exploited.

## 2. Distinguishing Identity and Privilege Layers

When a Pod runs, distinguish at least three types of identities:

| Layer | Identity/Privileges | Control Mechanism |
|---|---|---|
| Linux process in container | UID, GID, supplementary groups, capabilities | securityContext, image, and Linux kernel |
| Workload identity for Kubernetes API | ServiceAccount and API call permissions | ServiceAccount, RBAC, admission |
| Node and network resources | Host namespaces, volumes, devices, network paths | Pod spec, runtime, CNI, node policy, and admission policy |

For example, `runAsUser: 10001` runs the process with UID 10001 inside the container. It does not automatically restrict which APIs the Pod can call. If the Pod uses a ServiceAccount permitted to read Secrets across multiple namespaces, the UID 10001 process can still retrieve data via the Kubernetes API when the token is mounted and RBAC allows it.

Conversely, a ServiceAccount does not determine whether a process runs as root. These two layers must be configured separately.

Each mechanism also has its own scope:

- `securityContext` adjusts process privileges and certain runtime attributes.
- RBAC restricts a ServiceAccount's actions against the API server.
- NetworkPolicy restricts network flows supported by the CNI.
- Pod Security Admission checks whether a Pod complies with the namespace security standard.
- Sandboxed runtimes like gVisor or Kata can add an isolation boundary at runtime if supported by the cluster.

Do not treat one mechanism as a substitute for another. NetworkPolicy does not strip root privileges from a process; `runAsNonRoot` does not prevent a process from calling APIs if its ServiceAccount has permissions.

## 3. UID and GID: Running Processes Under Unprivileged Accounts

The Linux kernel checks file and resource access permissions based on the process's UID/GID. A UID 0 process generally holds broad administrative privileges within its namespace and can receive additional privileges through capabilities. Running containers with a non-zero UID reduces default privileges and limits the impact of application bugs.

### 3.1. Fields in securityContext

| Field | Scope | Meaning |
|---|---|---|
| runAsUser | Pod or container | UID of the process inside the container |
| runAsGroup | Pod or container | Primary GID of the process |
| runAsNonRoot | Pod or container | Requires the container to run with a non-zero UID |
| fsGroup | Pod | Supplementary group used for access permissions on certain volumes |
| supplementalGroups | Pod | Supplementary groups for the process |
| supplementalGroupsPolicy | Pod, depending on version/runtime | Controls how groups from the image and Pod are combined |

Set `runAsNonRoot: true` so kubelet/runtime refuses to start the container if the user is detected as root. For clear and verifiable results, specify explicit numeric UID/GID values, such as 10001, rather than relying solely on image defaults.

Example Pod-level security context:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
  namespace: production
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: api
      image: example/catalog-api:2.4.0
      securityContext:
        allowPrivilegeEscalation: false
```

Pod-level `runAsUser` and `runAsGroup` serve as defaults for containers in the Pod. Individual containers can declare their own values at the container level; review all containers, init containers, and sidecars to prevent any component from still running as root.

### 3.2. Preparing Images to Run Non-Root

The image must have directories, files, and executables that the chosen UID/GID can read or execute. Create the user/group and assign ownership during the image build process, then set `USER` appropriately.

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 build/libs/catalog-api.jar /app/app.jar

USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Do not start as root just to run `chown` at container startup if file permissions can be prepared in the image. That approach typically requires higher privileges, complicates startup, and can conflict with a read-only root filesystem.

Some images require `/etc/passwd` or user entries for system libraries to resolve account names. If an image uses a numeric UID without a corresponding entry, the application may still run, though some libraries or programs may display the user numerically or fail. Validate actual images with smoke tests before deploying.

### 3.3. Volume Permissions and fsGroup

`runAsUser` does not automatically make every volume writable. A mounted PVC or volume may have an owner/group different from the process's UID. `fsGroup` can help the process access volumes via group permissions, though behavior depends on the volume type and CSI driver.

Example:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
```

When using `fsGroup`, verify:

- Whether the volume driver supports changing group ownership or mount groups.
- Ownership change duration on large volumes.
- Whether existing files have appropriate group permissions.
- Whether the application needs write access to the entire volume or only one directory.
- Whether other containers in the Pod can access the same volume.

Do not use `fsGroup` as a way to grant broad permissions across all volumes. Apply only the required group and restrict permissions at the appropriate directory/file level.

## 4. Linux Capabilities: Grant Only Truly Needed Kernel Privileges

Linux capabilities split traditional root administrative powers into smaller privileges. For example:

- `CAP_NET_BIND_SERVICE`: bind to privileged TCP/UDP ports below 1024.
- `CAP_CHOWN`: change file ownership.
- `CAP_SETUID` and `CAP_SETGID`: change process UID/GID.
- `CAP_NET_ADMIN`: modify network configurations.
- `CAP_SYS_ADMIN`: a very broad set of privileges covering many kernel administrative operations.

A process running with a non-zero UID can still possess capabilities if granted by the runtime. Therefore, setting `runAsNonRoot` alone is insufficient to conclude a process lacks administrative privileges.

A safe pattern is to drop all capabilities:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Then add a capability only if the application is confirmed to need it:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

If an application can listen on port 8080 instead of port 80, `CAP_NET_BIND_SERVICE` is usually unnecessary. An Ingress or Service can accept ports 80/443 and forward to an unprivileged port inside the Pod.

Avoid granting `CAP_SYS_ADMIN` to resolve file permission errors or unclear startup failures. This capability has a broad scope and can substantially weaken isolation. Identify the exact kernel operation the application needs and evaluate the narrowest possible capability.

## 5. Preventing Process Privilege Escalation

`allowPrivilegeEscalation: false` instructs the runtime to prevent a process from gaining higher privileges via mechanisms such as setuid/setgid executables. On Linux, this corresponds to the `no_new_privs` mechanism.

Example:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
```

Understand its limitations:

- It does not turn a UID 0 process into an unprivileged user.
- It does not automatically drop capabilities already granted.
- It does not fix file ownership or volume access permissions.
- It does not replace dropping unnecessary capabilities.
- It does not prevent an application from exploiting vulnerabilities using the privileges the process already holds.

Therefore, combine `runAsNonRoot`, `allowPrivilegeEscalation: false`, and `capabilities.drop: [ALL]`. If an application genuinely requires a capability, add only that specific capability and test its behavior.

## 6. Using a Read-Only Root Filesystem

Containers typically have a writable layer for their root filesystem. If an application is exploited, an attacker may try to write binaries, scripts, configs, or persistence mechanisms to this filesystem. Setting `readOnlyRootFilesystem: true` makes the container's root filesystem read-only.

Example:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

Applications may still need to write temporary files, caches, or sockets. Mount separate writable volumes at the exact paths needed rather than leaving the entire root filesystem writable.

Example Pod with a writable `/tmp`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: worker
      image: example/report-worker:1.8.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 256Mi
```

If an application needs to write to `/var/cache/app` or `/var/run/app`, mount a separate volume for that exact directory with appropriate owner/group settings. Avoid mounting a writable volume at `/` or directories containing application executables.

`emptyDir` exists for the lifetime of the Pod and can use node temporary storage or memory if configured with `medium: Memory`. Do not use it to store data that must persist after the Pod is deleted. For persistent caches or business data, choose appropriate storage.

## 7. Seccomp: Restricting Allowed Syscalls

Seccomp (secure computing mode) filters system calls from a process to the Linux kernel. The runtime can apply a profile to allow, deny, or handle certain syscalls according to policy.

Kubernetes supports configuring seccomp profiles in the security context:

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

Main options:

- `RuntimeDefault`: uses the container runtime's default profile on the node.
- `Localhost`: uses a profile pre-installed on the node at a configured path.
- `Unconfined`: applies no seccomp profile via this field; generally discouraged for standard workloads.

`RuntimeDefault` is a reasonable starting point for many workloads. However, the default profile depends on the runtime and node configuration; an application might need a syscall disallowed by the profile. In that case, inspect runtime audits/logs and test a custom profile in a staging environment.

Do not switch to `Unconfined` merely because an application fails before identifying which syscall was blocked. `Localhost` profiles must be distributed uniformly to all nodes eligible to run the workload; otherwise, a Pod may work on one node and fail when scheduled onto another.

Seccomp filters syscalls; it does not directly restrict file reads, Kubernetes API calls, or networking. Combine it with UID/GID, capabilities, filesystem controls, and other policies.

## 8. AppArmor and SELinux for Additional Access Control

AppArmor and SELinux are Mandatory Access Control (MAC) mechanisms in Linux. They can restrict files, capabilities, networking, or process operations via profiles/labels beyond traditional UID/GID DAC permissions.

### AppArmor

If the node and runtime support AppArmor, an appropriate profile can be applied. Depending on the Kubernetes version and environment, this can be configured in the security context or via legacy annotations. Use the method supported by the cluster and verify that the profile is actually enforced.

The `RuntimeDefault` profile can serve as a default option if provided by the runtime. Custom profiles must be installed on relevant nodes and tested before enforcing.

### SELinux

SELinux uses labels to control access. The `seLinuxOptions` field can specify user, role, type, and level according to node policy:

```yaml
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
```

Do not arbitrarily copy labels from one cluster to another. Labels must be compatible with the node and runtime's SELinux policy. Misconfiguration can prevent containers from reading required volumes or files.

AppArmor/SELinux, seccomp, and capabilities address different layers. Not every node enables the same mechanisms; verify the actual configuration of your node pools before relying on them.

## 9. Avoiding Privileged Mode and Host Access Paths

`privileged: true` grants a container privileges much closer to a privileged host process than a standard container. It can weaken or disable several restrictions such as capabilities, seccomp, and MAC depending on the runtime.

Example configuration to avoid for normal applications:

```yaml
securityContext:
  privileged: true
```

Besides `privileged`, several other options expand access boundaries:

| Configuration | Risk |
|---|---|
| hostPID: true | Container can observe host processes and interact with the process namespace depending on permissions |
| hostNetwork: true | Uses the node's network namespace, reducing network isolation between Pod and host |
| hostIPC: true | Shares the IPC namespace with the host |
| hostPath | Mounts a node path into the container; can read/write sensitive host files |
| hostPort | Binds a port directly on the node and can create conflicts/special access paths |
| devices or special device plugins | Grants access to host devices such as GPUs or kernel devices |
| procMount: Unmasked | Expands visible `/proc` entries and can increase attack surface |

Some infrastructure agents—such as network plugins, storage plugins, or monitoring agents—may require elevated privileges to perform node-level functions. These workloads must be evaluated separately, with restricted namespaces/node pools, ServiceAccounts, images, access rights, and auditing. Do not use infrastructure agent configurations as default templates for business APIs or workers.

If `hostPath` is needed, mount only the exact subdirectory, prefer read-only, avoid mounting the node root directory, and grant it only to workloads with approved operational justification. Better yet, use an appropriate API or volume plugin instead of direct host filesystem access.

## 10. Pod Security Standards and Pod Security Admission

Kubernetes defines Pod Security Standards (PSS) with three common levels:

- `Privileged`: minimally restrictive, intended for infrastructure workloads needing special privileges.
- `Baseline`: prevents many common privileged configurations while still allowing workloads with legitimate needs.
- `Restricted`: enforces stricter limits encouraging non-root execution, dropped capabilities, seccomp, and no privilege escalation.

Pod Security Admission (PSA) can apply these levels per namespace with three modes:

| Mode | Behavior |
|---|---|
| enforce | Rejects Pods that do not comply with the policy |
| audit | Records violations in audit annotations/logs per configuration |
| warn | Returns warnings to the request sender |

Example namespace enforcing the `Restricted` level:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: production
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

When `enforce` is enabled, non-compliant Pods are rejected by the API server. Start with `warn`/`audit` to identify existing workloads needing adjustment, then transition to `enforce` on a planned schedule. Policy levels can be pinned to a Kubernetes version using the corresponding version labels if consistent behavior across upgrades is required.

PSS Restricted imposes multiple requirements on security contexts, host namespaces, volume types, capabilities, and other fields. Do not simply add `runAsNonRoot` and assume a Pod complies with all Restricted rules. Use warning/audit modes or manifest validation tools to uncover all violations.

## 11. Example Deployment Applying Least Privilege

The manifest below illustrates a standard API running under a dedicated UID/GID, without privilege escalation, without retaining default capabilities, using seccomp `RuntimeDefault`, and with a read-only root filesystem.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: example/catalog-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
```

Explanation:

- `automountServiceAccountToken: false` disables automatic token mounting when the application does not need to call the Kubernetes API.
- Pod-level `runAsUser` and `runAsGroup` set the default process identity.
- `runAsNonRoot` requires the process not to run as UID 0.
- `seccompProfile: RuntimeDefault` requests the runtime's default seccomp profile.
- Container-level `allowPrivilegeEscalation: false` prevents the process from escalating privileges.
- `readOnlyRootFilesystem: true` makes the root filesystem read-only.
- `capabilities.drop: [ALL]` removes default capabilities.
- `emptyDir` provides a temporary writable area at `/tmp`.

This manifest is a starting point, not a guarantee that the application will run immediately. Verify whether the application writes to other paths, needs additional groups/volumes, whether the image supports UID 10001, and whether the runtime/nodes support the chosen mechanisms.

If the application needs the Kubernetes API, enable token mounting intentionally and grant minimal RBAC to the specific ServiceAccount. Do not leave tokens enabled merely because Pods receive them by default.

## 12. Verifying Actual Process Privileges

Manifests express configuration intent. Inspect the Pod after creation and verify the actual processes inside the container.

### 12.1. Checking Pod Status and Security Context

```bash
# View Pods and assigned nodes
kubectl get pods -n production -l app=catalog-api -o wide

# View Pod details and events
kubectl describe pod <pod-name> -n production

# View securityContext fields in the Pod spec
kubectl get pod <pod-name> -n production -o yaml
```

When reading the YAML, focus on `spec.securityContext`, each `containers[].securityContext`, `initContainers`, volume mounts, host namespaces, and the service account. Do not share outputs containing environment variables or sensitive data.

### 12.2. Checking Process UID/GID

If the image includes the `id` utility, you can run:

```bash
kubectl exec -n production <pod-name> -c api -- id
```

The expected output shows the configured UID/GID, such as `uid=10001 gid=10001`. If `id` is absent in a minimal image, inspect `/proc` using an appropriate debug tool or an approved ephemeral container; do not add shells or packages to production images merely for ad-hoc checks.

### 12.3. Checking Capabilities and no_new_privs

On Linux, `/proc/1/status` includes fields such as `CapEff` and `NoNewPrivs`. You can check inside the container if the image has `grep`:

```bash
kubectl exec -n production <pod-name> -c api -- \
  sh -c 'grep -E "^(CapEff|NoNewPrivs):" /proc/1/status'
```

`CapEff` is the effective capability bitmask; `0000000000000000` indicates no effective capabilities at the time of inspection. `NoNewPrivs: 1` indicates the process has enabled the flag disallowing privilege escalation across `exec`. If PID 1 is not the application process, inspect the exact PID of the target process.

### 12.4. Checking the Root Filesystem

Attempt to write to a path on the root filesystem that the application does not need to modify; the operation should fail. Attempt to write to `/tmp` if an `emptyDir` is mounted; the operation should succeed under the application's UID/GID.

Perform these tests only in an appropriate environment and avoid overwriting application files or active data. For data volumes, verify permissions and mount options separately.

### 12.5. Checking ServiceAccount and RBAC

If the workload does not need to call the Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

If API calls are needed, identify the ServiceAccount and verify permissions with the appropriate command:

```bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:production:catalog-reader \
  -n production

kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:catalog-reader \
  -n production
```

`kubectl auth can-i` checks API permissions for the ServiceAccount identity, not the Linux process UID or capabilities. For results to reflect reality, the user running the command needs appropriate impersonation rights.

## 13. Applying the Same Policies to Init Containers, Sidecars, and Ephemeral Containers

A Pod can contain multiple containers with different roles:

- Application containers.
- Init containers preparing data or configuration.
- Sidecar proxies, log collectors, or service mesh agents.
- Ephemeral containers used for debugging.

Pod-level security contexts provide defaults for many attributes, but container-level settings can override them. An init container running as root can modify files or volume permissions before the application starts; a privileged sidecar can undermine the entire Pod.

Review checklist:

1. Inspect all `containers` and `initContainers`.
2. Check whether any container sets `privileged: true` or adds broad capabilities.
3. Verify `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, and seccomp on every container.
4. Review ephemeral containers against cluster debugging procedures and policies.
5. Verify volumes are mounted read-only in containers that only need read access.
6. Ensure sidecars do not hold broader ServiceAccount/RBAC permissions than necessary.

Do not assume a sidecar is trustworthy solely because it is platform-provided. A sidecar is still a process inside the Pod and may share the network namespace, volumes, or tokens depending on configuration.

## 14. Common Errors When Migrating to Non-Root

| Symptom | Common Cause | Resolution |
|---|---|---|
| Container fails to start with runAsNonRoot | Image specifies root user or runtime cannot verify a non-root user | Set an explicit numeric UID and build an image supporting non-root |
| Permission denied when writing files | Directory owned by root or mismatched volume group | Assign ownership at build time, mount separate writable volumes, configure minimal groups |
| Application fails when read-only root is enabled | Application writes cache/logs/tmp to the root filesystem | Use stdout/stderr and mount `emptyDir` at exact writable paths |
| Cannot bind port 80 | `CAP_NET_BIND_SERVICE` was dropped | Use an internal port above 1023 or add only this capability if truly required |
| Process fails after dropping ALL capabilities | Application requires a specific capability | Identify the privileged operation and add only that narrow capability |
| Slow volume mount | Recursive group ownership changes on large volumes | Check CSI/fsGroup support and use an appropriate change policy |
| Seccomp blocks required syscall | RuntimeDefault/custom profile disallows the syscall | Identify the blocked syscall and create a minimal tested profile |
| Pod rejected by Admission | Violates Pod Security Standard or custom policy | Read warning/denial messages and fix the manifest per policy |

Never resolve a permission error by immediately enabling `privileged: true` or running as root. Identify the exact file, syscall, or operation requiring permission before making adjustments.

## 15. Testing Policies and Rolling Out Incrementally

Transitioning workloads to least privilege can expose legacy assumptions in images or startup scripts. Roll out following a phased plan:

1. **Inventory:** list Pods using root, privileged, hostPath, host namespaces, and extra capabilities.
2. **Classify:** separate standard application workloads from infrastructure agents with special requirements.
3. **Update images:** prepare UID/GID, file ownership, and required writable paths.
4. **Test in staging:** enable non-root, drop capabilities, disable privilege escalation, and enable a read-only root filesystem.
5. **Verify seccomp/MAC:** confirm profiles are compatible with the runtime and workload.
6. **Enable policy warnings:** use PSA warn/audit or a policy engine to find violations.
7. **Enforce per namespace:** gradually move application namespaces to Restricted once violations are resolved.
8. **Observe runtime:** monitor crashes, permission errors, restarts, startup times, and file write behavior.
9. **Negative testing:** confirm the process cannot write to the root filesystem and holds no unexpected capabilities.
10. **Review exceptions:** every workload needing elevated privileges must have justification, an owner, a defined scope, and a review expiration date.

For example, a namespace can start in warning mode first:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: staging-apps
  labels:
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Once workloads comply, add `pod-security.kubernetes.io/enforce: restricted` per the cluster deployment process. Do not switch namespaces containing node agents or privileged infrastructure workloads to Restricted without assessing impact and separating workloads appropriately.

## 16. Limits and Controlled Exceptions

Some workloads require special privileges to manage nodes or devices, such as CNI plugins, CSI node plugins, device plugins, or kernel monitoring tools. The goal is not to strip all elevated privileges regardless of function, but to make clear why those privileges are necessary and bound their impact scope.

For exceptions:

- Place the workload in a dedicated namespace.
- Use a dedicated ServiceAccount and minimal RBAC.
- Restrict nodes via appropriate `nodeSelector`/affinity and tolerations.
- Scope `hostPath`, devices, and host namespaces strictly to their function.
- Use trusted images, pin versions/digests, and maintain an update cadence.
- Enable auditing, track manifest changes, and control who can deploy.
- Do not share privileged permissions or volumes with business applications.
- Periodically re-evaluate whether the capability/privileged mode is still needed.

Rootless container runtimes or user namespaces can add UID mapping from inside the container to a different host UID, reducing the impact of root inside the container. Support depends on Kubernetes version, runtime, kernel, and node configuration. This is an additional defense layer, not a replacement for workload `securityContext` and policies.

The Linux security context configurations in this guide apply to Linux containers. Windows workloads have a separate user and security model; do not mechanically apply Linux UID/GID or Linux capabilities to Windows containers.

## 17. Pre-Production Pod Review Workflow

When reviewing a manifest, proceed in order:

1. **Process identity:** Are `runAsNonRoot`, UID, and GID explicitly set?
2. **Privilege escalation:** Is `allowPrivilegeEscalation` disabled?
3. **Capabilities:** Are `ALL` dropped, with only required privileges added?
4. **Filesystem:** Can the root filesystem be read-only? Do writable paths have dedicated volumes?
5. **Syscall/MAC:** Is seccomp `RuntimeDefault` or `Localhost` applied? Are AppArmor/SELinux supported and properly configured?
6. **Host access:** Are `privileged`, `hostPID`, `hostNetwork`, `hostIPC`, `hostPath`, `hostPort`, or device mounts present? Does each field have a specific justification?
7. **ServiceAccount:** Is a token needed? Is RBAC scoped accurately to namespace/resource/verb?
8. **Volumes:** Which volumes should be read-only vs. writable, and is ownership correct?
9. **All containers:** Do init containers, sidecars, and ephemeral containers have the same appropriate controls?
10. **Admission:** Does the namespace have appropriate enforce/warn/audit policies?
11. **Runtime verification:** Does the actual process have the right UID/GID/capabilities and a read-only root filesystem?
12. **Operational evidence:** Are smoke tests, logs, and a rollback plan for permission errors in place?

Quick review commands:

```bash
# Find running Pods and containers
kubectl get pods -n production -o wide

# Inspect workload security context
kubectl get deployment catalog-api -n production -o yaml

# View events when admission or runtime rejects a Pod
kubectl describe pod <pod-name> -n production

# Check Linux identity of the process
kubectl exec -n production <pod-name> -c api -- id

# Check the Pod's ServiceAccount
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

# Check API permissions of the ServiceAccount
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:production:catalog-reader \
  -n production
```

Do not use `kubectl get secret -o yaml` or dump environment variables to inspect security contexts. Those commands can expose data unrelated to the review objective.

## 18. Practical Scenario: An Application Only Needs to Read Files but Runs Privileged

A `catalog-api` runs three replicas in the `production` namespace. The legacy manifest has:

- `privileged: true`.
- Process defaulting to UID 0.
- Writable root filesystem.
- No seccomp declared.
- Container writing cache to `/app/cache`.
- Pod does not call the Kubernetes API yet mounts a ServiceAccount token.

The application only needs to read its image/config, accept requests on port 8080, and write temporary files in `/tmp`.

Analyzing required privileges:

- Does not need `privileged`.
- Does not need UID 0.
- Does not need special Linux capabilities to bind port 8080.
- Does not need a writable root filesystem.
- Only needs `/tmp` to be writable.
- Does not need a ServiceAccount token.

Adjustments:

1. Rebuild the image to run as UID/GID 10001 and ensure `/app` only requires read access.
2. Set `runAsNonRoot: true`, `runAsUser: 10001`, `runAsGroup: 10001`.
3. Set `allowPrivilegeEscalation: false`.
4. Drop `ALL` capabilities.
5. Set `readOnlyRootFilesystem: true`.
6. Mount an `emptyDir` at `/tmp`.
7. Set seccomp `RuntimeDefault`.
8. Disable `automountServiceAccountToken`.
9. Test in staging and verify the API starts, readiness passes, requests succeed, and writes only occur in `/tmp`.
10. Apply the `Restricted` policy once all Pods in the namespace comply.

The expected outcome is that the application continues serving with reduced privileges. If startup fails due to permissions, fix the specific ownership or mount path; do not re-enable `privileged` to mask errors.

## 19. Self-Check

1. Why is a container not a virtual machine with its own kernel, and how does that affect process privileges?
2. How does `runAsNonRoot` differ from `allowPrivilegeEscalation: false`?
3. Why can a UID 10001 process still hold administrative privileges via Linux capabilities?
4. What does `capabilities.drop: [ALL]` do? When might `NET_BIND_SERVICE` need to be added?
5. How does `readOnlyRootFilesystem: true` affect applications that write files?
6. Does `fsGroup` always change volume ownership the same way? Why should you check the CSI driver?
7. Does seccomp control syscalls or file read permissions? Which mechanisms must be combined with it?
8. Why doesn't a Kubernetes Lease/RBAC ServiceAccount determine the Linux process's UID?
9. How do Pod Security Admission `warn`, `audit`, and `enforce` modes differ?
10. Why shouldn't `privileged: true` be used to resolve a `Permission denied` error?
11. How can an init container or sidecar weaken a Pod's non-root policy?
12. If a workload does not call the Kubernetes API, how should its ServiceAccount token be handled?

**Suggested Answers:**

1. Containers share the node kernel and are isolated by kernel/runtime mechanisms. A high-privilege process can affect resources outside the application if isolation boundaries are weakly configured or have vulnerabilities.
2. `runAsNonRoot` requires a non-zero UID; `allowPrivilegeEscalation: false` prevents processes from gaining extra privileges via escalation mechanisms like setuid. Both solve different problems.
3. Capabilities grant specific kernel privileges to a process. A non-zero UID does not imply the process has zero capabilities.
4. Dropping ALL removes unnecessary capabilities. `NET_BIND_SERVICE` is only needed if the application must bind ports below 1024; this can be avoided by using a higher internal port.
5. The root filesystem becomes unwritable. Separate writable volumes like `emptyDir` must be mounted at the exact temporary/cache directories the application needs.
6. No. Behavior depends on volume type, CSI driver, and runtime; verify actual permissions, ownership change duration, and `fsGroup` support.
7. Seccomp filters syscalls. File control requires appropriate UID/GID, DAC, SELinux/AppArmor, and mount permissions.
8. A ServiceAccount is an identity for calling the Kubernetes API; a Lease is a coordination object. UID/GID are process identities applied by `securityContext`/runtime.
9. `warn` returns warnings, `audit` logs violations, and `enforce` rejects non-compliant Pods.
10. `privileged` grants a broad scope of privileges and can weaken multiple isolation layers. Identify the exact file/capability needed and grant least privilege.
11. An init container can run as root and modify volumes; a sidecar may have broader capabilities, tokens, or volumes than the application. Every container must be reviewed.
12. Set `automountServiceAccountToken: false`; enable token mounting only when there is a specific API need and grant minimal RBAC.
