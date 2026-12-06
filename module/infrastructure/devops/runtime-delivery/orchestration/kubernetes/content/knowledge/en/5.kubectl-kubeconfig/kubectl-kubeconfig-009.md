# Using logs, exec, attach, port-forward, and cp with Appropriate Permissions

## 1. Objectives and Context

In Kubernetes, Pods and containers typically do not expose a direct management console like a traditional server. When a Deployment fails to serve HTTP, Pods keep restarting, or an application needs internal connectivity checks, operators commonly use **`kubectl logs`, `exec`, `attach`, `port-forward`, and `cp`** to gather evidence or diagnose issues.

These commands do not carry equal risk:

- **`logs`** reads a container's output stream, helpful for checking startup, errors, and incoming requests; logs may contain sensitive data.
- **`exec`** starts a new process **inside a running container**, which can modify files, network connections, and application state.
- **`attach`** connects to the stdin/stdout/stderr streams of **an already-running process** inside the container; if stdin is open, input sent can directly affect that process.
- **`port-forward`** creates a temporary forwarding tunnel from the operator's machine to a port inside a Pod; it can expose internal services on the operator's host if bound to the wrong address.
- **`cp`** copies files between the local workstation and a container; it typically relies on `exec` and the `tar` binary inside the container.

This lesson belongs to the **kubectl and kubeconfig** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, supporting deploying, updating, monitoring, and troubleshooting Kubernetes workloads by desired state and safe operational principles. After this lesson, you should clearly distinguish the purpose, usage, required RBAC permissions, and limits of all five commands; complete a cleanable lab on a test cluster; and avoid using the wrong cluster, namespace, or identity.

## 2. Before every command: verify context, namespace, Pod, and container

`kubectl` sends requests to the Kubernetes API server using **kubeconfig**: `cluster` (API server address and TLS settings), `user` (authentication mechanism), and `context` (pairing cluster, user, and default namespace). Kubeconfig governs **where commands are sent and under which identity**, while RBAC determines whether that identity is authorized to act.

```mermaid
flowchart LR
    A["Operator machine<br/>kubectl + kubeconfig"] -->|"TLS + authentication"| B["Kubernetes API server"]
    B --> C{"RBAC allows?"}
    C -->|"No"| D["403 Forbidden"]
    C -->|"Yes"| E["Pod/subresource or streaming channel"]
    E --> F["Kubelet and container"]
```

Check beforehand:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT get namespaces
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
```

Throughout this lesson, **`LAB_CONTEXT` is a placeholder**: replace it with a lab cluster context you have verified yourself. `kubectl-lab` is a dedicated namespace created in section 9. Before creating the namespace, the last command may return `NotFound`; that is normal. Never run write examples against a production cluster without approved processes and permissions.

To list containers in a multi-container Pod:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pods
kubectl --context LAB_CONTEXT -n kubectl-lab get pod WEB_POD_NAME -o jsonpath='{.spec.containers[*].name}'
```

Replace `WEB_POD_NAME` with an actual Pod name after listing. Depending on the operation, specify `-c nginx` (target container). If `-c` is omitted, `kubectl` may select the container from the `kubectl.kubernetes.io/default-container` annotation or the first container; therefore always specify `-c` explicitly on multi-container Pods.

| Element | Example in lesson | Meaning |
| --- | --- | --- |
| Context | `LAB_CONTEXT` | Target cluster and identity in kubeconfig |
| Namespace | `kubectl-lab` | Scope of Pods/Deployments/Services |
| Pod | `WEB_POD_NAME` | Running workload instance; name changes across rollouts |
| Container | `nginx` or `shell` | Specific target when a Pod holds multiple containers |
| `--context` / `-n` / `-c` | Command flags | Reduce risk of acting on wrong cluster, namespace, and container |

> Handle kubeconfig carefully: never share files holding tokens, client certificates, or sensitive access configs. When diagnosing production, prefer read-only commands and verify identity before starting interactive sessions.

## 3. `kubectl logs` — reading stdout/stderr and restart traces

### 3.1. Purpose and usage

