# Pod security context

## 1. Which permission layer does security context control?

Pod security context is the configuration section for Pod and container security attributes, such as process operating-system identity, privilege escalation, Linux capabilities, volume permissions, and certain kernel control mechanisms.

In Kubernetes PAM, distinguish at least three layers:

| Layer | Core question | Example |
|---|---|---|
| Kubernetes API permissions | Who is allowed to create, edit, or interact with workloads? | RBAC allows creating Pods or opening exec |
| Workload identity | Which principal does the workload use when calling other systems? | ServiceAccount, cloud identity, application credentials |
| Process privileges | What can code inside the container do in the OS? | UID, GID, capabilities, seccomp, file permissions |

A container running with a non-zero UID can still use a token holding cluster-admin privileges if that token is present and accepted by the target system. Conversely, a container running with UID 0 does not automatically receive `cluster-admin` privileges from Kubernetes.

Therefore, security context must coordinate with identity management and access control. It does not replace RBAC, vaults, or JIT privilege-granting workflows.

### Learning objectives

After this lesson, learners can:

1. Distinguish Pod-level and container-level configuration.
2. Choose appropriate UID, GID, and filesystem permissions.
3. Combine non-root, privilege-escalation restrictions, capabilities, and seccomp.
4. Design writable volumes without widening privileges across the entire container.
5. Verify runtime state and manage time-bound privileged exceptions.

## 2. Pod level and container level

### 2.1. Two configuration locations

At the Pod level:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
```

At the container level:

```yaml
spec:
  containers:
    - name: application
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
```

Not every field works at both levels. Place fields accurately according to the cluster version's schema.

### 2.2. When both levels set the same attribute

For attributes present at both levels, the container value can override the Pod value for that container. Pod-level settings should not be treated as immutable constraints that containers cannot alter.

For example, the Pod sets `runAsUser: 10001`, while one container sets `runAsUser: 20001`; that container uses its own value. If a container requests UID 0 while a non-root requirement is in effect, the configuration may be blocked at admission or fail to start, depending on relevant controls.

Review main containers, init containers, and ephemeral containers, not just the first container. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

### 2.3. Common fields

| Field | Common location | Purpose |
|---|---|---|
| runAsUser | Pod or container | UID running the process |
| runAsGroup | Pod or container | Primary GID running the process |
| runAsNonRoot | Pod or container | Requires process not to run as UID 0 |
| fsGroup | Pod | Supplemental group and volume permission handling per supported mechanisms |
| supplementalGroups | Pod | Declared supplemental groups |
| allowPrivilegeEscalation | Container | Restricts gaining additional privileges via program execution mechanisms |
| capabilities | Container | Configures Linux capabilities |
| privileged | Container | Requests privileged mode |
| readOnlyRootFilesystem | Container | Mounts the container's root filesystem read-only |
| seccompProfile | Pod or container | Selects syscall filtering policy |

This table guides Linux examples. Do not copy everything verbatim to Windows; supported capabilities and allowed fields differ.

## 3. runAsUser, runAsGroup, and runAsNonRoot

### 3.1. UID and GID are operating-system identities

`runAsUser` selects the UID for processes started inside the container. `runAsGroup` selects the primary GID.

These numbers do not create new users or groups inside the image, do not automatically edit `/etc/passwd`, and do not automatically change ownership of all files.

A process with UID 10001 still needs read permission on executables, libraries, and configuration; it also needs write permission on the exact directories the application uses.

### 3.2. runAsNonRoot does not choose a safe UID by itself

`runAsNonRoot: true` is a validation requirement not to run as UID 0. It does not automatically convert an image needing root into a non-root-compatible application.

If an image runs as root by default without suitable configuration, the container may fail to start. If image metadata does not allow runtime verification of the requirement, fix the metadata or configure an explicit UID instead of dropping the control.

When UID or GID is unspecified, inspect image metadata and runtime behavior; do not assume every image shares the same default. [Kubernetes API — Pod and SecurityContext](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

### 3.3. Why are all three fields often combined?

An illustrative configuration:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
```

UID and GID specify the desired identity; the non-root requirement expresses an invariant to maintain.

The number 10001 is only an example choice. A platform may assign dedicated UID ranges or require images to support arbitrary UIDs. Follow that model rather than forcing one fixed UID across every application.

