# Init Containers, Sidecars, and Ephemeral Containers

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Pod Protection  
> **Lesson:** Init Containers, Sidecars, and Ephemeral Containers  
> **Scope:** Kubernetes Linux Pods, container lifecycles, trust boundaries, Pod Security, RBAC, supply chain, verification, and incident handling.
>
> **Opening Scenario:** A Pod's main app is built from a minimal image, runs non-root, is signed, and scanned for vulnerabilities. Yet its init container downloads a config script from the Internet and copies it into a shared volume; its log-collecting sidecar has write access to that volume; and when an outage hits, an engineer uses `kubectl debug` to inject an ephemeral container packed with tools. None of the three are main application code, yet all three can alter the Pod's security posture and blast radius.

## 1. Learning Objectives, Context, and Practice Rules

This topic sits within **DEVSECOPS_CONTAINER_SECURITY**: protecting containers across build, distribution, and runtime—from images/SBOMs/CVEs, registries, and secrets to Linux privileges, Pod policies, monitoring, and incident response. The aim is not merely memorizing three container names, but **knowing who runs when, under what privileges, accessing which data, and what each can do to the rest of the Pod**.

After this lesson, learners can:

1. Distinguish regular init containers, traditional app-container sidecars, native/restartable sidecars, and ephemeral containers.
2. Describe `Pending`, `Initialized`, `ContainersReady`, `Ready`, restarts, and termination relative to each type.
3. Explain why **regular init containers must run to completion**, whereas **native sidecars only need to reach the started condition** before subsequent init/app containers proceed.
4. Understand that `initContainers[*].restartPolicy: Always` is native sidecar syntax, distinct from Pod-level `restartPolicy: Always`.
5. Explain how app-container sidecars and native sidecars differ in Job completion, probes, and startup/shutdown ordering.
6. Interpret `status.initContainerStatuses`, `containerStatuses`, `ephemeralContainerStatuses`, `kubectl describe`, Events, and logs without misattributing root causes.
7. Restrict each container's privileges via `securityContext`, capabilities, seccomp, AppArmor/SELinux, non-root, mounts, and ServiceAccounts.
8. Identify risk paths across Pod localhost, network namespaces, shared volumes, Secret mounts, and projected tokens.
9. Recognize `pods/ephemeralcontainers` as a **distinct security-sensitive API subresource**, never equivalent to ordinary `exec` or `patch pods`.
10. Evaluate the impact of Pod Security Standards/Admission, custom admission webhooks, and image verification across all three types.
11. Calculate resource requests/limits and node pressure across regular init, native sidecars, and ephemeral debugging.
12. Design break-glass principles, auditing, time limits, and post-debug evidence collection.
13. Complete eight safe labs with expected/actual tables and negative controls.
14. Build CI/admission/runtime checklists preventing "hardened main container while helper container opens an attack path."

**Safety Rules:** All read-only `kubectl` commands run only against authorized contexts/namespaces. Labs adding Pods/ephemeral containers must run on a **dedicated test cluster** with owner approval; never target production, open privileged mode/escapes, or read real Secret values/tokens. Images under `registry.example.invalid` and angle-bracket digests are review placeholders—**do not run directly**. Without a lab cluster, follow the tabletop track with synthetic outputs.

## 2. Map of the Four Container Types Inside a Pod

In practice people say "sidecar" loosely, yet Kubernetes supports **two distinct ways to model them**.

| Type | Placement in PodSpec | Execution Lifecycle | Security Characteristics |
|---|---|---|---|
| **Regular init container** | `spec.initContainers[]`, without per-container `restartPolicy: Always` | Runs sequentially until exit 0 before app containers start | Can prepare files/secrets/networking pre-app; failure blocks startup |
| **App-container sidecar (traditional)** | `spec.containers[]` | Runs alongside app; governed by Pod-level restart policy | Shares app lifecycle; can prevent Jobs from completing |
| **Native/restartable sidecar** | `spec.initContainers[]` with `restartPolicy: Always` | Starts in init order and keeps running alongside app | Dedicated startup ordering, probes, and shutdown ordering; special Job completion handling |
| **Ephemeral container** | `spec.ephemeralContainers[]` via API subresource | Injected into an existing Pod for troubleshooting; never auto-restarts | New image/tools appear inside a live Pod; API RBAC/PSA/auditing are critical |

```mermaid
flowchart LR
    CREATE["Pod admitted by API"] --> INIT1["Regular init: prepare, exit 0"]
    INIT1 --> SIDE["Native sidecar: restartPolicy Always, started"]
    SIDE --> INIT2["Next regular init, exit 0"]
    INIT2 --> APP["App containers run"]
    SIDE -.-> APP
    APP --> RUN["Pod operating"]
    RUN --> DEBUG["Optional: ephemeral debug container via API subresource"]
    RUN --> STOP["Pod termination"]
    STOP --> APPSTOP["Stop app first"]
    APPSTOP --> SIDESTOP["Stop native sidecars in reverse order"]
```

This diagram shows a **mixed scenario**; not every Pod has all types. The second init starts only after the sidecar reaches `started`; the sidecar need not exit. Ephemeral containers are never added by default scheduling, appearing only via an authorized debug call.

### 2.1. Three Questions to Avoid Confusion

- **Preparing something once?** Usually a regular init container—finishes its job and exits.
- **Continuously supporting the app?** A sidecar; native sidecars fit best when ordering or Job termination matters.
- **Observing an already-running Pod?** Often an ephemeral container via `kubectl debug` when `exec` is unavailable or extra diagnostic tools are needed.

### 2.2. "Separate Container" Does Not Create a Separate NetworkPolicy

Containers in the same Pod normally **share the Pod network namespace, IP, localhost, and ports**, and can mount the same volumes. A sidecar's `127.0.0.1` is the Pod's localhost, not an isolated "sidecar localhost." Containers retain separate root filesystems; process visibility across siblings depends on `shareProcessNamespace` or `--target` runtime support.

## 3. Regular Init Container Lifecycle

### 3.1. Sequential Order and Exit Codes

Kubelet runs regular init containers in the exact order listed in `spec.initContainers`. Init 1 must exit successfully before init 2 starts; all regular init containers must complete before kubelet launches app containers.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-order-review
  namespace: security-lab
spec:
  restartPolicy: Always
  initContainers:
    - name: prepare-config
      image: registry.example.invalid/lab/prepare@sha256:<APPROVED_DIGEST>
      command: ["/app/prepare", "--output", "/work/config.json"]
      volumeMounts:
        - name: work
          mountPath: /work
    - name: validate-config
      image: registry.example.invalid/lab/validator@sha256:<APPROVED_DIGEST2>
      command: ["/app/validate", "/work/config.json"]
      volumeMounts:
        - name: work
          mountPath: /work
          readOnly: true
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST3>
      volumeMounts:
        - name: work
          mountPath: /run/app
          readOnly: true
  volumes:
    - name: work
      emptyDir: {}
```

This is a **design manifest**, not directly runnable. It illustrates one-way data flow through `emptyDir` from init to app. The app image needs no shell; binaries/volumes must exist with matching permissions.

### 3.2. What Can Init Do While the App Is Not Running Yet?

The main application is not running during the regular init phase. Init can contact external endpoints over the Pod network once the sandbox network is up, read ConfigMaps/Secrets mounted to it, write into shared volumes, or check dependencies. **Never expect init to send RPCs to an app container that has not started yet.**

### 3.3. When Init Fails

Kubelet retries according to Pod restart semantics. With `restartPolicy: Always`, a failing regular init generally retries with `OnFailure`-like backoff; with Pod `restartPolicy: Never`, init failure causes the Pod to fail instead of restarting endlessly. Image pull, volume mount, permission, and non-zero exit errors must be separated before blaming "an app bug."

### 3.4. What Is Unsupported on Regular Init Containers?

Per Kubernetes documentation, **regular init containers** do not support `lifecycle` hooks or `livenessProbe`/`readinessProbe`/`startupProbe`; probe controls apply to native sidecars (restartable init) and app containers depending on fields. Do not paste a full app container spec into a regular init expecting kubelet to honor all fields.

### 3.5. Init Completed ≠ Safe Input Data

A successful init proves only that its command returned exit 0—it **does not prove** downloaded binaries were signed, configs weren't tampered with, or scripts lacked malware. Because init runs before the app and holds write access to shared volumes, a supply-chain compromise in init can plant data or executables trusted by the app.

## 4. Regular Init: Valid Security Cases and Limitations

### 4.1. Legitimate Use Cases

- Validating pre-provisioned configuration files before app startup.
- Running schema/migrations **only with proper ownership, transactional safety, and locking**.
- Preparing certificates/configs via managed volumes.
- Copying assets from a **signed/digest-pinned image** into a shared volume under a read-only consumer model.
- Checking network dependencies with bounded timeouts and backoff.
- Setting ownership on an authorized path, avoiding overly privileged root init when alternatives exist.

### 4.2. Anti-Patterns

- `curl https://unknown.site/install.sh | sh` in init: mutable source, no checksum/signature, executing unverified remote code outside release artifacts.
- Root init with `CAP_SYS_ADMIN` or `privileged`/`hostPath` chowning arbitrary host files.
- Mounting a Secret in init only to echo its value into logs.
- Writing `/work/launcher` binary for the app to execute directly without provenance checks.
- Swapping init image to mutable tag `latest` bypassing release approval.
- Retrying an external dependency infinitely, causing Pod startup storms or tripping API rate limits.
- Passing a Kubernetes admin token into init "to bootstrap" when a ConfigMap suffices.
- Writing init-generated credentials into a world-readable `emptyDir` without rotation.

### 4.3. Cross-Phase Supply-Chain Impact

```mermaid
flowchart LR
    SOURCE["Init image or remote config source"] --> INIT["Init process"]
    INIT --> VOLUME["Shared writable volume"]
    VOLUME --> APP["Main app read/exec"]
    INIT --> SECRET["Secret / SA token mounted in init"]
    SECRET --> API["Kubernetes / cloud APIs if granted"]
    APP --> RISK["Runtime behavior and tenant data"]
```

If init **writes files that the app later executes**, init's write access equals ability to tamper with the app's code path. A read-only mount on the app container does not protect against a prior writer. Thus, the trust level of an init image/signer can matter **just as much as the main image**.

### 4.4. Control Privileges per Container, Never Infer from Names

```yaml
# Pod/container fragment for least-privilege init:
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: validate
      image: registry.example.invalid/lab/validator@sha256:<DIGEST>
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This snippet assumes the image works non-root and volumes permit UID 10001. If an init container genuinely requires extra privileges, prove the threat model, issue a narrow exception with owner/TTL, and plan a non-root redesign; **never mark the whole Pod privileged as a shortcut**.

## 5. Pod Lifecycle, Init Conditions, and Observability

### 5.1. Status Fields

Kubernetes typically exposes:

- `.status.phase`: `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown`.
- `.status.conditions[]`: e.g., `Initialized`, `ContainersReady`, `Ready`, `PodScheduled`, per features/version.
- `.status.initContainerStatuses[]`: state/lastState/restartCount for regular init and native sidecars declared in `initContainers`.
- `.status.containerStatuses[]`: app containers.
- `.status.ephemeralContainerStatuses[]`: injected debug containers.
- `kubectl describe pod`: Events, waiting reasons, container states, mounts, and node.

### 5.2. Init `Waiting` Is Not an App CrashLoop

```text
Name: init-order-review
Status: Pending
Init Containers:
  prepare-config:
    State: Waiting
    Reason: CrashLoopBackOff
    Last State: Terminated
    Exit Code: 1
Containers:
  api:
    State: Waiting
    Reason: PodInitializing
```

This is **synthetic output**. When a regular init enters CrashLoop, the app has not started yet, so triage `prepare-config`'s image, command, and permissions first. Tweaking the app's readiness probe cannot rescue a failing init container.

### 5.3. Properly Scoped Read Commands

```bash
# READ-ONLY in an approved namespace/cluster.
kubectl config current-context
kubectl -n security-lab get pod init-order-review -o wide
kubectl -n security-lab describe pod init-order-review
kubectl -n security-lab logs pod/init-order-review -c prepare-config
kubectl -n security-lab logs pod/init-order-review -c prepare-config --previous
```

`--previous` works only when the runtime retains the prior container instance. Logs may contain credentials/PII inadvertently written by apps; avoid pasting raw output into shared channels or unauthorized stores.

### 5.4. Init Restarts Are Not Guaranteed Single-Run

When a Pod is recreated or under certain sandbox/node failures, regular init containers run again. Design DB migrations and remote side effects for **idempotency, locks, transactions, and timeouts**. Never skip replay safety assuming "init runs only once ever."

## 6. Traditional Sidecars vs. Native Sidecars: Two Distinct Models

### 6.1. Sidecars Under `containers[]`

Prior to native sidecars, a sidecar was simply another app container:

```yaml
spec:
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST1>
    - name: log-shipper
      image: registry.example.invalid/lab/log@sha256:<DIGEST2>
```

Pros: runs concurrently, works on older Kubernetes versions, supports per-container probes and securityContext. Cons: lacks built-in **init ordering/termination** guarantees. For Jobs, an endlessly running log shipper can block Job Pod completion, forcing custom stop-signaling scripts or switching to native sidecars.

### 6.2. Native Sidecars Under `initContainers[]`

Kubernetes **SidecarContainers reached stable in v1.33**, introduced in v1.28 and enabled by default from v1.29 in supporting environments. Syntax:

```yaml
spec:
  initContainers:
    - name: log-shipper
      image: registry.example.invalid/lab/log@sha256:<DIGEST>
      restartPolicy: Always
```

This is a **per-init-container restart policy**. Kubelet starts the sidecar during the init sequence, yet keeps it running throughout the app's lifetime instead of waiting for exit 0. Never confuse Pod-level `spec.restartPolicy` with this field.

### 6.3. Native Sidecars Can Have Probes

Unlike regular init containers, native sidecars support `startupProbe`, `livenessProbe`, and `readinessProbe`. `startupProbe` can gate subsequent init containers. A native sidecar's `readinessProbe` factors into overall Pod readiness; a NotReady logging sidecar could pull the app out of Service endpoints even while the app process is healthy, so align probes with genuine dependencies.

### 6.4. Feature Availability and Version

Never deploy native sidecar specs onto legacy clusters assuming the API server accepts them or honors their semantics. Check server version and feature support before rollout. Even on modern clusters, read version-matched docs because "latest" docs may describe behavior absent from your cluster.

### 6.5. Updating a Native Sidecar Image Is Not Identical to a Pod Rollout

Kubernetes docs note that changing a sidecar's image can trigger a container restart rather than a full Pod recreation on supported update paths; with Deployment spec template edits, controllers can still roll out new Pods per reconciliation semantics. **Never rely on "changing a sidecar image won't restart the Pod" to assume a Deployment won't roll out**; verify the exact resource type and update path.

## 7. Native Sidecars: Startup Ordering, Readiness, and Shutdown

### 7.1. `started` Does Not Automatically Equal "Business Ready"

Kubelet marks a native sidecar `started=true` once the process runs (if no `startupProbe` is defined) or once `startupProbe` succeeds. Only then can the next init container run. Yet a TCP proxy sidecar with a live process whose TLS certs haven't loaded or upstream rules aren't synced might pass `started` before being truly ready.

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant S as Native sidecar
    participant I as Next regular init
    participant A as App
    K->>S: Start restartable init
    S-->>K: startupProbe OK / started true
    K->>I: Start next regular init
    I-->>K: Exit 0
    K->>A: Start app
    Note over S,A: Sidecar continues alongside app
    A-->>K: App terminated or Pod deletion
    K->>A: Complete app shutdown
    K->>S: Stop sidecar later
```

