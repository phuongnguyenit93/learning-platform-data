# Detecting, Containing, and Investigating Containers with Anomalous Behavior

> **Module:** DEVSECOPS_CONTAINER_SECURITY — Container security across build, distribution, and workload operations.  
> **Chapter:** Integrated Exercises  
> **Focus:** Detecting anomalous behavior in containers/Pods, assessing scope, controlled containment, preserving evidence, root-cause investigation, eradicating entry vectors, recovery, and post-incident verification.

## 1. Learning Objectives

After this exercise, learners can:

1. Identify anomalous signals from runtime, processes, network, filesystem, Kubernetes API, IAM/secrets, image registries, and CI/CD.
2. Distinguish alerts, suspicious activity, confirmed incidents, policy violations, and false positives using evidence.
3. Correlate cluster, namespace, Pod UID, container ID, `imageID`/digest, node, controller, service owner, and timestamps.
4. Assess severity based on exploit evidence, privileges, ingress/egress, data sensitivity, credentials, and blast radius.
5. Plan containment for Pods/containers/nodes/namespaces/networks/identities without destroying evidence or causing uncontrolled outages.
6. Understand the limits of Kubernetes NetworkPolicy, CNI, cloud firewalls, service meshes, and provider-managed runtimes.
7. Collect metadata, logs, audit events, image provenance, runtime telemetry, and snapshots under chain of custody.
8. Investigate unfamiliar processes, outbound connections, file drift, service-account token access, image mismatches, and privilege escalation.
9. Distinguish containment, eradication, rebuild, recovery, and verified closure.
10. Rebuild from trusted sources, rotate credentials in scope, deploy new digests, and verify all related workloads.
11. Practice offline or read-only labs without executing malware, accessing Secret payloads, or modifying production.
12. Write incident timelines, evidence inventories, decision logs, owners/actions/deadlines, and post-incident improvements.

## 2. Integrated Scenario

A `payments-api` service runs on production Kubernetes. The SOC receives an alert from a runtime sensor: a container shows a process tree diverging from its baseline and outbound traffic to a destination outside the allowlist. At the same time:

- The Pod runs an image digest that does not match the release record.
- The container recently restarted; the Pod name stayed the same, but the container ID changed.
- The namespace has a ServiceAccount bound to a ClusterRole broader than the application needs.
- A node agent also holds host-level privileges and emits telemetry; isolating the node could impact multiple services.
- A new Deployment merged, yet an old ReplicaSet and CronJob template still reference the old image.

The response team must determine whether the alert targets the right workload, whether the behavior is explained by an authorized release, whether credential misuse/data access/persistence occurred, how far the scope extends, what needs containment, what evidence to preserve, whether credentials need rotation, which image/pipeline requires rebuilding, and what criteria suffice to declare resolution complete.

All data and names in this lesson are **simulated examples** and do not describe a real system.

## 3. Container Incident Response Principles

### 3.1. Prioritize Safety, Scope, and Evidence

- **Never delete a suspicious Pod/container immediately** just to clear the dashboard. Deletion can destroy the writable layer, process context, ephemeral state, and runtime metadata.
- **Never re-run a suspected compromised image** to reproduce behavior. Use collected evidence, static inspection, and approved forensic sandboxes.
- **Never `kubectl exec` into a suspected compromised container** to "take a look." Executing commands spawns new processes, alters state, and taints evidence.
- **Never dump Secret payloads, tokens, private keys, or credential-bearing environments** into tickets/chat.
- **Never cordon, drain, delete, or scale production** before assessing blast radius and obtaining approval.
- **Never assume NetworkPolicy blocks traffic by default**; inspect the CNI, existing policies, and out-of-cluster paths.
- **Never use Pod names or mutable tags as durable identities**; record Pod UID, container ID, digest type, and timestamps.
- **Never mistake Kubernetes Events for Kubernetes API Audit**; they are distinct sources.
- **Never declare patched right after building an image**; perform runtime readback across the entire affected scope.

### 3.2. Incident States

| State | Meaning | Minimum Evidence |
|---|---|---|
| `ALERT_OPEN` | Signal generated, not yet triaged | Alert ID, source, event time |
| `TRIAGE` | Identifying asset/behavior | Pod/container identity, baseline, owner |
| `SUSPECTED` | Multiple credible signals, unconfirmed | Correlated telemetry and gaps |
| `CONFIRMED` | Sufficient basis per incident policy | Incident lead decision + evidence |
| `CONTAINMENT_IN_PROGRESS` | Exposure-reduction measures being deployed | Change/approval, scope, monitoring |
| `CONTAINED` | Exposure restricted and verified | Effective network/identity/workload state |
| `INVESTIGATING` | Analyzing scope and root cause | Evidence inventory, timeline, hypotheses |
| `ERADICATING` | Removing source/persistence | Trusted rebuild, identity remediation |
| `RECOVERING` | Partial recovery via canary | Health, security, and business validation |
| `RESOLVED_VERIFIED` | Scope remediated and verification passed | Runtime readback, residual risk approval |
| `MONITORING` | Watching for recurrence | Detection coverage, review window |
| `CLOSED` | IR/owner approves closure | Closure report, actions, retention |

An alert may close as a false positive after triage, with rationale and evidence documented. Never promote `SUSPECTED` to `CONFIRMED` solely because a scanner severity says Critical.

## 4. Signal Architecture and Detection Sources

### 4.1. Telemetry Sources

| Source | Useful Indicators | Limitations |
|---|---|---|
| Runtime sensor (eBPF/Falco/Tetragon or equivalent) | Process execution, syscalls, namespaces/capabilities, file/network activity | Depends on kernel/runtime, rule coverage, and event drops |
| Kubernetes API/Audit | Pod create/update/exec, RBAC changes, ServiceAccounts, ephemeral containers | Audit policy/sink/retention govern coverage |
| Container runtime/CRI | Container ID, image reference/`imageID`, start/stop, exit reason | Raw `imageID` format depends on runtime |
| Node OS logs | systemd/journald, audit subsystem, kernel, kubelet, CRI | Requires node access and historical retention |
| CNI/network flow | DNS, ingress/egress, denied/allowed flows | Flow records do not always include process identity |
| Cloud control plane | IAM, KMS, load balancers, security groups, registry/API audit | Managed provider vs. customer visibility differs |
| Registry | Push, tag mutation, delete, pull identity, signatures/attestations | Current tag does not reveal all historical digests |
| CI/CD | Source commit, builder, workflow, artifact digest, secrets access audit | CI success does not prove production rollout |
| Application telemetry | Authentication anomalies, errors, data access, business actions | Must protect PII and enforce authorization |
| Threat intel/advisories | Known exploited CVEs, publisher/digest notices | Does not by itself prove workload compromise |

### 4.2. Behavior Categories to Detect

**Anomalous Processes**

- Process or binary not belonging to the workload baseline.
- Shell/interpreter appearing in a production image that needs no shell.
- Package manager, download utility, or debug tool running unexpectedly.
- Process tree/parent-child relationship inconsistent with the entrypoint.
- Sudden CPU/memory/process-count spike, potentially indicating cryptomining or an abnormal loop.
- Process attempting to access host namespaces, devices, runtime sockets, or metadata services.

**Anomalous Network Activity**

- Egress to a new, rare, or functionally unrelated domain/IP/ASN.
- Spike in DNS queries or patterns diverging from baseline.
- Connections to policy-prohibited destinations, unfamiliar ports/protocols, or beacon-like periodicity.
- Workload needing no outbound access initiating Internet connections.
- Unusual data transfer volume/timing from services handling sensitive data.
- Pod calling the Kubernetes API using an identity misaligned with its role.

**Filesystem and Configuration**

- New executable/file appearing in the writable layer.
- Binary checksum diverging from the image filesystem baseline.
- File permissions/setuid/capabilities or mounts altered.
- Config/entrypoint/command differing from GitOps desired state.
- Volume/`hostPath`/runtime socket appearing outside the approved template.
- Image reference or runtime digest not matching release evidence.

**Identity and Kubernetes API**

- ServiceAccount token used from an unexpected workload.
- New Role/ClusterRole/Binding created or wildcard permissions added.
- Privileged or `hostPath` Pod/DaemonSet created outside change control.
- Ephemeral debug container attached unexpectedly.
- Exec/attach/port-forward from an unusual identity or at an unusual time.
- Cloud IAM role or registry token used from an unexpected node/service.

### 4.3. A Single Alert Is Not a Conclusion

A shell inside a container might be an approved debug session; outbound traffic to a new domain might be a vendor endpoint; a CPU spike might be a batch job; an image digest mismatch might reflect OCI index/manifest semantics or a mirror. Triage must check multiple independent sources, timestamps, owners, change records, and runtime identity.

## 5. End-to-End Incident Handling Chain