`kubectl logs` retrieves logs captured by the runtime/kubelet from a container's **stdout/stderr**. By default it does not read arbitrary log files in the container's filesystem, does not replace centralized logging systems, and does not guarantee retention once a Pod is deleted or node log rotation limits are reached.

```bash
# Read the last 100 lines from container nginx in a Pod
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=100

# Stream new logs with timestamps; Ctrl+C stops client
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --follow --timestamps

# Fetch only recent logs
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --since=10m

# View logs from the previous container run after a restart
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --previous
```

Options above:

| Option | When to use | Limitations |
| --- | --- | --- |
| `--tail=100` | Start with a small slice to avoid flooding the terminal | May miss older errors |
| `--follow` / `-f` | Watch new log lines while reproducing a bug | Stops or misses logs if the Pod is replaced |
| `--timestamps` | Correlate timing with Events, rollouts, and metrics | System clock sync still matters |
| `--since=10m` / `--since-time=...` | Focus on a time window | Depends on logs still retained on the node |
| `--previous` / `-p` | Container crashed/restarted in **the same Pod** | Does not fetch a "previous Pod" replaced by Deployment; errors if no prior instance exists |
| `--all-containers=true` | Read logs across all containers in one Pod | Interleaves sources; add prefixes or read containers individually |

For a Deployment, convenient shortcuts are:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs deployment/web --tail=50
kubectl --context LAB_CONTEXT -n kubectl-lab logs -l app=web --all-containers=true --prefix=true --tail=30
```

When multiple Pods exist, targeting `deployment/web` typically picks one matching Pod; using selector `-l` requires Pod list permissions and may require concurrency settings across many sources. On `CrashLoopBackOff`, combine `logs --previous` with `describe pod` and Events to find why the process exited.

### 3.2. Security scope of logs

An account allowed to read Deployments may not have permission to read logs: the API uses the **`pods/log` subresource**. Granting log access can expose bearer tokens, connection strings, user data, or internal info if the app prints them to stdout/stderr. Never paste raw sensitive logs into tickets, chats, or repositories; filter/redact per organizational policy.

## 4. `kubectl exec` — starting a new command inside a container

### 4.1. Syntax

```bash
# Non-interactive single command
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- ls /tmp

# Interactive shell in a container that includes /bin/sh
kubectl --context LAB_CONTEXT -n kubectl-lab exec -it pod/WEB_POD_NAME -c nginx -- /bin/sh
```

The **`--`** separator marks where the command **inside the container** begins; flags before it are parsed by `kubectl`. `-i` keeps stdin open; `-t` requests a terminal (TTY). In pipelines, automation, or non-TTY environments, omit `-t`. Exit an interactive shell with `exit`.

`exec` does not SSH into the node and does not create a new Pod. The process runs inside the specified container runtime environment, inheriting that container's OS user permissions, filesystem, network namespace, and security limits. *Distroless* or *scratch* images may lack `sh`, `bash`, `ls`, or `tar`; `executable file not found` does not mean the cluster is broken.

Because `exec` can read mounted Secrets, modify files, or call internal APIs, `exec` permission is **much stronger than log read access**. When investigating:

1. Use `logs`, `describe`, Events, and metrics first to gather evidence.
2. Use `exec` only with a concrete technical reason; prefer low-impact inspection commands like `id`, `pwd`, `ls`.
3. Avoid installing packages, editing configs, or patching application data inside a running container; those changes disappear when the Pod is recreated and violate desired-state operations.
4. If an image lacks debug tools, consider an authorized debug Pod / ephemeral container workflow. That mechanism has its own RBAC and admission policies and is not implied by `exec`.

## 5. `kubectl attach` — connecting to the running primary process

`attach` connects to **stdin/stdout/stderr of an existing container process**; it does not start a new shell. This differs from `exec`:

| Comparison | `exec` | `attach` |
| --- | --- | --- |
| Target process | Launches a **new process** inside the container | Attaches to an **existing process** in the container |
| Interactivity | Can open `sh` if present in the image | Accepts input only if the existing process reads interactive stdin |
| Best-fit use case | Running diagnostic commands, checking files, testing network | Resuming an app/REPL/shell session created with stdin + TTY |
| Risk | Command can alter system/files/data | Can send direct input altering or terminating the main process |
| API permission | Usually `create` on `pods/exec` | Usually `create` on `pods/attach` |

The lab in section 9 creates Pod `shell-demo` with main process `/bin/sh` and `stdin: true`, `tty: true`:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab attach -it pod/shell-demo -c shell
```

