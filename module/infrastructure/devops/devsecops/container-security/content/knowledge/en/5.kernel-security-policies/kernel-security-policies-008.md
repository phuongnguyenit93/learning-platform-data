# Managing exceptions when applications need additional privileges

## 1. Context: when security policies and operational needs collide

In container environments, applications should typically run as **non-root**, drop unneeded Linux capabilities, disallow privilege escalation, and use seccomp along with Mandatory Access Control (MAC) policies such as AppArmor/SELinux when platform-supported. These settings reduce the risk of a compromised app process performing privileged actions on the kernel or shared resources.

However, not every workload fits the exact same policy template. For example, a legacy app may need to bind a privileged port; an approved agent may need to collect kernel signals; a program may need access to a specific device; or a valid operation may be blocked by a seccomp profile because a syscall is absent from the allowlist.

The dangerous reflex is fixing errors by adding `privileged: true`, `CAP_SYS_ADMIN`, `seccompProfile: Unconfined`, or disabling AppArmor/SELinux cluster-wide. Those changes may get the app running, yet **expand privileges far beyond the original need** and weaken multiple defense layers.

Within the **Kernel security policies** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson guides **evidence-based exception management**, from error discovery through approval, deployment, testing, monitoring, expiration, and revocation. This mindset also ties into image security, vulnerability scanning, SBOMs, registries, Linux privileges, Kubernetes admission, secrets, and incident response: a kernel exception cannot be evaluated separately from the trustworthiness of the privileged workload.

**Central principle:** *never approve a privilege merely because an application "won't run"; consider a specific permission only once you have proven the legitimate operation requires it and no lower-risk alternative exists.*

### Learning objectives

After this lesson, you will be able to:

1. Distinguish kernel privilege errors from DAC/volume, RBAC, network, resource limit, or application errors.
2. Propose design changes before granting additional capabilities, syscalls, devices, or host namespaces.
3. Classify exception risk levels by permission scope, environment, duration, and exploitability.
4. Build request/approval records, compensating controls, test plans, and exception revocation workflows.
5. Demonstrate a narrow `NET_BIND_SERVICE` exception in Docker/Kubernetes while verifying live effective privileges.
6. Understand how Pod Security Admission, seccomp, AppArmor/SELinux, RBAC, and image verification shape the exception process.
7. Recognize when to reject a request or isolate functionality into a dedicated helper/agent.

## 2. What is a security exception?

A **baseline** is the minimum policy set applied to standard workloads. An **exception** permits a clearly identified workload to depart from the baseline within an **approved scope**, with an owner, justification, risk compensations, and an expiry date.

For example, a Kubernetes baseline for Linux apps might require:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: app
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
~~~

This snippet illustrates only key fields, **not a complete Pod manifest**. Real policies must also account for volume read/write rights, user/group, resources, image digests, networking, service accounts, and application compatibility.

A proper exception looks completely different from turning policy off:

| Attribute | Controlled exception | Unsafe control removal |
|---|---|---|
| Target | One specific service, image digest, environment, and namespace | "Every container in the cluster" |
| Privilege | One verified capability or minimal syscall set | Unlimited `privileged` or `Unconfined` |
| Owner | App owner, platform owner, and risk approver | Nobody accountable |
| Duration | Has expiry and review schedule | Left permanent |
| Evidence | Reproducer, logs, tests, and threat analysis | "App broke, gave it rights to run" |
| Compensating controls | Low-privilege identity, network, LSM, runtime telemetry, node isolation | Also disabling logging/monitoring |
| Termination | Removal workflow and regression checks | Exception persists after need ends |

Not every failure needs an exception. Many cases should **adjust file ownership, change ports/endpoints, add valid writable mounts, or fix code**.

## 3. Which layer is denying the operation?

An app logging "Operation not permitted" (`EPERM`) or "Permission denied" (`EACCES`) may be blocked by different mechanisms. You cannot read one error string and immediately add `CAP_SYS_ADMIN`.

| Check point | Signs / questions | Right direction |
|---|---|---|
| DAC, UID/GID, ACL | Process does not own file, lacks read/write permissions | Adjust owner/mode, `fsGroup`, volumes, and write paths |
| Read-only root filesystem | App tries writing `/var/log` or `/tmp` | Use stdout/stderr, bounded `emptyDir`, dedicated write paths |
| Linux capabilities | A privileged admin op needs a specific capability | Redesign or grant the exact proven capability |
| `no_new_privs` / setuid/file caps | Executable attempts privilege escalation on `execve` | Remove escalation need or split helper; don't strip control blindly |
| Seccomp | Syscall filtered by profile; may get `EPERM` or terminate per action | Verify syscall, use narrower profile still blocking risky ops |
| AppArmor | Audit logs show AppArmor denial and linked profile | Fix valid path/permissions or update exact profile |
| SELinux | AVC denial, incompatible context | Check labeling, use minimal policy for exact domain/type |
| User namespace | Capability applies only inside that user namespace | Inspect mapping and resource scope; avoid auto-granting host rights |
| Mount/device cgroup | Device missing or device node access denied | Identify valid device, narrow mount/device plugin |
| Kubernetes admission | API rejects Pod pre-start | Inspect violated policy; never change runtime caps to fix admission |
| Kubernetes RBAC | Service account gets HTTP 403 calling API | Fix Role/RoleBinding verb/resource; don't add Linux capabilities |
| Network policy/DNS | Connection refused/timed out | Check ingress/egress, service DNS, TLS; don't turn off seccomp |
| CPU/RAM/PIDs limits | `OOMKilled`, throttling, cannot fork processes | Profile resources and adjust requests/limits with evidence |

