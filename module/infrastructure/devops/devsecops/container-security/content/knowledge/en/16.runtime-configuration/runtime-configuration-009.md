# Controlling Exec, Attach, Debug, and Administrative Access

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across build, distribution, and workload execution, from image design, vulnerability scanning, SBOMs, and registry protection to Linux privilege restrictions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Runtime Configuration.  
> **Focus:** Controlling interactive and administrative access paths into containers, workloads, and nodes: `exec`, `attach`, `debug`, `port-forward`, file copying, runtime sockets, and Kubernetes administrative permissions.  
> **Scope:** Least-privilege design, time-bound approvals, auditing, session accountability, data controls, and incident response. Namespaces, clusters, and hosts in examples are simulated; practice only in authorized environments.

## 1. Opening Scenario: One Debug Command Becomes a Production Entryway

An order-processing Pod on Kubernetes fails its readiness probe. An on-call engineer runs `kubectl exec` to inspect a configuration file. The command succeeds because the engineer's account holds `pods/exec` permissions across multiple namespaces. Inside the container sit:

- Environment variables holding service endpoints and credentials.
- Secret volumes mounted onto the filesystem.
- A ServiceAccount token projected into the Pod.
- Processes holding read permissions on several data directories.
- Network reachability to databases and internal APIs.

While debugging, the operator copies a configuration file to a laptop for analysis—a file containing sensitive data. Another team member uses the same permissions to open a shell in a production container without a change ticket. The audit log shows only an API request to the `exec` subresource; the system lacks session recording and logs no reason for access.

Incidents do not always begin with container exploits. **Overly broad operational privileges can turn administrative tools into direct paths for data access and command execution.**

Questions that must be answered:

1. Who is allowed to open `exec`/`attach` sessions, and in which namespaces?
2. Does permission cover every Pod and container, or a single scoped workload?
3. Is an interactive production shell truly needed, or do logs/metrics/ephemeral debug suffice?
4. Who approved access, for what reason, for how long, and who is accountable?
5. Are the command, timestamp, user, Pod UID, image digest, and session recorded?
6. Can a debug session read secrets, reach internal networks, or modify filesystems?
7. Are there bypasses through node proxies, container runtime sockets, or cloud consoles?
8. If misuse is suspected, can access be revoked immediately and accessed data scoped?

**Goal:** govern interactive access as a high-privilege operation with explicit scope, time limits, auditing, and impact containment.

### 1.1. Learning Outcomes

After this lesson, learners can:

- Distinguish `exec`, `attach`, `debug`, `port-forward`, `cp`, logs, and node access.
- Explain the boundaries between the Kubernetes API, kubelet/CRI, and container processes.
- Identify RBAC permissions across subresources such as `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, and `nodes/proxy`.
- Separate log-reading Roles from shell-access Roles, avoiding `*` or `cluster-admin` in daily operations.
- Explain why RBAC alone cannot restrict `exec` by command, container, duration, or session contents.
- Reduce risks from Docker/containerd sockets, privileged debugging, host namespaces, and node filesystems.
- Design break-glass access with approvals, TTLs, MFA, session accountability, and revocation.
- Configure audit events, anomaly detection, and incident response for abused interactive access.
- Run read-only/dedicated-namespace labs and verify effective permissions via `kubectl auth can-i`.
- Verify post-debug that permissions, Pods, files, secrets, and runtime posture have returned to baseline.

## 2. Types of Runtime Access to Distinguish

Actions often lumped together as "entering a container" carry distinct privileges and impacts.

| Mechanism | Purpose | Primary impact / risk |
|---|---|---|
| **Logs** | Read container stdout/stderr | Can expose sensitive data accidentally logged by the app |
| **Exec** | Spawn a new process inside a running container | Can run shells/commands, read files, and use credentials within process permissions |
| **Attach** | Connect to stdin/stdout/stderr of an existing main process | Can inject input if stdin is open; observes output |
| **Debug container** | Add an ephemeral container or copy a Pod for diagnosis | Expands privilege surface; may share process/network/volumes depending on setup |
| **Node debug** | Create a diagnostic environment on a node | Can reach host namespaces/filesystems; very high risk |
| **Port-forward** | Tunnel from client machine to a Pod/Service port via API | Exposes internal admin/debug endpoints |
| **Copy files** | Transfer files into/out of a container | Can exfiltrate data or drop unauthorized binaries/configs |
| **Runtime socket** | Invoke Docker/containerd/CRI APIs | Typically equivalent to high-privilege runtime/node administration |
| **Cloud/Kubernetes console** | Access via control plane or cloud provider | Can equal or exceed `kubectl` role permissions |

### 2.1. What Is `exec`?

`exec` instructs the runtime to spawn **a new process** inside a running container. For example, `kubectl exec` or `docker exec` can invoke a specific command, interactive shell, or diagnostic binary.

The new process generally shares the container's filesystem, namespaces, and security context per runtime behavior. Anyone holding `exec` rights can do whatever the container's user/process is permitted to do; if the container runs as root or holds broad capabilities/mounts, impact escalates accordingly.

### 2.2. What Is `attach`?

`attach` connects to an already-running process in the container, typically the main process configured at startup. `attach` does not spawn a new shell/process the way `exec` does.

If the process has stdin open and `attach` permits sending stdin, users can feed input directly into that live process. Thus `attach` can alter application state, not merely "view output." Never enable stdin/TTY on production workloads without clear justification.

### 2.3. Debug Encompasses Multiple Mechanisms

Debugging can involve:

- Running commands inside an existing container.
- Adding an ephemeral container to a Pod.
- Creating a Pod copy with modified command/image/config for diagnosis.
- Creating a debug Pod attached to a node.
- Port-forwarding to an internal endpoint.
- Copying logs, core dumps, or files to an investigation environment.

Each mechanism has its own trust boundary; policy must specify which actions are allowed and who holds authorization.

## 3. Execution Flow: From `kubectl` to the Container Process

Running `kubectl exec` is not simply SSHing into a container. The client sends a request to the Kubernetes API server; the API server authenticates, authorizes, and establishes a streaming connection to kubelet/runtime per supported protocol and version.

```mermaid
sequenceDiagram
    participant User as Operator / kubectl
    participant API as Kubernetes API Server
    participant Auth as AuthN / RBAC
    participant Kubelet as Node Kubelet
    participant CRI as Container Runtime
    participant Proc as Container Process
    User->>API: Request pods/exec (namespace, Pod, container, command)
    API->>Auth: Authenticate and authorize subresource
    Auth-->>API: Allow / Deny
    alt Denied
      API-->>User: Forbidden
    else Allowed
      API->>Kubelet: Streaming exec request
      Kubelet->>CRI: Exec in target container
      CRI->>Proc: Create process / attach streams
      Proc-->>User: stdout/stderr and optional stdin
    end
```

This diagram is a logical model. Transport/streaming details vary across Kubernetes versions, clients, and runtimes; never assume the API server records full terminal sessions merely because it brokers the request.

### 3.1. Control Checkpoints

- **Authentication:** who is the user, service account, or identity provider principal?
- **Authorization:** are they permitted on that namespace, Pod, and subresource?
- **Admission:** do Pod or ephemeral-container create/modify requests comply with policy? Admission does not act as a per-command allowlist for every `exec`.
- **API audit:** who called which subresource, when, with which verb, source metadata, and response status.
- **Kubelet/runtime authorization:** nodes must accept requests solely from configured control-plane identities.
- **Linux/container security:** UID/GID, capabilities, seccomp, LSMs, namespaces, mounts, and process permissions bound blast radius.
- **Session accountability:** capture reason, approver, duration, and session contents where a recording solution is deployed.

### 3.2. Do Not Confuse `exec` with SSH

Containers do not need an SSH daemon; `kubectl exec` operates via the Kubernetes API and runtime integration. Installing SSH daemons inside application images for operations widens the attack surface, adds extra credentials/ports, and complicates control.

### 3.3. API Authority and In-Container Permissions Are Two Layers

RBAC decides whether an operator may request `exec` into a Pod. Once allowed, Linux UID, capabilities, mount flags, and process permissions dictate what the operator can do inside the container. Even a non-root Pod can hold sensitive data readable by the application's UID.

## 4. `exec` and `attach` in Docker and Container Runtimes

### 4.1. `docker exec`

`docker exec` spawns a new process inside a running container. Lab example:

```bash
# Run only against a lab container you manage.
docker exec -it demo-app sh
```

If the image lacks `sh`, the command fails. Never embed shells or debug utilities into production images solely for convenience; use controlled ephemeral debug environments instead.

### 4.2. `docker attach`

`docker attach` connects to the standard streams of the main container process. Depending on stdin/TTY flags, it can send input or interact with the process. Detaching the client does not necessarily stop the container; detach key behavior depends on client/configuration.

### 4.3. Containerd/CRI

In Kubernetes, operators normally go through the Kubernetes API rather than calling containerd directly. Runtimes expose exec/attach via CRI or runtime APIs; direct access to node sockets/containerd endpoints bypasses API server RBAC entirely if a user has node access.

### 4.4. Runtime Sockets Are Administrative Authority

Docker daemon sockets and containerd sockets allow creating containers, mounting host paths, inspecting processes, or mutating runtime state depending on daemon config. **Never mount administrative sockets into application Pods.**

Write access to a Docker socket typically yields very high host authority. For containerd, exact scope depends on socket, namespace, plugins, and authorization; treat direct socket access as privileged administrative access either way.

## 5. Kubernetes `pods/exec`: RBAC Permissions and Their Limits

Kubernetes RBAC grants access down to subresources. An exec request targets the `pods/exec` subresource in a specific namespace.

### 5.1. Pod Read Permissions Do Not Grant `exec`

A Role permitting `get`/`list` on `pods` does not grant `create` on `pods/exec`. However, a user may inherit permissions across multiple RoleBindings/ClusterRoleBindings; always check **effective permissions**, not a single Role YAML.

### 5.2. Example Read-Only Info and Logs Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

This Role allows reading Pod metadata and logs. It grants neither `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, nor Pod edits. Keep in mind logs can still expose secrets/PII, making log-read RBAC a data-access permission.

