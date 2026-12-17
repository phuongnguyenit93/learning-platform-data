# Exec, Attach, Logs Permissions and Accessing Sensitive Data

> **Chapter:** Workload Identities  
> **Lesson:** Exec, Attach, Logs Permissions and Accessing Sensitive Data  
> **Scope:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers across build, vulnerability/SBOM scanning, registries, secrets management, Pod/Kubernetes policies, Linux privilege reduction, runtime monitoring, and incident response. This lesson focuses on **permissions to interact with a running container**, the difference between operator identity and workload identity, and why seemingly "debug-only" permissions can become paths to sensitive data.

## 1. Opening Scenario: Denied `get secrets` Yet Still Able to Read Secrets?

Service `payments-api` runs inside a Pod with a credential from a Kubernetes Secret mounted at `/var/run/credentials/token`. A support engineer lacks `get secrets` permission, yet holds permission to run `kubectl exec` into the Pod for troubleshooting. If commands executed inside the container are allowed to read that credential, the engineer can read or copy the data **via the Pod's filesystem** without ever calling the Kubernetes Secret API.

Another case: a user lacks `exec` yet holds `kubectl logs`. The application accidentally logs `Authorization: Bearer ...` headers. Log-reading permission then becomes a token-exposure path even though RBAC denies reading Secret objects.

Similarly, `attach` connects to the stdin/stdout/stderr streams of an already-running process. It does not spawn a new command like `exec`, yet with an interactive process it can inject input or observe sensitive output. For a container running a shell or debug REPL, attach permission can be very powerful.

**Core principle:** RBAC forbidding `get secrets` blocks only **one path** for reading Secrets through the API. It does not ensure users holding `exec`, `attach`, `logs`, `port-forward`, `ephemeralcontainers`, or kubelet/node/runtime access cannot reach sensitive data residing inside the workload.

### Learning Objectives

After this lesson, the learner can:

1. Distinguish `kubectl exec`, `kubectl attach`, `kubectl logs`, and their corresponding Kubernetes subresources.
2. Understand **resource/subresource + verb** pairs in RBAC, such as `pods/exec` + `create` and `pods/log` + `get`.
3. Distinguish API caller identity, Pod ServiceAccount, node/kubelet identity, and application identity toward external services.
4. Explain Secret leakage paths through file mounts, env vars, stdout/stderr, debug sessions, port-forward, sidecars, and nodes.
5. Design minimal Roles/RoleBindings for log readers and interactive-session operators following least privilege.
6. Practice checking allowed/denied permissions using `kubectl auth can-i` and, when authorized to impersonate, verify directly via `kubectl`.
7. Compare Docker daemon APIs against Kubernetes RBAC and inspect Docker logs/exec without printing credentials.
8. Build runbooks for auditing, emergency support sessions, log lifecycles, permission monitoring, and secret-exposure incidents.

**Prerequisites:** Familiarity with Kubernetes Pods, namespaces, ServiceAccounts, and `kubectl`; Linux Docker if performing the Docker lab. All exercises use **lab clusters/daemons** and **dummy Secrets**, never real credentials.

## 2. Five Frequently Confused Identities

| Identity | Owned by whom? | Where are actions controlled? | Risk if misprovisioned |
| --- | --- | --- | --- |
| **User/operator/CI identity** | OIDC user, client certificate, or CI principal | Kubernetes API authentication + authorization | Broad `exec`/`logs`; acting on workloads outside scope |
| **Pod ServiceAccount** | Pod with assigned SA, token mounted if configured | API server RBAC/authorizers when workload calls Kubernetes API | Compromised workload via RCE uses token to read/modify resources |
| **Kubelet/node identity** | Kubelet on a node | Node authorizer, NodeRestriction, and Kubelet API config | Compromised node exposes wide data across Pods on that node |
| **Application/workload identity** | App/proxy using OIDC/STS/mTLS/SPIFFE | External provider, mesh, or app-level authorization | Credentials for databases/cloud APIs leaked from Pod |
| **Docker daemon / host principal** | User or process permitted access to Docker/CRI socket | Host/socket permissions, daemon policy if present | Can control containers/nodes bypassing Kubernetes RBAC |

**Example:** An engineer uses an OIDC account to run `kubectl exec`; the command inside the container executes with the UID/GID and filesystem permissions of the invoked container process, **not carrying the engineer's Kubernetes identity into the application**. If a ServiceAccount token exists inside the Pod, that process can access the token depending on file permissions. Thus **both permission layers** must be evaluated.

Likewise, an SA assigned to a Pod without `get secrets` can still read a Secret volume referenced by the PodSpec if file permissions allow. API-level authorization and in-container file access are two separate mechanisms.

## 3. Technical Flow: Why Do Debug Permissions Reach Inside Workloads?

```mermaid
flowchart LR
  U["Operator / CI identity"] -->|"kubectl HTTPS"| A["kube-apiserver"]
  A --> R["AuthN + RBAC / authorizer"]
  R -->|"exec, attach, logs"| K["kubelet / node path"]
  K --> C["CRI / container runtime"]
  C --> P["Process inside container"]
  P --> S["Mounted Secrets / env / memory / stdout"]
  K --> L["Container logs on node"]
  L -->|"pods/log"| A
  I["Pod ServiceAccount token"] -. "Workload API access" .-> P
```

This is a responsibility diagram, not an exact map of every HTTP proxy hop or streaming protocol across versions. Exec/attach/logs traffic traverses the Kubernetes API and the corresponding node/kubelet/runtime path; transport details like WebSocket, SPDY fallback, or CRI vary by version.

### 3.1. Four Distinct Control Boundaries

1. **API server:** Which user identity may call which subresource and verb? Are RBAC/admission/auditing enforced?
2. **Kubelet/runtime:** Which container receives the streaming/exec/logs session; are node endpoints, runtime sockets, and certificates protected?
3. **Container filesystem/process:** Which files, env vars, sockets, and network destinations can the spawned container process read or reach?
4. **Applications and external systems:** What scope and TTL do extracted credentials carry, can they be replayed from external networks, and are they monitored/revocable?

An RBAC policy at layer 1 **does not replace** file permissions, network isolation, or credential design at the remaining three layers.

## 4. `kubectl exec`: Spawning a Process Inside a Running Container

Typical syntax:

```bash
kubectl -n shop exec pod/orders-api-abc123 -c app -- id

kubectl -n shop exec -it pod/orders-api-abc123 -c app -- /bin/sh
```

`--` separates `kubectl` flags from the command run inside the container. `-i` passes stdin, `-t` allocates a pseudo-TTY. Not every image includes `/bin/sh`, `bash`, or `tar`; distroless images may intentionally omit them.

**Key distinctions:**

- `exec` instructs the runtime to spawn a **new process inside an existing container**; it does not create a new Pod.
- Filesystem permissions, Linux capabilities, user/group, and runtime restrictions governing that new process depend on container/runtime configuration; **`exec` does not grant root merely because the API caller is `cluster-admin`**.
- However, a non-root process can still read Secret files readable by the non-root app, make outbound requests allowed by NetworkPolicy, read sensitive configs, or mutate state within its privileges.
- Never assume `readOnlyRootFilesystem: true` or `allowPrivilegeEscalation: false` blocks `exec`. Those restrict process behavior, not whether an operator is authorized by Kubernetes to open a session.
- Even when an image lacks a shell, lacking a shell **is not a sufficient security boundary**: other binaries, debug hooks, or node/runtime access paths may exist.