Understand that `startupProbe` verifies **one specific technical condition**, not every sidecar dependency unconditionally. A native sidecar can also crash/restart post-startup independently of the app; the app must handle reconnects.

### 7.2. Shutdown Order

During Pod termination, kubelet delays stopping native sidecars until app containers exit. Sidecars then shut down in **reverse order** of their Pod spec declaration. This suits log-forwarders or service proxies serving the app until its final moment, yet if the app consumes the entire grace period, sidecars may receive `SIGTERM`/`SIGKILL` without time to flush.

### 7.3. Invariants to Verify

- Sidecar `startupProbe` tests real readiness dependencies, not merely process existence.
- App readiness reflects actual business availability.
- Termination grace period covers app drain plus sidecar flush (within system limits).
- Logs include timestamps and buffering/at-least-once delivery where required.
- No Secrets stored in sidecar crash dumps or flush queues.
- Sidecar restarts do not cause the app to assume network dependencies never drop.

## 8. Jobs with Native Sidecars: Avoiding Infinite `Running` State

### 8.1. The Problem with Traditional Sidecars

```text
Job Pod:
  main batch process exits 0 at T1
  log-shipper under containers[] keeps running forever

Result:
  Job completion may be delayed because a regular app container remains running.
```

When a sidecar is declared as a **regular app container**, the Pod has no built-in way to know the log shipper is a helper that should stop after the main container. Teams must either build custom shutdown signaling/process management or switch to native sidecars on compatible clusters.

### 8.2. How Native Sidecars Handle It

With `initContainers[*].restartPolicy: Always`, Kubernetes lets the Job complete once the **main container finishes successfully**, even while the sidecar winds down in shutdown. Kubelet stops native sidecars per lifecycle, so logging/proxy helpers do not hang the Job indefinitely.

### 8.3. Illustrative Job Manifest

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sidecar-job-review
  namespace: security-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      initContainers:
        - name: ship-logs
          image: registry.example.invalid/lab/log-shipper@sha256:<APPROVED_DIGEST1>
          restartPolicy: Always
          volumeMounts:
            - name: logs
              mountPath: /var/log/app
              readOnly: true
      containers:
        - name: worker
          image: registry.example.invalid/lab/worker@sha256:<APPROVED_DIGEST2>
          volumeMounts:
            - name: logs
              mountPath: /var/log/app
      volumes:
        - name: logs
          emptyDir: {}
```

This manifest cannot run as-is due to placeholders and missing hardening/command details. Ensure the log-shipper can start cleanly before log files exist; if it exits or crashes repeatedly, triage native sidecar startup/probes.

### 8.4. Job Completion Differs from Data Durability

Job `Complete` does not prove all logs shipped, transactions committed, or metrics flushed. Use acknowledgments, buffering, deadlines, and retries. Never stretch grace periods indefinitely just because a log shipper risks dropping records; define clear SLOs and retention.

## 9. CPU/Memory Requests: Init and Sidecars Are Counted Differently

### 9.1. Why Must the Scheduler Calculate Accurately?

Regular init containers run sequentially, whereas an already-started native sidecar **continues consuming resources** while subsequent regular init containers and app containers run. `kube-scheduler` must know peak resource demand across **all phases** to fit Pods onto nodes, enforce ResourceQuotas, and configure Pod cgroups accurately. Taking only `max(init requests)` or summing app requests while ignoring sidecars underestimates phase combinations.

### 9.2. Conceptual Formula

Per Kubernetes *Effective Pod requests and limits*, for each resource (CPU or memory):

- **Init phase:** evaluate each regular init step sequentially plus the **sum of all native sidecars already started up to that point**. Find the peak across init steps.
- **App phase:** sum requests of **all app containers + all running native sidecars**.
- **Pod effective request:** the maximum across those two phases, plus Pod overhead if defined by a RuntimeClass and applicable Pod-level resource features per version.

Simplified conceptual expression (not a replacement for Kubernetes' own calculation):

\[
R_{\text{Pod}} \approx \max\left(R_{\text{init,max concurrent}},\;\sum R_{\text{app}}+\sum R_{\text{native sidecars}}\right)+R_{\text{overhead}}
\]

Resource limits, Pod-level resource definitions, QoS status, and kubelet enforcement have version-specific details; use the formula as a mental model rather than reimplementing the scheduler.

### 9.3. CPU Calculation Example

```text
Order:
  init-a (regular): 500m CPU
  sidecar-log (restartPolicy Always): 100m CPU
  init-b (regular): 750m CPU
  app-api: 400m CPU
  app-metrics: 100m CPU

Peak during initialization:
  init-a -> 500m
  sidecar-log + init-b -> 100m + 750m = 850m

App phase:
  sidecar-log + app-api + app-metrics -> 100m + 400m + 100m = 600m

Effective CPU request (ignoring Pod overhead):
  max(850m, 600m) = 850m
```

If `sidecar-log` moves **ahead of `init-a`**, the `init-a` step requires 600m; the overall peak remains unchanged here, yet in other orderings effective requests change. Size using **real container specs** and exact cluster version rules.

### 9.4. Ephemeral Containers Have No `resources` Declarations

Kubernetes does not allow configuring resource requests/limits directly on ephemeral containers because Pod scheduling allocation cannot be altered when attaching a debug container. Consequently, they **have no separate scheduling reservation** and add real CPU/memory pressure to the Pod/node during debugging. This does not mean debug processes escape cgroup/node constraints; effective cgroup behavior depends on runtime/kernel and Pod QoS. **Never treat debug images as "free CPU/memory."**

### 9.5. Inspection Commands

```bash
# READ-ONLY; object may not exist in your cluster.
kubectl -n security-lab get pod sidecar-job-review -o jsonpath='{.spec.initContainers[*].resources}'
kubectl -n security-lab get pod sidecar-job-review -o jsonpath='{.spec.containers[*].resources}'
kubectl -n security-lab describe pod sidecar-job-review
```

`kubectl top pod --containers` requires Metrics Server and may lag or omit ephemeral/native sidecar breakdowns depending on version/collector. Never skip resource requests based on one snapshot metric.

## 10. Sidecar Security: Shared Network, Shared Volumes, and Pod Identity

### 10.1. Sidecars Sit Inside the Pod Trust Boundary

```mermaid
flowchart TD
    APP["App process / business data"] --> LOOP["Pod localhost/network namespace"]
    SIDE["Sidecar process"] --> LOOP
    APP --> VOL["Shared emptyDir/PVC if mounted"]
    SIDE --> VOL
    POD["Pod ServiceAccount identity"] --> APP
    POD --> SIDE
    SIDE --> OUT["External log/proxy/telemetry endpoint"]
    APP --> OUT
```

This diagram depicts **potential paths**, not a claim that all Pods mount tokens everywhere or share every volume. Always verify `volumeMounts`, `serviceAccountName`, `automountServiceAccountToken`, and effective permissions.

### 10.2. Common Risk Paths

1. **Loopback APIs:** App binds `127.0.0.1:8080` thinking it is "private," yet a sidecar in the same Pod can reach it.
2. **Shared log paths:** Sidecar reads/edits log or metadata files holding credentials; app reading shared data can suffer tampering.
3. **Envoy/mesh proxies:** Sidecars can inspect/route traffic depending on TLS termination and proxy config; huge trust root.
4. **Projected ServiceAccount tokens:** When auto-mounted, sidecars can use the Pod's Kubernetes API identity; restrict RBAC.
5. **Asymmetric volume mounts:** App mounting readOnly does not stop another sidecar from altering the source.
6. **Node privileges:** Privileged logging agents/`hostPath` turn a sidecar RCE into a node-level incident.
7. **Resource starvation:** Sidecars exhausting CPU/memory/FDs/disk degrade app availability.
8. **Image trust mismatch:** Main image is signed while a sidecar pulls from another registry with a mutable tag.

### 10.3. NetworkPolicy Cannot Separate Siblings in the Same Pod

Standard NetworkPolicies select Pod endpoints and do not isolate containers sharing a Pod network namespace. If a sidecar is untrusted, **do not co-locate it in the same Pod** expecting NetworkPolicy to block localhost; use a separate service, controlled node agent, or proper isolation instead.

### 10.4. Scope Mounts per Container

```yaml
# Snippet showing volumes + mounts only:
volumes:
  - name: logs
    emptyDir: {}
containers:
  - name: app
    volumeMounts:
      - name: logs
        mountPath: /var/log/app
  - name: log-viewer
    volumeMounts:
      - name: logs
        mountPath: /var/log/app
        readOnly: true
```

If a sidecar only **reads logs**, mount it `readOnly` and avoid exposing the full rootfs. Even then, files in the shared volume can still be modified by the app while the sidecar reads; tampering protection requires integrity checks or remote append-only collection designs.

### 10.5. Sidecar Injection in Mesh/Observability

Mutating admission webhooks can inject sidecars automatically into Pods in live clusters. This is a **privileged PodSpec mutation path** requiring auditing:

- Who owns the webhook, CA bundle, and match rules?
- Are injected sidecar image digests and signers verified?
- Do injected sidecars add host mounts, capabilities, or ServiceAccount token exposure?
- Does injecting into Jobs or critical namespaces break startup/readiness?
- Are opt-in/opt-out policies governed and reversible?
- What security/availability risks arise from webhook fail-open vs. fail-closed?

## 11. Ephemeral Containers: Diagnostic Tooling, Not Normal Workloads

### 11.1. When Are They Useful?

Ephemeral containers address situations where:

- Production images are **distroless/scratch**, lacking shells, `ps`, `ss`, or `tcpdump`.
- An app container crashes rapidly, preventing `kubectl exec`.
- Live observation of a running Pod is required without rebuilding/restarting the app image.
- Temporary diagnostic tools are needed without modifying declared workload templates.

**Ephemeral containers reached stable in Kubernetes v1.25**; verify cluster version/runtime support and admission permissions.

### 11.2. Never Use Them for Application Features

Ephemeral containers **lack app-container lifecycle guarantees and resource declarations**, never auto-restart, and forbid standard app probes/ports. Never use them to run persistent log collectors, secret renewers, sidecar proxies, or real services.

### 11.3. Once Added, Individual Entries Cannot Be Edited or Removed Arbitrarily

Ephemeral containers are appended to a Pod's `spec.ephemeralContainers` via subresource. Once added, an ephemeral container cannot be edited or deleted individually like a standard container list; when debugging finishes, **the container exits yet its record remains on the Pod** until the Pod is deleted/replaced per lifecycle. Never try to `kubectl patch pod` to scrub an old entry.

### 11.4. Static Pods Are an Exception

Kubernetes does not support injecting ephemeral containers into static Pods via this mechanism. When troubleshooting control-plane static Pods, do not spawn a host-namespace debug Pod as a bypass without dedicated authorization/IR procedures.

### 11.5. A Live Pod's Trust Surface Changes

```mermaid
flowchart LR
    BEFORE["Running app Pod: approved images"] --> REQUEST["User calls pods/ephemeralcontainers"]
    REQUEST --> AUTH["RBAC + PSA/admission checks"]
    AUTH --> DEBUG["New debug image and process in existing Pod"]
    DEBUG --> PODNET["Pod localhost / network"]
    DEBUG --> PID["Optional target process namespace"]
    DEBUG --> MOUNTS["Explicit debug mounts / credential exposure"]
    DEBUG --> NODE["CPU/memory pressure and audit evidence"]
```

A debug image carrying broader tools than a distroless app expands the attack surface even without altering the main image. Anyone authorized to debug a sensitive Pod gains a **potential path to observe sensitive data** depending on permissions/namespace sharing, so manage it like sensitive production access.

## 12. Fields Incompatible with Ephemeral Containers

### 12.1. Why Are They Restricted?

Kubernetes injects ephemeral containers into an **already-scheduled Pod**. Resource reservations, Service endpoints, container probes, and primary lifecycle hooks are not meant to mutate dynamically like regular app containers. Hence the API restricts fields strictly to debugging needs.

### 12.2. Field Matrix

| Field / Behavior | Ephemeral Container? | Meaning |
|---|---|---|
| `image`, `command`/`args` | Supported per API spec | Selects debug artifact and diagnostic command |
| `targetContainerName` | Supported per runtime support | Attempts to join target container's process namespace |
| `securityContext` | Supported, subject to policy/field limits | Does not grant automatic admin rights |
| `env` | Supported within permitted fields | Must not hold/log arbitrary raw secrets |
| `volumeMounts` | Conditional per API/sandbox | Mount only diagnostic data needed; no host mounts |
| `ports` | **Disallowed** | Do not expose ephemeral containers as service endpoints |
| `resources` | **Disallowed** in ephemeral specs | Debug process cannot alter Pod resource reservations |
| `livenessProbe`/`readinessProbe`/`startupProbe` | **Disallowed** | Debug does not participate in Pod readiness like apps |
| `lifecycle` | Not supported as app lifecycle | Never run long-lived collectors |
| Auto-restart | **No** | Exited container does not restart automatically |
| Direct edit to `pod.spec.ephemeralContainers` | **No** | Must use `pods/ephemeralcontainers` API subresource |
| Static Pods | Unsupported | Requires alternate troubleshooting workflow |

Per Kubernetes *Ephemeral Containers* and API reference, **never invent fields** or paste regular Pod YAML verbatim as an ephemeral patch. Permitted fields may also carry version-specific validation rules; verify actual API validation.

### 12.3. No `ports` Field ≠ Unable to Open a Network Socket

An ephemeral container shares the Pod network namespace and can still open outbound connections or bind listeners from a process (subject to runtime privileges/networking). Banning `ports` blocks `containerPort` metadata only—it is not a firewall preventing processes from binding ports. Never load debug images carrying reverse shells or unauthorized services.

### 12.4. Debug Tools Are Not Cluster-Wide Scanners

`kubectl debug` does not automatically grant NetworkPolicy bypasses, host root, or permission to read unmounted Secrets. Yet any process inside a Pod can send traffic using the Pod's existing routing/identity. Practice exercises inspect only process metadata and dummy endpoints in scope—never scan unauthorized IPs/ports.

## 13. `kubectl debug`: Three Very Different Modes

### 13.1. Attaching an Ephemeral Container to a Pod

```bash
# LAB-ONLY: requires pods/ephemeralcontainers permission; NEVER run in production.
kubectl -n security-lab debug -it pod/demo-app \
  --image=registry.example.invalid/lab/debug@sha256:<DEBUG_DIGEST> \
  --target=app \
  --profile=restricted \
  -- /bin/sh