**Separate failure points:** Pod rejected at admission, container failing startup, app starting then failing a syscall, and app starting yet failing network calls are four distinct lifecycle stages.

### 3.1. Minimal diagnostic workflow

Before requesting an exception, the dev team should document:

1. Which exact business action fails, in which image version and environment?
2. Does the exact error appear in app logs, Pod Events, kernel audits, or a policy engine?
3. What are the process's UID/GID, live capability sets, seccomp/LSM state, mounts, namespaces, and service account?
4. Does the error still occur under a lower-privilege design (high port, dedicated mount, different write path)?
5. Is it reliably reproducible in an **isolated lab** without relaxing production policies?

Example read commands (substitute matching namespace/Pod/container):

~~~bash
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get pod <pod> -o yaml
kubectl -n <namespace> logs <pod> -c <container> --previous
kubectl -n <namespace> get events --sort-by=.lastTimestamp
~~~

`--previous` returns prior container logs only if available and retained. `kubectl get pod -o yaml` may expose sensitive data in some fields (like env vars), so **control read access, redaction, and evidence storage**.

If permitted to inspect inside a container:

~~~bash
id
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/attr/current
~~~

`/proc/self/attr/current` may display security domain/profile info depending on LSM and environment, or return an error if unsupported. `Seccomp: 2` indicates seccomp filter mode, **not revealing which specific syscalls are blocked**.

## 4. Exception matrix: what privilege is actually being requested?

Permissions carry vastly different risk profiles:

| Request | Mechanism | Initial assessment | Preferred direction |
|---|---|---|---|
| Web server needs port 80 | `CAP_NET_BIND_SERVICE` where privileged ports apply | Reviewable, relatively narrow scope | Use port 8080 + ingress first; if impossible, grant exact cap |
| App wants temp write folder | Filesystem/mount | Usually **not** a kernel exception | `emptyDir` or writable volume; keep rootfs read-only |
| App needs route/firewall edits | `CAP_NET_ADMIN` | High risk, especially with host networking | Move network config to platform controller/helper |
| Agent observes BPF/perf | `CAP_BPF`/`CAP_PERFMON` and kernel requirements | High risk, kernel/node dependent | Dedicated agent, isolated node pool, control attach/telemetry |
| App reads other process memory | `CAP_SYS_PTRACE` | High risk due to secret exposure | Use metrics/logs first; time-bound approved debugging |
| App needs to mount filesystems | `CAP_SYS_ADMIN` or related rights | Very high risk | Use kubelet/platform CSI/volumes; separate dedicated daemon |
| Driver needs hardware device | `/dev/...`, device plugin, device rights | Device-dependent, potentially very high | Approved device plugin/volume; never grant all `/dev` |
| App blocked by seccomp | `RuntimeDefault`/`Localhost` profile | Syscall- and need-dependent | Reviewed profile relaxing only minimal syscalls if viable |
| App blocked on path by AppArmor/SELinux | MAC policy | Data- and filesystem-dependent | Tune narrow rule/type/path; never disable MAC host-wide |
| App requests `privileged: true` | Relaxes many boundaries at once | Especially critical | Deny by default; redesign or isolate into separate agent |

This assessment is **directional**, not an automated approval matrix. Even a "narrow" capability can be dangerous on an Internet-facing secret-bearing workload or shared node; conversely, a high-privilege agent may be a necessary platform component under stricter governance.

## 5. Decision tree: avoid exceptions before granting them

~~~mermaid
flowchart TD
    A["App fails / needs privileged op"] --> B{"Identified the blocking mechanism?"}
    B -->|"No"| C["Gather logs, events, audit, UID, caps, profiles"]
    C --> B
    B -->|"Yes"| D{"Can code/config/architecture fix it<br/>without adding privileges?"}
    D -->|"Yes"| E["Apply low-privilege fix; test"]
    D -->|"No"| F{"Is requested privilege narrow<br/>with acceptable risk?"}
    F -->|"No"| G["Split helper/agent, node pool, sandbox<br/>or reject request"]
    F -->|"Yes"| H["Define exact exception:<br/>who, what right, where, until when"]
    H --> I["Threat model + compensating controls + reviewer"]
    I --> J{"Approved?"}
    J -->|"No"| G
    J -->|"Yes"| K["Deploy with policy & audit<br/>via CI/GitOps"]
    K --> L["Verify runtime + monitor + expiry"]
    L --> M["Revoke when unneeded / expired"]
~~~

Priority order should be:

1. **Eliminate the privilege need:** fix the app or communication infrastructure.
2. **Use standard platform capabilities:** Ingress, Service, volumes, CSI, CNI, device plugins, secret stores instead of direct kernel control.
3. **Split out privileged tasks:** a dedicated helper/agent instead of giving a web server high privileges.
4. **Grant smallest exception:** audited capability or profile solely for the needed workload.
5. **Special isolation:** if genuinely risky, use dedicated nodes, separate namespaces/policies, and blast-radius controls.
6. **Deny:** if need, monitoring, or revocation cannot be proven, do not approve.