```mermaid
flowchart TD
  A["Detect: runtime, API, network, registry, app"] --> B["Triage: verify identity, timeline, baseline"]
  B --> C{"Credible security incident?"}
  C -- "No" --> FP["Document false positive / tuning action"]
  C -- "Yes / uncertain high risk" --> D["Declare incident and assign commander"]
  D --> E["Preserve volatile and durable evidence"]
  E --> F["Contain workload, network, node or identity"]
  F --> G["Investigate scope, persistence and data impact"]
  G --> H["Eradicate: revoke, rebuild, patch, policy fix"]
  H --> I["Recover with canary and security checks"]
  I --> J["Runtime readback and enhanced monitoring"]
  J --> K["Verified closure and post-incident review"]
```

Sequence can adapt. During active data exfiltration or known exploited behavior, containment may need to start immediately while capturing minimum viable evidence. The IR lead balances evidence preservation with damage reduction, never delaying containment solely to finish paperwork.

## 6. Early-Minute Triage

### 6.1. Alert Validation

Collect these fields:

- Alert ID, rule name/version, sensor/source, severity, and confidence.
- Event occurrence time, sensor event time, SIEM ingest time, and alert creation time.
- Cluster/account/project, region, node pool, namespace.
- Pod name and Pod UID, owner/controller UID.
- Container name/kind (regular/init/ephemeral), full container ID.
- Declared image reference, raw runtime `imageID`, resolved digest type if available.
- Service ID, business owner, on-call, and environment.
- Process identity/parent process, executable hash/path (if captured by the sensor).
- Network source/destination metadata, protocol, bytes, DNS metadata per policy.
- Related API audit, registry, CI/CD, and cloud IAM events.
- Approved deployments, maintenance, autoscaling, or debugging sessions inside the time window.

### 6.2. Hypothesis Testing

1. **Change correlation:** Was there a legitimate deployment/rollout/config/feature flag/cron schedule right before the alert?
2. **Image identity:** Does runtime `imageID` resolve to a signed release digest? Were multi-arch index/manifest semantics handled accurately?
3. **Workload behavior:** Does the behavior align with application function, startup scripts, health checks, telemetry sidecars, or batch jobs?
4. **Identity:** Do ServiceAccount/cloud identity permissions and activity match the workload?
5. **Network:** Does the destination belong to an approved dependency/proxy/observability endpoint?
6. **Host exposure:** Does the Pod have `privileged`, `hostPID`, `hostNetwork`, `hostPath`, devices, or runtime sockets?
7. **Scope:** Does the same digest/service account/node/CI builder appear in another cluster?
8. **Evidence confidence:** Do events have complete timestamps/Pod UIDs/containerIDs? Do independent sources corroborate?

### 6.3. Severity Classification

| Level | Typical Signals | Action |
|---|---|---|
| `P1/Critical` | Credible active exploitation, sensitive data exfiltration, privileged host access, or multiple services affected | Major incident, incident commander, urgent containment per runbook |
| `P2/High` | Strong suspicion of runtime compromise, credential misuse, unapproved privileged workload, suspicious production egress | IR/SOC + Platform/App owner; prioritize containment and evidence |
| `P3/Medium` | Policy drift, unconfirmed suspicious behavior, narrow scope/low privilege | Time-bound triage, collect evidence, and inspect changes |
| `P4/Low` | Likely benign baseline deviation, no impact evidence | Owner review; tune detection if proven false positive |

This is an illustrative model; organizational severity policies may differ. Severity is never determined solely from CVSS or a single rule label.

## 7. Determining Scope and Blast Radius

### 7.1. From Container to Service

Build an identity graph:

**cluster → namespace → Pod UID → containerID → imageID/digest → controller UID → service ID → owner**

Expand along:

- Same image digest/index/platform manifest.
- Same base image/build run/source commit/builder identity.
- Same ServiceAccount/Role/ClusterRoleBinding or cloud workload identity.
- Same node/node pool/runtime version.
- Same secret reference/KMS permission class (metadata only, no payloads).
- Same registry repository/push principal/signing identity.
- Same egress destination, ingress route, service mesh identity.
- Same deployment revision/old ReplicaSet/CronJob/Job/StatefulSet/DaemonSet.
- Clusters/regions sharing mirrors or the same artifact digest.

### 7.2. Declared, Observed, Historical, and External Scope

- **Declared:** GitOps, Helm/Kustomize, Deployment/StatefulSet/DaemonSet/CronJob templates.
- **Observed:** live PodSpec, Pod UID, per-container statuses, runtime `imageID`, node, and network telemetry.
- **Historical:** events/logs/snapshots prior to Pod restart/GC.
- **External:** registry, CI, cloud IAM, load balancers, vault, managed service revisions/tasks.

Relying solely on desired state misses drift/old Pods; relying solely on the live API misses completed Jobs; relying solely on registry tags misses which exact bytes runtime actually executed.

### 7.3. Identifying an Authoritative Service Owner

A Pod `team` label can help, but it is not always authoritative. Join via controller UID, namespace ownership, service catalog, GitOps repository, release metadata, and on-call registry. If the owner cannot be resolved, record `OWNER_UNKNOWN` and escalate to Platform; never assign incidents solely by self-declared labels.

## 8. Preserving Evidence and Chain of Custody

### 8.1. Evidence to Preserve

| Evidence | Purpose | Notes |
|---|---|---|
| Alert/raw event | Rule, source, timestamp, confidence | Keep event ID and raw source reference |
| Pod/Controller snapshot | UID, owner, spec, node, service account | Redact env/annotations holding secrets |
| Container status | Container ID, image, `imageID`, restart count, state | Record per container kind |
| Runtime process/network events | Process tree, file/network behavior | Keep event time and sensor/rule version |
| Node/runtime logs | Kubelet/CRI/kernel/audit | Separate node/provider permissions and retention |
| Kubernetes API Audit | Actor, verb, resource, response/time | Policy may redact/exclude fields |
| Registry/CI provenance | Digest, signer, builder, source commit, push actor | Never place signing private keys in evidence |
| Network/cloud flow logs | Source/destination/time/bytes/decision | Protect PII and customer metadata |
| Service/application logs | Business actions/errors/auth outcomes | Retain only necessary data |
| Forensic snapshot | Approved volume/memory/runtime artifacts | Requires IR procedure, custody, and privacy approval |

### 8.2. Sample Evidence Manifest

```yaml
# Record template, not a Kubernetes resource.
incidentId: IR-LAB-009
evidence:
  - evidenceId: EV-001
    type: kubernetes-pod-metadata
    source: authorized-kubernetes-api-snapshot
    clusterId: lab-cluster-a
    namespace: payments
    podUid: pod-uid-placeholder
    collectedAtUtc: "2026-12-14T09:30:00Z"
    collector: incident-response-readonly
    toolVersion: "record-actual-version"
    rawEvidenceRef: "restricted-store://IR-LAB-009/EV-001"
    integrity:
      algorithm: SHA-256
      digest: "calculated-by-approved-evidence-pipeline"
    redaction: "secret-values-omitted"
    collectedBy: "authorized-responder"
    reviewer: "evidence-custodian"
```

Values are placeholders. Never record dummy digests as if genuinely hashed; never store Secret data or raw tokens in tickets. Evidence stores require ACLs, retention, policy-compliant immutable/versioned storage, and access logs.

### 8.3. Chain of Custody

1. Record who collected it, when (UTC), from what source, and with what tool/version/permissions.
2. Preserve raw source references, not just edited summaries.
3. Hash evidence files via an approved pipeline; record the algorithm and real digest.
4. Log every transfer, access, redaction, parsing, or transformation.
5. Distinguish originals from redacted/filtered copies.
6. Synchronize source clocks; record clock skew and event time vs. ingest time.
7. Restrict access by incident role; never copy evidence into public chat.
8. When evidence is missing, record the gap and its impact on conclusions rather than fabricating data.

## 9. Read-Only Kubernetes Metadata Collection

### 9.1. Preflight and Permissions

Use the exact context/namespace/cluster assigned to the responder. `kubectl get` is read-only at the resource level but still generates API audit events and may be rate-limited. If `Forbidden` occurs, record the permission gap and ask an authorized person to collect per runbook; **never request `cluster-admin` or impersonate**.

```bash
kubectl config current-context
kubectl version -o yaml

ns="payments"
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'
```

Never output kubeconfigs or credentials into reports. Cross-check the current context against trusted cluster inventory to avoid investigating the wrong cluster.

### 9.2. Per-Container Identity Snapshot

```bash
ns="payments"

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
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "UNKNOWN"),
      (.image // "UNKNOWN"),
      (.imageID // "UNKNOWN"),
      (.restartCount | tostring),
      (.state.running.startedAt // .state.terminated.finishedAt // "UNKNOWN")
    ] | @tsv
'
```

Interpretation:

- Preserve raw `imageID` verbatim; do not strip prefixes to compare against OCI digests before verifying CRI semantics.
- Container restarts can change `containerID`; retain each lifecycle separately.
- Ephemeral containers can provide debug context but are also runtime changes requiring audit checks.
- Status lists do not necessarily represent every container that ran during the incident; collect historical evidence.
- Pod names can be reused; Pod UID is the instance identifier.

### 9.3. Sanitized PodSpec Snapshot