### 5.3. Example Namespace-Scoped `exec` Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: timeboxed-workload-exec
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

This is strictly Role-level permission; it does not constrain commands, container names, Pod labels, session duration, or business justification. Different clients/transports/versions may use different request methods; verify exact Kubernetes version/client behavior and authorization audits rather than widening verbs arbitrarily to silence errors.

### 5.4. RBAC Is Not a Command Allowlist

Once a user can `exec`, standard RBAC cannot say "allow `date` but block `sh`." Restricting commands requires a dedicated control layer (access gateway, command broker, OPA-integrated workflow, or runtime control) evaluated for bypass risks. Never call `pods/exec` a read-only permission.

### 5.5. Scope Cannot Be Determined from One Role Alone

A namespace-scoped Role narrows scope compared to a ClusterRole, yet if the same user holds broader permissions via a ClusterRoleBinding or cloud IAM, effective access remains wide. Audit groups, ServiceAccounts, impersonation, aggregation rules, and all bindings.

## 6. Other Subresources to Govern Alongside `exec`

| Subresource/API | Common RBAC resource | Why is it sensitive? |
|---|---|---|
| Exec | `pods/exec` | Runs arbitrary processes in container under runtime privileges |
| Attach | `pods/attach` | Connects to stdin/stdout/stderr of live process |
| Port forward | `pods/portforward` | Tunnels directly to Pod ports |
| Logs | `pods/log` | Reads app logs potentially containing secrets/PII |
| Ephemeral containers | `pods/ephemeralcontainers` | Injects debug containers into running Pods |
| Pod proxy | `pods/proxy` | Accesses Pod endpoints through API server proxy |
| Node proxy | `nodes/proxy` | Reaches kubelet API/node endpoints; highly sensitive |
| Pod update/patch | `pods` | Alters images, commands, volumes, or security contexts depending on rights |
| Secrets | `secrets` | Directly reads stored credentials in namespace |
| ServiceAccount token | TokenRequest/API per config | Issues workload identity tokens |
| Node access | SSH/SSM/cloud console | Can bypass API-layer controls entirely |

### 6.1. `attach` Can Mutate Application State

If the main process reads stdin commands, `attach` can inject commands or payloads altering state. Never grant `attach` just so an operator can view output; `logs` is far lower privilege.

### 6.2. `port-forward` Is Not Harmless

`port-forward` can tunnel to admin interfaces, databases, metrics endpoints, or internal-only services. Users can reach endpoints blocked from direct access by network policies or Ingresses. Audit usage, restrict by namespace/Pod, and enforce destination/port policies where supported.

### 6.3. `pods/proxy` and `nodes/proxy`

Proxy permissions open paths to workload endpoints or kubelet itself. `nodes/proxy` is especially sensitive because the kubelet API provides node-level container management functions. Never grant it to app users or observability roles; treat it as node administrative privilege.

### 6.4. `pods/ephemeralcontainers`

Adding an ephemeral container normally requires `update`/`patch` on `pods/ephemeralcontainers` plus Pod read access. This is powerful debugging authority; policies must verify image, identity, security context, target container, and lifespan. RBAC alone cannot govern all container spec fields.

## 7. Ephemeral Containers: Controlled Debugging

Ephemeral containers inject temporary containers into running Pods for diagnosis when application images lack shells/tools. This works well for distroless images, yet should never be viewed as low-risk.

### 7.1. Characteristics

- Added via the `ephemeralcontainers` subresource.
- Not designed as long-lived sidecars; has distinct lifecycle and limits.
- Cannot be arbitrarily removed or modified the way regular containers are.
- Lacks standard support for ports, probes, and resource requests/limits like normal containers.
- Can target another container's process namespace depending on Pod/runtime support and creation flags.
- SecurityContext and profiles still matter; never assume an ephemeral container is safely isolated merely because it is "temporary debug."

Verify Kubernetes version, CRI/runtime, and debug tooling; support details vary.

### 7.2. Safety Rules

1. Use only debug images from an allowlisted registry, digest-pinned, scanned, and signed.
2. Run as non-root where possible; never enable `privileged` out of habit.
3. Never mount host filesystems or sockets without explicit need and special approval.
4. Target process namespaces only when required for the investigation.
5. Never pass secrets via command lines or environment variables.
6. Record Pod UID, app image digest, debug image digest, user, ticket, and timestamps.
7. After the session, archive evidence and evaluate recreating the Pod to clear ephemeral containers rather than assuming simple removal.

### 7.3. Example Approved Debug Image (Illustrative)

```bash
# Placeholder; use only in a lab namespace with an approved debug image.
kubectl debug -n training pod/orders-7d9c \
  --image=registry.example.invalid/approved/debug-tools@sha256:<debug-image-digest> \
  --target=orders
```

`--target` syntax and process-namespace targeting depend on the runtime. This command does not guarantee the debug container is non-root or low-privilege; inspect the resulting ephemeral container manifest and policy beforehand.

### 7.4. Debugging via Pod Copy

`kubectl debug --copy-to` clones a Pod so you can alter commands/images/configs safely. This avoids disrupting the live production Pod, yet you must still check which data/volumes/secrets the cloned Pod mounts. A copy can retain dangerous permissions or mounts unless explicitly stripped.

## 8. Node Debugging and Host Authority

Node debugging carries far higher risk than debugging an app container because it can reach host-level resources.

### 8.1. Capabilities That May Appear

Depending on profile/config, node debug Pods may join host namespaces or mount the host filesystem under paths like `/host`. Certain debug profiles run `privileged` to support deep diagnostics.

### 8.2. Risks

- Reading host files, kubelet configs, logs, and runtime metadata.
- Accessing container runtime sockets or node credentials if mounted/readable.
- Interfering with host process and network namespaces.
- Modifying the host filesystem or runtime state.
- Accessing data across multiple workloads sharing the node.
- Crossing the boundary between workload namespaces and cluster infrastructure.

### 8.3. Usage Conditions

- Explicit approval from SRE/platform security or incident commander.
- Scoped to a specific node/cluster and strict time window.
- Signed, digest-pinned debug image with minimal toolchain.
- `privileged`/`hostPID`/`hostNetwork`/`hostPath` enabled only when justified and recorded on change tickets.
- Session recording or terminal gateway enforced where available.
- Preserve logs/evidence; never alter nodes during read-only investigations without containment authorization.
- Afterward, delete the debug Pod, revoke temporary identities, verify host state, and rotate secrets if exposure is possible.

## 9. `port-forward` and File Copying: Often-Forgotten Data Paths

### 9.1. `port-forward`

A command such as:

```bash
# Lab only; forwards a local port to a Pod in an authorized namespace.
kubectl -n training port-forward pod/orders-debug 18080:8080
```

makes an internal endpoint reachable from the operator's workstation. That endpoint might be blocked from Ingress yet still serve admin APIs or metrics. Never port-forward to databases or admin interfaces without an explicit ticket and justification.

### 9.2. Copying Files

`kubectl cp` transfers files between local machines and containers; its implementation usually relies on `tar` inside the container. Without `tar`, copying can fail or require other paths. From a security view, copying can:

- Drop unauthorized binaries or scripts into a container.
- Extract configs, database dumps, logs, or secret-bearing files.
- Overwrite application files and alter runtime state.
- Create unmanaged copies violating retention/access policies.

Never use `kubectl cp` as an ad-hoc export tool for secrets or customer data outside approved workflows.

### 9.3. Separate Log-Reading Access from Copy/`exec` Access

Operators diagnosing standard failures should rely on logs, metrics, and traces. If file artifacts are genuinely needed, build a dedicated evidence-collection workflow enforcing allowed paths, retention, and redaction. Never grant `exec` as a blanket fix for observability gaps.

## 10. Docker Daemon and Container Runtime Sockets

### 10.1. Why Are Sockets Dangerous?

The Docker daemon normally holds privileges to manipulate containers and host resources. Any client can ask the daemon to spawn new containers with mounts/privileges allowed by daemon settings. Therefore Docker socket access typically equates to very high host administrative power.