### 4.1. Related RBAC Permissions

In many scenarios, an `exec` connection request is authorized via the `pods/exec` subresource and HTTP requests mapped to RBAC verb `create`:

```bash
kubectl auth can-i create pods/exec -n shop
```

**Version/protocol note:** Some clients and streaming transports may use HTTP GET/WebSocket rather than POST, triggering checks for `get` on `pods/exec`. Never claim a single verb always suffices across every cluster/client. Inspect actual requests in audit logs or check `kubectl auth can-i get pods/exec` during diagnosis; **never grant both `get/create` broadly just to "get it working."**

Some `kubectl exec` flows also require `get pods` to fetch metadata and resolve containers. Grant exact permissions matching the use case and test with your **actual client/version**.

### 4.2. When Is `exec` Permission Dangerous?

- The process can read private keys, database credentials, projected ServiceAccount tokens, or mounted files.
- The process can make requests to metadata/API endpoints or internal services permitted by NetworkPolicy.
- The process can read/alter data on PVCs/volumes if filesystem permissions and mount flags allow.
- The process can interact with the app via local Unix sockets, administrative ports, or runtime directories.
- On workloads granted `privileged`, sensitive `hostPath`, or runtime sockets, impact can escape the Pod.

**Risk reduction:** never grant `exec` as default support access; prefer redacted metrics/logs and read-only app diagnostic endpoints first, reserving interactive sessions for audited, time-bounded break-glass workflows.

## 5. `kubectl attach`: Connecting to an Existing Process's I/O Streams

Example:

```bash
kubectl -n shop attach pod/worker-abc123 \
  -c worker --stdin=false --tty=false
```

Unlike `exec`, `attach` does not choose and launch a new command; it attaches to the stdin/stdout/stderr of the **existing main process** in the container as supported by the runtime. If the process reads commands from stdin or runs an interactive REPL, attach can alter state. If the process writes sensitive data to stdout/stderr, attach observes those streams.

### 5.1. Do Not Underestimate Attach Permission

| Characteristic | `exec` | `attach` |
| --- | --- | --- |
| Spawns a new process? | Yes | No |
| Specifies command to run? | Yes | No, attaches to existing process |
| Can read stdout/stderr streams? | Output of the new command | Streams of the existing process |
| Can send stdin? | Yes if stdin opened | Yes if permitted/supported by attach stream |
| Can lead to Secret leaks? | Yes via filesystem/env/sockets/command output | Yes via stdout/stderr or process interaction |
| Common RBAC | `pods/exec` + `create` | `pods/attach` + `create` |

Like `exec`, transport mechanics can vary by version/protocol and require `get` on the subresource in certain cases; verify against reality instead of assuming. When manually testing, attach can hold an open stream; use **Ctrl+C** carefully to detach. Avoid sending termination signals to the app via `--sig-proxy`/TTY signal forwarding.

### 5.2. Attach Is Not `kubectl logs`

`logs` retrieves log records captured by the container runtime/kubelet—typically previously emitted output and/or followed lines. `attach` joins the process's live I/O streams; a user granted `attach` does not need `pods/log`, and vice versa. Never lump both permissions together as "just viewing output."

## 6. `kubectl logs`: Permission to Read Sensitive Data in Stdout/Stderr

Example:

```bash
kubectl -n shop logs pod/orders-api-abc123 \
  -c app --tail=50 --since=10m

kubectl -n shop logs pod/orders-api-abc123 \
  -c app --previous --tail=50

kubectl -n shop logs pod/orders-api-abc123 \
  -c app --follow
```

`--previous` retrieves logs from a prior container instance **if still retained by kubelet/runtime**; logs are not guaranteed to survive every Pod replacement, node replacement, or log rotation. `--follow` streams new log entries continuously and is no less sensitive than reading historical logs.

### 6.1. RBAC for Logs

For the `pods/log` subresource, the commonly required permission is:

```bash
kubectl auth can-i get pods/log -n shop
```

This permission is **independent** of `get pods`, `get secrets`, and `create pods/exec`. A role allowing log viewing need not permit exec/attach. Some clients also require `get pods` to identify Pods/containers, yet you need not grant `list pods` or `get secrets` across the entire namespace when only viewing logs of approved Pods.

### 6.2. Why Can Logs Contain Secrets?

Applications or agents may accidentally print:

- HTTP `Authorization` headers, cookie/session IDs, API keys, OAuth bearer tokens.
- Personally identifiable information (PII), OTP codes, or sensitive request/response payloads.
- Connection strings and passwords inside stack traces, crash reports, and exception contexts.
- Environment/config values printed when starting in debug mode.
- Private-key snippets or sensitive certificate details inside TLS error messages.
- Query parameters containing tokens or internal bucket/credential paths.

Even someone holding only `get pods/log` can view these values once logged. **Prevention must start where logs are generated**, not merely by forbidding `exec`.

### 6.3. Different Log Sources Require Different Permission Checks

| Source | Access path | Needs protection |
| --- | --- | --- |
| Pod logs via API | `kubectl logs`, `pods/log` | RBAC, API audit, retention limits |
| Log files on node | Kubelet/CRI-managed logs, host filesystem | Node permissions, kubelet API, host audit |
| Log collector/agent | DaemonSet/sidecar reading logs | Host volume permissions and collector credentials |
| Log aggregator/SIEM | Separate dashboard/API, e.g., Elastic/Cloud logging | RBAC/SSO **of the logging system**, not just Kubernetes RBAC |
| Application audit trail | Database/object storage/telemetry backend | Identity, retention, encryption, and integrity |

Someone lacking `get pods/log` in the Kubernetes API can still read logs in the **external log platform** if their account on that platform is authorized. Both systems must be governed together.

## 7. Comparing Sensitive Kubernetes Subresources

| API resource / subresource | Purpose | Common RBAC verb | Risk path |
| --- | --- | --- | --- |
| `pods` | Read or create PodSpec | `get/list/watch/create/update/patch` | PodSpec, workload creation, Secret references |
| `pods/log` | Read container stdout/stderr | `get` | Data leak if app/agent logs secrets |
| `pods/exec` | Run commands in container | `create`; some paths `get` | Read files, SA token, internal calls, state changes |
| `pods/attach` | Attach to main process stdin/stdout/stderr | `create`; some paths `get` | Observe output, interact with process |
| `pods/portforward` | Forward local connection to Pod port | `create`; `get` variants exist | Reach internal admin/metrics/debug ports |
| `pods/ephemeralcontainers` | Add ephemeral debug container | `update/patch` per client/operation | Inject debug tools into Pod, expanding surface |
| `pods/eviction` | Request eviction via API | `create` | Availability impact |
| `secrets` | Read/edit Kubernetes Secret object | `get/list/watch/create/update/patch` | Expose/alter credentials |
| `serviceaccounts/token` | Request SA token via TokenRequest API | `create` with authorized scope | Mint impersonation/workload API credentials |
| `rolebindings`, `clusterrolebindings` | Bind roles to principals | `create/update/patch` and anti-escalation rules | Expand API permissions |