Once attached, try `pwd` or `echo attached`. Running `exit` terminates **the shell serving as the container's primary process**; in the lab example, Pod `shell-demo` has `restartPolicy: Never`, so it transitions to `Completed`. On production containers, attaching stdin can disrupt the live app process; never use `attach` just to view logs.

If a container has no stdin/TTY or the app ignores stdin, `attach -it` does not turn it into an interactive terminal. When you only need output, `logs --follow` is clearer.

## 6. `kubectl port-forward` — opening temporary local access to a Pod port

`port-forward` tunnels traffic through the Kubernetes API from the machine running `kubectl` to a Pod. It is commonly used to inspect an app or API listening only inside the cluster; **it does not allocate a public IP, create an Ingress, or replace Service/LoadBalancer**.

```bash
# Map localhost:8080 to port 80 of a Pod selected by Service web
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward service/web 8080:80 --address 127.0.0.1
```

The command keeps the terminal open; use another terminal to reach `http://127.0.0.1:8080` from a browser or HTTP client, then press `Ctrl+C` to stop. With a Service, `kubectl` picks one matching Pod to forward to; this is **not production load balancing** and the session drops if that Pod restarts or is replaced.

You can target a Pod directly:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward pod/WEB_POD_NAME 8080:80 --address 127.0.0.1
```

Operational notes to remember:

- `kubectl port-forward` usually binds localhost by default; specify `--address 127.0.0.1` explicitly to limit access strictly to the local host. Avoid `--address 0.0.0.0` on shared machines or untrusted networks without extra protection.
- The channel between `kubectl` and the API server uses kubeconfig TLS/authentication; **the local HTTP service** on the forwarded port may lack its own authentication. Anyone able to reach the bound address can use that tunnel.
- On `address already in use`, port `8080` is occupied locally: choose another local port like `18080:80`.
- If the Pod is not `Running` or the target port is not listening, forwarding fails. Check readiness, container ports, endpoints, and app logs.
- `port-forward` permission can let users bypass normal in-cluster network access boundaries; grant it only to roles that genuinely need diagnostics.

## 7. `kubectl cp` — limited, purposeful file transfers

`kubectl cp` copies between local files/directories and a container:

```bash
# Copy local file to /tmp inside container nginx
kubectl --context LAB_CONTEXT -n kubectl-lab cp ./note.txt WEB_POD_NAME:/tmp/note.txt -c nginx

