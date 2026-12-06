# Using exec and Ephemeral Debug Containers with Proper Permissions and Support Conditions

A Pod may be running while the application fails to answer requests; or a Pod repeatedly enters `CrashLoopBackOff`, and the image has no shell, `curl`, `ps`, or `nslookup`. In such cases, operators need a way to inspect inside the Pod environment while understanding **access permissions**, **technical prerequisites**, and **risks to the workload**. Kubernetes provides two common mechanisms: `kubectl exec` to run a command in an existing container, and `kubectl debug` to attach an **ephemeral debug container** to a running Pod.

This lesson belongs to the **Workload Troubleshooting** chapter of the Kubernetes module. This knowledge bridges Pods, Deployments, Services, and networking with RBAC, security policies, desired state, and safe incident workflows. The goal is not merely "getting a shell", but **choosing the right tool, gathering enough evidence to explain the failure, and avoiding accidental mutations to production**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `kubectl exec`, ephemeral debug containers, `kubectl debug --copy-to`, and non-shell observation steps.
2. Execute commands in the **right container** inside a multi-container Pod, understanding `-c`, `-it`, and `--`.
3. Attach an ephemeral container when an app image is distroless or lacks diagnostic tools.
4. Verify prerequisites: Kubernetes version, Pod assigned to a Node, container runtime, debug image, RBAC permissions, and Pod Security.
5. Analyze the effects of `--target`, PID namespaces, network namespaces, security contexts, and the fact that ephemeral containers cannot be removed individually from a Pod.
6. Run an inspection, verify findings, and close a debug session safely.

## 2. Four Diagnostic Options and Their Scope of Impact

| Approach | When to Use | Key Prerequisites | Impact |
|---|---|---|---|
| `kubectl get/describe/logs/events` | Start here for every incident; especially when containers have not started or are crashing | Read access to Pods, events/logs | Reads state and logs; spawns no debug process |
| `kubectl exec` | Container is running and already contains the desired binary | Exec connectivity to running container, `pods/exec` permission | Runs a **new process inside the existing container**; does not alter Pod spec, though the command can mutate app state |
| `kubectl debug` adding an **ephemeral container** | Distroless/shell-less image or need standalone tools inside the same Pod | API/subresource and runtime support, Pod scheduled on a Node, `pods/ephemeralcontainers` permission, allowed by admission | Adds a diagnostic container to an **existing Pod**; keeps app image unchanged but mutates Pod spec via subresource |
| `kubectl debug --copy-to` | Need to alter command, image, or env to reproduce an error, especially during continuous crashes | Permission to create new Pods, scheduling/admission compliance, cluster capacity | Creates a **separate Pod copy** with debug config; watch out for side effects from the copy |

**Having no "shell" does not mean the Pod is broken.** Minimal images intentionally omit `/bin/sh`. `kubectl exec` can still execute any binary **present in the container** if runtime and Pod allow it; only running `sh` fails when no shell binary exists.

### Tool Selection Flow

```mermaid
flowchart TD
    A["Workload incident detected"] --> B["get / describe / logs / events"]
    B --> C{"Is Pod assigned to a Node?"}
    C -->|"No"| D["Investigate scheduler, requests,<br/>affinity, taints, PVC"]
    C -->|"Yes"| E{"Is app container running?"}
    E -->|"Yes"| F{"Diagnostic command available inside?"}
    F -->|"Yes"| G["kubectl exec -c ... -- command"]
    F -->|"No"| H["kubectl debug Pod<br/>add ephemeral container"]
    E -->|"No or crash looping"| I["describe, logs --previous, events"]
    I --> J{"Need to change command/image<br/>to reproduce?"}
    J -->|"Yes"| K["kubectl debug --copy-to<br/>in an authorized environment"]
    J -->|"No"| L["Continue analyzing evidence<br/>and related infrastructure"]
    H --> M["Verify RBAC, Pod Security,<br/>runtime, image registry, target"]
    G --> N["Collect evidence and verify"]
    M --> N
    K --> N
```