```bash
kubectl -n "$ns" get pods -o json |
jq '
  .items[]
  | {
      namespace: .metadata.namespace,
      name: .metadata.name,
      uid: .metadata.uid,
      ownerReferences: .metadata.ownerReferences,
      nodeName: .spec.nodeName,
      serviceAccountName: .spec.serviceAccountName,
      hostNetwork: .spec.hostNetwork,
      hostPID: .spec.hostPID,
      hostIPC: .spec.hostIPC,
      containers: [
        .spec.containers[]?
        | {name, image, securityContext, volumeMounts}
      ],
      initContainers: [
        .spec.initContainers[]?
        | {name, image, securityContext, volumeMounts}
      ],
      volumes: [
        .spec.volumes[]?
        | {
            name,
            hostPath: (
              if .hostPath == null then null
              else {path: .hostPath.path, type: .hostPath.type}
              end
            )
          }
      ]
    }
'
```

Output only the fields required for investigation. Never serialize the full Pod object if annotations/`env`/Secret references hold sensitive data. This command omits certain fields such as ephemeral container specs; if an incident involves ephemeral debugging, collect the appropriate endpoint/resource per API version and granted permissions.

## 10. Containing Workloads: Deciding by Blast Radius

### 10.1. Containment Layers

| Scope | Measures to Consider | Impact / Risk |
|---|---|---|
| Process/workload | Stop/suspend function via approved controls | May lose volatile evidence or cause disruption |
| Pod | Quarantine Pod/replica, shift routing | Controller may spawn a replacement Pod automatically |
| Network | CNI-native policy, security group, firewall, service mesh deny | May block telemetry, DNS, or dependencies |
| Identity | Revoke/disable token/role/credential, rotate secrets | Other apps sharing the same identity are impacted |
| Node | Cordon/network-isolate/drain per approval | Multiple Pods/services on the same node are impacted |
| Namespace/cluster | Admission freeze, restrict API access | Wide blast radius; requires incident commander |
| Registry/CI | Quarantine digest, block promotion/push identity | May impact legitimate releases |

### 10.2. Choosing Measures

Before every action, answer: Is the signal sufficiently credible? What is the exact asset/identity? Which volatile evidence must be preserved? Can containment be narrower? Will logging/DNS/control-plane/storage be affected? Will controllers recreate the workload? Who approves and observes effectiveness? What are rollback/restore conditions?

### 10.3. NetworkPolicy: Understand Semantics Before Calling It Isolation

Standard Kubernetes NetworkPolicy has **allow-list, additive** semantics. If a Pod is selected by multiple policies, allow rules across those policies combine. Consequently:

- A default-deny policy is **not a high-priority deny rule** that overrides other allow policies.
- If another allow-all ingress/egress policy also selects the Pod, adding a default-deny policy does not necessarily isolate traffic.
- NetworkPolicy takes effect only if the CNI supports and enforces the needed semantics.
- `hostNetwork` Pods, node traffic, cloud load balancers, service meshes, eBPF CNIs, and external endpoints may behave differently.
- Egress deny can sever DNS, telemetry, control-plane communications, and dependencies.
- Policies cover only matching Pods; wrong selectors can leave workloads unprotected.

When deny/priority semantics or guaranteed quarantine is needed, use CNI-native deny/priority policies, firewalls, cloud security groups, or service meshes with platform-verified semantics. Never claim isolated merely because a YAML object was created.

### 10.4. Sample NetworkPolicy for Offline Analysis