A quality exception process is measured by **unnecessary privileges eliminated**, not tickets approved.

## 6. Exception request record: mandatory information

Requests must give approvers enough detail to evaluate risk **without relying on verbal promises**. Below is a YAML **change-governance record** template—*not a Kubernetes resource*, never submit via `kubectl apply`:

~~~yaml
exception_id: SEC-EX-2026-0042
title: Temporary NET_BIND_SERVICE permission for legacy listener
requester_team: checkout-platform
technical_owner: oncall-checkout
security_reviewer: assigned-in-ticket
workload:
  cluster: lab-cluster
  namespace: checkout-lab
  kind: Deployment
  name: legacy-web
  container: web
  image_digest: "registry.example.com/team/legacy-web@sha256:REPLACE_WITH_REAL_DIGEST"
justification:
  business_need: "Legacy dependency listens on TCP/80"
  operation: "bind privileged TCP port"
  error_evidence: "issue/SEC-EX-2026-0042#reproducer"
  alternatives_considered:
    - "Move application listener to 8080 (planned)"
    - "Terminate 80/443 at ingress (partially in place)"
requested_change:
  linux_capabilities_add:
    - NET_BIND_SERVICE
  linux_capabilities_drop:
    - ALL
  allow_privilege_escalation: false
  seccomp: RuntimeDefault
scope:
  environment: staging
  namespace: checkout-lab
  max_replicas: 2
expiry: "2027-01-31T23:59:59Z"
compensating_controls:
  - "Non-root process and read-only root filesystem"
  - "Restricted service-account RBAC"
  - "Default-deny egress with explicit allows"
  - "Runtime audit and alerting"
validation:
  tests: "security-lab/test-legacy-web"
  rollback: "Remove capabilities.add and deploy listener on 8080"
approval:
  status: pending
  change_ticket: SEC-EX-2026-0042
~~~

Identifiers, URLs, and dates above are **purely illustrative**, not an approved exception. In real systems, store approvers, decisions, and evidence in audited, access-controlled systems. Never place private keys, service-account tokens, or secrets inside tickets.

### 6.1. What must the record prove?

**Exact identification:** not just "Deployment X," but cluster, namespace, container, image digest, environment, owner, and policy version.

**Reproduced problem:** concrete logs or errors, syscall/action, baseline config, and timestamp. Just writing "permission denied" is insufficient.

**Alternatives evaluated:** why can't a high port, file permission fix, API redesign, or separate helper work right now?

**Privilege bounds:** exact capability, syscall/profile delta, AppArmor/SELinux paths, specific device, namespace, and expiry.

**Risk assessment:** does the workload handle untrusted traffic? Hold sensitive secrets? Share nodes? If compromised, what is the worst-case impact?

**Compensating controls and measurability:** runtime alerts, audit logs, image verification, node isolation, network policies, resource caps, and observability depth.

**Revocation readiness:** commit/patch removing the exception, rollback conditions, owner, and expiration date.

## 7. Classifying risk levels and approval authority

Risk cannot be judged from a capability name alone. Combine **privilege scope**, **exposure**, **accessible assets**, **isolation level**, **exploitability**, and **detection/recovery capability**.

| Factor | Question | Risk-increasing signs |
|---|---|---|
| Privilege type | Which kernel capability, device, mount, host namespace, or syscall? | `SYS_ADMIN`, `privileged`, `hostPID`/`hostNetwork`, writable cgroupfs |
| Exposure | Does the workload accept untrusted requests/data? | Internet-facing, executes plugins or user code |
| Data | Are secrets, `hostPath`, DB credentials, or shared volumes present? | Broad credentials, sensitive data |
| Scope | Does the exception cover one container or entire nodes/namespaces/cluster? | Cluster-wide policy, applied to arbitrary images |
| Other attack paths | Could Kubernetes tokens or Docker sockets be abused? | Broad RBAC, Docker socket/host device mounts |
| Observability | Are processes, syscalls, audits, and networks visible? | No telemetry or unretained logs |
| Duration | Temporary migration or permanent? | No expiry |
| Revocability | Can you redeploy/rollback within SLO? | No plan or missing test environment |

### 7.1. Illustrative internal decision matrix

| Level | Example conditions | Illustrative approval path |
|---|---|---|
| **Lower** | Narrow listener exception in staging, non-root, network isolated | App owner + platform/security per org policy |
| **Medium** | Custom seccomp/AppArmor profile for non-public service, tested | Platform security review + ops owner |
| **High** | `NET_ADMIN` in dedicated namespace, specialized device, read-only host mount | Security architecture review + platform lead + risk-accepting owner |
| **Very high** | `SYS_ADMIN`, `privileged`, host namespaces, dropping seccomp/LSM | Denied by default; considered only with isolated architecture and executive approval per policy |

This is an **illustrative governance framework**, not legal rules or default organizational policy. For highly privileged workloads, deploying a platform-managed operator/node agent often makes more sense than granting an "exception" to an application team.

### 7.2. Dual-review rule

At minimum, require two independent perspectives:

- **System/app owner:** confirms business need, app behavior, alternatives, testing, and rollback.
- **Security/platform:** confirms privilege bounds, isolation, observability, compensating controls, host impact, and policy enforceability.