If a Pod is `Pending` without `.spec.nodeName`, **you cannot use exec or an ephemeral container to debug scheduling**: there is no Node/kubelet running the Pod to host a debug session. Read `PodScheduled`, `FailedScheduling`, and Node/PVC constraints first.

## 3. Start with Low-Impact Observation Steps

The examples below use namespace `demo`, Pod `<pod-name>`, and container `app` as placeholders. Substitute real resource names and verify cluster context and permissions before executing.

```bash
# Confirm which cluster you are targeting.
kubectl config current-context

# Inspect Pod, Node, container names, statuses, and related events.
kubectl get pods -n demo -o wide
kubectl describe pod <pod-name> -n demo
kubectl get pod <pod-name> -n demo -o yaml
kubectl get events -n demo --sort-by=.lastTimestamp

# App logs, including previous terminated container run if available.
kubectl logs -n demo pod/<pod-name> -c app --tail=100
kubectl logs -n demo pod/<pod-name> -c app --previous --tail=100
```

`--previous` returns data only if kubelet still holds logs from a prior container instance. In multi-container Pods, `-c app` avoids mistakenly reading sidecar logs. Any collected logs, events, and specs must be handled under internal data policies, as they can contain sensitive info.

In Pod YAML, look closely at:

- `spec.nodeName`, `status.phase`, `status.conditions`: confirm whether the Pod is scheduled and handled by kubelet.
- `spec.containers[].name`: exact container name to pass to `-c` or `--target`.
- `status.containerStatuses`: `state`, `lastState`, `ready`, `restartCount`.
- `spec.shareProcessNamespace`, `spec.securityContext`, `spec.serviceAccountName`: process visibility and permission boundaries.
- `spec.ephemeralContainers` and `status.ephemeralContainerStatuses`: attached debug containers and their runtime state.

Often, diagnosing an image pull error, volume mount error, or admission denial ends right at `describe`, logs, or Events. Do not attach a new container when existing evidence already suffices.

## 4. Using `kubectl exec` Properly

### 4.1. What Does Exec Actually Do?

`kubectl exec` sends a request to the **`pods/exec` subresource** through the Kubernetes API. The API Server and kubelet coordinate launching a command inside an existing container, streaming input/output and TTY if requested. The command executes **inside that container's environment** with its filesystem, user, security context, and namespaces.

The command can read files, make internal HTTP calls, or inspect processes; it can also modify files, kill processes, add CPU/RAM load, or trigger requests with real side effects. The fact that `kubectl exec` **does not edit the Pod spec** does not mean it has zero operational impact.

### 4.2. Syntax

```bash
# Run a single command: succeeds only if the binary exists in the container.
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/resolv.conf

# Open an interactive shell if the image includes that shell.
kubectl exec -n demo -it pod/<pod-name> -c app -- /bin/sh

# Run non-interactively to avoid terminal dependencies.
kubectl exec -n demo pod/<pod-name> -c app -- /app/healthcheck
```

- `-n demo` selects the namespace.
- `pod/<pod-name>` targets a specific Pod; essential when a Deployment has multiple replicas or is rolling out.
- `-c app` selects the container. Omitting `-c` makes kubectl pick via default/annotation rules, which might not be the container you want.
- `--` separates **kubectl** flags from the command/arguments run **inside the container**.
- `-i` keeps stdin open and `-t` allocates a TTY; `-it` helps for interactive shells but can alter output for scripted parsing or non-TTY pipelines.

Many images include `sh` without `bash`; distroless images may omit both. If you receive `exec: "sh": executable file not found`, do not conclude the API or RBAC is broken. Verify which binaries exist; if external tools are needed, move to an ephemeral container.

### 4.3. A Purposeful Diagnostic Sequence

Suppose the application reports it cannot reach an internal Service:

```bash
# Only if the app image contains these binaries:
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/resolv.conf
kubectl exec -n demo pod/<pod-name> -c app -- cat /etc/hosts
kubectl exec -n demo pod/<pod-name> -c app -- /app/healthcheck
```

In a container with a shell and network utilities, you can check DNS, ports, and HTTP as needed. If `nslookup` or `curl` is missing, that is simply a **missing tool in the image**, not proof DNS/networking is broken. An ephemeral container running a debug image can perform additional checks.

