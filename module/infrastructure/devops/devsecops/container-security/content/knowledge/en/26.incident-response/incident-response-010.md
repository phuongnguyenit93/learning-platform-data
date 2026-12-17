# Root Cause Analysis, Service Recovery, and Updating Defenses

> **Chapter:** Incident Response  
> **Lesson:** Root Cause Analysis, Service Recovery, and Updating Defenses  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — end-to-end container security thinking across build, distribution, and operations: image design, CVE scanning, SBOM/provenance, registries, secrets, Linux privileges, Kubernetes policies, runtime monitoring, and incident response.

## 1. Context: “Pod Is Running Again” Does Not Mean the Incident Is Over

An API service running on Kubernetes triggers an alert: a container spawns an out-of-baseline shell, reads a credential-bearing volume, and calls an unapproved egress address. The on-call team deletes the Pod, the ReplicaSet creates a new Pod, and the dashboard shows `Running` and HTTP 200. However:

- The new Deployment still uses the **old image digest** containing the vulnerability that led to command execution.
- A potentially copied token remains valid on external services.
- ServiceAccount RBAC is still overly broad and network egress remains open.
- The team does not know whether the behavior was an application bug, a CI-modified image, a legitimate debug session, or a credential leak.
- Monitoring rules still do not distinguish a legitimate startup shell from a shell spawned by a web process; no one tested the case that triggered the original alert.
- The new Pod has a **different UID/container ID** and old local evidence may have been lost, while the report states “recovered.”

Thus, **restoring availability** differs from **restoring trust and security controls**. An incident can only be considered fully handled when the root cause has been assessed against evidence, the intrusion or abuse path has been blocked, credentials have been revoked if needed, data has been verified, the service has been restored from a clean source, and anti-recurrence tests exist.

### Learning Objectives

After this lesson, learners can:

1. Distinguish detection, triage, containment, root cause analysis (RCA), eradication, recovery, and continuous improvement.
2. Build a timeline from Kubernetes audit, runtime process/file/network events, image digests, registry/CI provenance, node/CRI, and application logs.
3. Distinguish **trigger**, **proximate cause**, **underlying technical cause**, **systemic contributing factors**, and **impact**.
4. Structure competing hypotheses, supporting/contradicting evidence, confidence levels, and observation gaps.
5. Choose recovery strategies for Docker/containers, Kubernetes Deployments, StatefulSets/PVCs, secrets, nodes, and clusters based on compromise scope.
6. Avoid using `kubectl rollout undo` or “recreate Pod” as default remediation if the revision/image remains exploitable.
7. Verify readiness/availability **alongside** image integrity, least privilege, RBAC, NetworkPolicy, Secret rotation, and runtime detection.
8. Write corrective/preventive actions (CAPA) with owners, due dates, test criteria, and closure evidence.
9. Practice two labs **with no malware and no Internet egress**, simulating a misconfiguration and confirming safe recovery on test Docker/Kubernetes environments.
10. Draft runbooks for redeployment, canary/rollback, data consistency handling, communication, and post-incident review.

**Scope and safety:** practice only on an authorized Docker host or Kubernetes lab namespace, using dummy text markers and verified public images. Do not create privileged Pods, do not collect production Secrets, and do not disable monitoring/PSS to make a lab pass. If a real incident is discovered, follow the incident commander and runbook; do not delete Pods/disks/nodes before preserving evidence and assessing containment.

## 2. Incident Management Lifecycle: Do Not Stop at Recovery

Following NIST SP 800-61 Rev. 3 (2025) integrated with NIST CSF 2.0, **Detect → Respond → Recover** activities are tightly coupled with preparation, governance, risk identification, protection, and **continuous improvement**. This is an iterative loop, not a one-way straight line.

```mermaid
flowchart TD
  A["Detect: alert / symptoms"] --> B["Triage: verify event and scope"]
  B --> C{"Is harm ongoing?"}
  C -->|"Yes"| D["Immediate containment per IR authority"]
  C -->|"Not observed / within allowed window"| E["Preserve volatile evidence"]
  D --> E
  E --> F["RCA: timeline, hypotheses, evidence"]
  F --> G["Eradication: remove foothold/credential misuse"]
  G --> H["Recovery: clean image/node/data/traffic"]
  H --> I{"Security + service validation passed?"}
  I -->|"No"| F
  I -->|"Yes"| J["Post-incident review / CAPA / rule updates"]
  J --> K["Prevent, Detect, Respond improvements"]
  K --> A
```

**Ordering note:** for active exfiltration, containment may precede full acquisition; document the decision and expected lost evidence. At RCA time, an unproven hypothesis must remain **inconclusive** rather than filling in a cause just to complete the postmortem.

## 3. Commonly Confused Terms

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Alert / detection | What did the sensor observe? | New `sh` process inside the app container |
| Symptom / condition | What do customers or the system experience? | API 5xx, rising error rate |
| Trigger | Event immediately preceding state change | New release, unusual request, token used |
| Proximate cause | Direct mechanism producing the symptom | App executed a command from unvalidated input |
| Underlying root cause | Why was that mechanism allowed to exist? | Flawed validation/parameterization; unpatched vulnerable library |
| Contributing factor | What increased likelihood/impact? | Broad ServiceAccount; allow-all egress; image includes a shell |
| Systemic cause | Process/control design failure | CI lacked a dependency gate; admission exception had no expiry |
| Impact | Observed and potential scope of harm | A token may have been read; exfil unverified |
| Containment | Stop ongoing abuse | Restrict network, revoke token, isolate node |
| Eradication | Remove the compromised mechanism/foothold | Fix code, rebuild image, replace trusted node |
| Recovery | Restore safe service and trustworthy data | Canary new image digest, verify authz/data |
| Preventive action | Reduce likelihood of recurrence | Admission signature checks, deny-egress tests |

A “root cause” is not necessarily singular. A multi-layered incident can have a **chain of jointly necessary conditions**; attributing everything to “human error” or “lack of process” fails to identify the specific control that needs fixing.

## 4. Running Scenario Throughout the Lesson: Anomalous Shell on an API

*This is a hypothetical scenario; all IOCs/IDs are purely educational, not data from real systems.*

An ordering API leaves these traces:

- 13:02 UTC: rollout of image `registry.example.invalid/orders@sha256:REPLACE_WITH_VERIFIED_DIGEST`.
- 13:05 UTC: application logs numerous input parsing errors.
- 13:07 UTC: sensor alerts on a shell process whose parent is the app server.
- 13:07:15 UTC: process opens a connection to an endpoint outside the allowlist.
- 13:08 UTC: egress flows show outbound transfer; **payload unknown** due to TLS.
- 13:09 UTC: API audit shows no `pods/exec` for that Pod in the searched window.
- 13:12 UTC: on-call team applies network containment and begins collecting evidence.
- 13:16 UTC: application is found running a package version with input-handling advisories; not yet proven to be the exploit path.
- 13:18 UTC: ServiceAccount token is mounted, though RBAC only allows `get configmaps`; cloud/database credentials must be checked separately.

**Two key points:** Absence of `pods/exec` audit **does not prove** RCE; audit could be missing or the shell could originate from the app/sidecar. A CVE match **does not prove** the attacker used that CVE; process ancestry, request context, stack traces, and data-path confirmation evidence are required.

### 4.1. Evidence-Driven Conclusion Style

> **Hypothesis H1:** unsafe input handling in the application led to a child shell process.  
> **Supporting evidence:** process parent is the app; error requests immediately preceded the event; vulnerable dependency present.  
> **Contradicting/insufficient evidence:** no stack trace or safe request reproduction yet; cannot rule out a legitimate app-invoked command.  
> **Confidence:** preliminary; requires verification via code review, staging reproduction, and image digest correlation.

Never write “H1 confirmed” simply because several IOCs coincide in time; RCA must separate **observed facts**, **inference**, and **unknown**.

## 5. Starting RCA with Scope, Timeline, and Immutable Identities

Collect before artifacts are deleted/rotated, within granted permissions:

| Evidence class | Identifying Keys | Why It Matters |
| --- | --- | --- |
| Cluster/namespace | Cluster context/ID, namespace | Avoids mixing up clusters |
| Pod | Namespace/name **and Pod UID** | Replacement Pods have different UIDs |
| Container | Container name, full container ID, imageID/digest | Container restarts create new IDs |
| Node/CRI | Node, kernel, runtime/handler/version | Defines blast radius and telemetry coverage |
| Workload | Deployment, ReplicaSet, Job, and owner UID | Tracks controller/revision/change |
| Source/build | Commit, pipeline run, builder identity, SBOM, provenance | Cross-checks image source |
| Registry | Digest, signature, tag history/promotion | Tags can move; digests identify bytes |
| Identity | ServiceAccount, external IAM/DB role | Assesses credential reach |
| Storage | PVC/PV/CSI handle, emptyDir, secret mounts | Checks data impact and forensic needs |
| Network | Pod IP, Service, egress proxy/CNI flows | Correlates destinations |
| Audit | Kubernetes audit ID/principal/time, EDR alert ID | Links API actions and processes |
| Time | UTC source time + collector lag/clock offset | Avoids false causality from clock skew |

**Store raw evidence in a dedicated restricted repository** and hash per chain-of-custody procedures. Pod JSON, `docker inspect`, env, argv, and logs may contain tokens/PII; never paste raw output into tickets/chats.

## 6. Timeline: Events Across Different Clocks

A solid timeline does not merely sort timestamps; it includes **source, trustworthiness, and ingestion lag**:

| UTC Event Time | Source | Observation | Certainty Level |
| --- | --- | --- | --- |
| 13:02:03 | Kubernetes Deployment audit | Pod template/image reference changed | API observation, awaiting imageID correlation |
| 13:05:11 | Application log | 500 response from parse error | Application observation, logs may be incomplete |
| 13:07:02 | Falco/EDR | Child `sh` spawned by app process | Kernel/agent observation if healthy |
| 13:07:16 | CNI/proxy | Outbound TCP to remote IP | Connection known, TLS payload unknown |
| 13:09:00 | Kubernetes audit search | No exec event seen in query window | Does not confirm event did not happen |
| 13:12:20 | Change/audit log | Network containment applied | Control-plane observation, CNI enforcement not yet verified |
| 13:14:00 | Forensic manifest | Pod UID/container/image digest saved | Post-containment info, timestamp must be noted |