# Copy from container back to current workstation
kubectl --context LAB_CONTEXT -n kubectl-lab cp WEB_POD_NAME:/tmp/note.txt ./note-from-pod.txt -c nginx
```

These commands require `./note.txt` to exist and placeholder `WEB_POD_NAME` to be replaced with an actual Pod name. Use `-n` or `namespace/pod:path` to avoid namespace mistakes, without mixing conflicting namespaces.

Important limitations:

- `kubectl cp` depends on executing `tar` inside the container. If the image lacks `tar`, the command fails; use approved `kubectl exec` workflows or standardized artifact collection mechanisms instead. Never install tools into a production container just to copy files.
- **There is no separate `pods/cp` RBAC subresource:** users need `pods/exec` capability (plus relevant Pod read access) to transfer data.
- Copying depends on filesystem permissions of the container's user. API `Forbidden` differs from filesystem `Permission denied`.
- Data inside a Pod vanishes when the container/Pod is replaced; `cp` is not a PersistentVolume backup mechanism.
- Never download Secrets, tokens, private keys, or personal data to a workstation without a valid purpose, authorization, and secure storage. When copying from untrusted Pods, watch out for paths, symlinks, and file contents.

For collecting large logs/files or long-term storage, prefer centralized logging, artifact storage, object storage, or controlled backup workflows over manual `kubectl cp`.

## 8. Least-privilege RBAC: which subresources map to which commands?

Kubernetes RBAC evaluates **API group + resource/subresource + verb + scope**. Having `get pods` permission **does not grant** `exec`, `attach`, or `port-forward` access to Pods.

| Action | Resource/subresource usually needed | Common RBAC verb | Common supporting permissions |
| --- | --- | --- | --- |
| List and select Pods | `pods` | `get`, `list` (plus `watch` if watching) | N/A |
| `kubectl logs pod/...` | `pods/log` | `get` | `get pods` to resolve containers; `list pods` if using label selectors |
| `kubectl exec` | `pods/exec` | `create` | Usually `get pods`; transport/client versions may vary |
| `kubectl attach` | `pods/attach` | `create` | Usually `get pods` |
| `kubectl port-forward pod/...` | `pods/portforward` | `create` | Usually `get pods` |
| `kubectl port-forward service/...` | `pods/portforward` | `create` | `get services`, `list/get pods` to pick backend Pod |
| `kubectl cp` | `pods/exec` | `create` | Usually `get pods` plus `tar` execution in container |

**Note:** In certain client versions or streaming transports, HTTP verb mapping can differ; if hitting `Forbidden`, check API server audit logs and your client behavior before modifying Roles. Never grant `*` wildly just to bypass errors.

### 8.1. Example Role/RoleBinding for a lab namespace

Example granting diagnostic permissions inside namespace `kubectl-lab` to ServiceAccount `debugger`. **Do not apply automatically to production**; whoever creates Roles/RoleBindings must hold valid permissions and follow existing authorization policies.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: debugger
  namespace: kubectl-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-debugger
  namespace: kubectl-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach", "pods/portforward"]
    verbs: ["create"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: debugger-access
  namespace: kubectl-lab
subjects:
  - kind: ServiceAccount
    name: debugger
    namespace: kubectl-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: workload-debugger
```

This Role **does not** allow editing Deployments, reading Secrets, or deleting Pods; yet it still grants code execution inside containers via `exec`, which can read files/data accessible to the container and interact with processes. It is a privileged capability and cannot be treated as "read-only" in security terms.

To use the sample, save as `debugger-rbac.yaml`, then apply only if authorized to manage RBAC in the lab cluster:

```bash
kubectl --context LAB_CONTEXT apply -f debugger-rbac.yaml
```

The RoleBinding grants permissions to **ServiceAccount `debugger`**; it **does not automatically grant permissions** to the user logged into your current kubeconfig. In real systems, RoleBindings link to users/groups from an appropriate identity provider. Never create long-lived ServiceAccount tokens just to test this Role.

### 8.2. Checking permissions before use

```bash
kubectl --context LAB_CONTEXT auth can-i get pods -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i get pods/log -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/exec -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/attach -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/portforward -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i get services -n kubectl-lab
```

These commands test **the identity in the active context**, not necessarily ServiceAccount `debugger`. If you have impersonation permissions, append `--as=system:serviceaccount:kubectl-lab:debugger` to test that ServiceAccount's permissions. If lacking impersonation permission, the API server denies the request; do not assume the Role is broken.

**Least-privilege guidance:** scope strictly to the right namespace, grant `pods/log` for log reading; open `pods/exec`, `pods/attach`, and `pods/portforward` only to operations teams that truly need them; enforce RoleBindings, auditing, periodic access reviews, and admission policies. RBAC does not replace network security, secret management, or in-container OS permissions.

## 9. Lab: practicing all five commands on a test cluster

This lab uses an nginx Deployment, a `ClusterIP` Service, and a BusyBox Pod with an interactive shell. Create resources only inside namespace `kubectl-lab` on a **test cluster**. Prerequisites: `kubectl` installed, permission to create namespaces, Deployments, Services, and Pods in the lab cluster, and permission to invoke the required subresources. If denied access, coordinate with the lab administrator per existing process rather than escalating permissions on another cluster.