```

On supporting clusters, this injects an ephemeral container **into the live `demo-app` Pod** and attaches a terminal. The debug image must include `/bin/sh` and a real digest. If `--profile=restricted` conflicts with the image's UID/capabilities or cluster policy, container startup fails; never switch to `sysadmin` just to bypass policy.

### 13.2. Copying a Pod to Debug

`kubectl debug ... --copy-to=<name>` creates a **Pod copy** per specified flags rather than mutating the live Pod. This path requires **`create pods`** permission and subjects the new Pod to admission; copying lets you tweak configuration for isolation/reproduction. Do not confuse Pod copying with ephemeral containers: copying spawns new workloads, pulls images, generates traffic, and can pull Secrets per spec.

```bash
# SYNTAX CHECK ONLY, creates no workload:
kubectl debug --help
```

Flags like `--copy-to`/`--set-image`/`--share-processes` should be checked against your cluster/client version.

### 13.3. Debugging a Node

`kubectl debug node/<node>` can launch a debug Pod with **host namespaces/filesystem access** per documentation, making it a highly sensitive node-level action. **Never execute this on production or unauthorized clusters.** RBAC/PSA/admission must separate node debugging from Pod ephemeral debugging; never treat it as "just a shell."

### 13.4. Profiles: `restricted`, `baseline`, and `sysadmin`

`kubectl debug --profile` picks preset securityContext defaults per scenario:

- `restricted`: fits namespaces/Pods enforcing PSS Restricted when image and UID align.
- `baseline`: matches Baseline, **not equivalent to Restricted**.
- `general`: general profile; requires review.
- `legacy`: legacy compatibility profile, not secure-by-default; Kubernetes docs plan gradual deprecation.
- `netadmin`/`sysadmin`: grants elevated capabilities/privileges; never pick to "fix" RBAC/PSA denials.

Supported profiles vary by `kubectl` version. **Never treat a profile flag name as proof of the entire effective securityContext**; inspect the resulting ephemeral spec and enforced policies.

## 14. `--target`, PID Namespaces, and Process Visibility Limits

### 14.1. What Does `--target=app` Achieve?

When injecting an ephemeral container, `--target` asks the runtime to share the target container's process namespace so you can see the app's processes, particularly when `shareProcessNamespace` is off on the Pod. This requires container runtime support; otherwise the debug process lands in an isolated PID namespace and `ps` hides the app.

### 14.2. Do Not Confuse Seeing a PID with Permission to Inspect Every Process

Even with process visibility, a debug container remains constrained by Linux UID/GID, capabilities, ptrace permissions, LSMs, and `/proc` mount protections. You may list PIDs yet fail to read memory or environment file descriptors depending on privileges. **Never run `cat /proc/<pid>/environ` to read real credentials** in labs.

### 14.3. Three PID Visibility Setups

| Setup | PID View | Limitation |
|---|---|---|
| Default Pod, no shared process | Typically separate PID namespace per container | Ephemeral needs runtime `--target` to see app |
| `shareProcessNamespace: true` | Co-located containers share one Pod process namespace | Does not automatically grant ptrace/process credential access |
| `hostPID: true` | Host PID namespace | Node-level exposure; forbidden by PSS Baseline/Restricted |

### 14.4. Reading Process State Without Touching Secrets

```bash
# LAB-ONLY: inside an authorized ephemeral container.
id
ps -eo pid,ppid,user,comm
grep -E '^(Name|Pid|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/attr/current
```

Commands may be missing from minimal debug images, or kernels/LSMs may differ or deny access. `/proc/self` refers to the running command process itself, **not necessarily app PID 1**. Record tooling and PID scope; never cite this output as proof the sidecar was hardened.

### 14.5. When the App Already Crashed

If the app process is dead, there is no running PID to target; an ephemeral container might still inspect shared mounts, log files, or Pod networking if authorized, yet `--target` cannot resurrect a dead process. Check `kubectl logs --previous` and status/events first rather than injecting a debug container when evidence already exists.

## 15. RBAC: `pods/ephemeralcontainers` Is an Independent Sensitive Permission

### 15.1. Distinguishing API Operations

| Action | Kubernetes API Resource / Subresource | Impact |
|---|---|---|
| View Pod metadata | `get/list pods` | Does not inject processes |
| `kubectl exec` | `pods/exec` | Runs process inside an existing container |
| `kubectl attach` | `pods/attach` | Attaches to an already-running process |
| `kubectl port-forward` | `pods/portforward` | Tunnels network traffic through API to Pod |
| Add ephemeral | `pods/ephemeralcontainers` | **Injects a new container/image/process** into a live Pod |
| Debug via copied Pod | `create pods` | Launches a new workload with modified PodSpec |
| Node debug | Pod creation + host privileges depending on flags | Node-level risk |

Holding `get pods` or `patch pods` **does not automatically grant permission** to add ephemeral containers. Kubernetes documentation notes `pods/ephemeralcontainers` requires explicit grants and is excluded from default user-facing `admin`/`edit` ClusterRoles.

### 15.2. Dedicated Lab Role Example

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ephemeral-debugger-lab
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

This is a **policy example for review**, not a template for granting production debug rights. A Role without a RoleBinding grants nothing. In practice, constrain further via `resourceNames`, namespace bounds, admission policies, approval workflows, token TTLs, and auditing (per exact RBAC semantics). Never grant `create pods` or `pods/exec` if only ephemeral debugging is required.

### 15.3. Checking Own Permissions Without Impersonation

```bash
# READ-ONLY: checks current authenticated principal.
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods/exec
kubectl -n security-lab auth can-i create pods
```

Using `kubectl auth can-i --as=<other-user>` requires appropriate impersonation permissions. Never borrow another user's SA token or escalate to admin privileges just to "verify" someone else's permissions.

### 15.4. Why Is Debug Access Sensitive Data Access?

Ephemeral containers share Pod localhost/network and can reach process metadata, mounts, and data per configuration. On a payments Pod, a debugger could observe sensitive request metadata or process details. Bind authorization to **person, Pod, purpose, time window, approval, and audit**; never grant ephemeral debug rights to all developers in production by default.

## 16. Pod Security Admission: Checking **Every** Container, Including Ephemeral

### 16.1. PSS/PSA Looks Beyond the Main Container

Pod Security Standards `Baseline` and `Restricted` apply constraints across `containers`, `initContainers`, and `ephemeralContainers` for applicable fields—such as `privileged`, `allowPrivilegeEscalation`, capabilities, seccomp, non-root, and host namespaces/mounts. A debug image must never bypass policy just because "it's temporary."

### 16.2. Example Namespace Enforcing Restricted

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

This is a **design example**, do not apply to a live production Namespace. PSA `enforce` rejects violating requests; `warn` warns callers and `audit` logs annotations without blocking. Pin `*-version` per cluster version when deterministic upgrade behavior is needed.

### 16.3. Negative-Test Matrix

| Ephemeral Debug Config | Expected Under Restricted Linux |
|---|---|
| `privileged: true` | Reject |
| `allowPrivilegeEscalation: true` | Reject |
| `capabilities.add: [SYS_ADMIN]` | Reject |
| Fails to drop `ALL` capabilities | Reject unless covered by specific exemptions |
| `seccompProfile.type: Unconfined` | Reject |
| `runAsUser: 0` | Reject |
| `runAsNonRoot: false` or indeterminable | Reject |
| Attempts to set `hostPID: true` on Pod | Invalid update on ordinary running Pod; `hostPID` also violates policy |
| Restricted-compliant fields + UID-compatible image | Potentially admitted, subject to other policies |

Note: `runAsNonRoot` and `seccompProfile` can inherit appropriately from Pod level; never claim **each** ephemeral container must repeat fields if Pod-level satisfies them. Do not let external debug profiles override down to unconfined on a Restricted Pod.

### 16.4. Custom Policies Can Have Blind Spots

Kubernetes docs warn that **some admission webhooks/policies fail to inspect `ephemeralContainers` or its subresource**. Therefore:

- PSA enforces PSS on ephemeral additions.
- Custom signature/securityContext/admission webhooks must match `pods/ephemeralcontainers` updates and inspect `spec.ephemeralContainers`.
- Policies checking only `spec.containers` miss **init/native sidecars** and **ephemeral** containers.
- Runtime verification checks image digests and effective profiles on live Pods, not just Git templates.

### 16.5. PSA Does Not Replace Registry Enforcement

An ephemeral image using a mutable tag or unapproved registry remains a supply-chain risk. PSS Restricted validates Pod security fields only—it **does not verify image signatures/SBOMs/signers**. Enforce separate admission controls covering all container types and registry allowlists.

## 17. Policy-as-Code and Break-Glass for Production Debugging

### 17.1. Layered Control Model

```mermaid
flowchart TD
    DEV["Release pipeline / operator"] --> ARTIFACT["Signed pinned images incl init/sidecars/debug"]
    ARTIFACT --> RBAC["Least-privilege API RBAC"]
    RBAC --> ADMIT["Pod Security Admission + custom policy"]
    ADMIT --> KUBE["Kubelet/runtime enforce seccomp/LSM/caps"]
    KUBE --> AUDIT["Runtime logs, API audit, metadata and drift"]
    AUDIT --> FIX["Incident response / rollback and review"]