### 6.1. Distinguishing Four Types of Time

- **Event time:** when the actual action occurred per the source clock.
- **Collection time:** when the agent/API collected the event.
- **Ingestion time:** when the SIEM received the event.
- **Analysis time:** when the analyst reviewed/concluded.

Never alter raw timestamps to “make the timeline line up”; keep originals and add normalized UTC/clock offsets in the analysis layer. If sensors dropped events, cloud audit exports lagged, or logs rotated, the timeline has gaps that must be documented.

## 7. Building Competing Hypotheses Instead of Investigating Toward One Preset Answer

For a shell + egress alert, test at least these branches:

| Hypothesis | Evidence That Would Support | Evidence That Helps Refute |
| --- | --- | --- |
| H1: app bug leading to RCE | Child process from app, matching request/call path, staging repro | Shell matches approved app task and no vulnerable path exists |
| H2: operator used legitimate `kubectl exec` | API audit shows matching identity/ticket, Pod UID/command/window | No approval; process parent doesn't match |
| H3: CI/CD/image supply chain altered | Image digest mismatches approved artifact, anomalous provenance | Verified signature/provenance, valid reproducible build |
| H4: cron/maintenance inside container | Documented command/parent/schedule | Process runs off-schedule from app server |
| H5: Secret/token abused to call API | IAM/API audit, matching token scope/destination | Role lacks permission and no corresponding calls exist |
| H6: node/runtime compromise | Anomalous host/CRI/EDR events, co-located Pods affected | Only app event, healthy node telemetry; still insufficient to rule out |
| H7: telemetry false positive | Reproducible benign test pattern, parser/field mismatch | Independent process/network evidence confirms |

Each hypothesis needs an **owner, safe test, status** (supported/refuted/inconclusive), and what would change the conclusion. A practitioner must not “prove” a hypothesis by running payloads against a production Pod; reproduction belongs in an isolated environment.

## 8. Analyzing Causal Chains with Causal Graphs and Bounded “5 Whys”

```mermaid
flowchart TD
  A["User input handled unsafely"] --> B["App spawns unexpected process"]
  C["Buggy library or code review gap"] --> A
  D["CI lacked security regression test"] --> C
  B --> E["Shell + outbound network"]
  F["Allow-all egress"] --> E
  G["Broad mounted credential scope"] --> H["Credential exposure risk"]
  E --> H
  I["Slow sensor detection"] --> J["Extended exposure window"]
  E --> I
```

Example of asking “Why?”:

1. Why was there an unexpected outbound connection? An out-of-baseline process started.
2. Why was that process spawned? The app has an abused execution path — **hypothesis**.
3. Why did that path exist in the release? Input validation/command invocation or dependency vulnerability — needs code diff and reproduction.
4. Why didn't CI block it? Missing test/scan gate or bypassed exceptions — check pipeline logs/policy.
5. Why could the impact be large? Egress/Secret access and runtime policies were not sufficiently constrained.

**Do not force 5 iterations just to find “individual fault.”** When you reach a point lacking evidence, stop and mark UNKNOWN. RCA can be a multi-branch fault tree; if sensors were missing or logs were lost, confidence must be lowered.

## 9. Categorizing Causes: Trigger, Exploit, Blast Radius, Detection Gap

A useful RCA must answer four independent questions:

1. **Entry/trigger:** which condition or path introduced unintended behavior into runtime? (input, image, debug exec, token, node).
2. **Execution mechanism:** which privilege/process/call path executed the activity? (child shell, downloader, API action).
3. **Blast radius:** which identity, egress, mounts, RBAC/host access magnified impact?
4. **Detection/response gap:** why did we detect it late or fail to block it early? (missing rule, sensor unavailable, log delay, unclear owner).

A fix that only blocks the trigger may not reduce impact if the attacker has another path. A policy that only blocks egress does not patch RCE. A new sensor detecting shells only improves detection, **not** the execution vulnerability.

## 10. Confidence Levels: Never “Close RCA” on Guesswork

Use an internal rating scale:

| Label | Meaning | Permitted Conclusion |
| --- | --- | --- |
| **OBSERVED** | Raw event/object exists, checksum/source/time consistent | Event was observed |
| **CORROBORATED** | Multiple independent sources or safe reproduction confirm | Hypothesis strongly supported |
| **PROBABLE** | Consistent indirect evidence with remaining gaps | Reason for conditional confidence |
| **POSSIBLE** | Plausible possibility not yet verified | Investigative lead, not fact |
| **REFUTED** | Contradicted by trustworthy evidence | Deprioritized absent new data |
| **UNKNOWN** | Lacks coverage or evidence | Must not invent an answer |

Clearly record **incident cause**, **supporting conditions**, and **conclusion limitations** in the same report. If node/credential compromise remains suspected, “service restored” does not mean “all intrusion eradicated.”

## 11. Preserving Evidence Before Remediation Actions

RCA requires intact evidence with provenance. Before `docker rm`, `kubectl delete pod`, `rollout restart`, node reimage, or deleting registry tags:

- Record UTC time, asset IDs, Pod UID/full container ID, imageID/digest, node, runtimeClass, and ownerReferences.
- Save Pod/Deployment/ReplicaSet status/spec, current/previous logs, events, audit references, EDR/Falco, and network flows.
- Identify writable layers, `emptyDir`, PVC/CSI snapshots, external stores, and registry artifact retention.
- If memory/process/socket acquisition is needed, hand off to an authorized forensic operator; do not perform ad-hoc privileged/hostPath debugging.
- Store originals in an encrypted restricted evidence repository, verify checksums, and log investigator actions.
- For attacks actively exfiltrating/destroying data, containment may precede full acquisition; the incident commander documents the rationale.

**Never** use `docker commit`, `kubectl cp`, or image save as a “complete container snapshot”; they do not capture RAM, full network state, or all volumes. During recovery, keep original evidence intact and analyze copies.

## 12. Minimum RCA Output Before Recovery Decisions

A preliminary RCA sufficient to guide recovery needs:

- **Known facts:** which observations are verified, from which sources, at which timestamps.
- **Scope:** workloads, tenants, image digests, node(s), credentials, and data stores involved.
- **Threat state:** does unauthorized access/foothold remain? Are there signs of exfil/host access?
- **Hypotheses:** plausible causes, untested checks, and owners.
- **Containment:** actions taken, impact on service, and preserved evidence.
- **Clean recovery source:** verified image/digest, source/build provenance, and checked backups/snapshots.
- **Credential plan:** rotation/revocation list, issuers, blast radius, and dependency owners.
- **Validation gates:** security, data, and SLO checks before restoring traffic.
- **Residual risk:** what remains unverified; who accepts temporary risk.
- **Next update:** reporting milestone/owner; do not invent arbitrary deadlines if a real incident lacks decisions.

Do not wait for “100% certain” RCA before recovering during prolonged outages; limited recovery from clean sources can run in parallel with investigation, with approvals and rollback. However, **never** declare eradication successful while root cause remains UNKNOWN.


## 13. Choosing Containment by Risk, Not Reflexive “Delete Pod”

Before recovery, assess whether harmful activity is ongoing. If exfiltration, destruction, cloud credential misuse, or node breakout is occurring, containment under incident commander authority may precede memory capture. Record the decision, UTC timestamp, affected assets, and potentially lost evidence.

| Condition | Potentially Suitable Option | What Must Be Verified |
| --- | --- | --- |
| API with RCE and anomalous egress | Restrict egress/CNI policy, pull traffic, or isolate Pod | CNI actually enforces; NetworkPolicy YAML alone is insufficient |
| Credential potentially stolen | Revoke/rotate IAM, database, API tokens at issuer | Old tokens/sessions are actually invalidated |
| Image digest suspected tampered | Block deployment/promotion of that artifact | Which digest old Pods are still running |
| Node with hostPath/CRI socket/privileged breach | Cordon/isolate/reprovision node via operator | Cordon does not stop existing Pods |
| Stateful service had data modified | Restrict writes, snapshot/restore per DBA | Which backup is clean, transaction consistency |
| Cause unknown, critical service | Canary clean revision with restrictions and monitoring | Do not reuse suspect image or credentials |

**Cordon, drain, scale, stop, and delete are not synonymous:** `kubectl cordon` only restricts new scheduling; `kubectl drain` may evict Pods/lose `emptyDir`; scaling Deployment to 0 terminates all Pods; `docker stop` loses volatile process state; `kubectl delete pod` can trigger the controller to recreate the vulnerable version.

### 13.1. Conditional Network Containment

A NetworkPolicy applied to the API server does not by itself prove the Windows/Linux CNI blocked the flow; existing TCP sessions, DNS, and policy implementations differ. Both positive checks (legitimate flows still work) and negative checks (blocked destinations actually fail to connect) are required, alongside CNI/proxy/VPC telemetry. Never tweak production policies experimentally without authorization.

## 14. Recovery Is Not Rollback or Restart

Before selecting a strategy, answer:

1. **Recover from which trusted source?** Verified image digest, builder/source/provenance, node pool, and backups.
2. **Recover which layer?** Stateless app, database/PVC, IAM/Secrets, egress, node, cluster, or entire service?
3. **Why is that source clean?** Signatures, scans/advisories, patches, backup validation, identity state, and incident evidence.
4. **What will be measured to confirm?** Readiness, HTTP/transaction/SLO, negative security tests, runtime telemetry, data, and credentials.
5. **If it fails, where do we fall back?** A verified clean revision or failover, **not** a compromised revision.