Containerd sockets and CRI endpoints are likewise administrative control interfaces; exact permissions depend on daemon/plugins/authorization. Never mount them into workloads for "deploy convenience" or "letting a sidecar manage containers."

### 10.2. Anti-Patterns to Eliminate

- Mounting `/var/run/docker.sock` into application containers.
- Mounting containerd/CRI sockets into monitoring agents holding broad write access.
- Letting developers access sockets on production nodes.
- Running privileged Docker-in-Docker inside unisolated CI runners.
- Using `hostPath` sockets as a workaround for Kubernetes RBAC.
- Granting `sudo` or `docker` group membership to non-node-admin users.

### 10.3. Alternatives

- Use remote build services or authenticated, isolated BuildKit endpoints.
- Use the Kubernetes API with scoped RBAC permissions.
- Collect metrics/logs/runtime security telemetry via read-only interfaces wherever possible.
- Isolate builder nodes from production workload nodes.
- Route node administration through audited bastion/SSM/JIT workflows.
- Never allow app workloads to manage sibling container lifecycles without reviewed architectural justification.

## 11. RBAC: Design Permissions by Task, Not Generic Titles

An RBAC matrix should reflect **specific operational tasks**:

| Role | Common required permissions | Should NOT receive by default |
|---|---|---|
| Observer | `pods` get/list/watch, `pods/log` get | `exec`, `attach`, `portforward` |
| Application operator | View status, logs, rollouts via deployment pipeline | `secrets` get, `nodes/proxy`, `cluster-admin` |
| On-call debugger | Namespace- and time-scoped `exec`/`attach`/`port-forward` | Secret reads, Pod patches, node proxy |
| Debug approver | Approve requests without necessarily executing sessions | `cluster-admin` |
| Platform/node admin | Node access via JIT/bastion during incidents | Using these creds for normal app deployments |
| Security auditor | Audit events, policies, access reports | `exec` into live workloads |
| Registry/CI operator | Build/publish rights scoped to specific repos | Node shells, broad Kubernetes secrets |

### 11.1. Separate Log-Reading Roles from `exec` Roles

The `workload-observer` Role above permits reading Pods and logs only. When `exec` is needed, bind a separate Role to a governed group with an owner and expiration. Separating them makes interactive access stand out as a controlled exception rather than a baseline operator grant.

### 11.2. Example Role for `attach` and `port-forward` in a Lab Namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: limited-debug-access
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/attach", "pods/portforward"]
    verbs: ["create"]
```

This illustrates namespace-scoped rights. `port-forward` can still reach multiple Pods in that namespace depending on requests; a Role cannot restrict destination ports or business reasons. Verify effective permissions and pair with access workflows/policies.

### 11.3. Permission to Add Ephemeral Containers

A Role can grant updates to that subresource:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ephemeral-debug-editor
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["update", "patch"]
```

Never grant this to every on-call engineer by default. Adding a container lets the caller choose images, commands, security contexts, and target settings; admission/policies must inspect those fields.

### 11.4. RoleBindings Are Half of Effective Access

Roles define operations; RoleBindings attach Roles to users, groups, or ServiceAccounts. Effective access also depends on ClusterRoleBindings, other bindings, and external authorizers. Always audit **every binding** tied to groups permitted `exec`.

### 11.5. RBAC Has No Explicit Deny

Kubernetes RBAC is largely additive: another RoleBinding can grant additional permissions. Deleting one binding does not guarantee access is gone if the user retains rights via another group or cluster-level binding. Re-verify effective access after every change.

## 12. Verifying Effective Permissions Before Granting

### 12.1. `kubectl auth can-i`

These commands check the current identity's permissions in the lab namespace:

```bash
kubectl auth can-i get pods -n training
kubectl auth can-i get pods/log -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i create pods/attach -n training
kubectl auth can-i create pods/portforward -n training
kubectl auth can-i patch pods/ephemeralcontainers -n training
```

Output represents an authorization answer at check time, not session approval or proof that all alternate access paths are closed.

### 12.2. Checking Another User or Group

With appropriate impersonation rights, an administrator can check simulated access:

```bash
kubectl auth can-i create pods/exec \
  -n training --as=alice@example.invalid
```

Never grant impersonation broadly just so users can check others' permissions. Impersonation is highly sensitive and must be audited.

### 12.3. Listing Permissions

```bash
kubectl auth can-i --list -n training
```

This helps inspect effective rights within supported scope; it does not replace auditing all RoleBindings/ClusterRoleBindings, group mappings, external authorizers, and cloud control-plane permissions.

### 12.4. Never Treat `can-i` "No" as Proof No Bypass Exists

A user may hold node/SSH rights, cloud console access, proxies, impersonation, or runtime sockets outside Kubernetes RBAC. Threat models must cover all active control planes.

## 13. Auditing: Recording Who Opened Sessions and Accessed What

Kubernetes API audits form the foundation for tracking administrative requests. Audit events typically capture:

- Request timestamp and stage.
- User, groups, and authentication context.
- Verb, request URI, and resource/subresource.
- Namespace and Pod/resource name where applicable.
- Source IP and user agent.
- Response status/code.
- Audit annotations and policy metadata if configured.

### 13.1. Example Metadata-Level Audit Policy

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources:
          - pods/exec
          - pods/attach
          - pods/portforward
          - pods/ephemeralcontainers
  - level: Metadata
    resources:
      - group: ""
        resources:
          - pods
    verbs: ["create", "update", "patch", "delete"]