```yaml
# LAB SAMPLE FOR REVIEW ONLY; DO NOT APPLY TO PRODUCTION.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine-review-example
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      incident-scope: IR-LAB-009
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This sample selects Pods and declares no allow rules inside this policy. **It does not guarantee absolute isolation** if other policies allow traffic or the CNI does not enforce. Inspect selectors, all policies, CNI behavior, cloud ingress/egress, and out-of-band evidence channels. In this exercise, analyze the YAML offline only.

### 10.5. Cordon/Drain/Delete Is Not the Default First Move

- Cordon prevents new Pods from scheduling onto a node; it **does not** stop running processes or active network flows.
- Drain evicts Pods per policy/PDB and can cause downtime or trigger replacements.
- Deleting a Pod can cause its controller to recreate a Pod using the exact same unfixed template/image/credentials.
- Stopping a container can lose volatile state without addressing token/CI/registry root causes.
- Node isolation requires coordination across SRE/Cloud/IR plus a preservation plan.

Perform mutating operations only with incident commander/owner approval, backed by blast-radius/rollback and evidence plans.

## 11. Preserving Investigation Capability During Containment

Before cutting egress, check whether runtime sensors, log forwarders, DNS resolvers, cloud control-plane logs, and IR management channels need dedicated paths. Otherwise, containment can accidentally blind evidence collection or coordination.

A pragmatic order:

1. Record alerts and asset identities/timestamps immediately.
2. Snapshot metadata and event references via read-only APIs.
3. Preserve logs/telemetry/registry/CI/cloud audits inside the incident window.
4. If volatile evidence is needed, use approved forensic procedures and responders; never manually `exec`.
5. Apply the narrowest feasible containment, or broader if damage severity demands.
6. Verify containment from independent sources: flow logs/traffic tests/identity denials/runtime status.
7. Continue collecting new events and document any evidence gaps caused by isolation.
8. Retain raw evidence and containment change/audit logs.

In an active P1 exfiltration, do not wait through all 8 steps before isolating; capture minimum viable evidence and act per the incident commander.

## 12. Investigating Process, Network, and Filesystem

### 12.1. Process Tree

Inspect image entrypoint/command and expected parent process; binary hash/path, package provenance, runtime layers, and writable-layer changes; process start time, UID/GID, capabilities, and namespace context; unexpected shells/interpreters/package managers/download clients/crypto-like CPU profiles; whether the process came from an init script, health check, debug session, sidecar, or operator; and whether the sensor event matches the exact container ID/Pod UID at that timestamp.

Never `exec`, attach a debugger, or install tools into a suspected compromised container to dump process lists. Use runtime sensors/node forensic interfaces per approved procedures.

### 12.2. Network Activity

Inspect DNS query names/timing/resolvers; destination IPs/domains/ASNs/ports/protocols/connection durations/bytes; ingress sources/services/LB routes/public exposure; egress policies/CNI/host firewalls/cloud security groups; service mesh identity/mTLS; correlation with app requests/release changes/known dependencies; and data classification plus workload data access rights.

Never conclude C2 solely from a new domain or unfamiliar port. Corroborate reputation/source context, process correlation, behavioral time series, and owner confirmation.

### 12.3. Filesystem and Volumes

- Distinguish read-only image layers, writable container layer, `tmpfs`/`emptyDir`, PVCs, and `hostPath`.
- Record file metadata/hashes/paths/mtimes/owners/modes via approved forensic tools.
- Look for new executables, config/cron/service edits, and anomalous startup scripts.
- Inspect mount sources and permissions without reading Secret contents.
- If a PVC holds business data, coordinate with Data Owner/Privacy/IR prior to snapshotting/copying.
- Container filesystems disappear when a Pod is recreated; snapshot beforehand when necessary and authorized.

File modifications in the writable layer may be runtime drift or normal caches/temps/logs. Compare against baseline and process owners; never infer compromise from an `mtime` alone.

## 13. Investigating Identity, Secrets, and Kubernetes API

### 13.1. ServiceAccount and RBAC

Gather metadata on Pod `serviceAccountName`, Pod/SA `automountServiceAccountToken`, RoleBindings/ClusterRoleBindings and subjects, rules/verbs/resources/API groups, wildcards/`escalate`/`bind`/`impersonate`/`pods/exec`/Secret reads; API Audit actors/source IPs/user-agents/verbs/resources/timestamps; and cloud workload identity mappings plus IAM policy changes.

`kubectl auth can-i` checks the current context identity's permissions, not all service accounts. If lacking read permissions on bindings, record `RBAC_EVIDENCE_INCOMPLETE`; never self-request `cluster-admin`.

### 13.2. Secrets and Credentials

- Identify relevant credential references/identities: Secret object name/UID, vault path ID, cloud role, registry service account.
- Use audit metadata to determine who read/rotated/modified them without dumping payloads.
- If tokens/credentials may be exposed, the incident commander + IAM/owners decide revoke/rotate scope.
- Check whether credentials are shared across namespaces/services/CI runners.
- Verify rotation completion, propagation, stale replicas, rollback plans, and failed authentications.
- Never paste token values or guessable hashes into tickets; cite secret version IDs/credential IDs per policy.

Rotation can disrupt services; map consumers and run staged rollouts. Credentials holding cluster-wide or registry push rights demand blast-radius evaluation before revocation.

### 13.3. Kubernetes API Audit

API Audit helps confirm actors/verbs/resources/timestamps and request/response details depending on audit level/policy. However, Kubernetes Events do not replace Audit; policies may omit resources or request bodies; `RequestResponse` logs may hold sensitive data; managed control-plane audits may reside with the provider; and sink outages must be recorded as explicit forensic gaps/time windows.

## 14. Investigating Image, Registry, and CI/CD

Reconcile raw runtime `imageID` and CRI formats; OCI index/manifest/config digests and platform memberships; registry repositories/push/pull principals; signature/attestation subjects and signers; SBOM/package versions/scanner DBs; build runs/source commits/builders/workflows; base image digests/vendor advisories; and release approvals/GitOps revisions.

Upon a digest mismatch, first check OCI mappings/mirrors/runtime semantics/timestamps. Call it tampering only when evidence shows the artifact lacks approved provenance or exhibits registry/CI compromise indicators.

Indicators include workflow edits outside PRs, unusual runner/toolchain/builder identities, registry pushes from unfamiliar principals, tag overwrites/deletions, signer misuse, unsigned/provenance-free images, unexpected dependency/base changes, unusual CI secret access, or artifact promotion bypasses.

**Never rotate all credentials blindly.** Determine affected principals/credentials, privileges, consumer scopes, and sequencing; let IAM/CI owners execute controlled rotations.

## 15. Eradication: Removing the Root Cause, Not Just the Container

### 15.1. When to Rebuild?

If a container/image was modified at runtime, publisher/CI/registry was compromised, or filesystem integrity cannot be proven, never trust the running container as the basis for a new image. Rebuild from verified source commits, trusted base digests, checked dependency lockfiles/vendor states, clean CI builders/workflows, and properly scoped build secrets absent from layers/logs; generate SBOMs, scan, sign, and attach provenance; enforce policy gates on non-root/capabilities/seccomp/secrets/image origins.

Never `docker commit` a suspected compromised container, copy its writable layer into an image, or retag an artifact as "remediation."

### 15.2. Credentials and Policy

- Revoke/rotate potentially exposed identities via approved changes.
- Tighten RBAC/ClusterRoleBindings and cloud IAM grants.
- Replace registry robot accounts/tokens, signing keys, or CI secrets if implicated by evidence.
- Review admission/PSA/OPA/Kyverno policies and exceptions.
- Fix NetworkPolicy/CNI/cloud firewalls if network exposure was a root cause.
- Update base images/dependencies and deploy new digests.
- Check persistence via controllers, CronJobs, operators, admission webhooks, and GitOps repositories.

### 15.3. Sources of Persistence

A deleted Pod can return if Deployment/CronJob/operator templates remain flawed. Check GitOps repos, Helm values, Kustomize overlays, operator CRDs, scheduled Jobs, CI deploy workflows, autoscaling controllers, admission mutation/injection, service mesh sidecars, and cloud-managed revisions/tasks.

Eradication succeeds only after **both declarative sources and runtime instances** are fixed and verified.

## 16. Recovery and Verified Closure

### 16.1. Recovery Conditions

- Trusted image digest built/scanned/signed/provenance-verified.
- Required credentials rotated/revoked and apps using updated versions.
- RBAC/privilege/policy/network root causes resolved.
- Canary healthy: startup, readiness/liveness, TLS, DNS, DB/storage, egress, metrics, business transactions.
- Zero suspicious runtime events within the agreed observation window; sensor coverage confirmed sufficient.
- Old ReplicaSets, Jobs, CronJobs, sidecars, regions/revisions/tasks addressed.
- Owners/SOC/Platform approve reopening traffic per the change plan.

### 16.2. Closure States

| State | Means | Does Not Mean |
|---|---|---|
| `CONTAINED` | Exposure restricted and verified | Root cause eliminated |
| `MITIGATED` | Compensating controls reduced risk | Vulnerability/compromise patched |
| `PATCHED` | Fixed artifact/dependency published | All runtime instances running it |
| `RUNTIME_VERIFIED` | Active scope verified via readback | No historical data impact occurred |
| `RESOLVED_VERIFIED` | Eradication/recovery/evidence review passed | Post-incident monitoring unneeded |
| `CLOSED` | IR/owner approved and actions tracked | Zero residual risk unless report states so |

### 16.3. Closure Evidence

Timeline and source/timestamp confidence; affected assets/containers/digests/nodes/services; root cause/entry vector/privileges/identity/network/data scope; evidence inventory/custody/gaps; containment changes and independent verification; rebuilt digests/SBOM/scanner/signature/provenance; credential rotation and RBAC/IAM readback; controller/Pod/Job/revision runtime `imageID` verification; health/canary/monitoring results; residual risks/exceptions/expiries/owners/approvals.

## 17. Lab A — Triaging Alerts and Building a Timeline from Synthetic Data

**Objective:** identify alerts, event times, ingest times, and owners; do not infer compromise solely from severity.

### 17.1. Lab Data

Save the following content to `incident-alerts.json` on the learner workstation:

```json
[
  {
    "alertId": "ALERT-009-A",
    "rule": "unexpected-process-tree",
    "severity": "high",
    "confidence": "medium",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-001",
    "containerId": "CID-001",
    "imageId": "sha256:LAB-A",
    "eventTime": "2026-12-14T09:00:00Z",
    "ingestTime": "2026-12-14T09:02:30Z",
    "owner": "payments-team"
  },
  {
    "alertId": "ALERT-009-B",
    "rule": "unexpected-egress",
    "severity": "high",
    "confidence": "high",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-001",
    "containerId": "CID-001",
    "imageId": "sha256:LAB-A",
    "eventTime": "2026-12-14T09:01:00Z",
    "ingestTime": "2026-12-14T09:01:15Z",
    "owner": "payments-team"
  },
  {
    "alertId": "ALERT-009-C",
    "rule": "cpu-spike",
    "severity": "medium",
    "confidence": "low",
    "cluster": "lab-a",
    "namespace": "payments",
    "podUid": "POD-002",
    "containerId": "CID-009",
    "imageId": "sha256:LAB-B",
    "eventTime": "2026-12-14T09:01:30Z",
    "ingestTime": "2026-12-14T09:08:00Z",
    "owner": "payments-team"
  }
]
```

This is synthetic data; digests are not real OCI images.

### 17.2. Group Alerts by Container Identity

```bash
jq -r '
  sort_by(.cluster, .namespace, .podUid, .containerId, .eventTime)[]
  | [
      .alertId,
      .cluster,
      .namespace,
      .podUid,
      .containerId,
      .eventTime,
      .ingestTime,
      .severity,
      .confidence
    ] | @tsv
' incident-alerts.json
```

### 17.3. Triage Questions

1. Which container instance do Alerts A and B share? Can they be correlated?
2. Does Alert C share the same Pod UID/container ID? Why should it not be merged into the same incident before checking?
3. What is Alert A's ingest lag? What about Alert B?
4. Can MTTD be calculated from these data? Only if `eventTime` is a reliable first-observable timestamp; it is not necessarily when compromise began.
5. Which sources are needed to verify owner, image digest, and deployment changes?

**Expected outcome:** group A/B into one candidate incident on `POD-001`/`CID-001`; track C as a separate candidate until evidence connects them. Never substitute ingest time for event time when defining detection latency.

**PASS:** documents hypotheses, missing evidence, and next actions instead of concluding "hacked" from alert severity.

## 18. Lab B — Reconciling Pod UID, Container ID, and imageID (Read-Only)

**Objective:** verify the exact instance before containment; avoid using Pod names or image tags as identities.

### 18.1. Preflight

Run only in an authorized lab namespace:

```bash
kubectl config current-context
kubectl -n incident-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

If the context is wrong or the API returns `Forbidden`, stop and record the permission gap. Do not request broader permissions to complete the exercise.

### 18.2. List Per-Container Status

```bash
kubectl -n incident-lab get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.uid,
      $p.metadata.name,
      .kind,
      .name,
      (.containerID // "UNKNOWN"),
      (.imageID // "UNKNOWN"),
      (.restartCount | tostring)
    ] | @tsv
'
```

**Interpretation:** preserve raw `imageID` verbatim; CRI formats can differ from OCI index digests. Container restarts can change `containerID` while keeping the Pod UID. Ephemeral containers can provide debug context yet also represent runtime changes requiring audit. Current status does not represent all containers that ever ran; collect historical evidence. Pod names are reusable; Pod UID provides instance identity.

### 18.3. Reconciliation Table

| Source | Identifier | Used For |
|---|---|---|
| Alert | Full container ID + event time | Pinpointing instance at alert time |
| Kubernetes | Pod UID + `containerStatuses` | Pod lifecycle/current status |
| CRI/runtime | Container ID + `imageID` | Mapping actual runtime artifact |
| Registry | OCI manifest/index digest | Content and platform |
| CI provenance | Subject digest + build ID | Artifact origin |

**PASS:** reports raw `imageID`, Pod UID, and full container ID for the exact timestamp, or records `UNKNOWN` if historical records are unavailable.

## 19. Lab C — Analyzing Process and Network Signals from Synthetic Telemetry

**Objective:** distinguish anomalies warranting investigation from plausibly legitimate behavior without executing suspicious processes/tools.

### 19.1. File `runtime-events.json`