## 5. What Is an Ephemeral Container and How Does It Differ from App Containers?

An **ephemeral container** is a special container attached to an **already-running Pod** for troubleshooting. This feature became stable in **Kubernetes v1.25**. Operators typically use `kubectl debug` rather than calling the API manually, because attaching the container must go through the **`pods/ephemeralcontainers` subresource**—you cannot directly edit `spec.containers` or use `kubectl edit pod`.

Compared to regular application containers:

| Characteristic | Container in `spec.containers` | Ephemeral container in `spec.ephemeralContainers` |
|---|---|---|
Purpose | Runs the Pod's workload | Serves an operator-initiated debug session |
When declared | At Pod/template creation | Attached later via `pods/ephemeralcontainers` |
Automatic restarts | Per Pod `restartPolicy` and controller/kubelet rules | **Does not automatically restart** upon exit |
Declaring `ports`, probes, `resources` | Supported per schema and admission | **Not permitted** on ephemeral containers |
Dedicated scheduling & resource guarantees | Accounted for during Pod scheduling | No dedicated scheduling/resource guarantees; shares current Pod/Node capacity |
Editing or removing individually afterward | Many Pod fields are also immutable; normally replaced via controller | **Cannot be modified or removed individually** once added |
Static Pod support | Regular containers can belong to static Pods | Ephemeral containers are **not supported** on static Pods |

Ephemeral containers are not meant for long-running background tasks, permanent sidecars, cron jobs, or continuous telemetry agents. The resources they consume can still impact app containers and even contribute to eviction/OOM. Keep checks short, lightweight, and targeted; avoid running stress tests or unbounded captures inside user-facing Pods.

### Visualizing the Debug Container's Position

```mermaid
flowchart TB
    User["Operator: kubectl"] --> APIServer["Kubernetes API Server"]
    APIServer -->|"pods/exec"| Kubelet["Kubelet on Node"]
    APIServer -->|"pods/ephemeralcontainers"| Kubelet
    subgraph Pod["Existing Pod"]
      direction LR
      App["Application container<br/>minimal image"] 
      Sidecar["Sidecar (if any)"]
      Debug["Ephemeral debug container<br/>image with tools"]
      Net["Pod network namespace<br/>shared IP and localhost"]
      App --- Net
      Sidecar --- Net
      Debug --- Net
    end
    Kubelet --> App
    Kubelet --> Debug
    Debug -.->|"--target, if supported by runtime"| App
```

Containers in the same Pod share a **network namespace**, so the debug container can normally connect to the app's `localhost` ports. However, their filesystems are not automatically shared; each container has its own root filesystem from its image and may have different mounts. **PID namespace** is also not shared by default: seeing app processes via `ps` depends on `shareProcessNamespace` or runtime support for container targeting.

## 6. Prerequisites Before Using Ephemeral Debugging

### 6.1. Cluster, kubectl, and Runtime

Check client/server versions:

```bash
kubectl version
kubectl get pod <pod-name> -n demo -o wide
```

All of the following conditions must hold:

1. **Kubernetes API** supports ephemeral containers (stable since v1.25; older clusters may have differing requirements).
2. **`kubectl` client** supports `kubectl debug` and the flags used; exact flags, default profiles, and `--profile` support vary by client version.
3. The Pod is a **regular Pod assigned to a Node**; static Pods do not support this feature, and unscheduled Pods have no kubelet to run the debug container.
4. **Container runtime** supports ephemeral containers; using `--target` to view another container's processes further depends on runtime and PID namespace support.
5. **Debug image** is pullable from the registry, matches the Node's CPU/OS architecture, contains needed binaries, and complies with image signing/admission policies.
6. **RBAC and admission** allow attaching debug containers; Pod Security and custom webhooks may reject certain security contexts.
7. Streaming/attach connectivity between `kubectl`, API Server, and kubelet functions properly.

If any prerequisite fails, inspect the returned error message rather than assuming every `kubectl debug` error is an RBAC denial.

### 6.2. RBAC Permissions: Two Distinct APIs

`kubectl exec` and ephemeral debug containers use **different subresources**, so permissions are separate:

| Action | Resource / Subresource | Typical RBAC Verbs Required |
|---|---|---|
Read Pod details | `pods` | `get` (and `list` if listing) |
Read logs | `pods/log` | `get` |
Run `kubectl exec` | `pods/exec` | `create` |
Attach ephemeral container via `kubectl debug` | `pods/ephemeralcontainers` | `patch`, and often `update` depending on client/API |
Interactive attach to debug container | `pods/attach` | `create` when attaching streams |
Create Pod copy with `kubectl debug --copy-to` | `pods` | `create` (plus corresponding read/attach permissions) |

Important note: having `patch pods` **does not** grant `patch pods/ephemeralcontainers`; having `create pods/exec` also **does not** grant permission to add ephemeral containers. Ephemeral container permissions are not included by default in standard `edit`/`admin` roles; administrators must grant them explicitly per cluster policy.

Check your current identity's permissions:

```bash
kubectl auth can-i get pods -n demo
kubectl auth can-i get pods/log -n demo
kubectl auth can-i create pods/exec -n demo
kubectl auth can-i patch pods/ephemeralcontainers -n demo
kubectl auth can-i update pods/ephemeralcontainers -n demo
kubectl auth can-i create pods/attach -n demo
```

`yes` confirms the authorization layer allows that operation; **it does not guarantee** image pulls, runtime, admission, or streaming will all succeed. `no` must be resolved with an appropriate Role/RoleBinding by an authorized administrator. Never grant yourself `cluster-admin` just to fix a debug error.

Example **Role scoped solely to namespace `demo`** for authorized operators (illustrating permissions, without a RoleBinding assigning it to any identity):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-debugger
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

This illustrates a **broad set of debug permissions** across subresources; in real deployments, keep only what is needed, bind only to approved identities, and review access duration. Do not assume `resourceNames` can straightforwardly restrict all `create` requests: resource-name RBAC restrictions have caveats on creation calls, so design scoping by namespace, group, and specific policy.

### 6.3. Pod Security and Security Context

Ephemeral containers are also subject to **Pod Security Admission** and admission webhooks/policies enforced on Pods. Namespaces enforcing `baseline` or `restricted` may reject a default debug image/profile if its security context violates the standard.

```bash
kubectl get namespace demo --show-labels
kubectl get namespace demo -o yaml
```

In `kubectl` versions supporting profiles, you can specify:

```bash
# Pick a profile matching policy, if supported by kubectl and the image.
kubectl debug -n demo -it pod/<pod-name> \
  --image=<approved-debug-image> \
  --target=app \
  --profile=restricted \
  -- sh
```

`--profile=restricted` adjusts security context fields to align with the restricted standard, **though it does not guarantee** every image will run: images configured to run as root, lacking a shell binary, or incompatible with non-root permissions can still be rejected or fail. The `baseline` profile similarly targets the baseline tier. Check `kubectl debug --help` because profiles and defaults differ across versions.

Do not use elevated profiles like `sysadmin` or `netadmin` just to "make it work" without explicit justification, approval, and safety controls. Exec and debug access are privileged capabilities: processes running inside a Pod can reach internal networks, mounted volumes, application data, and potentially service account tokens depending on Pod configuration.

## 7. Attaching an Ephemeral Debug Container Step by Step

Suppose a Pod has an application container named `app` whose image lacks `sh` or network tools. First verify the container name and Pod state:

```bash
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
kubectl auth can-i patch pods/ephemeralcontainers -n demo
```

Attach a debug container with BusyBox tools (only if that image is permitted in your environment):

```bash
kubectl debug -n demo -it pod/<pod-name> \
  --image=busybox:1.36 \
  --container=diag-001 \
  --target=app \
  -- sh
```

Meaning of each option:

- `--image=busybox:1.36`: debug image to add; leaves `app`'s image untouched.
- `--container=diag-001`: name of the ephemeral container; must be unique within the Pod and cannot be reused after adding.
- `--target=app`: requests sharing the target container's PID namespace so you can see its processes, **if supported by the runtime**. Not a Deployment or Service name.
- `-it`: keeps stdin and allocates a TTY.
- `-- sh`: runs the shell available inside the **debug image**.