For substantial risks, risk acceptors must also carry **accountable authority**, with decisions archived. Manifest authors should never be the sole approvers of their own policy-weakening exceptions.

## 8. Capability exceptions: selecting and verifying the right privilege

### 8.1. The `NET_BIND_SERVICE` case

Suppose a legacy app must bind TCP port 80 on Linux where `net.ipv4.ip_unprivileged_port_start` requires privileges for low ports. Do not reflexively add `NET_ADMIN` or `SYS_ADMIN`.

**Preferred option:** switch the app to listen on 8080 and configure Ingress/Service to receive external traffic and forward to 8080. Most web services have no need to bind privileged ports inside containers.

If legacy constraints prevent immediate change, consider adding only `CAP_NET_BIND_SERVICE` while preserving remaining defenses.

Example partial **container-level** `securityContext`:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

**Note:** Kubernetes lists capabilities **without the `CAP_` prefix**. Whether the capability lands in the Effective set of a non-root process after `execve` depends on runtime process setup and file/ambient/permitted capability rules; test on the real cluster. Never declare success just because admission accepted the manifest.

Some runtimes/network namespaces configure `ip_unprivileged_port_start` so port 80 **no longer needs** `NET_BIND_SERVICE`. In that case, the exception is unproven and should be reconsidered.

### 8.2. Checking safely without dangerous changes

In a Docker lab:

~~~bash
docker run --rm --name privilege-check \
  --cap-drop ALL --cap-add NET_BIND_SERVICE \
  --security-opt no-new-privileges \
  --network none --read-only \
  alpine:3.20 \
  sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

Here the container binds no ports and runs no privileged commands; the goal is purely **observing live configuration and capabilities**. Run on Linux Docker Engine in an authorized lab. To compare with non-root, add `--user 10001:10001` and observe the difference rather than guessing Effective bits before measuring.

Where `libcap` utilities exist:

~~~bash
capsh --decode=0x0000000000000400
~~~

This mask illustrates capability bit 10 (`CAP_NET_BIND_SERVICE`) per standard Linux capability numbering. Never assume another runtime hex mask matches bit-for-bit by eyeballing hex strings; decode it using proper tools.

### 8.3. Capability exceptions that should NOT be "quick fixes"

- `CAP_SYS_ADMIN` covers sweeping administrative operations; if the app needs mounts, evaluate CSI/kubelet or trusted helpers first.
- `CAP_NET_ADMIN` alters network configs in its namespace; far riskier with `hostNetwork`.
- `CAP_SYS_PTRACE` enables inspecting other processes under matching conditions; risks exposing secrets.
- `CAP_DAC_OVERRIDE` bypasses many ordinary file permission checks.
- `CAP_BPF` and `CAP_PERFMON` depend on kernel and monitoring designs; better suited to reviewed platform agents.

Kernel capabilities **do not replace Kubernetes RBAC**. A Pod unable to create Jobs via the API needs ServiceAccount/Role/RoleBinding checks, not extra Linux capabilities.

## 9. Seccomp exceptions: fix the exact syscall, never turn off filtering

### 9.1. `RuntimeDefault`, `Localhost`, and `Unconfined`

Kubernetes offers three primary options for Linux containers:

| Profile type | Meaning | Usage |
|---|---|---|
| `RuntimeDefault` | Uses the container runtime's default seccomp profile on the node | Should be the starting point for most apps |
| `Localhost` | Uses a profile placed on the node per kubelet-managed location | Appropriate for specific exceptions after review and profile rollout |
| `Unconfined` | Applies no profile seccomp filtering | High risk; never a default fix |

If seccomp is omitted, outcomes depend on kubelet/runtime settings, including `seccompDefault`. **Never assume every Pod automatically receives `RuntimeDefault`** just because the cluster runs a modern Kubernetes version.

Example Pod config using runtime default:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

When a reviewed custom profile is needed:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/legacy-worker.json
~~~

`localhostProfile` is a relative path under kubelet's seccomp profile directory on the node—not a registry URL and not an arbitrary path inside the container. You must **deploy the profile to every node eligible to run the workload** or constrain scheduling to prepared node pools.

### 9.2. Process for requesting a seccomp relaxation

1. **Confirm the error:** capture the exact error and seccomp/audit events tied directly to the process, syscall, CPU architecture, and active profile.
2. **Check alternatives:** library upgrades, code fixes, changing how resources are accessed. New syscalls are not always required by business logic.
3. **Assess the syscall:** what does it do, what arguments does it take, what kernel resource risk does it pose?
4. **Author a narrow custom profile:** start from a suitable baseline, change only needed rules, never widen to `Unconfined`.
5. **Test in lab:** normal tests, negative tests verifying forbidden syscalls stay denied, and re-tests after image/kernel/runtime updates.
6. **Controlled rollout:** profile versioning, accurate node distribution, admission policies, and rollback.
7. **Monitor and expire:** store profile version, image digest, violation logs, and review date.

**An `strace` showing a failing syscall does not prove seccomp blocked it**, because capabilities, LSMs, or kernel checks can also reject syscalls. `strace` itself can be blocked by tracing restrictions; never grant `SYS_PTRACE` to production apps just for quick diagnostics.

## 10. AppArmor and SELinux exceptions: never disable MAC host-wide