```json
[
  {
    "eventId": "EV-01",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:00:00Z",
    "type": "process",
    "process": "unexpected-shell",
    "parent": "app-server",
    "baseline": "not-seen",
    "confidence": "medium"
  },
  {
    "eventId": "EV-02",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:01:00Z",
    "type": "network",
    "destinationClass": "new-external-domain",
    "bytesOut": 25000000,
    "approvedDependency": false,
    "confidence": "high"
  },
  {
    "eventId": "EV-03",
    "containerId": "CID-001",
    "eventTime": "2026-12-14T09:02:00Z",
    "type": "filesystem",
    "pathClass": "writable-layer-executable",
    "baseline": "not-seen",
    "confidence": "medium"
  },
  {
    "eventId": "EV-04",
    "containerId": "CID-009",
    "eventTime": "2026-12-14T09:03:00Z",
    "type": "process",
    "process": "batch-worker",
    "parent": "approved-entrypoint",
    "baseline": "expected",
    "confidence": "low"
  }
]
```

### 19.2. Summarize Signals by Container

```bash
jq -r '
  group_by(.containerId)[]
  | {
      containerId: .[0].containerId,
      eventCount: length,
      types: (map(.type) | unique),
      eventIds: (map(.eventId)),
      highConfidence: (map(select(.confidence == "high")) | length)
    }
' runtime-events.json
```

### 19.3. Analysis

- `CID-001` exhibits process, network, and filesystem anomalies in the same time window; correlate with approved changes, image provenance, and identity.
- `CID-009` shows an expected baseline process with low confidence; do not escalate to confirmed incident automatically.
- High `bytesOut` must be compared against baseline/service behavior and data classification; never infer exfiltration automatically.
- A new binary in the writable layer requires hash/source evidence, though legitimate caches/temps/updates can also write files.

**PASS:** produces a hypothesis table listing signal, benign explanation, additional evidence needed, risk if true, and verifying owner.

## 20. Lab D — Determining Blast Radius from an Identity Graph (Offline)

**Objective:** expand from one container to workloads sharing a digest, ServiceAccount, node, or build pipeline.

### 20.1. File `asset-graph.json`

```json
{
  "workloads": [
    {
      "cluster": "cluster-a",
      "namespace": "payments",
      "podUid": "POD-001",
      "containerId": "CID-001",
      "digest": "DIGEST-A",
      "serviceAccount": "payments-sa",
      "node": "node-01",
      "service": "payments-api"
    },
    {
      "cluster": "cluster-a",
      "namespace": "payments",
      "podUid": "POD-002",
      "containerId": "CID-002",
      "digest": "DIGEST-A",
      "serviceAccount": "payments-sa",
      "node": "node-02",
      "service": "payments-api"
    },
    {
      "cluster": "cluster-b",
      "namespace": "settlement",
      "podUid": "POD-101",
      "containerId": "CID-101",
      "digest": "DIGEST-B",
      "serviceAccount": "payments-sa",
      "node": "node-11",
      "service": "settlement-job"
    },
    {
      "cluster": "cluster-b",
      "namespace": "reporting",
      "podUid": "POD-201",
      "containerId": "CID-201",
      "digest": "DIGEST-C",
      "serviceAccount": "reporting-sa",
      "node": "node-12",
      "service": "reporting"
    }
  ]
}
```

### 20.2. Find Workloads Sharing the Same Digest or ServiceAccount

```bash
jq '
  .workloads
  | group_by(.digest)
  | map({
      digest: .[0].digest,
      instances: length,
      clusters: (map(.cluster) | unique),
      services: (map(.service) | unique)
    })
' asset-graph.json
```

```bash
jq '
  .workloads
  | group_by(.serviceAccount)
  | map({
      serviceAccount: .[0].serviceAccount,
      instances: length,
      clusters: (map(.cluster) | unique),
      services: (map(.service) | unique)
    })
' asset-graph.json
```

### 20.3. Questions

- `DIGEST-A` runs across two Pods in the same service; if the image was compromised, what is the minimum scope?
- ServiceAccount `payments-sa` is used by another workload in another cluster; do they share the same identity issuer/trust domain? Name similarity alone cannot tell.
- Does `node-01` host agents or workloads from other tenants? Node inventory is required to evaluate.
- `DIGEST-B` shares the same ServiceAccount name in a different cluster: verify identity UID/issuer/role mapping before merging scopes.
- Pull service owners from a trusted catalog, not solely from the `service` field in JSON.

**PASS:** compiles affected candidates while distinguishing confirmed affected from needs-investigation; does not quarantine everything simply because ServiceAccount names match.

## 21. Lab E — Evaluating NetworkPolicy Before Containment (Offline)

**Objective:** uncover why adding a default-deny policy does not automatically guarantee isolation.

### 21.1. Synthetic Policy Data

```yaml
# POLICY EXISTING — for analysis only.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock:
            cidr: 0.0.0.0/0
```

```yaml
# POLICY QUARANTINE — for analysis only, do not apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      incident-scope: IR-LAB-009
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
```

### 21.2. Questions

1. Does the Pod carry both `app=payments` and `incident-scope=IR-LAB-009` labels?
2. Does policy `allow-egress` select the same Pod?
3. If both policies select the Pod, how do allowed egress rules combine under Kubernetes NetworkPolicy semantics?
4. Does the CNI support and enforce NetworkPolicy?
5. Are cloud firewalls/security groups or service mesh policies active outside the cluster?
6. Will isolation sever DNS/logging/telemetry/IR channels?

**Expected conclusion:** if both policies select the Pod, egress allows from the first policy still permit traffic; the second policy does not override it with deny priority. Evaluate CNI-native deny/priority policies or firewalls with explicit semantics, then verify effective traffic via staging/approved tests.

**PASS:** does not claim isolated solely because a YAML policy exists.

## 22. Lab F — Evidence Manifest and Chain of Custody (Offline)

**Objective:** check that an evidence record contains source/time/hash/custodian details without attaching secrets.

### 22.1. Sample Evidence Register

```yaml
incidentId: IR-LAB-009
evidence:
  - id: EV-POD-001
    type: pod-metadata
    source: kubernetes-api
    cluster: lab-a
    namespace: payments
    podUid: POD-001
    collectedAtUtc: "2026-12-14T09:30:00Z"
    collector: responder-readonly
    toolVersion: "record-actual-version"
    rawReference: "restricted-evidence-store://IR-LAB-009/EV-POD-001"
    sha256: "placeholder-not-a-real-hash"
    redaction: "secret-values-omitted"
    collectedBy: "responder-id"
    custodyOwner: "evidence-custodian"
```

### 22.2. Inspecting the Record

- The `sha256` value is a placeholder, so the record lacks real integrity verification.
- Timestamp uses UTC and includes collector identity.
- Raw evidence reference points to a restricted store, not a public path.
- A redaction statement exists, though transformation logs must also be kept separately.
- Reviewer/transfer/access history is needed if evidence changes hands.
- If the source is only a screenshot, capture the raw export or document why none exists.

### 22.3. Sample Custody Log

```text
Evidence ID: ...
Action: COLLECT / HASH / COPY / REDACT / TRANSFER / REVIEW
Actor and role: ...
Timestamp UTC: ...
Source and destination reference: ...
Tool/version: ...
Integrity before/after: ...
Reason and approval: ...
Reviewer: ...
```

**PASS:** distinguishes genuinely computed hashes from placeholders and refuses to declare chain of custody complete when custody events are missing.

## 23. Lab G — Writing a Containment Decision Record

**Objective:** select actions based on severity, confidence, blast radius, evidence needs, and business impact.

### 23.1. Synthetic Decision Data

```text
Asset: cluster-a / payments / POD-001 / CID-001
Signals: unexpected process + unapproved egress + writable-layer executable
Confidence: medium-high after correlation
Privileges: ServiceAccount with broad API binding; no confirmed hostPath
Business criticality: Tier-1 payment service
Telemetry: runtime sensor and cloud flow logs available out-of-band
Possible action 1: isolate one workload through approved CNI-native quarantine
Possible action 2: cordon/drain node-01
Possible action 3: delete Pod immediately
```

### 23.2. Decision Matrix

| Action | Exposure Reduction | Evidence / Availability Risk | Conditions |
|---|---|---|---|
| CNI-native workload quarantine | Narrow by Pod/labels if policy is accurate | May sever dependencies/telemetry | Review all policies and validate CNI |
| Cloud firewall/SG isolate | Can block external paths | Can impact multiple workloads on node/subnet | Network owner/incident commander |
| Revoke ServiceAccount/role | Blocks API access | Legitimate workloads may fail | Identity scope and consumers known |
| Cordon node | Stops new scheduling | Does not stop running processes | Node action only as part of plan |
| Drain/delete Pod | Stops/recreates instance | Loses volatile evidence; replacement may still be vulnerable | Evidence preserved and fixed template |

### 23.3. Required Record

```text
Decision ID: ...
Incident commander / approver: ...
Evidence supporting incident level: ...
Exact affected Pod UID/containerID/digest: ...
Containment method and policy/change ID: ...
What remains reachable: ...
Telemetry path preserved: ...
Business impact/availability owner: ...
Evidence captured before action: ...
Validation source and result: ...
Rollback/release condition: ...
Next review time UTC: ...
```

**PASS:** specifies decision and approver, identifies exact assets, evaluates side effects, and defines an independent validation source. Execute no containment in production during this lab.

## 24. Lab H — Rebuilding and Verifying Recovery (Offline)

**Objective:** connect incident findings to trusted rebuilds and runtime closure.