```

This is a policy fragment example. Real audit policies must integrate existing rules, match ordering, and backend/retention settings; never overwrite a cluster policy with a fragment unreviewed. `Metadata` captures who invoked which resource without deliberately logging full bodies.

### 13.2. Auditing Does Not Equal Session Recording

An API audit event proves a user invoked `pods/exec` on a Pod at a given time. It **does not automatically capture full terminal streams, stdout/stderr, or every action inside the process**. Streaming upgrades and transport/runtime implementations differ; test against your exact version and config.

When session recording is required, deploy an access gateway/recording proxy or vetted recording solution defining capture scope, encryption, retention, privacy, and playback access controls.

### 13.3. Beware Commands in Request URIs

`exec` requests can carry commands/arguments in request URI query parameters, which audit backends may log depending on config. Therefore never pass passwords, tokens, private keys, or secrets in command arguments; they can leak into process metadata, shell histories, audits, traces, or logs.

### 13.4. Fields to Correlate

| Field | Purpose |
|---|---|
| User/subject/groups | Who made the request |
| Namespace/Pod name/UID | Which workload |
| Container name | Which container inside the Pod |
| Image digest | Which running artifact |
| Verb/subresource | `exec`, `attach`, `port-forward`, `ephemeralcontainers` update |
| Source IP/user agent | Client origin |
| Request/response timestamps | API-level duration |
| Change/ticket/approval ID | Business justification |
| Session ID/gateway ID | Links to session recording if present |
| Result/status | Allowed, denied, failed |

Not every field appears in a single audit event; enrich from deployment inventories and access brokers. Never store raw secret values as correlation keys.

## 14. Session Recording and Operator Accountability

### 14.1. When Is Recording Needed?

For production environments handling sensitive data or elevated privileges, organizations may mandate recording for break-glass, node administration, or state-mutating sessions. Routine read-only log access generally does not require full terminal recording.

### 14.2. Recording Must Be Designed Securely

- Notify users and define recording scope per policy/regulations.
- Encrypt recordings at rest and in transit.
- Restrict who can view, export, or delete recordings.
- Enforce appropriate retention and legal holds.
- Audit every access to stored recordings.
- Redact secret values/PII where feasible.
- Never substitute recording for MFA, authorization, or least privilege.
- Never retain session contents indefinitely.

### 14.3. What If Terminal Content Cannot Be Recorded?

At minimum, log session metadata: user, approver, reason, ticket, Pod UID/image digest, observable command class, start/end times, source IP, and outcome. For high-risk commands, consider an allowlisted command broker or alternate diagnostic workflow.

### 14.4. Accountability Is Not Blame

The goal is answering **who, when, why, where, and what within collectible evidence**, supporting investigations and eliminating shared credentials. Never use shared `ops` accounts for interactive sessions; every operator must authenticate individually.

## 15. JIT and Break-Glass Access

**Just-in-time (JIT)** grants permissions only when needed and expires them automatically; **break-glass** provides emergency access when normal workflows cannot handle an outage.

### 15.1. Reference JIT Workflow

1. Operator opens an access request targeting a specific workload/namespace/node.
2. Records incident/change ID, rationale, planned actions, and duration.
3. Independent owner/approver reviews the request.
4. Identity provider/PAM grants short-lived group/role membership or short-lived credentials.
5. Access gateway captures session metadata/recordings per policy.
6. Operator works strictly within the approved scope.
7. Access expires/revokes automatically; verify effective permissions are gone.
8. Review logs, sessions, data transfers, and runtime state.

### 15.2. Break-Glass Requirements

- Pre-designated eligible responders/roles.
- MFA/hardware-backed authentication where supported.
- Isolated, protected, inventoried emergency credentials.
- Minimal privilege scope and duration.
- Immediate alerts whenever used.
- Mandatory post-incident review.
- Never use break-glass to bypass routine change approvals.

### 15.3. When the Approval Service Suffers an Outage

Design and rehearse break-glass paths ahead of time—never keep a "shared password in a wiki." Use sealed emergency credentials or provider recovery flows per policy with strict custody, checkout tracking, auditing, and mandatory rotation after use.

### 15.4. Revocation Means More Than Closing a Terminal

After JIT ends, revoke the group/role/credential and verify effective permissions. Issued access tokens or active streaming sessions may persist depending on architecture; verify revocation and session-termination semantics.

## 16. Restricting Commands and Session Duration

Standard RBAC has no fields restricting `pods/exec` by:

- Permitted commands.
- Arguments or shell built-ins.
- Container name.
- Session duration in minutes.
- Concurrent session count.
- Readable/writable file paths.
- Network destinations reachable by spawned processes.

### 16.1. Additional Control Layers

Combine:

- Access gateways/command brokers with command allowlists and policies.
- Short-lived identities or auto-expiring RoleBindings.
- Admission policies governing ephemeral container specs.
- Runtime security policies monitoring process/network/file activity.
- `NetworkPolicy`/egress controls and service authorization.
- Read-only root filesystems, non-root, dropped capabilities, and seccomp.
- Node isolation and banning runtime socket mounts.

Each layer has blind spots and bypass paths; test `exec`, `attach`, ephemeral, `port-forward`, node access, and cloud console paths.

### 16.2. Shells Are Not the Only Bypass Commands

If an allowlist permits `sh`, `bash`, `python`, `node`, `busybox`, or any binary capable of reading files or spawning subprocesses, command restrictions can be bypassed. Command brokers must understand binary semantics rather than relying on naive string matching as a sandbox.

### 16.3. Enforce Time Limits via Workflows, Not Hoping Operators Log Out

Identity/RoleBinding TTLs and gateway session timeouts shrink exposure windows. Yet already-open sessions may stay alive after binding deletion; test behavior and maintain procedures to terminate active streams during incidents.

## 17. Secrets and Data Exposed Through Debug Sessions

An operator executing into a container can read any file the process identity can read, including secret mounts and configs. `pods/exec` RBAC never hides secrets from the `exec` caller.

### 17.1. Data Sources to Account For

- Environment variables.
- Secret volumes / projected service account tokens.
- Application config files.
- Process arguments and `/proc` metadata per namespace/permissions.
- Mounted sockets/credentials.
- Writable volumes, shared PVCs, and temporary files.
- Logs, heap dumps, and core dumps.
- Metadata service endpoints if network/identity policies permit.

### 17.2. Exposure-Reduction Principles

- Mount secrets strictly into containers that require them.
- Use workload identities / short-lived credentials.
- Restrict service account permissions and disable automount when unneeded.
- Avoid secrets in env vars when file/agent delivery is supported and safer.
- Never mount Docker/containerd sockets into apps.
- Enforce non-root, read-only rootfs, and dropped capabilities.
- Restrict egress and metadata endpoint access.
- Redact logs and never dump environments during debugging.

### 17.3. Never Pass Secrets on Command Lines

Commands like `tool --password=...` leak into shell history, audit request URIs, process listings, and terminal recordings. Use secret managers, credential files, or FD passing rather than raw command arguments.

### 17.4. If Secrets May Have Been Read

Assess scope across all secrets readable by that process identity; rotate/revoke credentials at the issuer, inspect access logs, hunt for file copies, and check data egress. Never dismiss exposure as "just a quick exec."

## 18. Process Identity and Linux Isolation After `exec`

When a new process spawns via `exec`, it normally inherits the container's security context and runtime limits; exact behavior varies by runtime and process namespace. Critical controls:

| Control | Effect | Limitation |
|---|---|---|
| `runAsNonRoot` / UID | Avoids running as root inside container | UID can still read app-granted data |
| `allowPrivilegeEscalation: false` | Blocks certain exec-based privilege elevations | Does not replace capability drops or LSMs |
| `capabilities.drop: ["ALL"]` | Strips Linux capabilities | App may retain necessary added capabilities |
| seccomp | Filters syscalls | Requires proper profiles and testing |
| AppArmor/SELinux | Mandatory access control | Requires host/runtime policy support |
| `readOnlyRootFilesystem` | Restricts writes to rootfs | Writable volumes remain modifiable |
| Read-only mounts | Blocks writes on mounted volumes | Does not block reading contents |
| PID/user namespaces | Isolates process/user IDs | Depends on config/runtime/kernel |

### 18.1. Non-Root Does Not Replace Authorization

An operator running `exec` as a non-root user can still act within that user's file and service scope. If the container runs as root or holds `hostPath`/broad capabilities, risk grows sharply. Inspect `securityContext`, mounts, and host settings.

### 18.2. Read-Only Root Filesystem Does Not Mean Everything Is Read-Only

Mounted volumes may still be writable. Interactive debugging can alter files on PVCs, `emptyDir`, or shared volumes if the user has permissions. Identify every writable path and whether changes survive restarts.

### 18.3. Seccomp and LSMs Constrain Processes, Not Session Authorization

They restrict process syscalls/file access, yet do not control which operator may invoke `exec`. Pair them with RBAC/PAM and runtime security.

## 19. Pod Configurations That Reduce Need for Interactive Access

An observable workload rarely needs production shells:

- Structured logs with correlation IDs and redaction.
- Metrics/health endpoints revealing zero sensitive data.
- Distributed tracing with sampling and PII policies.
- Debug endpoints disabled in production or gated by AuthN/AuthZ.
- Automated diagnostic bundle generation replacing manual `cp`.
- Informative startup/config validation and readiness details.
- Remote profiling enabled solely via approved workflows with auth and TTLs.

### 19.1. Dedicated Debug Images

For distroless apps, maintain separately built, pinned, scanned, and signed debug images. Ensure debug images add no extra privileges or unneeded mounts and are never deployed as regular application images.

### 19.2. Never Leave Debug Mode Enabled Long-Term

Debug modes often enable verbose logging, stack traces, admin routes, or interactive consoles. Use time-bound feature flags with access controls and audits; confirm debug mode is turned off post-incident.

### 19.3. Observability Can Reduce Privileges

When operators diagnose via dashboards, metrics, and sanitized logs, most personnel never need `exec`. Separate read-only observability access from runtime administration.

## 20. Controlling Access Paths Outside the Kubernetes API

Kubernetes RBAC does not cover every administrative avenue.

| Access path | Risk | Control |
|---|---|---|
| Cloud provider console/SSM | Can enter nodes or alter cluster | IAM JIT, MFA, session logs |
| SSH/bastion | Node shell access | Individual accounts, short-lived certs, recording |
| Docker/containerd socket | Runtime/host administration | Never mount into workloads; socket ACLs |
| Kubelet API | Node/container administration | TLS/AuthN/AuthZ, firewalls, avoid broad `nodes/proxy` |
| CI/CD runners | Can deploy/exec using runner tokens | Scoped identities, protected workflows |
| GitOps controllers | Can create/modify Pods | Policies, branch/repo protection, auditing |
| Registry consoles | Can replace images/tags | Scoped publisher roles, digest protection |
| Cloud debug/managed tools | Can access processes/nodes | Auditing, approvals, JIT |
| Host agents | Can inspect processes/files | Read-only interfaces, least privilege |

**Audit bypass paths:** a user denied `pods/exec` who can patch a Deployment's image or command achieves equivalent execution. Govern workload creation/edits, ephemeral container patches, and node admin together.

## 21. Threat Model for `exec`, `attach`, and `debug`

Model threats along **actor → permission → target → capability → data → persistence → evidence**.

| Actor | Permission/entry | Potential impact | Primary control |
|---|---|---|---|
| Ordinary developer | Production `pods/exec` | Read secrets, alter files, call internal APIs | Remove default `exec`, enforce JIT approvals |
| Compromised CI identity | Patch Deployment / create Pod | Run attacker-chosen image/command | Protected workflows, admission, GitOps review |
| Malicious namespace user | `pods/ephemeralcontainers` | Inject debug image and target process | Restrict subresource, image allowlist, policies |
| Compromised operator account | `port-forward`/`exec` | Reach admin endpoints, exfiltrate data | MFA, JIT, session auditing |
| Node administrator | SSH, SSM, `nodes/proxy` | Access multiple containers/host data | Bastion/JIT, node isolation, recording |
| Compromised Pod | Runtime socket/`hostPath` | Manipulate runtime or host | No socket mounts, `hostPath` controls |
| Insider | Shared admin credentials | Weak attribution, unapproved access | Individual identities, PAM, auditing |

### 21.1. Critical Boundaries

- **Namespace boundary:** namespace-scoped Roles do not isolate hosts/nodes.
- **Container boundary:** `exec` into one container does not hide secrets mounted or shared within the Pod.
- **Pod boundary:** ephemeral containers can target process namespaces or share Pod networking.
- **Node boundary:** privileged debug/host mounts cross Pod boundaries.
- **Control-plane boundary:** Pod/Deployment edits or impersonation can substitute for direct `exec`.
- **Data boundary:** logs, dumps, copied files, and `port-forward` can carry data outside the system.

### 21.2. Threat Modeling Questions

1. Who can request a session, and can anyone self-approve?
2. Can a user create Pods or alter images to gain elevated privileges?
3. Can anyone invoke the kubelet API directly or reach runtime sockets?
4. Which secrets can target processes read?
5. Are there egress paths to metadata services, databases, or the control plane?
6. Can files leave via `port-forward`, logs, `cp`, or network egress?
7. Can audits link the operator to exact Pod UIDs and image digests?
8. When a role is revoked, do already-open sessions terminate?

## 22. Bypass Paths to Audit Alongside `exec`

Never inspect `pods/exec` in isolation. These permissions yield equivalent or greater power:

- `create` on `pods` launches arbitrary workloads, constrained only by admission and Pod Security policies.
- `patch`/`update` on Deployments, StatefulSets, DaemonSets, or Jobs swaps images, commands, volumes, service accounts, and security contexts.
- `create` on `pods/portforward` opens tunnels to internal endpoints.
- `update`/`patch` on `pods/ephemeralcontainers` attaches diagnostic containers.
- `get` on `secrets` reads stored credentials directly.
- `create` on `serviceaccounts/token` mints workload tokens per RBAC/config.
- `nodes/proxy`, SSH, or cloud SSM open node-level administration.
- `impersonate` assumes other identities if authorized.
- GitOps/CI credentials rewrite manifests deployed by controllers.

### 22.1. Auditing Workload-Creation Privileges

Someone lacking `exec` who can create privileged Pods, mount `hostPath`, or attach powerful ServiceAccounts gains equal or greater access than `exec`. Inspect Pod Security Admission, policy engines, namespace defaults, allowed registries, and service account rules.

### 22.2. Separating Secret-Read Rights

Never grant `secrets` get/list/watch to operators needing only logs. Creating Pods in a namespace can also indirectly consume Secrets via Pod specs; audit admission/policies alongside workload creation rights.

### 22.3. Impersonation and Service Accounts

Never grant broad impersonation or token-creation privileges for debugging convenience. If required, scope strictly to specific users/service accounts and audit both the caller and impersonated identity.

## 23. Pod Security and Runtime Policies Supporting Debug Controls

Pod Security Standards (`Privileged`, `Baseline`, `Restricted`) govern Pod configs, yet **do not replace RBAC and JIT workflows**.

### 23.1. Attributes to Review When Adding Debug Containers

- Is `privileged` enabled?
- Is `allowPrivilegeEscalation` enabled?
- What are `runAsUser`/`runAsNonRoot`?
- Are extra capabilities added unnecessarily?
- Are host namespaces (`hostPID`, `hostNetwork`, `hostIPC`) used?
- Are `hostPath`s, runtime sockets, or sensitive volumes mounted?
- Is the image from an allowlisted registry, digest-pinned, and signature-verified?
- Are seccomp/AppArmor/SELinux profiles applied?
- What network/service credentials can the debug container reach?

### 23.2. Example `securityContext` for a Debug Container (Illustrative)

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
```

