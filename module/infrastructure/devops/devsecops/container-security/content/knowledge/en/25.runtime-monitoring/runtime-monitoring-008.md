# Linking Events to Pods, Image Digests, and Owners

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Runtime Monitoring  
> **Focus:** Turning security events from process, container runtime, kernel, network, Kubernetes, and cloud layers into an actionable record: **which Pod, which container/image digest, which workload/controller, which responsible team, and what level of confidence the evidence carries**.

## 1. Learning Objectives and Real-World Scenario

After completing this lesson, learners will be able to:

1. Explain why an event such as "unusual process opened a file" is **not yet enough** for an actionable alert without tying it to the exact Pod, running image, and responsible owner.
2. Distinguish **Pod name, Pod UID, namespace, cluster identity, container name, runtime container ID, image reference, and image digest**, choosing the right keys for each join.
3. Trace `ownerReferences` from **Pod → ReplicaSet → Deployment**, **Pod → Job → CronJob**, or Pod → StatefulSet/DaemonSet, and identify direct Pods, operators/CRDs, or missing owners.
4. Compare the intended image in `spec.containers[].image` with the **actual `imageID` reported by the runtime** in `status.containerStatuses[]`, including init containers, sidecars, and ephemeral debug containers.
5. Understand differences between mutable tags, OCI image index digest pinning, per-platform manifest digests, and CRI-specific `imageID` formats.
6. Link events from Falco/eBPF/Tetragon/CRI/Kubernetes Audit/Kubernetes Events/CNI with Pod metadata **over time**, even after a Pod is deleted or a container restarts.
7. Design enrichment pipelines with trusted sources, provenance, confidence, deduplication, time windows, and policies for missing metadata.
8. Map workloads to **technical owners, service owners, on-call, and risk owners** via service catalogs, GitOps/release metadata, or controlled labels without blindly trusting self-declared workload labels.
9. Perform read-only and offline labs inspecting Pod/container/image metadata, owner chains, security event aggregation, and misjoin detection.
10. Build triage runbooks, telemetry SLOs, verification checklists, and incident response workflows usable in DevSecOps.

**Scenario:** A runtime sensor detects a container invoking an out-of-baseline shell process at 09:14:22 UTC. The event contains only `container_id=7f2...` and `node=worker-04`. By the time the SOC checks, a rollout has replaced the Pod; `kubectl get pod old-name` returns `NotFound`. A new Pod with a nearly identical name is running the `stable` image tag, which now points to a different image digest than at event time. If the SOC grabs the live Pod's digest or looks at the tag in Git to infer the image at 09:14, they may investigate the **wrong artifact and wrong deployment**.

The issue is not a lack of isolated logs, but a **missing chain of identity and point-in-time snapshots**. Systems must link security event → container lifecycle → Pod UID → controller UID/release → actual runtime image digest → trusted ownership → incident/ticket.

**Principle:** *A runtime alert is actionable only when an evidence path links the event to the workload, artifact, and owner; whenever any link is uncertain, retain `UNKNOWN` instead of guessing.*

## 2. Distinguishing Events, Alerts, and Evidence

### 2.1. Many Types of "Events" Exist

| Source | Examples | Typically contains | Does NOT provide automatically |
|---|---|---|---|
| Host/runtime security sensor | Process execution, file access, syscall, network connect | Time, node/process/container ID, rule/severity | Business owner, release intent, image signer |
| Falco (per rule/driver/version) | Rule triggered from syscall/k8s/audit event | Rule, priority, output fields, K8s metadata if enriched | Guarantee that every event has Pod UID/digest |
| Tetragon or eBPF sensor | Process/network/file observability or policy event | Process context, namespace/container metadata per sensor | Image signing status, tenant owner |
| Kubernetes Audit | API create/update/delete/exec/patch/role change | User, resource, verb, object/response metadata per audit level | Every syscall inside containers |
| Kubernetes Events | Scheduling, image pull, crash, failed mount | Reason, `regarding`/`involvedObject`, timestamps/counts | Proof of all attack behavior |
| Kubelet/CRI lifecycle | Container created/started/stopped, image ID | Pod/container identity, runtime timestamps | Service owner until joined to controller |
| CNI/flow logs | Outbound destination, policy verdict | Pod/IP/cgroup/source network fields per CNI | Full process syscalls or image provenance |
| Registry/build/CI | Image digest, signature, SBOM, scanner report | Artifact/build identity and release metadata | Which Pod actually ran that artifact |
| App/OTel tracing | Requests, tenants, spans, business transactions | Request ID, trace ID, service metadata | Kernel-level operations unless instrumented |

A **Kubernetes Event object** (API event) is not a **runtime security event**. A `BackOff` reason may signal an application bug rather than attack evidence; a Falco event may be a rule false positive. Preserve `event.source`, `event.type`, and `detection.rule` fields to prevent confusion.

### 2.2. Four States to Keep Separate

- **Raw observation:** what the sensor actually recorded, where, and when. Preserve originals safely.
- **Enriched event:** adds Pod UID, container/name, `imageID`, controller, release, and owner from external sources, recording source, time, and confidence.
- **Detection alert:** analytical rule matching an event/chain crossing a threshold, carrying severity, confidence, and playbook.
- **Incident:** authorized human or system confirmation requiring response, evidence preservation, containment, recovery, and postmortem.

Never create a ticket asserting "Team A was compromised" based on an event missing a Pod UID. Conversely, never drop an event just because enrichment returned empty: a missing join may itself be a detection gap.

## 3. Choosing Identifier Keys: Pod Name Is Insufficient

### 3.1. Common Identifiers

| Field | Generated by / source | Used for | Risk if misused |
|---|---|---|---|
| Cluster ID/identity | Cloud account + cluster UID or managed ID source | Avoid cross-cluster collisions | Cluster display names can collide or change |
| Namespace name/UID | Kubernetes API | RBAC/service scope; namespace lifecycle | Namespace names can be recreated after deletion |
| Pod name | Pod metadata | Display/triage | Replaced Pods or reused names are not immutable identities |
| **Pod UID** | Kubernetes API at creation | Joining lifetime of one specific Pod | A new Pod gets a new UID even with the same name |
| Container name | PodSpec | Distinguishing app/init/sidecar within Pod | Names repeat across Pods and restarts |
| **Runtime container ID** | CRI/container runtime | Linking sensor events to one container instantiation | ID changes on restart; format varies by runtime |
| Container restart count | Kubelet/status | Shows number of restarts | Does not replace container ID; not a global ID |
| Image reference | PodSpec, e.g., `repo:tag` | Release intent | Tags can mutate; does not verify artifact |
| **ImageID / raw image digest** | Pod status/CRI | Artifact used at runtime | Formats vary; could be index/manifest/config digest |
| Controller UID | `ownerReferences`/controller API | Joining specific controller object generation | Recreated controllers get a new UID despite same name |
| Deployment revision / release ID | Controller annotations, GitOps/CD | Tracing rollout version | Annotations can be user-set or missing |
| Team/service ID | Service catalog, org registry | Triage and on-call routing | Do not trust unprotected labels blindly |

### 3.2. Recommended Correlation Keys

**Pod key:** `cluster_identity + namespace_uid (if available) + pod_uid`. Within a cluster, Pod UID is unique per API object lifetime; adding cluster prevents collisions across environments, restores, or imports.

**Container instance key:** `cluster_identity + full runtime_container_id`, cross-checked with Pod UID/node/time when available. A restarting app container can produce **two container IDs** under the **same Pod UID and container name**.

**Controller key:** `cluster_identity + controller_api_group + kind + namespace + controller_uid`. Never infer a Deployment backward from a ReplicaSet's name suffix; follow `ownerReferences`.

**Artifact key:** digest with explicit algorithm and media type/level (OCI index/manifest/config) plus repository/source; do not treat any arbitrary `sha256` string as a "signed release."

**Ownership key:** managed service catalog ID/team ID + effective timestamp of the mapping; never rely on self-written email/username annotations as sole proof.

### 3.3. Counterexample: Same Name, Different Pod

```text
09:14:22Z event:  cluster=lab-a, podUid=UID-OLD, containerID=CID-OLD
09:16:00Z delete: old Pod removed
09:16:05Z create: pod name service-0, podUid=UID-NEW, containerID=CID-NEW
09:20:00Z analyst queries service-0 -> UID-NEW, imageID=DIGEST-NEW
```

If an analyst attaches the old event to `UID-NEW` merely because `pod_name=service-0`, that is a **false join**. In StatefulSets, Pod names are reused across recreations; in Deployments, Pod names usually change by ReplicaSet/hash yet remain unsuitable as primary keys.

**Rule:** Pod UID and full container ID take precedence. When absent, perform time/node/namespace-bounded candidate joins and mark **`AMBIGUOUS`/`LOW_CONFIDENCE`**.

## 4. From Pod to Workload: `ownerReferences` Is a Graph

### 4.1. Common Chains

```mermaid
flowchart TD
  D["Deployment UID"] --> R["ReplicaSet UID"]
  R --> P1["Pod UID"]
  S["StatefulSet UID"] --> P2["Pod UID"]
  DS["DaemonSet UID"] --> P3["Pod UID"]
  CJ["CronJob UID"] --> J["Job UID"]
  J --> P4["Pod UID"]
  O["Operator / custom controller UID"] --> P5["Pod UID"]
  NP["Direct Pod (no controller owner)"] --> C["Ownership fallback: service catalog / namespace policy"]
```

`metadata.ownerReferences[]` normally includes `apiVersion`, `kind`, `name`, `uid`, and `controller`. Pick the entry with `controller: true` when finding the lifecycle-managing controller. `ownerReferences` may be absent—especially for directly created Pods, specially adopted resources, or custom controllers not following these patterns.

### 4.2. Why Is the Immediate Owner Often Not the Service Owner?

For a Deployment:

1. Pod has `ownerReferences.kind=ReplicaSet`.
2. ReplicaSet is owned by `Deployment`.
3. Deployment may hold service/team/`part-of` labels or link to GitOps inventory.
4. Service catalog determines the **business owner/on-call** for that workload and environment.

For a CronJob:

1. Pod → Job.
2. Job → CronJob (if created by a CronJob; manually created Jobs lack a CronJob).
3. CronJob/release → owner.

For a DaemonSet: Pods point directly to the DaemonSet. An alert on a node agent must route to **platform/on-call** rather than defaulting to an App team or `kube-system`.

For custom operators: a Pod may belong to a custom resource via a controller, or an intermediate controller. Never hardcode a fixed list of CRDs; understand CRD schemas/ownership and your service catalog.

### 4.3. Ownership Sources and Reliability

| Owner source | Typical reliability | Additional checks |
|---|---|---|
| Managed service catalog with immutable IDs and history | High when properly synced | Point-in-time mapping of controller UID/service ID/cluster/namespace |
| GitOps application + signed release manifest | High for deploy intent | Repo/commit ownership, drift, and edit permissions |
| Platform-managed namespace owner registry | Medium–High | Does the namespace host multiple services/tenants? |
| Admission-enforced workload labels/annotations | Medium–High if tamper-resistant | RBAC and label-management policies |
| Arbitrary developer-set `team=abc` label | Low–Medium | May be wrong, spoofed, or stale |
| Container image repository name | Low if used alone | Teams may collide or share images |
| Pod name prefix/regex | Low | Hash suffixes, name reuse, operator naming |
| Last Git committer | Insufficient as runtime owner | Committer differs from service/on-call owner |