Verbs in this table reflect **common usage**, not a guarantee every client uses the identical HTTP verb across all Kubernetes versions. For streaming commands, actual API audit records and `kubectl auth can-i` in the target environment are the final authority.

### 7.1. `kubectl cp` Still Requires Exec

`kubectl cp` typically invokes `exec` and `tar` inside the container to copy files. Example (never run against Secrets):

```bash
kubectl -n shop cp \
  pod/orders-api-abc123:/var/log/app/health.txt \
  ./health.txt -c app
```

If RBAC forbids `exec`, this copy command usually fails as well. Never grant `exec` just so users can copy logs when data can be retrieved safely via `kubectl logs`, app endpoints, artifact stores, or a redacted observability platform.

### 7.2. `kubectl debug` and Ephemeral Containers

Adding a debug container to a running Pod uses separate authorization and Pod security controls, typically requiring `update/patch pods/ephemeralcontainers`. Never assume denying `pods/exec` blocks all debugging modes.

Debug containers can gain visibility into namespaces/processes depending on mode and PodSpec; they **do not automatically inherit every Secret mount** of the target container. Nonetheless, if able to access shared processes or resources, they offer a strong path to observe and affect the workload. Enforce policies on ephemeral containers and avoid privileged or host-level debugging outside runbooks.

### 7.3. `kubectl port-forward` Does Not Read Files Yet Can Reach Sensitive Data

Port forwarding can let a user call HTTP/gRPC endpoints meant strictly for in-cluster access, such as `127.0.0.1:9090` or admin/debug APIs lacking strong authentication. `pods/portforward` permissions must be reviewed like privileged network access. NetworkPolicy or Service exposure does not necessarily block API-server-mediated forwarding as expected.

**Never treat "the service binds only to localhost inside the Pod" as sufficient protection** if users holding `port-forward` or `exec` can reach it.

## 8. RBAC: Separating Log Viewing from Session Control

A Role for log viewers may require only `get pods` and `get pods/log` for approved Pods. A separate Role for on-call session operators may need `create pods/exec` or `create pods/attach` in a specific namespace, granted strictly under audited workflows.

### 8.1. Log-Reader Role Restricted by Pod Name

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: demo-log-reader
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
```

`resourceNames` constrains `get` to a specific Pod name, though Deployment Pod names change on rollouts. Using `resourceNames` therefore requires matching automation to update bindings/approvals, or delivering logs via a centralized platform scoped by app/team. A Role with `get pods/log` **never** grants `pods/exec`.

### 8.2. Session-Operator Role in the Lab Namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: demo-session-operator
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
```

**Do not claim this role limits exec/attach strictly to Pod `stream-demo`.** The rules for `create pods/exec` and `create pods/attach` above omit `resourceNames`, so they apply namespace-wide. When strict single-Pod or narrow-workload scoping is required, use additional authorization/policy mechanisms or a session broker; never rely on `get pods` for one name acting as a deny wall for subresources.

For `create`, do not rely on `resourceNames` as a guaranteed name-restriction mechanism across all create requests. For subresources carrying target names in the URL, behavior varies by API/authorizer and client; verify empirically and use policy/brokers when strict scoping is mandatory.

### 8.3. Break-Glass Identities Are Not Application ServiceAccounts

Operators should use personal/SSO accounts with MFA, temporary privileges, and documented reasons. Never issue shared `cluster-admin` kubeconfigs for "quick debugging"; never hand an application's SA token to an engineer. Enforce namespace-limited, time-bound access and auditing.

## 9. Secrets, Env Vars, Mounts, and Rules Against Printing Data in Diagnostics

### 9.1. Sensitive Data Sources Inside a Pod

| Source | Readable via `exec`? | Risk |
| --- | --- | --- |
| Secret volume file | Yes, if UID/GID/mount permissions allow | Copying tokens/private keys |
| Env vars from Secret | Possible via process environment/debug commands within rights | Exposing passwords, connection strings |
| Projected ServiceAccount token | Yes if mounted and process has read access | Calling Kubernetes API with SA rights |
| CSI/Vault agent file | Yes if mounted and file permissions allow | External provider credentials |
| In-memory secrets | Possible under various privilege/debug conditions | Keys/tokens in memory, crash dumps |
| App local admin socket | Connectable if socket permissions allow | Controlling workload, extracting data |
| PVC/stateful storage | Yes if mounted and filesystem allows | Reading/modifying business data |
| Log files/stdout/stderr | Via `exec` if files/streams accessible; via `logs`/`attach` per separate rights | PII, API keys, or request payloads |

**Commands to avoid during production incident support:** `env`, `printenv`, `cat /var/run/secrets/...`, `set -x`, `ps eww`, or debug commands dumping full memory/config when tokens could print. Even inside protected terminals, strings can persist in session recordings, shell history, audit request URIs, or incident tickets.

### 9.2. Verifying Access Without Printing Values

Example inside a **lab Pod with a dummy Secret**:

```sh
test -r /run/training/demo-key &&
  echo "FILE_READABLE_NO_VALUE_PRINTED"

test -s /run/training/demo-key &&
  echo "NONEMPTY_FILE_NO_VALUE_PRINTED"
```

The output confirms **the process can read the Secret** without disclosing contents. In production, inspect permissions only on approved paths; even revealing paths or Secret names can be sensitive metadata needing audit controls.

### 9.3. Separating API Rights from File Read Access

A ServiceAccount lacking `get secrets` can still be attached to a Pod permitted to mount a Secret. Kubelet fetches the data using PodSpec and node authorization; Pod processes read files per OS permissions. Anyone holding `exec` can exploit that path. Thus `get secrets: no` **does not** prove `exec` is safe, and Pod Security Restricted **is not** a per-Secret-name mount ACL.

## 10. Why Do Docker `exec`/`logs` Differ from Kubernetes `exec`/`logs`?

Docker Engine does not evaluate Kubernetes Roles/RoleBindings for each `docker exec` or `docker logs`. Anyone granted access to the Docker daemon socket/API typically holds broad control over containers on that daemon unless governed by a separate authorization plugin/proxy/sandbox.

| Docker | Kubernetes equivalent | Security difference |
| --- | --- | --- |
| `docker exec CONTAINER CMD` | `kubectl exec POD -- CMD` | Docker auth is mainly daemon-level; Kubernetes enforces API RBAC subresources |
| `docker attach CONTAINER` | `kubectl attach POD` | Both attach streams; auth boundaries differ |
| `docker logs CONTAINER` | `kubectl logs POD` | Docker daemon access vs. Kubernetes `pods/log` `get` |
| Docker socket | Kubelet/CRI/node endpoint | Mounting socket can grant node control, bypassing Pod RBAC |
| `docker cp` | `kubectl cp` | Kubernetes copy usually requires `exec`/`tar` |
| Docker `--user`, `--cap-drop` | Kubernetes `securityContext` | Process rights differ from daemon/API control rights |

**Especially note:** mounting `/var/run/docker.sock:ro` does not make the Docker API read-only. A Unix socket still accepts write requests when a process can connect. Never mount Docker/CRI sockets into untrusted Pods or CI jobs just to read logs or build images.

## 11. Lab A — Docker: Observing `logs`, `exec`, and `attach` Without Printing Credentials