Fields must match image, cluster version, admission policies, and debug needs. Some inspection tools require elevated rights to attach to processes; if elevation is necessary, get explicit approval and document justification rather than enabling `privileged` by default.

### 23.3. Pod Security Admission Does Not Grant Access

Pod Security Admission evaluates Pod security standards at admission time. It does not decide which users can call `pods/exec` or view logs; RBAC, authentication, and access gateways govern that layer.

### 23.4. Ephemeral Container Policies

If your policy engine inspects `pods/ephemeralcontainers`, require allowlisted debug images, digest pinning, non-root, no host mounts, no runtime sockets, and an approved ticket. Test against your exact API/admission version rather than assuming every policy plugin catches subresource updates automatically.

## 24. Safe Operational Workflow for a Debug Session

### 24.1. Before the Session

- Confirm incident/change ID and service owner.
- Identify exact namespace, Pod UID, container name, and image digest.
- State the diagnostic question; check logs/metrics first.
- Choose the lowest-privilege option: logs → diagnostics → `exec` → ephemeral debug → node access.
- Check which secrets/data the process can access.
- Obtain independent approval and JIT access for production.
- Verify time limit, session gateway, recording/audit, and rollback plan.

### 24.2. During the Session

- Use an individual identity, never shared accounts.
- Never print environment variables or token values.
- Run no state-changing commands if performing read-only diagnosis.
- Never install packages or download binaries from the Internet ad-hoc.
- Never copy customer data or credentials onto personal laptops.
- Log key actions and redacted outputs in the incident record.
- Stop immediately if encountering out-of-scope data or signs of compromise.

### 24.3. After the Session

- Close the session/gateway and confirm credentials/roles expired.
- Check for lingering active streams if applicable.
- Account for temporary files, binaries, debug processes, and ephemeral containers.
- Remove/rotate temporary data per retention policy while preserving forensic evidence.
- Verify Pod state, image digest, process list, mounts, and security context.
- Revoke any exposed credentials and review access logs.
- Record outcome, owner, timestamps, and follow-up tasks.
- Reconcile privileges and runtime state back to baseline.

### 24.4. Never Destroy Evidence During Cleanup

If a debug session shows signs of abuse, preserve logs, audit events, container filesystem snapshots, and relevant telemetry per incident response procedures. Never delete Pods or ephemeral containers before the incident commander authorizes evidence preservation.

## 25. JIT Workflow: Auditable Granting and Revocation

Kubernetes RoleBindings lack a native TTL field to auto-expire. JIT relies on workflows, controllers, identity providers, or automation responsible for creating and revoking bindings/memberships.

```mermaid
flowchart TD
    Req["Operator requests access"]
    Scope["Specify namespace, workload, action, duration"]
    Approve{"Independent approval?"}
    Deny["Reject / use read-only diagnostics"]
    Grant["Grant short-lived role or group"]
    Session["Open audited/recorded session"]
    Expire["TTL expires / explicit revoke"]
    Verify["Check effective access and active streams"]
    Review["Review actions, files, secrets, runtime state"]
    Req --> Scope --> Approve
    Approve -->|"No"| Deny
    Approve -->|"Yes"| Grant --> Session --> Expire --> Verify --> Review
```

### 25.1. Minimum Requirements

- Short duration calibrated to risk tier.
- Scoped to one namespace/workload/action.
- Approval cannot be self-approved by the requester.
- Short-lived tokens/identities paired with MFA.
- Auditing of grants, session starts/ends, and revocations.
- Alerts when access exceeds TTL or touches out-of-scope targets.
- Automated revocation plus verification of remaining effective permissions.
- Handling for still-open sessions and previously issued tokens.

### 25.2. Do Not Rely on Group Names Alone

A group named `oncall-debuggers` does not timebox itself. If users remain in the group or hold alternate bindings, privileges persist after tickets close. Automation must audit group memberships, RoleBindings, ClusterRoleBindings, token expiries, and external authorizers.

### 25.3. Break-Glass Never Skips Logging

Even when the approval system is down, log who used the emergency identity, incident ID, target, timestamps, rationale, and post-incident reviewer. Rotate/reseal emergency credentials immediately after use per policy.

## 26. Audit Policies and Session Evidence: Logging Without Leaking Secrets

### 26.1. Audit Events to Capture

- User identity and groups.
- Namespace, resource, subresource, and verb.
- Pod name/UID via enrichment where available.
- Request URI, source IP, user agent, and response code.
- Timestamp/stage and audit ID.
- Approval/change ID from access broker.
- Gateway session ID if applicable.
- Policy decision/reason.

### 26.2. Handle Request URIs and Command Arguments Carefully

An `exec` request can carry command arguments in query strings, and backends may persist `requestURI` depending on configuration. Never pass secrets in `argv`. If command auditing is needed, enforce redaction and recording per policy rather than assuming Kubernetes API audits mask or capture commands identically across versions.

### 26.3. Audit Levels

- `Metadata`: request metadata.
- `Request`: metadata plus request object/body per policy and API support.
- `RequestResponse`: metadata plus request and response bodies where supported.

Streaming subresources do not use standard create/update request/response bodies; raising the audit level will not automatically capture full terminal streams. Test live behavior and balance privacy/storage costs.

### 26.4. Retention and Tamper Resistance

Audit backends require write permissions isolated from operators, proper retention, encryption, time synchronization, and ingestion monitoring. Anyone holding `exec` permissions must never be able to delete audit records of their own sessions.

## 27. Detecting Anomalies in Runtime Access

Signals worth monitoring:

| Signal | Why it matters | Response |
|---|---|---|
| `pods/exec` outside change windows | Possible unapproved access | Verify ticket and approver |
| `exec` from a new user/group | Newly granted privilege or compromised identity | Audit IAM/RBAC changes |
| `exec` into sensitive namespaces | High data/privilege scope | Alert service owner and security |
| Rapid `exec` across multiple Pods | Reconnaissance or misbehaving automation | Inspect actor, source IP, commands if captured |
| `port-forward` to admin/database ports | Potential ingress bypass | Verify purpose and target |
| Unfamiliar ephemeral container image | Possible untrusted tool/binary injection | Check digest, signer, and manifest |
| `nodes/proxy` or node debugging | Host-level authority | Critical alert; confirm approval |
| New runtime socket mount | Potential host privilege escalation | Block/quarantine per policy |
| Large file copies outward | Potential exfiltration | DLP/network/endpoint investigation |
| Secrets read right after `exec` | Credential exposure | Revoke/rotate and audit downstream calls |
| RoleBinding persisting past TTL | JIT cleanup failure | Revoke and inspect effective permissions |
| Session missing owner/ticket | Attribution gap | Suspend access and investigate |

### 27.1. Workload-Specific Baselines

Not every `exec` is malicious; on-call engineers occasionally need access. Baselines per namespace, service tier, shift, identity, target container, and ticket workflow help distinguish normal ops from anomalies.

### 27.2. Correlate Across Sources

Correlate Kubernetes audits, IdP/PAM, access gateways, cloud audits, node logs, runtime telemetry, network flows, and registry pull logs. A single event rarely proves compromise by itself.

### 27.3. Protect Alerts from Sensitive Data Leakage

Never forward raw terminal outputs or command lines containing secrets to unprotected SIEMs or chat channels. Alerts should carry metadata, event IDs, and links to access-controlled investigation stores.

## 28. Responding to Suspected `exec`/`attach`/Debug Abuse

### 28.1. Containment

1. Identify the actor, namespace, Pod UID, node, and timestamps.
2. Revoke the JIT role/token/group; inspect all other bindings granting access.
3. Terminate active sessions at the gateway/control plane where possible and appropriate.
4. Isolate affected workloads/nodes per severity; never delete Pods before preserving evidence.
5. Block egress or credential usage if exfiltration is suspected.
6. Rotate any secrets the process could read or may have exposed.
7. Preserve audit, runtime, network, and cloud evidence.

### 28.2. Investigation

- What command/stream evidence exists? (API audits do not always capture terminal contents.)
- Which files/volumes could have been read or modified?
- Were `kubectl cp`, `port-forward`, or network transfers observed?
- Were new binaries/processes, installed packages, or modified files introduced?
- Were ServiceAccount tokens, cloud metadata, or database credentials accessed?
- Were image digests, Deployments, or ephemeral containers altered?
- Are there persistence indicators across workloads, nodes, CI, or identity providers?

### 28.3. Recovery

- Rebuild/redeploy from approved image digests if integrity is in doubt.
- Revoke/rotate credentials at issuers and confirm old tokens fail.
- Restore manifests/configs from reviewed sources.
- Verify node/runtime integrity if host-level access is suspected.
- Clean up emergency roles, patch policy gaps, and verify JIT automation.
- Add detections covering the abused access vector.
- Conduct post-incident review and update runbooks.

### 28.4. Never Assume Restarting Is Enough

Restarting a Pod clears transient processes, yet does not revoke leaked credentials, close node sessions, remove RoleBindings, or wipe files on persistent volumes. Recovery must cover identity, data, control plane, and runtime together.

## 29. Notes on WebSocket/SPDY Transports and `exec` Permissions

Kubernetes streaming APIs historically used SPDY and support WebSockets in newer versions. Client, API server, and runtime versions affect request methods and fallback behavior.

### 29.1. Verify RBAC Verbs per Cluster Version

The Role examples above use verb `create` on `pods/exec` following common request paths. Certain clients/versions/transports may use `GET`/WebSockets or fallbacks. Before finalizing production Roles:

1. Check Kubernetes server version and `kubectl` client version.
2. Identify the active transport and fallback path.
3. Inspect authorization/audit logs for actual requests.
4. Test `can-i` for `create` on `pods/exec` and, if required by your client/version, check `get` on the subresource per official docs.
5. Never grant broader verbs than needed merely to mask configuration errors.

Do not assume one sample Role fits every cluster version; verify live behavior.

### 29.2. Streaming Sessions Can Outlive RBAC Changes

Deleting a RoleBinding or group membership blocks new requests once authorization caches refresh, yet does not guarantee open streams close immediately. Incident response must check access gateways and active sessions, terminating live streams at the control plane/runtime.

## 30. Lab A — Checking `exec` Permissions Under Your Current Identity

> **Environment:** training cluster or learner-managed namespace; read-only permission checks only, never running commands in production.

### 30.1. Goal

Distinguish Pod/log read access from `exec`/`attach`/`port-forward` and ephemeral container rights.

### 30.2. Practice

```bash
kubectl auth can-i get pods -n training
kubectl auth can-i get pods/log -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i create pods/attach -n training
kubectl auth can-i create pods/portforward -n training
kubectl auth can-i patch pods/ephemeralcontainers -n training
kubectl auth can-i get secrets -n training
```

### 30.3. Questions

- If `get pods` returns `yes` while `create pods/exec` returns `no`, can the operator open a shell?
- If `logs` returns `yes`, can they read secrets accidentally logged by the app?
- If `exec` returns `no` while `patch deployments` returns `yes`, is there a path to alter commands/images?
- If `get secrets` returns `no` while `create pods` returns `yes`, which policies prevent Pods from referencing sensitive Secrets?
- Are node/SSH/SSM permissions audited separately?

### 30.4. Answers

Reading Pods does not grant `exec`. Logs can still expose sensitive data. Patching Deployments or creating Pods yields equivalent execution paths unless blocked by admission/Pod Security controls. Always audit adjacent rights and bypass paths rather than a single `can-i` check.

## 31. Lab B — Creating an Observer Role and Running Negative Permission Tests

> **Apply strictly inside a learner-owned lab namespace. Never apply to production.**

### 31.1. Observer Role Manifest

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

### 31.2. Sample RoleBinding

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-observer-binding
  namespace: training
subjects:
  - kind: User
    name: trainee@example.invalid
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: lab-observer
  apiGroup: rbac.authorization.k8s.io