**Never automatically grant containment rights or send sensitive incident data to an owner inferred solely from untrusted labels.** Route on-call via authenticated directory/on-call systems, explicitly recording source and confidence.

## 5. Image Reference, `imageID`, and Digest: Avoiding Artifact Misattribution

### 5.1. Three Values Frequently Conflated

```yaml
# Illustrative manifest snippet: intent in PodSpec.
containers:
  - name: api
    image: registry.example.invalid/team/api:stable
```

```json
{
  "specImage": "registry.example.invalid/team/api:stable",
  "statusImage": "registry.example.invalid/team/api:stable",
  "statusImageID": "registry.example.invalid/team/api@sha256:<resolved-digest>"
}
```

- **`spec.containers[].image`:** requested reference; if a mutable tag, the same tag can point to different artifacts over time.
- **`status.containerStatuses[].image`:** runtime/kubelet-reported reference; may show a similar name/tag.
- **`status.containerStatuses[].imageID`:** runtime-reported image identifier, often containing a digest or runtime prefix; **critical evidence, yet not a single uniform format**.

**Never query a live registry tag today to guess the digest of a container that ran in the past.** Registry tags move, Pods get deleted, and caches/pull policies vary. Retain point-in-time `imageID` and release snapshots from **execution time**, reconciling with registry/OCI artifact metadata when needed.

### 5.2. OCI Image Index, Image Manifest, and Image Config

A multi-platform image can involve:

- **OCI image index / Docker manifest list digest:** points to manifests across architectures.
- **Per-platform image manifest digest:** exact manifest for `linux/amd64`, `linux/arm64`, etc.
- **Image config digest:** image configuration JSON, also SHA-256 yet **not the same artifact** as the manifest or index.

Therefore:

- A release pinning `repo@sha256:INDEX` can be resolved on an `amd64` node to a **manifest digest** differing from the `INDEX` string (while still belonging to that index).
- A CRI `imageID` may look like `docker-pullable://repo@sha256:...`, `repo@sha256:...`, or contain a config digest/local runtime ID depending on engine/version.
- Never equate all values starting with `sha256:`. **Record raw `imageID`, normalized digest, digest type (if known), evidence source, and confidence.**
- Proving a manifest belongs to an index requires trusted registry/OCI index mapping—never guess from strings/names.
- Check signatures/provenance separately by digest and signer/issuer/subject policy; never infer "signed" from `imageID`.

### 5.3. Every Container Needs Its Own Image Mapping

One Pod can hold:

- Main app `containers[]` with digest A.
- Proxy/logging sidecar with digest B.
- Init container or restartable init sidecar with digest C.
- Ephemeral debug container added later with digest D.

Process events from the sidecar **must never be attributed** to app digest A. Join via `container_id + container_name + Pod UID + event time`, reading the **matching status list**: `containerStatuses`, `initContainerStatuses`, or `ephemeralContainerStatuses`.

### 5.4. Record Release Intent and Runtime Truth Independently

A proper record should capture:

```text
declaredImage: registry/team/api@sha256:<approved-release-index>
runtimeImageIDRaw: registry/team/api@sha256:<actual-platform-manifest>
runtimeImageDigestType: manifest (VERIFIED by OCI index mapping)
signatureVerification: PASS (source: admission/CI policy attestation)
podUid: <immutable Pod UID>
containerID: <full CRI ID>
imageMatchDecision: MATCHED_BY_INDEX_MEMBERSHIP
```

Until index membership is verified, populate `imageMatchDecision: UNKNOWN` rather than treating two differing digests as immediate supply-chain compromise.

## 6. Event Normalization: Schemas with Provenance and Confidence

### 6.1. An Enriched Event

```json
{
  "eventId": "runtime-lab-0008",
  "eventTimeUtc": "2026-12-14T09:14:22.093Z",
  "ingestTimeUtc": "2026-12-14T09:14:24.050Z",
  "source": {
    "system": "illustrative-runtime-sensor",
    "sensorVersion": "demo-1",
    "nodeName": "worker-04"
  },
  "detection": {
    "ruleId": "LAB_UNEXPECTED_SHELL",
    "severity": "medium",
    "observedAction": "process_start"
  },
  "cluster": {
    "identity": "lab-cluster-a"
  },
  "kubernetes": {
    "namespace": "payments",
    "namespaceUid": "namespace-uid-placeholder",
    "podName": "payments-api-old",
    "podUid": "pod-uid-placeholder",
    "containerName": "api"
  },
  "container": {
    "runtimeContainerId": "containerd://<full-container-id>",
    "runtimeImageIdRaw": "repo@sha256:<manifest-digest>",
    "runtimeImageDigestType": "UNKNOWN"
  },
  "workload": {
    "controllerKind": "Deployment",
    "controllerUid": "deployment-uid-placeholder",
    "serviceId": "svc-payments-api"
  },
  "ownership": {
    "teamId": "payments-platform",
    "onCallRoute": "approved-oncall-route",
    "source": "managed-service-catalog",
    "confidence": "high"
  },
  "enrichment": {
    "status": "PARTIAL",
    "sources": [
      "runtime-sensor",
      "historical-pod-snapshot",
      "controller-owner-graph",
      "service-catalog"
    ],
    "missing": ["index-manifest-verification"]
  }
}
```

**Note:** All IDs and contents above are **synthetic data**, not guaranteeing a fixed Falco/Tetragon or cloud-provider schema. Production implementations need JSON schema versioning, required/optional fields, enums, unique event IDs, clocks, timezones, raw-event references, and privacy controls.

### 6.2. Minimum Required Fields for Investigation

| Group | Fields | Why |
|---|---|---|
| Observation | event ID, event timestamp, ingest timestamp, source/rule | Deduplication, latency, source of truth |
| Node/runtime | node identity, runtime container ID/CRI type | Link process to exact container |
| Kubernetes | cluster identity, Pod UID, namespace, container name | Prevent namespace/Pod name confusion |
| Artifact | declared image, raw `imageID`, digest type/confidence | Identify exact release/vulnerabilities |
| Owner | controller owner chain, service ID, team/on-call source | Route to right responder with proper authority |
| Control | policy version, image signer verdict if present | Separate runtime findings from release trust |
| Quality | enrichment status/confidence/missing fields | Avoid hiding metadata gaps |
| Evidence | raw-event pointer, snapshot version/time | Trace evidence after Pod deletion |

### 6.3. Events Lacking Complete Keys Must Still Be Retained

Even having `eventTime` + `node` + `full containerID` can resolve a Pod via CRI/metadata caches when timestamps align. If only process name and Pod name exist, uniqueness is unproven; create a candidate set, bound by time, mark `LOW_CONFIDENCE`, and gather further evidence.

Never backfill null fields with an arbitrary live Pod. Never attach the first container's `imageID` to an init or sidecar event.

## 7. Operable Correlation/Enrichment Architecture

```mermaid
flowchart TD
  A["Runtime/eBPF/Falco/Tetragon event"] --> N["Normalize event + clock + source"]
  K["K8s informer/watch + API snapshots"] --> CACHE["Time-aware Pod/container mapping"]
  CRI["CRI lifecycle and kubelet metadata"] --> CACHE
  OWN["OwnerReferences: controller graph"] --> CAT["Trusted service catalog / ownership history"]
  REG["OCI registry + CI signer/SBOM provenance"] --> IMG["Image digest resolution"]
  N --> JOIN["Join by cluster, container ID, Pod UID and event time"]
  CACHE --> JOIN
  CAT --> JOIN
  IMG --> JOIN
  JOIN --> QUAL{"Confidence and missing fields?"}
  QUAL -- "Sufficient" --> ALERT["Enriched security alert + runbook"]
  QUAL -- "Ambiguous" --> QUAR["Unresolved queue + enrichment retry"]
  ALERT --> SIEM["SIEM/SOC/on-call and incident evidence store"]
  QUAR --> SIEM
```

### 7.1. A Standard Pipeline Typically Has Seven Steps

1. **Ingest:** read sensor events, API audit, and lifecycle metadata over authorized channels; retain immutable raw-event references.
2. **Normalize:** UTC timestamps, event type, severity, node, full runtime container ID, source schema version; strip unnecessary secrets/PII.
3. **Enrich by container:** look up `containerID → Pod UID + containerName + node + start/stop time` from point-in-time snapshots/caches.
4. **Enrich by Pod:** namespace metadata, admission-protected labels, `ownerReferences`, Pod creation/deletion, node.
5. **Resolve workload:** walk the controller owner graph (ReplicaSet → Deployment, Job → CronJob) and link to releases/service catalog.
6. **Resolve artifact:** capture live runtime `imageID` during the container's lifetime and reconcile with CI release digests and OCI index mappings/signatures if needed.
7. **Score, route, audit:** compute confidence, deduplicate/suppress safely, assign on-call, link evidence, and retain unresolved events for follow-up.

### 7.2. Data Sources Differ in Latency

- Runtime events may arrive near real-time while Kubernetes informer metadata lags behind.
- Walking controller owner chains can span multiple API snapshots/watch events.
- Registry/CI attestations exist pre-deploy, while release-to-Pod mappings appear afterward.
- Ownership directories change when services transfer teams; query **as-of `eventTime`** or snapshot the owner at alert time.
- Once a Pod is deleted, the live Kubernetes API no longer has the object; historical caches/central logs must preserve immutable UID mappings.
- Node, log collector, and SIEM clocks can skew; separate event time from ingest time and apply tolerance windows.

### 7.3. Eventual Consistency and Enrichment Outcomes

Never build logic saying "if Pod lookup misses once, assign to Unknown team and drop." Instead use:

- `MATCHED_VERIFIED`: full container ID and Pod UID match the same lifetime, `imageID` snapshot sourced cleanly.
- `MATCHED_PARTIAL`: Pod UID matched while image digest/controller/owner is pending.
- `AMBIGUOUS`: multiple candidate Pods or name-only matches.
- `NOT_FOUND`: no evidence past retention/SLO window.
- `CONFLICT`: source fields disagree (e.g., sensor Pod UID differs from CRI map); investigate.
- `STALE`: snapshot outside the time window; unusable as final proof.

Never downgrade a high-severity event's severity solely because metadata is missing; route temporarily to **SOC/platform triage** instead of dropping the alert.

## 8. Time Is Part of the Join Key

### 8.1. Pod Lifecycles Easily Mislead Data Joins

A Pod transitions through Pending → Running → Succeeded/Failed → Deleted. Containers inside a Pod can restart repeatedly; live Kubernetes status reflects only the **current container instance and limited prior state**, not the complete runtime history.

Store mappings as time intervals:

```text
cluster=lab-a
podUid=U1
containerName=api
containerID=containerd://CID-1
firstObserved=2026-12-14T09:00:00Z
lastObserved=2026-12-14T09:12:10Z
imageIDRaw=repo@sha256:DIGEST-A

cluster=lab-a
podUid=U1
containerName=api
containerID=containerd://CID-2
firstObserved=2026-12-14T09:12:12Z
lastObserved=2026-12-14T09:30:00Z
imageIDRaw=repo@sha256:DIGEST-A
```

An event at 09:11 joins `CID-1`; at 09:15 joins `CID-2`. This is **synthetic lab data**; in practice, account for CRI lifecycle and clock uncertainty.

### 8.2. Never Use a Timestamp Without Knowing Its Clock Source