| Option | Use When | Risks Left Unresolved |
| --- | --- | --- |
| Restart process/container | Transient operational error unrelated to compromise | Does not patch CVEs or rotate credentials |
| Recreate Pod with same image | Temporary desired-state restoration | May repeat RCE and lose evidence |
| Roll back Deployment | Prior revision was **verified safe** | Old revision may still be vulnerable |
| Rebuild clean image | Root cause in app/dependency/build | Must verify provenance and canary |
| Reprovision node | Suspected kernel/CRI/host compromise | Must preserve node evidence and rotate keys |
| Restore data | Data was modified/deleted | Backup may be infected or inconsistent |
| Rotate/revoke token | Credential may have been exposed | May cause outage if consumers aren't updated |
| Cluster clean-room recovery | Control-plane trust is gone | Complex identity, data, policy, and migration |

**Do not scale up replicas as a way to “eradicate”**: the controller simply creates more copies of the same unpatched image/config. Likewise, never run `docker commit` on a suspected compromised container as a “clean” artifact.

## 15. Docker: Collect Evidence, Then Recover from a Clean Image

### 15.1. Read-Only Commands Before Modifying Containers

```bash
docker context show
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}}' CONTAINER_NAME
docker logs --timestamps CONTAINER_NAME
docker diff CONTAINER_NAME
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

Run via an authorized operator on the right Docker context; full `docker inspect` may contain env/secrets. Logs depend on the logging driver and rotation. `docker diff` only lists changed paths in the writable layer, **excluding** named volume contents or memory.

### 15.2. Docker Recovery Playbook

1. Record container ID/imageID/digest, logs, network, volumes, and runtime state before cleanup if safe.
2. Classify writable layers, named volumes, bind mounts, tmpfs, and data stores requiring preservation.
3. Rebuild/pull from trusted source/build runner; verify digest/signature/provenance/SBOM and relevant CVE fixes.
4. Never use `docker commit`/`docker export` as a complete forensic snapshot or clean release.
5. Deploy a **new container** with non-root, drop ALL, no-new-privileges, and read-only rootfs if supported by the app.
6. Attach only data volumes that passed integrity review; never mount sensitive host sockets/bind mounts.
7. Issue controlled tokens/Secrets at the issuer; rotate old ones if suspected read.
8. Test functionality, data, positive/negative network permissions, and event sensors.
9. Retain old evidence per retention/legal hold; clean up old containers/volumes only with approval.

### 15.3. Hardening Command **for Lab Illustration Only**, Not Production Recovery

```bash
docker run --rm --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  busybox:1.36.1 \
  sh -c 'echo IR010_HARDENING_CHECK'
```

This command uses a BusyBox lab image with no networking; production requires pinning a verified image digest, permitting necessary network dependencies, liveness/readiness probes, access control, and sign-off.

## 16. Kubernetes Deployment: Revisions and Rollouts Based on Actual State

The Kubernetes Deployment controller manages ReplicaSets/Pods. Basic read-only commands:

```bash
NS="example-namespace"
APP="example-deployment"

kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" rollout history deployment/"$APP"
kubectl -n "$NS" get replicasets -l app="$APP" -o wide
kubectl -n "$NS" describe deployment "$APP"
kubectl -n "$NS" get pods -o wide -l app="$APP"
```

**Note:** the label `app="$APP"` is only an example; in practice read `spec.selector`/ownerReferences. `rollout history` shows revisions Kubernetes still retains, **without** automatically proving any revision is safe; the revision's image digest/PodSpec/policy must be inspected.

### 16.1. Differences Between Pause/Resume and Undo

- `kubectl rollout pause deployment/NAME` pauses rolling out new Pod template changes; existing running Pods continue serving.
- `kubectl rollout resume deployment/NAME` allows rollout once template changes are reviewed.
- **You cannot roll back a paused Deployment** before resuming it, per Kubernetes documentation.
- `kubectl rollout undo deployment/NAME --to-revision=N` can be used for a revision **proven clean**, though the revision still carries its old image/config; it does not automatically remove RCE or credential leaks.
- If a Deployment is managed by GitOps, direct changes may be overwritten by the reconciler; patch the trusted declarative source and coordinate the change.

### 16.2. Operator-Reviewed Workflow Template, DO NOT Run Blindly

```text
1. Save audit/Pod UID/Deployment revision and verify incident scope.
2. Prepare new image digest that is signed/verified/provenance-checked and scanned.
3. Run admission/policy tests against the new manifest in staging.
4. Approve change and commit new manifest to the GitOps source.
5. Small canary with readiness/startup/liveness tests and egress restrictions.
6. Monitor rollout status, availableReplicas, new ReplicaSet,
   request errors/latency, runtime alerts, credential/DB behavior.
7. If failed, halt promotion and revert to a verified clean source;
   DO NOT blindly undo to a revision containing the vulnerability.
8. Once security+service validation passes, gradually restore traffic
   and close containment per approval.
```

**Never** equate successful rollout status with security validation; Kubernetes only reports deployment/readiness conditions it knows about.

## 17. Readiness, Liveness, Startup Probes, and Why They Do Not Guarantee Security

- **Readiness probe:** is the Pod/container ready to receive traffic? Failure removes the Pod from EndpointSlice/Service routing via controller mechanics without stopping the process.
- **Liveness probe:** failing past the threshold can restart the container; misconfiguration causes restart loops and loses volatile evidence.
- **Startup probe:** for slow-starting apps, delays liveness/readiness checks during startup when configured.
- **Deployment availability:** sufficient Ready Pods per `minReadySeconds`, replicas/strategy; unaware if Secrets leaked or an attacker still holds a foothold.
- **Functional health:** API contract, data correctness, downstream dependencies, error budget, transaction safety.
- **Security health:** image digest/policy/identity/egress/detection/node provenance, not just HTTP 200.

### 17.1. The Liveness Trap During an Incident

A container experiencing continuous liveness restarts can lose process/file state and rotate old local logs. During investigation, collect `restartCount`, current/previous logs, and node events; never disable liveness in production without the incident commander. Recovery should fix the underlying probe/bug rather than “hiding” symptoms with infinite timeouts.


## 18. PDB, HPA, Traffic Routing, and Availability During Recovery

**PodDisruptionBudget (PDB)** limits certain voluntary evictions via the Eviction API, but **does not protect** against every deletion/rollout. Per Kubernetes docs, directly deleting Pods/Deployments can bypass PDB; Deployment rolling upgrades have their own availability mechanisms (strategy, maxUnavailable/maxSurge).

Items to verify:

- Desired `replicas` and actual `availableReplicas`, not just Pod phase `Running`.
- PDB/eviction rules; how many replicas must stay up to serve?
- HPA scaling replicas based on metrics; understand its impact on canaries/rollbacks.
- Service/EndpointSlice/gateway routing, ingress, load balancer weights, and session affinity.
- Availability zone/anti-affinity/spread constraints; avoid restoring all replicas onto a suspected compromised node.
- Connection draining/graceful termination and migration of long-lived sessions.
- For jobs/stateful workers: idempotency, at-least-once retries, queue offsets, and deduplication.
- Cloud queues/backlogs, database write availability, client retry storms, and resource quotas.

**Avoid:** `kubectl delete pods --all`, scaling all Deployments to 0, or `drain`ing nodes without a plan during a multi-tenant incident.

## 19. PVC, StatefulSet, and Data Consistency

For stateful services, a clean image reattached to tampered data can still pose ongoing security issues.

| Data / Layer | What Must Be Verified |
| --- | --- |
| PostgreSQL/MySQL/SQL Server | Transaction logs/WAL, backups, point-in-time recovery, schema migrations, data integrity |
| Object storage | Object versions, access logs, signed URLs/keys, retention/immutability |
| Queue/stream | Consumer offsets, replay duplicates, poison messages, backlog |
| PVC/CSI volume | Snapshot class/backend ID, ReadyToUse, filesystem vs. app consistency, reclaim policy |
| `emptyDir` | Lost with Pod lifecycle; do not treat as backup |
| Docker named volume/bind mount | Survives outside container but may be written/deleted by another process |
| ConfigMap/Secret volumes | Runtime projections may update; credentials must be revoked at issuer |
| External cache | Cache poisoning, TTL, stale credentials, and consistency |

### 19.1. When to Restore Backups

- Restore only from a **recovery point assessed to be untampered**, with owner/DBA approval.
- Assess RPO (acceptable data loss) and RTO (recovery time), post-snapshot transactions, and data reconciliation.
- A crash-consistent snapshot is not automatically application-consistent; WAL/transaction recovery tests in an isolated environment are needed.
- Perform migration/restore rehearsals and check schema compatibility with the patched image.
- If ransomware/tampering is suspected, verify hashes, audit trails, and logical constraints — not just Pod Ready.
- Never attach a raw production snapshot to an unrestricted debug Pod or download customer data to a personal laptop.

## 20. Credentials, Secrets, and ServiceAccounts: Deleting a Pod Does Not Revoke Access

If an attacker read a Secret, token, or key, creating a new Pod **does not** invalidate old credentials:

1. Inventory identities: Kubernetes ServiceAccount projected tokens, database/passwords, cloud STS/IAM, TLS/private keys, API keys, signing/deploy keys, registry auth, and gMSA/AD on Windows.
2. Identify issuer, audience/scope, expiration/revocation mechanisms, and downstream consumers.
3. Tighten RBAC/IAM/network toward least privilege before or alongside risk-based rotation.
4. Revoke/rotate at the **issuer/provider**, not just by deleting the Kubernetes Secret object.
5. Update the secret backend and deploy consumers on a new revision, verifying the new credential is actually in use.
6. Monitor all attempts to use the **old credential** post-rotation at the authorization service.
7. Ensure apps do not print Secrets via env/debug/argv/logs and never bake them into image layers.
8. Prefer short-lived credentials/workload identity where supported by the platform.
9. Audit volume snapshots, backups, CI logs, support bundles, and telemetry that might have copied credentials.
10. Log rotation timestamps, availability impact, and owners; never paste secret values into incident tickets.

### 20.1. Rotation Can Cause Downtime

For example, an old database password shared by many Pods: revoking everything immediately may trigger 5xx errors. When risk permits, the plan can include a short controlled **dual-validity window**, rolling consumers onto the new credential, confirming, and then revoking the old credential. If exfiltration/misuse is already observed, the incident commander may choose immediate revocation despite availability impact; record the decision and verify the old credential is truly blocked.

## 21. Image Trust and Supply-Chain RCA

If the deployed image digest does not match the built/approved artifact:

- Compare live Pod `status.containerStatuses[*].imageID`, registry digest, and CI artifact ID.
- Cross-check source commit, runner/builder identity, immutable inputs, lockfiles, build args, and release permissions.
- Verify image signature identity, provenance attestation, and SBOM **by digest**, not just mutable tags.
- Inspect registry audit/promotion, retention, tag overrides, IAM push/delete, and mirrors.
- Scan base image/dependency CVEs; distinguish “has a CVE” from “CVE exploited in this incident.”
- If a builder/signing key is suspected compromised, rotate trust roots/pipelines **before** re-signing a clean image; signatures from a compromised key are untrusted.
- Rebuild from trusted source on an isolated builder, pin the digest, and enforce admission verification.
- Write negative tests so unsigned images/unknown provenance/bad digests are **blocked**, not merely warned in CI.

**Never** treat “image scan 0 Critical,” `:latest`, or a newly pushed tag as sufficient proof of integrity. A signed image can still contain buggy code or abused credentials.

## 22. Node Compromise and Trust Boundaries

If kernel escape, hostPath, CRI socket, privileged container, Windows HostProcess, or runtime vulnerability is suspected:

- Include the node and co-located Pods in the blast radius, not just the app namespace.
- Preserve host/CRI/EDR evidence via platform forensics; never spin up a privileged debug Pod ad hoc.
- Cordon only stops new scheduling; it does not stop malicious processes or capture RAM.
- Coordinate with operators to isolate/reimage the node from a trusted node OS image; patch kubelet/CRI/CNI/kernel.
- Review kubelet identity, CSI secrets, cloud instance role, runtime socket, image cache, local node credentials, and logs.
- Do not schedule restored Pods onto nodes where trust hasn't been re-established; use a clean pool with platform-governed labels/taints.
- When control-plane compromise is suspected, recovering cluster/etcd/certificates/admission/audit has a **different** scope from app recovery.
- gVisor/Kata sandbox runtimes and Windows have different guest/host telemetry; do not infer isolation from RuntimeClass name alone.

Node/cluster recovery decisions belong to authorized platform operators, never performed as part of a lab.

## 23. NetworkPolicy: Verify Actual Enforcement, Not Just YAML

- Inventory genuinely required dependencies: DNS, service mesh, APIs, databases, CIDRs/domains/ports.
- Restrict egress/ingress per least privilege, combining mTLS/identity and cloud firewalls where needed.
- Verify CNI/NetworkPolicy support across Linux/Windows runtimes and traffic classes.
- Test **positive** TCP/HTTP to permitted endpoints and **negative** to denied destinations.
- Cross-check CNI/proxy/VPC flow logs before/after containment, including existing sessions and NAT.
- Never interpret encrypted TLS flow metadata as plaintext or conclude exfiltration solely from an outbound connection.

Policy example **for review/lab only**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: ir010-lab
spec:
  podSelector:
    matchLabels:
      app: ir010-recovery-lab
  policyTypes:
    - Egress
  egress: []
```