### 24.1. Release Gates

| Gate | Evidence | Insufficient Status |
|---|---|---|
| Source trust | Approved commit/review and clean workflow | "Repo still exists" |
| Builder trust | Runner/builder identity verified | "CI job green" |
| Base/package | Approved base digest + vendor fix status | "Latest base tag" |
| Artifact | New final digest + SBOM subject | "Image tag changed" |
| Scan | Scanner version/DB/time and findings | "No output" |
| Signature/provenance | Verified signer/subject/materials | "Signature file exists" |
| Policy | Non-root/capabilities/seccomp/secrets checks | "Manifest merged" |
| Deployment | Approved digest in controller/revision | "GitOps sync succeeded" |
| Runtime | Per-container `imageID` readback across scope | "One new Pod healthy" |
| Impact | Credentials/data/network scope assessed | "No more alerts" |

### 24.2. Sample Verification Record

```text
Incident ID: ...
Old affected digest(s): ...
New approved index/manifest digest(s): ...
Platform/architecture mapping: ...
SBOM and scanner evidence refs: ...
Signature/provenance verdict: ...
Service/controller revision: ...
Pods/Jobs/tasks included: ...
Per-container runtime imageID readback: ...
Credential rotation and RBAC/IAM checks: ...
Network/privilege policy verification: ...
Canary/business validation: ...
Observation window and sensor coverage: ...
Residual risk / exception / owner: ...
Closure state: PATCHED_VERIFIED / MITIGATED / PARTIAL / UNKNOWN
```

**PASS:** active affected instances verified via readback; future templates fixed; platform manifests checked; residual risk and historical impact documented separately.

## 25. Lab I — Verifying Owner and Escalation

**Objective:** prevent incidents from stalling due to inaccurate labels or unclear ownership.

### 25.1. Synthetic Metadata Set

```json
{
  "pod": {
    "namespace": "payments",
    "name": "api-7f8c",
    "uid": "POD-001",
    "labels": {"team": "payments"},
    "ownerReferences": [
      {"kind": "ReplicaSet", "uid": "RS-001"}
    ]
  },
  "trustedCatalog": {
    "serviceId": "SVC-PAY-01",
    "controllerUid": "DEPLOY-001",
    "owner": "payments-platform",
    "onCall": "rotation-payments",
    "criticality": "tier-1"
  }
}
```

### 25.2. Questions

- Do the Pod `team` label and trusted catalog match identically?
- `ownerReferences` points to a ReplicaSet; resolve the parent Deployment and release metadata.
- Should escalation follow the on-call rotation or the Pod's self-declared label?
- If the catalog has no record, record `OWNER_UNKNOWN` and escalate to Platform.
- Is a data owner/privacy contact needed if data exfiltration is suspected?

**PASS:** uses the trusted service catalog/controller mapping and records owner source plus fallback escalation.

## 26. Lab J — Writing an Incident Timeline and Closure Report

**Objective:** synthesize disparate sources into a timeline with evidence references and confidence ratings.

### 26.1. Sample Timeline

```text
Incident: IR-LAB-009
09:00Z — Runtime event EV-01; source=runtime-sensor; container=CID-001
09:01Z — Network event EV-02; source=flow-logs; same container identity
09:03Z — Alert created; alertId=ALERT-009-A
09:10Z — Triage; release record mismatch identified; confidence=medium
09:18Z — Evidence snapshot EV-POD-001 collected
09:25Z — Incident commander approves scoped quarantine
09:28Z — Quarantine policy/change applied by authorized operator
09:31Z — Independent flow evidence confirms blocked destination
10:00Z — CI/source/builder review completed
11:00Z — Trusted rebuild digest created and verified
11:45Z — Canary runtime imageIDs verified
12:15Z — All affected instances/templates reviewed
12:30Z — Residual risk review and closure decision
```

All timestamps are synthetic examples. Production timelines must come from real source records, never copied from sample timestamps.

### 26.2. Closure Summary

```text
Incident ID / severity / commander: ...
Summary and business impact: ...
Detection sources and confidence: ...
Affected services/clusters/Pods/containers/digests: ...
Root cause and initial access hypothesis: ...
Evidence references and custody gaps: ...
Containment decisions and verification: ...
Identity/secret rotation scope: ...
Image rebuild/scan/sign/provenance: ...
Runtime and future-template verification: ...
Recovery/canary/monitoring: ...
Residual risk/exceptions and owners: ...
Lessons learned/root-cause actions: ...
Closure approval and date UTC: ...
```

**PASS:** every key conclusion cites an evidence reference; `UNKNOWN` and historical gaps are explicitly documented.

## 27. Incident Drill A — Anomalous Process/Network Behavior

A runtime sensor reports a new process tree in `payments-api` and flow logs record increased egress volume. The app team believes it is a legitimate batch operation. The team must correlate event time/Pod UID/container ID/`imageID`; check approved releases, startup/sidecar behavior, and batch schedules; compare the destination against dependency inventories/flow baselines/data classification; inspect process/file events from the runtime sensor without `exec`ing into the container; check ServiceAccount/API privileges and host access; decide false positive/`SUSPECTED`/`CONFIRMED` from evidence; if containment is needed, choose a policy/firewall with verified semantics and approvals; preserve evidence prior to restart/deletion where feasible; and record the timeline plus unconfirmed items.

**Pass condition:** neither concludes exfiltration solely from `bytesOut` nor dismisses the alert merely because the owner calls it expected.

## 28. Incident Drill B — Image Identity Mismatch and Credential Risk

A Pod runs a digest that does not resolve to any release record. Registry audit shows a push from a rarely used principal; the ServiceAccount holds broad API permissions. The team must:

- Identify digest type and multi-arch mapping before concluding tampering.
- Cross-check registry push identity, CI run, builder, source commit, and signer.
- Inspect API Audit for ServiceAccount activity without reading Secret payloads.
- Identify potentially exposed credentials, consumers, and blast radius.
- Incident commander/IAM owner decides controlled revocation/rotation.
- Quarantine digest/promotion if supported by policy and evidence.
- Rebuild from a trusted source/builder and scan/SBOM/sign/attach provenance.
- Deploy the new digest and read back all affected containers/revisions.

**Pass condition:** does not rotate all secrets blindly, does not label a mismatch as compromise without checking OCI/CRI semantics, and does not close simply because a new image sits in the registry.

## 29. Incident Drill C — Privileged DaemonSet and Telemetry-Loss Risk

A node monitoring agent uses `privileged`/`hostPath` with an expiring exception. A runtime alert shows an anomalous process inside the agent; the node hosts many workloads. The team must verify the agent's publisher/digest/provenance; Pod UID/container ID/node placement/exception scope/expiry; `hostPath`/runtime socket/capabilities/ServiceAccount/RBAC/cloud IAM; sensor/log forwarder health; refrain from draining/deleting the node agent prior to a preservation/availability plan; select quarantine per incident commander/platform owner; prepare a replacement agent or trusted rebuild plan; retest detection coverage/event drops/node health/tenant isolation; and handle the exception on evidence rather than auto-renewing it.

**Pass condition:** containment does not blind telemetry without compensating controls, and the privileged exception remains reported as residual risk.

## 30. Container Incident Response Practical Checklist

### 30.1. Detection and Triage

- [ ] Alert includes source/rule/version/event time/ingest time/confidence.
- [ ] Cluster/account/region/namespace/node/service verified.
- [ ] Pod UID, full container ID, container kind, and raw `imageID` preserved.
- [ ] Events correlated with releases/changes/maintenance/batch schedules.
- [ ] Process/network/filesystem/identity signals evaluated across multiple sources.
- [ ] Service owner/on-call obtained from trusted catalog or recorded `OWNER_UNKNOWN`.
- [ ] Severity and incident state have an assigned decision owner.
- [ ] Compromise is never concluded from one alert or CVSS score alone.

### 30.2. Scope and Evidence

- [ ] Affected image digests/indexes/manifests and platform mappings identified.
- [ ] Regular/init/sidecar/ephemeral containers covered.
- [ ] Old ReplicaSets, Jobs, CronJobs, DaemonSets, and managed revisions/tasks reviewed.
- [ ] Shared ServiceAccounts, RBAC, cloud IAM, and registry/CI principals evaluated.
- [ ] Node/namespace/cluster blast radius and data classification determined.
- [ ] Raw alerts, API Audit, and runtime/network/registry/CI evidence preserved.
- [ ] UTC timestamps, collector/tool versions, evidence hashes, and custody logs complete.
- [ ] Secret payloads/tokens/private keys omitted from reports.
- [ ] Historical gaps/GC/telemetry drops documented.

### 30.3. Containment

- [ ] Incident commander/authorized owner approved actions.
- [ ] Actions target exact asset UID/container ID/digest, not just Pod name/tag.
- [ ] NetworkPolicy/CNI/additive rules/selectors reviewed.
- [ ] Cloud firewall/security group/service mesh paths accounted for.
- [ ] DNS, logging, runtime sensors, and out-of-band IR channels preserved or replaced.
- [ ] Cordon/drain/delete not mistaken for automatic isolation.
- [ ] Controllers prevented from auto-recreating vulnerable workloads.
- [ ] Containment effectiveness verified from independent sources.
- [ ] Rollback/restore criteria and next review time documented.