Seccomp filters syscalls; **AppArmor and SELinux** are Mandatory Access Control mechanisms using rules/profiles/labels to restrict resource interactions. They solve distinct problems even though both can deny the same operation.

### 10.1. AppArmor

AppArmor generally enforces policies based on profiles and paths/permissions. When an application is blocked from reading or writing a path, verify:

- Which profile actually applies to the process?
- Which path was denied? Does the workload have a business justification?
- Are the file/volume mounted properly with matching UID/GID permissions?
- Can the app switch to a dedicated volume or stdout instead of opening the profile?

On Kubernetes versions supporting the structured field:

~~~yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: team-legacy-reader
~~~

`team-legacy-reader` is the **name of a profile already loaded on eligible nodes**, not inline profile contents or an auto-created file. Deploying and managing profiles falls under platform operations. `appArmorProfile` behavior varies by Kubernetes/node version; check cluster AppArmor support and config.

If a profile needs extra read access, add **only the exact path and permission**, never switching the entire app to `Unconfined`. When AppArmor is missing on a node, requesting `Localhost` may stop the Pod from running; handle this via node eligibility or scheduling policies, never by disabling enforcement broadly.

### 10.2. SELinux

SELinux relies on **security contexts/labels** and domain/type policies. An `AVC denial` may show the process domain cannot interact with an object under its label. Investigation requires:

1. Identifying the process domain and object label.
2. Checking whether mounts/volumes/paths are labeled properly.
3. Confirming legitimate operation and object sensitivity.
4. Fixing labels or adding minimal rules per SELinux governance.
5. Testing impact and keeping audits; avoid disabling SELinux host-wide.

Never resolve `permission denied` by switching SELinux to permissive/disabled on shared nodes without serious risk evaluation. Diagnostic/labeling tasks require platform-team privileges and workflows.

## 11. When workloads demand devices, host namespaces, or privileged mode

These requests typically cross beyond normal application exception boundaries.

### 11.1. Devices

GPU agents, hardware telemetry, or specialized workloads may require devices. Before granting `--privileged` or bind-mounting `/dev`:

- Identify the **exact device**, required read/write ops, and supporting driver.
- Check provisioning via **Kubernetes device plugins** or platform mechanisms.
- Keep nodes, containers, and kernel drivers patched; trim unrelated device access and capabilities.
- Evaluate driver security implications and kernel API exposure.
- Isolate privileged workloads away from lower-trust tenants where needed.

### 11.2. Host PID/IPC/network and `hostPath`

Sharing host namespaces expands observation and impact surfaces. Never grant `hostPID`, `hostIPC`, `hostNetwork`, or `hostPath` merely for unclear app errors.

For instance, a node-observing agent requiring special privileges should:

- Live outside public application spaces.
- Use a dedicated service account without mounting application secrets.
- Restrict node pools and approved image/version lists.
- Review seccomp/LSM profiles, capabilities, exact mounts, and read-only rights.
- Enable auditing, change control, and version rotation schedules.

### 11.3. Privileged is a risk state, not a capability

In Docker, `--privileged` dramatically expands capabilities and device rights while potentially relaxing seccomp/AppArmor/SELinux controls depending on the engine. In Kubernetes, `privileged: true` similarly bypasses many standard container restrictions.

When a workload requests this, approval boards must treat it as an **exceptional architectural exception**:

- Can a dedicated agent/DaemonSet replace it?
- Does it need node-wide rights or just one device?
- If compromised, can it impact the host kernel or co-located workloads?
- Can it run on dedicated nodes or inside an appropriate sandbox?
- Who owns patching, containment, and incident response?

Unless meeting strict requirements with robust governance, **denying `privileged`** is the right decision.

## 12. Kubernetes admission: exceptions must not "punch holes" cluster-wide

### 12.1. Baseline/Restricted and policy scope

Kubernetes Pod Security Standards define levels such as **Baseline** and **Restricted**. For Linux containers under Restricted, requirements include (per matching version/scope):

- No `privileged`; restrict host namespaces and certain host mounts.
- Drop `ALL` capabilities; among added capabilities, Restricted allows only `NET_BIND_SERVICE`.
- Enable a valid seccomp profile such as `RuntimeDefault` or `Localhost`.
- Restrict privilege escalation; require non-root execution per policy.

**An exception adding `NET_ADMIN` or `SYS_ADMIN` conflicts with Restricted**, even if the manifest includes a justification comment. A custom annotation like `security.exception: approved` **does not automatically** make Pod Security Admission accept the Pod.

### 12.2. Be careful with namespace-level exceptions

Pod Security Admission offers scoped enforcement and exemption mechanisms managed by administrators. **Never downgrade an entire namespace from Restricted to Privileged just to let one container run** if the namespace holds other workloads: that widens the exception beyond the requesting workload.

Safer governance patterns include:

1. Reject the exception if a lower-privilege solution works.
2. Move truly exceptional workloads to a **dedicated namespace** with tight Pod creation/edit RBAC and extra guardrails.
3. If the organization uses another policy engine supporting **identity/object-bound exceptions**, scope exact conditions by workload, image digest, user, and expiry.
4. For node-affecting privileges, place the workload in a **dedicated node pool/agent channel** with architecture review.

Every approach must ensure normal users cannot edit namespace labels, alter policies, swap image digests, or spoof exception identities to bypass admission. Policy configuration must stay controlled by platform/security, not anyone able to edit manifests.