### Step 1 — Create namespace and workloads

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT create namespace kubectl-lab
```

Save the following as `kubectl-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubectl-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kubectl-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: shell-demo
  namespace: kubectl-lab
spec:
  restartPolicy: Never
  containers:
    - name: shell
      image: busybox:1.36
      command: ["/bin/sh"]
      stdin: true
      tty: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

```bash
kubectl --context LAB_CONTEXT apply -f kubectl-demo.yaml
kubectl --context LAB_CONTEXT -n kubectl-lab rollout status deployment/web
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
kubectl --context LAB_CONTEXT -n kubectl-lab get services
```

Expected: the Deployment has one `Running`/`Ready` nginx Pod, `shell-demo` enters `Running` while the shell awaits input, and Service `web` has a `ClusterIP`. Record the nginx Pod name from `get pods` and substitute it for `WEB_POD_NAME` in the following steps.

> In labs, short tags make examples easy to run. In environments requiring strict reproducibility, pin verified versions or image digests to prevent unexpected changes.

### Step 2 — Read logs

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=30
kubectl --context LAB_CONTEXT -n kubectl-lab describe pod WEB_POD_NAME
```

Read startup nginx logs; note container status, image, and Events. Before any HTTP requests arrive, access logs show no request lines yet. Keep this as a baseline to compare after `port-forward`.

### Step 3 — `exec` and `cp`

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- id
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- ls /tmp
```

Create `note.txt` in your working directory. With Bash:

```bash
printf 'Kubernetes kubectl lab\n' > note.txt
```

Or with PowerShell:

```powershell
Set-Content -Path .\note.txt -Value "Kubernetes kubectl lab"
```

Then run `cp` and verify with `exec`:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab cp ./note.txt WEB_POD_NAME:/tmp/note.txt -c nginx
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- cat /tmp/note.txt
kubectl --context LAB_CONTEXT -n kubectl-lab cp WEB_POD_NAME:/tmp/note.txt ./note-from-pod.txt -c nginx
```

Expected: `cat` prints the copied text; `note-from-pod.txt` is created locally. If `cp` reports missing `tar`, check the image; if `Permission denied`, check the path and user/container permissions.

### Step 4 — `port-forward` and observe HTTP request logs

In Terminal 1:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward service/web 8080:80 --address 127.0.0.1
```

In Terminal 2, open `http://127.0.0.1:8080` in a browser or HTTP client. With PowerShell:

```powershell
Invoke-WebRequest http://127.0.0.1:8080
```

After receiving the nginx welcome page, inspect access logs:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --since=5m --tail=30
```

Expected: a new HTTP request line appears, typically with status code 200. Stop `port-forward` with `Ctrl+C` in Terminal 1. If port 8080 is in use, substitute `18080:80` and visit `http://127.0.0.1:18080`.

### Step 5 — `attach` to the existing shell

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab attach -it pod/shell-demo -c shell
```

Inside the attached shell, run:

```sh
pwd
echo "attach reached the main shell"
exit
```

`exit` terminates the main shell and Pod `shell-demo` transitions to `Completed`; verify:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pod shell-demo -o wide
```

This behavior intentionally highlights the difference between `attach` and `exec`. Never run `attach -it` and type `exit` inside critical application containers.

### Step 6 — Clean up resources

If not using the namespace for another lesson, clean up on the right lab cluster:

```bash
kubectl --context LAB_CONTEXT delete namespace kubectl-lab --wait=false
kubectl --context LAB_CONTEXT get namespace kubectl-lab
```

`get` may briefly show the namespace in `Terminating` before full removal. If the namespace is shared or contains resources not created by this lab, do not delete the namespace; instead delete only the resources you created after verifying the target. Local files `note.txt` and `note-from-pod.txt` can be removed once no longer needed.

## 10. In what order should you troubleshoot errors?