This policy selects Pods with the matching app label and denies **egress** when enforced by the CNI. It does not deny ingress, does not isolate `hostNetwork` traffic across all runtimes, and can block DNS/downstream dependencies if misapplied. Never copy into production without assessing routing and impact.

## 24. Recovery Through Verification Gates

| Gate | Scope | Minimum Evidence |
| --- | --- | --- |
| G0: Decision | Scope, severity, incident commander, and approval | Triage/containment decision with UTC |
| G1: Preserve | Critical evidence collected or omission justified | IDs, timestamps, hashes, audit/EDR references |
| G2: Trusted source | Image, node, data, backups, and credentials sufficiently trusted | Digest/provenance, patches, restore/issuer verification |
| G3: Policy | Blocks old attack path / limits blast radius | Admission, RBAC, egress, Secret controls + negative tests |
| G4: Canary | Small portion of workload healthy, no reinfection seen | Readiness, transactions, runtime telemetry |
| G5: Progressive | Controlled replica/traffic ramp-up | SLO guardrails and clean rollback target |
| G6: Closure | RCA, CAPA, communication, and residual risks | Postmortem/test results/owners |

An UNKNOWN gate cannot automatically become PASS. The incident commander may grant a short-lived exception if emergency restoration is needed, but must state residual risk, compensating controls, and monitoring ownership.


## 25. Lab Suite: Simulating RCA and Recovery Without Malware

Labs A–H simulate only an **`APP_MODE` misconfiguration** making an app unhealthy. They **do not** simulate RCE, exfiltration, Secret theft, container escape, or malware. The goal is practicing the workflow:

```mermaid
flowchart LR
  A["Simulated symptom: bad configuration"] --> B["Collect logs/metadata before changing state"]
  B --> C["RCA: wrong APP_MODE"]
  C --> D["Apply fix + non-root/hardening"]
  D --> E["Check readiness + policy + evidence"]
  E --> F["Postmortem + preventive regression tests"]
```

### 25.1. Requirements to Satisfy

- Docker labs on an **authorized Linux Docker engine**; Kubernetes labs in a **new namespace solely for the learner**.
- Check `docker context show` and `kubectl config current-context` before any state-changing command.
- No real secrets, no privileged/hostPath/hostNetwork Pods, no altering nodes or security agents.
- BusyBox image `busybox:1.36.1` is **lab-only**; production must pin/verify digests and provenance; the image may need to be pulled per registry policy.
- Log only dummy markers such as `IR010_BAD_CONFIG`, `IR010_READY`; make no Internet calls from containers (Docker uses `--network none`).
- Never run against shared production daemons/namespaces; if create/exec permissions are lacking, mark **NOT_RUN**.
- Never point `kubectl set env`/`kubectl delete` at the wrong context; the owner must verify names, namespaces, and object UIDs.
- Never weaken PSS policies to make a demo work, and never self-grant `cluster-admin`.

### 25.2. Result Status Types

| Status | Meaning |
| --- | --- |
| `PASS` | Output/evidence matches the oracle on the right lab asset |
| `FAIL` | Permitted test ran but actual behavior differed from expected |
| `NOT_RUN` | No lab Docker/Kubernetes available or lacking permissions, images, quota |
| `INCONCLUSIVE` | Out-of-scope failure: admission webhook timeout, node out of resources, missing logs |
| `CONTROL_DENIED` | Protective policy intentionally blocked action; record exact reason |
| `CLEANUP_PENDING` | Evidence collected but lab resources remain for owner cleanup per permissions |

**Never turn FAIL/NOT_RUN into PASS just because example commands exist in the text.** The material is authored without claiming the commands have actually been executed.

## 26. Lab A — Docker: Creating a Harmless Configuration Fault

**Objective:** container fails because `APP_MODE=broken`; collect logs/exit code/metadata before removal. No external requests, no attack payloads.

### Step 1 — Check the Engine

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

If the Docker context is production/remote or Engine OS is not `linux`, **do not run the lab**. If a container named `ir010-config-bad` already exists and you do not own it, do not delete/overwrite it.

### Step 2 — Run a Workload Intentionally Returning a Non-Zero Exit Code

```bash
# Run only on a dedicated lab Docker host.
docker run --name ir010-config-bad \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  -e APP_MODE=broken \
  busybox:1.36.1 \
  sh -c '
    if [ "$APP_MODE" != "healthy" ]; then
      echo "IR010_BAD_CONFIG: APP_MODE must equal healthy"
      exit 42
    fi
    echo "IR010_READY"
  '
```

**Expected:** container process exit code is 42. The Docker client displays a nonzero exit status; this is a **designed test stimulus**, not an exploit. The image may be pulled, but once running the container has **no networking** and no writable filesystem.

### Step 3 — Collect Before Deleting the Container

```bash
docker ps -a --no-trunc --filter name=ir010-config-bad
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.ExitCode}}' ir010-config-bad
docker logs --timestamps ir010-config-bad
```

**Expected:** `Exited (42)` or container exit code 42 and log contains `IR010_BAD_CONFIG`. From this evidence, the proximate cause is **unmet `APP_MODE` condition**; who altered the config or why a pipeline missed it cannot yet be concluded.

### Step 4 — Build the Hypothesis Matrix

| Hypothesis | Evidence in Lab | Outcome |
| --- | --- | --- |
| H1: wrong APP_MODE | Inspect env shows only dummy `broken`; log and exit 42 match | CORROBORATED |
| H2: image tampered by attacker | No signature/provenance in this lab | UNKNOWN, do not assign |
| H3: node Linux kernel compromise | No related event/node evidence | Unfounded, do not declare ruled out completely |
| H4: blocked network egress caused app failure | Script makes no network calls | REFUTED for this lab case |
| H5: service recovers when APP_MODE is fixed | Healthy build not run yet | TO_TEST |

In real environments, `docker inspect` may expose Secrets in Env; here `APP_MODE` is dummy data. Never store raw production inspect output in broadly shared channels.

## 27. Lab B — Docker: Collect Evidence and SHA-256 Before Cleanup

### Step 1 — Create a Restricted Evidence Directory

```bash
umask 077
CASE_DIR="$HOME/ir010-docker-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"
```

If the directory already exists from another incident/lab, **use a new path** to avoid overwriting raw evidence. The lab uses no real credentials, but the practice should mirror production.

### Step 2 — Capture Metadata/Logs and State

```bash
docker inspect ir010-config-bad \
  > "$CASE_DIR/inspect.raw.json"

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.ExitCode}}' \
  ir010-config-bad > "$CASE_DIR/container-identity.txt"

docker logs --timestamps ir010-config-bad \
  > "$CASE_DIR/logs.txt" 2>&1

docker image inspect busybox:1.36.1 \
  > "$CASE_DIR/image-info.raw.json"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Expected:** exit code 42, config marker in logs, image metadata, and timestamps. Export commands store originals in a permission-restricted evidence folder; in production if inspect contains env passwords, the evidence folder must obey encryption/ACL/retention controls.

### Step 3 — Hash and Verify

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** every item prints `OK`; hashes only prove bytes did not change post-acquisition, not that the case targeted the right host or an authorized collector. Record Docker context/engine version, UTC timestamps, collector, and reason for using a lab image tag.

## 28. Lab C — Docker: Recover Fixed Config and Validate

**Only after Lab B evidence is saved/verified**; this container name belongs to the lab. Never run `docker rm -f` or prune.

### Step 1 — Controlled State Change of the Old Container

```bash
docker rm ir010-config-bad
```

This command only removes a stopped container. It is **not** the default step in real IR; it is done here solely because the lab holds no production evidence and files were already captured.

### Step 2 — Launch a Non-Root/Hardened Instance with Fixed Config

```bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  -e APP_MODE=healthy \
  busybox:1.36.1 \
  sh -c '
    test "$APP_MODE" = "healthy" || exit 42
    echo "IR010_READY"
    id
  '
