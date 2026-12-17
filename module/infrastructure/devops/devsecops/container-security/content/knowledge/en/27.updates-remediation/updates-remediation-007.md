# Detecting Configuration Drift or Changes Inside Containers

> **Chapter:** Updates and Remediation  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** In container DevSecOps, an image that passed CVE scans, carries an SBOM, is signed, and shipped through CI/CD can still be misconfigured at deployment or modified after startup. A Pod may receive broader privileges than declared in Git, an operator may edit a Deployment outside GitOps, a process may write files into a container's writable layer, or a mounted configuration volume may update while the PodSpec stays unchanged. This lesson focuses on **detecting changes and configuration drift**, assessing impact, locating reliable evidence, and returning the system to its approved state without masking incidents.

## Learning objectives

After completing this lesson, learners can:

1. Explain **desired state, built image, applied/live Kubernetes object, effective runtime state, and observed filesystem/process/network state**; distinguish drift, authorized changes, defaulting, mutations, and normal operations.
2. Build provenance-backed baselines: approved Git commits, rendered Helm/Kustomize, OCI digests/signatures/SBOMs, admission policies, Node/runtime baselines, and measurement timestamps.
3. Detect security-relevant changes in `image`/`imageID`, `securityContext`, ServiceAccount/RBAC, capabilities, seccomp, volumes/`hostPath`, networking, ConfigMap/Secret references, and operator permissions.
4. Distinguish `docker diff` (writable container layer), volumes/`tmpfs`, ConfigMap projected volumes, Kubernetes API drift, and host/runtime changes; explain each sensor's limitations.
5. Apply GitOps reconciliation, admission policies, API audits, runtime/host telemetry, and file integrity monitoring (FIM) following **prevention + detection + verification**.
6. Design detection rules, event grouping, thresholds, trust sources, false-positive reduction, and drop/gap monitoring so dangerous drift is never missed.
7. Execute three **safe** lab styles: offline JSON classification, Docker filesystem changes, and local `kind` Kubernetes desired/live diffs plus negative admission tests, recording explicit PASS/FAIL boundaries.
8. Author runbooks for triage, containment, rollback/remediation, and acceptance checklists capturing source, actor, impact, and post-remediation verification.

**Safety boundaries:** Only run mutating labs on a Docker daemon and a **brand-new local `kind` cluster you own**, after verifying context. Never run against production, mount Docker/containerd sockets or `hostPath`, grant `privileged`/`cluster-admin` for testing, read raw Secret values/JWTs, or disable/alter real security agents. YAML/command snippets containing `APPROVED_...` are templates needing administrative scoping—never apply them directly to user-facing environments.

## 1. What exactly is configuration drift?

**Configuration drift** is the divergence between a **governed/approved** reference state and the observed state at a specific layer, after accounting for valid transformations such as defaulting, policy mutations, controller-generated fields, or active rollouts.

A **change** simply means something changed. Changes may be authorized (new release, Secret rotation, planned ConfigMap update) or out-of-process. Not every change is drift, and not every drift is an attack. Still, even an authorized change can weaken security if it misconfigures policies or permissions.

### 1.1. Four comparison examples

| Phenomenon | What changed? | Initial classification | Next step |
| --- | --- | --- | --- |
| CI/GitOps updates signed image digest via approved PR | Desired + live Deployment image | **Authorized change** if controls pass | Verify provenance, rollout, SLO/security gates |
| Authorized user runs `kubectl set image` directly; Git unchanged | Live controller template ≠ desired Git | **API-level drift** | Identify actor/approval, check GitOps, restore via pipeline |
| Runtime process writes `/tmp/debug.txt` into writable layer | Filesystem vs. original image | **Runtime filesystem change** | Inspect path/process/intent; do not accuse solely from change |
| Pipeline updates ConfigMap; projected volume file in Pod changes | Mounted runtime content changes; PodSpec may stay identical | **Expected dynamic update** if approved | Verify source, version, schedule, and app reload |

Terms to keep distinct:

- **Configuration drift:** divergence from baseline at the same layer or across layers per policy.
- **Runtime change:** modification occurring as processes/containers run, potentially benign (caches, logs, PIDs, temp files).
- **Authorized mutation:** mutating admission webhooks, defaulting, or sidecar injectors adding policy-approved fields. Baseline against post-mutation state when comparing live objects.
- **Configuration tampering:** unauthorized/unexpected change, potentially establishing persistence or bypassing security.
- **Artifact integrity drift:** executing files, binaries, or images no longer match the verified artifact; requires independent proof beyond tag names.
- **Detection coverage drift:** loggers, audit sensors, admission hooks, policies, or alert rules get loosened or disabled, blinding the system to changes.

### 1.2. Never define baselines from "whatever is currently running"

If an attacker modifies a Deployment and operations exports live YAML as the new baseline, they **ratify the drift**. Baselines need owners, approved changes, commits/digests, signatures or access controls, versions, effective windows, and storage independent of the potentially compromised runtime.

## 2. Comparing at the right layer

### 2.1. From Git to process: six layers

~~~mermaid
flowchart TD
  G["Git / IaC / Helm/Kustomize<br/>approved desired state"] --> R["Rendered Kubernetes manifests<br/>release revision"]
  R --> A["Kubernetes API / admission<br/>defaulting + mutation"]
  A --> K["Controllers / scheduler / kubelet<br/>live PodSpec, Node placement"]
  I["OCI image index/manifest digest<br/>signature + provenance + SBOM"] --> K
  K --> C["CRI/OCI runtime<br/>actual process, mounts, namespaces, caps"]
  C --> F["Filesystem / process / network<br/>observed runtime activity"]
  M["ConfigMap/Secret/PVC/projected mounts"] --> F
  F --> S["Logs/FIM/runtime sensors"]
  A --> U["Kubernetes API audit"]
  G --> D["Drift evaluation"]
  K --> D
  U --> D
  S --> D
~~~

Every arrow marks a boundary where **legitimate transformations** or **anomalies** can happen. Never compare raw Git YAML byte-for-byte with `kubectl get -o yaml`: the API server adds `resourceVersion`, `uid`, `managedFields`, `status`, and defaulted fields; controllers spawn ReplicaSets/Pods and inject policy-approved sidecars.

### 2.2. Baseline and evidence sources by layer

| Layer | Baseline/check source | What it can detect | Limitations |
| --- | --- | --- | --- |
| Source/CI | Protected Git commits, IaC/release manifests, approvals | Out-of-PR changes, build config drift | Compromised Git/build/signing source can forge "approvals" |
| Image | OCI digest, signatures/attestations, SBOMs, approved registries | Tags pointing elsewhere, unlisted releases | Digests do not prove malware absence |
| Kubernetes API | Rendered specs + normalized live controllers/PodSpecs | `image`, ServiceAccount, `hostPath`, `securityContext`, RBAC/policies | API state misses individual syscalls and runtime writes |
| Node/CRI | Node image/kernel/kubelet/CRI/RuntimeClass baseline | Node config/runtime handler changes | Kubelet/host logs on a compromised node are not independent |
| Process/mounts | `/proc`, runtime inspect, eBPF/LSM/host security sensors | New processes, capabilities, files, mounts, network | Sensor privileges, kernel support, VM sandboxes, race conditions |
| Data/volumes | PVC/CSI/backend versions, ConfigMap/Secret sources, FIM | Mounted config changes, persistence, or data tampering | Multi-writer volumes; layer diffs miss volumes |
| Observability | API audits + runtime detections + telemetry heartbeats | Actor/change/policy violations, logging drops | Audit policies, TTLs, collector drops, clock skew |

### 2.3. Three questions that must never blur together

1. **Does desired differ from live?** E.g., Git specifies `api@sha256:A` while live Deployment runs `api@sha256:B`.
2. **Does live spec differ from effective runtime?** Which `imageID` does kubelet report? What UID/caps/mounts does the process hold? May require trusted node sensors rather than API alone.
3. **Does runtime differ from image/baseline data?** Did processes create files, edit configs in writable overlays, or write to volumes? Differences may be permitted and expected.

Never classify every difference as an IOC. Focus on **which differences cross trust boundaries or lack change approval**, their impact, and verifiability.

## 3. Threat model: who can introduce drift?

| Actor / cause | Change vector | Primary evidence | Risk |
| --- | --- | --- | --- |
| Valid release pipeline | Git commits, image digests, rollouts | Signed releases, CI provenance, audits | Accidental misconfiguration |
| Operator with RBAC to edit Deployments | `patch`/`update` deployments outside GitOps | Kubernetes API audit, `managedFields`, Git diff | Disabling protections / swapping images |
| Mutating admission webhook | Injects sidecars, env/mounts/annotations | Admission config, Pod creation audit, live PodSpec | Compromised mutator or policy shift |
| Container process with write access | Overlay writable layer, `/tmp`, config files | FIM, runtime process telemetry, `docker diff` | Runtime persistence, secret/behavior drift |
| Workload with PVC/shared volume | Files outside image layers | CSI/audits/FIM/storage backend logs | Persistence across Pod restarts |
| Over-privileged ServiceAccount/cloud IAM | API edits Pods/RBAC/ConfigMaps or cloud controls | API/cloud audits + owner mapping | Lateral movement, privilege escalation |
| Node root/CRI compromise | Processes, kernel, mounts, image/runtime reports | Host forensics, cloud controls/attestations | Hiding drift and impacting co-located Pods |
| Desynchronized GitOps controller | Reconciliation paused/broken queues, repo creds | Controller health, reconciliation status | Persistent drift, stale baselines |
| User modifying ConfigMap/Secret | Projected content or env on Pod recreate | API audit, config version, Pod lifecycle | App behavior shifts invisibly to PodSpec |

Changing `imagePullPolicy` or using mutable tags can result in **different executed bytes** across Pod creations even with identical Deployment YAML. Source defenses include **immutable digests, verification, admission, policy-as-code**, and runtime observation—never trust tags alone.

## 4. Not the container image changing: writable layers, tmpfs, and volumes

### 4.1. Image layers are relatively immutable; containers add a writable layer

An OCI image referenced by digest comprises content-addressed layers and manifests. When running a standard Linux container, the runtime mounts a **writable layer** atop read-only image layers (e.g., overlayfs). Processes writing, deleting, or editing files create copy-on-write copies or whiteouts in that layer; **the underlying image is not modified simply because a container wrote files**.

Example of a process creating `/tmp/report.txt`:

~~~text
Before container:
  Image layers: /app/server, /etc/app.yaml

After process writes:
  Container writable layer: /tmp/report.txt
  Image layers: unchanged

After Pod/container removed:
  Writable layer can be discarded.
  PersistentVolume may remain.
~~~

`docker diff CONTAINER` lists changed paths inside Docker's writable container filesystem per storage driver support: typically `A` (added), `C` (changed), `D` (deleted). It is **not** a complete FIM/security audit system—it reveals neither actor, cause, precise timestamp, nor read-only access, and does not inspect bind mounts, named volumes, or `tmpfs`.

### 4.2. Read-only root filesystems protect only partially

`readOnlyRootFilesystem: true` in Kubernetes or `docker run --read-only` restricts writes to the container root filesystem, yet:

- Writable volumes, `emptyDir`, PVCs, projected/configuration mounts, and `tmpfs` have separate permission models.
- File descriptors and processes can still talk to networks/DBs/APIs; RO rootfs does not stop exfiltration.
- Linux capabilities, seccomp, LSMs, UID/GIDs, ServiceAccounts, and network policies remain essential.
- Mounting `/tmp` via `tmpfs` so apps run also permits creating files there; Docker layer diffs **do not** record `tmpfs` files.

Therefore, "empty `docker diff`" and "RO rootfs" **do not prove a container stayed stateless or uncompromised**.

### 4.3. ConfigMaps, Secrets, and env vars have distinct lifecycles

- ConfigMaps/Secrets mounted as **projected volumes** generally update eventually via kubelet; actual latency depends on sync strategy/caches/TTLs and `subPath`. Never assume instant synchronous updates.
- **ConfigMap/Secret env vars** are typically resolved at container startup; editing the source object does not update a running process's environment.
- `subPath` mounts carry update limitations and normally **do not receive** automatic updates like regular projected volumes.
- Applications must explicitly reload configs; updated files on disk do not prove the running app loaded the new settings.
- Secret volumes hold sensitive data: audit **governed metadata/versions/hashes** rather than dumping raw contents into SIEMs or tickets.

### 4.4. Runtime process drift differs from filesystem drift