Inside the debug shell, you can test:

```sh
# Inspect Pod network namespace and DNS configuration.
cat /etc/resolv.conf
ip addr

# Test name resolution if binary is present in the image.
nslookup kubernetes.default.svc.cluster.local

# If the app listens on HTTP port 8080, test from the shared Pod network namespace.
wget -S -O - http://127.0.0.1:8080/health

# Check process visibility, if PID namespace permits.
ps
```

These commands **depend on binaries actually built into the image** (BusyBox applets can vary by build). In Pods with a service mesh, proxy, network policies, or apps using custom certificates/client configs, a test from the debug image does not prove the app container behaves identically: two containers can differ in environment variables, CA trust stores, UIDs, and mounts.

If `app`'s processes are invisible in `ps`, you can still diagnose DNS, ports, or network paths because containers in the Pod share the network namespace. Not seeing a PID **is not proof the app crashed**; check whether the runtime supports targeted process namespaces.

### Verifying the Added Debug Container

```bash
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo

# Read stdout/stderr logs of the debug container if it produced output.
kubectl logs -n demo pod/<pod-name> -c diag-001
```

In the YAML, `spec.ephemeralContainers` records the debug container spec, while `status.ephemeralContainerStatuses` reflects its status once kubelet initializes it. **Exiting the shell does not remove the ephemeral container entry from the Pod.** Even after the debug process terminates, the ephemeral container cannot be removed, edited, or restarted normally; pick a new container name if another debug session is genuinely required.

## 8. `--target`, PID Namespaces, and Key Limitations

By default, a Pod shares its network namespace across containers, **not necessarily its process (PID) namespace**. If the Pod was created with `shareProcessNamespace: true`, containers can see one another's PIDs within Pod bounds, subject to permissions and OS rules. Depending on the container runtime, `kubectl debug --target=app` can join the debug container into `app`'s PID namespace even without `shareProcessNamespace: true`.

Distinguish three layers:

| Observation Layer | When Shared / Visible? | Important Caveats |
|---|---|---|
Pod IP, network interfaces, `localhost` ports | Regular containers in the same Pod share a network namespace | Proxies/iptables/UIDs, network policies, and security rules still apply |
Processes / PIDs of container `app` | When Pod shares PID namespace or runtime supports `--target` | `ps` not showing the app may be a namespace/runtime limit, not a dead app |
App filesystem and mounts | Only via shared mounts or specialized mechanisms with proper permissions | The debug image has its own root filesystem; does not see app files by default |

Reading `/proc` or inspecting processes closely may still be blocked by UID, Linux capabilities, seccomp, AppArmor/SELinux, or organizational policy even when PID namespaces are shared. Do not escalate privileges solely to bypass restrictions if other evidence already explains the incident.

In some `kubectl` versions, a notice like "If you don't see processes ... runtime doesn't support this feature" is a reminder about targeted PID namespace support—it does not mean attaching the ephemeral container failed.

## 9. When Containers Crash: Previous Logs, Ephemeral, or Pod Copy?

In `CrashLoopBackOff`, the container may exit before `kubectl exec` can attach. Start with:

```bash
kubectl describe pod <pod-name> -n demo
kubectl logs -n demo pod/<pod-name> -c app --previous --tail=200
kubectl get pod <pod-name> -n demo -o yaml
```

If the Pod is still assigned to a Node, an ephemeral container can inspect the Pod's resources or network environment, yet it **cannot replace the crashed app container's binary, command, or startup config**. When you need to rerun the app image with an overridden diagnostic command, `kubectl debug --copy-to` can create a new Pod.

Example **strictly on a test Pod** whose image includes `sh`:

```bash
kubectl debug -n demo -it pod/<pod-name> \
  --copy-to=app-debug-copy \
  --container=app \
  -- sh
```

This creates a copy and overrides the command of container `app` inside the copy; **it does not modify the original Pod**. If the original image lacks a shell, choose a copy approach using a debug image or replacing image/command appropriately rather than trying to invoke `sh` in a distroless image. As needed, `--copy-to` can combine with `--image` to add a diagnostic container, `--share-processes` to share PIDs, or `--set-image` to swap container images in the copy; consult `kubectl debug --help` for your version before using.