| Timestamp | Source | Used for |
|---|---|---|
| Event occurred (sensor) | Kernel/runtime/app clock | Selecting container lifetime, incident chronology |
| Sensor emitted | Agent | Monitoring queue delay/drops |
| Collector received | Log pipeline | Detecting ingestion lag |
| Kubernetes metadata observed | Informer/watch | Knowing when snapshots might be stale |
| API object creation/deletion | Kubernetes API | Pod/controller lifecycle |
| CI build/sign/release | Pipeline | Comparing artifacts and release intent |

For out-of-order events, support **late-arriving enrichment** with designed watermarks/windows. Record clock drift/uncertainty; never join to a currently running Pod simply because it shares a name and node.

### 8.3. Cases Requiring Negative Tests

- Pod name reused after recreation, UID changed.
- Container restart: identical container name, new container ID.
- Two clusters sharing identical namespace and Pod names.
- Image tag mutated between two deployments.
- Pod containing app, init, and sidecar using three distinct images.
- CronJob-created Job vs. manually created Job with a similar name.
- Owner controller deleted/recreated with the same name yet new UID.
- Event arriving after Pod deletion.
- Registry tag/repository removed while historical digest/evidence is still needed.
- Host sensor attributing process to VM/Sentry instead of guest container (sandbox `RuntimeClass`).

**Criterion:** zero false joins reported with high confidence across these cases.

## 9. "Owner" Must Be an Auditable Record

### 9.1. Distinguishing Three Owner Roles

| Role | Answers the question | Example responsibility |
|---|---|---|
| **Technical owner** | Who edits Pod manifests, `securityContext`, image builds, and pipelines? | Team maintaining repos, Helm charts, GitOps |
| **Service/business owner** | Who owns business impact/SLO/data and decides whether to halt service? | Service owner and data owner |
| **Security/on-call responder** | Who receives alerts, triages, and executes authorized containment? | SOC/SRE, incident commander, platform owner |

Do not equate `metadata.ownerReferences` with the **accountable human team**. Kubernetes `ownerReferences` express lifecycle management between **API objects**, not team/on-call rotations. Finding humans requires joining controller/release/service IDs to an authoritative organizational source.

### 9.2. Suggested Hierarchy of Ownership Sources

1. **Managed service catalog:** service ID bound to cluster/environment, controller UID or release/application ID, technical team, and point-in-time on-call route.
2. **Approved GitOps/release records:** which application/repository owns the controller, and which commit/release artifact was deployed.
3. **Standard labels enforced via admission** on namespaces/workloads, with RBAC restricting edits.
4. **Platform-managed namespace ownership** when namespaces map 1:1 to a service/team.
5. **Untrusted hints:** freeform labels, image repo names, process names, Pod name prefixes; advisory only after verification.

When a service transfers from Team A to Team B, investigating last month's event may require both **owner at event time** and **current on-call**. Separate the fields:

```json
{
  "ownerAtEventTime": "team-a",
  "currentServiceOwner": "team-b",
  "incidentRoute": "team-b-primary-oncall",
  "ownershipChangeEvidence": "service-catalog-change-id",
  "ownerSource": "managed-service-catalog"
}
```

### 9.3. Defending Against Metadata Spoofing

An actor controlling CI or Pod creation could set `metadata.labels.team=security` to misroute alerts if routing trusts that label. Protect against this by:

- Never letting self-declared labels grant **permission to delete Pods or read sensitive logs**.
- Using governed admission validation/mutation to enforce required labels—never confuse a label's presence with trustworthiness.
- Restricting who can edit namespaces, service catalogs, GitOps release mappings, and controller labels.
- Storing both raw owner evidence and the normalized routing decision in alerts.
- Flagging conflicting sources as `OWNERSHIP_CONFLICT` and routing to Platform/SOC instead of sending secrets to an unverified recipient.
- Defining clear escalation SLAs and fallback on-call routes when no team resolves.

### 9.4. Assignment Matrix by Workload Type

| Workload type | Typical business/technical owner | Support group |
|---|---|---|
| App Deployment | App team / service catalog | SRE/Security |
| App-owned database StatefulSet | App/Data team | Storage/SRE |
| Billing CronJob | Batch/App/Data owner | SRE/IAM |
| CNI/CSI/log agent DaemonSet | Platform/Network/Storage owner | Security/SOC |
| Directly run Pod | Resource creator + verified namespace/service owner | Kubernetes Platform |
| Operator-managed Pods | Operator owner + CRD-served service | Platform/App/Security |
| Ephemeral debug container | Authorized debugger + owning service | SOC/Platform and auditor |

Never route every DaemonSet to a namespace app owner: system agents carry **node-wide blast radius** and require platform escalation paths.

## 10. Linking Image Digests to CI, SBOMs, Signatures, and CVE Incidents

### 10.1. Artifact Evidence Chain

```mermaid
flowchart LR
  SRC["Git commit / build ID"] --> BUILD["Build provenance + SBOM"]
  BUILD --> REG["Registry artifact digest (OCI index or manifest)"]
  REG --> SIGN["Signature / attestation verification"]
  REG --> REL["Approved release digest and config"]
  REL --> POD["Pod spec image reference"]
  POD --> CRI["CRI imageID for each container"]
  CRI --> EVT["Runtime event to imageID via containerID"]
  EVT --> ALERT["Finding + owner + remediation"]
```

The link from PodSpec to CRI must be **verified at runtime**, not merely trusted from Git. Even a signed image can run with `privileged: true` or excessive IAM; supply-chain trust and runtime hardening are distinct layers.

### 10.2. When a New CVE Emerges: Finding Actually Affected Workloads

Controlled workflow:

1. Scanner/SBOM identifies **affected artifact digests or component/package ranges**, with scan timestamp and confidence.
2. Registry/CI resolves the set of impacted digests, linking OCI indexes and per-platform manifests with evidence.
3. Runtime inventory finds **Pod UID + container ID + raw `imageID`** currently or historically running in the window.
4. Resolve Pods to controller/release/service owners, including init/sidecars and completed Jobs if post-run impact remains.
5. Classify exposure: still Running? Image patched/rebuilt yet old Pods remain? What network/data permissions exist?
6. App owner schedules rebuild/redeploy; Platform tracks rollout and stale replicas; Security tracks exception SLAs.
7. Post-rollout, **read back per-container `imageID`** and CI signing verdicts—never assume "new tag" means every instance is patched.
8. Retain historical events/release records for vulnerability-window investigations.

### 10.3. Avoid Over-Concluding from Digests

| Fact | Valid inference | Invalid inference |
|---|---|---|
| PodSpec pins index digest | Intent to select that image index | That the node pulled the right platform manifest without observing it |
| Status `imageID` has digest | Runtime-reported image identity per engine | That it is definitely the signed index digest |
| Image signature PASS | Artifact satisfied trust policy checks | That packages have zero CVEs or `privileged=false` |
| SBOM for image A | Components likely present per SBOM tool | That sidecar image B shares those components |
| Scanner PASS yesterday | Artifact passed rules at scan time | That no new advisories appeared today |
| Registry tag now resolves to digest B | Tag currently resolves to B at query time | That past events ran B |
| CI release used digest C | Deploy intent was C | That no Pods still run old digest D |
| OCI index membership verified | Manifest belongs to index for that arch | That runtime `securityContext` checks are unnecessary |

**Useful Investigative Question:** "At event time, **which container instance** was running **which digest**, belonging to **which release**, and **who verified/approved that artifact**?"

## 11. What Can Runtime Sensors Actually See?

### 11.1. Host Kernel Sensors Are Not the Single Source of Truth

| Runtime/configuration | Available event sources | Potential blind spots |
|---|---|---|
| Linux container on host kernel | Kernel eBPF/audit, runtime sensor, kubelet/CRI metadata | Dropped events, namespace/CRI mappings, incomplete syscall hooks |
| User-space kernel sandbox like gVisor | Runtime-native traces, host helper eBPF, app logs | Host eBPF may miss raw app syscalls inside Sentry |
| VM-backed sandbox like Kata | Guest agent/trace, host VMM telemetry, kubelet/CRI | Host sensor may see VMM instead of guest processes |
| Managed serverless containers | App/cloud logs, control-plane audit, cloud network/IAM | Customer lacks host-root sensors/CRI access |
| Kubernetes `hostNetwork`/debug | K8s audit/process/network metadata | Sensor may misattach Pod metadata |

This table is a **conceptual model**, not a guarantee across every version. Some vendors support Kubernetes enrichment for sandboxes; verify **exact runtime/version docs and live tests**. Absence of events in a host detector does not mean a syscall/process was blocked or never ran.

### 11.2. Raw Fields Arrive in Different Formats

A sensor might emit:

```json
{
  "time": "2026-12-14T09:14:22Z",
  "hostname": "worker-04",
  "container.id": "1234abcdef",
  "k8s.pod.name": "payments-api-xyz",
  "proc.name": "sh",
  "rule": "unexpected process",
  "priority": "Warning"
}
```

This is a **synthetic event** reflecting common field names without guaranteeing the exact schema of any Falco/Tetragon version. Ingestion pipelines must adapt per active sensor schema and store raw payloads. Specifically:

- `container.id` may be a short ID, insufficient for uniqueness across nodes/lifetimes; prefer full IDs/CRI metadata.
- `k8s.pod.name` lacks UID; never attach blindly to a live Pod by name.
- `proc.name=sh` is just **behavior**: maintenance, entrypoints, and attackers can all run shells.
- `priority=Warning` does not mean production incident severity is high; weigh allowlists, context, and data classification.

### 11.3. Enable Enrichment at the Right Place

Deployment models include:

- Sensor receiving Kubernetes metadata directly via integration and attaching Pod UID/container ID.
- Log processor ingesting raw events and joining against a Kubernetes informer cache.
- Sidecar/agent fetching container metadata via scoped CRI/kubelet access.
- Managed platforms injecting deployment/revision/image metadata into cloud audit logs.
- App/OTel SDKs adding resource attributes (namespace/Pod UID/container name) to traces.

**Never mount host runtime sockets into application Pods** or grant `cluster-admin` to an agent solely for enrichment. Telemetry agents require minimal RBAC/CRI permissions, controlled node placement, and auditing. If a sensor only supplies name-based metadata, record low confidence and add a proper join/provenance layer.

## 12. Kubernetes Audit, Kubernetes Events, and Runtime Events: Joining the Right Objects

### 12.1. Kubernetes Audit Fits Control-Plane Actions

Kubernetes API audit, when enabled and retained appropriately by cluster admins, records:

- Who sent CREATE/UPDATE/DELETE requests for Pods, Deployments, ConfigMaps, or RBAC?
- Who called `pods/exec`, `pods/attach`, or `pods/ephemeralcontainers`?
- Who modified `serviceAccountName`, Pod templates, admission policies, or namespace labels?
- Request/response metadata, user/impersonation, source IP, `requestURI`, verb, and outcome per audit policy level/stage.

**Do not confuse:** A Kubernetes Audit record for `pods/exec` proves **an API call occurred** (and its API result), not every shell command typed inside the session. To see subsequent runtime processes, join with runtime sensors and authorized app/terminal logs.

### 12.2. An Audit Record May Lack Pod UID

During `CREATE pods`, `requestObject` may lack a server-assigned UID at `RequestReceived`, while `responseObject` at `ResponseComplete` may contain the UID depending on audit level/config. A `pods/exec` record may include only namespace and Pod name in URI/`objectRef`, **often lacking Pod UID**. Therefore, look up the Pod **as of request time** rather than querying the live Pod when names can be reused.