**Objective:** Demonstrate that Docker `logs` views stdout, `exec` spawns a new command inside the container, and `attach` connects to the existing process. All lab sample data is fake and contains no real tokens.

**Prerequisites:** Docker running Linux containers on a **test** machine/VM, administrator-approved access to the Docker daemon, and image `alpine:3.21`. Never use a daemon serving production or holding containers outside lab ownership.

### Step 1 — Start a Non-Root, Read-Only-Rootfs Container

```bash
docker run -d --rm \
  --name session-access-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -c '
    umask 077
    printf "FAKE-LAB-MARKER\n" > /tmp/training-marker
    while true; do
      printf "INFO training service healthy\n"
      sleep 15
    done
  '
```

Use this container name **only if it does not already exist**; on conflict, choose a unique lab name—never delete someone else's container. `FAKE-LAB-MARKER` simply simulates a readable file; it is not a token.

### Step 2 — Read Logs

```bash
docker logs --tail 3 session-access-lab
```

**Expected:** Lines reading `INFO training service healthy`. Contents of `training-marker` do not appear because the app never logged that file. Docker logs do not automatically dump arbitrary container files.

### Step 3 — Exec: Check Process Identity and File Readability

```bash
docker exec session-access-lab sh -ec '
  id
  test -r /tmp/training-marker
  test -s /tmp/training-marker
  grep "^NoNewPrivs:" /proc/1/status
  echo "PASS: marker readable, value not printed"
'
```

**Expected:** UID 10001; dummy file is readable; `NoNewPrivs: 1` where supported by runtime/kernel; file content not printed. Docker daemon access—not Kubernetes RBAC—enabled spawning this exec session.

### Step 4 — Attach: Connect to Current Stdout Stream (Optional)

```bash
docker attach --no-stdin --sig-proxy=false \
  session-access-lab
```

Ongoing health log lines appear; exit the viewer using the lab terminal's interrupt sequence. `--sig-proxy=false` reduces forwarding terminal signals to the container; still verify CLI/TTY behavior. **Never type commands** into stdin of a real app, and never attach to production services.

### Step 5 — Verify Root Filesystem Is Not Writable

```bash
docker exec session-access-lab sh -ec '
  if (echo "bad" > /etc/should-fail 2>/dev/null); then
    echo "FAIL: rootfs unexpectedly writable"; exit 1
  fi
  echo "PASS: rootfs read-only"
'
```

**Expected:** Creating a file in `/etc` fails, while tmpfs `/tmp` remains writable. Read-only rootfs limits modifying image filesystems, **without blocking `exec` or reading mounted files**.

### Step 6 — Clean Up the Lab Container

```bash
docker stop session-access-lab
```

Because it was created with `--rm`, the container removes itself upon stopping. Never run `docker system prune` or delete containers outside the lab.

## 12. Lab B — Kubernetes: Log-Reader Role, Session-Operator Role, and Pod with Dummy Secret

**Objective:** Build a test namespace with a hardened Pod, a dummy Secret, and two ServiceAccounts to **test RBAC**: `log-reader` can read logs only for the named Pod; `session-operator` can open exec/attach sessions in the namespace. Verify permitted and denied operations where impersonation is authorized.

**Prerequisites:** Test Linux cluster, `kubectl`, and permission to create namespaces/Secrets/Pods/Roles/RoleBindings in the lab environment. Using `--as=system:serviceaccount:...` requires **ServiceAccount impersonation permission**; otherwise skip impersonation tests and record `NOT_RUN`. Never request `cluster-admin` just to complete an exercise.

### Step 1 — Create Namespace and Enforce Pod Security Restricted

```bash
kubectl create namespace identity-access-lab

kubectl label namespace identity-access-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace identity-access-lab --show-labels
```

If the namespace already exists and belongs to someone else, **do not modify its labels**. Use a dedicated namespace. Pod Security Restricted lowers runtime risk; it **does not** stop users holding RBAC rights from running exec, attach, or logs.

### Step 2 — Declare Dummy Secret and ServiceAccounts

Save as `identity-access-objects.yaml` on the lab machine:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: training-secret
  namespace: identity-access-lab
type: Opaque
stringData:
  demo-key: "FAKE-TRAINING-CREDENTIAL-NOT-VALID"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-no-api
  namespace: identity-access-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: log-reader
  namespace: identity-access-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: session-operator
  namespace: identity-access-lab
automountServiceAccountToken: false
```

**Note:** `log-reader` and `session-operator` are RBAC test principals, not credentials to hand to human users. The app Pod uses `app-no-api` and receives no ServiceAccount token.

Never place a real Secret in manifest files; `stringData` or `kubectl apply` configs can end up in histories, annotations, or logs depending on setup.

### Step 3 — Create Sample Pod Emitting Secret-Free Logs

Save as `identity-access-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: stream-demo
  namespace: identity-access-lab
  labels:
    app: stream-demo
spec:
  serviceAccountName: app-no-api
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            printf 'INFO demo process healthy\n'
            sleep 15
          done
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: training
          mountPath: /run/training
          readOnly: true
  volumes:
    - name: training
      secret:
        secretName: training-secret
        defaultMode: 0440
```

**Meaning:** The app's SA receives no auto-mounted token; a file holding a **dummy value** is mounted via a Secret volume; the container runs as UID 10001 with file group access via `fsGroup: 10001`. If file permissions behave differently on your cluster/driver, investigate kubelet/volume permissions before changing modes.

This lets us verify that opening an exec session suffices to **confirm the file is readable**, without printing its contents.

### Step 4 — Create Separate Roles and RoleBindings

Save as `identity-access-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: log-reader
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: log-reader-binding
  namespace: identity-access-lab
subjects:
  - kind: ServiceAccount
    name: log-reader
    namespace: identity-access-lab