```

If CI verifies only the main image while a cluster webhook injects a sidecar, admission/runtime must also verify the injected image. If a webhook inspects `CREATE pods` only while skipping `UPDATE pods/ephemeralcontainers`, debug containers can bypass policy depending on admission setup.

### 17.2. Mandatory Reviewer Questions

- **Who** can add ephemeral containers? Who holds `patch/update pods/ephemeralcontainers` RBAC in which namespaces?
- **When** is it allowed? Only under an incident ticket/on-call window or permanently?
- **Which images** are permitted? Pinned digests, verified signers, SBOM/VEX, and approved registries.
- **Which profile**? Restricted matching the Pod/cluster, never `sysadmin` by default.
- **Which data** is exposed? Mounts, Pod networking, process output, SA tokens, and debug logs.
- **Who reviews audits?** Caller identity, Pod UID, image digest, timestamp, reason.
- **Once finished?** Close the session/container and ensure Pod replacement per remediation plan without randomly deleting production Pods.
- **Rollback mechanism?** Approved image/profile versions and Pod/Job/Deployment recovery plan.

### 17.3. Never Grant Broad ClusterRoleBindings as a Workaround

A developer reporting missing `pods/ephemeralcontainers` in production is never a reason to grant `cluster-admin` or open `pods/*` across namespaces. Instead, grant scoped temporary access via a TTL-bounded, audited approval workflow that revokes post-session, or have authorized ops perform debugging and share **sanitized findings**.

### 17.4. Audit Logs and Content Protection

API audits capture caller, resource/subresource, verb, response, and timestamp; capturing full request bodies can record env vars, paths, image refs, and sensitive parameters. Enforce strict audit policy, retention, and access controls, and never circulate raw `kubectl debug` session transcripts containing credentials.

## 18. Secrets and ServiceAccount Tokens Across All Three Container Types

### 18.1. Grant Secrets Only to Containers That Need Them

Secrets are attached via `secret` volumes, `env.valueFrom.secretKeyRef`, or external secret integrations. They are **not automatically mounted into every container** merely for sharing a Pod, except projected ServiceAccount tokens under automount settings requiring separate inspection. Audit `volumeMounts`/**`env`** across every regular init, native sidecar, app container, and injected ephemeral debug mount.

### 18.2. A Secret in Init Does Not Become Safe Just Because Init Exited

```text
Init sees Secret X -> writes X to /work/config.txt -> exits 0.
App mounts /work.
Sidecar later mounts /work for logs.

Result:
  Even if Secret X volume itself was init-only,
  the copy of X left in /work can remain readable
  by app and sidecar, depending on filesystem permissions.
```

A Secret "materialized" into a file on a shared volume loses the scoping of an init-only Secret mount. Avoid copying secrets unnecessarily; where required, enforce tight file permissions/ownership, rotation, and secure cleanup.

### 18.3. Projected ServiceAccount Tokens

Pods run under `serviceAccountName`; tokens are projected automatically per cluster/Pod/ServiceAccount settings. On many clusters, every container in a Pod can see the default mounted token unless blocked. Injected sidecars or ephemeral containers must be treated as **actors able to exercise the Pod's API identity** if tokens/mounts permit.

```yaml
# Pod-level snippet:
spec:
  serviceAccountName: api-runtime
  automountServiceAccountToken: false
```

Disable automount whenever the app does not call the Kubernetes API. When API calls are required, bind a dedicated ServiceAccount with minimal RBAC, scoped token audiences/expiries, and verify actual projected token distribution. `automountServiceAccountToken: false` **does not revoke RBAC grants**—it only disables automatic token mounting.

### 18.4. Ephemeral Debugging and Sensitive Data

Never assume an ephemeral container automatically mounts all app Secrets; visibility depends on spec/mounts/process namespaces, runtime, and permissions. Still, debugging represents **human and image trust escalation**, since a co-located process can hit Pod localhost and inspect accessible processes/volumes. Never print tokens in `kubectl logs` or paste raw `env` into support tickets.

### 18.5. Decision Table

| Need | Preferred Approach |
|---|---|
| Init needs to verify config integrity | ConfigMap/immutable artifact + signature/checksum, no Secret needed |
| Init needs one-time migration credential | External short-lived identity + least privilege, rotation/approval |
| Sidecar only ships logs | Omit API token; read-only log path |
| Sidecar proxy needs TLS cert | Mount only required cert/key; verify ownership and renewal |
| Ephemeral debug checks health | `ps`/`ss`/sanitized logs, never read raw credentials |
| Operator needs API audit | Request metadata/audit policy, never dump Kubernetes Secrets |

## 19. Shared Volumes, Mount Permissions, and Tampering Paths

### 19.1. Init and App Sharing an `emptyDir`

`emptyDir` lives for the Pod's lifetime; regular init writes files that the app later reads. Separate container rootfs layers do not guarantee integrity of shared-volume files. A compromised init image can plant malicious binaries, configs, or symlinks consumed by the app.

### 19.2. App Read-Only Mounts Do Not Establish Producer Trust

```yaml
volumes:
  - name: work
    emptyDir: {}
initContainers:
  - name: prepare
    volumeMounts:
      - name: work
        mountPath: /output
containers:
  - name: app
    volumeMounts:
      - name: work
        mountPath: /work
        readOnly: true
```

This abridged snippet omits image fields and won't run directly. Ask:

- What does init write? JSON configs, CA bundles, executables, or plugins?
- Is content checksum/signature verified before use?
- What are the file modes, UID ownership, `fsGroup`, and SELinux labels?
- Do other writers share this mount?
- Does the app execute files from the writable volume as code?
- When the Pod recreates, where is data regenerated from?

### 19.3. Symlink/Race Risks

Whenever one process can write a shared filesystem and another reads from it for sensitive actions, check symlink/hardlink attacks, TOCTOU races, permissions, and mount flags. Never use a shared writable directory as an executable/config trust root across unequal trust domains without integrity verification.

### 19.4. PVCs and `hostPath` Differ from `emptyDir`

PVCs outlive Pods via external storage backends. An init running migrations alters persistent data, and sidecars can reach PV data per mounts. `hostPath` exposes worker node paths, risking **Pod boundary escape**; PSS Restricted bans `hostPath`. Even signed images cannot neutralize broad `hostPath` mounts.

### 19.5. Secrets and Filesystem Encryption

Kubernetes Secrets are only base64-encoded in the API, not inherently encrypted. Rely on at-rest encryption/secret-manager policies, token/secret rotation, file permissions, node trust, and log sanitization. An init exiting after using a Secret does not erase it from node storage/caches/backups.

## 20. Supply-Chain Controls Across **All** Container Images

### 20.1. Inventories Must Never Skip Arrays

A scanner reading only `.spec.containers[*].image` misses:

- `.spec.initContainers[*].image`, including native sidecars.
- `.spec.ephemeralContainers[*].image` added post-rollout.
- Sidecars **injected by mutating webhooks** at admission.
- Images inside Job/CronJob Pod templates or custom workload variants.
- Runtime artifacts downloaded by init after startup.

### 20.2. Pin Digests and Verify Signers

```yaml
# Placeholder digest example; replace with real signed and verified digests.
initContainers:
  - name: config-verify
    image: registry.example.invalid/security/verify@sha256:<PINNED_INIT_DIGEST>
  - name: envoy-sidecar
    restartPolicy: Always
    image: registry.example.invalid/mesh/proxy@sha256:<PINNED_SIDECAR_DIGEST>
containers:
  - name: api
    image: registry.example.invalid/app/api@sha256:<PINNED_APP_DIGEST>
```

When adding ephemeral containers, use approved digest-pinned debug images verified for signatures/SBOM/policy—never casually pull `busybox:latest` in production. Signatures verify **the exact signer and digest**, not that the image lacks CVEs or dangerous debugging tools.

### 20.3. Per-Image SBOM/VEX/CVEs

- Init images packing package managers and fetch utilities are often missed in scans because they run briefly.
- Logging/mesh sidecars **live as long as the Pod** and frequently hold network credentials.
- Swiss-army-knife debug images bundle shells, `curl`/`tcpdump`/compilers, broadening the tool attack surface.
- Multi-arch images have an index digest distinct from child manifest digests; verify the actual target platform.
- SBOM/VEX statuses require timestamps, versions, scope, and remediation tracking—never unconditional suppression.
- Registry trust, TLS, RBAC, and pull secrets must be scoped per ServiceAccount/`imagePullSecrets`.

### 20.4. Admission and Runtime Drift

CI signature gates running only at initial manifest generation **are insufficient** when webhooks inject sidecars later or operators add ephemeral containers. Enforce image verification in admission covering both `CREATE` Pods and `UPDATE` `pods/ephemeralcontainers`, backed by live Pod/runtime reconciliation.

### 20.5. Why Does "Debugging Finished" Still Need Provenance?

Ephemeral records and runtime audits persist for the Pod's lifetime. Forensics require recording exact image digests and debug operator identities with timestamps; mutable tags make proving which debug binary ran during an incident nearly impossible.

## 21. Integrated Pod Pattern: Regular Init, Native Sidecar, and App

### 21.1. Goal

Design a Pod for a simple API:

- Regular init prepares a **non-secret** configuration file.
- Native sidecar runs a telemetry/logging process with a startup gate.
- App uses a non-root UID, read-only rootfs, and mounts shared config read-only.
- Pod ServiceAccount token automount disabled.
- All images digest-pinned and verified independently.
- No privileged mode, `hostPath`, `hostPID`/`hostNetwork`, or `hostIPC`.
- Appropriate ResourceQuota/limits and dedicated NetworkPolicy.

### 21.2. Illustrative Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: guarded-api-review
  namespace: security-lab
  labels:
    app: guarded-api
spec:
  serviceAccountName: guarded-api
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 40
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 32Mi
  initContainers:
    - name: prepare-config
      image: registry.example.invalid/lab/prepare@sha256:<INIT_DIGEST>
      command: ["/app/prepare", "--out=/work/app.json"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 300m
          memory: 128Mi

    - name: telemetry-sidecar
      image: registry.example.invalid/lab/telemetry@sha256:<SIDECAR_DIGEST>
      restartPolicy: Always
      command: ["/app/telemetry", "--health=:9090"]
      startupProbe:
        tcpSocket:
          port: 9090
        periodSeconds: 2
        failureThreshold: 15
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi

  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APP_DIGEST>
      command: ["/app/server", "--config=/etc/app/app.json"]
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: work
          mountPath: /etc/app
          readOnly: true
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 200m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
```

**This is a reading/review template, not a ready-to-run production Pod.** Image digests are placeholders, `/app/prepare`/`/app/telemetry`/`/app/server` binaries do not exist here, and real deployment requires verifying volume permissions, valid health endpoints, real namespace/ServiceAccount, and native sidecar policy support. If telemetry needs tokens, external endpoints, or CAs, provision them separately without blindly mounting secrets.

### 21.3. Expected Behavior When Normalized in a Lab Cluster

1. `prepare-config` runs first, exits 0, and writes `/work/app.json`.
2. `telemetry-sidecar` starts, and TCP/9090 `startupProbe` succeeds.
3. `api` starts and reads `/etc/app/app.json` read-only.
4. `telemetry-sidecar` stays active, reported Running in `status.initContainerStatuses`.
5. `api` readiness determines app availability; the sidecar has no `readinessProbe` in this template, so it adds no separate readiness gate.
6. Pod `securityContext` + container overrides satisfy PSA Restricted per Kubernetes version.
7. During Pod termination, `api` stops before the native sidecar per lifecycle design.

### 21.4. Refinement Items to Review

- Evaluate whether `fsGroup` is genuinely needed; it can alter volume permissions.
- Verify `prepare` can write files under UID 10001.
- Confirm whether a TCP-connected `startupProbe` truly proves the telemetry sidecar is functional.
- Verify admin/telemetry port 9090 requires auth or is shielded from unintended Service/Ingress exposure.
- Check whether app config needs checksum/signature integrity validation.
- Verify `emptyDir.sizeLimit` won't be exceeded and cause evictions or failures.
- Decide whether the sidecar needs a `readinessProbe` or if that would needlessly take the app offline if the collector drops.
- Review spec/PSA/RuntimeClass restrictions for future ephemeral debugging.
- Confirm effective max resource calculation across init + sidecar/app phases.

## 22. Anti-Patterns Affecting the Whole Pod

### 22.1. Hardened Main Image Paired with Over-Privileged Helper

```yaml
# ANTI-PATTERN, DO NOT DEPLOY:
initContainers:
  - name: bootstrap-everything
    image: registry.example.invalid/lab/unknown@sha256:<DIGEST>
    securityContext:
      privileged: true
    volumeMounts:
      - name: host-root
        mountPath: /host
volumes:
  - name: host-root
    hostPath:
      path: /
```

An init container exiting quickly does not undo node access exercised while running. A privileged/`hostPath` init introduces node compromise risk **before the main app even starts**. PSS Baseline/Restricted block many such cases.

### 22.2. Unequal-Trust Sidecar Placed in the Same Pod

```text
Main app:
  non-root + signed image + seccomp RuntimeDefault

Injected telemetry sidecar:
  root + hostPath + broad SA API token permissions

Result:
  Main app hardening does not neutralize sidecar privilege.
```

Audit per-container `securityContext`s, admission injections, and actual runtime state; a restricted main app never strips privileges from a co-located sidecar.

### 22.3. Using `--profile=sysadmin` to Bypass `PermissionDenied`

If a debug command returns `Forbidden`, the cause may be missing RBAC, PSA Restricted denial, or custom admission policy; **never pass `--profile=sysadmin`** to bypass controls. Any escalation requires incident approval, bounded scope and duration, and auditing.

### 22.4. Token and Log Leakage

If an init, sidecar, or ephemeral container prints `env`, runs `kubectl get secret -o yaml`, or passes keys in raw command arguments, logs can expose secrets to operators, log aggregators, or third-party support. Never use real secrets in labs; sanitize production logs and rotate credentials upon suspected leakage.

### 22.5. Host Network/Port Metadata Is Not a Firewall

Co-located sidecars and ephemeral containers share the Pod network namespace and can reach the app on localhost or open new sockets; `containerPort` metadata does not restrict bindable ports. NetworkPolicy operates on Pod endpoints and never isolates siblings. Enforce app-level auth and separate Pods when trust boundaries differ.

## 23. Diagnosing Regular Init Failures

### 23.1. Priority Sequence

1. Verify cluster context and Pod Namespace (avoid mistaking production).
2. `kubectl describe pod` and `initContainerStatuses`: inspect Waiting reason.
3. Check Events: `FailedMount`/`ErrImagePull`/`ImagePullBackOff`/`CreateContainerConfigError`/`CrashLoopBackOff`.
4. Verify image digest/signer/registry connectivity/pull Secrets.
5. Verify `command`/`args`, file paths, UID/GID, volume modes, and seccomp/LSM denials.
6. Read logs of the **specific init container**, using `--previous` where applicable.
7. If init calls dependencies, check timeouts, DNS, egress NetworkPolicy, and retry budgets.
8. Reproduce with dummy input in an approved lab rather than editing host firewalls or PSA directly.
9. Fix image/permissions/data preconditions and roll out a versioned Pod spec.
10. Verify positive init exit 0 and negative test ensuring invalid input is rejected as expected.

### 23.2. Symptoms and Preliminary Triage

| Symptom | Source to Check | What Not to Do |
|---|---|---|
| `Init:ImagePullBackOff` | Registry credentials/network/digest | Switch to anonymous untrusted registries |
| `Init:CrashLoopBackOff` | Process exit code, config, permissions | Immediately grant root/privileged |
| `FailedMount` | Secret/ConfigMap/PVC refs, CSI | Substitute `hostPath` |
| `Permission denied` | UID/GID/fsGroup/LSM/RO rootfs | Run `chmod 777` or disable SELinux |
| Init external API timeout | DNS/egress/dependency health | Open cluster-wide Internet egress |
| App `PodInitializing` | Init has not yet completed | Pointlessly tweak app readiness probes |
| Init succeeds yet app config breaks | Integrity/content/volume writes | Skip manifest/signature verification |

### 23.3. Migration and Data Consistency Failures

A DB migration init can rerun on Pod recreation; never assume exactly-once execution. Distinguish "Pod init failed" from "migration committed halfway"; use idempotent schema migrations, proper locks/transactions, and minimal DB privileges—never run manual `DROP`/`ALTER` in production to debug without a change plan.

## 24. Diagnosing Native Sidecar Startup/Readiness and Shutdown

### 24.1. Sidecars Appear in `initContainerStatuses`

Because native sidecars are declared under `initContainers`, their status lives in `status.initContainerStatuses`, **not only `containerStatuses`**. Monitoring queries watching only `.spec.containers` or `.status.containerStatuses` will miss proxy/logging sidecars and alerts.

### 24.2. When `startupProbe` Fails

Kubelet holds back subsequent regular init/app containers until the sidecar reaches `started`. Inspect image, port, `startupProbe` command/cert/config, DNS dependencies, and logs; never turn off Pod probes blindly. Distinguish "process started" from "functionally ready."

### 24.3. When a Sidecar `readinessProbe` Fails

If a native sidecar defines a `readinessProbe`, Pod `Ready` turns false when it fails, pulling the Pod from Service endpoints under standard readiness logic. Should an unavailable log shipper take the API offline? Decide per business requirements and telemetry SLAs rather than blindly copying `readinessProbe` onto every sidecar.

### 24.4. When a Sidecar Restarts Independently

A sidecar with `restartPolicy: Always` can crash and restart while the app keeps running. Applications must tolerate proxy reconnects/retries, DNS/TLS resets, and log queues. Monitoring should track sidecar restart counts and image digests without mislabeling a log-shipper crash as an app outage.

### 24.5. Pod Terminates Before Sidecar Flushes

Check `terminationGracePeriodSeconds`, termination hooks, app shutdown time, reverse sidecar shutdown order, and sink backpressure rather than extending timeouts indefinitely. Log delivery SLOs often demand buffering/acknowledgments, not just shutdown ordering.

## 25. Diagnosing Denied Ephemeral Debugging or Missing Processes

### 25.1. Four Check Layers

```mermaid
flowchart TD
    REQ["kubectl debug request"] --> RBAC{"Authorized pods/ephemeralcontainers?"}
    RBAC -->|"No"| DENY1["RBAC Forbidden: request scoped approval"]
    RBAC -->|"Yes"| PSA{"PSA + custom admission allow?"}
    PSA -->|"No"| DENY2["Review fields, image policy, profile"]
    PSA -->|"Yes"| KUBE{"Kubelet/runtime supports image/target?"}
    KUBE -->|"No"| DENY3["Image pull/runtime/PID target issues"]
    KUBE -->|"Yes"| PROC{"Debug process usable and authorized?"}
    PROC -->|"No"| LIMIT["UID, mounts, tool availability, process visibility"]
    PROC -->|"Yes"| EVID["Sanitized metadata, close session, audit"]
```

### 25.2. `Forbidden` Does Not Automatically Mean PSA

If the API returns `Forbidden: cannot update resource pods/ephemeralcontainers`, that is an RBAC/authz denial; if PSA blocks privileged/profile fields, the error cites PodSecurity rules. Custom webhooks/image policies emit their own messages. Never guess the cause from the word `Forbidden` alone without reading the full response/event.

### 25.3. Debug Container Added Yet `ps` Hides the App

`--target` requires runtime support; the Pod may lack shared PID namespaces, the app may already have exited, or user/process permissions hide it. Check runtime/node versions, `shareProcessNamespace` spec, app status, and debug container status; never enable `hostPID`/privileged just to see production PIDs.

### 25.4. Debug Image Pulls Yet Command Fails

The image may lack `/bin/sh` (distroless debug image), mismatch node CPU architecture, fail on RO rootfs, lack non-root UID permissions, or hit `seccompProfile` syscall blocks. Use pre-tested, hardened debug images rather than grabbing mutable unknown public images for convenience.

### 25.5. Debug Process Exiting Does Not End the Risk

The ephemeral record stays on the Pod and the audit trail must be preserved; if the Pod remains live, another debug session adds yet another entry. Follow IR/change-control Pod replacement and cleanup, never manually patching `ephemeralContainers`; check for residual credentials, logs, or volume writes left by debugging.

## 26. Evidence: Pod Spec, Status, Logs, and Differences Between Them

### 26.1. Read Only Needed Fields

```bash
# READ-ONLY: output should avoid Secret values; PodSpec can hold env literals.
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" | "}{.restartPolicy}{" | "}{.image}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.containers[*]}{.name}{" | "}{.image}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{" | "}{.image}{"\n"}{end}'
```

`jsonpath` syntax depends on `kubectl`, with escaped newline text illustrated. Never print `-o yaml` from production Pods into shared logs if metadata/env literals hold secrets.

### 26.2. Status Arrays

```bash
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" | "}{.state}{" | restart="}{.restartCount}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | restart="}{.restartCount}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.ephemeralContainerStatuses[*]}{.name}{" | "}{.state}{"\n"}{end}'
```

`.state` objects may print JSON-like text or `<no value>` depending on formatting; when precision is needed, query `.state.running.startedAt`/`.state.terminated.exitCode`/`.state.waiting.reason` or run `kubectl describe`. API status alone does not prove syscall profiles are enforced inside the kernel.

### 26.3. Fetching Logs for the Right Container

```bash
# READ-ONLY; logs can be sensitive—never share verbatim externally.
kubectl -n security-lab logs pod/guarded-api-review -c prepare-config
kubectl -n security-lab logs pod/guarded-api-review -c telemetry-sidecar
kubectl -n security-lab logs pod/guarded-api-review -c api
```

When an ephemeral container named `debugger-xyz` exists in the Pod, logs can be fetched with `-c debugger-xyz` while retained, though logs do not capture interactive session commands; pair with API audits and process metadata.

### 26.4. Events Are Hints, Not Final Root Cause

Events can be rate-limited, expire per TTL/retention, and carry partial messages; verify against app logs, admission errors, runtime/cgroup/kernel logs (where authorized), and lab-only network traces. Never blame `CrashLoopBackOff` on a "Kubernetes bug" when `exitCode=1` came from app configuration.

## 27. Observing Native Sidecar Injection and Drift

### 27.1. CI Templates Differ from Live Pods

Git/Helm/Kustomize may declare a single-container Pod while an admission webhook injects a mesh sidecar or init helper. The **observed PodSpec** persisted by the API server after admission differs from source YAML. Compare source templates, admission mutations, live Pod specs, and image digests.

### 27.2. Drift Signals Worth Alerting On

- Native sidecar image tag/digest shifts outside release cycles.
- Sidecar adds `NET_ADMIN` capability or mounts a new Secret.
- Runtime proxy shifts from non-root to root.
- Sidecar `startupProbe` removed, letting the app start before the proxy is ready.
- Log shipper egress destinations change.
- Ephemeral debug container appears on a production Pod without an incident ticket.
- ServiceAccount token automount re-enabled by a chart default.
- `MutatingWebhookConfiguration` expands to match a sensitive namespace.
- Pod ResourceQuota/scheduler effective request shifts due to an injected sidecar.

### 27.3. Rollout-Tied Evidence

```text
Release ID:
Cluster + Kubernetes version:
Namespace / Deployment / Pod UID:
Main image digest:
Regular init image digest(s):
Native sidecar image digest(s):
Injected sidecar source + webhook:
Ephemeral image digest(s) + operator identity:
PSS/PSA mode + version:
SA identity/RBAC:
CNI/NetworkPolicy and mounts:
Resource requests/limits, Pod node:
Positive/negative tests and timestamp:
Exceptions, owner, TTL:
```

### 27.4. Policies Should Handle Drift with Rollback Safety

Admission denials block unsigned images during new rollouts, yet remediating an existing sidecar version should never trigger mass production Pod restarts without SLO/canary planning. Use inventories, risk prioritization, staged policy enforcement, alerts, and approved rollout plans.

## 28. Multi-Tenancy: Helper Containers Can Exceed App Scope

### 28.1. Containers in the Same Pod Can Have Different Trust Levels

An app is authored by team A, a sidecar supplied by vendor B, and an init image managed by platform C. Any compromised image **inside the Pod** shares network access, certain volumes, and potentially ServiceAccount identity; no per-container NetworkPolicy exists to shield the app from a co-located helper. Split into separate Pods or node pools whenever trust boundaries diverge significantly.

### 28.2. Privileged Sidecars and Node Kernels

A `privileged`/`hostPath`/`hostPID` container expands blast radius from the Pod to the node, which may host workloads from other Kubernetes Namespaces. Thus, a Pod pairing a least-privilege main image with a privileged helper **cannot be considered isolated at the main image's level**.

### 28.3. Ephemeral Production Debugging Is Cross-Team Data Access

An SRE granted ephemeral debug rights in the `payments` namespace can enter Pods carrying financial data/process traces even without direct `get secrets` permission. Treat debug RBAC as data-sensitive access requiring approvals, least privilege, auditing, and sanitized output handling.

### 28.4. Additional Limitations

- NetworkPolicy does not block localhost siblings.
- Pod Security Admission checks fields, not application auth, TLS, or secret-manager policies.
- ResourceQuota does not prevent ephemeral debug processes from inducing node pressure.
- Image signatures do not prevent an init container from fetching unverified code at runtime.
- Namespaced Secret volumes do not protect against node compromise.
- Sandboxed runtimes reduce kernel risks yet do not remove SA RBAC or volume sharing.

## 29. Design Rules: Choosing the Right Container Type for Each Need

| Need | Use | Avoid |
|---|---|---|
| Validate config schema pre-startup | Regular init with verified image | Running validation inside a privileged init |
| Prepare static assets then stop | Regular init + shared read-only-at-consumer volume | Dynamic `curl` installs without checksums |
| Proxy must be ready before app | Native sidecar with `startupProbe` | Blocking regular init forever |
| Forward logs throughout app lifetime | Native sidecar or platform logging agent | App sidecar keeping Jobs from reaching `Complete` |
| Helper running alongside app, no ordering/exit dependency | App-container sidecar (if same trust tier) | Bundling untrusted vendor code into Pods carelessly |
| Job needing log shipper until main exits | Native sidecar (cluster-compatible) | Infinite app sidecar lacking stop logic |
| Debug live distroless Pod | Approved ephemeral with `restricted` profile | Rebuilding production app image with bash/curl |
| Debug needing process PID visibility | Ephemeral `--target` where runtime supports | Privileged `hostPID` as a shortcut |
| Long-running debugging with explicit quotas | Separate lab Pod or approved `--copy-to` | Turning ephemeral into a permanent collector |
| Read host node state for IR | Approved node-level tooling under on-call | Developers running `kubectl debug node` freely |

### 29.1. Security Boundary Questions Before Deciding

- Does the helper need to **run before** or **concurrently with** the app?
- Does it genuinely require co-location in the same Pod/localhost?
- Does it need shared volume writes, or just a Service API?
- Does it need a ServiceAccount token, cert, or Secret?
- Which image owns provenance and CVE remediation?
- When the helper crashes, should the app block, restart, or degrade gracefully?
- When the app exits, how long does the helper need to flush?
- Who can alter policies and review audit changes?
- Can the helper be extracted into a managed service with clearer trust boundaries?

## 30. CI/CD and Admission Gates Protecting All Three Types

### 30.1. Pull Request Checks

1. Parse all `spec.initContainers`, `spec.containers`, Pod templates, and debug policies; classify `initContainers[].restartPolicy`.
2. Check pinned digests, approved registries/signers, SBOMs, and vulnerability budgets for all images.
3. Check per-container `securityContext`: non-root, drop ALL, no privilege escalation, seccomp.
4. Check `hostPath`, `hostNetwork`, `hostPID`/`hostIPC`, `volumeMounts`, Secret refs, and SA automount.
5. Verify regular init containers omit unsupported probes/lifecycle fields and native sidecars define sound `startupProbe`s.
6. Compute effective Pod requests/limits across **all phases**, including overhead and version semantics.
7. Flag the Job + infinite regular sidecar anti-pattern.
8. Check egress NetworkPolicies and approved external destinations for init/sidecars.
9. Review webhook injection, SA RBAC, and release owners.
10. Lint PSS against the target policy version with positive/negative tests.

### 30.2. Admission Checks

- Verify artifacts/registries/signatures across app + init + native sidecars, including injected sidecars.
- Apply PSA Restricted/Baseline and custom policies per Namespace.
- Match `pods/ephemeralcontainers` updates to validate debug image, `securityContext`, allowed namespace, and actor.
- Reject unauthorized host privileges/Secret mounts, root debug profiles, and tag mutations.
- Block users from stripping security labels/policy annotations or self-granting ClusterRoleBindings.
- Audit denials while preserving deployment rollout stability and high availability.

### 30.3. Runtime Checks

- Reconcile live Pod images/digests against desired releases.
- Monitor `initContainerStatuses`, `containerStatuses`, and `ephemeralContainerStatuses`.
- Validate sidecar startup/readiness/termination alongside app functionality.
- Verify effective UID/caps/seccomp/LSM, volumes, and token mounts where authorized.
- Monitor resource spikes from ephemeral debuggers/sidecars and disk log growth.
- Monitor API audits for `pods/ephemeralcontainers`, `pods/exec`, and `pods/portforward`.
- Trigger incident response on unauthorized debug images, policy violations, or init tampering.

### 30.4. Preventing Unintended Broad Disruptions

Never enable deny-all across every Namespace without staged `warn`/`audit` rollouts, as legitimate trusted system Pods may need host capabilities. Keep exemptions minimal with owner/change approval, canary in staging, and only then enforce broad policies.

## 31. Lab 1 — Classifying Containers and Reading Pod Status Correctly

### 31.1. Objective

Demonstrate recognizing all four container roles from PodSpec/status **without creating Pods, running exec, or reading Secrets**. Designed for learners holding `get pods` only in a lab namespace or using simulated output.

### 31.2. Assignment

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inspect-roles
  namespace: security-lab
spec:
  initContainers:
    - name: fetch-static
      image: registry.example.invalid/lab/fetch@sha256:<D1>
    - name: proxy
      image: registry.example.invalid/lab/proxy@sha256:<D2>
      restartPolicy: Always
    - name: verify
      image: registry.example.invalid/lab/check@sha256:<D3>
  containers:
    - name: web
      image: registry.example.invalid/lab/web@sha256:<D4>
    - name: metrics-legacy
      image: registry.example.invalid/lab/metrics@sha256:<D5>
```

An incident responder is later authorized to add:

```yaml
# Synthetic status fixture; DO NOT patch Pod by editing this field directly:
ephemeralContainers:
  - name: debugger-xyz
    image: registry.example.invalid/lab/debug@sha256:<D6>
    targetContainerName: web
```

### 31.3. Tasks

1. Classify `fetch-static`, `proxy`, `verify`, `web`, `metrics-legacy`, and `debugger-xyz`.
2. Identify which status array holds `proxy`'s status.
3. Map expected startup order: `fetch-static` → `proxy started` → `verify exit 0` → `web/metrics-legacy`.
4. Explain why `metrics-legacy` could keep a Job from completing even if `web` exits 0.
5. Explain why `debugger-xyz` cannot be added by editing `spec.containers`.
6. Explain why all **six image digests** require supply-chain review.

### 31.4. Read-Only Commands If the Lab Pod Exists

```bash
kubectl config current-context
kubectl -n security-lab get pod inspect-roles -o wide
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" "}{.restartPolicy}{"\n"}{end}'
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{"\n"}{end}'
```

These commands create no resources. Blank `.restartPolicy` on regular init containers is normal; never mistake them for native sidecars.

### 31.5. Answers

| Container | Role | Status Array |
|---|---|---|
| `fetch-static` | Regular init | `initContainerStatuses` |
| `proxy` | Native sidecar | `initContainerStatuses` |
| `verify` | Regular init | `initContainerStatuses` |
| `web` | App | `containerStatuses` |
| `metrics-legacy` | App-style sidecar | `containerStatuses` |
| `debugger-xyz` | Ephemeral | `ephemeralContainerStatuses` |

### 31.6. Passing Criteria

- Correctly identifies all six roles/status arrays and sequencing rules.
- Does not confuse a native sidecar with an app container simply because the process stays alive.
- Records at least three safe evidence fields: Pod UID, image digests, restart counts, Node, timestamps.
- If the cluster returns Forbidden on `get pod`, documents current permissions and uses the tabletop track without requesting elevated privileges.

## 32. Lab 2 — Regular Init Preparing Non-Secret Data Then Stopping

### 32.1. Objective and Setup

Review a regular init design writing a JSON file into `emptyDir`, which the app mounts readOnly. Can be completed purely on paper, or optionally in a **sandbox cluster** under Namespace `security-lab` using real pinned digests and authorized Pod creation permissions. Never use production Secrets or real DB migrations.

### 32.2. Design Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-config-lab
  namespace: security-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: config
      emptyDir:
        sizeLimit: 8Mi
  initContainers:
    - name: write-dummy-config
      image: registry.example.invalid/lab/shell@sha256:<APPROVED_DIGEST>
      command:
        - sh
        - -c
        - 'printf "%s\n" "{\"mode\":\"lab\",\"secret\":false}" > /config/app.json'
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: config
          mountPath: /config
  containers:
    - name: verify-config
      image: registry.example.invalid/lab/shell@sha256:<APPROVED_DIGEST>
      command:
        - sh
        - -c
        - 'test -r /config/app.json && grep -q "mode" /config/app.json'
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
```

**Do not run verbatim:** placeholder digest, image may not exist or match UID/PSA. `sh`/`grep` availability must be verified in the lab image. `printf` writes dummy data without touching Secrets. This manifest demonstrates field/security semantics, not a production workload.

### 32.3. Positive/Negative Tests

| Test | Expected |
|---|---|
| Init has volume write permission and valid binary | Exit 0; app starts |
| App reads `/config/app.json` | Succeeds if file permissions match |
| App attempts write through readOnly mount | Denied/EROFS depending on app action |
| Init command exits 1 | App does not start; Pod fails under `restartPolicy: Never` |
| Remove init `volumeMount` | Init cannot write target path; fails |
| Init writes invalid JSON schema | App validation must fail; never report "PASS just because init exited 0" |
| Init uses unapproved image digest | CI/admission must deny per separate policy |
| Init sets `privileged: true` | PSA Restricted must reject |

### 32.4. Report

```text
Cluster/version and namespace (or tabletop):
Init image digest + signer:
App image digest + signer:
Init exit code / status:
App startup status:
Mount modes and UID/GID:
Dummy config contents (non-secret only):
Positive test:
Negative test:
Observed policy denial (if any):
Cleanup/rollback action if lab created Pod:
```

### 32.5. Passing Criteria

Demonstrates a **one-way data flow** from regular init → shared volume → app, and identifies what init exit 0 fails to prove (provenance, integrity, permissions). Never uses `chmod 777` or `privileged` to bypass permission errors.

## 33. Lab 3 — Native Sidecar `startupProbe` and App Readiness

### 33.1. Problem Statement

An API depends on a TCP/15001 proxy being ready before the app boots. A logging sidecar must also stay alongside the app until the app stops. The team picks a native sidecar over a regular app container.

### 33.2. Snippet to Analyze

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: native-sidecar-lab
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: proxy
      image: registry.example.invalid/lab/proxy@sha256:<APPROVED_DIGEST>
      restartPolicy: Always
      startupProbe:
        tcpSocket:
          port: 15001
        periodSeconds: 2
        failureThreshold: 20
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST2>
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Real image digests, binary configs, image-appropriate `runAsUser`/`runAsGroup`, resource requests, volume mounts, network policies, and test environment are omitted. **Do not apply verbatim.**

### 33.3. Tasks

1. Why doesn't `proxy` inside `spec.initContainers` exit right away? Because of `restartPolicy: Always`.
2. When does the app start? After `proxy` reaches `started` via successful `startupProbe` and any other regular init containers finish.
3. If the TCP listener is open before the proxy loads upstream rules, has `startupProbe` guaranteed business readiness? **Not yet.**
4. If the proxy crashes after the app starts, does the app automatically restart? Not necessarily; design retries/reconnects and appropriate readiness.
5. If a `readinessProbe` is added to `proxy` and FAILS, how is Pod Ready affected? Pod Ready can flip false depending on desired dependency semantics.
6. During Pod shutdown, which stops first? App first, native sidecar afterward per documented ordering.
7. If the sidecar receives `SIGKILL` upon grace period expiration, is its non-zero exit code automatically a security incident? No.
8. If `startupProbe` is copied onto a regular init without `restartPolicy: Always`, is the spec valid? No, per regular init probe restrictions.

### 33.4. Checklist Table

| State | Expected |
|---|---|
| Proxy image pull fails | App does not start |
| Proxy runs yet `startupProbe` fails | Init gate blocks progression |
| `startupProbe` PASSES | Allows next init/app startup |
| API readiness fails | Pod stays NotReady despite live app process |
| Proxy readiness fails (if configured) | Pod readiness can fail |
| Proxy crashes post-app-start | Sidecar restarts per native lifecycle |
| Pod deletion | Graceful app stop, then sidecar reverse order |
| Proxy uses unauthorized image | Admission gate must deny |

### 33.5. Passing Criteria

Learner clearly separates **startup gating / readiness / liveness / termination** by container role, documents three negative cases, and avoids requesting `privileged` or `Unconfined` to make the sidecar start.

## 34. Lab 4 — Jobs with Sidecars: Why Doesn't the Batch Task Complete?

### 34.1. Scenario

A Job finishes a 20-second batch task and exits 0. However, a logging process in the Pod loops forever.

Two designs:

**Design A — app-container sidecar:**

```yaml
# Excerpt:
spec:
  restartPolicy: Never
  containers:
    - name: batch
      image: registry.example.invalid/lab/batch@sha256:<D1>
    - name: log-tailer
      image: registry.example.invalid/lab/log@sha256:<D2>
      command: ["/app/tail-forever"]
```

**Design B — native sidecar:**

```yaml
# Excerpt:
spec:
  restartPolicy: Never
  initContainers:
    - name: log-tailer
      restartPolicy: Always
      image: registry.example.invalid/lab/log@sha256:<D2>
      command: ["/app/tail-forever"]
  containers:
    - name: batch
      image: registry.example.invalid/lab/batch@sha256:<D1>
```

Both snippets omit Pod metadata/Job wrappers and real digests, serving for comparison only.

### 34.2. Prediction Table

| Observation | Design A | Design B |
|---|---|---|
| Log tailer still runs after main exits 0 | Yes | May still run during shutdown |
| Pod/Job `Complete` depends on tailer exiting? | Yes—blocked while app container keeps running | Native sidecar does not block Job completion |
| Startup ordering guaranteed like init? | No | Yes, per native sidecar |
| Logs risk loss if sidecar hits `SIGKILL`? | Yes | Yes |
| Sidecar supports probes? | Yes (as app) | Yes (native sidecar) |
| All images require signing/scanning? | Yes | Yes |
| Resource requests counted in app phase? | Yes | Yes; native also impacts init-phase peak |

### 34.3. Investigation Questions

1. Job `active: 1` lingers unusually long while the batch process exited 0. Which container should you inspect?
2. Does switching from a regular sidecar to a native sidecar fix all log delivery issues? No—buffering/acks/flushing still matter.
3. If the Job runs on a cluster pre-dating `SidecarContainers` support, does Design B work? Must check version/feature support.
4. If the native sidecar fails image pull, does `batch` start? No, because the sidecar never reaches `started`.
5. Does Pod `restartPolicy: Never` prevent the native sidecar from restarting? Native sidecar has its own `restartPolicy: Always` with distinct semantics.
6. Which status array holds the native sidecar's status? `initContainerStatuses`.
7. How does `terminationGracePeriodSeconds` affect behavior? Must accommodate sidecar log flushing.
8. Should you set `activeDeadlineSeconds` to near-infinity as a workaround? No.

### 34.4. Sample Report

```text
Job template type A/B:
Cluster version and SidecarContainers support:
Batch exit code:
Log tailer actual state:
Job condition Complete:
Pod condition/phase:
Termination grace period:
Risk of lost logs:
Positive and negative tests:
Decision and rollback:
```

### 34.5. Passing Criteria

Correctly explains why app-container sidecars keep Jobs from completing, how native sidecars solve the **lifecycle**, and which log-integrity risks remain. Never run test Jobs or push images into production just to verify.

## 35. Lab 5 — Calculating Pod Resources with Regular Init and Native Sidecars

### 35.1. Objective

Avoid relying on the intuition that "init finished so don't count its memory" when native sidecars keep running. Use the resource request table and effective Pod request formula; this lab **creates no workloads**.

### 35.2. Container Assumptions

Order in `initContainers[]` and resources:

```text
1. migrate (regular init):
     CPU=500m, Memory=512Mi
     Must exit 0.

2. proxy (native sidecar):
     CPU=100m, Memory=128Mi
     restartPolicy=Always.

3. verify (regular init):
     CPU=300m, Memory=256Mi
     Runs while proxy remains running.

spec.containers:
  api:     CPU=400m, Memory=384Mi
  metrics: CPU=100m, Memory=128Mi
```

No Pod overhead or Pod-level resource fields assumed.

### 35.3. Calculate Yourself Before Checking Answers

| Phase | Concurrent CPU Needed | Concurrent Memory Needed |
|---|---:|---:|
| migrate | ? | ? |
| proxy + verify | ? | ? |
| app phase proxy + api + metrics | ? | ? |
| Effective Pod request | ? | ? |

### 35.4. Answers

| Phase | CPU | Memory |
|---|---:|---:|
| migrate | 500m | 512Mi |
| proxy + verify | 100m + 300m = 400m | 128Mi + 256Mi = 384Mi |
| app phase | 100m + 400m + 100m = 600m | 128Mi + 384Mi + 128Mi = 640Mi |
| Effective Pod request | max(500,400,600)=**600m** | max(512,384,640)=**640Mi** |

These are resource **requests** under the simplified Kubernetes effective-phase model, not runtime limits or actual usage. Scheduler, quotas, overhead, and Pod-level resources must be verified for your exact Kubernetes version.

### 35.5. Negative Variations

1. If `proxy` increases CPU request from 100m to 500m, app phase CPU reaches **1000m** and init `proxy+verify` peaks at **800m**; effective becomes 1000m—you cannot ignore the proxy.
2. If `migrate` Memory rises to 2048Mi, effective memory becomes 2048Mi even though the app phase uses only 640Mi.
3. If `proxy` moves to the start of `initContainers[]`, `migrate` runs concurrently with `proxy`, shifting the init peak.
4. When adding an ephemeral debug process, can `resources.requests.memory` be set in its spec to reschedule the Pod? **No**, per supported fields.
5. If Pod memory limits are tight and debugging consumes heavy memory, can OOM/node pressure occur? **Yes**, depending on cgroup/runtime—debugging is never free.

### 35.6. Evidence When Authorized on a Lab Cluster

```bash
# READ-ONLY
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.spec.initContainers[*].resources}{"\n"}'
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
kubectl -n security-lab describe pod guarded-api-review
```

**Passing criteria:** accurately calculates both phases, distinguishes requests/limits/usage, and identifies at least one scheduling risk introduced by sidecars.

## 36. Lab 6 — RBAC: Who Can Inject Ephemeral Containers?

### 36.1. Context

Namespace `security-lab` has hypothetical roles:

- `developer`: views Pod and Deployment logs, **cannot** add ephemeral containers.
- `release-bot`: creates/updates Deployments in the namespace, **no** ephemeral debugging.
- `approved-debugger`: narrow access to `pods/ephemeralcontainers` in `security-lab`, ticket-gated.
- `cluster-admin`: broad authority; unsuitable for routine debugging.

### 36.2. Comparing Requests

| Request | Resource | Developer Expected | Approved Debugger Expected |
|---|---|---|---|
| `get pods` | `pods` | ALLOW | ALLOW |
| `get pods/log` | `pods/log` | Possibly ALLOW | Depends on Role |
| `patch pods` | `pods` | Insufficient to add ephemeral | Insufficient per API |
| `patch pods/ephemeralcontainers` | `pods/ephemeralcontainers` | DENY | ALLOW |
| `update pods/ephemeralcontainers` | `pods/ephemeralcontainers` | DENY | ALLOW |
| `create pods` | `pods` | Per project policy | Unneeded for ephemeral |
| `create pods/exec` | `pods/exec` | Per project policy | Not implicitly granted |
| `create pods/portforward` | `pods/portforward` | Per project policy | Not implicitly granted |
| `patch clusterrolebindings` | Cluster-scoped RBAC | DENY | DENY |

Expected outcomes hold only if roles/bindings **contain no extra grants**. Kubernetes RBAC rules are additive: another ClusterRoleBinding could change effective access.

### 36.3. Role Review Fragment

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: approved-debugger
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

A Role object alone grants nobody permissions; it needs a RoleBinding naming explicit subjects, ownership, and time-bound authorization. Never create a cluster-wide ClusterRoleBinding just to handle one incident.

### 36.4. Check Current Permissions (Read-Only)

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i create pods/exec
```

These queries check the **currently logged-in principal**, not hypothetical roles. To audit another ServiceAccount, use authorized impersonation or ask an admin for a sanitized RBAC matrix—never borrow someone else's token.

### 36.5. Safe Negative Test

A user lacking permission can simply **query `auth can-i`** and record the expected DENY. There is no need to actually invoke `kubectl debug` against production to prove lack of permission; even an attempted call hits audit logs and risks altering processes if RBAC is misconfigured.

### 36.6. Report

```text
Cluster/context/namespace:
Current principal:
Intended roles/bindings:
Allowed API verbs:
Denied API verbs:
Need for ephemeral debugging:
Allowed debug image/profiles:
Approval/ticket and expiry:
Audit evidence and owner:
```

**Passing criteria:** clearly distinguishes `pods/ephemeralcontainers` as a separate subresource, never conflates `get pods`/`pods/exec`/`patch pods`, and never grants privileged debug access.

## 37. Lab 7 — Does PSA Restricted and Admission Really Inspect Ephemeral Containers?

### 37.1. Objective

Evaluate admission policies when a user holds valid RBAC yet attempts to inject an unapproved debug image or a `securityContext` violating PSS. Lab is **tabletop by default**—do not inject processes into production Pods.

### 37.2. Hypothetical Namespace

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Hypothetical cluster: Kubernetes supports PSS/PSA; principal holds narrow `update pods/ephemeralcontainers`; namespace is not exempted. A custom image admission webhook checks `spec.containers` and `spec.initContainers` yet **forgot `spec.ephemeralContainers`**.

### 37.3. Debug Configurations to Classify

| Scenario | PSA Restricted Expected | Custom Image Policy Expected If Checking Only Two Arrays |
|---|---|---|
| Non-root, drop ALL, seccomp RuntimeDefault, signed debug image | Can PASS | Skipped if webhook ignores ephemeral |
| `privileged: true` | DENY | Cannot rely on webhook to stop it |
| `allowPrivilegeEscalation: true` | DENY | Blind if field unchecked |
| `capabilities.add: [SYS_ADMIN]` | DENY | Insufficient if webhook checks image only |
| `seccompProfile: Unconfined` | DENY | Unprotected |
| `runAsUser: 0` | DENY | Unprotected |
| Debug image from unauthorized registry, otherwise Restricted | PSS can PASS | **Policy bypass** because custom webhook forgot ephemeral |
| `ports: [{containerPort: 9999}]` | API validation rejects | Extra admission needn't duplicate API check |
| `resources: {requests: {cpu: "1"}}` | API validation rejects | Ephemeral request field unsupported |
| Ephemeral added via `kubectl edit` | Rejected by API update semantics | Must use subresource |
| `kubectl debug --profile=sysadmin` | Normally fails PSS Restricted | Never use as a bypass |

### 37.4. Two Independent Layers

- **PSA/PSS:** checks Pod security constraints, **including ephemeral** on applicable fields.
- **Custom policy/registry verification:** must match `pods/ephemeralcontainers` updates and verify ephemeral **image provenance**, alongside app/init/native sidecars.

A debug container with `runAsNonRoot` and `RuntimeDefault` can still run an untrusted image packed with shells/network tools and access sensitive data within the Pod trust boundary. Passing PSS **is not enough** to call debugging safe.

### 37.5. Write Rule Logic in Pseudocode (Do Not Apply to Production)

```text
ON Pod CREATE:
    CHECK spec.containers[*].image
    CHECK spec.initContainers[*].image
    CHECK every applicable container securityContext

ON pods/ephemeralcontainers UPDATE:
    CHECK newly proposed spec.ephemeralContainers[*].image
    REQUIRE approved digest and signer
    REQUIRE permitted profile/securityContext
    REQUIRE namespace + actor + ticket ownership

IN BOTH:
    DO NOT allow privileged/hostPath/unconfined exceptions by default
    record denial without leaking tokens
```

A real admission webhook receives full object/old state, distinguishing old vs. new entries, subresource match rules, failure/retry modes, and dry-run support. Pseudocode never replaces validating your engine's real schema.

### 37.6. Questions

1. Does `warn: restricted` reject requests? No.
2. Does `enforce: restricted` reject a privileged ephemeral container? Yes, unless exempted and policy applies.
3. Does PSA verify image Cosign signatures? No.
4. What can slip past an admission webhook that omits the subresource match? Debug images/profiles.
5. Why does a signed debug image still need RBAC? Signatures do not govern who is authorized to inject processes.
6. Is `kubectl debug --profile=restricted` proof of kernel enforcement? Not yet—verify effective state.
7. Can a user with `pods/ephemeralcontainers` but without `pods/exec` inject a debug process? Yes, per subresource permissions.
8. What is the risk if the custom webhook fails open? Image policy enforcement can silently drop when the webhook errors.

**Passing criteria:** distinguishes API field validation, RBAC, PSA, custom provenance admission, and runtime kernel enforcement without substituting one layer for all others.

## 38. Lab 8 — Incident Tabletop: Ephemeral Debug Image Exposes Path to Sensitive Data

### 38.1. Context

A production `payments-api` Pod is deployed from a signed main image with:

```text
Main app:
  non-root UID 10001
  read-only rootfs
  seccomp RuntimeDefault
  ServiceAccount payments-runtime (get one ConfigMap only)
  app listener 127.0.0.1:8080 for admin health

Regular init:
  validates configuration and exits 0

Native sidecar:
  log forwarder, read-only access to shared log volume
  no need for Kubernetes API

Ephemeral:
  should only be used during approved incidents
```

During an incident:

```text
09:00 Pod deployment healthy.
09:15 Alert: application returns 500s.
09:20 Operator opens ticket INC-123.
09:25 A user with broad pods/ephemeralcontainers rights attempts debug.
09:26 Custom webhook checks spec.containers only.
09:27 Debug image with mutable tag is added to the running Pod.
09:30 Debug tool accesses localhost health and process metadata.
09:35 An audit event reveals unexpected cluster external egress.
09:40 Security team starts incident triage.
```

This is a **hypothetical scenario**; never execute intrusions, egress scans, or Secret extraction.

### 38.2. Investigation Branching Diagram

```mermaid
flowchart TD
    ALERT["Unauthorized ephemeral debug seen"] --> ACTOR["Identify API user/RBAC/ticket"]
    ACTOR --> IMAGE["Resolve debug image digest + signer"]
    IMAGE --> POD["Inspect Pod network/mounts/SA rights"]
    POD --> LOGS["Audit/debug session + egress metadata"]
    LOGS --> IMPACT{"Any evidence of Secret/data exposure?"}
    IMPACT -->|"Confirmed"| IR["Contain, scope credentials, notify and rotate as needed"]
    IMPACT -->|"Unknown"| INVEST["Preserve evidence and investigate"]
    IMPACT -->|"No"| FIX["Fix policy and authorize future debug paths"]
    IR --> FIX
    INVEST --> FIX
    FIX --> TEST["RBAC, PSA, admission, image and network tests"]
    TEST --> MON["Monitor reoccurrence and close with owner"]
```

### 38.3. Layered Investigation Steps

1. **API:** `user`, `verb`, `resource: pods`, `subresource: ephemeralcontainers`, timestamp, request outcome.
2. **RBAC:** Who granted `patch/update pods/ephemeralcontainers`, under which namespace scope/expiry?
3. **Admission:** Did custom webhooks match the UPDATE subresource; how is failurePolicy/availability configured?
4. **Image trust:** Actual digest, signer, SBOM, vulnerabilities, mutable tag resolution, registry.
5. **Pod process:** Ephemeral `targetContainerName`, process namespace visibility, effective UID/caps/seccomp/LSM.
6. **Shared assets:** Pod localhost endpoints, mounted volumes, projected credentials, external network paths.
7. **Business impact:** Any evidence of reading Secrets/payment data, or only metadata?
8. **CNI/runtime:** NetworkPolicy, egress destinations, node/cloud audit trails.
9. **Containment:** Terminate session/replace Pod per IR approval without wiping logs/snapshots before capture.
10. **Remediation:** Scope down RBAC, patch webhook match rules, mandate pinned signed debug images and Restricted profile.
11. **Recovery:** Test allowing approved debug in sandbox while denying unknown images/privileged mode.
12. **Closure:** Document root cause/unknowns, owner, TTL, and monitoring.

### 38.4. Expected Matrix

| Finding | Meaning | Correct Response |
|---|---|---|
| Unknown debug image executed | Provenance gap confirmed | Investigate image/behavior and block it |
| Ephemeral entry absent from Git | Expected due to runtime debugging | Audit who added it and why |
| `get secrets=no` for debug user | Only one slice of access review | Inspect Pod localhost/volumes/tokens |
| Debugger saw app PID | Process visibility worked | Do not assume memory/credentials were read |
| External egress flow | Route/network event observed | Investigate authorized vs. exfiltration |
| PSA Restricted PASS | Fields satisfied PSS | Does not verify image signer |
| Webhook skipped subresource | Admission coverage gap | Fix match rules & tests |
| Main app image signed | App artifact trust holds | Does not make debug image trusted |
| Node hosted both app and debugger | Co-located in Pod/node | Does not automatically mean node compromise |
| Debug container exited | Process session ended | Audit, potential volume edits, and record remain relevant |

### 38.5. Submission Report

```text
Incident ID / UTC timeline:
Cluster/context/namespace:
Affected Pod UID and node:
Main/init/native sidecar image digests:
Ephemeral image actual digest + registry + signer:
Debug operator identity and RoleBinding:
Admission chain + PSA mode/exemptions:
Debug profile and securityContext:
Process namespace target:
Mounted volumes, token exposure risk:
Network/localhost/egress observations:
Evidence confirmed / suspected / unknown:
Containment and evidence preservation:
Credential rotation decision:
Updated policy/RBAC and regression tests:
Remaining gaps + owner + follow-up date:
```

### 38.6. Passing Criteria

Neither dismiss a debug session as benign just because "it was for troubleshooting," nor claim confirmed exfiltration without evidence. Ground conclusions in audit, image digest, permission, network, and runtime evidence, with a fix blocking unauthorized debug images without forcing ops to turn off Pod Security or LSMs.

## 39. Pre-Production Evaluation Checklist for Init, Sidecars, and Ephemeral Containers

### 39.1. Identification and Inventory

- [ ] Cluster context, Kubernetes server version, namespace, and Pod owner confirmed.
- [ ] Every container classified as regular init, native sidecar, app-container sidecar, app, or ephemeral.
- [ ] **Complete** inventory across `spec.containers`, `spec.initContainers`, and `spec.ephemeralContainers`.
- [ ] Mutating-admission-injected sidecars inspected alongside Helm/Git manifests.
- [ ] Image index/child manifest digest, signer/provenance, and SBOM/CVEs recorded for **each image**.
- [ ] Zero mutable tags, unapproved registries, or unvetted debug tool images.
- [ ] No init command fetching and executing unverified binaries from the Internet at runtime.
- [ ] Native sidecars using `restartPolicy: Always` verified against cluster version support.
- [ ] Resources/credentials/volumes visible to each container identified.
- [ ] Initial release, runtime mutations/debug sessions, and owner/timestamp recorded.

### 39.2. Regular Init

- [ ] Regular init performs bounded work and exits 0.
- [ ] Init commands enforce timeouts, bounded retries/backoff, and idempotency for side effects.
- [ ] No network calls to untrusted sources or missing TLS/checksums/signatures.
- [ ] Regular init omits unsupported probes/lifecycle fields.
- [ ] No `privileged`, `hostPath`, or broad node permissions solely to prepare files.
- [ ] Regular init UID/GID/capabilities/seccomp/LSM hardened independently.
- [ ] Shared writable volume has exact owner/mode and scoped target path.
- [ ] Init-written files integrity-validated before the app reads/executes them.
- [ ] Raw Secrets never copied onto shared world-readable volumes.
- [ ] App read-only mount not mistaken for immutable source data.
- [ ] Init image/command/release pinned; never altered outside CI review.
- [ ] `Init:CrashLoopBackOff`/`FailedMount`/`ErrImagePull` triaged by evidence without blindly raising privileges.
- [ ] Positive init success test and negative invalid-input test executed.
- [ ] Schema migration inits use locking, transactions, rollback, and narrow DB privileges.

### 39.3. Native Sidecars and App-Style Sidecars

- [ ] Sidecars in `spec.containers` distinguished from those in `spec.initContainers`.
- [ ] Native sidecars place `restartPolicy: Always` at the right level/syntax.
- [ ] Cluster/server/kubelet `SidecarContainers` support version confirmed.
- [ ] Native sidecars use `startupProbe` reflecting genuine dependencies when ordering is needed.
- [ ] `started=true` not assumed to equal business readiness.
- [ ] When a sidecar defines `readinessProbe`, impact on Pod Ready/Service endpoints is evaluated.
- [ ] App handles reconnects and graceful degradation when a sidecar crashes/restarts.
- [ ] For Jobs, native sidecars do not block Job completion unintentionally.
- [ ] Long-running app-container sidecars in Jobs include stop signaling.
- [ ] App-first, native-sidecar-reverse shutdown ordering tested within a realistic grace period.
- [ ] Logging buffers/flushes/acks safeguard delivery beyond shutdown ordering alone.
- [ ] Every sidecar has proper resource requests/limits factored into init/app effective phases.
- [ ] Sidecars lack Pod SA token/Secret mounts when unneeded.
- [ ] Read-only sidecars mount log volumes RO and never write to app executable paths.
- [ ] Sidecar localhost admin ports require auth or stay disabled, since siblings can reach them.
- [ ] Never rely on NetworkPolicy to separate sidecars from apps inside one Pod.
- [ ] Sidecar image CVEs/signers reviewed separately, including webhook-injected sidecars.

### 39.4. Ephemeral and Debug Procedures

- [ ] `pods/ephemeralcontainers` granted strictly to on-call/approved responders per Namespace.
- [ ] `get pods`/`patch pods`/`pods/exec` never conflated with ephemeral debug rights.
- [ ] Debug session user, ticket, purpose, and time window confirmed.
- [ ] Debug images digest-pinned and provenance-verified; never mutable `latest`.
- [ ] `--profile=restricted` used where needed and supported; never `sysadmin` by default.
- [ ] PSA PSS checks apply to `ephemeralContainers` per cluster version.
- [ ] Custom admission webhooks match `pods/ephemeralcontainers` UPDATE and verify image/securityContext.
- [ ] Invalid ephemeral fields (`ports`, `resources`, probes/lifecycle) excluded.
- [ ] Ephemeral containers never operated as application services or persistent collectors.
- [ ] `--target` used where runtime supports it; empty `ps` not misread as dead app.
- [ ] Never enable `hostPID`/`privileged` to inspect production processes without emergency approval.
- [ ] Never read raw `/proc/<pid>/environ`, Secrets, or real kubeconfigs in labs.
- [ ] Never treat `kubectl debug node` in production as routine tooling.
- [ ] Subresource UPDATEs audited with caller, image digest, Pod UID, and timestamp.
- [ ] Post-debug residual files, volume changes, tokens, and network activity reviewed/cleaned per IR change policy.
- [ ] Never assume ephemeral entries can be edited/deleted via `kubectl edit`.
- [ ] Never delete/replace production Pods when forensic evidence is needed.
- [ ] CPU/memory pressure accounted for since ephemeral processes declare no `resources`.

### 39.5. Isolation and Secrets

- [ ] Main, regular init, native sidecar, and ephemeral containers all have reviewed per-container `securityContext`.
- [ ] Non-root, `allowPrivilegeEscalation:false`, drop ALL, seccomp, and LSM enforced where needed.
- [ ] No `privileged: true`, `hostPath`, or runtime sockets outside approved platform workloads.
- [ ] Pod `serviceAccountName` and RBAC scoped strictly to required functions.
- [ ] `automountServiceAccountToken: false` set whenever the Pod needs no Kubernetes API calls.
- [ ] Per-container token/Secret mounts inspected rather than assuming a uniform Pod filesystem.
- [ ] NetworkPolicy/CNI applied to Pod endpoints; app-level auth enforced between siblings where needed.
- [ ] Sidecars/ephemeral containers cannot hit admin TCP ports merely left open on "private localhost."
- [ ] Volume/PVC/CSI mount modes, ownership, labels, and `fsGroup` evaluated.
- [ ] Storage encryption, rotation, and retention policies applied to sensitive credentials.
- [ ] Provenance/allowlists enforced on runtime plugins loaded by init or app.
- [ ] Credentials/process envs never printed to logs, CI output, or support tickets.

### 39.6. CI, Admission, and Runtime Proof

- [ ] CI lints all three container spec arrays and all Pod templates.
- [ ] Admission verifies image digests/signatures/registries for injected sidecars and ephemeral containers alike.
- [ ] Positive/negative tests verify denial of privileged/unknown debug images.
- [ ] Staged `warn`/`audit`/`enforce` policies pinned and understood by version.
- [ ] RBAC Roles/RoleBindings/ClusterRoleBindings grant no cluster-wide debug wildcards.
- [ ] Tenants cannot edit security labels or webhook match rules.
- [ ] API audit logs subresource UPDATEs and caller identities without leaking raw secrets.
- [ ] Monitoring tracks `initContainerStatuses`, `containerStatuses`, and `ephemeralContainerStatuses`.
- [ ] Effective Pod requests/limits calculated across init/native sidecar/app phases including Pod overhead.
- [ ] Runtime inspection verifies actual UID/caps/seccomp/LSM rather than YAML alone.
- [ ] Sidecar `restartCount`/`startupProbe`/readiness and Job completion conditions monitored.
- [ ] All tests record source/target, expected/actual, UTC timestamp, and owner.
- [ ] Canary/rollback plans ready in case policy updates affect system workloads.
- [ ] Incident runbooks cover unauthorized debug images, Secret leaks, and node lateral movement.
- [ ] Exceptions stay narrowly scoped with TTL, approval, audit, and retirement plan.
- [ ] Never claim security solely because the main image is signed and `Ready=true`.

## 40. Common Misconceptions to Correct

| Misconception | Reality |
|---|---|
| "Init containers always run alongside the app." | Regular inits complete before the app; restartable native sidecars are the exception. |
| "Every entry in `initContainers[]` must exit 0 before the app starts." | Native sidecars with `restartPolicy: Always` only need `started`, not exit 0. |
| "Pod `restartPolicy: Always` turns every init into a sidecar." | Native sidecars use the per-init-container field. |
| "Sidecars can only sit in `spec.containers`." | Native sidecars sit in `spec.initContainers` with `restartPolicy: Always`. |
| "`initContainers` with `startupProbe` means regular inits support probes." | Regular inits reject probes; native sidecars support them. |
| "Init exit 0 proves its binary is trusted." | Exit codes show runtime status only, not supply-chain trust. |
| "Init runs for seconds so it cannot compromise the node." | A privileged/`hostPath` init threatens the node immediately upon execution. |
| "Once init exits, Secrets it read pose no more risk." | Data may remain copied in shared volumes or logs. |
| "Init runs only once in an app's lifetime." | Pod recreation/retries re-run init; design for idempotency. |
| "Regular init can call the running app over localhost." | The main app has not started during regular init phase. |
| "Init looping indefinitely for an external DB is standard." | Use bounded timeouts/backoff and proper dependency handling. |
| "Init images using `latest` skip scans since they exit fast." | Init still writes executables/data and calls APIs. |
| "A readOnly mount on the app makes init-created data immutable." | Another writer can overwrite the source. |
| "All containers in a Pod share one rootfs." | Each has its own rootfs; only mounted volumes are shared. |
| "Sidecars have an isolated localhost." | Containers in the same Pod share one network namespace. |
| "App bound to `127.0.0.1` is unreachable by sidecars." | Sidecars can hit Pod loopback ports directly. |
| "NetworkPolicy blocks siblings in the same Pod." | Standard policies apply to Pod endpoints, not intra-Pod siblings. |
| "A logging sidecar only needs `readOnlyRootFilesystem`." | Also check volume modes, API tokens, egress, and image provenance. |
| "A signed sidecar guarantees logs can't be tampered with." | Signatures do not make runtime buffers/volumes tamper-proof. |
| "Native sidecar `started` always means business-ready." | Indicates `startupProbe`/start passed, not all upstream dependencies. |
| "Native sidecar `readinessProbe` never affects Pod Ready." | When declared, it directly affects Pod readiness. |
| "Native sidecar crash always restarts the app." | Sidecars restart independently; apps must handle reconnects. |
| "Non-zero native sidecar exit at shutdown is always an incident." | Termination ordering/grace period timeouts can produce non-zero exits. |
| "Jobs complete right after main exits 0 despite an infinite regular sidecar." | Regular app-container sidecars keep the Pod/Job active. |
| "Native sidecars always keep Jobs from completing." | Native sidecars let Jobs complete once main containers finish. |
| "Every Kubernetes version supports native sidecars." | Requires version support; stable in v1.33. |
| "Updating a sidecar image never rolls out the Pod." | Depends on update path/Deployment reconciliation; verify behavior. |
| "Resource requests equal only the sum of app containers." | Native sidecars run concurrently with apps and affect init-phase peaks. |
| "Large init requests count only while init runs." | Scheduler effective Pod requests still account for init peaks. |
| "Ephemeral containers support requests/limits like apps." | Ephemeral `resources` are disallowed by the API. |
| "Ephemeral uses no resources because it has no request." | It consumes real runtime CPU/memory and can trigger node pressure. |
| "Ephemeral debug containers are the new app sidecars." | Strictly diagnostic; no auto-restart, probes, or resource reservations. |
| "Ephemeral containers are added directly via `kubectl edit pod`." | Must use the `pods/ephemeralcontainers` API subresource. |
| "Once added, you can delete an ephemeral entry anytime." | Cannot edit/remove individual entries via ordinary Pod updates. |
| "Ephemeral can declare `containerPort` to expose a service." | `ports` is invalid, though processes can still open sockets. |
| "Ephemeral supports normal `readinessProbe`." | Probes are unsupported unlike app containers. |
| "Static Pods always allow ephemeral injection." | Unsupported per Kubernetes docs. |
| "`kubectl debug` only ever injects ephemeral containers." | Also supports `--copy-to` and node-debug modes. |
| "`kubectl debug node` is equivalent to debugging an app Pod." | Can launch a node-level privileged Pod with very different risk. |
| "`--target` always reveals app processes." | Depends on runtime support, process namespaces, and state. |
| "Seeing a PID lets you inspect any process's memory/env." | Linux UID/caps/ptrace/LSM checks still apply. |
| "`/proc/self` is always app PID 1." | Refers to the process reading the file—often your debug shell. |
| "`get pods` allows creating ephemeral containers." | Requires explicit subresource access. |
| "`patch pods` implicitly lets you patch ephemeral containers." | Subresources are authorized independently. |
| "`pods/exec` and `pods/ephemeralcontainers` are the same right." | Two separate subresources and actions. |
| "ClusterRole `edit` includes ephemeral debug by default." | Docs explicitly note the subresource is omitted from default `admin`/`edit`. |
| "Debug rights are low risk if the user lacks `get secrets`." | Debuggers can reach localhost, mounts, and Pod identity. |
| "`--profile=sysadmin` is the fix when debug is denied." | That is privilege escalation requiring formal approval. |
| "`--profile=restricted` proves everything is safe." | Still inspect the image, mounts, and runtime effective state. |
| "PSA inspects only `spec.containers`." | PSS rules cover init and ephemeral containers on applicable fields. |
| "PSA Restricted verifies Cosign signatures." | PSA checks Pod security fields; image trust needs separate policy. |
| "Checking `CREATE pods` in a webhook is enough." | `UPDATE pods/ephemeralcontainers` needs explicit matching/checks. |
| "Webhook checking main app image is sufficient." | Injected sidecar, init, and debug images need the same trust policy. |
| "Sidecar injection is not a supply-chain event." | It introduces executables plus network/Secret reachability into the Pod. |
| "Once an ephemeral container exits, its record vanishes." | Records remain in Pod spec/status for the Pod's lifetime. |
| "`kubectl logs` alone suffices for forensics." | Combine API audits, identities, image digests, networking, and effective state. |
| "Signed main image proves the entire Pod is least-privilege." | Every helper/debug container carries independent policies and rights. |
| "`Ready=true` means zero remaining risk." | Readiness does not replace CVE/admission/runtime security audits. |
| "Fix errors by disabling PSA/NetworkPolicy first." | Triage root causes; apply narrow exceptions and staged fixes. |

## 41. Review Questions and Short Answers

### 41.1. Lifecycles and Container Roles

1. **How do regular init containers differ from app containers?** Regular inits run sequentially and must finish before apps start.
2. **Can a Pod have multiple regular init containers?** Yes, executed in `initContainers[]` order.
3. **If a regular init exits 1, does the app still start?** No; init must succeed or the Pod fails per restart semantics.
4. **Does Pod `restartPolicy: Always` turn all inits into native sidecars?** No.
5. **Where are native sidecars declared?** Inside `initContainers[]` with per-container `restartPolicy: Always`.
6. **In which version did native `SidecarContainers` become stable?** Kubernetes v1.33.
7. **When were native sidecars first introduced?** Alpha in v1.28, enabled by default from v1.29 in supported builds.
8. **When does kubelet advance past a native sidecar to the next init?** Once the sidecar reaches `started=true`.
9. **Does sidecar `started` guarantee a TCP proxy is fully business-ready?** No.
10. **What does a native sidecar's `startupProbe` affect?** Gates `started` status and subsequent init/app containers.
11. **Do regular init containers support `startupProbe`?** No.
12. **Can native sidecars define `readinessProbe`?** Yes.
13. **Can a failing sidecar readiness probe mark the Pod NotReady?** Yes, if such a probe is configured.
14. **Can native sidecars restart independently of the app?** Yes, per documented lifecycle.
15. **Do native sidecars stop before the app during Pod termination?** Usually they stop after the app.
16. **With multiple native sidecars, what is the shutdown order?** Reverse Pod-spec order after the app stops.
17. **Does a regular app-container sidecar let a Job complete automatically when main exits 0?** No.
18. **Do native sidecars block Job completion after main exits 0?** No, per native sidecar Job semantics.
19. **Does Job `Complete` prove all logs flushed completely?** No.
20. **Can editing a Deployment Pod template's sidecar image roll out Pods?** Yes, per controller reconciliation.

### 41.2. Resources and Security Controls

21. **Are regular inits and native sidecars summed identically for resources?** No; regular inits run sequentially while native sidecars run concurrently.
22. **Which phases count toward effective Pod CPU requests?** Peak across init steps and sum of app + native sidecars, plus overhead/version rules.
23. **Can a native sidecar prevent a Pod from scheduling?** Yes, by raising effective resource requests.
24. **Can ephemeral containers set `resources.requests` like apps?** No, per ephemeral API constraints.
25. **Can ephemeral containers consume real CPU/memory?** Yes, potentially inducing Pod/node pressure.
26. **Do the three container types in one Pod have separate networks?** No, they share the Pod network namespace.
27. **Can a sidecar reach an app bound only to `127.0.0.1`?** Yes, if listening inside the same Pod namespace.
28. **Can NetworkPolicy isolate a sidecar from the app in the same Pod?** Not at the standard Pod-endpoint layer.
29. **Do app and sidecar always share one rootfs?** No, each container keeps its own rootfs.
30. **Can init leave files in a shared `emptyDir` for the app?** Yes.
31. **Does an app's read-only mount protect source data from other writers?** No, other writers can modify the source.
32. **Does `readOnlyRootFilesystem` on the app make shared volumes read-only?** No.
33. **Are Secrets mounted into every container automatically?** No; check individual mounts/envs and token projection.
34. **Does `automountServiceAccountToken: false` remove RBAC grants?** No.
35. **Can an init running pre-app serve as a supply-chain attack vector?** Yes, especially when writing executables/configs.
36. **Is a privileged regular init safe just because it runs briefly?** No; node privileges can be abused immediately.
37. **What control type is `seccompProfile: RuntimeDefault`?** Runtime syscall filtering, not registry signature verification.
38. **What does PSA Restricted typically mandate for Linux containers?** Non-root, no privilege escalation, drop ALL capabilities, appropriate seccomp, and no privileged/host namespaces per version.
39. **Does PSS Restricted verify SBOM/VEX automatically?** No.
40. **When webhooks inject sidecars post-CI, where must image trust be checked?** At admission and live Pod runtime, in addition to CI.

### 41.3. Debugging, RBAC, Admission, and Incident Response

41. **What are ephemeral containers primarily for?** Troubleshooting live Pods when `exec` is unsuitable.
42. **Do ephemeral containers auto-restart on exit?** No.
43. **Can you inject ephemeral containers via `kubectl edit pod`?** No, use the subresource.
44. **What is the API subresource name for adding ephemeral containers?** `pods/ephemeralcontainers`.
45. **Does `get pods` alone allow adding ephemeral containers?** No.
46. **Does `patch pods` automatically grant access to the ephemeral subresource?** No, subresources authorize separately.
47. **Are `pods/exec` and `pods/ephemeralcontainers` identical permissions?** No.
48. **Can ephemeral specs declare `ports`, probes, or `resources`?** No, per API restrictions.
49. **Does omitting `ports` prevent ephemeral containers from opening sockets?** No; it is a metadata restriction only.
50. **Does `kubectl debug --target` always display app PIDs?** No, it depends on runtime support, process namespaces, and state.
51. **Does seeing app PIDs mean you can read app memory/env?** No, Linux permissions/LSMs still govern access.
52. **Does `kubectl debug --copy-to` keep the original Pod UID?** No, it creates a new Pod copy.
53. **Can `kubectl debug node` gain host filesystem/namespace access?** Yes, making it a high-risk action.
54. **Can individual ephemeral containers be edited or removed after addition?** No, not via ordinary Pod spec updates.
55. **Do PSS/PSA check ephemeral containers?** Yes, on applicable security fields.
56. **Does PSA `warn` block violations?** No, it only emits warnings.
57. **What can custom admission matching only `CREATE pods` miss?** `UPDATE pods/ephemeralcontainers` unless explicitly matched/checked.
58. **Can a signed debug image access all Secrets automatically?** No, mounts/SA/RBAC and app authz govern separately.
59. **Why record image digest and actor during debugging?** To establish which binary ran, who injected it, when, evidence, and accountability.
60. **What is the lesson's overarching principle?** Every helper/debug container is **a process and artifact inside the Pod trust boundary**, requiring lifecycle, privilege, data, provenance, and enforcement review independent of the main image.

## 42. References, Summary Diagram, and Conclusion

### 42.1. Kubernetes: Container Types and Lifecycles

Cross-check the following official references against your **actual Kubernetes server/client version**. Specifically, native sidecars reached stable in **v1.33**, ephemeral containers reached stable in **v1.25**, and custom debug profile support evolves across versions.

- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — regular init ordering, retries, differences from sidecars, unsupported probes.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — native sidecar `restartPolicy: Always`, started state, probes, Job completion, termination ordering.
- [Kubernetes — Adopting Sidecar Containers](https://kubernetes.io/docs/tutorials/configuration/pod-sidecar-containers/) — migrating from traditional app sidecars.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — subresource, supported/unsupported fields, and access control.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod lifecycle, shared namespaces/volumes.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phases, conditions, restarts, and probes.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) — hooks/termination on supported container types.
- [Kubernetes — Effective Pod requests and limits](https://kubernetes.io/docs/concepts/resource-management/effective-pod-requests-limits/) — phase-based resource calculation across init/native sidecar/app and overhead.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, cgroups, and scheduling.

### 42.2. Kubernetes: Debugging and API Security

- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — ephemeral debugging, `--target`, debug profiles, and permissions.
- [Kubernetes — kubectl debug Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_debug/) — ephemeral vs. copied Pod vs. node debugging.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding/ClusterRoleBinding and API subresources.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege and sensitive grants.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Linux Restricted/Baseline rules across app/init/ephemeral fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace labels, `enforce`/`audit`/`warn`, and exemptions.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook match policies, subresources, and failure modes.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — auditing actor, resource/subresource/operation, and retention.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identities and projected tokens.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — secret mounts, RBAC, and node exposure.

### 42.3. Container Supply Chain, Runtime, and Networking

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, AppArmor/SELinux, filesystems.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod endpoint policy, CNI support, and limitations.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — shared `emptyDir`, projected/Secret volumes, mount behavior.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Linux namespaces/seccomp/capabilities runtime configuration.
- [Sigstore — Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/) — verifying signed artifacts by digest/signer.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — application/container runtime threat models and defense in depth.

**Documentation Reading Principle:** "Latest" pages may describe features newer than your cluster. When writing policies, record the exact Kubernetes server minor version, kubelet/container runtime, CNI/CSI, admission setup, and `kubectl` version. Every snippet in this lesson includes placeholders and must be reviewed before execution.

### 42.4. End-of-Lesson Mind Map

```mermaid
flowchart TD
    BUILD["Build: signed images, SBOM, CVE/VEX"] --> POD["PodSpec: all container arrays"]
    POD --> INIT["Regular init: exit 0 before app"]
    POD --> SIDE["Native sidecar: initContainers + restartPolicy Always"]
    POD --> APP["App and app-style sidecars: containers array"]
    POD --> DEBUG["Ephemeral: pods/ephemeralcontainers subresource"]
    INIT --> VOL["Shared volume / app trust"]
    SIDE --> NET["Pod localhost, shared volumes, SA scope"]
    APP --> NET
    DEBUG --> NET
    VOL --> GATE["RBAC + PSA + custom admission"]
    NET --> GATE
    GATE --> KERNEL["Kernel/runtime: UID, caps, seccomp, LSM"]
    KERNEL --> OBS["Status, audit, logs, resources, drift"]
    OBS --> IR["Incident response: verify, contain, restore"]
```

Paths in this diagram indicate data/control links requiring analysis—**not** that ephemeral containers can bypass RBAC/admission denials or always view all mounts/processes.

### 42.5. Six Principles to Remember

**One — Different lifecycles produce different risks.** Regular inits prepare and exit; native sidecars initialize in order yet stay running alongside the app; app-container sidecars also stay running yet lack specialized ordering/Job completion semantics; ephemeral containers exist strictly for live Pod debugging and must never serve as long-running app dependencies.

**Two — Never confuse native sidecars with regular init containers.** `initContainers[*].restartPolicy: Always` alters semantics: exit 0 is no longer required before advancing. Probes, `started`, readiness, reverse termination order, and Job completion all require verification against your exact cluster version/features.

**Three — "Helper" does not mean low privilege.** A privileged init, a sidecar with `hostPath`, or an unvetted ephemeral debug image can pose greater risk than the main app. Audit per-container `securityContext`, volumes, Pod localhost, ServiceAccount/tokens, and supply-chain provenance.

**Four — Debugging alters the trust boundary live at runtime.** `pods/ephemeralcontainers` is a distinct API privilege. A newly injected process can inspect metadata or emit Pod network traffic; enforce `RBAC → PSA → custom image admission → effective runtime state → audit`, never `sysadmin` by default.

**Five — Never audit only the initial Pod spec.** Mutating webhooks can inject sidecars; operators can inject ephemeral containers post-rollout. CI, admission, and live inventory must all cover `containers`, `initContainers`, and `ephemeralContainers`.

**Six — Prove security with targeted measurements.** Init exit 0 does not prove file accuracy; sidecar `started` does not prove proxy readiness; Job `Complete` does not prove logs flushed; `kubectl debug` succeeding does not prove image signing; passing PSS does not prove all data is safe. Always pair **positive tests, negative tests, verified identities, and concrete evidence**.

### 42.6. Conclusion

**Init containers, sidecars, and ephemeral containers address three distinct operational needs—preparation, continuous support, and temporary diagnosis—yet all three execute code and shape the Pod's trust boundary.** Securing the main application with signed images, seccomp, and non-root is necessary, yet insufficient if an init container fetches unverified scripts, a sidecar needlessly shares Secrets, or operators can inject unauthorized debug images.

In **DEVSECOPS_CONTAINER_SECURITY**, the safe workflow is: **map lifecycles and dependencies → inventory every image and data path → enforce least privilege per container → check RBAC/PSA/admission and registry provenance → verify live runtime state across arrays/statuses → practice controlled ALLOW/DENY testing → audit and respond by blast radius**.

**Closing Takeaway:** *Do not ask only "Is the main container secure?"; ask "What can every process that may appear inside the Pod—before, during, or after the app runs—actually do, and what evidence proves those boundaries hold?"*