Never casually enable `RequestResponse` auditing across all resources: it can expose **Secret data, tokens, and sensitive payloads** while inflating storage costs. Scope audit policies by data classification with redaction and retention.

### 12.3. Kubernetes Events Do Not Replace Raw Security Logs

Across Kubernetes versions, Events appear as `core/v1 Event` or `events.k8s.io/v1 Event`:

- Core Events link objects via `involvedObject.kind/name/namespace/uid`.
- `events.k8s.io` Events use `regarding`, `eventTime`, and `series`.
- Events have counts/series and TTLs; **never treat them as an immutable forensic ledger**.
- Reasons like `FailedCreate`/`BackOff` explain Pod lifecycle, not proof of malicious processes.

If a Kubernetes Event points to Pod UID `U1` while a runtime event points to `U2`, never merge them just because the names match. Keep sources separate and investigate the discrepancy.

### 12.4. Three-Event Correlation Example

```text
09:10:00Z Kubernetes Audit: CREATE Deployment payments-api by release-bot
09:10:10Z Pod created: UID=P1, owner ReplicaSet=RS1, imageID=sha256:D1
09:14:22Z Runtime sensor: unexpected shell, containerID=C1 → Pod UID=P1
09:16:00Z Kubernetes Audit: pods/exec by user X to Pod name payments-api-...
```

**Do not assume** the runtime shell at 09:14 was caused by the `exec` request at 09:16 (chronology fails). That is a classic attribution bug when analysts group events "on the same Pod" without checking timestamps/skew. Verify exact timestamps, action semantics, and alternative hypotheses.

## 13. Prioritizing Alerts: Adding Context Without Creating "False Precision"

### 13.1. Factors Raising or Lowering Priority

| Signal | Investigation impact | Limitation |
|---|---|---|
| Suspicious process rule on production workload | Raises attention | Might be legitimate post-maintenance shell |
| Image digest never approved by CI | Raises supply-chain risk | Must verify digest type and provenance |
| Pod has `privileged` or `hostPath`/runtime socket | Can widen blast radius | Inspect actual Pod, not just labels |
| Runtime identity has broad secret-reading rights | Raises potential impact | Does not prove secrets were accessed |
| Outbound connection off baseline | Raises egress suspicion | DNS/service mesh/CDNs can cause false positives |
| Pod runs in a sandbox | Adds an isolation layer | Does not prevent data leakage via IAM/APIs |
| Event has only Pod name / short CID | Lowers **attribution confidence** | Does not necessarily reduce behavioral severity |
| Sensor reports high event drops | Flags visibility gap | Cannot infer "no other activity occurred" |
| Image belongs to a signed release | Aids provenance checks | Does not prove the app lacks RCE flaws |

**Distinguish Severity (impact/behavior), Confidence (certainty of source/owner attribution), and Priority (handling order).** A high-severity event missing metadata still needs SOC triage; never suppress risk by fabricating high confidence.

### 13.2. Illustrative Scoring Template (Not a Standard Algorithm)

```text
Observed behavior: unexpected process start
Behavior severity: MEDIUM (context-dependent)
Pod attribution: HIGH (full containerID + historical Pod UID match)
Image attribution: PARTIAL (imageID raw known, OCI type unverified)
Ownership: HIGH (controller UID + managed catalog)
Privilege exposure: UNKNOWN (snapshot absent)
Response priority: HUMAN_TRIAGE
Required next evidence: PodSpec snapshot, signer verdict, app maintenance ticket
```

Never use a formula like `severity * confidence` to auto-drop high-risk events merely because enrichment failed. Risk thresholds require Security/SOC review, false-positive testing, and override/escalation policies.

## 14. Protecting Data in the Monitoring Pipeline

### 14.1. Raw Events Can Contain Secrets/PII

Syscall/file/network telemetry can record paths containing usernames, command-line arguments containing passwords, HTTP URLs with tokens, or environments/file contents if misconfigured. Kubernetes `RequestResponse` auditing on Secrets can also capture sensitive payloads. Therefore:

- Collect only fields needed for detection; avoid storing raw arguments or env unless strictly required.
- Redact/tokenize identifiers/paths/URLs, separating access to raw vs. enriched/sanitized views.
- Never place Secret values or private keys into event enrichment, labels, or annotations.
- Secure log transport, storage encryption, access controls, tamper evidence, and retention.
- In multi-tenant clusters, alert routing must not leak peer Pods/namespaces/teams.
- SOC/IR needs legal-hold procedures for real incidents—never silently delete or alter evidence.
- Maintain hashes/signatures or immutable references for raw events per internal standards; never assume a plain log file is tamper-proof without supporting mechanisms.

### 14.2. Least Privilege for Enrichment Agents

An agent needing only Pod metadata must never receive `list secrets`, `create pods`, or `pods/exec`. Watching/listing Pods/ReplicaSets/Deployments/Jobs/CronJobs may be cluster-wide, so scope RBAC carefully and use metadata-only APIs where available.

For DaemonSets needing host visibility, evaluate seccomp, capabilities, mounts, and runtime sockets; **never mount Docker/containerd sockets into Pods by default just to read `imageID`**. A socket mounted `readOnly: true` can still accept mutating API requests if the client holds sufficient privileges.

### 14.3. Multi-Cluster and Data Residency

- Matching namespace/name across two clusters does not mean the same workload.
- Cluster display names can change; include stable administrative IDs plus source account/region in evidence.
- Cloud audit and security events may carry regional residency requirements; verify routing and retention.
- Isolate tenants across event stores, service catalogs, and on-call permissions.
- If stable cluster identity is missing, tag `CLUSTER_UNVERIFIED` and never auto-join across clusters.

## 15. Pipeline Operations: Dedup, Lag, Cache TTL, Replay

### 15.1. Deduplication Must Not Erase Critical Context

A "process starts" rule can fire multiple times for the same command in a Pod. Deduplicating by `rule + cluster + Pod UID + container ID + normalized behavior + time bucket` cuts noise, **yet** you must retain first/last seen, count, raw event refs, and severity changes. Never merge events across distinct Pod UIDs or container restarts solely because the rule/Pod name matches.

### 15.2. SLIs/SLOs to Track

| Metric | How to interpret |
|---|---|
| Metadata enrichment success | % of runtime events with verified Pod UID + full CID, per runtime/sensor |
| Image attribution coverage | % of events with raw `imageID` and resolved digest type/manifest mapping |
| Ownership routing coverage | % of alerts carrying team/on-call from trusted sources |
| Ingest lag p50/p95/p99 | Event occurred → collector/alert received |
| Join lag p95 | Runtime event → Pod/controller metadata completed |
| Missing metadata queue size | Count of events awaiting join and oldest age |
| Container lifecycle coverage | Share of container starts/restarts/stops with metadata snapshots |
| Event drops/sampling | Agent/collector event loss, backpressure, and filter coverage |
| Controller graph resolution | % of Pod chains resolved to workload owner or explicit fallback |
| False join rate | % of audited samples assigned wrong UID/digest/owner |
| Unattributed critical alerts | Whether critical events lacking owners still routed to SOC/platform |
| Incident time-to-owner | Time from detection to verified on-call handoff |

SLOs depend on architecture; never promise "100% syscall events" if drivers/sandboxes/cloud cannot provide that coverage. **Low SLOs never justify dropping metadata-less events**: maintain fallback queues/triage and alert on pipeline health itself.

### 15.3. Retention and Replay

Caches holding only live Pods fail for late events or short-lived Pods. You need:

- K8s watch/informer + initial list, handling reconnect/relist/`resourceVersion` per SDK.
- Append-only/historical snapshots for `Pod/containerID → imageID → ownerReferences` over object lifetimes.
- TTLs exceeding event-ingestion delay and incident detection windows per retention policy.
- Late-event replay/re-enrichment when controller/catalog records arrive afterward.
- When API watches miss events, recognize a re-list reflects **current state** rather than recovering skipped history.
- Source-specific event ID deduplication to avoid pinning one retried event onto two Pods.
- Stored mapping sources/change timestamps to reconstruct historical decisions during postmortems.

## 16. Triage Runbook: From Alert to Accountable Owner

```mermaid
flowchart TD
  A["Runtime alert (eventTime, source, raw ID)"] --> B{"Full CID/Pod UID available?"}
  B -- "Yes" --> C["Join historical Pod/container lifecycle"]
  B -- "No" --> D["Try trusted metadata cache, node/time; mark ambiguous"]
  C --> E["Identify exact container: app/init/sidecar/debug"]
  D --> F["SOC/Platform fallback; request evidence"]
  E --> G["Get raw imageID and verify digest type/release"]
  G --> H["Walk ownerReferences to controller UID"]
  H --> I["Trusted service catalog / on-call mapping as-of time"]
  I --> J{"Confidence sufficient to route?"}
  J -- "Yes" --> K["Create alert/ticket + evidence + owner"]
  J -- "No" --> F
  K --> L["Triage impact, authorized containment, preserve evidence"]
```

### 16.1. Analyst's First-10-Minutes Checklist

- Is this a raw sensor event, Kubernetes Event, or Audit record? Are rule/version/time/source clear?
- Is the sensor watching the node, guest/Sentry, or application? Are there known blind spots?
- Is a full container ID present? Pod UID? Do namespace/cluster/node match?
- Does a historical snapshot of that container cover the exact event timestamp?
- Which container—app, init, sidecar, or ephemeral—emitted the event? What is **that exact container's** `imageID`?
- Does the declared image use a mutable tag? What type of runtime digest is it? Do release/SBOM/signatures match?
- Are controller UIDs/chains complete? Is the service catalog/on-call route verified?
- Does the workload hold `privileged`/`hostPath`/broad IAM or sensitive data classifications?
- Were there nearby change/release/exec/ephemeral-debug audit records? Is timestamp chronology consistent?
- Which containment actions are authorized, who approves, and what evidence must be preserved?

### 16.2. Evidence-Based Response Decisions

| Situation | Appropriate action |
|---|---|
| ContainerID + Pod UID + `imageID` + owner all verified | Route alert to exact on-call; SOC assists per severity |
| Pod UID known yet container no longer exists | Use historical snapshot/CRI/audit; never attach new image |
| Matching Pod name, different UID | Flag false-join risk, locate point-in-time evidence |
| Status `imageID` differs from release index digest (possibly multi-arch) | Verify OCI index mapping and CRI format before claiming compromise |
| Owner label conflicts with service catalog | Flag conflict; triage via Platform/SOC |
| Sensor reported dropped events | Record coverage gap; never treat missing logs as no activity |
| Critical rule yet Pod unknown | SOC/Platform accepts and opens investigation; never suppress |
| Event from a system DaemonSet | Route to Platform/security owner; assess node-wide blast radius |
| Event from ephemeral debug container | Check `pods/ephemeralcontainers` permissions and user audit |
| Container belonged to a completed Job | Use historical Job/CronJob mapping; check post-completion data/impact |

**Deleting Pods, rolling back, or disabling roles** may be executed only by on-call/incident commanders per runbook. Metadata enrichment must never trigger automated containment from unverified labels.

## 17. Lab A — Read-Only Inventory of Pod UID, Container ID, and `imageID`

**Objective:** Extract accurate identity keys from the Kubernetes API without host access, CRI sockets, or Pod modification rights. This is the starting point of runtime event correlation.