```

**Expected:** stdout contains `IR010_READY` and UID 10001, process exit code 0. No network, privileges, mounts, or secrets.

### Step 3 — Safe Negative Test with Broken Config

You may repeat the initial Docker test **under a different name and only in the lab** to confirm misconfiguration is still rejected by the script. This exercise does not require recreating the old container; the exit 42 event from Lab A suffices as negative evidence.

### Step 4 — Re-Verify Evidence Checksums After Cleanup

```bash
(
  cd "$CASE_DIR" || exit 1
  sha256sum --check SHA256SUMS
)
```

**Expected:** simulated forensic artifacts remain intact after the old container is removed. Distinguish “Docker lab service now healthy” from “recovered from a security incident”: here there was only a confirmed env error, **no real compromise** to eradicate.

## 29. Lab D — Kubernetes Preflight and Restricted Namespace

**Perform only** on a test Linux cluster with permissions to create namespaces/Deployments/Pods. Do not use production contexts, and do not modify RBAC on other people's namespaces.

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n default
```

Create a **new namespace owned by you**:

```bash
kubectl create namespace ir010-lab

kubectl label namespace ir010-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create deployments.apps -n ir010-lab
kubectl auth can-i get pods/log -n ir010-lab
kubectl get namespace ir010-lab --show-labels
```

If the namespace already exists and belongs to another team, **do not** modify its labels; choose your own namespace and update all manifests. In production, pin a tested PSS version rather than defaulting to `latest`.

### 29.1. Distinguishing PSS from Ability to Run a Live Pod

A manifest accepted by `kubectl apply --dry-run=server` **does not prove** there is a Linux node, that the image can be pulled, or that readiness passes. If permissions, quota, images, or a compatible cluster are missing, record `NOT_RUN` instead of lowering PSS Restricted or making the Pod privileged.

## 30. Lab E — Deployment Simulating an Unhealthy State

Save `ir010-recovery-lab.yaml` on the learner workstation. The workload only writes a marker into `emptyDir` and runs `sleep`, **creating no Service/Ingress and no intentional network egress**.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ir010-recovery-lab
  namespace: ir010-lab
  labels:
    app: ir010-recovery-lab
spec:
  replicas: 1
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: ir010-recovery-lab
  template:
    metadata:
      labels:
        app: ir010-recovery-lab
    spec:
      automountServiceAccountToken: false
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
          command: ["/bin/sh", "-ec"]
          args:
            - |
              if [ "$APP_MODE" = "healthy" ]; then
                printf '%s\n' 'IR010_READY' > /work/ready
                echo "IR010_APP_READY"
              else
                echo "IR010_BAD_CONFIG"
              fi
              exec sleep 3600
          env:
            - name: APP_MODE
              value: broken
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          readinessProbe:
            exec:
              command: ["/bin/sh", "-ec", "test -f /work/ready"]
            initialDelaySeconds: 1
            periodSeconds: 3
            failureThreshold: 2
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 8Mi
```

**Safety and limitation notes:**

- `APP_MODE=broken` prevents the app from creating `/work/ready`; readiness fails even though the `sleep` process remains Running. This symptom is intentional.
- No malicious commands, credentials, host mounts, privileged containers, or debug shells are created.
- `runAsNonRoot`, UID/GID 10001, drop ALL, APE=false, seccomp RuntimeDefault, RO rootfs, and ServiceAccount automount=false meet Restricted standards.
- `fsGroup` grants write permissions on `emptyDir` per kubelet/storage semantics; if volume permissions fail, investigate rather than switching to root.
- The BusyBox tag is lab-only; production uses signed immutable digests and verification.
- The exec readiness probe spawns periodic check processes; logs/app telemetry must distinguish these from out-of-baseline shells. This probe checks a marker and **does not** prove a real HTTP service is secure.
- The sample Deployment includes no NetworkPolicy of its own; if the cluster enforces default-deny, do not relax policy just for the marker test.

### 30.1. Test Server Dry-Run and Deploy

```bash
kubectl apply --dry-run=server -f ir010-recovery-lab.yaml
kubectl apply -f ir010-recovery-lab.yaml

kubectl -n ir010-lab get deployment ir010-recovery-lab -o wide
kubectl -n ir010-lab get pods -l app=ir010-recovery-lab -o wide

# EXPECTED TIMEOUT: app intentionally NotReady on initial revision.
kubectl -n ir010-lab rollout status \
  deployment/ir010-recovery-lab --timeout=20s
```

**Expected:** Deployment has no availableReplica and `rollout status` times out or does not succeed; Pod logs contain `IR010_BAD_CONFIG`. Do not treat this timeout as an “exploited security flaw”: it is a simulated misconfiguration to practice RCA workflow.


## 31. Lab F — Kubernetes: Preserve Evidence and Establish RCA Before Fixing Deployment

**Objective:** collect Pod UID, imageID, controller revisions, logs, and Events while the Pod **still exists**. Do not change `APP_MODE` or delete the Pod before completing this.

### Step 1 — Capture Faulty Pod Identity

```bash
kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab -o wide

POD_BAD="$(kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab \
  -o jsonpath='{.items[0].metadata.name}')"

kubectl -n ir010-lab get pod "$POD_BAD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}{.spec.nodeName}{"\n"}'
```

**Limitation:** this JSONPath selects item 0 in a **single-Pod lab**. In multi-replica production, collect all Pods and ownerRefs rather than assuming item 0 is the alerting Pod.

### Step 2 — Permission-Restricted Evidence Directory

```bash
umask 077
KCASE="$HOME/ir010-k8s-evidence"
mkdir -p "$KCASE"
chmod 700 "$KCASE"
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-start-utc.txt"
```

If the folder already contains earlier evidence, pick a different path so originals are not overwritten.

### Step 3 — Collect Raw State and Logs Before Pod Disappears

```bash
kubectl -n ir010-lab get pod "$POD_BAD" -o json \
  > "$KCASE/pod-bad.raw.json"

kubectl -n ir010-lab get deployment ir010-recovery-lab -o json \
  > "$KCASE/deployment-bad.raw.json"

kubectl -n ir010-lab get replicasets \
  -l app=ir010-recovery-lab -o json \
  > "$KCASE/replicasets-bad.raw.json"

kubectl -n ir010-lab logs "$POD_BAD" -c app --timestamps=true \
  > "$KCASE/pod-bad-logs.txt"

kubectl -n ir010-lab get events -o json \
  > "$KCASE/events-bad.raw.json"