### 12.3. Evaluating at three points in time

| Timing | Check | Example evidence |
|---|---|---|
| **Pre-merge** | Review code/manifests, lint, policy-as-code tests | Pull request, policy tests, exception ticket |
| **At admission** | Enforce schema/security policy, identity, signed images when configured | Admission response/audit, policy version |
| **Post-start** | **Effective** process rights, seccomp/LSM, image ID, mounts, and runtime events | Container status, `/proc`, node agent telemetry |

Admission evaluates the **submitted object at request time**; runtime state can diverge via defaulting, node config, image behavior, or later edits. Conversely, one successful `kubectl exec` does not prove policy is enforced for all new workloads.

## 13. Safe hands-on: narrow exception, before-and-after verification

The lab goal is **observing a `NET_BIND_SERVICE` exception on a low-privilege Pod** without running privileged daemons, modifying host kernel policies, or opening public ports. This lab runs no exploit, escalation, or defense-disabling commands.

### 13.1. Preparation

You need a Kubernetes lab you are permitted to administer, with rights to create namespaces/Pods. Before applying the manifest:

- Namespace `security-exception-lab` is strictly for this exercise.
- Image `busybox:1.36` serves as a small tool example; in production, use reviewed, digest-pinned images.
- The Pod runs a brief shell printing IDs and capability masks; it does not attempt binding port 80.
- Wait with a timeout; clean up all lab objects when done.

### 13.2. Illustrative manifest with a narrow exception

Save as `exception-demo.yaml` **on the learner's lab machine**, not as a file created inside the lesson repository:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-exception-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: capability-exception
  namespace: security-exception-lab
  labels:
    app: capability-exception
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - 'id; grep "^Cap" /proc/self/status; grep "^NoNewPrivs" /proc/self/status; sleep 120'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
          add:
            - NET_BIND_SERVICE
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

This is a **lab** example, not proof of a real exception need. The Pod carries `NET_BIND_SERVICE` so learners observe configuration/process differences; it runs no privileged-port app and accepts no Internet traffic.

### 13.3. Checking admission and observing

~~~bash
kubectl apply --dry-run=client -f exception-demo.yaml
kubectl apply -f exception-demo.yaml
kubectl -n security-exception-lab wait --for=condition=Ready pod/capability-exception --timeout=90s
kubectl -n security-exception-lab logs capability-exception
kubectl -n security-exception-lab describe pod capability-exception
kubectl -n security-exception-lab get pod capability-exception -o yaml
~~~

**Note:** a Pod with `restartPolicy: Never` completes after `sleep 120`; run observation commands while active. `--dry-run=client` checks only partial client-side syntax; it **does not prove server admission will accept it**. When the namespace and policy already exist, you can run `kubectl apply --dry-run=server -f exception-demo.yaml` to see API feedback, noting dry-run behavior depends on admission webhooks and cluster config.

In an enforcing Restricted namespace, `NET_BIND_SERVICE` is an allowed capability exception under Pod Security Standards; however, the Pod can still be **blocked by other org policies**, registry allowlists, or extra constraints.

### 13.4. Comparing with a no-exception baseline

Edit the **lab machine's manifest** to remove two lines:

~~~yaml
add:
  - NET_BIND_SERVICE
~~~

Keep `drop: ["ALL"]`, `allowPrivilegeEscalation: false`, and remaining controls. Compare `CapPrm`, `CapEff`, and `CapBnd` before/after on the same runtime. A difference in `Effective` is not always guaranteed for a non-root process solely from editing the manifest, as capability transitions depend on runtime and `execve`; report **actual observed values** without pre-judging outcomes.

The core lesson is that **the exception affects only one capability, one Pod, one namespace, and one run**, never turning nodes or the cluster `Unconfined`.

### 13.5. Lab cleanup

If `security-exception-lab` was newly created for this lab and holds no other objects:

~~~bash
kubectl delete -f exception-demo.yaml
~~~

This command **deletes the namespace and everything inside it**. Use only when certain the namespace is dedicated to this lab. If the namespace pre-existed or is shared, delete only the Pod, not the namespace.

## 14. Exception rollout, monitoring, and revocation workflow

An exception is a **state with a lifecycle**, not a permanent one-time commit.

### 14.1. Before deployment

- Ensure the exact image digest is reviewed, scanned, and signed/verified per organizational policy.
- Ensure approvers signed off on the exact delta: e.g., only `NET_BIND_SERVICE`, leaving other controls intact.
- Run functional, regression, negative tests, and policy checks in staging matching production config.
- Confirm the workload has full logs/audits/metrics and an owner responsible for handling alerts.
- Confirm manifest/policy rollback and revocation timing.

### 14.2. During deployment

1. Merge the exception via version-controlled config (GitOps/IaC/policy as code), avoiding untraceable manual edits.
2. Roll out incrementally (canary/staged) where supported, watching readiness, error rates, and security telemetry.
3. Verify nodes/Pods/containers actually enforce seccomp/LSM/capabilities and hold no privileges beyond the record.
4. Link deployment revision/image digest to the approval ticket and expiry.
5. If live config diverges from the record, pause rollout and investigate.

### 14.3. Post-deployment

Monitoring metrics should cover both **stability** and **security**:

| Category | Signal | Question when alerted |
|---|---|---|
| Application | 5xx, latency, restarts, readiness | Did the exception actually resolve the original failure? |
| Runtime privileges | Effective caps, UID, privileged flag, seccomp/LSM | Does the process hold privileges outside the approved list? |
| Security events | Audited syscall denials, abnormal processes/egress | Is behavior outside approved functionality occurring? |
| Configuration | PodSpec diffs, policy versions, image digests | Were images/namespaces/permissions changed without re-review? |
| Infrastructure | CPU, RAM, PID pressure, host mounts, node health | Did the exception widen blast radius or impact other tenants? |
| Governance | Ticket owner, expiry, exception count | Has the exception expired or become unnecessary? |

### 14.4. Expiration, renewal, and revocation

- **Expiry means mandatory re-evaluation.** Never auto-renew just because "the service still runs."
- App owners must prove the need persists; security/platform reassess risk against current kernel, image, dependencies, and policy versions.
- If no longer needed, strip the privilege from code and policy, regression-test, and redeploy.
- If renewal is needed, record rationale, owner, new deadline, and elimination plan.
- If security events show abuse, revoke **early**, isolate workloads, investigate secrets/tokens, and redeploy clean images.

Never merely delete an annotation in a manifest and assume a capability is revoked. Verify **new Pods actually run with the privilege removed**, and address any older Pods/Jobs/CronJobs/sidecars still carrying it.

## 15. Practical decision scenarios

### Scenario A — Web server fails binding port 80

**Symptom:** non-root container reports permission denied binding port 80.

**Analysis:** check network namespace privileged port threshold and Effective capabilities, plus whether the app can switch ports.

**Preferred decision:** move the app to 8080 and route traffic via Service/Ingress. Grant time-bound `NET_BIND_SERVICE` only if truly unchangeable, verify on runtime, and record a removal plan.

### Scenario B — App fails writing logs on read-only root filesystem

**Symptom:** writing `/var/log/app.log` fails.

**Analysis:** usually a filesystem/mount issue, not a `CAP_SYS_ADMIN` need.

**Decision:** log to stdout/stderr; if files are required, mount a volume with proper ownership and quota. **Never disable seccomp or grant privileged** just to write logs.

### Scenario C — Node observability agent needs BPF/perf events

**Symptom:** agent needs kernel observation ops; non-root/`RuntimeDefault` blocks part of it.

**Analysis:** verify required data types, kernel version, LSM, BPF permissions, host rights, and output telemetry; watch cross-tenant data visibility.

**Decision:** deploy a reviewed dedicated platform agent with proven minimal privileges, node selection, and audit logs; never add `CAP_BPF`/`CAP_PERFMON` to general apps. If node-level demands are broad, consider sandboxing and dedicated node pools.

### Scenario D — Custom seccomp profile breaks after upgrade

**Symptom:** a new release has a shifted syscall pattern and fails in staging.

**Analysis:** gather syscall evidence, separate seccomp from CAP/LSM denials; check library/runtime changelogs and code fixes.

**Decision:** update the versioned profile with positive/negative tests and limited rollout; avoid flipping the whole namespace to `Unconfined` for one syscall. If nodes lack the profile, fix profile distribution/scheduling.

### Scenario E — Request for `hostPath` and `privileged` for device access

**Symptom:** third-party vendor instructions only say run `privileged: true` and mount `/dev`.

**Analysis:** require the vendor to specify syscalls, devices, permissions, and purpose. Evaluate device plugins, drivers, isolated pools, and host-takeover risks.

**Decision:** deny blanket exceptions by default; proceed only with isolated architecture, exact rights, image provenance, senior approval, monitoring, and rollback. "Vendor docs say so" does not replace organizational threat modeling.

### Scenario F — Dev team asks to disable SELinux on nodes

**Symptom:** app needs volume access yet audits show AVC denials.

**Analysis:** inspect volume labeling and domain/type, mount options, ownership, and whether the app truly needs that path.

**Decision:** fix context or scoped policy for that object; never flip the whole host to permissive for one container.

## 16. Signs an exception has become "security debt"

An exception becomes **security debt** when:

- It lacks an owner or expiration date.
- It expanded from 1 Pod to an entire namespace/cluster without review.
- `privileged`/`Unconfined` was used for lack of debugging time.
- Nobody knows which process actually uses the granted privilege.
- Images or code changed without re-evaluating the exception.
- App teams can strip policy enforcement or spoof workload identity to inherit exceptions.
- Exceptions stack up: `privileged` + `hostPath` + root + broad RBAC tokens + open egress.
- No verification exists confirming the privilege was removed after closing the ticket.

Useful operational metrics: exceptions by risk tier; percentage with owner and expiry; overdue exceptions; median time to revoke; percentage of workloads running `drop ALL`/`RuntimeDefault`/non-root; unreviewed policy denials ignored.

Never use **100% rejection rate** as the sole target: workflows must be fast and clear enough that dev teams do not invent workarounds. The goal is preserving effective security policies while meeting verified business needs.

## 17. Self-check questions

**Q1.** Pod cannot write log files in a read-only directory. Should `CAP_SYS_ADMIN` be granted to fix it?

**Hint:** No. Check paths, mounts, ownership, and switch to stdout/stderr or a writable volume; this proves no need for a kernel capability.