**Prerequisites:** `kubectl` and `jq`, with `get`/`list pods` permissions in a **lab namespace or authorized environment**. Never use production admin tokens just to complete the exercise.

### 17.1. List Pods and UIDs in an Authorized Namespace

```bash
ns="runtime-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

If the namespace does not exist, an error occurs. Do not create namespaces or deploy production Pods just "to get data." Use an assigned lab namespace or the synthetic dataset in Section 21.

### 17.2. Print Each Container Status (Regular, Init, Ephemeral)

```bash
ns="runtime-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "NO_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount | tostring)
    ] | @tsv
'
```

**Explanation:**

- `.items[] as $p` retains Pod context while iterating container statuses.
- `containerStatuses` and `initContainerStatuses` are separate; restartable init sidecars usually appear under `init` per Pod API.
- `ephemeralContainerStatuses` may be absent if the Pod has never been debugged.
- A Pending Pod or unpulled image may lack status/`imageID`; record `UNKNOWN` instead of substituting `spec.containers[0]`.
- `restartCount` counts restarts, **not the history of all prior `containerID`s**.
- Live status does not guarantee the Pod/image existed at the time of a past event. Store timestamped snapshots in an approved system for historical correlation.

### 17.3. Inspect One Pod and Its Source Labels

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq '{
  namespace: .metadata.namespace,
  name: .metadata.name,
  uid: .metadata.uid,
  createdAt: .metadata.creationTimestamp,
  owners: .metadata.ownerReferences,
  labels: .metadata.labels,
  node: .spec.nodeName,
  specContainers: [.spec.containers[]? | {name, image}],
  statusContainers: [.status.containerStatuses[]?
    | {name, image, imageID, containerID, restartCount}]
}'
```

Never share full annotations/env/volumes in public tickets. PodSpecs can hold host paths, secret names, and internal endpoints. For real findings, store raw snapshots in a permissioned evidence store and put redacted versions into tickets.

### 17.4. PASS / FAIL Criteria

| Condition | PASS when | FAIL/UNKNOWN when |
|---|---|---|
| Pod UID | Dedicated UID field recorded, not name as key | Only Pod name recorded |
| Full container ID | Captured from status/CRI or gap noted | Sensor short ID arbitrarily promoted to full ID |
| Per-container `imageID` | Exact row recorded per app/init/sidecar | First container's `imageID` applied to all |
| Node/cluster source | Namespace, node, and cluster context present | Pods from two clusters mixed |
| Metadata freshness | Snapshot timestamp recorded | Past event judged solely from live state |
| RBAC | Used only minimal `get`/`list` rights | Unnecessarily requested host root / `cluster-admin` |

## 18. Lab B — Following `ownerReferences` to a Deployment or CronJob

**Objective:** Resolve a Pod UID to a trustworthy **controller** without guessing from Pod names. Uses only `kubectl get` and `jq`, making no workload changes.

### 18.1. Get a Pod's Direct Controller

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [.apiVersion, .kind, .name, .uid] | @tsv
'
```

If empty, the Pod may lack an owning controller (directly created Pod), or metadata is missing/lost. **Never fabricate "Deployment" from a Pod name suffix**. When multiple `ownerReferences` exist, `controller: true` marks the managing lifecycle owner; non-controller owners serve other metadata purposes.

### 18.2. Pod → ReplicaSet → Deployment

If the output shows `kind=ReplicaSet`, replace `YOUR_REPLICASET` with the exact value:

```bash
ns="runtime-lab"
rs="YOUR_REPLICASET"

kubectl -n "$ns" get rs "$rs" -o json |
jq '{
  replicaSetUid: .metadata.uid,
  replicaSetName: .metadata.name,
  controllerOwner: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {apiVersion, kind, name, uid}
  ]
}'
```

If `controllerOwner.kind=Deployment`, inspect that Deployment:

```bash
ns="runtime-lab"
dep="YOUR_DEPLOYMENT"

kubectl -n "$ns" get deployment "$dep" -o json |
jq '{
  deploymentUid: .metadata.uid,
  name: .metadata.name,
  labels: .metadata.labels,
  templateLabels: .spec.template.metadata.labels,
  templateImages: [.spec.template.spec.containers[]? | {name, image}]
}'
```

**Important:** compare `ownerReferences.uid` with the fetched resource's `metadata.uid`, not just its name. ReplicaSets/Deployments can be deleted and recreated with the same name. Never treat the current Deployment template as proof of which image an old Pod ran; historical Pod/container `imageID` snapshots are still required.

### 18.3. Pod → Job → CronJob

If the Pod owner is a Job:

```bash
ns="runtime-lab"
job="YOUR_JOB"

kubectl -n "$ns" get job "$job" -o json |
jq '{
  jobUid: .metadata.uid,
  jobName: .metadata.name,
  controllerOwner: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {kind, name, uid}
  ],
  jobImages: [.spec.template.spec.containers[]? | {name, image}]
}'
```

A Job can be created **manually** without a CronJob owner. A CronJob may have no live Job/Pod right now while still carrying future execution risk; static template review/CI belongs to release controls rather than runtime event joins.

### 18.4. When the Controller Was Deleted

Do not treat `NotFound` as proof of fake `ownerReferences`. Historical controller graphs/snapshots are needed to resolve older events. If unavailable, record `OWNER_CHAIN_UNRESOLVED` with the original `ownerRef` UID and route via SOC/Platform fallback.

### 18.5. Handoff Table for the Service Catalog

```text
cluster: <cluster identity>
namespace: <namespace>
podUid: <Pod UID>
directOwner: <kind/name/UID>
topLevelController: <kind/name/UID or UNKNOWN>
gitOpsReleaseId: <release or UNKNOWN>
serviceCatalogId: <id or UNKNOWN>
onCallRoute: <verified route or SOC/Platform fallback>
ownershipSource: <catalog, enforced label, namespace registry, hint>
confidence: HIGH / MEDIUM / LOW / UNKNOWN
```

**PASS:** learner can explain why a Pod owner like "ReplicaSet" is usually not the business owner and why exact controller UIDs must be verified.

## 19. Lab C — Checking the Right Container's `imageID` and Handling Mutable Tags

**Objective:** Distinguish **requested image** in PodSpec from **actual image** reported in status, including init/sidecar containers. Do not pull new images, query production registries, or modify Pods.

### 19.1. Print Spec Images Across All Container Types

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  . as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_kind":"regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_kind":"init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [._kind, .name, .image] | @tsv
'
```

Compare with Lab A, which printed `status...imageID`. A container showing `spec.image=registry/app:stable` while `status.imageID` holds a resolved digest is normal rather than inherently anomalous—verify against release records.

### 19.2. Conservatively Extract Digests

The extraction below **accepts only `@sha256:<64-hex>`** when present in `imageID`. Other formats remain `UNKNOWN`; never "coerce" Docker/containerd IDs into image manifest digests.

```bash
kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.status.containerStatuses // [])[]
  | . as $s
  | (
      try (.imageID | capture("@(?<digest>sha256:[0-9a-fA-F]{64})").digest)
      catch "UNKNOWN"
    ) as $digest
  | [
      $s.name,
      ($s.imageID // "NO_IMAGE_ID"),
      $digest
    ] | @tsv
'
```

**Limitation:** some runtime `imageID`s omit `@sha256` or return an **image config** digest rather than a manifest/index digest; extracted values must still be marked `digestType=UNKNOWN` unless corroborated by OCI/CRI evidence. `try/catch` only prevents parse errors; it is not signature verification.

### 19.3. Artifact Reconciliation Table

| Value | Source | Usage |
|---|---|---|
| `spec.image` | PodSpec | Deployment intent, tag/digest reference |
| `status.imageID` | Pod status | Raw runtime image identity |
| Release digest | CI/CD artifact record | Pre-deploy approved digest |
| OCI index → manifest | Registry manifest metadata | Explains multi-arch differences when present |
| Signature/provenance verdict | Trusted release/admission system | Proves signer/trust policy at the time |
| Scanner/SBOM | CI/scanner database | Identifies components/CVEs per artifact |
| Container ID | CRI/status/sensor | Pinpoints container instance at event time |

**Never use raw `imageID` as proof of a valid signer.** If an image was pulled by an approved digest yet the runtime reports a different ID format, check registry mappings and platform architecture before closing the finding.

## 20. Lab D — Distinguishing Kubernetes Events from Runtime Security Alerts

**Objective:** Use read-only APIs to find Kubernetes Events linked to an **exact Pod UID**, avoiding name-based grouping. This exercise does not touch host security sensors.

### 20.1. Query Kubernetes Events

```bash
ns="runtime-lab"

kubectl -n "$ns" get events -o json |
jq -r '
  .items[]
  | [
      (.metadata.namespace // "-"),
      (.involvedObject.kind // .regarding.kind // "-"),
      (.involvedObject.name // .regarding.name // "-"),
      (.involvedObject.uid // .regarding.uid // "UNKNOWN_UID"),
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

This handles fields from both `core/v1 Event` and `events.k8s.io/v1` where present; `kubectl get events` returns whichever API shape the server/client negotiates. Not every Event version guarantees all fields; inspect source-specific output if needed.

### 20.2. Filter by Exact UID

```bash
ns="runtime-lab"
pod="YOUR_POD_NAME"

pod_uid="$(kubectl -n "$ns" get pod "$pod" -o jsonpath='{.metadata.uid}')"