**A Pod copy can trigger real side effects:** the app might connect to databases, consume queue jobs, write data, or register with external systems. Verify labels, Service selectors, service accounts, credentials, volumes, and connection strings before creating one. For StatefulSets, be especially careful with PVCs and Pod identity; avoid letting a copy write concurrently to production volumes or state.

Do not casually use `--replace`: some versions of `kubectl debug` support deleting the original Pod when using `--copy-to`, which is undesirable when merely investigating.

## 10. Hands-on Lab: From exec to Ephemeral Debug Container

This lab uses a **dedicated practice namespace and Pod**, without touching real workloads. You need permission to create namespaces/Pods, debug permissions, access to the image registry, and policy compliance. If you cannot create namespaces, use an assigned lab namespace and delete only the resources you create.

### Step 1 — Create a Test Application Pod

```bash
kubectl create namespace debug-lab
kubectl run web-debug-demo -n debug-lab \
  --image=nginx:1.27 \
  --restart=Never

kubectl get pod web-debug-demo -n debug-lab -o wide
kubectl describe pod web-debug-demo -n debug-lab
```

Proceed only once the container reaches `Running`. The nginx lab container includes a shell and binaries, so `exec` works:

```bash
# Standard nginx images include the nginx binary and its configuration files.
kubectl exec -n debug-lab pod/web-debug-demo -- nginx -t
kubectl exec -n debug-lab -it pod/web-debug-demo -- /bin/sh
```

Inside the shell, you can read `/etc/nginx/nginx.conf` and leave with `exit`. Do not edit configs because the goal is observation. To gather evidence without opening a shell, `nginx -t` validates config syntax as an example of execing an existing binary.

### Step 2 — Attach an Ephemeral Container

```bash
kubectl auth can-i patch pods/ephemeralcontainers -n debug-lab
kubectl auth can-i create pods/attach -n debug-lab

kubectl debug -n debug-lab -it pod/web-debug-demo \
  --image=busybox:1.36 \
  --container=diag-lab-001 \
  --target=web-debug-demo \
  -- sh
```

`kubectl run` typically names the container after the Pod, but **verify in Pod YAML before passing `--target`**, especially for multi-container manifests. In environments enforcing `restricted` Pod Security, adjust the image/profile as covered in section 6.

Inside the BusyBox shell:

```sh
cat /etc/resolv.conf
wget -qO- http://127.0.0.1:80/
ps
exit
```

If `wget` returns nginx's default HTML page, you have verified the HTTP path from a second container **sharing the Pod network namespace** to port 80. `ps` may or may not display the nginx process depending on runtime/PID namespace support; cross-reference with app status/logs.

### Step 3 — Inspect Again and Clean Up

```bash
kubectl get pod web-debug-demo -n debug-lab -o yaml
kubectl logs -n debug-lab pod/web-debug-demo -c diag-lab-001

# Delete the entire lab only if you created this dedicated namespace and it holds nothing else.
kubectl delete namespace debug-lab
```

Once you exit the shell, `diag-lab-001` remains listed in `spec.ephemeralContainers` until the Pod itself is deleted. Never delete a pre-existing namespace or one shared with others. In GitOps/Helm/Deployment environments, do not delete production Pods merely to "scrub" debug traces if doing so causes disruption.

## 11. Common Errors and First Checks