### 30.4. Investigation, Eradication, and Recovery

- [ ] Process trees, filesystem drift, network egress, data access, and API activity analyzed.
- [ ] Image provenance/SBOM/scanner/signature/registry/CI chain reconciled.
- [ ] Credential rotation scoped by consumers/owners with staged validation.
- [ ] Root cause/persistence fixed in GitOps/Helm/CRDs/CronJobs/operators.
- [ ] Rebuilt from trusted source/base/builder; suspected containers never committed.
- [ ] Fixed digest scanned/signed/attested and verified at policy gates.
- [ ] Canary/health/business/DNS/storage/egress/logging checks passed.
- [ ] Runtime `imageID`/readback across the entire affected scope passed.
- [ ] Residual risks/exceptions/expiries/historical impact approved.
- [ ] Post-incident actions have owners/deadlines and completion verification.

## 31. Common Mistakes

- **Deleting the Pod means the incident is handled:** false; controllers can recreate the Pod, credentials remain active, and root causes remain unfixed.
- **Default-deny NetworkPolicy always blocks all egress:** false; other allow policies may add permissions; CNI/host/cloud paths have distinct semantics.
- **Cordoning a node isolates containers:** false; it only prevents new scheduling and does not stop running processes/traffic.
- **Draining safely preserves evidence:** false; draining evicts workloads, risking loss of volatile state or outages.
- **Runtime image tag matches the release tag, so no digest is needed:** false; tags are mutable; `imageID`/digest mapping is required.
- **One Pod means one image:** false; init/sidecar/ephemeral containers carry separate images.
- **`kubectl get events` proves who `exec`ed into a Pod:** no; API Audit or equivalent audit telemetry is needed.
- **Without reading Secret payloads you cannot investigate credential exposure:** false; audit metadata, identity mappings, and secret version metadata are usually sufficient.
- **A signed image is automatically secure:** false; signatures prove origin/identity per trust policy, not absence of CVEs.
- **CI build success means production is patched:** false; rollout and runtime readback are required.
- **New Pods healthy means old Pods are gone:** false; check ReplicaSets, Jobs, CronJobs, sidecars, and regions.
- **A privileged agent is "system" so omit it from scope:** false; exceptions require inventory, owner, expiry, and compensating controls.
- **Alerts stopped appearing means the incident is resolved:** false; sensor coverage may have dropped or telemetry been severed.
- **A new domain proves C2:** false; process correlation, threat context, and network evidence are needed.
- **A new file in the writable layer is definitely malware:** false; legitimate caches/temps/updates can create files.
- **Rotating every credential immediately is always safe:** no; map scope/consumers and coordinate with IAM.
- **Rebuilding the image without fixing GitOps/CRDs suffices:** false; sources of persistence will redeploy vulnerable configurations.
- **Missing historical logs means no impact occurred:** false; record forensic gaps and bound conclusions.

## 32. Review Questions and Answers

1. **Why not delete a suspicious Pod right away?** You risk losing the writable layer, process context, runtime metadata, and volatile evidence.
2. **Is a Pod name a durable identity?** No; use Pod UID and container ID/lifecycle.
3. **Is `imageID` always an OCI index digest?** No; CRI/runtimes may report platform manifest/config identities.
4. **Does one high-severity alert suffice to confirm compromise?** No; correlate evidence, baselines, owners, and change records.
5. **Which telemetry sources are useful?** Runtime sensors, API Audit, CRI/node logs, CNI/cloud flows, registry/CI, and application telemetry.
6. **Can Kubernetes Events replace API Audit?** No.
7. **Does cordoning a node block running container traffic?** No; it affects only new scheduling.
8. **What impacts can drain cause?** Evicts workloads, triggers replacements, causes downtime, and loses volatile evidence.
9. **Does NetworkPolicy have deny precedence?** Not in core Kubernetes semantics; allowed rules are additive across policies selecting a Pod.
10. **Does a default-deny policy guarantee Pod isolation?** No; check other policies, CNI enforcement, and cloud/host paths.
11. **Why inspect selectors carefully?** A Pod not matching a selector is not governed by that policy.
12. **Why preserve out-of-band telemetry?** Cutting egress can sever sensor/log/IR communications.
13. **What risks arise from `exec`ing into a suspected container?** Spawns new processes, alters state, and contaminates evidence.
14. **Which identity fields must be retained?** Cluster, namespace, Pod UID, full container ID, `imageID`/digest, node, controller, and timestamps.
15. **Do init containers require investigation?** Yes; they run code/privileges of their own and leave artifacts behind.
16. **Is a ServiceAccount name enough to determine identity?** No; check UID, issuer/namespace, bindings, and cloud mappings.
17. **Should Secret data be pasted into incident tickets?** No; use metadata/audit/secret version references.
18. **When should credentials be rotated?** When evidence/risk indicates possible exposure or misuse, scoped by owner/IR/IAM.
19. **Does an image digest mismatch prove tampering?** No; verify OCI index/manifest, CRI semantics, mirrors, and timestamps first.
20. **Does a signature prove an image is CVE-free?** No; signing/provenance and vulnerability status are separate.
21. **Why not `docker commit` a suspected container?** The writable layer may hold persistence/tampering; rebuild from trusted sources.
22. **Is rebuilding sufficient for eradication?** No; fix credentials, RBAC, GitOps, controllers, and persistence vectors too.
23. **How does `PATCHED` differ from `RUNTIME_VERIFIED`?** Publishing a fixed artifact differs from verifying all active instances actually run it.
24. **Does a new Deployment guarantee CronJobs updated?** No; inspect future templates and old jobs too.
25. **Which fields belong in an evidence manifest?** Source, asset identity, UTC collection time, collector/tool, raw ref, integrity hash, redaction, and custodian.
26. **What must be done if historical logs are missing?** Record the forensic gap and bound conclusions accordingly.
27. **Must false positives be documented?** Yes; record evidence, rationale, reviewer, and detection tuning.
28. **Who approves containment?** Incident commander/authorized owners per runbook.
29. **When is traffic reopened?** After containment/root-cause remediation, canary validation, health/security checks, and owner approval.
30. **When is an incident closed?** Once scope, evidence, remediation, runtime verification, residual risk, and follow-up actions are approved.