kubectl -n ir010-lab get pod "$POD_BAD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$KCASE/identity-bad.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-end-utc.txt"
```

**Expected:** raw Pod shows `APP_MODE=broken`, logs contain `IR010_BAD_CONFIG`, readiness is unmet. In production, Deployment JSON/Pod JSON may contain env Secrets or sensitive annotations — keep them restricted and never paste into chat/tickets.

### Step 4 — SHA-256 and Evidence Catalog

```bash
(
  cd "$KCASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

Record hypothesized cause by confidence rating:

- **OBSERVED:** Deployment template env is `APP_MODE=broken`.
- **OBSERVED:** app log shows `IR010_BAD_CONFIG` and container is Running but not Ready.
- **CORROBORATED:** script logic creates the marker only when `APP_MODE` equals `healthy`.
- **UNKNOWN:** why the deployer chose `broken` or which CI approval was skipped; do not fabricate the change source.
- **NOT_APPLICABLE:** no evidence of malware/credential theft because this is a **configuration lab**.

## 32. Lab G — Kubernetes: Fix Configuration and Verify Rollout

**Edit only the Deployment just created in the lab namespace.** Do not run `rollout undo`, because the previous revision is **broken** and should not be restored.

### Step 1 — Re-Verify Context and Target Object

```bash
kubectl config current-context
kubectl -n ir010-lab get deployment ir010-recovery-lab -o wide
kubectl -n ir010-lab rollout history deployment/ir010-recovery-lab
```

If you do not see the exact lab Deployment/context, stop and never call `set env` on another namespace.

### Step 2 — Fix APP_MODE in the Pod Template

```bash
kubectl -n ir010-lab set env \
  deployment/ir010-recovery-lab APP_MODE=healthy

kubectl -n ir010-lab rollout status \
  deployment/ir010-recovery-lab --timeout=180s
```

**Expected:** a new revision creates a Pod with marker `/work/ready`, readiness probe passes, and `rollout status` succeeds. If quota, image pull, or webhook times out, mark recovery correctness **INCONCLUSIVE**; never delete/relabel policies to turn commands green.

**In production:** this direct imperative change is for illustration only; with GitOps/Argo CD/Flux you must update the reviewed **declarative source**, otherwise the reconciler may overwrite `APP_MODE` and trigger an incident loop. Change management must approve the revision and sign off before live traffic.

### Step 3 — Positive Health/Config Validation

```bash
kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.status.availableReplicas}{"\n"}'

kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab -o wide

kubectl -n ir010-lab logs deployment/ir010-recovery-lab \
  -c app --tail=20 --timestamps=true

kubectl -n ir010-lab rollout history deployment/ir010-recovery-lab
```

**Expected:** `availableReplicas` is 1, new Pod is Ready, and logs show `IR010_APP_READY`. Record the **new UID/container ID** and compare against original `identity-bad.txt`: they are two distinct entities. The old Pod may have already been deleted by the ReplicaSet controller; this is why evidence must be preserved before fixing.

### Step 4 — Positive Security Baseline Validation

```bash
kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.spec.template.spec.securityContext.runAsUser}{"\n"}{.spec.template.spec.securityContext.seccompProfile.type}{"\n"}{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.template.spec.containers[0].securityContext.readOnlyRootFilesystem}{"\n"}'

kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.capabilities.drop}{"\n"}'
```

**Expected:** UID 10001, seccomp RuntimeDefault, APE `false`, RO rootfs `true`, and capabilities drop ALL. This is **PodSpec evidence**; production also needs admission, actual runtime identity, network enforcement, Secret/IAM authorizations, and image signature tests.

### Step 5 — Verify Old Evidence Was Not Altered During Recovery

```bash
(
  cd "$KCASE" || exit 1
  sha256sum --check SHA256SUMS
)
```

**Expected:** all `OK`; never modify original evidence to “match” the new revision. Any hash index for the **new revision** if collected must be a separate package linked in chain-of-custody.

## 33. Lab H — Negative Admission Test and Safe Rollback Review

Goal of the negative test: prove the Restricted namespace rejects a Pod requesting privilege, **sending only a server dry-run** without creating a Pod.

Save `ir010-bad-privilege.yaml`:

```yaml
# DO NOT actually apply; only use --dry-run=server.
apiVersion: v1
kind: Pod
metadata:
  name: ir010-bad-privilege
  namespace: ir010-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Test:

```bash
kubectl apply --dry-run=server -f ir010-bad-privilege.yaml
```

**Expected:** Pod Security Admission Restricted denies `privileged: true`. If the request is rejected due to RBAC, schema error, or webhook timeout, **do not** count the PSS test as PASS: classify as INCONCLUSIVE and record the error reason. **Never run `kubectl apply -f ir010-bad-privilege.yaml`.**

### 33.1. Rollback: Review History Without Undoing to the Faulty Revision

```bash
kubectl -n ir010-lab rollout history \
  deployment/ir010-recovery-lab

kubectl -n ir010-lab get replicasets \
  -l app=ir010-recovery-lab -o wide
```

**Do not call `kubectl rollout undo` in this lab**, because rolling back to the `APP_MODE=broken` revision reintroduces the fault. In a real security incident, rollback could also reintroduce a CVE or old secret config; a known-clean target and sign-off are required.

## 34. End-to-End Lab Verification Matrix

| ID | Input/Action | Expected | PASS When |
| --- | --- | --- | --- |
| DK-N-01 | Docker APP_MODE=broken | Exit 42, log BAD_CONFIG | Inspect/log proves exact cause |
| DK-P-01 | Docker APP_MODE=healthy hardened | Exit 0, marker READY, UID 10001 | Docker output matches, network none/caps dropped |
| DK-E-01 | Docker evidence hash | Original hashes unchanged | `sha256sum --check` all OK |
| K8S-N-01 | Deployment APP_MODE=broken | Pod Running but NotReady | Ready/available=0 and BAD_CONFIG logs |
| K8S-E-01 | Collect Pod UID/Deployment/logs before fix | Complete evidence from sources | Identity and checksums accurately recorded |
| K8S-P-01 | APP_MODE=healthy rollout | New Pod Ready, availableReplica=1 | Rollout status PASS, READY logs |
| K8S-P-02 | SecurityContext baseline | Non-root, seccomp, APE false, drop ALL, RO rootfs | PodSpec matches and admission wasn't bypassed |
| K8S-N-02 | Privileged Pod dry-run | Denied specifically by PSS | Error reason is PSS privileged |
| K8S-N-03 | Undo to broken revision | **NOT RUN** | Review explains why undo would be wrong |
| K8S-E-02 | Old evidence after recovery | Hashes still valid | `SHA256SUMS` unchanged |
| K8S-B-01 | Lacking node/permission/Quota | NOT_RUN/INCONCLUSIVE | Did not weaken policy/production to force test |

These labs **do not** verify exploit paths, CVE fixes, credentials, or production network egress. They teach evidence-first/config RCA/recovery gates and must be paired with deeper security testing on real systems.

## 35. Cleaning Up Only Lab Resources and Retaining Records

Only after completing verification and confirming the namespace/Deployment belong solely to you with no other people's data:

```bash
kubectl config current-context
kubectl -n ir010-lab get deployments,pods

kubectl -n ir010-lab delete deployment ir010-recovery-lab \
  --ignore-not-found

# Only if you created the namespace and no other resources remain:
# kubectl delete namespace ir010-lab
```

Never delete an entire namespace containing others' resources, never run `kubectl delete pods --all`, and never touch production PV/PVCs. The lab evidence folder contains dummy markers and can be deleted per lab retention rules; forensic originals in real incidents must obey legal hold, encryption, and chain of custody.

### 35.1. Post-Lab Reflection Questions

- What was the initial symptom? Which cause was **proven**, and what remains UNKNOWN?
- Was pre-fix evidence sufficiently saved?
- Did the post-rollout Pod keep the old UID/container ID?
- Does passing readiness prove image trust/RBAC/egress?
- Why might undoing to a previous revision be wrong?
- Did the negative PSS test reject for the right reason or simply lack permissions?
- If this were a real incident, what controls beyond `APP_MODE` would need checking?


## 36. 0–15 Minute Runbook: Initial Decisions in a Real Incident

*The timeframe below is purely an organizational model, **not** an SLA for every incident. For active attacks, emergency containment may need to happen immediately rather than waiting out a timebox.*

### Incident Commander Sequence

1. **Take incident:** case ID, preliminary severity, service owner, security on-call, platform on-call, UTC timestamp, and source alert.
2. **Verify scope:** cluster/context, Pod UID, container/image digest, node/CRI, ServiceAccount, volumes, customer/data boundaries.
3. **Ask the urgent question:** is exfiltration/ransomware/data destruction/lateral movement/token misuse currently ongoing?
4. **Make containment decisions:** approved network/IAM/traffic/node changes; record evidence that may be lost.
5. **Preserve volatile sources:** runtime alerts/process/network, Kubernetes current/previous logs, Pod metadata/events, audit records, and registry/source references.
6. **Initialize RCA hypotheses:** trigger, execution path, blast radius, and detection gap; keep unproven items UNKNOWN.
7. **Block redeployment of suspect source:** incident change freeze/admission/registry promotion within authority; never overwrite cluster-wide unilaterally.
8. **Choose clean recovery lane:** verified image digest, clean node pool, fresh credentials, validated data backups.
9. **Check dependencies and SLOs:** DB, cache, queues, upstream/downstream, traffic control.
10. **Status communications:** give stakeholders facts, impact, decisions, and next owners; never speculate or leak Secrets.

### Things Never to Do by Default

- Do not delete Pods/containers before weighing preservation and containment.
- Do not run `kubectl exec`/privileged debug arbitrarily on a suspected compromised Pod.
- Do not revert to a suspected compromised revision just because rollback is fast.
- Do not share original evidence/env/tokens in general chat.
- Do not relax PSS/admission/NetworkPolicy just to make a rollout “green.”
- Do not label every alert an “attacker” without evidence.

## 37. Recovery Runbook: Step-by-Step Clean Deployment

| Step | Action | Primary Owner | Evidence / Decision Gate |
| --- | --- | --- | --- |
| 1 | Identify clean image/source/node/backup | App + supply chain + platform | Signature/provenance/digest, patch review |
| 2 | Check all exposure paths | Security + identity | Secrets/RBAC/network/data blast radius |
| 3 | Revoke/rotate IAM/DB/Secret if needed | Identity + service owner | Old credential denied, new consumers work |
| 4 | Fix code/config/dependency and tests | App owner | Staging reproduction + regression |
| 5 | Inspect Helm/Kustomize/GitOps manifests | Platform + peer reviewer | Least privilege, PSA, egress, image digest |
| 6 | Canary on a trusted node pool | SRE | Readiness, errors, latency, data correctness |
| 7 | Validate negative security tests | Security/platform | Bad image/privileged Pod/forbidden egress denied |
| 8 | Gradual traffic & replica ramp-up | Incident commander + SRE | SLO/security guardrails, clean rollback target |
| 9 | Verify no reinfection and revocation works | Security + identity | Runtime/EDR/IAM events, old token rejected |
| 10 | Close recovery, track remaining RCA gaps | Incident commander | Sign-off, residual risk, postmortem schedule |

**Step 7 never executes real attacks.** Use approved fixture/synthetic negative tests, negative admission/dry-run, authz probes, and benign connectivity checks.

### 37.1. “Fail Closed” When Policy State Is Unclear

If an admission webhook is unavailable or the CNI fails to enforce negative policies as expected, do not push a production rollout claiming “security gate PASS.” Record FAIL/INCONCLUSIVE, evaluate compensating controls, and require incident commander risk acceptance for any time-bound exception needed to restore service.

## 38. Copy-Ready RCA Report Template for Case Systems

```text
CASE_ID:
SEVERITY:
DISCOVERY_TIME_UTC:
INCIDENT_COMMANDER:
SERVICE_OWNER:
SECURITY_LEAD:
PLATFORM_LEAD:

CLUSTER_CONTEXT:
NAMESPACE:
WORKLOAD_OWNER_CONTROLLER:
POD_UIDS:
CONTAINER_IDS:
IMAGE_DIGESTS:
NODE_IDS:
SERVICE_ACCOUNTS:
VOLUMES_AND_DATA_STORES:

SUMMARY_OF_OBSERVED_FACTS:
CUSTOMER_IMPACT_CONFIRMED:
POTENTIAL_IMPACT_NOT_CONFIRMED:
EARLIEST_KNOWN_EVENT:
LAST_KNOWN_ACTIVITY:
CLOCK_SKEW_OR_INGESTION_LAG:
EVIDENCE_REFERENCES_AND_HASHES:

HYPOTHESIS_1:
SUPPORTING_EVIDENCE:
CONTRADICTING_EVIDENCE:
CONFIDENCE:
TEST_OWNER:
TEST_RESULT:

TRIGGER:
PROXIMATE_CAUSE:
UNDERLYING_TECHNICAL_CAUSE:
CONTRIBUTING_FACTORS:
SYSTEMIC_CONTROL_GAP:
UNCERTAINTIES:

CONTAINMENT_ACTIONS_AND_TIMES:
EVIDENCE_PRESERVATION_GAPS:
CREDENTIALS_ROTATED_OR_REVOKED:
DATA_INTEGRITY_ASSESSMENT:
TRUSTED_RECOVERY_IMAGE_AND_NODE:
RECOVERY_VALIDATION_GATES:
SLO_AND_SECURITY_TEST_RESULTS:
RESIDUAL_RISKS_AND_SIGNOFF:

CORRECTIVE_ACTIONS:
PREVENTIVE_ACTIONS:
DETECTION_AND_RESPONSE_ACTIONS:
ACTION_OWNER_DUE_DATE:
VERIFICATION_AND_CLOSE_CRITERIA:
POSTMORTEM_LINK:
```

Do not fill every field with guesswork; leave UNKNOWN/NOT_COLLECTED when evidence is absent. Record controlled forensic repository URIs, never credentials, customer PII, or full memory dumps.

## 39. CAPA: Turning Conclusions into Measurable Controls

**Corrective actions** fix the defect that caused the incident; **preventive actions** stop the same class of defect from appearing; **detective actions** shorten time to detect. A CAPA is inadequate if it merely says “remind the team to be more careful” with no owner or test criteria.

| Hypothetical RCA Finding | Control Change | Positive Test | Negative Test | Owner |
| --- | --- | --- | --- | --- |
| App allows commands from input | Code fix: avoid shell with unvalidated input, safe APIs/validation | Valid requests succeed | Bad input blocked without spawning child process | App + AppSec |
| Dependency has exploitable CVE | Upgrade/patch and pin dependency | Service contract tests | Build gate fails on vulnerable version | Dev + supply chain |
| Mutable image tag | Pin digest + signature/provenance policy | Signed approved digest deploys | Unsigned/untrusted digest denied | Platform |
| Container runs root/broad capabilities | Non-root + drop ALL + APE false + seccomp | App runs under restricted UID | Privileged/root-only fixture denied by PSA/admission | SRE |
| Allow-all egress | NetworkPolicy/CNI egress allowlist | Required endpoints accessible | Unknown external endpoint blocked | NetSec |
| Over-privileged ServiceAccount | RBAC least privilege, automount off when unneeded | Authorized API works | Forbidden secret/API operation denied | Platform/IAM |
| Exposed static credential | Rotation + short-lived workload identity | New credential works | Old credential rejected | Identity |
| Runtime shell detected late | Falco/EDR rule + SIEM correlation | Benign shell test generates event | Normal startup doesn't page unnecessarily | SecOps |
| CI exemption has no expiry | Policy-as-code review + TTL/owner | Approved scoped exception works | Expired/other namespaces denied | DevSecOps |
| DB restore lacked rehearsal | Clean backup verification + PITR test | Sample restore/data integrity PASS | Corrupt/old snapshot rejected | DBA |

**Difference between functional tests and control tests:** a positive `HTTP 200` test does not prove input command injection is blocked. A negative test using dummy input strings controlled by an app test harness can prove no child process spawns; never run exploit payloads on production.

### 39.1. Effective CAPAs Must Link to Artifacts

Every action requires: ticket ID, finding/evidence, control owner, target state, due date, dependencies, code/policy PR, test case IDs, staging results, production rollout status, independent verifier, and periodic reassessment. Closing an action without a **verified outcome** invites the risk back.

## 40. Updating Detection After Fixing the Root Cause

Post-RCA, convert each observed step into testable logic:

- Image/workload process baseline: parent/child, exe path, executable layer, UID, and image digest.
- Kubernetes audit: `pods/exec`, `pods/attach`, ephemeral debug, Deployment/Secret/RBAC changes.
- Runtime: Falco/eBPF/EDR process execution, new executable/write/chmod, network connect, host/runtime socket access.
- Network: external destination allowlist, DNS anomalies, policy deny telemetry, cloud/proxy flows.
- Identity: unusual ServiceAccount/AD/cloud IAM usage and post-rotation old credential attempts.
- Registry/CI: unsigned digests, provenance mismatches, tampered build runners, unexpected push/deploy principals.
- Data: unauthorized writes/deletes, integrity checks, DLP/data access.
- Node: privileged/HostProcess Pods, kernel/CRI advisories, sensor outages/dropped events.

**Do not make every shell CRITICAL.** Shells in CI/debug/entrypoints can be legitimate; detectors need parent/container/workload/time context and owner/expiry-bound suppressions, never muting an entire production namespace. Always test detection coverage when upgrading Falco/EDR/CRI/kernel.

### 40.1. Negative Detection Cases

| Case | Expected |
| --- | --- |
| Normal approved startup shell | Does not page high-severity, still logs audit if needed |
| New shell in API outside baseline | Fires process event/rule if sensor healthy |
| Downloader fetching lab localhost text file | Detector logs event per scope, does not mislabel as malware |
| App downloads via API without spawning curl/wget | Network/file telemetry still observable |
| Sensor disconnected or heavy event drops | Reports **coverage degraded**, not “no incidents” |
| Old token used post-revocation | IAM/DB logs record denial/alert |
| Unsigned image deployed in enforced test namespace | Admission denies with exact reason |

When a test lacks a sensor or backend visibility, record NOT_RUN; when logs are lost or drivers fail, record INCONCLUSIVE rather than reporting PASS.

## 41. Blameless Postmortems and Lessons Learned

A post-incident review should focus on control mechanics, timeline, and improvable decisions, not simply “who messed up.”

### 41.1. Meeting Structure

1. Revisit confirmed impact, customer scope, and duration.
2. Walk the timeline from hashed evidence, distinguishing event/ingest/analysis times.
3. Explain the causal graph: trigger, exploit path, blast radius, detection/response gaps.
4. Reconstruct containment/preservation/recovery decisions, highlighting real trade-offs.
5. Note what worked well (RBAC, policies, backups, telemetry, escalation).
6. Note what slowed response or led to data loss/false confidence.
7. Agree on CAPAs by risk rank, owner/due date, test gates, and verifier.
8. Update runbooks/CI/infrastructure-as-code and schedule the next drill.
9. Verify privacy/legal/regulatory notification requirements per policy if applicable.
10. Track all open actions in periodic reviews; never mark them “closed” just because the meeting ended.

**Blameless does not mean unaccountable.** Each action still requires an owner and deadline; systemic causes must be stated as testable conditions rather than generic apologies.


## 42. Measuring Response and Recovery Quality

Metrics should drive improvement decisions, not just make dashboards look good:

| Metric | Meaning | What to Avoid |
| --- | --- | --- |
| Time to detect | From event time to recorded alert | Confusing event time with ingestion time |
| Time to triage | From alert to scope/priority assessment | Never penalize investigators for accurately reporting UNKNOWN |
| Time to contain | From decision to actual effective containment | Creating a NetworkPolicy object ≠ CNI blocked traffic |
| Time to recover service | From outage to functional/SLO restoration | Never equate with security closure |
| Time to restore trust | From event to verified image/node/identity/data | Never define via Pod Running |
| Evidence coverage | Share of cases with complete Pod UID/container ID/log/audit/hash | Never count “file exists” as quality evidence |
| Root cause confidence | Hypotheses verified vs. probable vs. unknown | Never force 100% certainty on every incident |
| Credential revocation lag | When the issuer confirmed old credentials blocked | Never use Kubernetes Secret patch time |
| Control validation coverage | Positive/negative tests across OS/runtime/node | Never count NOT_RUN as PASS |
| CAPA completion | Actions with verified outcomes completed on time | Never close merely because PR merged |
| Recurrence rate | Same failure mode recurring post-fix | Never conclude 0 if sensors lost coverage |
| Sensor healthy/dropped events | Ability to see attacks / avoid false negatives | Never treat “0 alerts” as a safe system |

Never impose a universal minute-based SLO across all environments; organizations select targets based on criticality, dependencies, regulatory obligations, and operational capacity. Review metrics skewed by missing data/dropped events.

## 43. Communications and Assessing Customer Impact

Incident handling must be accurate and synchronized without exposing sensitive data:

- **Internal engineering:** incident ID, known/unknown status, affected services, UTC timeline, owners, next actions, and blockers.
- **Business/customer stakeholders:** verified impact, mitigations, recovery state, and next steps — never assert a data breach without evidence.
- **Legal/privacy/compliance:** notification obligations depend on laws, contracts, data regions, and data types; consult authorized teams rather than inferring legal deadlines from a generic template.
- **Security leadership:** root cause hypothesis/confidence, blast radius, residual risk, decisions needing approval.
- **Platform/supply-chain teams:** affected image digests, registries, CI identities, node pools, and policy changes over restricted channels.
- **Postmortem:** evidence-backed facts, timeline, trade-offs, measurable CAPAs, no raw Secrets/PII.

### 43.1. Recovery Status Should Use Two Separate Labels

```text
SERVICE_RECOVERY:
  UNAVAILABLE | DEGRADED | CANARY | AVAILABLE | VERIFIED

SECURITY_CONFIDENCE:
  INVESTIGATING | CONTAINED | ERADICATION_IN_PROGRESS |
  CONTROLS_VALIDATED | RESIDUAL_RISK_ACCEPTED | CLOSED
```

For example, **SERVICE_RECOVERY=AVAILABLE** paired with **SECURITY_CONFIDENCE=INVESTIGATING** is valid and should be stated explicitly. Never “close an incident” simply because the API returns HTTP 200 again.

## 44. Troubleshooting: Why Is Recovery Not Yet Considered Successful?

| Symptom | Likely Cause | Correct Action |
| --- | --- | --- |
| Pod Running but NotReady | Readiness config, missing marker/dependency | Inspect Pod status, readiness condition, app logs |
| Deployment rollout timeout | New Pods not Ready, admission, quota, image pull | Deployment conditions/Events, ReplicaSet status |
| Rollout status PASS but 5xx rising | Overly simple readiness, downstream/DB error | Canary requests, metrics/traces, check dependencies |
| PSS policy rejects canary | Flawed Linux security baseline in manifest | Read server dry-run message; do not weaken Restricted |
| New credential not working | Consumer didn't reload, wrong issuer scope, cache | Identity logs/rollout, controlled rotation |
| Old token still queries DB | Revoke not applied / dual-validity still open | Issuer validation, audit old credential |
| Valid image signature but still RCE | Code bug, dependency CVE, compromised signing key | AppSec reproduction, provenance/key trust review |
| `kubectl rollout undo` brings back old bug | Old revision was vulnerable/broken | Review revision security; do not blindly undo |
| Controller recreates vulnerable Pod | Declarative GitOps/Deployment state unfixed | Fix declarative source/registry gate |
| Negative NetworkPolicy test still connects | CNI doesn't enforce/wrong scope/existing connection | Check CNI support, flow logs, test new TCP |
| Zero Falco alerts post-rollout | Node sensor missing/disabled/dropping events | Coverage metrics, benign process event test |
| Event logs empty | Unconfigured retention/rotation/audit policy | Query central backend, record UNKNOWN |
| Before/after Pod UID identical in report | Object mix-up from picking Pod name/label | Re-check `metadata.uid` and `containerID` |
| Restored PVC contains corrupt data | Infected backup or only crash-consistent | DBA PITR/data integrity verification |
| Stateful workloads get duplicate jobs | Queue offsets/at-least-once retries | Deduplication, replay reconciliation |
| HPA changes replicas unexpectedly | Autoscaler override/manual scaling conflict | Check HPA status/metrics/target ownership |
| PDB didn't prevent direct Pod deletion | PDB covers Eviction API, not all operations | Review disruption design/runbook |
| Forensic hash mismatch | Evidence modified/partial transfer | Reacquire with revision; never overwrite originals |
| Node still suspected compromised | Host/CRI/identity trust not re-established | Node forensics/reprovision, clean pool |
| “Completed” CAPA still recurs | Test gate failed to test the failure path | Add reproduction/negative regression and verifier |

## 45. Checklist Before Declaring Recovery Complete

### Cause and Scope Verification

- [ ] Incident ID, UTC timeline, owners, and raw evidence references exist.
- [ ] Pod UID, container ID, image digest, node, and owner controller are accurately recorded.
- [ ] RCA distinguishes OBSERVED, CORROBORATED, PROBABLE, UNKNOWN.
- [ ] Trigger/execution path, blast radius, and detection gaps are analyzed separately.
- [ ] Pre/post-evidence containment rationale is documented without losing investigative traces.
- [ ] Affected users/data/tenants and residual uncertainty are assessed.

### Trusted Recovery

- [ ] Image/source/builder/provenance and signature/digest verified.
- [ ] Relevant dependency/base image CVEs patched or covered by time-bound risk acceptance.
- [ ] Node/CRI/kernel trust re-established if host compromise was suspected.
- [ ] Old credentials revoked/rotated at issuer and denial verified.
- [ ] PVC/DB/backup consistency verified, not just snapshot Ready.
- [ ] Admission/RBAC/PSA/NetworkPolicy/Secret scopes match required baseline.
- [ ] Rollback target is a clean source; compromised revisions cannot be reintroduced.
- [ ] GitOps/CI declarative source matches live cluster state.

### Functional and Security Validation

- [ ] Startup/readiness/liveness probes have proper semantics.
- [ ] API contract, e2e transactions, errors/latency, dependent services, and SLOs pass.
- [ ] Canary followed by progressive rollout per approval, with guardrails and abort/rollback procedures.
- [ ] Negative PSS/admission/authz/egress tests fail **for the right reason**.
- [ ] Process/file/network/kube audit sensors active, event drops within budget.
- [ ] No recurring IOCs observed during the defined observation window.
- [ ] No Secret/PII leaked in logs/evidence/tickets/alerts.
- [ ] NOT_RUN/INCONCLUSIVE results have owners and are never labeled PASS.

### Post-Incident Improvements

- [ ] CAPAs have tickets, findings, owners, due dates, and test oracles.
- [ ] CI/CD image, SBOM/signature, admission, runtime rules, and runbooks updated.
- [ ] Exception expirations, RBAC/IAM scopes, and business continuity plans reviewed.
- [ ] Blameless postmortem, stakeholder updates, and legal/privacy reviews completed where needed.
- [ ] Evidence originals archived encrypted/restricted per retention/legal hold.
- [ ] Incident commander signed off service recovery and security closure separately.

## 46. Self-Test Questions

1. Why are Pod `Running` or HTTP 200 insufficient to prove eradication?
2. How do you distinguish trigger, proximate cause, underlying cause, and contributing factor?
3. Why does a CVE in an image not automatically prove it was exploited?
4. Why does the absence of `pods/exec` audit not rule out app RCE?
5. Which keys are needed to correlate process, Pod, and image across a rollout?
6. How do event, collection, ingestion, and analysis times differ?
7. During active exfiltration, can containment precede full acquisition?
8. Why is `kubectl cordon` insufficient to isolate a running Pod?
9. Why can `kubectl rollout undo` cause reinfection?
10. Why doesn't PDB protect against every Pod deletion and rollout?
11. What is needed to trust that a new image digest is actually clean?
12. Can a signature be trusted if the signing key or builder was compromised?
13. Why doesn't deleting a Secret/Pod revoke a copied credential?
14. When must node/CRI and co-located Pods be included in the blast radius?
15. Does a CSI VolumeSnapshot `ReadyToUse` guarantee database application consistency?
16. Can positive HTTP/health tests replace negative security tests?
17. Once a NetworkPolicy YAML is applied, what additional evidence is needed?
18. Why might “0 alerts” from a sensor indicate a coverage gap?
19. In the Docker lab, what does exit 42 demonstrate and what does it not?
20. In the Kubernetes lab, why is the Pod Running yet NotReady?
21. Why save Pod UID/logs before setting env `APP_MODE=healthy`?
22. After rollout, should the new Pod UID match the old Pod?
23. Why do we avoid running `rollout undo` in this lab?
24. If a negative PSS dry-run returns Forbidden due to RBAC, did the test pass?
25. Is a CAPA sufficient if it only says “remind developers to be more careful”?
26. If RCA is still uncertain while a critical service is down, can constrained clean recovery proceed?
27. Should “service restored” and “security closed” be reported under the same label?
28. Why must runtime detection be tested against both legitimate startup shells and anomalous shells?
29. When customer data has been tampered with, what backup checks matter more than just restarting Pods?
30. What needs tracking next after closing the postmortem?

**Summary answers:** (1) availability does not prove vulnerability/token/node trust was resolved; (2) triggering event, direct mechanism, underlying defect, and risk-amplifying factor; (3) needs reproduction/path evidence; (4) app spawns shells without using the API; (5) Pod UID/container ID/image digest/node/time; (6) source/collector/ingest/analyst clocks; (7) yes, under a documented IR decision; (8) only blocks new scheduling; (9) old revision may still be vulnerable; (10) PDB only limits matching voluntary evictions; (11) source/builder/signature/provenance/patch/tests; (12) no, trust roots must be re-established; (13) must revoke at issuer; (14) whenever host/runtime boundaries show signs of compromise; (15) no; (16) no; (17) allowed+denied connectivity and dataplane evidence; (18) missing sensor/driver/drops; (19) config mismatch in demo, does not prove a security incident; (20) readiness marker was not created; (21) old Pod may be deleted by controller; (22) no, normally different; (23) reintroduces broken config; (24) no, INCONCLUSIVE; (25) no, needs control+owner+test; (26) yes, with approval/compensating controls; (27) no; (28) reduces false positives while preserving coverage; (29) integrity/transaction/PITR checks; (30) verified CAPAs, lessons learned, and anti-recurrence tests.

## 47. Official References and Version Limitations

Consult documentation specific to your Kubernetes, Docker, CNI, registry, cloud provider versions, and organizational policies:

- [NIST SP 800-61 Rev. 3 (2025) — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Detect/Respond/Recover integrated with NIST CSF 2.0 and improvement.
- [NIST SP 800-184 — Guide for Cybersecurity Event Recovery](https://csrc.nist.gov/pubs/sp/800/184/final) — planning and evaluating recovery.
- [NIST SP 800-86 — Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final) — evidence/forensic workflows.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, pause/resume, revisions, and conditions.
- [Kubernetes — Rolling Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — rollout status, strategy, and canary basics.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness, status, and container restarts.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — probe semantics.
- [Kubernetes — Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary/involuntary disruptions, PDB limits.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit events, policy/backends.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/ingress policy semantics.
- [Kubernetes — Volumes & Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC/storage lifecycle.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshot requirements.
- [Kubernetes — Configuring a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, capabilities, seccomp, APE.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — container metadata/state.
- [Docker — Container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — stdout/stderr and driver considerations.
- [Docker — Container diff](https://docs.docker.com/reference/cli/docker/container/diff/) — writable layer path changes.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/) — writable layers and volumes.
- [Falco documentation](https://falco.org/docs/) — runtime process/file/network detection.
- [SLSA Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/) — build provenance model and supply-chain controls.

**Academic and operational limitations:** the Docker/Kubernetes commands in the labs are instructional and **have not been run** on real hosts/clusters; BusyBox tags/namespaces/URLs are examples that must be replaced with verified versions, image digests, and environments. NIST SP 800-61 Rev. 3 was finalized in April 2025, superseding Rev. 2; do not treat older documents as the latest revision.

## 48. Key Takeaways

**Root cause analysis, service recovery, and updating defenses form a closed loop.** RCA must separate observed facts from hypotheses and explain triggers, execution paths, blast radius, and detection gaps. Recovery must rebuild from trusted images/nodes/data/identities rather than simply creating new Pods or rolling back to old revisions; it must validate service health **alongside** image provenance, RBAC, Secret revocation, egress enforcement, runtime telemetry, and data integrity using both positive and negative tests. After an incident, every finding should become a CAPA with an owner, deadline, and effectiveness evidence, while UNKNOWN gaps remain explicitly documented. Only consider an incident closed when residual risks have been evaluated and accepted, the faulty behavior no longer recurs in appropriate tests, and runbooks/CI/detections have been improved.