```

The username is a placeholder. Real user identities depend on your authentication provider; a RoleBinding manifest does not create Kubernetes users.

### 31.3. Verification

- Confirm the observer can read Pod metadata.
- Confirm the observer can read logs if policy permits.
- Confirm the observer is denied `exec`/`attach`/`port-forward`.
- Confirm the user holds no other bindings granting broader rights.
- Record effective permissions before/after along with audit events.

### 31.4. Expected Outcome

The Role grants strictly the listed permissions. If `can-i` still reports `yes` for `exec`, hunt down other ClusterRoleBindings/RoleBindings, group memberships, or external authorizers. Because RBAC is additive, adding a narrow Role never revokes grants from elsewhere.

## 32. Lab C — Practicing Time-Bound JIT Access Requests

**Context:** the `orders` service has a failing Pod in namespace `training`. An operator normally holds log-read permissions only and needs an `exec` session to inspect a temporary file.

### 32.1. Task

Draft an access request record containing:

- Requester and identity.
- Independent service owner/approver.
- Incident/change ID.
- Namespace, Pod UID, container, and image digest.
- Planned action and why logs/metrics are insufficient.
- Start/end times.
- Potentially accessible files/secrets.
- Recording/auditing and data-handling controls.
- Stop, rollback, and revocation conditions.

### 32.2. Automation Design

- Workflow creates scoped membership/RoleBinding.
- TTL managed by identity provider/PAM/controller (RoleBindings have no native TTL).
- Alert emitted on grant and session start/end.
- Auto-revoke at deadline, followed by `can-i` verification and binding check.
- Active session inspection and gateway termination where needed.
- Post-session audit and data-export review.

### 32.3. Failure Injection

- Approver is the same person as requester.
- Ticket expires while RoleBinding remains.
- User retains `exec` via a separate ClusterRoleBinding.
- Previously opened session remains active post-revocation.
- Operator copies a credential-bearing file to a personal laptop.

### 32.4. Guided Answers

Reject any request lacking an independent approver or clear scope. Automation must revoke all granting paths rather than deleting one RoleBinding blindly. Live sessions and minted tokens require explicit termination/expiration handling. If a secret file left the system, rotate/revoke at the issuer and audit access logs.

## 33. Lab D — Inspecting Audit Events for `exec`/`attach`

> **Environment:** lab cluster with audit backend enabled. Learners must never alter production cluster audit policies.

### 33.1. Execution

1. Run `can-i` to confirm permissions.
2. Execute a harmless `exec` session into an assigned lab Pod if authorized.
3. End the session.
4. Query audit events by user, namespace, Pod, and subresource.
5. Record verb, request URI, source IP, response status, timestamp, and audit ID.
6. Check whether the event captured command query parameters.
7. Determine whether terminal input/output was captured.
8. Compare against session gateway recordings if available.

### 33.2. Key Takeaways

API audits prove the request happened without automatically logging terminal streams. Command arguments can appear in request URIs and require protection/redaction. Never include real secrets in test commands.

### 33.3. Questions

- Can you verify who opened the session?
- Can you verify which container and image digest were targeted?
- If audit ingestion drops events, how does the system detect the gap?
- Who holds permissions to read or delete audit records?
- Are recordings encrypted with defined retention and access controls?

## 34. Lab E — Safely Evaluating Ephemeral Containers

**Goal:** understand permissions for adding ephemeral containers and controlling debug images/security contexts.

### 34.1. Pre-Addition Checklist

- Debug image originates from an allowlisted registry and is digest-pinned.
- Image is scanned, signed, and has an owner.
- Non-root user applied where possible.
- No `privileged`, `hostPID`, `hostNetwork`, or `hostPath` unless approved.
- No runtime sockets mounted.
- Targets process namespaces only when genuinely required.
- Secret/data exposure assessed.
- Incident/change ticket and session metadata recorded.

### 34.2. Post-Addition Observation

In the lab namespace, inspect Pod spec and status to verify the ephemeral container, image digest, command, `securityContext`, and timestamps. Never dump Secret objects or environment values.

### 34.3. Wrap-Up

Ephemeral containers do not follow regular container lifecycles and cannot simply be deleted from the Pod spec. Define how to terminate processes and when to recreate Pods cleanly per workflow while preserving incident evidence.

## 35. Lab F — Evaluating `port-forward` and Data Paths

**Context:** an internal admin endpoint listens only on the Pod network. An operator requests `port-forward` from a laptop.

### 35.1. Analysis

1. What functionality and data does the endpoint expose?
2. Who holds `pods/portforward` permissions?
3. Does the endpoint enforce application-level authentication/authorization?
4. Does `port-forward` bypass network ingress policies?
5. Does the local listener bind `localhost` or broader interfaces?
6. Are endpoint requests and API audits logged?
7. Can read-only dashboards or sanitized metrics replace it?

### 35.2. Rules

- Forward only to approved endpoints.
- Bind `localhost` and enforce strict time limits.
- Never tunnel databases or admin APIs merely for convenience.
- Never forward sensitive services lacking proper authorization.
- Record ticket, target Pod/service, port, user, and duration.
- Stop tunnels immediately after work finishes and confirm no listener remains.

Actual `port-forward` commands belong only in labs; never use `port-forward` to bypass production access controls.

## 36. Lab G — Tabletop Investigation of Abused `exec` Permissions

**Scenario:** Audits reveal an operator account opened an `exec` session into a production Pod outside change windows, followed by copying a config file outward.

### 36.1. Team Tasks

- Identify actor, source IP, identity groups, Pod UID, container, and image digest.
- Inspect RoleBindings/ClusterRoleBindings and access gateway approvals.
- Search for `port-forward`, `cp`, and network transfer events.
- Determine all files and secrets readable by that process.
- Check downstream API/DB access following the session.
- Preserve audit, runtime, and network evidence.
- Revoke privileges and terminate active sessions as appropriate.
- Rotate potentially exposed credentials.
- Assess node/runtime integrity if host paths existed.
- Document post-incident actions and owners.

### 36.2. Avoid Jumping to Conclusions

An `exec` audit event alone does not prove a file was read; conversely, zero terminal recording in API audits never proves zero leakage. Correlate multiple telemetry sources and access scopes.

### 36.3. Expected Outcome

The incident report must document evidence, gaps, confidence levels, affected data, revoked credentials, checked workloads/nodes, and remediated controls. Never delete Pods or logs to "clean up" before preserving evidence.

## 37. Case Study 1 — Broad `exec` Role Granted via ClusterRoleBinding

**Context:** A support team needed log-read access in namespace `training`. An old ClusterRoleBinding bound the support group to a ClusterRole allowing `create pods/exec` cluster-wide.

### 37.1. Investigation

- Inspect Roles/ClusterRoles and all matching RoleBindings/ClusterRoleBindings.
- Verify group claims returned by the identity provider.
- Check impersonation rights and usable service accounts.
- Search audit events for `exec` calls outside `training`.
- Check whether the user holds `patch`/`create` workload rights or `Secrets` read access.

### 37.2. Remediation

- Remove the overly broad binding once owners and impact are mapped.
- Grant a namespace-scoped observer Role where needed.
- Create a dedicated JIT Role for `exec` if genuinely required.
- Verify `can-i` using real identities and group memberships.
- Alert whenever `exec` privileges are granted or exercised out of scope.
- Audit adjacent permissions that could provide bypass paths.

**Lesson:** adding a narrow Role never overrides an existing broad ClusterRoleBinding.

## 38. Case Study 2 — Ephemeral Debug Container with Host Access

**Context:** An operator attaches a `privileged` debug container to inspect processes, also enabling `hostPID` and mounting the host filesystem.

### 38.1. Potential Impact

- Observes processes across numerous workloads on the node.
- Reads host logs, configs, and metadata.
- Accesses runtime sockets if mounted.
- Alters host files or runtime states if writable.
- Reads credentials beyond the original application's scope.

### 38.2. Actions

1. Terminate the session and isolate the node/workload per incident policy if unauthorized access is suspected.
2. Preserve Pod spec, audit events, image digests, and session evidence.
3. Verify debug image provenance, signer, and who granted privileges.
4. Check accessed `hostPath`s, process namespaces, runtime sockets, and host files.
5. Rotate potentially exposed credentials.
6. Delete/recreate debug resources per incident commander authorization.
7. Add admission policies blocking `privileged`/`hostPID`/`hostPath` on ephemeral containers.
8. Mandate JIT approval for node-level debugging.

**Lesson:** "ephemeral" describes lifecycle, not low privilege.

## 39. Case Study 3 — `port-forward` Used to Reach an Admin Endpoint

**Context:** An operator holds `port-forward` access across a wide namespace. An internal-only admin service lacks strong authentication.

### 39.1. Investigation

- Check `pods/portforward` audit requests and source IPs.
- Identify the target Pod, Service, and port.
- Inspect application and access logs.
- Check local listeners on the operator machine and accessed data.
- Audit downstream requests to databases and management APIs.

### 39.2. Remediation

- Revoke broad `port-forward` grants and switch to workload/namespace-scoped JIT.
- Enforce authentication/authorization directly on the admin endpoint.
- Provide read-only dashboards/metrics for routine checks.
- Alert on `port-forward` targeting sensitive ports.
- Review network policies and service exposure.

**Lesson:** `port-forward` creates a network tunnel without bypassing app authentication, yet if the endpoint lacks auth, tunneling exposes it to anyone holding `port-forward` rights.

## 40. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Reading Pods means I can `exec`." | RBAC separates `pods` from the `pods/exec` subresource. |
| "`exec` just reads output." | `exec` spawns a new process that can read/write/call networks within container rights. |
| "`attach` equals `exec`." | `attach` joins live streams of the running process and can inject stdin. |
| "Log-read access can never leak secrets." | Applications can accidentally log secrets or PII. |
| "RBAC restricts allowed commands." | RBAC is not a command allowlist. |
| "RoleBindings have built-in TTLs." | RoleBindings lack native TTLs; rely on controllers/IdP/PAM. |
| "Deleting a binding closes all sessions." | Open sessions may persist; verify and terminate explicitly. |
| "Ephemeral containers are low-privilege because they're temporary." | They can still be configured `privileged` or target process namespaces. |
| "Node debugging is like normal Pod debugging." | Node debugging can reach host namespaces, filesystems, and runtimes. |
| "`port-forward` is safe since it binds localhost." | Internal endpoints may hold sensitive admin APIs/data; check listener scope and app auth. |
| "The Docker socket just lists containers." | The socket typically grants very high runtime/host admin authority. |
| "Non-root makes `exec` harmless." | Non-root users still read granted data and call services within app rights. |
| "Read-only rootfs stops all data tampering." | Writable volumes remain modifiable. |
| "Audit logs record full terminal sessions." | API audits normally log request metadata, not stream contents. |
| "No command in audit logs means no commands ran." | Streaming contents may go uncaptured; correlate multiple telemetry sources. |
| "Restarting Pods revokes exposed secrets." | Leaked credentials must be revoked/rotated at the issuer. |
| "Kubernetes RBAC covers all administrative rights." | SSH, SSM, cloud consoles, node proxies, and runtime sockets provide separate avenues. |
| "Without `exec`, a user cannot execute code." | Creating/patching workloads or CI/GitOps access achieves execution. |
| "Shared `ops` accounts are convenient." | They destroy attribution and elevate insider/credential-sharing risks. |
| "Break-glass can skip auditing." | Emergency access strictly requires auditing, owners, and post-incident review. |

## 41. Pre-, During-, and Post-Session Interactive Access Checklist

### Before Session

- [ ] Prefer logs/metrics/diagnostic bundles over shells whenever sufficient.
- [ ] Identify user, group, namespace, Pod UID, container, and image digest.
- [ ] Incident/change ticket and independent approver recorded.
- [ ] Permissions granted JIT with narrow scope and explicit expiration.
- [ ] Verified effective RBAC including cluster-level bindings.
- [ ] Assessed secrets, volumes, network access, and runtime privileges.
- [ ] Debug/ephemeral image is allowlisted, digest-pinned, scanned, and signed.
- [ ] No `hostPath`, `privileged`, `hostPID`, or runtime sockets unless separately approved.
- [ ] Auditing/gateway/recording active with proper retention.
- [ ] Mechanisms ready to terminate active sessions and revoke rights.

### During Session

- [ ] Authenticated via individual identity and MFA per policy.
- [ ] Actions strictly confined to approved scope.
- [ ] Never pass secrets in command arguments or environment dumps.
- [ ] Never copy customer data or credentials to personal machines.
- [ ] Never install unapproved binaries/packages.
- [ ] Make no state changes during read-only diagnosis.
- [ ] Log redacted evidence into the incident/change record.
- [ ] Halt immediately if out-of-scope data or compromise indicators appear.

### After Session

- [ ] Session/gateway closed; active streams verified terminated.
- [ ] JIT group/RoleBinding/credential revoked or expired.
- [ ] Effective permissions re-verified via `can-i` and audits.
- [ ] Debug processes, ephemeral Pods, and `port-forward` tunnels cleaned up per lifecycle.
- [ ] Pod image digest, processes, mounts, and `securityContext` verified intact.
- [ ] Temporary files and exported data handled per retention/evidence policies.
- [ ] Potentially read secrets rotated/revoked at issuers.
- [ ] Audit logs and session evidence preserved.
- [ ] Owner confirmed results and follow-up actions.

## 42. Access Request and Session Record Template

```text
ACCESS-REQUEST-ID:
Incident/change ticket:
Requester identity / groups:
Approver (independent):
Service owner:
Environment / cluster:
Namespace:
Pod name / UID:
Container name:
Image digest:
Requested action: logs / exec / attach / port-forward / ephemeral debug / node access
Reason and diagnostic question:
Why lower-privilege method is insufficient:
Expected command/action category:
Sensitive data potentially accessible:
Secrets/volumes/network exposure review:
JIT role/group:
Grant time:
Expiry time:
Gateway/session ID:
Recording/audit reference:
Source IP / client:
Start / end:
Files copied or data exported:
Changes made:
Credentials exposed or rotated:
Effective permission after revoke:
Runtime state verification:
Outcome / follow-up owner:
```

Never store raw tokens, passwords, private keys, or customer data in this form. Store sensitive session recordings inside access-controlled, encrypted evidence repositories with separate retention policies.

## 43. Self-Check Questions with Answers

**Question 1.** How do `exec` and `attach` differ?  
**Answer:** `exec` spawns a new process inside the container; `attach` connects to an existing running process's streams and can send stdin if configured.

**Question 2.** Does `get pods` automatically grant `exec`?  
**Answer:** No. `exec` is a separate subresource requiring explicit authorization.

**Question 3.** Does a namespace-scoped Role guarantee a user cannot `exec` in other namespaces?  
**Answer:** No, if the user receives rights via a ClusterRoleBinding, another group, or an external authorizer.

**Question 4.** Can RBAC limit an operator to running only the `date` command?  
**Answer:** Not with standard Roles; use a reviewed command broker or access gateway.

**Question 5.** Does a RoleBinding automatically expire after 30 minutes?  
**Answer:** No native TTL exists; use workflows/controllers/IdP/PAM to revoke and verify effective access.

**Question 6.** Does deleting a RoleBinding close every open session?  
**Answer:** Never assume so; check active streams and terminate via gateway/control plane when required.

**Question 7.** Can an ephemeral container be `privileged`?  
**Answer:** Depending on `securityContext`/policies and container-creation rights; enforce Pod security and approvals.

**Question 8.** Why is node debugging high risk?  
**Answer:** It can reach host namespaces, filesystems, runtime sockets, and multiple co-located workloads on that node.

**Question 9.** Does `port-forward` bypass an admin service's authentication?  
**Answer:** Not automatically; however, it exposes internal endpoints, and any endpoint lacking auth becomes abusable.

**Question 10.** Should the Docker socket ever be mounted into an application Pod?  
**Answer:** No; access normally equates to high-privilege runtime/host administration.

**Question 11.** Do API audits capture full terminal streams by default?  
**Answer:** Not automatically; deploy dedicated session recording/gateways when required by policy.

**Question 12.** Should tokens be passed via command arguments to debug tools?  
**Answer:** No; they can leak through request URIs, process metadata, shell history, and recordings.

**Question 13.** If secrets are readable inside a container, can `exec` expose them?  
**Answer:** Yes; `exec` RBAC never hides filesystem/env/secret mounts from the executing process.

**Question 14.** Does non-root make `exec` risk-free?  
**Answer:** No; the process can still read granted data, call services, and modify writable volumes.

**Question 15.** Is restarting a Pod enough after a credential leaks in a debug session?  
**Answer:** No; revoke/rotate at the issuer and confirm old credentials fail.

**Question 16.** What are the most critical requirements before approving node debugging?  
**Answer:** Explicit scope/approval, JIT identity, trusted image, minimal host access, audit/session evidence, and an incident owner.

## 44. Key Glossary

- **Exec:** spawning a new process inside a running container.
- **Attach:** connecting to stdin/stdout/stderr of an existing process.
- **Ephemeral container:** temporary container injected into a Pod for debugging.
- **Port-forward:** tunnel from a client to a Pod/Service port.
- **Subresource:** child resource on the Kubernetes API such as `pods/exec`.
- **RBAC:** Role-Based Access Control, authorizing via Roles and Bindings.
- **Role / ClusterRole:** permission sets scoped to a namespace or entire cluster.
- **RoleBinding / ClusterRoleBinding:** binds a Role/ClusterRole to subjects.
- **Effective permission:** net permissions after combining all bindings and authorizers.
- **JIT:** Just-in-time access granting permissions only for a needed duration.
- **Break-glass:** controlled emergency access path.
- **PAM:** Privileged Access Management.
- **API audit:** log records of control-plane requests/events.
- **Session recording:** capture of interactive session content or metadata per policy.
- **CRI:** Container Runtime Interface.
- **Kubelet:** node agent executing container lifecycles per PodSpec.
- **Runtime socket:** administrative endpoint for Docker/containerd/CRI.
- **HostPath:** volume mounting a node filesystem path into a Pod.
- **HostPID/hostNetwork:** options sharing host namespaces.
- **Pod Security Standards:** policy tiers governing Pod configurations.
- **Seccomp:** system call filtering.
- **AppArmor/SELinux:** mandatory access control mechanisms.
- **Least privilege:** granting strictly needed rights within minimal scope and duration.
- **Runtime reconciliation:** aligning live workload state with desired policy/baselines.

## 45. Official References

Cross-check against your cluster's exact Kubernetes/runtime versions and policy engine:

- Kubernetes Authorization Overview: https://kubernetes.io/docs/reference/access-authn-authz/authorization/
- Kubernetes RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes Debugging Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes Debugging Nodes: https://kubernetes.io/docs/tasks/debug/debug-cluster/kubectl-node-debug/
- Kubernetes Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Docker container exec: https://docs.docker.com/reference/cli/docker/container/exec/
- Docker container attach: https://docs.docker.com/reference/cli/docker/container/attach/
- Docker Engine security: https://docs.docker.com/engine/security/

RBAC manifests, audit policies, debug profiles, and commands in this lesson are educational examples. Before production rollout, verify API versions, transports, RBAC verbs, admission support, runtime behavior, and audit backends in your actual cluster.

## 46. Summary: Runtime Access Is a Special Privilege

`exec`, `attach`, `debug`, `port-forward`, and node access are vital operational tools that can simultaneously expose data, secrets, and execution paths across workloads and hosts. Protecting them demands coordinated layers.

Eight principles to remember:

1. **Choose the lowest-privilege method:** logs/metrics/diagnostics before shells or node access.
2. **Separate subresource permissions:** observers must not receive `exec`, `attach`, `port-forward`, or ephemeral-container edits by default.
3. **Verify effective access:** a narrow Role never overrides broad ClusterRoleBindings, impersonation, or cloud control-plane permissions.
4. **Enforce controlled JIT and break-glass:** independent approvals, TTLs outside RoleBindings, MFA, auditing, and verified revocation.
5. **Understand session risks:** `exec` spawns processes; `attach` can send input; debug/`port-forward`/`cp` can expose data and internal endpoints.
6. **Contain impact at Linux/runtime layers:** non-root, minimal capabilities, seccomp/LSM, read-only mounts, and zero arbitrary runtime sockets or `hostPath`s.
7. **Recognize audit limits:** API audits do not capture terminal streams by default; pair with gateway recording and telemetry, and never pass secrets in command arguments.
8. **Verify post-session:** confirm privileges are revoked, sessions closed, debug artifacts cleaned up, suspected secrets rotated, and evidence preserved.

**Core message:** Never treat "hopping into a container for a quick look" as harmless. Every interactive session needs **an individual identity, clear justification, bounded scope, expiration, auditing, and verified revocation**. Pairing least-privilege RBAC, JIT/PAM, Pod Security, Linux isolation, and runtime monitoring enables fast debugging without turning administrative paths into security bypasses.