### 3.4. Non-root is not all of least privilege

A non-root process can still:

- Read files granted to its UID or group.
- Use mounted credentials or credentials obtained from other sources.
- Call network APIs if network paths allow.
- Act on writable volumes.
- Receive capabilities or other permissions if configuration permits.

PAM aims to restrict each capability by task, not merely achieve a "non-root" label.

## 4. Restricting privilege escalation

### 4.1. allowPrivilegeEscalation

For Linux containers, `allowPrivilegeEscalation: false` relates to the `no_new_privs` mechanism, which helps restrict a process from gaining additional privileges during program execution, such as via set-user-ID or file capability mechanisms.

At the kernel level, `no_new_privs` addresses gaining extra privileges across `exec`; it does not revoke permissions the process already holds. [Linux kernel — No New Privileges Flag](https://docs.kernel.org/userspace-api/no_new_privs.html).

### 4.2. Conclusions not to infer

This setting does not by itself:

- Change the current UID to non-root.
- Clear all Linux capabilities.
- Invalidate Kubernetes tokens.
- Block all kernel or application exploits.
- Make the filesystem read-only.
- Restrict network access permissions.

Combine it with dedicated controls for those capabilities.

### 4.3. Do not combine with privileged and claim safety

Privileged mode and powerful capabilities can defeat other restrictions; APIs and runtimes also enforce constraints on configuration combinations.

Do not design an exception by enabling `privileged` while keeping `allowPrivilegeEscalation: false` to claim the container remains fully restricted.

If an application fails due to an operation needing permission, identify the exact operation and reason before escalating privileges.

## 5. Linux capabilities and privileged containers

### 5.1. Capabilities split up certain privileges

Linux capabilities allow dividing special process powers into distinct permissions rather than relying solely on a root label.

One design starting point is:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Then consider adding a single capability only when there is an identified, verified need. Do not add a broad list to solve every startup error.

### 5.2. Do not infer from UID

A non-zero UID does not prove zero capabilities. UID 0 also does not fully describe active capabilities, namespaces, and runtime restrictions.

When concluding actual permissions, inspect runtime process state and configuration rather than looking solely at one manifest field.

### 5.3. privileged opens scope wider than a specific error

Privileged containers receive powerful capabilities and can bypass or nullify many container kernel restrictions. Therefore, enabling `privileged` to fix a file-write error is a disproportionate expansion of permissions.

Workloads genuinely needing OS, device, or network administration require a separate design and exception workflow. [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/).

### 5.4. Start from required functionality

For example, a web application can be designed to listen on an unprivileged port instead of requesting extra permissions to bind a privileged port.

Changing the port must align with Service and application configurations. Declaring `containerPort` in a manifest does not automatically configure the process to listen on that port.

Do not use a security context change to mask an ununderstood application configuration error.

## 6. Seccomp and other kernel controls

### 6.1. Seccomp filters syscalls

Seccomp restricts which system calls a process may invoke according to a profile.

A commonly used starting configuration:

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

`RuntimeDefault` uses the container runtime's default profile. Profiles can differ across runtimes or versions.

`Localhost` references a profile staged on the node. `Unconfined` applies no corresponding seccomp restriction. Privileged containers must not be assumed still protected by a declared seccomp profile. [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/).

### 6.2. RuntimeDefault is not a promise to block every attack

A malicious program can still cause impact using permitted syscalls and other granted permissions.

Test the application with the expected runtime, kernel, and profile. If errors occur, gather evidence on the relevant syscalls or behavior before switching to `Unconfined`.

Custom profiles also have a lifecycle: they must be distributed to the right nodes, version-controlled, and tested when applications change. [Kubernetes — Restrict a Container's Syscalls](https://kubernetes.io/docs/tutorials/security/seccomp/).

### 6.3. AppArmor and SELinux

AppArmor and SELinux are supplementary controls with distinct policy models. Effectiveness depends on node, kernel, runtime, configuration, and applied profiles or labels.

Do not copy an SELinux label or AppArmor profile from an online example and apply it broadly across all nodes.

When using API fields for these mechanisms, verify cluster versions and support. Merely naming a profile in a manifest does not prove that profile exists and is properly enforced.

### 6.4. Multiple defense layers do not mean identical functions

| Mechanism | Focus |
|---|---|
| UID/GID and file permissions | Access permissions by OS identity |
| Capabilities | Special process powers |
| no_new_privs | Restricts gaining additional privileges via program execution |
| Seccomp | Syscall filtering |
| AppArmor or SELinux | Access-control policies per respective mechanism |
| RBAC | Permissions to perform Kubernetes API requests |

When an operation fails, find the exact denying layer. Do not disable all layers just to make the application run.

## 7. Read-only root filesystem and dedicated writable areas

### 7.1. readOnlyRootFilesystem

`readOnlyRootFilesystem: true` mounts the container's root filesystem as read-only.

It helps reduce modification of files in that filesystem layer. However, separately mounted volumes may still be writable depending on volume configuration and permissions.

It also does not prevent reading data, using tokens, or accessing network services.

### 7.2. Applications may still need to write

Locations commonly needing analysis:

- Temporary directories.
- Application caches.
- PID or socket files.
- Working data.
- Processing outputs.
- Persistent business data.

Identify where writes are genuinely needed, retention duration, and access permissions. Then mount an appropriate area instead of reopening the entire root filesystem.

### 7.3. Do not fix errors with broad chmod

If a new UID cannot write to a directory, inspect ownership, mode, ACLs, groups, mounts, and storage mechanisms.

Opening permissions to all users across entire directories may treat the symptom while erasing boundaries between processes and data.

Building the image properly, preparing volumes, or configuring the application to write to an assigned path may be needed.

### 7.4. Temporary areas also need boundaries

A writable `emptyDir` is still a place where an application can create files. A read-only root filesystem does not stop malicious code from running out of a writable area if other conditions allow it.

Evaluate data, size, and permissions on that area. An illustrative size limit is not an authorization or data-isolation mechanism across workloads.

The application security checklist recommends combining non-root, privilege-escalation restrictions, and read-only root filesystems, though effectiveness must still be verified per application. [Kubernetes — Application Security Checklist](https://kubernetes.io/docs/concepts/security/application-security-checklist/).

## 8. fsGroup, supplementalGroups, and volume permissions

### 8.1. runAsGroup differs from fsGroup

`runAsGroup` is the primary GID of the process. `fsGroup` participates in supplemental groups and volume permission handling per supported mechanisms.

Do not treat `fsGroup` as a UID, nor as a way to change ownership of the entire image filesystem.

A container can read files via group permissions even when UID does not match owner. Thus, permission audits must check full UID, GID, and effective groups.

### 8.2. Not every volume behaves the same way

The effect of `fsGroup` permission changes depends on volume type and driver.

With CSI, drivers can participate in or handle group and mount permissions depending on supported capabilities. Inspect actual driver and storage behavior rather than looking only at manifests. [Kubernetes CSI — FSGroup Support](https://kubernetes-csi.github.io/docs/support-fsgroup.html).

### 8.3. fsGroupChangePolicy

For volumes supporting the corresponding mechanism, `fsGroupChangePolicy` can alter how ownership and permissions are checked or updated.

`OnRootMismatch` can avoid repetitive work when the volume root directory already matches. It is not a check that every file inside always has the right permissions.

Do not apply this assumption to every volume. Kubernetes docs note this field has no effect on volume types such as Secret, ConfigMap, and emptyDir; when CSI handles group processing, understand the driver's responsibility too. [Kubernetes — Volume permission and ownership change](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#configure-volume-permission-and-ownership-change-policy-for-pods).

### 8.4. Supplemental groups can come from the image

Depending on policies and support, group information inside the image can be combined with declared groups.

Therefore, looking at a `supplementalGroups` list in a manifest is not enough to conclude the process only holds those exact groups.

Some versions and runtimes support `supplementalGroupsPolicy: Strict`. If needed, verify cluster and node support, then read actual runtime state; do not put it into every manifest while ignoring compatibility.

### 8.5. Read-only volumes can still hold sensitive data

Read-only mounts prevent certain writes, yet do not prevent reading and exfiltrating data elsewhere.

If a secret or credential is unnecessary, the proper privilege reduction is usually not providing it to that container at all, rather than merely mounting it read-only.

## 9. Illustrative manifest for a restricted Linux workload

Suppose namespace `workload-lab` is already prepared. The application image is built to:

- Run with UID/GID 10001.
- Require no additional capabilities.
- Read configuration from the image without modifying filesystem files.
- Write temporary data only to `/tmp`.
- Need no Kubernetes API calls.
- If serving HTTP, the application itself is configured to listen on port 8080.

The image name below is a placeholder. Replace with an approved, verified image; the manifest does not promise any arbitrary image will run under these conditions.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: context-demo
  namespace: workload-lab
  labels:
    app: context-demo
spec:
  os:
    name: linux

  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false

  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault

  containers:
    - name: application
      image: registry.example.net/pam/context-demo:approved

      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL

      ports:
        - name: http
          containerPort: 8080

      volumeMounts:
        - name: scratch
          mountPath: /tmp

      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi

  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

### 9.1. Key decisions

The Pod sets default identity and seccomp for containers that do not override those corresponding fields.

The main container explicitly states non-privileged, no extra privilege gain via the noted escalation mechanisms, no capabilities retained in the illustrative config, and no writes to the root filesystem.

The `scratch` volume creates a dedicated writable area. `fsGroup` is part of volume permission config needing verification, not a reason to skip checking actual ownership and modes.

Resource values are illustrative only; tune them to workload needs.

### 9.2. What the manifest does not resolve

The manifest does not automatically configure:

- NetworkPolicy or egress limits.
- RoleBindings for humans or workloads.
- Cloud permissions and application credentials.
- Image trust or supply chain.
- Cluster admission policies.
- Session recording and auditing systems.
- Expiration limits for a PAM exception.
- Full operational requirements of a production application.

Do not use a "hardened" manifest as proof that all security layers are complete.

### 9.3. Disabling automount token does not disable all API access

`automountServiceAccountToken: false` controls automatic mounting via that mechanism. It does not block network access to the API server or invalidate credentials supplied by another path.

If the container still receives a token projected into a separate volume, keys in files, or another identity capable of obtaining credentials, manage those paths independently.

## 10. Reviewing all containers and fields outside securityContext

### 10.1. Init containers

An init container may finish before the main container starts yet still affect shared volumes or environments.

If it is granted root or `privileged` to prepare data, the changes it creates can persist after the init container exits.

Determine whether the work can be solved at build time or via suitable volume-permission mechanisms, rather than adding privileged init containers by default.

### 10.2. Sidecars

Sidecars can have different configurations, volumes, and credentials from the main container. Proxies, agents, or collectors also need separate task-scoped permissions.

Do not conclude a Pod is non-root or free of sensitive privileges just because the application container was restricted.

### 10.3. Ephemeral containers and debugging flows

Adding a debug container is a change requiring authority. Access to data, process namespaces, or tools depends on configuration and the actual debug path.

Support workflows must define who may add them, which images are allowed, which permissions are received, and how debug activity ends.

Do not treat it as an exception outside PAM scope.

### 10.4. Host namespaces, hostPath, and devices

Fields such as `hostNetwork`, `hostPID`, `hostIPC`, and host mounts are not governed solely by a single `securityContext` field.

A manifest with non-root and seccomp still needs scrutiny if it requests host-access capabilities.

Similarly, placing an administrative socket or credentials of a powerful service into a container can create privilege paths not fully described by UID.

## 11. Pod Security Standards and admission

### 11.1. Proposed configuration differs from mandatory conditions

Security context in a manifest describes what the workload requests. If someone editing workloads can remove restrictive fields, an acceptance-time control is needed to maintain the baseline.

Pod Security Standards define Privileged, Baseline, and Restricted levels. Specific requirements depend on version and distinguish operating systems.

Restricted is not a guarantee that an application is completely safe. For example, do not infer that meeting this level automatically proves a read-only root filesystem or that the workload lacks access to sensitive data. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

### 11.2. Enforce, audit, and warn

In Pod Security Admission:

- `enforce` can reject Pods violating the chosen policy.
- `audit` logs violations per audit mechanisms.
- `warn` emits warnings, not equivalent to rejection.

Check the exact mode and policy version applied. Do not describe a namespace with only `warn` enabled as blocking violating Pods. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/).

### 11.3. Workload templates and actual Pods

A Deployment contains a Pod template. A Deployment accepted by the API does not prove Pods created by the controller will start.

Check rollouts, events, and actual Pod status. In particular, an admission or runtime condition can keep workloads from reaching running state even though the managing object exists.

### 11.4. Protecting who can alter the baseline

Someone editing namespace labels, admission configurations, or exemptions can impact policy enforcement.

PAM must inventory and restrict those permissions, not only Deployment-editing permissions. If the same person both requests an exemption and disables enforcement, approval boundaries lose effect.

## 12. Verification from manifest to runtime

Distinguish four states:

1. Approved source configuration.
2. PodSpec accepted by the API after relevant processing.
3. Container actually started by the runtime.
4. Process and application holding expected permissions and behavior.

### 12.1. Reading back PodSpec

Example read commands in the lab:

```bash
kubectl --context=pam-lab get pod context-demo   --namespace=workload-lab -o yaml

kubectl --context=pam-lab describe pod context-demo   --namespace=workload-lab
```

Commands in this lesson are examples for learners; they were not executed against a cluster while authoring this documentation.

Inspect image, security context, mounts, status, and events. Readback output can also contain sensitive information; store only necessary portions in evidence.

### 12.2. Checking process identity and attributes

If the lab image contains needed tools and the learner has approved exec permissions:

```bash
kubectl --context=pam-lab exec context-demo   --namespace=workload-lab --container=application -- id

kubectl --context=pam-lab exec context-demo   --namespace=workload-lab --container=application -- cat /proc/1/status
```

You can inspect UID, GID, groups, capabilities, and fields such as `NoNewPrivs` or `Seccomp`.

Values must be interpreted accurately:

- `NoNewPrivs` indicates the corresponding mechanism status of the observed process.
- `Seccomp` in filtering mode does not reveal full profile contents.
- Capabilities must be evaluated using appropriate Linux capability sets and mechanisms.
- The first process's identity does not automatically describe every process at every moment.

If the image lacks a shell or status-reading tools, do not casually add a broad-privilege debug image into production. Pick an approved observation method or verify in a representative lab.

### 12.3. Controlled write testing

In the lab, pre-define a test path under the root filesystem and a path inside the scratch volume.

The expectation is failure to write in the read-only root filesystem area, yet success writing in the scratch area if volume permissions match.

Do not use system files or real business data as test targets. Also do not infer a read-only root filesystem merely because a file fails due to missing DAC permissions; distinguish causes.

### 12.4. Functional business testing

The application must start, process representative tasks, write to assigned areas, and stop cleanly.

A Running container does not prove all code paths are compatible with non-root, read-only root filesystem, or seccomp.

Test infrequent paths such as file rotation, cache creation, library updates, or handling special data types within application scope.

## 13. Diagnosing errors without arbitrary privilege escalation

| Symptom | First direction to check | What not to default to |
|---|---|---|
| Container fails under non-root requirement | Effective UID, image metadata, executable paths | Disabling runAsNonRoot for all workloads |
| Permission denied writing files | Path, UID/GID, mode, ACLs, volume | Enabling privileged or opening permissions to all users |
| Read-only filesystem | Where is the app writing? | Reopening the entire root filesystem |
| System operation failure | Syscalls, capabilities, profile, and runtime | Switching straight to Unconfined |
| Volume mount or write failure | Driver, fsGroup, storage permissions, MAC mechanism | Giving root init container arbitrary chown |
| App API calls denied | Credentials, ServiceAccount, RBAC, or target permissions | Changing UID to 0 to fix API errors |
| Fails only on a subset of nodes | Kernel, runtime, profile, node config | Treating identical manifests as identical runtimes |

### 13.1. Distinguishing startup errors from runtime errors

A container never created may require inspecting events and kubelet status, with no application logs to read.

A container that starts and later fails after a task requires inspecting actual behavior, file paths, or relevant profiles.

Keep observation separate from inference. Do not write "seccomp caused the failure" merely because an app was denied without matching evidence.

### 13.2. Volume errors are not always solved by root

Storage may enforce ACLs, export policies, MAC policies, or driver-specific behavior. Root inside a container does not automatically bypass all those controls.

Fix the exact layer. A recursive ownership change on a shared volume can also impact other workloads.

### 13.3. Every privilege increase needs scope

If confirming an application needs an extra permission, document:

- Exact operation needing permission.
- Relevant container and image version.
- Data or host scope potentially impacted.
- Supplementary controls.
- Testing approach.
- Approver and review expiration.

Do not let a temporary troubleshooting workaround become a standing baseline without evaluation.

## 14. PAM for security context exceptions

### 14.1. Exceptions are managed grants

An exception might involve running UID 0, adding a capability, using another profile, or accessing host resources.

Specify which workload, container, and version it belongs to. Do not grant an exception to an entire namespace if the need belongs only to a narrow task the system can isolate.

Example internal record:

```yaml
exception_reference: EXCEPTION-DEMO-036

target:
  cluster_reference: cluster-demo-a
  namespace: platform-maintenance
  workload_reference: maintenance-job-demo
  container_reference: worker
  image_reference: approved-image-record-demo

requested_change:
  control_reference: one-specific-runtime-capability
  purpose_reference: approved-maintenance-task
  expected_resource_scope: resource-set-demo

approval:
  owner_reference: platform-owner
  reviewer_reference: security-reviewer
  change_reference: CHANGE-DEMO-611

validity:
  expires_at: "2030-07-21T03:00:00Z"

closure:
  source_configuration_reference: baseline-config-demo
  runtime_verification_reference: pending
```

This is illustrative governance data, not a Kubernetes resource that enforces expiration automatically.

### 14.2. JIT does not automatically clear process privileges

Approval expiration or revoking workload-editing permissions does not turn an already-privileged running container into a restricted container.

Plan workload termination or replacement per supported mechanisms, then verify new processes actually run under the baseline.

Many security context fields are not settings you can hot-patch arbitrarily on running Pods. Operations must use appropriate rollout or recreation workflows while tracking service impact.

### 14.3. Desired-state sources must also be updated

If you only replace current Pods while the Deployment or GitOps source still holds the exception, workloads can be recreated with the old privileges.

Closing an exception requires updating managed sources, checking actual Pods, and reconciling remaining objects.

### 14.4. Assessing residual impact

A process that once held strong privileges may have modified volume data or made changes in external systems.

Restoring security context does not automatically revert those impacts. If abuse is suspected, investigate data, credentials, and related actions.

## 15. Auditing and evidence to retain

### 15.1. Configuration evidence

You may need:

- Approved change record.
- Workload template and actual PodSpec.
- Image identifier with managed version or digest.
- Relevant containers and volumes.
- Applied admission policies and exemptions.
- Executing node or node group if affecting supportability.

Do not copy entire volume data just to prove security context.

### 15.2. Runtime evidence

Record inspected attributes and collection methods: UID, GID, groups, profiles, mounts, and representative functional outcomes.

Distinguish:

- Declared.
- Accepted by API.
- Observed applied by runtime.
- Behaviorally tested.
- Insufficient evidence.

A blanket "compliant" label does not convey these levels.

### 15.3. Protecting evidence contents

Do not put tokens, Secret contents, or business data into diagnostic reports.

Even application logs and PodSpecs can contain sensitive info due to how apps are configured. Pick appropriate storage scopes and restrict readers.

### 15.4. Monitoring privilege-widening changes

Changes to monitor include:

- Switching to privileged.
- Changing UID back to 0 or dropping non-root requirements.
- Adding capabilities.
- Switching seccomp to Unconfined.
- Reopening root filesystem when baseline requires read-only.
- Adding host mounts or host-access privileges.
- Adding privileged debug or init containers.
- Changing relevant admission policies or exemptions.

Signals should link to changes and workload versions. An approved change still needs scope verification rather than closing alerts just upon finding a ticket ID.

## 16. Scenario: application fails writing cache after hardening

A reporting application previously ran as UID 0. After switching to non-root and a read-only root filesystem, it fails creating cache under an installation directory path.

The team proposes enabling `privileged` to avoid permission errors.

### 16.1. Root-cause analysis

Determine:

- Does the app genuinely need to modify the installation directory, or is it just using a default cache path?
- Is there configuration to redirect cache to a dedicated writable area?
- Which UID/GID is running?
- Does the target directory belong to a volume or the root filesystem?
- Are any drivers or MAC policies involved?
- Does the error occur in the main container or an init container?

### 16.2. Task-appropriate handling

If cache does not need to live inside the installation directory, move it to a separate path and mount an appropriate scratch area or storage.

The image needs read permissions on executables and configs for the chosen UID. The writable volume needs proper ownership and permissions rather than opening the entire filesystem.

`privileged` is not a business requirement for cache creation. Enabling it expands blast radius without clearly resolving file-permission design.

### 16.3. What to verify after changes

- App runs under desired UID/GID.
- Root filesystem remains read-only.
- Only the cache area is written within expected scope.
- Representative reporting tasks function.
- Credentials are not unintentionally placed into caches or logs.
- Other containers gain no extra privileges.
- Desired state and runtime Pods match the approved plan.

## 17. Verification matrix

The following checks are for authorized environments and work.

| Subject | Representative test | What must be proven |
|---|---|---|
| Non-root | Inspect process identity | Effective UID matches and is non-zero per design |
| Group | Inspect groups and volume permissions | No unexplained unexpected group permissions |
| Root filesystem | Attempt write at predefined lab path | Fails due to intended read-only mechanism |
| Scratch area | Write non-sensitive test data | Writable only within granted scope |
| Capabilities | Observe runtime state | Matches configuration and need |
| no_new_privs | Observe process attributes | Corresponding mechanism applied |
| Seccomp | Verify profile and representative behavior | Correct profile; application still works |
| All containers | Review init, sidecar, and debug | No strong-privilege paths missed |
| Admission | Submit violating lab config per plan | Handled per enforce, audit, or warn mode |
| Exceptions | End maintenance window | Config source and actual workload return to baseline |
| API identity | Check credential paths | Restricted UID does not mask broad API permissions |
| Workload recreation | Check rollout or controllers | Does not recreate Pods with expired exceptions |

Do not just check one Running container and mark everything PASS. Pick matching evidence per item.

## 18. Analysis exercise

A Pod has a main container running UID 10001, `runAsNonRoot: true`, and `readOnlyRootFilesystem: true`.

In the same Pod:

- A privileged init container modifies volume permissions.
- A volume holding credentials mounts read-only into the main container.
- The workload's ServiceAccount holds broad Kubernetes permissions.
- No seccomp profile is explicitly declared.
- The namespace enables only warn mode for Pod security.
- The init container exception has an expiration date in a ticket, without a rollout plan.

The team concludes the Pod achieved least privilege because the main container is non-root and cannot write to the root filesystem.

Answer:

1. Which permission layers are conflated in the conclusion?
2. Does mounting credentials read-only stop the container from using those credentials?
3. What impacts can a privileged init container leave behind?
4. Does warn mode maintain a mandatory baseline?
5. Does ticket expiration alter the running Pod?
6. What evidence is needed to conclude the exception has ended?

### Analysis guidance

The conclusion inspects only part of the main container's process privileges. It omits API identity, volumes, init containers, kernel profiles, and admission.

Credentials mounted read-only can still be read and used per process permissions and target authentication mechanisms. Unneeded credentials should be reduced or removed and principal permissions restricted.

Init containers may have altered volume ownership or data; their completion does not automatically revert those changes.

Warn is not equivalent to enforce. Verify policies actually block out-of-baseline configurations when organizational requirements are mandatory.

Ticket expiration only changes administrative state without enforcement actions. Update desired state, replace workloads per plan, read back Pods, and verify the new runtime.

If strong privileges once existed, also reconcile residual impacts within task or incident scope, not just check whether `privileged` returned to `false`.

## 19. Key points to remember

Pod security context manages part of a workload's OS and runtime privileges. It must work alongside RBAC, workload identity, credentials, networking, and admission.

Non-root, escalation restrictions, minimal capabilities, seccomp, and read-only root filesystems address different facets. No single field alone proves a workload reached least privilege.

Volume permissions must be verified together with UID, GID, groups, storage type, and drivers. Read-only volumes can still expose data or credentials to processes permitted to read them.

In PAM, security context exceptions require scope, approval, evidence, and practical termination. Expiring a grant or ticket does not alter privileges of a running process by itself.