kubectl -n "$ns" get events -o json |
jq -r --arg uid "$pod_uid" '
  .items[]
  | select((.involvedObject.uid // .regarding.uid // "") == $uid)
  | [
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // "-")
    ] | @tsv
'
```

This command is read-only; the Pod may no longer exist or Events may have expired past TTL. Never treat **empty output** as proof the Pod never restarted, had no security events, or was never created/deleted. Check historical logs/CRI/container status snapshots when needed.

### 20.3. Valid Conclusions

- `FailedScheduling` or `FailedMount` explains why a Pod failed to start per release intent.
- `BackOff` indicates a restart/startup issue; inspect specific logs/sensors for root cause.
- `Pulled`/`Pulling` indicates image lifecycle events; **does not confirm the image is signed or CVE-free**.
- An Event with `regarding.uid=PodUID` is a stronger join than name-only Events.
- Kubernetes Events and runtime sensors are **two separate data sources**; never mechanically equate `Warning` with "security compromise."

## 21. Lab E — Offline Event Join with Snapshots by Container ID and Time

**Objective:** Perform a join **purely on synthetic JSON**, demonstrating why events from an old container must never be attached to a new Pod, nor a new image attributed to pre-restart events.

**Prerequisites:** `jq` on your personal lab machine. Create the two JSON files **only inside your personal practice directory**, never in Kubernetes or the module repository. `start`/`end`/`t` values are **synthetic time ticks** in a shared reference frame, not Unix epochs.

### 21.1. File `snapshots.json`

```json
[
  {
    "cluster": "lab-a",
    "containerId": "CID-001",
    "podUid": "POD-OLD",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OLD",
    "start": 100,
    "end": 199,
    "ownerUid": "DEPLOYMENT-1"
  },
  {
    "cluster": "lab-a",
    "containerId": "CID-002",
    "podUid": "POD-OLD",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OLD",
    "start": 200,
    "end": 299,
    "ownerUid": "DEPLOYMENT-1"
  },
  {
    "cluster": "lab-a",
    "containerId": "CID-003",
    "podUid": "POD-NEW",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-NEW",
    "start": 300,
    "end": 399,
    "ownerUid": "DEPLOYMENT-2"
  },
  {
    "cluster": "lab-b",
    "containerId": "CID-001",
    "podUid": "POD-OTHER-CLUSTER",
    "podName": "web-0",
    "container": "app",
    "imageId": "repo@sha256:DIGEST-OTHER",
    "start": 100,
    "end": 399,
    "ownerUid": "DEPLOYMENT-B"
  }
]
```

Strings like `DIGEST-OLD` are **conceptual placeholders**, not valid `sha256` digests; the example teaches join logic, not OCI digest verification.

### 21.2. File `events.json`

```json
[
  {
    "eventId": "EVT-01",
    "cluster": "lab-a",
    "containerId": "CID-001",
    "t": 150,
    "type": "process_start"
  },
  {
    "eventId": "EVT-02",
    "cluster": "lab-a",
    "containerId": "CID-002",
    "t": 225,
    "type": "process_start"
  },
  {
    "eventId": "EVT-03",
    "cluster": "lab-a",
    "containerId": "CID-003",
    "t": 325,
    "type": "process_start"
  },
  {
    "eventId": "EVT-04",
    "cluster": "lab-a",
    "containerId": "CID-UNKNOWN",
    "t": 230,
    "type": "process_start"
  },
  {
    "eventId": "EVT-05",
    "cluster": "lab-b",
    "containerId": "CID-001",
    "t": 150,
    "type": "process_start"
  }
]
```

### 21.3. Conservative Join with `jq`

```bash
# Run in your personal lab directory containing events.json and snapshots.json.
jq -n \
  --slurpfile events events.json \
  --slurpfile snapshots snapshots.json '
  $events[0][] as $e
  | [
      $snapshots[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .start <= $e.t
          and .end >= $e.t
        )
    ] as $matches
  | {
      eventId: $e.eventId,
      matchCount: ($matches | length),
      podUid: (
        if ($matches | length) == 1
        then $matches[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS"
        end
      ),
      imageId: (
        if ($matches | length) == 1
        then $matches[0].imageId
        else "UNKNOWN"
        end
      )
    }
'
```

**Expected:**

| Event | Match | Pod UID | Image |
|---|---:|---|---|
| EVT-01 | 1 | POD-OLD | DIGEST-OLD |
| EVT-02 | 1 | POD-OLD | DIGEST-OLD |
| EVT-03 | 1 | POD-NEW | DIGEST-NEW |
| EVT-04 | 0 | UNKNOWN_OR_AMBIGUOUS | UNKNOWN |
| EVT-05 | 1 | POD-OTHER-CLUSTER | DIGEST-OTHER |

The join deliberately uses **cluster + containerId + time window**, never Pod name. Omitting the cluster check lets `EVT-01` and `EVT-05` collide across clusters. Omitting the time window and `containerId` lets `web-0` misattribute the new image.

### 21.4. Extensions

- Add another snapshot with the same CID/cluster/time to create **`matchCount=2`**; output must be **`UNKNOWN_OR_AMBIGUOUS`**, never taking the first row.
- Change `event.t` to `401` (past all lifetimes) → `matchCount=0`.
- Add `sourceConfidence`/`snapshotObservedAt` fields and classify staleness.
- Simulate an event reaching SIEM late while preserving `t`; results must depend on event time, not when the analyst ran `kubectl`.
- Add a sidecar event with its own container ID; the image must point to the sidecar, never the app.

**PASS:** All 5 expected outputs exact; unmatched or ambiguous cases never auto-fill Pod/image.

## 22. Lab F — Finding Direct Owners and Detecting Missing Metadata

**Objective:** Generate a read-only report for **all Pods in the lab namespace**, using Pod UID and `ownerReferences` as triage keys. Never query across all namespaces without authorization.

### 22.1. Print Pods Without a Controller Owner

```bash
ns="runtime-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[]
  | select(
      ([.metadata.ownerReferences[]? | select(.controller == true)]
       | length) == 0
    )
  | [.metadata.name, .metadata.uid, "NO_CONTROLLER_OWNER"] | @tsv
'
```

Results do not mean "an attacker's orphan Pod"—some Pods are intentionally created directly. Check the service catalog/namespace owner and API audit for the creator (if enabled).

### 22.2. Print Pods with Controller `ownerRef` UIDs

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | ($p.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [
      $p.metadata.name,
      $p.metadata.uid,
      .kind,
      .name,
      .uid
    ] | @tsv
'
```

This yields only the **direct controller**; resolving the top-level Deployment/CronJob requires walking `kubectl get rs/job` or historical graphs as in Section 18.

### 22.3. When the Service Catalog Is Unavailable

Use this table:

| Field | Value |
|---|---|
| Cluster/namespace/Pod UID | From Kubernetes |
| Direct owner kind/name/UID | From `ownerReferences` |
| Top-level controller | Via owner chain or `UNKNOWN` |
| Team/app labels | Advisory hints only if unenforced |
| Namespace owner | Platform registry or `UNKNOWN` |
| Technical team | Trusted catalog or `UNKNOWN` |
| On-call | Verified on-call registry or SOC/Platform fallback |
| Missing evidence | Explicit list |
| Confidence | `HIGH`/`MEDIUM`/`LOW`/`UNKNOWN` |

**PASS:** never emit guessed emails/teams derived from image names without a verified catalog; retain `ownerRef` UID so it can still be joined once metadata arrives.

## 23. Lab G — Classifying Event Sources and Certainty Accurately

**Objective:** Practice triage on synthetic cases, avoiding "same Pod name = same owner" errors and never treating missing logs as safety.

| Case | Facts | Correct conclusion |
|---|---|---|
| A | Falco-like event has full CID; cache has Pod UID, `imageID` | Can attribute Pod/container with high confidence if time window matches |
| B | Event has only Pod name and team label | Owner attribution unverified |
| C | Pod deleted; historical snapshot has CID/UID/`imageID` | Use historical mapping, not live Pod |
| D | Status `imageID` differs from release index digest | Check OCI multi-arch mapping before declaring compromise |
| E | Host eBPF misses app syscalls while Pod uses gVisor | Likely sandbox visibility gap; need runtime-native evidence |
| F | Kubernetes Audit records `pods/exec` without shell commands | Never infer exact executed commands |
| G | Kubernetes Event `BackOff` without runtime alerts | Restart/startup issue, not yet a security finding |
| H | Sidecar image digest B triggered event; app digest A clean | Attribute finding to B, never merge into A |
| I | Service catalog says Team A; label says Team B | Ownership conflict; route to SOC/Platform to verify |
| J | Sensor captured only short CID across two nodes | Do not match without full ID/node/time evidence |
| K | One CronJob spawns many Jobs with similar batch names | Join Pod→Job UID→CronJob UID to separate runs |
| L | Critical alert lacks Pod metadata | Keep alert and route to SOC; never suppress |

### 23.1. Mini Report Template

```text
Case ID: H
Event source: runtime sensor
Observed process/action: unexpected shell in sidecar
Container attribution: full CID + matching Pod UID + event time
Container name: proxy-sidecar
Runtime imageID: digest B (raw evidence ref)
App imageID: digest A (not the observed container)
Controller: Deployment UID (via ReplicaSet owner UID)
Service owner: trusted catalog record (as-of event time)
Decision: INVESTIGATE SIDECAR B
Confidence: HIGH attribution, UNKNOWN intent
Next steps: check sidecar release provenance, Pod securityContext, audit, approved maintenance
```

**PASS:** each case separates *observed facts*, *inferences*, *evidence gaps*, and *next actions*, never collapsing events into "compromised" without facts.

## 24. Lab H — Offline Verification of "Same Pod Name, Different UID"

**Objective:** Reinforce a critical correlation pitfall in StatefulSets, Jobs, and Pod recreations.

### 24.1. Illustrative Data

```text
Record 1: cluster=lab-a, namespace=payments, name=cache-0,
          uid=U-001, created=09:00, deleted=09:05,
          imageID=DIGEST-OLD
Record 2: cluster=lab-a, namespace=payments, name=cache-0,
          uid=U-002, created=09:06, deleted=09:30,
          imageID=DIGEST-NEW
Event A:  eventTime=09:03, podName=cache-0, podUid=U-001
Event B:  eventTime=09:12, podName=cache-0, podUid=U-002
Event C:  eventTime=09:04, podName=cache-0, podUid=UNKNOWN
```

### 24.2. Reasoning Exercise

- Event A links to **`U-001`** and `DIGEST-OLD`.
- Event B links to **`U-002`** and `DIGEST-NEW`.
- Event C has **candidate `U-001`** based on the time window if clocks are trustworthy, though without verified clock sources it remains a **candidate, not verified**.
- If multiple clusters share that name/time, cluster identity is mandatory.
- Never claim "StatefulSet `cache-0` is an immutable Pod"—its ordinal/name persists across Pod replacements.

### 24.3. Advanced Scenario

Suppose `U-001`'s `ownerReferences` point to StatefulSet UID `S1`, and later the StatefulSet itself is deleted and recreated as UID `S2` with the same name. Querying the live StatefulSet by name would attach an old event to the new owner/release. Historical owner graphs and point-in-time catalog mappings are essential.

**PASS:** understands "name," "UID," and "controller UID" have distinct lifetimes; names are for display only.

## 25. Incident Drill A — Unexpected Shell in a Deployment's Sidecar

### 25.1. Hypothetical Context

Service `payments-api` runs in Kubernetes. Pods hold app container `api` and sidecar `proxy` using two different images. At 09:14 UTC, a Falco-like sensor emits `unexpected process start` with a full container ID pointing to `proxy`. CI release records for `api` show signature PASS, whereas inventory lacks a signer verdict for `proxy`. Initially, SOC considers closing the alert because "the app image is signed."

**Problem:** Checking the main app image says nothing about the sidecar event. The shell could be valid (debug/maintenance) or anomalous; you must identify the exact container and evaluate behavior in context.

### 25.2. Verification Chain

| Step | What must be proven | Source |
|---|---|---|
| 1 | Does raw event carry eventID, time, rule, host sensor, and full CID? | Sensor raw log |
| 2 | Which Pod UID and container name owned that CID at 09:14? | Historical CRI/K8s mapping |
| 3 | Which `imageID` was container `proxy` running? | `init`/`regular containerStatuses` snapshot |
| 4 | Which Pod → ReplicaSet → Deployment UID formed the controller path? | Historical owner graph |
| 5 | Which release added the sidecar/`proxy` image? | GitOps/Helm values/CI |
| 6 | Was image `proxy` signed/scanned/approved? | Signer/registry/SBOM |
| 7 | Were there Kubernetes Audit `pods/exec` or debug events nearby? | K8s Audit, RBAC context |
| 8 | What Linux/volume/IAM/network permissions did `proxy` hold? | PodSpec snapshot, cloud roles |
| 9 | Who is on-call for `proxy`/Platform/App? | Managed service catalog |
| 10 | Were there follow-on process/file/network events? | Runtime/CNI/app logs |

### 25.3. Evidence-Based Decisions

- If full CID/Pod UID match and only `proxy` had the unusual process, **attach the finding to the `proxy` digest**, not the app digest.
- If `pods/exec` came from authorized staff with a matching change ticket, it may be a false positive/authorized action; still verify command, timing, identity, and debug policy.
- If no `pods/exec` audit exists, do not conclude an attacker bypassed the Kubernetes API: the app/entrypoint/sidecar itself may have spawned the process, or audit logs may be missing due to retention/ingestion.
- If `proxy` mounts a runtime socket or runs `privileged`, elevate impact and coordinate Platform/Security; **never assume host compromise without proof**.
- If ownership comes solely from a user-editable label, route through SOC/Platform before sharing sensitive evidence.

### 25.4. Response Runbook

1. Open an incident/ticket ID; preserve raw alert, full CID, Pod UID, `imageID`, node, sensor source, and timestamp.
2. Snapshot Pod/controller/service state before rollout/deletion; check retention and evidence preservation.
3. If active threat and high severity, incident commander evaluates network isolation/credential revocation/rollout per procedure—avoid deleting before capturing vital evidence where safe.
4. Inspect signer/SBOM/CVEs of the **`proxy` image**; review sidecar injection changes and Helm values.
5. Reconcile the `exec`/debug caller's identity across Kubernetes Audit, IAM, and on-call change logs.
6. Identify the sidecar's owner (possibly a Platform vendor agent) while also notifying the service owner of data risk.
7. Fix image/config/privileges, canary, and read back `imageID` on new Pods rather than merely updating tags.
8. Review rule/alert routing, detection gaps, and incident timeline in the postmortem.

**Exercise Output:** write one sentence clearly separating *observed behavior*, *artifact identity*, *possible causes*, *owner*, and *missing evidence* without asserting "compromised" where facts are absent.

## 26. Incident Drill B — New CVE and a Completed Job

### 26.1. Hypothetical Context

A critical CVE is disclosed in a compression library inside `monthly-export:stable`. CI determines old digest `D-OLD` held the vulnerable component; tag `stable` now points to patched `D-NEW`. Last week, CronJob `monthly-export` spawned Job `monthly-export-abc` and a short-lived Pod; both were TTL-deleted before Security checked.

The team ran `kubectl get pods -A | grep monthly-export`, saw **zero Pods**, and proposed closing the finding.

**Mistake:** "No live Pods today" does not prove `D-OLD` never ran, never processed sensitive data, or left no persistent side effects.

### 26.2. Proper Investigation Sequence

1. From SBOM/scanner, confirm digest `D-OLD` and vulnerability scope, verifying digest type (index vs. manifest).
2. Query registry/CI release archives and historical `imageID → container ID → Pod UID` snapshots during CronJob execution windows.
3. Follow the historical owner graph: Pod UID → Job UID → CronJob UID, separating manually created Jobs if any.
4. Link batch execution IDs, output objects, storage/DB changes, and runtime IAM activity by timestamp.
5. Determine whether the workload actually invoked the vulnerable code path; never treat "package present" as proof of exploitation.
6. App/Data owners assess persistent effects (generated files, exported data) despite Pod deletion.
7. Rebuild, sign, and update the CronJob template to a **digest pin**, verifying the next run rather than relying on mutable tags.
8. SRE/Security check scheduled runs, retry/idempotency, new Pod `imageID`s, and clean up stale references.
9. If escalation/notification is required, base it on impact evidence and change history rather than asserting unproven data exfiltration.
10. Document any forensic gaps if historical Pod lifecycle snapshots were not retained.

### 26.3. Role Assignment

| Control/finding | Primary owner | Other roles |
|---|---|---|
| Image dependency CVE | App/Release | Security/scanner |
| CronJob chart/release digest | Batch team | SRE |
| Historical Pod/container mapping | Platform/Telemetry | SOC |
| Output data and RPO/RTO | Data owner | App |
| Vulnerability exploit assessment | Security/IR | App |
| Job/Pod evidence retention | Platform/SRE | Security compliance |

**Lesson:** Current image tag, current Pod list, and current business owner are **three mutable facts**. Historical correlation must retain digests, Pod/controller UIDs, and point-in-time ownership.

## 27. Incident Drill C — Metadata Pipeline Loses Visibility During Cluster Upgrade

### 27.1. Signals

- Node runtime sensors still emit many events, yet Pod UID enrichment rates plummet from baseline.
- Container IDs in events are truncated to short IDs while CRI mappings hold full IDs.
- Kubernetes informers repeatedly reconnect/relist; caches miss fast-completing Pods.
- Alerts get tagged Team "unknown" and the system proposes suppressing them as "noise."

This can be a **security incident in the monitoring platform itself**, not just a cosmetic dashboard bug: SOC could misattribute workloads during live incidents.

### 27.2. Triaging Without Broadening Host Privileges

| Check | Question |
|---|---|
| Sensor version/format | Did schema/`containerID` prefix change after upgrade? |
| CRI/kubelet status | Did the runtime or container ID format change? |
| Pod metadata cache | Are watches/relists/RBAC/field selectors failing? |
| Namespace scope | Did the agent's ServiceAccount or RoleBinding change? |
| Time synchronization | Are event time and metadata observed time skewed? |
| Agent health | Dropped events, buffer pressure, memory/CPU saturation? |
| Sandbox runtime | Are host events tagging VMM/helper instead of app? |
| Controller graph | Are `ownerRefs` intact while ReplicaSet/Job caches lag? |
| On-call mapping | Are catalog credentials/sync/expirations failing? |
| Data privacy | Did over-redaction strip needed join keys? |

### 27.3. Runbook

1. File an incident/platform ticket recording timestamps, un-enriched event counts, and affected clusters/nodes/runtimes.
2. Retain **raw events**; never drop them solely for lacking Pod metadata.
3. Route critical alerts to SOC/platform fallback immediately even when owner is unknown.
4. Restore adapters, schema caches, watches, and RBAC with minimal permissions; never grant permanent `cluster-admin`.
5. Replay historical snapshots and events once fixed; explicitly document unrecoverable gap intervals.
6. Verify with positive/negative test cases and false-join metrics before declaring recovery.
7. Review delayed high-severity alerts and whether containment decisions were affected.
8. Update sensor/CRI/K8s schema contracts, SLOs, rollbacks, and release gates.

**PASS:** pipeline reports "metadata coverage restored on runtime X, cluster Y, window Z" with evidence—never "all events were protected" when historical intervals were lost.

## 28. Integrating Monitoring and Correlation into CI/CD

### 28.1. Checks Starting at Build/Release

- Build produces image digest with provenance, SBOM, and scanner results; store release ID/commit/signer.
- Registry IAM protects digests and audits push/retag/delete; never grant write roles to runtime apps.
- CI renders Pod templates, listing **every container** and image reference/digest.
- GitOps/deployment records link service ID, environment, controller identity, and on-call route via a trusted catalog.
- Admission policies/PSA/tools verify pre-deploy rules without assuming admission checks runtime behavior.
- Controller rollouts and `imageID` readback supply **runtime truth** evidence.
- Telemetry pipeline tests sensor↔K8s metadata compatibility using unprivileged test workloads.
- Negative tests cover recreated Pods, short CIDs, vanished Jobs, differing OCI index/manifest digests, and untrusted owner labels.
- Dashboard/enrichment CI gates must never leak private service-catalog data or Kubernetes Secrets.

### 28.2. Post-Release Validation

| Stage | Evidence |
|---|---|
| Release approved | Git SHA, image digest/type, signer/SBOM verdict |
| Pod created | Pod UID, node, controller `ownerReferences`, container image refs |
| Container started | Full runtime container IDs + raw `imageID`s + start times |
| Runtime event test | Event ID/time, sensor/source, exact container mapping |
| Owner resolution | Service catalog ID, team/on-call, source + as-of time |
| Severity/context | `SecurityContext`, identity, data classification, network exposure |
| Alert delivery | SIEM/ticket with raw evidence reference and correlation confidence |
| Retry/dedup | No duplicate incidents from retried raw events, no false joins |
| Teardown | Deleted Pod still resolvable in historical event cache |
| Upgrades | K8s/CRI/sensor schema compatibility tests and metrics |

**Do not skip startup/restart lifecycles:** a controller can spin up multiple container instances briefly. Checking one `Running` Pod at the end of a rollout does not validate the whole mapping pipeline.

### 28.3. Product Acceptance Metrics

Internal policy example (not a universal standard):

```text
Runtime event enrichment:
  critical_alert_without_owner: must route to SOC within defined SLO
  verified_pod_uid_coverage: monitor by cluster/runtime/sensor
  imageid_digest_type_resolution: measured separately from CID matching
  false_join_rate: must not exceed approved threshold
  historical_event_replay: must support deleted/short-lived Pods
  oncall_mapping: trusted service catalog, fallback if missing
  sensor_drop_rate: alert on elevated loss
  evidence_retention: defined by security/privacy policy
```

Never publish fabricated thresholds like "99.99%" without measuring reality. Security/SRE/SOC jointly approve SLOs, retention, and `UNKNOWN` handling.

## 29. Production Checklist: Linking Runtime Events to Pods, Digests, and Owners

### 29.1. Event Sources and Identifiers

- [ ] Distinguishes raw runtime security events, Kubernetes Audit, and Kubernetes Events.
- [ ] Includes event ID, `eventTime` UTC, `ingestTime`, sensor source/version, rule ID, and severity.
- [ ] Stable cluster identity (not just display name); namespace and node accurately recorded.
- [ ] Pod UID included where source permits; never joins by Pod name alone by default.
- [ ] Full runtime container ID and CRI prefix preserved where available.
- [ ] Maps `containerID → Pod UID + container name + node + lifetime`.
- [ ] Restarts creating new container IDs are stored historically, not overwritten by matching container name.
- [ ] Init, restartable sidecar, regular, and ephemeral containers are distinguished.
- [ ] Host/guest/sandbox sensors have verified coverage matrices and time sync.
- [ ] Missing metadata handled via `PARTIAL`/`AMBIGUOUS`/`CONFLICT` states, never guessed.

### 29.2. Workload Ownership

- [ ] Pod `ownerReferences` parsed for `controller: true` and UID.
- [ ] Pod → ReplicaSet → Deployment path supported where applicable.
- [ ] Pod → Job → CronJob path supported where applicable; manually created Jobs handled separately.
- [ ] StatefulSets/DaemonSets/Operators/CRDs/direct Pods have owner-resolution fallbacks.
- [ ] Controller UID verified rather than relying solely on reusable names.
- [ ] Service catalog/managed source tracks owners, on-call, and change history.
- [ ] Self-declared labels are never the sole source of truth for containment/IR.
- [ ] Point-in-time (`as-of eventTime`) vs. current owner separated where needed.
- [ ] System agents/DaemonSets route to Platform owners, not App owners by default.
- [ ] Missing owners route to SOC/Platform fallback; critical events are never suppressed.

### 29.3. Artifacts and Release Provenance

- [ ] Declared image reference, status image, and raw `imageID` stored separately.
- [ ] `imageID` corresponds to the **exact** container emitting the event (never app image for sidecar).
- [ ] Distinguishes OCI index, platform manifest, and image config digests.
- [ ] Digest normalization preserves raw values and never mislabels digest types.
- [ ] Release records link CI commit/build/signing/SBOM/scanner evidence.
- [ ] Can query historical Pods/Jobs running CVE-affected digests even after Pod deletion.
- [ ] Mutable tags never used as historical artifact identity for past events.
- [ ] Registry/CI signing and K8s admission/runtime readback checked separately.
- [ ] When release `imageID` differs, multi-platform mapping checked before assuming compromise.
- [ ] Rollouts/redeploys verified by new runtime `imageID`, not Git updates alone.

### 29.4. Pipeline Quality and Incident Handling

- [ ] K8s watch/informer + historical lifecycle snapshots handle deletes/relists/gaps.
- [ ] Late-arriving events still join by event time, not just ingestion time.
- [ ] Deduplication uses full identity and time, preserving first/last/count/raw refs.
- [ ] Monitors event drops, enrichment lag, cache TTL, false-join rates, and owner latency.
- [ ] Fallbacks exist when K8s API, registry, catalog, or sensor integrations are unavailable.
- [ ] Critical alerts lacking owners still triage via SOC/Platform routes.
- [ ] Raw events/evidence have proper retention, access control, tamper evidence, and redaction.
- [ ] Kubernetes Audit policy avoids capturing unnecessary Secret/token payloads.
- [ ] Agents hold minimal RBAC/CRI permissions and never mount runtime sockets casually.
- [ ] Post-upgrade tests validate CRI IDs, metadata keys, and sandbox telemetry.
- [ ] Containment/rollback runbooks, evidence preservation, and incident commander approvals exist.
- [ ] Findings close with `PASS`/`FAIL`/`UNKNOWN`/`EXCEPTION` backed by evidence, not generic labels.

## 30. Common Misconceptions

**"Pod name is an immutable identifier."** False. Pods have distinct UIDs; names can be reused or closely duplicated.

**"Container ID stays the same when a container restarts."** No. A new container instance normally receives a new ID while Pod UID can persist.

**"Every Pod has exactly one image digest."** False. Pods may hold multiple regular, init, sidecar, and ephemeral containers with different images.

**"The `stable`/`latest` tag shows which image ran during the event."** No. Tags move; historical `imageID` is required.

**"Any `sha256` in `imageID` is the OCI image index digest."** No. It could be a manifest, config, or runtime ID—verify format/type.

**"An `imageID` proves the image is signed."** No. Signature/provenance verification is an independent check.

**"Deployment name is enough to identify the exact owner."** No. You need controller UID, `ownerReferences`, and a service catalog.

**"Pod belongs to a ReplicaSet, so the ReplicaSet is the responsible team."** No. `ownerReferences` describe Kubernetes object lifecycles, not on-call rotations.

**"A `team` label declared by the Pod is always truthful."** Not without admission/RBAC governance.

**"Once a Pod disappears from the API, related security events are meaningless."** False. Historical logs/snapshots and data impacts may still remain.

**"If a Job is no longer running, a CVE needs no investigation."** False. The Job may have processed/written data, making historical evidence crucial.

**"A Kubernetes Warning Event is proof of attack."** No. It may reflect scheduling/restarts; context is required.

**"Kubernetes Audit `pods/exec` logs every shell command executed."** No. Audit primarily records API requests/outcomes; runtime/terminal logs are a separate layer.

**"Falco/Tetragon/eBPF events always include Pod UID/owner."** No. Depends on driver/runtime/integration/version; verify field coverage.

**"Host eBPF seeing no syscalls means the process didn't execute it."** No, especially with sandbox VMs/user-space kernels or sensor event drops.

**"Matching by Pod name is enough in multi-cluster setups."** No. Cluster, Pod UID, container ID, and timestamp all matter.

**"With `matchCount=2`, we can just pick the first record."** No. Output is `AMBIGUOUS`/`CONFLICT` unless disambiguating evidence exists.

**"If enrichment rate is low, disable alerts to cut noise."** No. That can mask a severe blind spot; use SOC fallback.

**"If the app image is signed, the sidecar is harmless."** No. Look up the `imageID` of whichever container generated the event.

**"Mounting the containerd socket read-only to read `imageID` is safe."** False. Unix sockets can still receive mutating API calls if the client has permissions.

**"Severity and confidence are the same metric."** No. Dangerous behavior can remain high severity even when owner attribution has low confidence.

**"Deduplicating by `rule + Pod name` is enough."** No. It can wrongly collapse distinct Pod UIDs or container restarts.

**"Reading back the live Pod is enough to investigate any past event."** No. Historical snapshots, time-aware mappings, and retention are required.

## 31. Self-Check Questions and Answers

1. Why is `podName` not a durable key for security events?  
   **Because** names can be reused after Pod recreation; `podUid` identifies a specific lifetime.
2. Does a container restart create a new Pod UID?  
   **Not necessarily.** Pod UID can stay the same while runtime container ID usually changes.
3. Why must cluster identity be part of the join key?  
   **Because** multiple clusters can share identical namespace/Pod names and scoped source IDs.
4. Which source stores a Pod's `ownerReferences`?  
   **Kubernetes API metadata**, not the registry.
5. What is the typical path from a Pod belonging to a Deployment?  
   **Pod → ReplicaSet → Deployment**.
6. What is the typical path for a CronJob Pod?  
   **Pod → Job → CronJob**.
7. Is a direct Pod necessarily a "rogue" Pod?  
   **No.** It may be created intentionally; determine ownership via catalog/namespace policy.
8. Do `ownerReferences` always identify the accountable humans?  
   **No.** They describe relationships between Kubernetes API objects only.
9. Should you trust an unprotected `team=security` Pod label?  
   **No.** You need a verified catalog or admission + RBAC controls.
10. How do an image reference and an `imageID` differ?  
    **Reference is intent**; `imageID` is runtime-reported identity.
11. Does a mutable tag tell you which image digest ran last week?  
    **No.** You must preserve historical `imageID`s.
12. Can an OCI index digest and manifest digest differ on multi-platform images?  
    **Yes.** Runtimes pull per-platform manifests belonging to the index.
13. Is having a `sha256` enough to conclude an image is signed?  
    **No.** Trust policy and signature provenance checks are needed.
14. In a Pod with two containers, how should you join `imageID`?  
    **Container ID/name + Pod UID + status list** for the specific container that emitted the event.
15. Where are ephemeral debug containers listed?  
    **`spec.ephemeralContainers`** and runtime status **`ephemeralContainerStatuses`** when present.
16. Does `pods/exec` API Audit record all shell commands?  
    **No.** Runtime/app/session logs are needed where authorized.
17. Which field does a core Kubernetes Event use to reference an object?  
    **`involvedObject.uid`**; `events.k8s.io` uses `regarding.uid`.
18. Does a `BackOff` Event prove an attacker is exploiting the Pod?  
    **No.** It describes workload lifecycle; other evidence is needed.
19. Why does event time matter more than when the analyst ran a command?  
    **Because** Pods, containers, images, and owners may have changed or been deleted since.
20. If a full CID matches two snapshots at the same time, what should you do?  
    **Mark `AMBIGUOUS`/`CONFLICT`** and gather additional node/source evidence.
21. If a runtime event carries only a short CID, what should you do?  
    **Do not force a match.** Resolve the full CID via trusted lifecycle/CRI mappings or keep `LOW_CONFIDENCE`.
22. When a sensor misses gVisor/Kata processes, what do you infer?  
    **Likely a visibility gap**, not that the process didn't exist.
23. Why separate `ownerAtEvent` from `currentOwner`?  
    **Because** services change teams over time; current on-call may differ from the historical owner.
24. When a Pod is deleted, where do you retrieve its `imageID`?  
    **Historical lifecycle snapshots/logs/CRI/release evidence**, if retained.
25. Does a Falco-like event with priority Warning mean compromise is certain?  
    **No.** Detection context, confidence, and triage are required.
26. When a critical alert lacks metadata, should you suppress it?  
    **No.** Route to SOC/Platform fallback and fix the enrichment gap.
27. Why not mount the container runtime socket into an app for enrichment?  
    **Because** the socket can grant node/container administrative control.
28. Why not enable Kubernetes Audit `RequestResponse` for all Secrets?  
    **Because** it risks persisting sensitive payloads, creating security and compliance hazards.
29. Which metrics expose schema/CRI drift after an upgrade?  
    **Metadata enrichment success, false-join rate, missing queue size, and sensor drops** per runtime/version.
30. When can an alert be considered accurately linked to an owner?  
    **When** Pod/container/time, controller UID, trusted service catalog/on-call source, and confidence are all verified.

## 32. References and Capstone Exercise

The sources below help verify APIs, terminology, and capabilities for your **actual deployed Kubernetes/runtime/sensor versions**. This material does not assume every sensor shares field names or every cluster provides host telemetry.

### 32.1. Kubernetes Identities, Lifecycle, and Auditing

- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — Namespaces, object names, and UIDs.
- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences` and garbage collection.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container lifecycles, statuses.
- [Kubernetes — Workload Resources](https://kubernetes.io/docs/concepts/workloads/controllers/) — Deployment/ReplicaSet/StatefulSet/DaemonSet/Job/CronJob.
- [Kubernetes — Kubernetes API Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit policy, event stages, and privacy.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — Kubernetes Events fields.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Restricting telemetry agent permissions.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug container metadata/permissions.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image IDs, digests, and pull semantics.

### 32.2. Runtime Sensors and Telemetry

- [Falco Documentation](https://falco.org/docs/) — Runtime security rules/events, Kubernetes metadata, and output fields per version.
- [Falco Rules](https://falco.org/docs/concepts/rules/) — Rule engine, priorities, and output formats.
- [Tetragon Documentation](https://tetragon.io/docs/) — Process/runtime observability and Kubernetes enrichment.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Resource attributes, containers/Kubernetes, and log correlation.
- [Cilium Documentation](https://docs.cilium.io/en/stable/) — CNI/network visibility per deployment.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet, CRI runtime, and container lifecycle.
- [gVisor Documentation](https://gvisor.dev/docs/) — Syscall interception and runtime visibility boundaries.
- [Kata Containers](https://katacontainers.io/) — Guest/VM-backed isolation and observability boundaries.

### 32.3. Artifacts, Provenance, and Security

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image index/manifest/config digests.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signature and attestation verification.
- [SLSA Framework](https://slsa.dev/) — Build provenance and supply-chain controls.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Multi-layer security posture.

### 32.4. DevSecOps Capstone Exercise

Select **a synthetic Pod** (or a Pod in an authorized lab namespace) and compile a triage dossier:

```text
Event ID / eventTime UTC / ingestTime: ...
Raw event source, sensor version, rule ID: ...
Cluster identity / namespace / Pod UID: ...
Node / full containerID / container name: ...
Historical start/stop window: ...
Spec image / raw runtime imageID / digest type: ...
CI release digest / OCI index membership / signer/SBOM: ...
Direct ownerRef kind/name/UID: ...
Top-level controller kind/name/UID: ...
Managed service catalog ID / owner at event: ...
Current owner / verified on-call route: ...
Observed behavior vs inferred cause: ...
Enrichment confidence/status and missing fields: ...
Security risk and data/privilege exposure: ...
Evidence references / redaction and retention: ...
Next authorized action / incident route: ...
Decision: PASS / FAIL / UNKNOWN / EXCEPTION
```

**PASS Criteria:** prove *which container instance* the event belongs to, *which Pod UID*, *which runtime-reported image digest*, and *which verified owner*. You must also clearly explain when **not to join** due to missing UIDs, unknown digest types, untrusted owner labels, or stale metadata.

**Remember:** "Good runtime monitoring" is more than spotting an unfamiliar process. An actionable DevSecOps system requires **event time + container ID + Pod UID + `imageID`/digest + controller owner graph + trusted owner source + confidence**. When Pods are deleted, image tags change, or telemetry drops, **preserving history, keeping raw evidence, refusing to guess, and maintaining on-call fallbacks** define the true value of runtime monitoring.