roleRef:
  kind: Role
  name: log-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: session-operator
  namespace: identity-access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["stream-demo"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: session-operator-binding
  namespace: identity-access-lab
subjects:
  - kind: ServiceAccount
    name: session-operator
    namespace: identity-access-lab
roleRef:
  kind: Role
  name: session-operator
  apiGroup: rbac.authorization.k8s.io
```

**Scope to understand:** Role `log-reader` uses `resourceNames` to restrict GET log to `stream-demo`. Role `session-operator` grants `create pods/exec/attach` **namespace-wide** (not restricted to one Pod by the rule above). The lab has one Pod; production should use a session broker and approvals when restricting down to a specific Pod/owner.

### Step 5 — Apply and Wait for Pod Ready

```bash
kubectl apply -f identity-access-objects.yaml
kubectl apply -f identity-access-rbac.yaml
kubectl apply --dry-run=server -f identity-access-pod.yaml
kubectl apply -f identity-access-pod.yaml

kubectl -n identity-access-lab wait \
  --for=condition=Ready pod/stream-demo --timeout=120s

kubectl -n identity-access-lab get pod stream-demo -o wide
```

**Expected:** Pod is accepted by the Restricted namespace without `privileged` or `hostPath`, emitting dummy health logs. If not Ready, distinguish image pull, Secret mount, volume permissions, PSA, and network/CRI errors.

### Step 6 — Verify the RBAC Matrix by Identity

Run only if the current account is authorized to impersonate the lab SAs:

```bash
# Log-reader SA
kubectl auth can-i get pods/log \
  --resource-name=stream-demo \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

kubectl auth can-i create pods/exec \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

kubectl auth can-i create pods/attach \
  --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab

# Session-operator SA
kubectl auth can-i create pods/exec \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i create pods/attach \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i get pods/log \
  --resource-name=stream-demo \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab
```

**Expected in a lab cluster with no extra bindings:**

| Operation | `log-reader` | `session-operator` |
| --- | --- | --- |
| `get pods/log stream-demo` | **yes** | **no** |
| `create pods/exec` | **no** | **yes** |
| `create pods/attach` | **no** | **yes** |
| `get secrets` | **no** | **no** |

Receiving `Forbidden: cannot impersonate` indicates missing permissions for the **tester**, **not** an SA denial. If results surprise you, inspect default ClusterRoleBindings and relevant authorizers; never assume the Roles written here represent **every** permission held by a principal on your cluster.

### Step 7 — Live Positive and Negative Tests

With approved impersonation rights, read **secret-free logs**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab logs pod/stream-demo -c app --tail=3
```

**Expected:** Lines `INFO demo process healthy`.

Attempt `exec` as `log-reader`:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:log-reader \
  -n identity-access-lab exec pod/stream-demo -c app -- id
```

**Expected:** Authorization denied; no new process created.

Attempt `exec` as `session-operator` **without printing the Secret**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab exec pod/stream-demo -c app -- \
  sh -ec '
    id
    test -r /run/training/demo-key
    test -s /run/training/demo-key
    echo "PASS: demo secret file readable; content not printed"
  '
```

**Expected if authz/transport compatible:** Command runs and confirms the dummy file is readable by the process. A user permitted to exec accessed filesystem secrets readable by the app even though the session SA lacks `get secrets` API rights.

**Note on GET/WebSocket cases:** If `can-i create pods/exec` returns `yes` yet `kubectl exec` still hits Forbidden on `get pods/exec`, inspect version, audit logs, and `kubectl auth can-i get pods/exec`. That reflects transport/authorization differences handled via reviewed policy; **never grant `cluster-admin` or all verbs to debug**.

### Step 8 — Attach Observes Process Stdout

This lesson does not require running a live attach; verifying `kubectl auth can-i create pods/attach` suffices. If an operator is authorized and wishes to demonstrate on the **single lab Pod**:

```bash
kubectl --as=system:serviceaccount:identity-access-lab:session-operator \
  -n identity-access-lab attach pod/stream-demo -c app \
  --stdin=false --tty=false
```

The connection streams until interrupted by the terminal; observe `INFO demo process healthy` lines. Never run against interactive/production apps; avoid accidentally forwarding signals to PID 1. **Never grant attach to `log-reader`** just to view stdout when `pods/log` already serves that purpose.

### Step 9 — Final Spec Check and Lab Limits

```bash
kubectl -n identity-access-lab get pod stream-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}'
```

Expected: `app-no-api`, `false`, `false`, and `ALL`.

**What the lab proved:** log/exec/attach are separate API permissions, processes can read mounted files, and Pod `securityContext` remains essential. **What the lab did not prove:** etcd encryption, log aggregator authorization, that operators cannot copy real credentials, or that nodes cannot be compromised.

### Step 10 — Clean Up Exact Lab Objects

```bash
kubectl -n identity-access-lab delete pod stream-demo \
  --ignore-not-found
kubectl -n identity-access-lab delete rolebinding \
  log-reader-binding session-operator-binding --ignore-not-found
kubectl -n identity-access-lab delete role \
  log-reader session-operator --ignore-not-found
kubectl -n identity-access-lab delete serviceaccount \
  app-no-api log-reader session-operator --ignore-not-found
kubectl -n identity-access-lab delete secret training-secret \
  --ignore-not-found

# Only delete the namespace if you created it, confirmed no one else's
# resources exist inside, and have permission:
# kubectl delete namespace identity-access-lab
```

Never run `delete secrets --all` or delete shared namespaces. The dummy value in the Secret requires no revocation; for real credentials, deleting a Kubernetes Secret **does not** invalidate tokens outside the cluster.

## 13. Lab C — Observing Log Paths and Auditing Without Storing Sensitive Content

**Objective:** Build an evidence matrix for log/session access permissions and design appropriately leveled audit logs. Only inspect configs or act on the lab Pod; never read real data.

### 13.1. Commands Demonstrating Log Access

After Lab B, before cleaning up the Pod:

```bash
kubectl -n identity-access-lab logs stream-demo \
  -c app --tail=5 --since=2m

kubectl -n identity-access-lab get pod stream-demo \
  -o jsonpath='{.status.phase}{"\n"}'
```

Expected: logs show only health events and Pod phase is `Running`. Pod name and status do not guarantee logs cannot leak Secrets on other runs; **log generation** controls in the application remain mandatory.

### 13.2. Illustrative Audit Policy (Operator-Only)

The example below is a **`kube-apiserver` audit policy**, not a manifest for `kubectl apply`:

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
          - pods/log
          - pods/portforward
          - pods/ephemeralcontainers
          - secrets
  - level: Metadata
```

Purpose: capture caller, verb, object/path, response status, and timestamps per configured audit stages without **intentionally logging request/response bodies**. This is not a complete production policy: review audit stages, target groups/resources, backends, retention, latency, API load, and exceptions.

**Metadata warning:** `Metadata` audits can still capture `requestURI`/query parameters; commands passed to `exec` can appear in the URI depending on protocol/client. Never pass secrets as arguments to `kubectl exec -- ...` or URLs even when the audit level is `Metadata`. Stopping leaks at the source matters more than tweaking audit levels.

### 13.3. Required Evidence Without Secret Values

| Evidence | Safe collection method | Decision |
| --- | --- | --- |
| Who can view logs | RoleBindings, `can-i get pods/log` | Check if granted broader than job duties |
| Who can exec/attach | RoleBindings, `can-i create/get pods/exec/attach` | Session rights restricted to approved on-call staff |
| Most recent exec/attach | API audit metadata, ticket ID | Verify purpose, principal, timestamp, and workload |
| Pod has Secret mounts | Read **reference names** in PodSpec; never read values | Confirm container truly needs the mount |
| Application log redaction | Test with dummy strings and verify absence | Ensure passwords/tokens/PII are not logged |
| Secret rotation/TTL | Provider metadata, key version, expiry; never print keys | Shrink usable window of exposed credentials |
| Kubelet/host runtime socket | Review node policy/operator evidence | Confirm no RBAC bypass path via node |
| Centralized logs | Aggregator SSO/IAM, retention, audits | Ensure no indefinite cross-namespace read access |

Never run `kubectl get secrets -A -o yaml`, `env`, memory dumps, or snapshots of real Secret files to "prove permissions." **Negative tests and metadata** suffice to verify controls without creating extra copies of sensitive data.

## 14. Least-Privilege Process for Interactive Permissions

Different roles should receive distinct permission tiers:

| Role / function | Recommended permissions | Avoid granting by default |
| --- | --- | --- |
| Developer debugging app errors | Redacted log reads, per-service metrics/traces | Namespace-wide exec/attach, `get Secrets` |
| On-call shift operator | Temporary exec/attach on approved workloads via session broker | Long-lived `cluster-admin` |
| Incident responder | Approved emergency permissions, audited, preserving evidence | Shared admin kubeconfigs, uncontrolled shell history |
| Log platform operator | Pipeline metadata/config and scoped collection management | Blanket read access to all production log payloads if unneeded |
| Application ServiceAccount | Only API rights needed for app function | Namespace-wide get/list/watch Secrets or `create Pod` |
| Node/cluster admin | Node/kubelet/runtime access per responsibility | Granting host privileges to Pods, CI, or engineers unnecessarily |

### 14.1. Controlled Break-Glass Model

1. User authenticates via SSO/MFA, providing justification and a ticket.
2. Policy checks namespace/workload, individual role, environment, and requested duration.
3. Temporary permission is granted for a specific action (`log`, `exec`, `attach`, or `portforward`) and expires automatically.
4. Audit metadata is recorded, session observed per policy, and commands risking Secret disclosure addressed.
5. Permissions revoke post-incident; check for leftover RoleBindings, kubeconfigs, or tokens.
6. Post-session review: which commands ran, were credentials accessed, did any data leave controlled boundaries?

Never treat "shell session recording is enabled" as absolute data protection: session recordings capture output if a user accidentally prints a Secret, so recordings themselves must be encrypted, access-controlled, and retention-bounded.

## 15. Stopping Secret Leaks at the Source: Application Logging Hygiene

This remains essential even when API RBAC is strict.

- Never log HTTP `Authorization`, `Cookie`, `Set-Cookie`, private keys, access/refresh tokens, passwords, or secret environment variables.
- Use field allowlists for structured logs; never dump full request bodies or headers by default.
- If logging an identifier is necessary, consider hashing, tokenization, or pseudonymization per risk and data policy.
- Exception stack traces must not expose DB connection strings, tokens, or sensitive payloads.
- Control runtime log levels; never leave `DEBUG` enabled indefinitely in production.
- Deploy secret scanning/redaction at the collector as a **second layer**, without skipping app fixes to stop leaks at the source.
- Scope log aggregator permissions by service/namespace/tenant, retention, export/download, and bulk search access.
- Run regression tests with **recognizable dummy tokens** ensuring they never appear in logs, traces, metrics, or audits.
- Maintain procedures to purge/mask leaked data inside log backends, backups, and exports—not merely deploying a fixed app version.

### 15.1. Why Is Grep or Masking Insufficient?

A credential can appear in many encodings: raw, URL-encoded, base64, partial prefix, query params, or exceptions. Regexes miss variants; masking after shipping to collectors may arrive too late. The primary defense is **never emitting logs containing sensitive data**.

## 16. Sensitive Access via Attach/Port-Forward and Shell-Less Processes

A distroless container may lack `sh`, yet still hold:

- A running API holding credentials in memory.
- Application control Unix sockets or metrics endpoints.
- Network reachability to databases or cloud APIs.
- Mounted Secret files or SA tokens.
- Debugging hooks or capability to attach ephemeral containers per policy.

Blocking `kubectl exec -- sh` removes convenience without **blocking all exfiltration vectors**. Protection requires combining subresource RBAC, minimal Secret provisioning, egress restrictions, short-TTL workload identities, Linux hardening, node protection, and monitoring.

### 16.1. Why Is a Read-Only Filesystem Insufficient?

`readOnlyRootFilesystem` blocks writes to the rootfs; mounted Secrets, PVCs, projected tokens, and network sockets remain readable within process permissions. It neither stops `kubectl logs` from reading logged data nor stops `attach` from observing process stdout.

### 16.2. Why Is Not Mounting a ServiceAccount Token Insufficient?

`automountServiceAccountToken: false` reduces exposure of unneeded Kubernetes API bearer tokens. Yet an app may still hold database credentials, client TLS keys, cloud workload identity credentials, or internal API access. `exec`/`attach`/`logs` still require governance even without an SA token.

## 17. Kubelet, Node, and Runtime Boundaries: Paths Outside Kubernetes RBAC

RBAC protects requests passing **through the API server**. Anyone with root on a node, access to a weakly configured direct kubelet API, or access to the container runtime socket can interact with containers bypassing application-level RBAC expectations.

Checklist to verify:

1. Kubelet HTTPS API enforces network restrictions, authN/authZ, certificates, and auditing.
2. Kubelet node identity, Node authorizer, and NodeRestriction are enabled per cluster design.
3. Never mount Docker, containerd, or CRI-O sockets into untrusted workloads.
4. Node OS/kernel/CRI/kubelet are patched and governed; host filesystems/credentials protected.
5. Runtime log files and host volume mounts are not overly readable by unauthorized collector/debug DaemonSets.
6. Node pools are isolated by risk tier when hosting tenants of differing trust levels.
7. If static Pods exist on hosts, carefully govern node files and ownership; API admission does not gate static Pod manifests.
8. Runtime event monitoring detects anomalous exec/debug sessions and host mount/credential changes.

**Never rely on namespaces as a boundary against someone holding node root.** If a node is compromised, expand the investigation scope to all Pods and credentials handled by that node.

## 18. Admission Policies and Limitations to Understand

Pod Security Standards Restricted can enforce non-root, `allowPrivilegeEscalation: false`, dropping `ALL` capabilities, seccomp, and host restrictions. These settings constrain **in-container process privileges**, yet do not directly determine who may run `pods/exec`, `pods/log`, or `pods/attach`.

Complementary controls are therefore required:

- API RBAC separating log-read, session access, and Secret access.
- Admission policies restricting Secret references, ServiceAccounts, `privileged`/`hostPath`, and debug/ephemeral container changes.
- Session access channels with approvals and expiries, avoiding shared `cluster-admin`.
- Secret stores/issuers provisioning short-lived identities strictly to intended workloads.
- NetworkPolicy and app-level authz shrinking the blast radius of stolen credentials.
- Protected API audits and app logs; log pipelines with DLP/redaction and retention.

### 18.1. Do Not Mistake Policy Objects for Enforcement

Having a Role YAML, namespace label, or audit policy file **does not prove** enforcement. Verify with:

- `kubectl auth can-i` measuring API rights per identity.
- Positive/negative access tests in a lab cluster where authorized.
- Post-admission PodSpecs and observing `NoNewPrivs`, UIDs, and capability sets where relevant.
- Evidence from control plane, kubelet, and log aggregators showing policies are active.
- Checking other bindings and exemptions/fail-open settings, especially in CI/automation.

## 19. Analysis Scenarios

### Scenario A — Log Viewing Treated as "Safe Read-Only"

A dashboard grants all developers access to read all production Pod logs. An application occasionally logs refresh tokens upon OAuth errors.

**Assessment:** `get pods/log` does not mutate Pods yet still discloses tokens. Scope access by service/team, eliminate Secrets from logs, enforce short token TTLs/rotation, and review aggregator IAM. "Read-only" does not mean "non-sensitive."

### Scenario B — Denied `get secrets` Yet Holds `pods/exec`

A support engineer is denied API Secret reads yet can exec into a Pod mounting a database credential.

**Assessment:** `exec` suffices to read the file if process filesystem permissions permit. Grant only temporary sessions, minimize Pod/Secret mounts, use short-lived credentials, and monitor access; RBAC `get secrets: no` **does not negate** in-process file reads.

### Scenario C — Holds `attach` Without `exec`

A container runs a REPL process accepting stdin. A user holds `pods/attach` without `pods/exec`.

**Assessment:** The user can still interact with the REPL, altering state or viewing output. Never treat `attach` as mere log viewing; grant log-read for output needs and restrict `attach`.

### Scenario D — Shell-Less Distroless Container

A team claims granting `exec` broadly is safe because `kubectl exec -- sh` fails.

**Assessment:** Lacking a shell lowers convenience without forming a reliable security boundary. Enforce RBAC/identity controls, limit debug/portforward/node access, minimize secret mounts, and restrict egress.

### Scenario E — Port-Forwarding to an Internal Admin HTTP Endpoint

An app exposes an admin API only inside the Pod with no public Service. A user receives `pods/portforward` to "check health."

**Assessment:** `port-forward` opens a path to the admin endpoint bypassing protections based solely on Service exposure. Enforce strict RBAC plus authentication/authorization on the endpoint, and disable unnecessary admin APIs.

### Scenario F — Metadata-Level Audit Assumed Never to Leak Secrets

An operator enables `Metadata` auditing for exec requests. An engineer passes a real token as a CLI argument in an exec command.

**Assessment:** Request URIs or arguments can still appear in audit metadata, shell history, and session recordings; never pass Secrets on command lines. Fix debug procedures and handle leaked copies.

### Scenario G — Docker Socket Mounted Read-Only

A CI Pod mounts `/var/run/docker.sock:ro`; a developer claims it can only view Docker logs.

**Assessment:** A socket is not a regular read-only data file; daemon API write calls still execute over it. Remove the mount and use properly authorized logging/build tools; never treat `:ro` sockets as safe.

### Scenario H — Role Is Correct Yet Impersonation Test Fails

`kubectl auth can-i --as=...` returns Forbidden because the caller lacks impersonation rights. The operator records "SA denied" and closes the ticket.

**Assessment:** Invalid conclusion. The tester lacked impersonation permission; re-test via an approved path rather than mistaking the error for a target-SA SelfSubjectAccessReview.

## 20. Analyzing Attack Chains to Place Choke Points

Assume a Pod mounts a dummy credential, enforces egress NetworkPolicy, and writes logs to stdout.

```mermaid
flowchart TD
  U["User with API access"] --> Q{"Permitted pods/exec?"}
  Q -->|"Yes"| F["New process inside container"]
  Q -->|"No"| L{"Permitted pods/log?"}
  F --> M{"File / SA token readable?"}
  M -->|"Yes"| X["Credential exposure risk"]
  M -->|"No"| Y["Reduced direct read surface"]
  L -->|"Yes"| Z{"Logs contain sensitive data?"}
  Z -->|"Yes"| X
  Z -->|"No"| H["Only redacted log content"]
  L -->|"No"| D["API denies this path"]
```

Choke points:

- **Pre-API:** strong identity, MFA/SSO, narrow namespace rights, access approvals.
- **RBAC:** deny `pods/exec`, `pods/attach`, `pods/log` when unneeded.
- **Pod design:** mount credentials only in containers requiring them, disable SA token auto-mount, tighten filesystem permissions.
- **Credential issuance:** narrow scope, short TTL, proper workload identity.
- **Network/app authz:** stolen credentials cannot easily be replayed from anywhere or against arbitrary APIs.
- **Monitoring:** audit sessions, egress anomalies, Secret accesses, and abnormal log exports.
- **Incident response:** revoke/rotate credentials, isolate workloads, and purge/handle log copies.

**No single "deny logs" or "deny exec" switch blocks every secret-exposure path** if node root, app RCE, or the log platform still grants access to sensitive data.

## 21. Log Retention, Privacy, and Session Recording

### 21.1. Access Control and Retention Windows

Define:

- Data classes in logs: operational metadata, PII, tokens, internal identifiers.
- Who may read (team, namespace, service, region, support role).
- Permitted export/download/search capabilities.
- Retention across kubelet/nodes, agent buffers, aggregator indices, archives, and backups.
- Access audits and legal/incident holds; avoid indefinite retention "just in case."
- TLS in transit and encryption at rest for logs; strict RBAC on backups.
- Governance for data captured whenever session recording is enabled.

### 21.2. Why Logs Have an Independent Lifecycle

Deleting a Pod or Secret does not erase logs already shipped to centralized systems. If a token was logged, **revoke it at the issuer** and manage log/archive exports per policy. Patching code to stop logging tokens in future releases is not enough.

### 21.3. Exec Command Arguments Are Also Sensitive

An exec command can expose table names, internal paths, credentialed URLs, or raw secrets via arguments. Standardize safe debug commands, never print `env` or Secret values, and confirm audit backends avoid capturing sensitive request/response bodies. Keep audits useful for accountability without turning them into a secondary secret store.

## 22. Runbook for Granting and Operating Debug Sessions

1. **Clarify the need:** Do you only need metrics, redacted app logs, shell access, or attach? Never grant higher than required.
2. **Identify principal:** Individual user/SSO, never a default SA token or shared `cluster-admin`.
3. **Define scope:** Namespace, Pod/workload, environment, duration, and command type; assess Secret mounts, SA tokens, and volumes.
4. **Approve:** Ticket, justification, reachable data, accountable owner, and operational limits.
5. **Grant temporarily:** Session broker or lifecycle-managed RoleBinding revoked immediately after the approved window.
6. **Pre-check:** `can-i` and negative tests for denied rights; never escalate to `cluster-admin` just to get the CLI working.
7. **Execute:** Never print/copy Secrets, disable TLS verification, run `set -x`, or screenshot token outputs.
8. **Monitor:** API audit metadata, session start/end, process/network events, and abnormal log exports per policy.
9. **Revoke:** Remove temporary grants, tokens, and kubeconfigs; re-verify effective permissions after closing the session.
10. **Review:** Technical summary, whether sensitive data was exposed, and whether credentials or recordings require revocation/purging.

Apply this same discipline to CI incident automation: bots holding cluster-wide exec/attach rights are highly sensitive principals requiring least privilege and log redaction just like human operators.

## 23. Responding to Suspected Secret Exposure via Exec/Logs

1. **Scope:** Identify user, Pod/namespace/node, timestamps, subresource (`exec`/`attach`/`logs`/`portforward`), image digest, and involved Secret mounts.
2. **Preserve evidence:** Collect audit metadata, session/ticket IDs, and redacted logs; never re-run commands printing secrets to "capture proof."
3. **Revoke sessions/grants:** Remove temporary permissions, invalidate access tokens, and check for newly added RoleBindings/ClusterRoleBindings.
4. **Revoke/rotate potentially exposed credentials:** Database/API tokens, TLS client certs, SA tokens, cloud credentials; terminate active sessions as needed.
5. **Contain spread:** Inspect log aggregator exports, CI artifacts, shell histories, session recorders, and backups/retention stores.
6. **Audit unauthorized usage:** Check provider audit logs, workload egress, auth attempts, and unexpected API actions.
7. **If node/runtime compromise is indicated:** Expand scope to all Pods on that node; isolate and reprovision the node per approved runbook.
8. **Remediate root cause:** Eliminate sensitive data from logs, tighten RBAC, Secret mounts, debug endpoints, and host permissions.
9. **Re-test:** Read-only log viewers cannot exec, temporary session access has expired, and rotated Secrets work in the app.
10. **Close incident:** Only after confirming old credentials are invalidated at issuers and no unauthorized grants persist.

**Never treat deleting the Pod or Kubernetes Secret as sufficient:** read credentials may stay valid outside the cluster, and logs containing them may already be backed up.

## 24. Checklist for Protecting Exec, Attach, and Logs Permissions

### API and Identity

- [ ] All principals granted `pods/log`, `pods/exec`, `pods/attach`, `pods/portforward`, or `pods/ephemeralcontainers` are inventoried.
- [ ] Log-reader rights are separated from session-control rights; avoid `pods/*` wildcards unless justified.
- [ ] Access is scoped to namespace/service and time-bounded with an owner and approval.
- [ ] `get pods/log` uses `resourceNames` where feasible and compatible with rollouts.
- [ ] Never assume `create pods/exec` is scoped to one Pod merely because `get pods` specifies a name.
- [ ] `get`/`create` subresource rights are tested under your exact CLI/API transport version.
- [ ] `kubectl auth can-i --as` runs with valid impersonation rights; impersonation Forbidden is never recorded as target RBAC denial.
- [ ] `create pods`, `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, and `get secrets` are reviewed together.

### Pod/Runtime and Secrets

- [ ] App Pods not needing the Kubernetes API set `automountServiceAccountToken: false`.
- [ ] ServiceAccounts hold only needed API rights; never share `default` SA with `cluster-admin`.
- [ ] Secret/CSI volumes mount strictly into required containers with verified file/UID/GID permissions.
- [ ] Runtimes enforce non-root, dropped capabilities, NNP, seccomp, and read-only rootfs where supported.
- [ ] No Docker/CRI sockets, sensitive `hostPath`s, or unnecessary debug endpoints are mounted.
- [ ] Issuer-minted credentials have short TTLs and narrow scopes; apps/meshes enforce their own authorization.
- [ ] NetworkPolicy/egress controls limit replay of stolen credentials.
- [ ] Distroless/no-shell is never treated as a reliable `exec` deny boundary.

### Logs, Audits, and Monitoring

- [ ] Application logs contain no API keys, Authorization headers, cookies, private keys, SA tokens, or out-of-policy PII.
- [ ] Dummy-token regression tests verify redaction at both app and collector layers.
- [ ] Centralized logging platforms enforce separate RBAC/SSO, access audits, retention, and export controls.
- [ ] Kubernetes audits capture useful metadata on exec/attach/logs/portforward while avoiding Secret bodies.
- [ ] Secrets are never passed via CLI arguments that enter `requestURI`/history/audit.
- [ ] Session recordings, if enabled, are encrypted, access-controlled, and retention-governed.
- [ ] Runtime monitoring detects out-of-ticket sessions or anomalous egress.
- [ ] Kubelet API/node/CRI sockets are unreachable by untrusted clients.

### Verification and Response

- [ ] Positive test: log-only viewers read safe log entries.
- [ ] Negative test: log-readers are denied `exec`/`attach`.
- [ ] Positive test: session-operators act strictly within approved scope and window.
- [ ] Negative test: session principals lack `get secrets` API access by default, while limits regarding mounted Secret volumes are understood.
- [ ] Evidence proves Secret access controls without printing Secret values.
- [ ] Runbooks exist to revoke/rotate credentials leaked via stdout/stderr, sessions, or nodes.
- [ ] Sensitive commands are never practiced against production solely to test documentation.

## 25. Self-Check Questions

1. Do `kubectl exec` and `kubectl attach` differ primarily by whether a new process is spawned?
2. Why can `kubectl logs` expose Secrets even when the caller lacks `get secrets`?
3. Does a Role with `get pods/log` automatically grant `pods/exec`?
4. Why must `get pods` and `get pods/log` be evaluated as distinct resources/subresources?
5. When `kubectl auth can-i --as=...` returns `cannot impersonate`, can you conclude the target SA is denied?
6. Is a Pod without an auto-mounted SA token guaranteed to hold zero sensitive credentials?
7. Why do shell-less distroless containers still need strict RBAC limits on exec/debug?
8. Which Kubernetes mechanism does `kubectl cp` typically rely on, and what permission may it require?
9. Which access paths can `pods/portforward` expose even when no public Service exists?
10. Why must `pods/ephemeralcontainers` permissions be reviewed separately from `pods/exec`?
11. Does `readOnlyRootFilesystem: true` block reading mounted Secret volumes?
12. Can an exec command carrying a token in its arguments appear in audit metadata or terminal history?
13. Are users with Docker daemon API access governed by Kubernetes RoleBindings equivalently?
14. Why do log-reading rights still require least privilege even though reading logs "modifies no state"?
15. When a key leaks in logs, is deleting the Pod or Secret enough to prevent abuse?

**Hints:** (1) `exec` spawns a new process, `attach` joins the existing process streams; (2) the app logged sensitive data; (3) no; (4) RBAC evaluates them independently; (5) no, that reflects the tester's permission; (6) no, DB keys/TLS certs may still exist; (7) other exec vectors, ephemeral/debug/portforward, and data reads still exist; (8) `exec` and `tar`; (9) admin/debug/metrics endpoints; (10) separate `update/patch` rights and debug mechanics; (11) no; (12) yes; (13) no; (14) confidentiality is still breached; (15) no, must revoke/rotate at providers and handle log copies.

## 26. Implementation References

Verify against your **exact Kubernetes, `kubectl`, CRI, and Docker Engine versions**:

- [Kubernetes RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, resources/subresources, and `resourceNames`.
- [Kubernetes Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — API request authorization.
- [Kubernetes: Get a Shell to a Running Container](https://kubernetes.io/docs/tasks/debug/debug-application/get-shell-running-container/) — `kubectl exec`.
- [Kubernetes: kubectl attach](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_attach/) — attaching to the main process.
- [Kubernetes: kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — Pod/container logs.
- [Kubernetes: Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debugging and permissions to create/edit ephemeral containers.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and tokens.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volumes, RBAC, and data security.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy levels, metadata, and backends.
- [Kubernetes: Kubelet Authentication/Authorization](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/) — kubelet API paths.
- [Docker CLI: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/), [attach](https://docs.docker.com/reference/cli/docker/container/attach/), [logs](https://docs.docker.com/reference/cli/docker/container/logs/) — corresponding Docker mechanisms.

CLI behavior and HTTP streaming can change across versions; whenever `Forbidden` occurs, check actual request verbs, caller identity, and audits before altering RBAC.

## 27. Key Takeaways

**`exec`, `attach`, and `logs` are three distinct permissions, yet all three can expose sensitive data.** `exec` spawns a process inside a container; `attach` interacts with an existing process's streams; `logs` reads stdout/stderr written by the app. They are governed by **separate RBAC subresources** and can reach data via paths independent of `get secrets`. Effective defense requires separating log viewing from session control, limiting Secret mounts and ServiceAccount tokens, preventing credential logging inside applications, securing kubelet/runtime/nodes, applying time limits and auditing to support access, and maintaining revoke/rotate procedures when keys leak. Verification must test **allowed rights, denied rights, and actual process/log state**, never just a single Role YAML.