An attacker can execute memory-only payloads, open outbound connections, or abuse namespaces/capabilities at the host level **without writing a single file** into the container writable layer. Conversely, many file writes are benign logs/caches. Combine FIM, process trees/eBPF/LSM, network flows, API audits, and image provenance per threat model.

## 5. Configuration elements to monitor in Kubernetes

### 5.1. Images, containers, and Linux privileges

A Pod/Deployment drift inventory should cover fields impacting the threat model:

| Scope | Fields/objects to observe | Impact if unauthorized drift occurs |
| --- | --- | --- |
| Image | `spec.template.spec.containers[].image`, `initContainers`, `ephemeralContainers`, runtime `imageID` | Running unapproved artifacts, malware, or vulnerable versions |
| Privileges | `securityContext.privileged`, `allowPrivilegeEscalation` | Host/container privilege escalation |
| Linux identity | `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, `supplementalGroups` | Running as disallowed UID/GID, accessing storage |
| Capabilities | `capabilities.add/drop`, seccomp, AppArmor, SELinux | Widening syscalls, mount/process privileges |
| Filesystem | `readOnlyRootFilesystem`, `hostPath`, `volumeMounts`, PVC/`emptyDir` | Reading host data, uncontrolled writes |
| Host namespaces | `hostNetwork`, `hostPID`, `hostIPC`, `procMount`, `sysctls` | Broadening host visibility/privileges |
| Identity | `serviceAccountName`, `automountServiceAccountToken`, projected token audience | Expanding Kubernetes/cloud API access |
| Scheduling | `nodeSelector`, affinity, tolerations, `runtimeClassName`, `nodeName` | Bypassing trust tiers, sandboxes, or required node pools |
| Process/command | `command`, `args`, ports, probes, lifecycle hooks | Launching shells/debug endpoints or disabling health gates |
| Supply chain | Registry hostname, pull policy, digest, `imagePullSecrets` | Pulling from untrusted registries or tag swapping |

Not all fields share identical API defaults or mutability once a Pod exists. Typically operators modify the **controller Pod template** to spawn new Pods; a live Pod is a separate object post-admission and scheduling. Comparing controllers and Pods requires accounting for **rollout revisions** and mutating admission rather than treating every older rolling Pod as malicious drift.

### 5.2. External configuration governing container security

A container may keep the exact same `imageID`/`securityContext` while its effective security weakens when surrounding resources change:

- **RBAC:** `Role`/`ClusterRole`, `RoleBinding`/`ClusterRoleBinding` granting `get secrets` or `create pods/exec`.
- **Admission:** Namespace PSA labels downgraded from `restricted` to `privileged`, or `ValidatingAdmissionPolicy`/webhooks/exceptions loosened.
- **NetworkPolicy/CNI:** Policy deleted, selectors broken, or CNI failing enforcement, leaving egress open.
- **Workload identity:** Cloud IAM role bindings, trust policies, audiences, or ServiceAccount annotations modified.
- **Storage:** PVC/PV/CSI permissions, mounts, secret providers, ConfigMaps, and namespace defaults.
- **Node/cluster:** Node image, kubelet/CRI/runtime handler, labels/taints, container runtime config, network agents, kernel parameters.
- **Pipeline:** GitOps suspended, image verification webhooks disabled, or CI runner/signer/registry permissions drifted.

**Key takeaway:** "Container configuration" in security terms encompasses **where the container runs and what it can access**, not just the process filesystem.

### 5.3. Policy baselines by workload class

Never force identical field values across every workload type:

- Untrusted web app: non-root, `RuntimeDefault` seccomp, drop `ALL` capabilities, no host paths, `automountServiceAccountToken: false` if API access is unneeded.
- CI job processing external PR code: dedicated sandbox/node pool, restricted egress and credentials; may use a shell, yet never receives Docker sockets or host `privileged`.
- CSI/CNI/host node agent: may legitimately need select host access; requires **narrow exceptions**, signed images, protected namespaces/SAs, and audits.
- Stateful database: emphasizes PVCs, `fsGroup`, quorum, readiness/backups, and data integrity; do not flag normal database file writes as compromises.

Baselines must carry owners and values calibrated by **trust tier**, rather than static blind rules ignoring app behavior.

## 6. How does configuration drift commonly occur?

### 6.1. Direct edits outside GitOps

Suppose Git declares a Deployment with `readOnlyRootFilesystem: true`, yet someone authorized edits the Pod template via API. Once accepted, new Pods can lose read-only protection briefly until GitOps reconciles.

A detector should record at least:

~~~text
Desired release: commit, render version, policy version
Live change: object UID, generation, resourceVersion, actor/API verb
Changed path: spec.template.spec.containers[].securityContext.readOnlyRootFilesystem
Current reconciliation: healthy / pending / blocked / suspended
Security impact: root filesystem became writable
Disposition: approved emergency exception? TTL? remediation owner?
~~~

**`metadata.generation`** typically increments when desired spec changes per resource semantics; `resourceVersion` reflects API storage concurrency and can change for other reasons. Never treat either as cryptographic authentication or deduce "an attacker edited spec" solely from incremented counters.

### 6.2. Drift caused by legitimate configuration processes

API server defaulting adds `dnsPolicy`, `restartPolicy`, `schedulerName`, and other defaults. Mutating webhooks inject sidecars and env/annotations; service mesh upgrades swap sidecar images automatically. A naive byte-by-byte YAML comparator floods operators with false positives.

**Solution:** Compare against **rendered/canonicalized** desired state, choose policy-relevant fields to enforce, and maintain an inventory of authorized mutators and versions. Never strip/ignore all fields of injected sidecars; attackers can tamper with sidecars too, so verify their image digests and privileges.

### 6.3. Runtime-generated drift

Apps write caches, temp files, logs, and cert bundle updates into writable layers if permitted. During RCE, attackers can likewise drop binaries into `/tmp` or edit configs in the overlay. Distinguish:

1. **File path:** executables or policies in `/app` differ from temporary cache files.
2. **Creator:** PID/process tree, executable path/digest, UID, and sanitized command line.
3. **Timing:** during a valid rollout, startup hook, or following anomalous API/network activity.
4. **App expectations:** is the app designed to write to that path?
5. **Scope:** writable overlay only, or shared volumes/host?

**Never hot-patch containers via `apt upgrade`/`apk add` and treat it as durable remediation.** Patches in the writable layer vanish when Pods recreate; rebuild images from source, scan, sign, pin digests, and roll out cleanly.

### 6.4. Drift from ConfigMaps/Secrets

A GitOps controller may sync a new ConfigMap, yet:

- Existing Pods keep old env vars until restarted.
- Projected volumes update files without altering Pod templates.
- Apps may read files per request or load once at startup.
- Checksum-annotation rollouts work only when checksums and templates update together.
- Secret managers/CSI providers follow separate rotation lifecycles that may not mirror immediately into Kubernetes Secret objects.

Monitor **versions/commits/refs/rotation events and reload status**, never logging raw Secret values as fingerprints.

### 6.5. Drift at the node and runtime layer

Changing kernel flags, container runtime configs, kubelet admission flags, CRI handlers, host seccomp/LSM enforcement, or DaemonSet node sensors alters effective permissions even while Kubernetes PodSpecs stay unchanged. Node `Ready` is only a health signal; govern golden node images/launch templates, node agent inventories, cloud audits, and attestations (where available) without relying solely on sources inside a potentially compromised host.

## 7. Kubernetes desired state, API live state, and object ownership

### 7.1. Comparing the right objects

For a Deployment:

- **Desired:** reviewed Git files/Helm/Kustomize along with exact chart/values versions.
- **API live Deployment:** current `spec`, key labels/annotations, `generation`, field ownership.
- **Controller children:** ReplicaSets holding revisions/Pod templates; Pods processed by admission and the scheduler.
- **Effective container:** `status.containerStatuses[].imageID` and process/mount telemetry where authorized.

A Deployment holding a new template image while an old Pod still runs the previous image mid-rolling-update is an **expected transient state**. Use rollout status, ReplicaSet ownership, and time windows to tell real drift apart from active deployments.

### 7.2. What does `kubectl diff` do?

`kubectl diff -f desired.yaml` compares the server-side dry-run result of applying a file against the live object, reflecting API admission and defaulting as well as user permissions. **Exit code 0:** no diff found. **Exit code 1:** differences exist. **Exit code > 1:** error. Run with identical context, namespace, and field manager when verifying; admission/RBAC or cluster version differences can cause rejections.

**Never** equate every diff with malicious drift, and never run `kubectl apply -f` in production "just to test"—apply mutates state. Use read-only diffs and logs for investigation, routing fixes through approved pipelines.

### 7.3. `managedFields` and field managers

Kubernetes records `metadata.managedFields` to track field ownership across server-side apply and updates; `manager` hints at change origins. However:

- Field manager strings can be self-declared by clients, not authenticated user identities.
- Updates/patches can reassign ownership and inherit default fields.
- API audits are needed to reveal **principal/verb/resource/status** per audit policy.
- Controller reconciliation can overwrite drift; investigating past windows requires audit/history.

An alert saying "manager is kubectl" should trigger investigation, not automatic attribution to a specific person.

### 7.4. GitOps is not a forensic ledger

Flux/Argo CD or similar GitOps controllers detect and reconcile desired vs. live divergence, yet:

1. Git/CI/signer sources themselves can be compromised.
2. Controllers can be paused/suspended, lack permissions, or fail rendering/dependencies.
3. Changes reverted quickly by auto-sync may vanish from live API state before analysts look.
4. Sidecars/defaulting/ignored fields must be configured carefully so sensitive drift is never masked.
5. Off-cluster changes (host/CRI/cloud IAM/volumes) fall outside app GitOps reconciliation.

**Combining** reconciliation health with Kubernetes API audits answers both "Is current state compliant?" and "Who attempted changes and when?"

## 8. Artifact identity and detecting image drift

### 8.1. Tags vs. digests

`registry.example.invalid/team/api:prod` can resolve to digest A at build time and digest B after a retag. PodSpecs keep the exact same string tag while fresh pulls fetch a different image. Compare:

~~~text
Trusted release catalog:
  source commit: reviewed-commit-123
  OCI reference: registry.example.invalid/team/api@sha256:<APPROVED>

Live controller:
  spec.template.spec.containers[0].image: registry.../api:prod

Live container status:
  status.containerStatuses[0].imageID: runtime-reported-digest

Questions:
  - Is tag immutable under registry policy?
  - Does imageID correspond to approved artifact/platform manifest?
  - Was signature/provenance checked with trusted identity?
  - Did any Pod restart/pull after tag moved?
~~~

Never treat `imageID` from a potentially compromised node as sole proof. For multi-platform images, index references and per-platform manifest digests can differ; verifiers must resolve that mapping to avoid false alarms.

### 8.2. SBOMs and vulnerability scans are complementary sources

SBOMs catalog libraries/binaries in the released image. Scanners check known vulnerabilities per database/policy at scan time. **Runtime drift**—such as a shell downloading a binary into the overlay or editing a ConfigMap—**does not automatically appear** in the original image SBOM. Therefore:

- Pin digests/signed provenance and scan pre-deployment.
- Monitor runtime executable/file modifications per policy and authority.
- Rebuild from reviewed source rather than leaving patches living in overlays.
- Re-scan new artifacts and release via change control.
- Open an incident on evidence of anomalous binaries rather than "editing SBOMs" to legitimize runtime files.

### 8.3. Admission policies prevent what hasn't started yet

Policies can mandate trusted registries, digests, valid signers, Restricted `securityContext`, and zero `hostPath`. **Admission** evaluates API requests upon receipt; it cannot detect a process writing files inside the writable layer post-start. Detecting in-place filesystem drift requires runtime/FIM sensors.

When a previously approved image accumulates a new CVE, scan gates can flip from PASS to FAIL even though bytes stayed identical: that is a **risk-assessment change**, not container filesystem tampering.

## 9. Detecting runtime drift invisible to the Kubernetes API

### 9.1. File integrity monitoring

File integrity monitoring (FIM) tracks sensitive paths/files using hashes, metadata, events, or snapshots against trusted baselines. Example for a web server workload:

| Path/file | Expectation | Upon change |
| --- | --- | --- |
| `/app/server` | Executable from signed image; unmodified at runtime | Suspect binary tampering; check process provenance |
| `/etc/app/config.yaml` | Immutable image config or versioned mounted config | Check ConfigMap/Secret/version, actor, and reload |
| `/usr/local/bin` | No tools added post-start | Investigate new executables/scripts |
| `/tmp` | App may write short-lived files | Do not page on every write; watch for anomalous executables |
| `/var/log` or `emptyDir` | Permitted logs/writes within quota | Alert by volume and data sensitivity, not every line |
| `/mnt/data` PVC | Controlled business data mutations | Rely on DB/data integrity and writer audits rather than image hashes |

Always baseline against the **exact mount source**. If a file arrives via projected Secret/PVC, comparing against image-layer hashes **does not reflect the overlaid mount contents**. Capturing baselines after an attacker gained access bakes malicious state into the baseline.

### 9.2. File hashes and integrity evidence

SHA-256 comparison detects changed file contents when baseline hashes come from trusted sources. However:

- Attackers sharing the same privilege domain can alter both the file and local hash stores.
- Hashes record neither actor nor cause; sensors/audits/timestamps/call chains are needed.
- A binary with an unchanged hash can still be exploited via configuration or input.
- Polling filesystem snapshots suffers race conditions; rapidly created/deleted files can be missed.
- File paths/names can leak metadata; avoid dumping secret-bearing filenames into unvetted alerts.

### 9.3. eBPF/LSM and process/network sensors

Runtime security systems (e.g., Falco or Tetragon where deployed and configured properly) detect `exec` events, anomalous file opens, capability usage, network connections, namespace changes, and syscall/LSM denials. They complement FIM and CRI logs rather than replacing image signatures/GitOps:

- **Falco-style rule:** alert on shells spawned inside production web containers, allowlisting known init/debug flows.
- **eBPF process telemetry:** links PID/cgroup/Pod UID/executable with event timestamps and sensor source.
- **LSM/seccomp deny:** kernel blocked a policy-forbidden action; denials alone do not prove an active attacker—inspect context.
- **Network flows:** outbound connections outside profiles, correlated with workload identity/NetworkPolicy.

Inside sandboxes like gVisor/Kata/microVMs, host-side eBPF sensors may not observe guest processes normally. Never conclude "no abnormal exec occurred" if the sensor lacks guest-boundary visibility. Periodically monitor **coverage and sensor heartbeats**, not just alert counts.

### 9.4. Effective privilege drift

PodSpec may declare `runAsUser`/capabilities, yet full security verification checks runtime-effective state: process UID/GID, effective/permitted capabilities, seccomp mode, and mounts. Inspecting `/proc`/CRI/host sensors in authorized environments helps; readings from a suspected root-compromised node require independent corroboration. Never deploy `strace`, privileged debug Pods, or `hostPID` DaemonSets into production just to "check drift."

### 9.5. When must a tiny change be investigated?

One extra temp file in `/tmp` does not carry the same risk as **one** new executable in `/app` or **one** ServiceAccount token read outside baseline. Prioritize by **protected asset**, confidence, attack technique, and actionability—not raw change counts.

## 10. Designing provenance-backed drift event schemas

### 10.1. Normalized schema for investigation

Structured drift events should preserve **source**, **baseline**, **object identity**, **changed path**, sanitized **expected/actual**, and timestamps:

~~~json
{
  "event_time": "2026-12-14T06:00:20Z",
  "ingest_time": "2026-12-14T06:00:23Z",
  "source_type": "gitops_live_comparison",
  "cluster_id": "training-cluster",
  "namespace": "training",
  "kind": "Deployment",
  "resource_name": "api",
  "resource_uid": "demo-uid-001",
  "baseline_commit": "training-reviewed-commit-v4",
  "baseline_policy_version": "restricted-v2",
  "changed_path": "spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation",
  "expected": false,
  "actual": true,
  "classification": "unapproved-security-drift",
  "provenance": "synthetic-training"
}
~~~

This is a **lesson schema**, not raw Kubernetes API audit output. Real drift detectors must preserve **who produced the source record**, query/diff methods, and trusted reference sources. Never accept `"classification":"unapproved-security-drift"` printed by an app itself as an authoritative Security verdict.

### 10.2. Protecting drift evidence data

Never dump raw Secret values, env vars, kubeconfigs, Authorization headers, or password-bearing command lines into `expected`/`actual`. For sensitive secrets/configs, log object references, versions, metadata, or keyed digests from authorized sources; restrict raw payload retrieval to separately authorized investigative roles.

### 10.3. Canonicalizing before comparison

Comparisons should:

1. Select policy-meaningful **field paths** rather than diffing entire serialized objects.
2. Apply approved defaulting/mutation rules; maintain a versioned mutator catalog.
3. Normalize numeric/boolean types and array order **only where semantics permit**, avoiding sorts that alter the meaning of `initContainers` or `command`.
4. Ignore noisy operational metadata like `managedFields`, timestamps, and UIDs when comparing spec semantics, while storing them separately as evidence.
5. Compare across matching resource/namespace/cluster and Pod generation/release.
6. Attach source revision and timestamp to diffs; if baselines are incomplete, report **UNKNOWN**, never MATCH.

**Common pitfall:** Two Pods containing identical `initContainers` in different order behave differently. Labels/annotations can be compared as maps; order-sensitive lists must never be blindly sorted just to cut noise.

## 11. Detection via Kubernetes API audits and controller events

### 11.1. Distinguish audit requests from post-change state

Kubernetes API audits log requests reaching the API server per configured policy and backend:

- `verb: patch/update/create/delete` and `objectRef` trace actors modifying Deployments/RoleBindings/Namespaces/NetworkPolicies.
- `user.username` and impersonation metadata identify the principal—yet **cannot prove** who controlled the credentials if a token leaked.
- `responseStatus.code` shows how the API handled the request; `200/201` does not prove Pods became Ready, and `403` does not prove no other request succeeded.
- `Metadata` audit level typically suffices for actor/time/action; `Request`/`RequestResponse` may capture sensitive payloads and require dedicated policies especially around Secrets.

**Kubernetes Events** describe scheduling, image pulls, probes, and evictions with TTLs and aggregation. They are **not** a complete log of API mutations. When a controller rapidly reconciles an object back, API audits still preserve **the attempted mutation** if retained by the backend.

### 11.2. Matrix of API resources requiring alerts

| Resource or subresource | Critical drift | Corroborating checks |
| --- | --- | --- |
| `deployments`/`statefulsets`/`daemonsets` | Changes to image, SA, `securityContext`, volumes, replicas | GitOps desired, controller revision/live |
| `pods`/`pods/ephemeralcontainers` | Debug containers, lifecycle, host access | PodSpec, audit, runtime exec |
| `roles`/`rolebindings` and cluster equivalents | Escalated Secret/`exec`/`cluster-admin` permissions | API audit + authorization policy review |
| `namespaces` | Changes to PSA `enforce`/`audit`/`warn` labels | GitOps/policies + negative admission tests |
| `configmaps`/`secrets` | Config/credential source edits | Metadata audit + versions/approved rotations |
| `networkpolicies` | Deleted/loosened egress/ingress restrictions | Desired NetworkPolicy + CNI enforcement |
| Admission webhooks/`ValidatingAdmissionPolicy` | Loosened/disabled image/privilege guardrails | API audit + negative admission tests |
| `nodes`/runtimeclass | Altered trust labels/handlers/scheduling | Platform-managed node inventory and cloud logs |

Never assume every resource is audited usefully: verify audit policy, stages, sinks, and ingestion health. An API request rejected at admission creates no Pod object, so querying live Pods alone misses the attempt.

### 11.3. Attributing owners and time windows

Retain audit `auditID`, request stage, resource UID/name, principal, `sourceIPs` (potentially behind NAT/proxies), `event_time`, and `ingest_time`. Correlate with deployment diffs, Git history, and CI releases. Proximity in timestamps **does not prove causality**; a stolen ServiceAccount token can call APIs from elsewhere under the same username.

## 12. Rule design: catching critical drift without paging on every change

### 12.1. High-priority scenarios

| Detection | Rule guidance | Routing |
| --- | --- | --- |
| Out-of-policy `privileged`/`hostPath` enabled | Single hard-gate breach on Pod template or live Pod | High/Critical by trust tier; do not wait for repeats |
| Disabled seccomp / drop ALL / `no-new-privileges` | Compare security fields against approved baseline | Immediate Security + Platform |
| Image digest differs from release | Verify approved digest/signature + `imageID`/provenance | Quarantine release if confirmed |
| SA/RBAC granted Secret/`exec`/cluster privileges | API audit + authorization diff | Security/IAM review |
| Namespace PSA `enforce` downgraded | Compare policy labels + API actor | High-impact single change |
| New shell/binary in minimal web workload | Runtime sensor + executable/path context | Investigate; do not auto-accuse |
| Frequent temp/cache changes in writable layer | Volume/overlay FIM aggregated by app profile | Dashboard/ticket; avoid pager storms |
| GitOps reconciliation suspended/out-of-sync | Reconciliation health + live diff | SRE/Security per environment |
| Node/CRI runtime config differs from golden image | Host inventory/cloud/attestation diff | Platform/Cloud; may require node replacement |
| Logs/audits/agents stop reporting | Heartbeat/ingest gap | Coverage alert; never treat silence as clean |

### 12.2. Pseudocode: `securityContext` drift

~~~text
RULE K8S_UNAPPROVED_SECURITY_CONTEXT_CHANGE
INPUT:
  approved_rendered_manifest + live_controller_spec + API_audit
NORMALIZE:
  compare only security-relevant fields after approved defaults/mutations
MATCH:
  (privileged == true)
  OR (allowPrivilegeEscalation != approved_false)
  OR (required_seccomp == RuntimeDefault BUT actual_unconfined)
  OR (required_drop_ALL BUT actual_caps_not_dropped)
  OR (unauthorized_hostPath_mount)
ENRICH:
  cluster, namespace, workload UID, template revision,
  Git commit, audit principal, approved change/exception/expiry,
  Pod placement/node trust tier, first/last seen
ACTION:
  always record finding; page when hard gate failed,
  otherwise route to owner review with evidence link
VALIDATE:
  positive tests for unauthorized changes;
  negatives for defaulting, approved sidecar, planned release;
  alert if source or comparator unavailable
~~~

This is pseudocode, not runnable Falco/Kyverno/Sigma syntax. When a field is omitted, semantics depend on API defaulting and Pod/container overrides; **never** equate `null` directly with `false` or `true` without understanding scope and admission/defaults.

### 12.3. File-change rules should combine path and behavior

~~~text
RULE UNEXPECTED_EXECUTABLE_WRITE
  IF trusted runtime sensor sees create/write/rename
  IN immutable application directory (/app, /usr/local/bin)
  AND workload class == hardened_web_app
  AND not within approved image-build/startup workflow
  THEN severity = high, investigate:
    process tree, executable hash, Pod UID, node,
    mount provenance, allowed writable volumes,
    image digest, network flows

RULE TEMP_DIR_WRITE
  IF path begins /tmp
  THEN aggregate by Pod UID/process; keep counters and
       alert only on executable behavior, unusual owner,
       sensitive file pattern or other threat evidence
~~~

Never treat `/tmp` as a harmless zone unconditionally; many payloads execute from temporary storage. Conversely, avoid paging on every benign cache write.

### 12.4. Reducing noise without dropping true positives

A well-tuned rule separates:

- **Approved drift** backed by ticket/commit and TTL.
- **Unapproved low-impact drift** routed to tickets.
- **Hard-gate drift** (privileged host access, IAM escalation, disabled runtime sensors) triggering escalated response.
- **Missing/UNKNOWN sources**, triggering coverage alerts rather than silent PASS.

Deduplicate by true event identity—for instance, `auditID + stage` for API audits and `Pod UID + field path + desired revision` for repeated comparator findings—while preserving unique actors, affected nodes, and timestamps. Never suppress an entire namespace simply because one valid service changes frequently.

## 13. Preventing drift via CI/CD, GitOps, and admission

### 13.1. Three mechanisms with distinct roles

| Mechanism | Pre / during / post deploy | What it protects | What it cannot protect alone |
| --- | --- | --- | --- |
| CI policy/scan/provenance | **Pre**-release | Manifests, image digests, signatures, SBOMs, config policies | Actors calling Kubernetes API outside CI |
| Kubernetes admission | **At** API create/update | Blocks Pods/RBAC/policies violating configured rules | Processes writing files post-container start |
| GitOps reconciliation | **Post** API change | Returns managed live state to Git desired state | Full history of transient mutations or node tampering |
| Runtime/FIM sensors | **During** container execution | Process/file/network anomalies, host/LSM denials | Integrity of Git/SBOM/signers |
| Kubernetes/cloud API audit | **At** API calls | Actor/verb/resource/status per policy | Container stdout or every guest syscall |
| Node image/IaC reconciliation | **From** node provisioning to upgrade | Runtime/kernel/bootstrap baselines | App logic or dynamic ConfigMap content |

Treat these layers as **defense in depth**. A tool labeled "drift detection" rarely holds authority or visibility to remediate every form of drift.

### 13.2. Baselines built from the same vetted build pipeline

Approved pipelines should emit/reference:

~~~text
Git reviewed commit
  ├─ rendered Helm/Kustomize YAML (with versions/values)
  ├─ approved image digest(s) and platform architecture
  ├─ provenance + signer identity policy
  ├─ SBOM / vulnerability gate result
  ├─ admission/security policy revision
  └─ release ID + owner + approval + change window

Live comparison:
  GitOps desired vs API spec
  image digest vs runtime imageID
  PodSpec vs node/runtime effective state
  projected config version vs approved config source
  Node image/runtime state vs managed node catalog
~~~

Never let a controller read live cluster manifests and commit them back to Git as the "baseline" without review. If CI, registries, GitOps controllers, or signing authorities are suspected compromised, **re-establish an independent root of trust** before letting automation repair drift.

### 13.3. Admission does not replace post-creation detection

Admission policies like PSA Restricted, ValidatingAdmissionPolicy/CEL, Kyverno, or Gatekeeper can block new Pods requesting `privileged`/`hostPath` or unlisted images (depending on rules). Still:

- Existing running Pods are not retroactively re-evaluated just because a new policy was added.
- Networks, volumes, and processes can change without calling Pod creation APIs.
- Mutating webhooks can alter specs before persistence and require side-effect checks.
- Misconfigured rules or bypassed/disabled webhooks degrade coverage.

Pair admission with **negative admission tests**, periodic live inventory scans, API audits, and runtime sensor coverage checks.

### 13.4. Automatic remediation can cause harm

GitOps auto-syncing drifted ConfigMaps/Deployments is helpful during normal operations, yet during incidents:

- Auto-reconciliation can **erase traces** of an actor who made and quickly reverted changes.
- A compromised PR can become the new desired state, causing reconciliation to **enforce malicious configs**.
- Reverting an app image when DB migrations did not roll back can corrupt data.
- Mis-quarantining a Node can push workloads onto pools lacking required security boundaries.
- Deleting/recreating Pods to clear runtime overlays destroys volatile forensic evidence.

Follow **detect → preserve evidence → assess impact → approve remediation → verify**, executing emergency containment per authorized playbooks.

## 14. Risk-based drift triage and remediation

### 14.1. Classify before acting

| Drift category | Examples | Priority order |
| --- | --- | --- |
| Expected/approved | Ticketed image rollout, valid projected Secret rotation | Log release/version; avoid false incidents |
| Benign but unreviewed | Wrong app version annotation, missing label | Ticket owner; fix pipeline/manifests |
| High-impact security | `privileged`/`hostPath` enabled, RoleBinding escalation | Preserve API audit, contain per policy, check scope |
| Suspicious runtime | New executable in `/app`, unexpected shell/egress | Runtime/node evidence, incident response, scoped isolation |
| Source-of-truth compromise | Git/CI signer/registry hijacked | Freeze releases; never auto-apply suspect sources |
| Node/kernel compromise | Host root, kubelet/CRI, CNI/LSM altered | Isolate/fence, review credentials, rebuild verified nodes |
| Monitoring gap | Collector dropped events, audit policy disabled | Coverage alert, restore instrumentation, mark unknown |

### 14.2. Verifiable investigation workflow

1. **Capture source and timestamps:** Cluster/namespace/resource UID, Pod UID/container ID/Node, event + ingest times, owner/change ticket.
2. **Verify baseline:** Are the Git commit/release artifact, signer/attestation, and current security policy still trustworthy?
3. **Verify divergence:** Compare desired/live/effective states, canonicalize defaults/mutations, distinguish rolling Pod revisions.
4. **Trace actor/vector:** API and cloud audits, `managedFields` as hints, controller logs, runtime FIM/process events.
5. **Assess blast radius:** Do other Pods share the image/Node/SA/PVC? Did drift open host/Secret/egress/data risks?
6. **Preserve evidence:** Snapshot sanitized file lists, manifest hashes, config metadata, audit IDs, baseline versions, and sensor provenance—never dump raw secrets.
7. **Contain if warranted:** Block traffic/egress, revoke credentials, quarantine Pods/Nodes per authorized runbook; never destroy evidence blindly.
8. **Remediate:** Reconcile via reviewed GitOps/manifests, rebuild images from verified source, redeploy rather than patching writable layers; reimage nodes from golden images upon node compromise.
9. **Verify:** Negative/positive admission tests, live PodSpec/`imageID`/Node, runtime FIM, identities/egress, app readiness/metrics, audit/sensor health.
10. **Postmortem:** Rule coverage/false positives, drift root cause, time-to-detect, residual risk, owners, and guardrails.

### 14.3. Synthetic case study

~~~text
10:00Z  Git desired: web@sha256:APPROVED; readOnlyRootFilesystem=true
10:03Z  API audit: operator@example.invalid PATCH Deployment web -> 200
10:04Z  Live template: readOnlyRootFilesystem=false
10:05Z  GitOps health: OutOfSync, auto-sync temporarily suspended
10:06Z  Runtime sensor: new shell from web process, unknown reason
10:08Z  Kubernetes Event: Pod Started on node worker-02
10:09Z  Security: suspects unauthorized drift; trust not yet established
~~~

**Observed:** API change succeeded, live security field weakened, GitOps suspended, shell event occurred. **Inferred:** The security downgrade may have enabled exploitation, yet we cannot yet prove the PATCH and shell share the same actor. **Unknown:** Why was auto-sync suspended? Which actual Node/Pod holds the image digest? Were KSA/cloud tokens exposed? Are admission/host sensors still healthy?

**Actions:** Preserve audit, GitOps history, Pod/Node mappings, and sensor records; verify approvals; contain ongoing risk; restore approved security controls via pipeline once root of trust is confirmed; rebuild workload images/Nodes if scope demands. Never merely delete `/tmp` and close the incident.

### 14.4. Remediation boundaries

A fresh Pod from a verified image running on a root-compromised node is **not** secure. A fresh node from a golden image running manifests from an attacker-modified GitOps repo **does not** restore app trust. If credentials leaked, replacing Pods does not revoke active external sessions. Remediate across a **wide enough trust boundary** supported by incident evidence rather than shrinking scope just to get Pods Running quickly.

## 15. Lab A — Detecting drift on offline JSON data

**Objective:** Create a synthetic vetted baseline, a matching live snapshot, and an out-of-policy modified live snapshot. Implement **positive** (valid match) and **negative** (drift blocked) checks while separating harmless metadata updates from weakened security fields.

**Prerequisites:** Bash, `jq`, `mktemp`; local scratch write permissions. **Requires no Docker/Kubernetes and no real Secrets**; creates no files inside projects or clusters. All image digests, commits, principals, and scenarios are synthetic.

### Step 1. Create lab directory

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/container-drift-offline.XXXXXX)"
cd "$LAB_DIR"
printf 'Training scratch: %s\n' "$LAB_DIR"
~~~

### Step 2. Baseline and snapshots

~~~bash
cat > approved.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "serviceAccount": "api-minimal",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": false,
    "readOnlyRootFilesystem": true,
    "dropAllCapabilities": true,
    "hostPath": false
  },
  "resourceVersion": "100",
  "approved_commit": "training-reviewed-v1"
}
JSON

cat > live-match.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "serviceAccount": "api-minimal",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": false,
    "readOnlyRootFilesystem": true,
    "dropAllCapabilities": true,
    "hostPath": false
  },
  "resourceVersion": "108",
  "approved_commit": "training-reviewed-v1"
}
JSON

cat > live-drift.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "serviceAccount": "api-admin",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": true,
    "readOnlyRootFilesystem": false,
    "dropAllCapabilities": true,
    "hostPath": true
  },
  "resourceVersion": "109",
  "approved_commit": "training-reviewed-v1"
}
JSON

for file in approved.json live-match.json live-drift.json; do
  jq -e '(.schema == 1) and (.security | type == "object")' "$file" \
    >/dev/null
done
echo "PASS: all three normalized snapshots parse and have schema"
~~~

This is a **normalized lab schema**, not literal Kubernetes Deployment YAML. `approved.json` is assumed trustworthy **only inside this exercise**; production baselines must come from Git/artifact catalogs with identity/signature verification rather than manual analyst entry.

### Step 3. Strip noisy metadata and diff critical fields

~~~bash
FILTER='{
  cluster,
  namespace,
  workload,
  image,
  serviceAccount,
  security
}'

jq -S "$FILTER" approved.json > baseline-core.json
jq -S "$FILTER" live-match.json > live-match-core.json
jq -S "$FILTER" live-drift.json > live-drift-core.json

# resourceVersion changed while security baseline stayed intact:
diff -u baseline-core.json live-match-core.json
echo "PASS: harmless resourceVersion change ignored"

# Changes to image, SA, or security must produce a diff:
if diff -u baseline-core.json live-drift-core.json; then
  echo "FAIL: risky changes were not detected" >&2
  exit 1
else
  status=$?
  if [ "$status" -eq 1 ]; then
    echo "PASS: unexpected desired/live drift detected"
  else
    echo "FAIL: diff command error, not a security detection" >&2
    exit 1
  fi
fi
~~~

`diff` exit `0` means identical, `1` means different, and any other exit code must FAIL. Filtering `resourceVersion` cuts noise—**never filter out image/SA/security fields**.

### Step 4. Assert each hard gate

~~~bash
jq -ne \
  --slurpfile approved approved.json \
  --slurpfile actual live-match.json '
  $approved[0] as $a | $actual[0] as $b |
  ($a.image == $b.image) and
  ($a.serviceAccount == $b.serviceAccount) and
  ($a.security == $b.security)
'
echo "PASS: approved snapshot matches"

if jq -ne \
  --slurpfile approved approved.json \
  --slurpfile actual live-drift.json '
  $approved[0] as $a | $actual[0] as $b |
  ($a.image == $b.image) and
  ($a.serviceAccount == $b.serviceAccount) and
  ($a.security == $b.security)
' >/dev/null; then
  echo "FAIL: dangerous drift passed hard gate" >&2
  exit 1
else
  status=$?
  if [ "$status" -eq 1 ]; then
    echo "PASS: changed image/SA/security rejected"
  else
    echo "FAIL: jq parsing/execution error" >&2
    exit 1
  fi
fi
~~~

**Expected:** `live-match.json` PASS; `live-drift.json` FAIL across image, SA, privilege escalation, writable rootfs, and `hostPath`. Varying `resourceVersion` proves metadata increments are **not** automatically security drift.

### Step 5. Classify and record evidence

| Condition | Match snapshot | Drift snapshot | Meaning |
| --- | --- | --- | --- |
| Approved image digest | Match | Mismatch | Artifact differs from release |
| ServiceAccount | `api-minimal` | `api-admin` | Privilege escalation risk |
| `allowPrivilegeEscalation` | `false` | `true` | Security downgrade |
| `readOnlyRootFilesystem` | `true` | `false` | Opens rootfs writes |
| `hostPath` | `false` | `true` | Host data exposure |
| `resourceVersion` | Differs from baseline | Differs from baseline | Metadata update; insufficient alone |

Production must compare **real live Kubernetes fields** per API semantics after defaulting/mutations rather than treating this simplified schema as an admission engine. A baseline captured from an already-compromised cluster is also untrustworthy.

### Step 6. Cleanup

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/approved.json" "$LAB_DIR/live-match.json" \
  "$LAB_DIR/live-drift.json" "$LAB_DIR/baseline-core.json" \
  "$LAB_DIR/live-match-core.json" "$LAB_DIR/live-drift-core.json"
cd /tmp
rmdir "$LAB_DIR"
~~~

**Lab A PASS:** All three records parse, authorized snapshot matches despite differing `resourceVersion`, drift snapshot fails **specifically on security/source fields**, and tool errors are never misread as successful detections.

## 16. Lab B — Docker: `docker diff` sees overlays yet misses tmpfs

**Objective:** On a Docker sandbox you own, create an intentional writable-layer change and read `docker diff`. Then run a read-only-rootfs container with `/tmp` mounted on `tmpfs` to prove **a write occurred without appearing in the overlay diff**.

**Prerequisites:** Docker Engine/CLI in Linux container mode, Bash/WSL/macOS shell, and `busybox:1.36` from an appropriate sandbox registry/trust policy. Production must pin verified digests. Lab requires no `privileged`, root, host mounts, sockets, container networking, or Secrets.

### Step 1. Verify Docker daemon/context

~~~bash
set -euo pipefail
docker context show
docker version
docker info --format 'Server={{.ServerVersion}} Driver={{.Driver}}'

# MANDATORY: confirm daemon is local sandbox, not remote production.
docker pull busybox:1.36
LAB_DIR="$(mktemp -d /tmp/docker-drift-lab.XXXXXX)"
OVERLAY="drift-overlay-$(date +%s)-$$"
TMPFS="drift-tmpfs-$(date +%s)-$$"
~~~

If Docker context points to a multi-user or production daemon, **stop**. Never change daemon drivers/containerd configs for the lab. Never run `docker system prune`.

### Step 2. Write a benign file to the writable layer

~~~bash
docker create \
  --name "$OVERLAY" \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -ec 'printf "training-only\n" > /tmp/drift-lab-overlay.txt'

docker start -a "$OVERLAY"
test "$(docker inspect "$OVERLAY" --format '{{.State.ExitCode}}')" = "0"

docker diff "$OVERLAY" | tee "$LAB_DIR/overlay.diff"
grep -Eq '^A /tmp/drift-lab-overlay.txt$' "$LAB_DIR/overlay.diff"
echo "PASS: writable layer reports a newly added file"
~~~

**Expected:** `A /tmp/drift-lab-overlay.txt` and `State.ExitCode=0`. `docker diff` may also emit incidental paths depending on image/driver; **never** treat every line as an attack. This proves Docker observed a file added to the writable layer—not malicious attribution or data-plane integrity.

### Step 3. Read-only rootfs permitting `/tmp` via tmpfs

~~~bash
docker create \
  --name "$TMPFS" \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -ec '
    printf "training-only-tmpfs\n" > /tmp/drift-lab-tmpfs.txt
    test -r /tmp/drift-lab-tmpfs.txt
    cat /tmp/drift-lab-tmpfs.txt
  '

docker start -a "$TMPFS"
test "$(docker inspect "$TMPFS" --format '{{.State.ExitCode}}')" = "0"

docker inspect "$TMPFS" \
  --format 'ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} Tmpfs={{json .HostConfig.Tmpfs}}'

docker diff "$TMPFS" | tee "$LAB_DIR/tmpfs.diff"
~~~

**Expected:** The process writes/reads cleanly on `tmpfs`, yet `/tmp/drift-lab-tmpfs.txt` **does not appear** in the writable image-layer diff. A read-only rootfs **does not prevent writes** to separate `tmpfs` mounts. `noexec` restricts executing binaries from `tmpfs` per mount semantics, yet does not replace seccomp/network/identity controls.

### Step 4. Negative assertion against false conclusions

~~~bash
if grep -Fq '/tmp/drift-lab-tmpfs.txt' "$LAB_DIR/tmpfs.diff"; then
  echo "CHECK DRIVER: tmpfs path unexpectedly reported; do not infer coverage"
else
  echo "PASS: tmpfs file does not appear in image-layer diff"
fi

printf 'Overlay changed records: '
wc -l < "$LAB_DIR/overlay.diff"
printf 'Tmpfs layer changed records: '
wc -l < "$LAB_DIR/tmpfs.diff"
~~~

If the `tmpfs` file appears under a different runtime, inspect the storage driver and actual mounts rather than claiming a compromise failed the test. If `docker diff` errors completely, never mark PASS since evidence is absent. **Never** extrapolate one driver's behavior to every CRI/containerd/Pod runtime.

### Step 5. Two detection limitations to capture

| Check | Permitted conclusion | Unwarranted conclusion |
| --- | --- | --- |
| Overlay file shows `A` | A file appeared in the writable layer | File was created by an attacker |
| RO rootfs + `tmpfs` writable | `tmpfs` mount is writable independently of rootfs | Entire container is immutable |
| `docker diff` lacks `tmpfs` file | Layer diff does not see that `tmpfs` file | Zero data tampering occurred |
| Container runs non-root / drop ALL | Privileges reduced inside lab | Container cannot be exploited |
| `docker inspect` shows RO rootfs | Engine reports that runtime setting | Host/volumes/DBs remained unchanged |

To monitor volume/PVC modifications, deploy FIM or storage audits **appropriate for that mount type**, not `docker diff` alone. Identifying process writers and timestamps requires runtime sensors/audits, which `docker diff` lacks.

### Step 6. Clean up lab containers only

~~~bash
docker rm "$OVERLAY" "$TMPFS"
rm -f "$LAB_DIR/overlay.diff" "$LAB_DIR/tmpfs.diff"
rmdir "$LAB_DIR"
~~~

Never purge daemon-wide images/caches or delete other containers. If cleanup errors, verify lab names/IDs before retrying—never run `docker rm -f $(docker ps -aq)`.

**Lab B PASS:** Demonstrated overlay addition, successful RO/`tmpfs` execution, `docker diff` blind spot identification, and avoided mislabeling benign file writes as compromises.

## 17. Lab C — `kind`: detecting API drift and restoring desired state

**Objective:** On an isolated local `kind` Kubernetes cluster, create a PSA Restricted namespace and a baseline Deployment manifest. Apply a benign **out-of-band** edit to a Pod template annotation, detect it with `kubectl diff`, and restore the baseline. Run a server-side dry-run of a `privileged` Pod to prove admission blocks **real security downgrades** without spawning dangerous Pods.

**Prerequisites:** `kind`, Docker/container engine supporting `kind`, `kubectl`, Bash/WSL/Linux, and local cluster creation permissions. Never use a production cluster. `busybox:1.36` is a practice tag lacking signature verification; production must pin approved digests.

### Step 1. Create dedicated cluster and lock context

~~~bash
set -euo pipefail
LAB_CLUSTER="container-drift-lesson"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/kind-drift-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster already exists; do not overwrite" >&2
  exit 1
fi

cat > kind-config.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
YAML

kind create cluster --name "$LAB_CLUSTER" --config kind-config.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Warning:** `kind create cluster` may switch your kubeconfig current context. **Every Kubernetes command in this lab passes `--context "$CTX"`** to protect other clusters. If Nodes go NotReady, cluster names collide, or the API is unreachable, stop rather than switching contexts.

### Step 2. Create PSA Restricted namespace

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: drift-training
  labels:
    owner: container-drift-lesson
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace drift-training --show-labels
~~~

The `pod-security.kubernetes.io/audit` label governs Pod Security Admission and audit annotations—it **does not enable a control-plane API audit backend**. This lab never modifies enterprise audit policies or security logging.

### Step 3. Create baseline non-root Deployment

~~~bash
cat > deployment.yaml <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drift-demo
  namespace: drift-training
  labels:
    app: drift-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: drift-demo
  template:
    metadata:
      labels:
        app: drift-demo
      annotations:
        security.training.example.invalid/config-revision: "reviewed-v1"
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36
          command: ["sh", "-ec"]
          args:
            - |
              echo '{"level":"INFO","event":"training_started"}'
              exec sleep 3600
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -r /proc/1/status"]
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 128Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f deployment.yaml
kubectl --context "$CTX" apply -f deployment.yaml
kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo -o wide
~~~

**Expected:** Deployment gets one Ready Pod, PSA Restricted permits the config, and the image pulls cleanly. The probe checks a lab process—it measures neither business correctness nor public image signatures.

### Step 4. Record initial Pod identity and baseline check

~~~bash
kubectl --context "$CTX" -n drift-training get pods \
  -l app=drift-demo -o json |
  jq -r '.items[].metadata.uid' > "$LAB_DIR/before-pod-uid.txt"

# Desired and live were just applied, so zero diff is expected.
if kubectl --context "$CTX" diff -f deployment.yaml; then
  echo "PASS: desired and live deployment agree after apply"
else
  code=$?
  echo "CHECK: initial diff returned exit code $code" >&2
  echo "Inspect defaulting/mutation/RBAC/API conditions before continuing" >&2
  exit 1
fi
~~~

**If a diff appears immediately:** Check mutating admission/defaults, client/server versions, and field ownership. Never wildcard-ignore all diffs; understand differences before proceeding.

### Step 5. Simulate an out-of-Git edit via Pod template annotation

~~~bash
kubectl --context "$CTX" -n drift-training patch \
  deployment drift-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"security.training.example.invalid/config-revision":"unreviewed-v2"}}}}}'

kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/config-revision}{"\n"}'
~~~

**Expected:** Live template holds `unreviewed-v2` while `deployment.yaml` on disk holds `reviewed-v1`. Because the Pod template changed, the controller may assign a new Pod UID even though images/privileges stayed identical. This is **intentional lab drift**, not an attack technique or security downgrade, used to verify detection.

### Step 6. Positive drift detection and exit code handling

~~~bash
# Diff compares desired manifest against live API state
# WITHOUT modifying the object (dry-run comparison).
if output="$(kubectl --context "$CTX" diff -f deployment.yaml 2>&1)"; then
  echo "FAIL: expected template drift was not observed" >&2
  exit 1
else
  code=$?
  printf '%s\n' "$output"
  if [ "$code" -eq 1 ] &&
     printf '%s\n' "$output" | grep -Fq 'config-revision'; then
    echo "PASS: live Deployment differs from reviewed template"
  else
    echo "FAIL: tool/RBAC/admission error is NOT a drift finding" >&2
    exit 1
  fi
fi
~~~

**Expected:** `kubectl diff` exits `1` showing the `config-revision` annotation diff. Any other code (such as API unreachable or unauthorized) is **FAIL/UNKNOWN**, never "drift detected."

### Step 7. Restore baseline on the lab cluster

~~~bash
# ONLY on the verified kind cluster; never apply to production.
kubectl --context "$CTX" apply -f deployment.yaml
kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/config-revision}{"\n"}'

if kubectl --context "$CTX" diff -f deployment.yaml; then
  echo "PASS: live Deployment returned to reviewed baseline"
else
  code=$?
  echo "FAIL: baseline still differs or query failed (code $code)" >&2
  exit 1
fi

kubectl --context "$CTX" -n drift-training get pods \
  -l app=drift-demo -o json |
  jq -r '.items[].metadata.uid'
~~~

**Expected:** `config-revision` reverts to `reviewed-v1` and `kubectl diff` exits `0`. Extra Pod revisions/UIDs appear due to the two template updates. Direct `kubectl apply` here demonstrates mechanics only; production changes should go through **reviewed GitOps/CI flows** or audited break-glass with impact checks.

### Step 8. Negative security test — privileged Pod via server-side dry-run only

~~~bash
cat > forbidden.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: drift-training
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

# NEVER actually apply or create this Pod.
if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f forbidden.yaml 2>&1)"; then
  echo "FAIL: privileged Pod unexpectedly accepted" >&2
  exit 1
else
  code=$?
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eq 'PodSecurity' &&
     printf '%s\n' "$output" | grep -Fq 'privileged'; then
    echo "PASS: restricted PSA rejects privileged Pod"
  else
    echo "FAIL: denial was not demonstrated; investigate code=$code" >&2
    exit 1
  fi
fi
~~~

**Expected:** The API server rejects the dry-run request due to Pod Security Restricted. Network/RBAC/YAML syntax errors **do not count** as a negative test PASS. Rejected manifests **never become running Pods**, so no container runtime logs exist; detecting attempts via SIEM requires an active audit backend capturing those requests.

### Step 9. Events, Pod runtime, and evidence limitations

~~~bash
kubectl --context "$CTX" -n drift-training get events \
  --sort-by=.lastTimestamp
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo -o wide
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo \
  -o json | jq '[.items[] | {
      uid: .metadata.uid,
      node: .spec.nodeName,
      image: .spec.containers[0].image,
      imageID: (.status.containerStatuses[0].imageID // "not reported"),
      rootfsRO: .spec.containers[0].securityContext.readOnlyRootFilesystem,
      privileged: .spec.containers[0].securityContext.privileged
  }]'
~~~

**Bounded conclusion:** This lab proves desired/live drift, controller reconciliation on apply, and admission denial. It **does not** prove image tag signers/provenance, host kernel integrity, whether a Kubernetes API audit backend logged requests, or absence of runtime filesystem tampering. Events expire via TTL; never mistake Events for API audits.

### Step 10. Clean up the exact cluster and scratch folder

~~~bash
kind delete cluster --name container-drift-lesson

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/kind-config.yaml" "$LAB_DIR/namespace.yaml" \
      "$LAB_DIR/deployment.yaml" "$LAB_DIR/forbidden.yaml" \
      "$LAB_DIR/before-pod-uid.txt"
cd /tmp
rmdir "$LAB_DIR"
~~~

Never run `kubectl delete pods --all -A` or `docker system prune`. **Lab C PASS:** Baseline matches, annotation drift caught with exit `1`, baseline restored with exit `0`, privileged dry-run rejected by PodSecurity, zero dangerous Pods created.

## 18. Lab D — Read-only: auditing drift via evidence in an authorized cluster

**Objective:** Capture readable workload/Pod/runtime details, identify baseline sources to request from Platform, and spot gaps between API state and runtime state. This lab **modifies zero** Deployments, Pods, Nodes, admission rules, GitOps repos, or Secrets.

**Prerequisites:** `kubectl`, `jq`, and an authorized context/namespace. If RBAC denies access, mark **NOT VERIFIED**—never switch contexts or request `cluster-admin` just to complete the exercise.

### Step 1. Verify permissions and context

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
DEPLOY="APPROVED_DEPLOYMENT"
POD="APPROVED_POD"

kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i get nodes
~~~

Seeing `no` for `get secrets` is normal under least privilege. Never escalate permissions, run `kubectl config view --raw`, or read service-account tokens.

### Step 2. Read targeted security fields of the Deployment

~~~bash
kubectl get deployment "$DEPLOY" -n "$NS" -o json |
  jq '{
    name: .metadata.name,
    namespace: .metadata.namespace,
    generation: .metadata.generation,
    observedGeneration: .status.observedGeneration,
    desiredImages: [
      .spec.template.spec.containers[] |
      {name, image, securityContext}
    ],
    serviceAccount: .spec.template.spec.serviceAccountName,
    automountToken: .spec.template.spec.automountServiceAccountToken,
    runtimeClass: .spec.template.spec.runtimeClassName,
    volumes: [
      .spec.template.spec.volumes[]? |
      {name, type: (keys - ["name"])}
    ]
  }'
~~~

The `jq` filter **projects only selected fields**, omitting `env`, `envFrom`, `Secret.data`, and credentials. Volume names, images, namespaces, and SAs remain internal metadata needing proper sharing permissions. `observedGeneration` indicates whether the controller processed the latest generation—it **does not** prove valid image signatures or secure workloads.

### Step 3. Compare controller desired state with the running Pod

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    podUID: .metadata.uid,
    namespace: .metadata.namespace,
    name: .metadata.name,
    ownerReferences: .metadata.ownerReferences,
    node: .spec.nodeName,
    phase: .status.phase,
    podImages: [.spec.containers[] | {name, image}],
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, image, imageID, restartCount, ready}
    ]
  }'

kubectl get events -n "$NS" --sort-by=.lastTimestamp
~~~

**Interpretation:** PodSpec `image` and runtime-reported `imageID` may format tags/digests/manifests differently; verify against release catalogs and platform architectures. If a Pod belongs to an older rollout revision, differing from the controller template may be expected. `ownerReferences`/ReplicaSet revisions and Pod UIDs prevent comparing mismatched objects.

### Step 4. If node-scoped reads are granted, extract essential metadata only

~~~bash
NODE="APPROVED_NODE"

kubectl get node "$NODE" -o json |
  jq '{
    name: .metadata.name,
    providerID: .spec.providerID,
    osImage: .status.nodeInfo.osImage,
    kernel: .status.nodeInfo.kernelVersion,
    kubelet: .status.nodeInfo.kubeletVersion,
    runtime: .status.nodeInfo.containerRuntimeVersion,
    conditions: [
      .status.conditions[]? |
      {type, status, reason}
    ]
  }'
~~~

**Limitations:** Node status is largely reported by kubelet and is not independent if host compromise is suspected. Golden images, launch templates, cloud IAM, and attestations must come from trusted platform/cloud control planes.

### Step 5. Build a coverage matrix keeping secrets out of reports

| Investigation question | Data source | Permitted conclusion |
| --- | --- | --- |
| Which Git desired spec/version applies? | Reviewed GitOps render + commit from release owner | VERIFIED / NOT VERIFIED / UNKNOWN |
| Did live API controller diverge from Git? | Sanitized field diff + reconciliation status | MATCH / DRIFT / UNKNOWN |
| Who requested Deployment/RBAC/Secret edits? | Kubernetes API audit / CI approvals | KNOWN ACTOR / NO RECORD / UNKNOWN |
| Which Pods and Nodes received the release? | Pod UID, ownerRef, `imageID`, Node | OBSERVED WITH LIMITATIONS |
| Did overlays/files/volumes change? | Runtime/FIM/storage sources | OBSERVED / NOT OBSERVED / NOT MONITORED |
| Did runtime/node drift from golden image? | Node image/cloud inventory/CRI health | VERIFIED / NOT VERIFIED / UNKNOWN |
| Are audits/agents active with retention? | Collector health + backend telemetry | HEALTHY / DEGRADED / UNKNOWN |
| Are log/Secret reads authorized? | `kubectl auth can-i` + access owner | AUTHORIZED / NOT AUTHORIZED |

**Lab D PASS:** Distinguishes API state from runtime/host evidence, never assumes "zero drift" without telemetry, reads zero raw Secret values, and leaves all production resources untouched.

## 19. Verifying and responding to drift in the update/remediation lifecycle

### 19.1. Before fixing drift

1. **Selectively pause autopilot** if auto-remediation might destroy evidence or widen damage; never turn off GitOps/audits indefinitely.
2. Capture current state and provenance-backed baseline, actor/change ticket, object UID/generation, and Pod/Node/volume identities.
3. Classify whether drift occurred in **Git/API** or **runtime/host/storage**; each demands a different investigative path.
4. Assess impact on security, customers, PDB/capacity, data consistency, and privileges.
5. Verify root of trust: if Git/registry/CI is suspected compromised, **never auto-sync** back to the suspect source.

### 19.2. Remediation options by layer

| Drift layer | Common remediation path | What to verify |
| --- | --- | --- |
| Helm/Kustomize/Deployment outside Git | Review & merge desired config; GitOps sync or approved rollback | Admission, rollout, image digest, user traffic |
| Image/OCI bytes outside release | Freeze release, verify signers, rebuild/pull approved digest, redeploy | CI/registry trust, vulnerable signatures, node placement |
| New file/binary in writable layer | Preserve evidence, isolate workload, replace from signed image | Node/SA/volume compromise, persistence |
| Secret/ConfigMap version | Approved rotation/reconciliation + app reload/rollout as needed | KSA/IAM, zero raw secrets in logs, active config |
| RBAC/PSA/NetworkPolicy downgrade | Immediate policy review, restore guardrails, audit actor | API audit, prior resource exposure, existing Pods |
| Node/CRI/host drift | Quarantine/fence if compromise suspected; rebuild verified node | Golden image, kubelet identity, CSI/data safety |
| Monitoring/audit policy drift | Restore collection/policy and log blind window | Heartbeat, staging tests, dropped logs |

**Never use "`kubectl exec` and edit files in-place" as a primary remediation path**: Pod rescheduling wipes edits, signed artifacts drift, and controllers recreate faulty state. If an approved live containment edit occurs, open a ticket, preserve evidence, and ship a fresh immutable release.

### 19.3. Post-fix verification

Complete remediation requires at least:

- **Baseline:** rendered desired state and approved commits hold no unreviewed edits.
- **API:** controller/Pod/security fields match policy, API audits captured changes, reconciliation is healthy.
- **Runtime:** new Pod UID/`imageID`/Node trust tier verified; process/FS/volume behavior shows no confirmed IOCs.
- **Identity/data:** permissions and credentials audited; zero out-of-policy host mounts/network paths; data integrity preserved.
- **Functionality:** app readiness, metrics/latency/error budgets, and storage/DBs healthy.
- **Observability:** audit/FIM/host sensors/collectors drop zero data post-rollout with assigned monitoring owners.
- **Regressions:** positive/negative tests covering the detected drift and adjacent guardrails.

### 19.4. Never delete drift evidence after reconciliation

Live objects may snap back to baseline within seconds while exposure already occurred during that window. Retain API audits, change records, security telemetry, and historical Pod states. If credentials or data were accessed during drift, **reconciliation does not undo what happened**. Post-incident investigations need full timelines and per-source confidence levels.

## 20. Runbook: detecting out-of-process security changes

### 20.1. Triggers

Use this runbook upon observing any of:

- Deployment/StatefulSet/DaemonSet template `image`, `securityContext`, SA, mounts, or policies diverging from approved Git releases.
- Kubernetes API audit records editing RBAC, PSA labels, admission policies, webhooks, NetworkPolicies, or controllers without a change ticket.
- FIM/runtime agents flagging new executables/configs in supposedly immutable paths, or shells/egress outside workload profiles.
- Actual container `imageID`/digest mismatching the release catalog or unexpected registry retagging.
- GitOps reconciliation suspended, webhooks disabled, or runtime sensors going silent after a control-plane change.

### 20.2. Ten-step triage playbook

| Step | Questions and actions | Evidence to retain |
| --- | --- | --- |
| 1. Scope | Which cluster/namespace/workload/Node/Pod UID? | Identifiers, UTC timestamps, owners |
| 2. Source | Alert from GitOps diff, API audit, file sensor, or app log? | Provenance/collector/query, source health |
| 3. Baseline | Which Git commit/chart/version/OCI digest/policy was approved? | Release approvals, artifact/signature references |
| 4. Compare | Which fields differ; any valid defaulting/sidecar/rollout? | Sanitized desired/live/effective diff |
| 5. Actor | Who issued the API change; any cron/operator/mutator involved? | `auditID`/principal/verb/status, GitOps sync history |
| 6. Risk | Any `privileged`, `hostPath`, SA escalation, exfil, or data-write risk? | Threat model, affected trust boundaries |
| 7. Preserve | Need volatile file/process/Node evidence before destruction? | Restricted evidence store, chain of custody |
| 8. Contain | Restrict access/egress, revoke identities, or quarantine Nodes per plan? | Incident commander approval + cloud/cluster control logs |
| 9. Restore | Reconcile Git/CI, rebuild signed image, replace Pod/Node, fix RBAC/volumes | Approved change, rollout, verifier reports |
| 10. Validate | Do source + live + runtime + IAM + data + SLO + monitoring PASS? | Post-change diff, negative tests, incident sign-off |

Never run destructive containment commands automatically in production. If node host root compromise is suspected, never trust a single `kubectl get pod` or same-node sensor telemetry to declare the host clean.

### 20.3. Confidence-aware drift report template

~~~text
Case ID: DRIFT-TRAINING-007
Severity / impact: ...
Owner / incident commander / reviewers: ...
Asset classification / trust tier: ...
Observed change:
  Cluster / namespace / resource kind-name-UID:
  Field path(s) / expected vs actual (no raw secrets):
  First seen / last seen UTC:
Baseline:
  Git commit + rendered manifest revision:
  Image digest/signature/provenance policy:
  Known admissible defaults/mutators:
Live evidence:
  API audit ID/principal/verb/status:
  Pod UID/container ID/Node:
  FIM/LSM/CRI/container log reference:
Change approval or exception ticket + TTL:
Conclusion:
  Observed / inferred / unknown:
  Data source gaps / clock skew / node trust:
Response:
  Containment / credentials / data integrity:
  Remediation Git/CI/Node/volume action:
Validation:
  Policy negative test / runtime check / SLO:
  Post-change sensor health and residual risk:
Case evidence location and access policy:
~~~

Keep "not observed" and "unknown" fields intact when data is missing; never overwrite with PASS simply because desired/live diffs cleared.

### 20.4. Workflow on suspected image tampering

1. Preserve image digests and registry events; record verifiable Pod UID/Node/container `imageID`s.
2. Inspect tag mutations, signer identities, CI provenance, SBOM/vulnerability policies, and registry push/retag permissions.
3. If builder/key/registry compromise is suspected, freeze releases and verify from an independent root of trust.
4. Quarantine affected workloads per impact; audit Secrets/SA/node data exfiltration.
5. Build/verify a fresh image from clean source, pin digest, sign/attest per policy, and deploy via approved pipelines.
6. Verify live `imageID`/revisions, admission, runtime FIM/egress, app data, and monitoring; never assume a 64-hex digest syntax means verified.

### 20.5. Workflow on anomalous file drift

1. Record file path/mount source (overlay, `tmpfs`, `emptyDir`, PVC, `hostPath`), file hash/metadata where safe, and time window.
2. Inspect modified process/UID/cgroup/Pod UID, runtime privileges, and network behavior; avoid executing suspect files.
3. If the process can write to shared PVCs or host mounts, assess blast radius beyond the Pod.
4. Preserve evidence per IR plan; do not delete files before investigation if doing so destroys forensic signals.
5. Rebuild container images from verified sources, replace workloads and credentials as needed, and restore volume data via owner/backup/CSI workflows.
6. Check sensor health/false negatives and refine FIM rules so executions or writes across alternate mounts are caught.

## 21. Common diagnostic and response pitfalls

### 21.1. "Pod is Running, so there is no drift"

Pod phase `Running` only means the Pod bound to a Node and has containers running/initializing per Kubernetes status. It proves neither OCI signatures, Git desired match, process behavior, Pod IAM, nor host integrity. Require live specs, source/provenance, and runtime evidence.

### 21.2. "Tag didn't change, so the image didn't change"

Mutable tags can resolve to different digests at pull time. Conversely, `imageID` may show a per-platform manifest differing from the signed multi-platform index. Understand registry indexes/manifests and verified release catalogs.

### 21.3. "One `docker diff` line proves compromise"

Applications write normal caches, temp files, and logs. `docker diff` omits actors, lacks temporal context, and misses mounted volumes. Inspect processes, mounts, filename patterns, app design, and independent evidence before escalating severity.

### 21.4. "Empty `docker diff` proves an immutable filesystem"

It misses `tmpfs`/volume writes, memory-only process behavior, network calls, and host-level tampering. Lab B proved `/tmp` stays writable under RO rootfs via `tmpfs` without showing in layer diffs.

### 21.5. "GitOps reconciled, so the incident ended"

Live state may revert to desired, yet an attacker may have already read Secrets, edited RBAC, or exfiltrated data. API audits and runtime evidence reveal the window. Assess impact, rotate credentials, and verify post-remediation trust.

### 21.6. "Just ignore `managedFields`"

`managedFields` creates noise in full-YAML diffs, yet other fields are also defaulted/injected. Conversely, overly broad ignore rules hide real image/security changes. Field manager strings also do not authenticate human actors—check API audits.

### 21.7. "Pod-level `securityContext` tells the full privilege story"

Inheritance/overrides happen at container scope, Linux defaults fill gaps, and `RuntimeClass`/host policies alter sandbox behavior. Verify effective PodSpecs and authorized node/runtime telemetry rather than trusting one boolean.

### 21.8. "ConfigMap updated, so every container updated"

Env vars normally stay frozen in running processes. Projected volumes suffer propagation delays and apps may not reload. `subPath` generally skips dynamic updates entirely. Verify source/version/app reload/rollout without reading raw Secrets.

### 21.9. "Zero Events = zero changes"

Kubernetes Events have TTLs and aggregation, whereas API audits follow dedicated policies/backends. Missing sources indicate coverage gaps. Combine API audits, Git history, and controller logs instead of guessing.

### 21.10. "Mute the sensor to cut noise"

Disabling an agent drops alerts to zero while risk climbs. Monitor heartbeats, drop/ingest lag, policy drift, agent DaemonSet/Node coverage, and rollback processes. Timeboxed notification silences must never drop raw evidence collection.

### 21.11. "Node replacement / rollout restart clears the root cause"

New containers running the same vulnerable digest/config—or landing on compromised nodes—stay exposed. Verify trust roots, signers, Node images, IAM/data reviews, and recovery checks before reopening traffic.

### 21.12. "Just run `kubectl apply` directly in production to fix fast"

Direct edits create fresh drift, risk outages, or erase forensic tracks. Production fixes must pass audited GitOps change approvals or break-glass workflows respecting PDB/storage/data risks with verified safe rollbacks.











## 22. Drift detection system acceptance checklist

| Control group | Verification question | PASS evidence |
| --- | --- | --- |
| Ownership | Does every baseline have app/platform/Security owners? | Catalog, change approvals |
| Trust root | Are Git/CI/registry/signing protected? | Signature/provenance policy |
| Desired source | Which reviewed Git commit/chart/values produced the manifest? | Commit, rendered snapshot, release ticket |
| Scope | Are cluster/namespace/resource UID/trust tier recorded? | Source inventory and ownership |
| Image identity | Digests pinned rather than mutable tags? | Verified OCI index/platform digests |
| Source provenance | Signer identity/builder/source verified? | Verification report/trust roots |
| SBOM/scans | Image/component policies satisfied? | SBOM, vulnerability review |
| Defaulting/mutation | Does comparator understand API defaults and approved sidecars? | Canonicalization golden tests |
| Spec controls | Compares image, SA, `securityContext`, volumes, host access? | Field selection and test matrix |
| External policies | Tracks RBAC, PSA, admission, NetworkPolicies? | Approved state + API audit |
| Config updates | Env/projection/`subPath`/CSI rotation handled accurately? | Source-to-app tests |
| Node trust | Golden image/kernel/CRI/kubelet/RuntimeClass baselined? | Platform inventory + Node audit |
| Effective runtime | UID/capabilities/seccomp/LSM verifiable? | Authorized runtime evidence |
| Overlay FIM | Rules cover sensitive executables/configs? | Positive/negative file-change tests |
| Mounted data | PVC/`tmpfs`/CSI sources have fitting telemetry? | Mount coverage map |
| Process events | Unexpected processes/egress observed? | Runtime agent tests |
| API audit | Resources/stages/actors/statuses and sinks active? | Sanitized audit sample + source health |
| GitOps | Sync/out-of-sync/paused monitored? | Controller alerts and desired/live diffs |
| Time/provenance | Event/ingest UTC, Pod UID/container ID/Node accurate? | Correlation tests |
| Dedup/noise | Defaults/temp files never trigger false incidents? | Analyst dispositions and FP tests |
| High-impact alarms | `privileged`/`hostPath`/SA escalations caught immediately? | Security regression tests |
| Missing data | Collector/audit health has dedicated alerts? | Heartbeat/drop/latency |
| Secrets and PII | Diffs/logs never leak raw tokens/envs/bodies? | Redaction tests and RBAC reviews |
| Retention | Audits/history survive auto-reconciliation? | Evidence storage/retention/ACLs |
| Auto-remediation | Reviewed/reversible while preserving evidence? | GitOps/IR change procedures |
| Workload recovery | Verified images/Nodes/identities/data; no hot overlay edits? | Rebuild provenance, rollout validation |
| Production safety | Destructive tests kept off production? | Sandbox reviews |
| Incident response | Alerts link runbooks, owners, and severity/TTL exceptions? | Incident drills and case records |
| Post-change tests | Security/functional/operational checks PASS? | Diffs, policy denials, SLOs, sensor health |
| Coverage gaps | `UNKNOWN` items have owners and follow-ups? | Gap register + remediation |

**Acceptance criteria:** Demonstrate **one valid change producing zero false alerts**, **one out-of-policy security drift caught**, **one non-image-layer change recognized as a blind spot**, and **one verified remediation**. Never equate missing sources/permissions with PASS.

### 22.1. Four-lab evidence matrix

| Lab | Positive test | Negative test | Limitations |
| --- | --- | --- | --- |
| A — JSON offline | Baseline/live match despite differing `resourceVersion` | Image/SA/security diffs rejected | Synthetic schema; does not verify Git |
| B — Docker layer/tmpfs | Overlay file appears in `docker diff` | Empty diff does not prove zero changes | Misses volumes and actors |
| C — `kind` | Diff detects patch and returns to match | PSA dry-run rejects `privileged` | No SIEM/audit backend or image signing |
| D — read-only | Inventories spec/`imageID`/Node/RBAC scope | Unknowns never treated as zero drift | Does not verify CI signers/cloud/host |

### 22.2. Evidence access permissions

App owners may view sanitized app logs and release/Deployment diffs; platform/SRE hold permissions for kubelet/CRI/Nodes; Security/IR inspect API audits/runtime detections per incident scope; supply-chain owners verify image signatures and provenance; data owners check PVCs/backups. **Never grant default access to raw Secrets, node credentials, or customer data solely to review drift.**

## 23. Self-assessment questions

### 23.1. Conceptual questions

**Q1.** How does configuration drift differ from a planned, authorized change?

**Q2.** Why shouldn't you compare `kubectl get deployment -o yaml` byte-for-byte with Helm sources?

**Q3.** Does a changed `resourceVersion` prove `securityContext` changed?

**Q4.** Is `managedFields.manager` an authenticated human identity?

**Q5.** Git specifies digest A while live Deployment specifies digest B: which drift layer is this?

**Q6.** Image tag `api:stable` stayed the same, yet a new Pod's `imageID` differs from an old Pod's; why?

**Q7.** What does an OCI digest prove, and why are signatures/provenance still needed?

**Q8.** Does a passing SBOM scan prove the writable layer contains no new binaries?

**Q9.** Is `docker diff` reporting `A /tmp/report.txt` sufficient to conclude an attacker is present?

**Q10.** Why can `docker diff` miss files written to `tmpfs` or PVCs?

**Q11.** Does `readOnlyRootFilesystem: true` block all file writes inside a container?

**Q12.** When a ConfigMap updates, do running processes' env vars update automatically?

**Q13.** Does a changed projected ConfigMap volume prove the app reloaded it?

**Q14.** Why does `subPath` matter when tracking ConfigMap/Secret updates?

**Q15.** Does a Kubernetes `Started` Event record the actor who patched the Deployment?

**Q16.** If GitOps auto-fixes drift within seconds, which sources still preserve the investigation?

**Q17.** Is a sidecar injected by a mutating webhook always malicious drift?

**Q18.** How do you avoid missing malicious sidecars when filtering out defaulting noise?

**Q19.** Does a `Ready` Pod prove its image signer and Node kernel are trusted?

**Q20.** A runtime agent flags an out-of-baseline shell process: what must be checked before concluding compromise?

**Q21.** How does a new executable in `/app` inside a web container differ in triage priority from a cache file in `/tmp`?

**Q22.** What does API audit `ResponseComplete` returning `403` prove and fail to prove?

**Q23.** A namespace's PSA `enforce` drops from `restricted` to `privileged`, and violation counts fall: did security improve?

**Q24.** Why doesn't GitOps reconciliation replace admission and runtime FIM?

**Q25.** A log agent is disabled and detectors report zero findings: should status be `MATCH` or `UNKNOWN`?

**Q26.** Why aren't `apk add` or editing files inside a Pod durable remediations?

**Q27.** If node root/CRI is suspected compromised, is redeploying the image on that same node enough?

**Q28.** In Lab A, why did `live-match` pass despite a different `resourceVersion`?

**Q29.** In Lab C, what do `kubectl diff` exit codes `0`, `1`, and `>1` mean?

**Q30.** Why doesn't a PSA dry-run denial in `kind` prove SIEM received an audit alert?

**Q31.** How do you manage temporary drift exceptions without creating wildcard suppressions?

**Q32.** The Deployment returned to desired state: why still audit credentials and data from the drift window?

### 23.2. Suggested answers

1. Drift diverges from governed/approved baselines; authorized changes carry commits/tickets/versions and pass policy.
2. API defaulting/`status`/UID/`managedFields`, admission mutations, and controller revisions alter raw YAML; render/normalize and compare semantic fields.
3. **No.** `resourceVersion` changes across many updates; inspect field diffs and API audits.
4. **No.** Field manager is an ownership hint, not an authenticated human identity; inspect API audits.
5. **Desired-vs-live API spec drift**, unless mid-rollout for an approved version and window.
6. Mutable tags can retag/pull different digests; also distinguish image indexes from per-platform manifest digests.
7. Digests identify OCI artifact content; they do not prove who built it, whether builders were compromised, or whether malware exists.
8. **No.** The base image's SBOM does not detect files added into writable layers/volumes post-deploy.
9. **No.** It shows a file addition; evaluate path, process, mount, timestamp, and app expectations.
10. `docker diff` inspects primarily the writable image layer, missing mounted volumes/`tmpfs` unless covered by dedicated FIM.
11. **No.** `tmpfs`/`emptyDir`/PVCs may stay writable; network/data access remains.
12. Normally **no**; env vars resolve at process startup and require reloads/restarts/rollouts if used.
13. **No.** Projected volume files propagate asynchronously and apps must re-read/reload them.
14. `subPath` mounts normally do not receive dynamic updates like standard projected volumes.
15. **No.** Events reflect lifecycle; API audits and GitOps trace actors and mutations.
16. API audits, GitOps reconciliation history, controller logs, and runtime/host telemetry retained per policy.
17. Not if the webhook is approved and policy-compliant; still verify injected image digests and privileges.
18. Maintain explicit allowlists of approved mutators/versions/fields; never ignore injected containers blindly—verify their digests/security.
19. **No.** Ready indicates operational status; signatures and Node trust need independent evidence.
20. Process tree/UID/executable, Pod UID/Node, workload class, approved debug activity, API audits, and egress.
21. An executable in a supposedly immutable path warrants higher priority than expected temp/cache files; both require context.
22. That specific API request was denied per status; it proves neither unexposed credentials nor that other requests were blocked.
23. **No.** Weakened enforcement allows dangerous Pods, dropping denial counts simply because the policy stopped blocking.
24. GitOps aligns managed API desired/live state; admission blocks violating API requests; FIM/runtime observes non-API file/process changes.
25. **`UNKNOWN/COVERAGE GAP`**. Silent sensors do not prove nothing changed.
26. Edits in writable layers vanish on Pod replacement and lack signed builds/provenance; rebuild and roll out cleanly.
27. **No.** Compromised hosts can subvert Pods/runtimes; quarantine/fence, review credentials, and rebuild nodes from verified sources.
28. `resourceVersion` is metadata excluded from the lab's security baseline; image/SA/security stayed unchanged.
29. `0` = no diff, `1` = diff found, `>1` = error; never mistake an API error for successful drift detection.
30. Dry-run proves admission rejection on the **`kind` cluster**, not that an audit backend/SIEM is enabled and ingested the event.
31. Scope explicitly by actor/namespace/resource/action/owner/ticket/TTL, tracking hit counts and running positive regression tests.
32. Drift may have exposed Secrets, hosts, or data before reconciliation restored state; assess impact and rotate credentials.

## 24. Capstone scenario exercise — real drift or normal rollout?

### 24.1. Synthetic input data

A team operates `payments-api` on a multi-tenant cluster. All names, digests, principals, and timestamps below are **synthetic**.

~~~text
10:00:00Z Git revision reviewed-v15:
             image=payments@sha256:AAAA (approved digest)
             readOnlyRootFilesystem=true
             ServiceAccount=payments-minimal
             automountServiceAccountToken=false

10:01:00Z CI: rollout reviewed-v15 succeeded, GitOps status Synced
10:02:00Z API audit: user ci-release PATCH Deployment -> 200
10:02:10Z Kubernetes Event: Pod Scheduled, image pulling
10:02:30Z Pod imageID reported platform manifest digest matching release

10:03:00Z API audit: user operator@example.invalid PATCH Deployment -> 200
10:03:10Z Live Pod template: readOnlyRootFilesystem=false
10:03:20Z GitOps: OutOfSync / auto-sync temporarily suspended
10:03:40Z Pod old revision Running, new revision starting

10:04:00Z Runtime FIM: executable file appeared in /tmp on new Pod
10:04:10Z Host process sensor: unexpected shell process observed
10:04:20Z Application log: 200 OK for health endpoint

10:05:00Z API audit: another SA requested GET Secret -> 403
10:06:00Z Kubernetes Events no longer show the earlier Scheduled record
10:07:00Z Log collector: one Node has 9-minute ingestion lag

10:08:00Z GitOps controller resumes and restores readOnlyRootFilesystem=true
10:09:00Z Dashboard: live diff no longer reports drift
~~~

### 24.2. Analysis tasks

1. Map the **sources**: Git/CI, API audit, Kubernetes Events, Pod/container status, FIM/host sensors, app logs, GitOps controller, log pipeline.
2. Separate **observed**, **inferred**, and **unknown** facts. Does timestamp proximity between the PATCH and shell prove the same actor?
3. Which events could reflect an **expected rollout**? Which demand security review despite HTTP 200?
4. Are drift start/end times certain to be 10:03–10:08 given a 9-minute ingestion lag?
5. What does `imageID` matching the approved digest establish? Does it prove writable layers and ServiceAccounts weren't abused?
6. Should the two Pod revisions be compared separately? Why?
7. While GitOps was suspended, who needs permission and change-ticket checks?
8. Why doesn't one `GET Secret → 403` rule out token compromise or identify the shell's actor?
9. When live diff drops to zero post-reconcile, which evidence must still be preserved?
10. Propose immediate containment, remediation, and post-remediation checks **without deleting production Pods/nodes arbitrarily**.

### 24.3. Suggested evidence classification

| Evidence | What is genuinely known | What cannot yet be inferred |
| --- | --- | --- |
| Reviewed Git image/policy | Desired release was approved at 10:00 | That builder/CI stayed clean if trust roots weren't checked |
| CI rollout success | Controller deployed enough to pass CI/rollout criteria | Absence of runtime exploits |
| API audit PATCH 200 | API accepted patch from that principal | Whether that principal controlled credentials legitimately |
| Live rootfs false | Security field weakened below desired temporarily | Who spawned the shell process |
| GitOps suspended | Reconciliation paused temporarily | Approved maintenance vs. tampering |
| FIM executable in `/tmp` | New executable file observed | Whether the file itself is malware |
| Host shell process | Process ran outside expected profile | Same actor as the API PATCH |
| App health HTTP 200 | Health route succeeded at one moment | Clean container/Node/security trust |
| Secret GET 403 | That specific API request was denied | Absence of other credential abuse |
| Events vanished | Absent within inspection window | That those events never occurred |
| Node ingestion lag | Evidence gap or delay exists | Zero activity during that gap |
| GitOps restored field | Live template returned to baseline | Unimpacted data/credentials/exfil |

### 24.4. Reference handling approach

**Open an appropriately scaled incident investigation:** Preserve Git/CI revisions, `auditID`s/responses, controller history, old/new Pod UIDs, `imageID`, Node mappings, runtime FIM/process evidence, and collector gaps. Check tickets/owners for the PATCH and suspend. If active compromise risk exists, the incident commander weighs throttling traffic/egress, rotating IAM, and quarantining scoped Pods/Nodes per runbook—never defaulting blindly to `kubectl delete pods --all`.

**Remediate configuration:** Verify Git/CI/signer sources; restore `readOnlyRootFilesystem`, SA, policies, and image digests via GitOps. Check controller revisions and old/new Pods; replace tampered workloads from signed images and audit files/volumes/data. If Node compromise is suspected, widen scope to Node/cloud trust rather than Pods alone.

**Post-checks:** Negative admission tests (in sandbox), live-to-Git diffs, FIM/host sensor heartbeats, audit backend health, SLOs, egress/Secret access, and residual risk. **Never** close the incident solely because live diff reached 0 at 10:09.

### 24.5. Sample decision record

~~~text
CASE_ID: DRIFT-SIM-007
SOURCE_STATE: approved Git revision reviewed-v15
LIVE_DRIFT: readOnlyRootFilesystem true -> false
OBSERVED_API_ACTOR: operator@example.invalid (audit identity)
CHANGE_APPROVAL: UNKNOWN, must verify
RUNTIME_ANOMALY: new /tmp executable + unexpected shell
CAUSAL_LINK: NOT PROVEN
SECRET_REQUEST: one 403; credential status UNKNOWN
NODE_LOG_COVERAGE: DEGRADED (9 minute lag)
CURRENT_TEMPLATE_STATE: reconciled to baseline
SECURITY_RECOVERY: NOT YET VERIFIED
DATA/IDENTITY_IMPACT: UNKNOWN
NEXT_OWNER: Security incident commander + App/Platform/IAM
REQUIRED_NEXT_ACTIONS:
  preserve evidence; check approvals and source integrity;
  assess process/network/identity/data access;
  verify trusted remediation and monitoring coverage;
  document residual risk before closure.
~~~

**Scenario PASS criteria:** Learner cleanly separates API audits, Events, and runtime logs; avoids blaming an attacker solely from a username or timestamp; recognizes GitOps auto-reconcile does not erase prior impact; and states complete closure requirements before resolving the incident.

## 25. References and further learning

### Kubernetes — configuration, security, and auditing

- [Kubernetes — Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/): desired state, apply, and config history.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): field ownership, `managedFields`, conflicts, and limits.
- [Kubernetes — kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/): comparing desired vs. live using dry-run, exit codes, and flags.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod templates, ReplicaSets, revisions, rollouts, and availability.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, pull policies, and runtime image references.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, read-only rootfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, `privileged`/`hostPath`, and security policies.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`/`warn`/`audit` levels and namespace labels.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy levels/stages, actors/verbs/resources, and backends.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): stdout/stderr, CRI logs, node/runtime logging, and rotation.
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): ConfigMap propagation, env/volume consumption, and limits.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret volume/env usage, updates, and lifecycles.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): scope/semantics and CNI enforcement dependency.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions and privilege drift risk sources.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, kubelet/conditions, and limits of Node `Ready`.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime selection, handlers, and scheduling.