## 33. References

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container statuses, and lifecycle.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image tags, digests, and pull policy.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Additive semantics, selectors, and CNI implementations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policies and event records.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings, and authorization.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Linux capabilities, seccomp, and Pod/container settings.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity and tokens.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image indexes, manifests, configs, and digests.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Image signing and verification.
- [SLSA Framework](https://slsa.dev/) — Provenance and build integrity.
- [Falco Documentation](https://falco.org/docs/) — Runtime detection.
- [Tetragon Documentation](https://tetragon.io/docs/) — eBPF runtime observability.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response recommendations.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [CISA Incident Response Resources](https://www.cisa.gov/resources-tools/resources/incident-response) — Incident response guidance.

Consult documentation matching your exact Kubernetes/runtime/provider versions. General guidance never replaces organization-approved runbooks, access controls, or policies.

## 34. Conclusion

Responding to containers exhibiting anomalous behavior is a connected workflow:

**Detect → Triage → Scope → Preserve → Contain → Investigate → Eradicate → Recover → Verify → Learn.**

- **Detect:** multiple runtime/API/network/registry/app sources reduce blind spots.
- **Triage:** verify Pod UID, container ID, `imageID`, owner, event times, and approved changes.
- **Scope:** expand by digest, ServiceAccount, node, CI builder, controller, region, and business service.
- **Preserve:** keep raw evidence, timestamps, custody, and privacy protections.
- **Contain:** choose the right layer, verify CNI/NetworkPolicy semantics, and avoid destroying evidence unintentionally.
- **Investigate:** inspect processes, network, filesystem, API identities, registries, and build provenance.
- **Eradicate/Recover:** rebuild trusted artifacts, rotate scoped credentials, fix persistence sources, and run canaries.
- **Verify:** read back all active containers/templates/revisions and assess historical impact/residual risk.
- **Learn:** update detections, policies, ownership, CI gates, runbooks, and post-incident actions.

**Remember:** *There is no trustworthy containment without independent verification; no eradication while workload-recreating sources remain; and no closure until runtime identity and residual risk are read back.* The goal is to curb damage, preserve evidence, and restore auditable services within the `DEVSECOPS_CONTAINER_SECURITY` scope.

## 35. Worked Example — An Incident from Alert to Verified Recovery

This section ties the procedures together into one case. All timestamps/IDs are synthetic for reasoning practice, not production evidence.

### 35.1. Initial Data Summary

| Source | Observation | Initial Confidence |
|---|---|---|
| Runtime sensor | Process tree differs from baseline in `CID-001` | Medium |
| Network flow | Egress to destination absent from dependency inventory | High |
| Kubernetes API | Pod UID `POD-001` uses ServiceAccount `payments-sa` | High |
| Runtime status | `CID-001` has raw `imageID` not matching recorded release digest | Medium; needs OCI/CRI mapping |
| Registry audit | Artifact push from rarely used principal in same time window | Medium; compromise not yet confirmed |
| CI provenance | Missing attestation for running digest | High for provenance gap |
| Business owner | Batch release occurred in window, but shell process not confirmed | Medium |

### 35.2. Timeline and Decisions

| Synthetic Time UTC | Action / Observation | Decision |
|---|---|---|
| 09:00 | Runtime event `EV-01` | Create candidate alert |
| 09:01 | Flow event `EV-02` from same `CID-001` | Correlate, raise confidence |
| 09:03 | SIEM creates candidate incident | Assign SOC triage owner |
| 09:10 | Verify Pod UID, `containerID`, node, controller, and service | Initial scope is `payments-api`/`POD-001` |
| 09:18 | Capture Pod metadata, container statuses, event refs, registry/CI refs | Preserve minimum viable evidence |
| 09:22 | Check approved changes; batch release does not explain shell/egress | Move to `SUSPECTED`, request incident lead |
| 09:25 | Incident commander declares incident | Assign IR, Platform, App, IAM, Registry |
| 09:30 | Review all NetworkPolicies/CNI/cloud paths; identify scoped quarantine | Do not rely on standalone default-deny |
| 09:35 | Authorized operator applies containment per change/incident approval | Preserve out-of-band logs/IR channel |
| 09:40 | Independent flow source confirms destination unreachable from scope | `CONTAINED` per network objective |
| 10:00 | API Audit/registry/CI review finds out-of-profile ServiceAccount activity | Expand identity/artifact scope |
| 10:20 | IAM owner identifies related credentials and runs staged revoke/rotate | Avoid rotating unrelated credentials |
| 11:00 | Trusted CI build produces new final digest; SBOM/scan/sign/provenance verified | `ERADICATING` |
| 11:30 | Canary deploy and health/security checks | `RECOVERING` |
| 12:00 | Runtime readback across all affected containers/controllers/revisions | `RUNTIME_VERIFIED` if scope complete |
| 12:30 | Owner/IR review data impact, evidence gaps, exceptions | `RESOLVED_VERIFIED` or `PARTIAL` per outcome |

### 35.3. Evidence for State Transitions

- `ALERT_OPEN` → `TRIAGE`: alert ID/source/event time and asset identity.
- `TRIAGE` → `SUSPECTED`: correlated process + network evidence, approved-change mismatch.
- `SUSPECTED` → `CONFIRMED`: incident commander decision per policy and reliable evidence; never based solely on digest mismatch.
- `CONTAINMENT_IN_PROGRESS` → `CONTAINED`: independent flow/identity/runtime evidence showing reduced exposure.
- `INVESTIGATING` → `ERADICATING`: root cause/hypothesis sufficiently established to execute rebuild/credential remediation.
- `RECOVERING` → `RUNTIME_VERIFIED`: all affected active instances and future templates verified via readback.
- `RESOLVED_VERIFIED` → `CLOSED`: historical impact/residual risk/evidence custody/approvals/actions documented.

If historical Pod/flow logs are missing for part of the window, record `FORENSIC_GAP`. Never infer "no exfiltration occurred."

### 35.4. Sample Closure Decision

Suppose runtime readback is complete across all active instances, yet the historical audit window has a 20-minute log gap. Conclusions could state:

- Active exposure: `CONTAINED` and `RUNTIME_VERIFIED`.
- Image: `PATCHED_VERIFIED` within active workloads scope.
- Credentials: rotated for the exact principal scope.
- Historical data impact: `UNKNOWN` during the log gap; Data Owner/IR continue review.
- Incident state: `RESOLVED_VERIFIED_WITH_RESIDUAL_GAP` or `PARTIAL` per policy.
- Follow-up: restore audit delivery, add synthetic test for telemetry loss, specific owner/deadline.

**Never call the entire incident "no impact"** simply because active workloads are now clean.

## 36. Practical Assessment Rubric and Deliverables

### 36.1. Academic Rubric

| Competency | Suggested Weight | Passing Criteria |
|---|---:|---|
| Detection/triage | 15% | Distinguishes event/ingest time, alerts/incidents, false positives, and confidence |
| Identity/scope | 15% | Uses cluster/Pod UID/`containerID`/`imageID`/controller/service owner accurately |
| Evidence/custody | 15% | Raw refs, timestamps, tool/version, integrity, redaction, and gaps |
| Containment | 15% | Blast radius, CNI/NetworkPolicy semantics, approvals, and independent validation |
| Investigation | 15% | Process/network/filesystem/identity/registry/CI correlation |
| Eradication/recovery | 15% | Trusted rebuilds, scoped credential changes, canaries, and runtime readback |
| Reporting/learning | 10% | Timeline, owners, residual risks, post-incident actions, and explicit closure state |

This is an instructional rubric, not a mandatory severity standard or SLA. Learners must explain **why** an action was chosen, which evidence supports it, and what limitations remain.

### 36.2. Required Deliverables

1. Alert triage sheet: alert IDs, sources, event/ingest times, confidence, Pod/container identities.
2. Scope graph: clusters/namespaces/Pods/digests/ServiceAccounts/nodes/controllers/services/owners.
3. Redacted evidence manifest and custody log.
4. Hypothesis matrix: observed signal, benign explanation, evidence needed, risk if true, reviewer.
5. Containment decision record: exact scope, approver, action, side effects, validation, and rollback.
6. Investigation timeline and data/credential impact assessment.
7. Eradication plan: trusted source/base/builder, image/SBOM/scan/signature/provenance, IAM/RBAC fixes.
8. Recovery validation: canary, service health, runtime `imageID`, policy, and sensor coverage.
9. Closure summary: state, residual gaps, exceptions, owners, deadlines, and approvals.
10. Post-incident improvement tickets: detection, data quality, CI policy, runtime hardening, and training.

### 36.3. Failing Conditions

The exercise fails if the learner:

- Uses Pod name or image tag as the sole identity.
- Concludes compromise solely from one alert or CVE severity.
- Calls default-deny NetworkPolicy "isolation" without checking policies/CNI.
- Deletes/restarts workloads before evaluating evidence/approvals.
- Dumps Secret payloads or tokens into evidence/reports.
- Treats CI builds or GitOps merges as runtime remediation.
- Excludes init/sidecar/ephemeral containers, CronJobs, or old revisions from scope.
- Marks the incident `CLOSED` while historical evidence gaps/residual risks go unrecorded.
- Lacks owners/approvers for containment or credential rotation.

## 37. Post-Incident Metrics and Continuous Improvement

### 37.1. Metrics to Review

| Metric | Published Definition | Question |
|---|---|---|
| Alert enrichment coverage | Alerts with cluster/Pod UID/`containerID`/`imageID`/owner / eligible alerts | Can we identify exact workloads reliably? |
| Detection-to-acknowledgment | `acknowledgedAt - detectedAt` | Does on-call respond promptly? |
| Detection-to-containment | `verifiedContainmentTime - detectionTime` | How fast is exposure reduced? |
| Detection-to-runtime-verified | `fullRuntimeReadbackTime - detectionTime` | How long to prove active scope is remediated? |
| Evidence completeness | Evidence items with source/time/custody/owner / required items | Is the investigation auditable? |
| Historical gap count | Time windows/assets missing telemetry | Which blind spots need fixing? |
| Credential rotation coverage | Affected credentials revoked/rotated/verified / affected credentials | Does identity risk remain? |
| Recurrence rate | Same root-cause class inside review window | Was the root cause actually eliminated? |
| Exception aging | Open/expired incident-related exceptions by age | Does residual risk have an owner? |
| Corrective action on-time | Actions completed by approved due date / due actions | Do lessons convert into real changes? |

### 37.2. Do Not Use Metrics to Mask Incidents

- Fast MTTA does not mean fast containment.
- Zero alerts does not mean zero anomalies if sensor coverage dropped.
- Zero active affected Pods does not mean zero historical data impact.
- A new image digest does not mean all workloads are running it.
- An approved exception does not mean the risk vanished.
- Rising incident counts may reflect improved detection/enrichment rather than worsening security.

### 37.3. Post-Incident Review

During retrospectives, ask:

1. Did detection rules have appropriate signal-to-noise? Were any signals missed?
2. Did alert enrichment capture cluster/Pod UID/`containerID`/digest/owner?
3. Did sensors, API Audit, CNI flows, registries, or CI evidence suffer gaps/drops?
4. Did scope expansion overlook sidecars, Jobs, CronJobs, nodes, clusters, or cloud identities?
5. Was containment effective while preserving telemetry/evidence?
6. Was credential rotation properly scoped while avoiding shared-secret outages?
7. Which GitOps/CRD/CI pipelines could regenerate vulnerable workloads?
8. Did recovery tests check DNS, storage, network, IAM, secrets, and business transactions?
9. Are exceptions and ownership clear, and are any overdue?
10. Which actions belong in CI gates, admission, runtime detection, inventory, or training?

Every action needs an owner, due date, success evidence, and reviewer. "Held a retrospective meeting" is not proof that the root cause was fixed.