| Symptom | Common Possibilities | What to Do |
|---|---|---|
 `Forbidden` on `kubectl exec` | Missing `create` on `pods/exec` or blocked by org policy | `kubectl auth can-i create pods/exec -n ...`; request proper access |
 `Forbidden` when adding ephemeral container | Missing `patch/update` on `pods/ephemeralcontainers` | Verify exact subresource and RBAC; do not confuse with `patch pods` |
 `Forbidden` on attach despite adding ephemeral container | Missing `create` on `pods/attach` or streaming path blocked | Inspect container status, attach permission, and connectivity |
 `exec: "sh": executable file not found` | App image contains no shell | Exec an existing binary or use a separate debug image |
 `container not found` / `container is not running` | Wrong `-c`, container not started yet, or crashing too fast | Check `status.containerStatuses`, `describe`, `logs --previous` |
 Pod `Pending` with no `nodeName` | Not scheduled yet | Investigate `FailedScheduling`, Node capacity, affinity, taints, PVC; do not exec yet |
 Adding ephemeral fails due to security policy | Pod Security `baseline/restricted` or webhook rejects image/securityContext | Pick a policy-compliant profile/image; avoid arbitrary privilege escalation |
 `ImagePullBackOff` on debug container | Registry unreachable, wrong tag, missing pull secret, or policy denied | Check Pod Events; select an allowed, architecture-matching image |
 Debug container runs yet `ps` hides app | PID namespace not shared or runtime lacks `--target` support | Check `shareProcessNamespace`, runtime, app status; network checks still work |
 `kubectl exec`/attach fails to open stream | API Server–kubelet, proxy, gateway, or session issue | Read error details; check network path, certs, and control-plane components |
 Debug container `Terminated`, want to reuse same name | Ephemeral containers do not restart and cannot be deleted/edited | Pick a new container name if genuinely needed; avoid repeated sessions |
 Probe from debug image succeeds yet app still gets HTTPS errors | Debug image differs in CA store, env, proxy, IAM/tokens, UID, or app logic | Compare app vs. debug container differences; do not conclude network is wholly healthy |

If an error states the container cannot run `privileged` or fails `runAsNonRoot`, that is a **policy/runtime security issue**—never conclude Kubernetes lacks ephemeral container support.

## 12. Safety, Least Privilege, and Traceability

### 12.1. A Debug Session Often Reaches Further Than Expected

Anyone allowed to exec into a container can read files and make network calls under that container's runtime identity, including resources granted to the app. Anyone allowed to add ephemeral containers can introduce new images, processes, and security contexts into a live Pod within policy limits. Therefore, debug permissions must weigh the **sensitivity of the namespace and workload**, not just "read-only troubleshooting".

Practical safeguards:

1. **Prioritize read-only evidence:** `get`, `describe`, `logs`, and `events` before opening a shell.
2. **Least-privilege access:** grant `pods/exec`, `pods/attach`, or `pods/ephemeralcontainers` to the right operators, namespaces, and time windows. Never grant cluster-wide casually.
3. **Approved images:** use trusted registries, pinned versions, and policy-compliant toolsets. Prefer non-root images when namespaces enforce `restricted`.
4. **Low-impact commands:** avoid editing live configs, killing processes, deleting data, altering firewalls/networks, or running heavy benchmarks when only observation is needed.
5. **Protect secrets:** avoid dumping full environment variables, tokens, or mounted secret contents into terminals, logs, tickets, or screenshots.
6. **Watch resource consumption:** debug containers draw CPU/RAM/disk from the existing Pod/Node; stop heavy tasks if they threaten SLOs.
7. **Audit limits:** Kubernetes audit logs can record API calls like `pods/exec` or `pods/ephemeralcontainers`; **they do not automatically log every interactive command typed inside the shell**. Organizations need processes to record purpose, timestamps, operator, and outcomes.

### 12.2. Closing Out Properly

- `kubectl exec`: `exit` closes the shell; no extra container remains in the Pod spec.
- Ephemeral container: `exit` stops the debug process while its record stays on the Pod; only replacing/deleting the Pod via normal workload lifecycle clears it. Do not restart/roll out production apps solely to clear ephemeral containers without an operational reason.
- `kubectl debug --copy-to`: track the Pod copy as an independent resource, verify nothing depends on it, and delete **only the debug Pod** per environment permissions and workflow; never mistake it for the original Pod.

## 13. Sample Runbook When an App Cannot Reach a Service

Suppose app `api` in namespace `demo` reports timeouts calling `inventory.demo.svc.cluster.local:8080`. Its Pod is `Running` and `Ready`, but the image is distroless.

**Step 1 — Verify impact and destination resources.**

```bash
kubectl get pod -n demo -o wide
kubectl describe pod <api-pod-name> -n demo
kubectl get svc inventory -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=inventory
```