### Docker, OCI, GitOps, and runtime monitoring

- [Docker — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): changed paths in container writable layers and limitations.
- [Docker — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container config, runtime state, and mounts.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/): writable layers, volumes, bind mounts, and `tmpfs`.
- [Docker — Run containers](https://docs.docker.com/engine/containers/run/): `--read-only`, `--tmpfs`, user/capabilities, and limits.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): manifests, image indexes, content-addressed digests.
- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/): OCI artifact signatures, certificate identities, and trust policies.
- [SLSA — Supply-chain Security](https://slsa.dev/spec/): build provenance and artifact threat models.
- [OpenGitOps — Principles](https://opengitops.dev/): declarative, versioned, immutable desired state and reconciliation.
- [Argo CD — Documentation](https://argo-cd.readthedocs.io/): application sync/drift and diff customization.
- [Flux — Documentation](https://fluxcd.io/flux/): GitOps Kubernetes reconciliation and alerting.
- [Falco — Runtime Security Rules](https://falco.org/docs/): process/file/syscall detections by runtime context.
- [Tetragon — Documentation](https://tetragon.io/docs/): eBPF runtime observability/policy; verify node/kernel support.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): safe local Kubernetes cluster creation/deletion.
- [jq — Manual](https://jqlang.org/manual/): parsing/filtering/comparing JSON in offline labs.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging fields, sanitization, excluded data, and protecting evidence.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image, registry, orchestrator, host, and runtime security.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): investigation, response, recovery, and post-incident lessons.

**Using references:** Check **Kubernetes, Docker/containerd/CRI, runtime sandbox, GitOps controller, cloud provider, and log collector versions** before applying examples. Admission configs, FIM/eBPF coverage, Pod volume propagation, image manifests/indexes, and API audit backends depend on deployment details. This lesson teaches principles and sandbox labs; it does not certify any production environment as policy-compliant.

### Continuing in the module

- **Image/SBOM/remediation:** Rebuild, sign, and pin digests rather than patching files inside writable layers.
- **Secrets and workload identity:** Verify token/Secret versions, restrict RBAC/IAM, keep sensitive data out of diffs.
- **Pod/Runtime security:** Enforce PSA, seccomp, Linux capabilities, and sandbox/node policies as hard gates.
- **Runtime monitoring:** Track process/file/network changes alongside coverage and false positives.
- **Incident response:** Preserve evidence, identify actors and scope, rotate credentials, and rebuild workloads/nodes from verified sources.

---

**Core takeaway:** Detecting configuration drift is more than running one diff command. It demands **provenance-backed baselines**, comparing across the right layers (**Git/rendered manifests → API/admission/controllers → runtime/images/volumes/hosts**), accounting for **defaulting and legitimate changes**, and tying every finding to **Pod UID, image digest, audit actor, sensor provenance, and time windows**. `docker diff` sees only part of the writable layer; GitOps can restore live specs without erasing prior impact; audits and runtime sensors also carry blind spots. When security drift strikes, **preserve evidence, assess blast radius, remediate from verified sources, and re-verify security, functionality, and monitoring together**. `Running`, `Synced`, or a "0 alerts" dashboard **is never proof on its own that the system is safe**.