**Q2.** A non-root service needs port 80. Why evaluate 8080 + ingress before `NET_BIND_SERVICE`?

**Hint:** Eliminates special privilege needs architecturally, simplifying policy standardization and operations. Check sysctl too, as some environments permit low-port binding without capabilities.

**Q3.** A team adds `exception-approved: "true"` annotation to a Pod, yet Restricted Pod Security still rejects `NET_ADMIN`. Why?

**Hint:** Custom annotations cannot override PSA. Exceptions must operate through real policy/authorization controls without relaxing entire namespaces unchecked.

**Q4.** An agent needs kernel telemetry; why not grant `privileged` to every app sidecar?

**Hint:** Overly broad privileges widen blast radius. Isolate the agent into a platform-managed component, identify exact kernel APIs, and minimize rights/devices/mounts.

**Q5.** Admission permits a Pod with `NET_BIND_SERVICE`. Does that prove the non-root process inside holds `CAP_NET_BIND_SERVICE` in its Effective set?

**Hint:** No. Inspect `/proc/<pid>/status` and actual behavior, checking capability transitions across `execve`/runtime.

**Q6.** An exception expires while the app still runs fine. Should it remain indefinitely?

**Hint:** No. Reassess necessity, alternatives, risks, image/version, and either approve renewal or revoke privileges; verify rollout post-revocation.

**Q7.** Seccomp logs show a denied syscall. Can we conclude all other syscalls should be added to the allowlist?

**Hint:** No. Tie the syscall to functionality, check args, risks, code alternatives, and test negative cases too.

**Q8.** Downgrading a namespace from Restricted to Privileged for one approved Pod can affect whom?

**Hint:** Other workloads in that namespace inherit weaker policy enforcement. Isolate scope or use fine-grained policy engines, restricting who edits Pods and namespace labels.

## 18. Exception lifecycle management checklist

### On intake

- [ ] Request ID, requester, service owner, and target environment are defined.
- [ ] Reproducible error/scenario exists, with sanitized logs/events/audits.
- [ ] Exact denying layer identified: DAC, capabilities, seccomp, LSM, mount, device, RBAC, network, or quota.
- [ ] Design/config alternatives requiring no extra privileges have been evaluated.
- [ ] List of potentially impacted image digests, namespaces, containers, nodes/pools, secrets, and assets is documented.

### On analysis and approval

- [ ] Proposed privilege is minimal, accurately named, and narrowly scoped.
- [ ] Threat model, exposure, compromise impact, and compensating controls exist.
- [ ] Security/platform reviewer is independent from the requester.
- [ ] Expiry, owner, renewal criteria, and elimination path exist.
- [ ] Does not rely on custom annotations assuming admission enforcement will be bypassed.
- [ ] Requests for `SYS_ADMIN`, host namespaces, sensitive devices, or `privileged` routed through appropriate architectural review rather than self-approved.

### On deployment

- [ ] Config is version-controlled, reviewed, tested, and applied via audited pipelines.
- [ ] Live admission/policy enforcement confirmed, not just static YAML checks.
- [ ] Image scanned, provenance/signature verified per policy, and digest pinned.
- [ ] Network scope, service account, host mounts, and runtime security are not widened beyond the record.
- [ ] Verified `CapEff`, `CapBnd`, `NoNewPrivs`, seccomp/LSM, and event monitoring on target nodes.
- [ ] Rollback, logs/audits, and on-call responder ready.

### On expiration or incident

- [ ] Pre-expiry alerts and accountable reviewer assigned.
- [ ] Privileges removed when unneeded; redeployed and verified across all related replicas/Jobs/sidecars.
- [ ] If abuse indicators arise, runbook covers containment, evidence preservation, and credential revocation.
- [ ] Post-incident, policy tests, threat model, and operational lessons are updated.

## 19. References

Cross-check workflows against official documentation and deployed platform versions:

1. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, capabilities, host namespaces, seccomp, and privilege escalation.
2. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): capability add/drop, user, seccomp, AppArmor, and security context.
3. [Kubernetes — Restrict a Container's Syscalls with Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): `RuntimeDefault`, `Localhost`, behavior, and seccomp limits.
4. [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): choices and trade-offs across seccomp, AppArmor/SELinux, and sandboxes.
5. [Docker — Running containers](https://docs.docker.com/engine/containers/run/): `--cap-add`, `--cap-drop`, `--privileged`, and device privileges.
6. [Docker — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): security-opt flags and runtime limits.
7. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): semantics and scope of Linux capabilities.
8. [Linux kernel documentation — Seccomp BPF](https://docs.kernel.org/userspace-api/seccomp_filter.html): system call filtering and security caveats.

## 20. Summary

A security exception is not a free pass to switch off defense layers. It is a **scoped, evidenced, time-bound governance decision** balancing operational needs against shared kernel and resource risks.

The workflow to remember is: **reproduce error → pinpoint denying layer → seek zero-privilege fix → pick smallest privilege delta → threat model and approve → deploy with audit → verify live privileges → monitor → revoke or reassess at expiry**.

A mature DevSecOps container security program knows more than how to add `NET_BIND_SERVICE`, author seccomp profiles, or tune AppArmor/SELinux. It also knows **when to say no, who holds approval authority, how to prevent exception abuse, and how to prove privileges were removed** once the need ends.