| Symptom | Common possibilities | Verification and resolution |
| --- | --- | --- |
| `The connection to the server ... was refused`, timeout, or TLS error | Wrong context, cluster down, network/VPN, invalid kubeconfig | `config get-contexts`, `cluster-info`, check connectivity and certificates |
| `Error from server (Forbidden)` | Missing RBAC on resource/subresource or wrong identity | `auth can-i` for exact verb/resource, inspect RoleBindings and API audit; request least privilege |
| `NotFound` during `logs`/`exec` | Wrong Pod/namespace or Pod replaced by rollout | `get pods -o wide` and `get rs`, use the new Pod name |
| `container not found`, cannot identify container | Wrong `-c` or container does not exist yet | Inspect `spec.containers`, `status.containerStatuses` via `get pod -o yaml` |
| `logs --previous` has no logs | Container never restarted in that Pod, logs rotated, or no output | Check restart count, Pod Events, centralized logging if available |
| `exec` reports missing `sh`/`bash` | Minimal image has no shell | Run an existing binary or use an authorized debug/ephemeral container workflow |
| `attach` is non-interactive | Process does not read stdin or Pod lacks stdin/TTY | Check Pod spec; use `exec -it` if a new shell is needed |
| `port-forward` fails to connect or resets | Wrong port, Pod not Ready/Running, app not listening, Pod restarted | `get svc/pod`, `describe`, check `targetPort` and app logs |
| `port-forward` reports `address already in use` | Local port is occupied | Pick another local port; do not bind broadly across network interfaces |
| `cp` fails with `tar not found` | Image lacks `tar` binary | Use another approved mechanism or suitable debug image |
| `cp` fails with `Permission denied` | Container user lacks filesystem permissions | Check `id`, `ls -ld` on target path; never escalate container privileges casually |
| Logs appear, unsure which Pod served traffic | Multiple replicas; Service routed to a different Pod | Use `-l` across Pods with `--prefix`, inspect EndpointSlices and routing |

Baseline observation workflow (adjust resource names after verifying):

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
kubectl --context LAB_CONTEXT -n kubectl-lab describe pod WEB_POD_NAME
kubectl --context LAB_CONTEXT -n kubectl-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=100
```

Combining `logs` with Events, readiness, requests/limits, rollout, and controller state distinguishes application bugs from scheduling, networking, and configuration issues. Never treat an `exec` session editing a temporary file as a permanent fix for a Deployment bug: update the source manifest/image/configuration and redeploy per desired-state management.

## 11. Practice scenarios and self-check

**Scenario 1:** One container in a three-container Pod just restarted and you need to know why it crashed. Use `kubectl logs pod/POD -c CONTAINER --previous --tail=100`, paired with `describe pod` and Events; do not use `attach` to read past logs.

**Scenario 2:** You only have `get pods`, and running `exec` returns `Forbidden`. You need `create` on `pods/exec` in the proper namespace if policy permits; simple Pod read permission is not enough.

**Scenario 3:** An HTTP service only has `ClusterIP`, and you want to test it from your laptop. You can run `port-forward service/NAME 8080:80 --address 127.0.0.1` if authorized; you do not need to change the Service to `LoadBalancer`.

**Scenario 4:** `kubectl cp` fails because a distroless image lacks `tar`. Choose an appropriate artifact collection workflow or authorized debug environment instead of granting `cluster-admin` or hastily altering the production image.

**Scenario 5:** An SRE needs to read logs in a namespace without shell access. A Role granting only `get/list pods` and `get pods/log` fits far better than a Role with `create pods/exec`, `pods/attach`, and `pods/portforward`.

### Safe operation checklist

1. Verify **context, namespace, Pod, container, and identity** via kubeconfig before running commands.
2. Pick **`logs` to read**, `exec` to launch a new process, `attach` to connect to an existing process, `port-forward` for a local tunnel, and `cp` for controlled file transfers.
3. Check **`pods/log`, `pods/exec`, `pods/attach`, `pods/portforward`** and related `get/list` permissions with `kubectl auth can-i` when needed.
4. Keep port-forwarding bound to `127.0.0.1`; treat logs, copied files, and interactive sessions as potentially sensitive data.
5. Gather evidence before modifying anything; update desired state in manifests/controllers for lasting changes, and clean up lab resources afterward.

Mastering these five commands helps Kubernetes operators investigate workloads faster while preserving **least privilege, traceability, and desired-state control** across the cluster.