If the Service has no ready endpoints, inspect the selector, readiness, and Pods of `inventory` first; curling from the app will not fix a backend issue. If endpoints look healthy, isolate DNS, network policies, and the app.

**Step 2 — Pick the diagnostic mechanism.** If image `api` already has a built-in healthcheck or suitable binary, run `exec` first. If it has no shell or network tools, verify RBAC/Pod Security and attach an ephemeral container with an approved debug image:

```bash
kubectl auth can-i patch pods/ephemeralcontainers -n demo

kubectl debug -n demo -it pod/<api-pod-name> \
  --image=<approved-debug-image> \
  --container=network-diag-001 \
  --target=api \
  -- sh
```

**Step 3 — Break down the measurements.** Inside the debug container, test Service DNS resolution, TCP connectivity to port 8080, and application response step by step. If DNS resolves yet connection fails, inspect NetworkPolicies, endpoints, kube-proxy/CNI, and destination Service logs. If the debug image connects cleanly while the app still times out, compare proxy/CA settings, the exact address the app dials, timeouts, and app config; do not declare networking completely healthy from one passing `wget`.

**Step 4 — Verify after remediation.** Use live requests or Service error/latency metrics, Pod status, and logs to confirm resolution. Close the session and document evidence, root cause, and config updates applied through the desired-state deployment workflow.

## 14. Self-Check

**Q1.** A Pod is `Running` with a distroless image lacking `/bin/sh`, yet you hold `create pods/exec`. `kubectl exec ... -- sh` fails. Can you conclude RBAC is missing?  
**A:** No. The error can stem from lacking a shell binary in the image. Exec an existing binary or use an ephemeral debug container with a tool-equipped image if permissions and prerequisites allow.

**Q2.** `kubectl auth can-i patch pods -n demo` returns `yes`, yet `kubectl debug` reports `Forbidden` on `pods/ephemeralcontainers`. Why?  
**A:** `pods` and `pods/ephemeralcontainers` are separate RBAC resources/subresources. Explicit `patch` (and usually `update`) permission on `pods/ephemeralcontainers` is required.

**Q3.** Adding an ephemeral container succeeds, yet `ps` shows only the debug shell. The app container stays `Running`. What does this prove?  
**A:** It does not prove the app is dead. PID namespace sharing may be disabled or unsupported by the runtime for targeted containers. Verify app status and namespace settings first.

**Q4.** A Pod is `Pending` with no `nodeName`. Can an ephemeral container inspect the Pod's network namespace on a Node?  
**A:** No. The Pod has not been assigned to a Node for kubelet to create containers. Resolve scheduling first.

**Q5.** Once an operator exits an ephemeral debug shell, can they delete just that container from the Pod to "restore the old config"?  
**A:** No. Once added, an ephemeral container cannot be removed or modified individually, nor does it restart automatically. Manage Pod lifecycle through its controller if replacing the Pod is genuinely warranted.

**Q6.** An SRE wants to clone a payment-processing Pod to keep a debug shell open while the original Pod serves traffic. What is the main risk?  
**A:** The copied Pod can execute app logic, reach external services, consume jobs, or write real data; isolate and inspect config, labels, credentials, volumes, networking, and side effects before running `--copy-to`.

## 15. Key Takeaways

- **`exec`** runs commands inside an existing container; requires the binary to be present and `pods/exec` permissions.
- **Ephemeral debug containers** attach diagnostic images/tools to a live Pod via `pods/ephemeralcontainers`; require RBAC, admission compliance, runtime support, and pullable images. They carry no resource guarantees, do not restart, and cannot be individually removed.
- **`--target`** addresses process inspection via PID namespace; **containers in the same Pod already share a network namespace**, though not the root filesystem by default.
- **`--copy-to`** spawns a new Pod to reproduce with a different command/image; carefully assess impacts on Services, data, and external systems.
- In every case, **Pod status, Events, logs, and Service impact** drive decisions. Least privilege, approved images, and short targeted measurements make troubleshooting effective while keeping operations safe.

### Official References

- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Kubernetes — kubectl debug reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_debug/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
