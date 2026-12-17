# Preparing Permissions, Tools, and Investigation Procedures

When Falco detects an unexpected shell in a container, a legitimately signed image suddenly connects to an unknown destination, or a Pod uses an overly broad ServiceAccount, the first question should not be "which command deletes the Pod right now?". An organization needs **the right people with appropriate permissions, trustworthy tools, sufficient evidence sources to determine scope, and a decision-making process**. If responders wait until an incident occurs to request permissions, locate logs, or download unverified debugging utilities, evidence is easily lost, production operations can be disrupted, and the investigation itself can increase risk.

The lesson **"Preparing Permissions, Tools, and Investigation Procedures"** belongs to the **Incident Response** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Learners connect the container security layers covered earlier—build, CVE scanning, SBOM, image signing, registry, secrets, Pod Security, RBAC, workload identity, network, and runtime monitoring—into practical **forensic readiness** and **incident response (IR)** capabilities for Docker/Kubernetes.

> **Foundational mindset:** Having read access does not mean the read data may be exported anywhere; having `kubectl exec` or `kubectl debug` permissions does not mean those actions are safe for the scene. Permissions, purpose, duration, evidence storage channels, and approvers must be defined **before an incident**.

## Learning Objectives

After this lesson, you can:

1. Define IR scope for images/containers/Pods/nodes/registries/identities, distinguishing technical events from confirmed incidents.
2. Prepare on-call roles, backup communication methods, responsibility matrices, priority levels, and escalation criteria.
3. Design **least-privilege RBAC** for initial investigation, separating metadata collection, log viewing, Secret access, `pods/exec`, `pods/ephemeralcontainers`, and isolation permissions.
4. Prepare version-pinned, provenance-verified Docker/Kubernetes/CRI/telemetry tools with proper usage authorization; distinguish **read-only** commands from **scene-altering** commands.
5. Catalog evidence, prioritize by volatility, UTC timestamps, image digests, Pod UID/container IDs, nodes, clusters, and audit correlation.
6. Preserve integrity using hashes/manifests, access controls, and **chain of custody**, understanding the limits of local files, logs, timestamps, and snapshots.
7. Execute safe labs: read-only Kubernetes permission audits, collecting traces from a **synthetic** Docker container, and tabletop decision-making drills using mock logs.
8. Write readiness checklists, PASS/FAIL/INCONCLUSIVE criteria, approved containment runbooks, and recovery/revalidation plans.

## 1. Scope: A "Container Incident" Spans Multiple Layers

A container security incident is not merely a running malicious process. It can originate in the supply chain, identity, runtime configuration, or cluster infrastructure.

| Target | Example signals | Evidence typically needed | Coordinating owners |
| --- | --- | --- | --- |
| Source/build | Unknown dependency, out-of-process pipeline build, secret in artifact | Commits, build logs, builder identity, SBOM, provenance | App/CI/Supply chain |
| Image/registry | Image digest wrong signer, tag altered, pull from unapproved registry | Digest, registry audit, signatures, promotion approvals | Release/registry admin |
| Container runtime | Shell, unusual process tree, sensitive file writes, socket access | Falco/EDR events, container ID, image ID, host/node telemetry | SOC/Platform |
| Kubernetes API | Unusual `pods/exec`, new RoleBinding, privileged Pod | Audit events, Kubernetes object metadata, actor/verb/time | Cluster admin/IAM |
| Workload identity | Indicators of ServiceAccount token/cloud identity misuse | Audit, federation logs, IAM policies, token issuance metadata | IAM/Cloud security |
| Network/data | Unusual egress, suspicious DNS, traffic to sensitive data | CNI flow/DNS/proxy logs, cloud access logs | Network/Data owner |
| Node/host | Runtime socket/host mount accessed, kernel abnormality | Node/EDR logs, cloud instance records, forensic image per procedure | Platform/Endpoint IR |
| Operational policy | Falco sensor loses coverage, admission webhook disabled | Config change/audit, GitOps history, rule versions | Platform security |

**Investigate using immutable identifiers** whenever possible: image **digest** instead of tag, Pod **UID** instead of Pod name alone, full container **ID** instead of short name, cluster identity instead of context alias alone. Pods can be recreated by controllers with the same logical name; image tags can point to new digests; container restarts create different IDs.

### 1.1 Defense and Investigation Model

```mermaid
flowchart LR
  A["Detection: Falco/SIEM/cloud alert"] --> B["Triage: confirm source + scope"]
  B --> C["Forensic capture: metadata + audit + logs"]
  C --> D{"Ongoing risk?"}
  D -- "Yes" --> E["Approved containment"]
  D -- "Unclear" --> F["Collect minimally invasive additional evidence"]
  F --> D
  E --> G["Eradication + restore trusted artifacts"]
  G --> H["Verification + monitoring + lessons learned"]
  I["Govern/Prepare: permissions, tools, playbooks"] -.-> B
  I -.-> C
  I -.-> E
```

This is a reference workflow; there is **no** rigid order requiring "collect everything before isolating." When credentials are actively being exploited or data is being exfiltrated, containment may need to occur immediately after preserving feasible evidence, as decided by the incident commander based on impact. Avoid letting an incident continue merely waiting for a "perfect forensic image."

### 1.2 Alignment with NIST SP 800-61 Rev. 3

**NIST SP 800-61 Revision 3 (issued April 2025)** aligns incident response capabilities with **Cybersecurity Framework (CSF) 2.0**: Govern, Identify, and Protect establish readiness, while Detect, Respond, and Recover handle incidents as they arise, with continuous improvement and governance coordination. When teaching the sequence "prepare → detect/analyze → contain/eradicate → recover → lessons learned," treat it as an **easy-to-remember operational runbook**, not the sole official lifecycle diagram of Rev. 3.

Preparedness capabilities especially critical in containers:

- **High volatility:** Pods get rescheduled, container writable layers/log buffers vanish, event TTLs expire, node autoscalers terminate VMs.
- **Multiple trust points:** kube-apiserver, CRI, CNI, identity providers, registries, CI/GitOps, and cloud logs do not reside in a single system.
- **High-impact privileges:** root on node, Docker socket, `kubectl debug node`, reading Secrets, modifying RBAC/admission, and deleting Pods each carry independent risks.
- **Recoverability:** images can be rebuilt from trusted digests; however, if the CI source, signer, or ServiceAccount was compromised, simply restarting Pods will not solve the root cause.

## 2. Defining "Investigation Readiness"

A team is considered **IR-ready** not because it has a long list of `kubectl` commands. The team must demonstrate:

1. **Primary and backup owners** on rotation, with out-of-band communication channels in case primary systems fail.
2. **Minimum read permissions** already provisioned and tested; elevated permissions use JIT/break-glass with approval.
3. **Version-pinned and provenance-verified toolkits** compatible with running OS, Kubernetes/CRI, and cloud/providers.
4. **Logs/telemetry retained for sufficient duration**, synchronized to UTC, and accessible during incidents.
5. **Private, tamper-resistant evidence storage with integrity controls**, access control, retention, and legal hold where applicable.
6. **Methods to identify, scope, and select containment** without confusing staging/production or accidentally destroying evidence.
7. **Periodic drills** proving permissions, pipelines, evidence capture, and coordination actually work.

| Status | Interpretation |
| --- | --- |
| **READY** | Necessary steps rehearsed, evidence retrieved within proper scope and account |
| **GAP** | Missing permissions, lost log source, clock skew, missing owner, or no recovery path |
| **INCONCLUSIVE** | Unable to test because environment forbids it or lacks data; do not self-assign PASS |
| **NOT APPLICABLE** | Technology not used; document reason, e.g., cluster does not run Docker Engine |

## 3. Roles, Communications, and Decision Authority

### 3.1 Sample RACI Matrix

| Task | Incident commander | SOC/IR | Platform/SRE | App owner | IAM/Cloud | Legal/Data |
| --- | --- | --- | --- | --- | --- | --- |
| Classify severity, decide strategy and timeline | **A** | R | C | C | C | C |
| Confirm alert and correlation | C | **R/A** | C | C | C | I |
| Collect Kubernetes/CRI/node evidence | I | A | **R** | C | C | I |
| Confirm image digest, source/provenance | I | A | C | **R** | C | I |
| Revoke at-risk cloud/workload identity | A | C | C | C | **R** | I |
| Isolate Pod/namespace/node or modify network policy | **A** | C | **R** | C | C | I |
| Assess data breach, legal hold, and notification | C | C | I | C | C | **R/A** |
| Restore service and verify controls | **A** | C | **R** | **R** | C | I |
| Chain of custody / evidence control | A | **R** | C | I | I | C |

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. RACI must be tailored to the organization; one person may hold multiple roles, but no single individual should self-approve every high-risk step.

### 3.2 Information to Prepare in the IR Directory

- On-call primary/backup, incident commander, security approver, and cluster/cloud administrators.
- Managed chat/war-room channels, out-of-band contacts, and fallback procedures when SSO or internal networks are unavailable.
- Emergency access keys/groups, JIT access granters, and post-incident token revocation procedures.
- Directory/groups owning clusters, namespaces, ServiceAccounts, registries, cloud accounts, and data owners.
- A **sensitive evidence channel** separate from status update channels; never share tokens/raw logs in broad chat.
- Criteria for contacting legal/privacy/compliance when user data or reporting obligations may be involved.

### 3.3 Brief Incident Kickoff Template

```text
INCIDENT_ID: IR-YYYY-NNN (synthetic)
SEVERITY: SEV-? (unverified)
DETECTED_AT_UTC: 2026-12-14T08:00:00Z (example)
CLUSTER/ACCOUNT: record verified ID, not alias alone
INITIAL_SCOPE: namespace, Pod UID, node, image digest, indicator
CURRENT_IMPACT: confirmed / suspected / unknown, user impact
INCIDENT_COMMANDER: official role/contact
EVIDENCE_CUSTODIAN: role/contact
APPROVED_ACTIONS: read-only triage; containment only with approval
NEXT_CHECKPOINT: update cadence based on severity
```

Do not use a fake incident ID as an active ticket and never attach credential data to description fields. Timestamps must include UTC timezone—do not write "this morning" in evidence.

## 4. Permission Matrix: Prepare in Advance Without Over-Privileging

### 4.1 Separate Read-Only Investigation from State-Changing Operations

| Permission/action | Nature | Suggested IR policy |
| --- | --- | --- |
| `get/list pods`, `get events` in assigned namespace | Read metadata; can still contain sensitive data if spec misconfigured | Grant permanently to investigation group per namespace/cluster group |
| `get/list deployments,replicasets` | Read controller metadata and templates | Grant if investigation needs owner tracing; restrict scope |
| `get pods/log` | Read application logs; may contain tokens/PII | Grant need-to-know, JIT, or separate role |
| `get secrets` / `list secrets` | `get` can read Secret values (base64, unencrypted content) | **Do not** grant by default; separate procedure, ultra-narrow access |
| `create pods/exec` | Execute processes inside container | Active operation, alters process state; JIT + audit |
| `update/patch pods/ephemeralcontainers` | Add debug container to running Pod | JIT + admission/PSA review; debug container may not be removable once added |
| `create pods` with hostPath/privileged | Can touch node/host/runtime | Not part of read-only IR permissions; separate escalation path |
| `delete pods`, `patch deployments/scale` | Alters availability and can destroy evidence | Containment/recovery approval; never grant to observers |
| `update rolebindings/clusterroles`, `impersonate` | Can escalate API permissions | Absent from default investigation roles |
| `update validatingwebhookconfigurations` / PSA policy | Alters cluster security mechanisms | Platform/security admin only via change/incident process |
| Docker daemon/socket access | Administers containers/volumes/mounts per Engine privileges | High privilege; grant only for specific host/context and restrict users |
| Root/SSH onto node | Can read multi-workload data and alter kernel/logs | Break-glass, logged forensic access |
| Cloud IAM/KMS/registry admin | Revokes credentials, accesses very broad logs/policies | Separate roles and require approval |

`kubectl debug` is not a "view-only" command. Per Kubernetes, adding an ephemeral container requires permissions on **`pods/ephemeralcontainers`** and modifies the Pod structure; node debugging can create a Pod with host namespaces/mounts and carries host risks. Do not run these commands in read-only labs.

### 4.2 Example Read-Only Role in a Single Namespace — For Security Review

This example is for a **platform admin** to apply after review. **Do not run `kubectl apply` in a read-only lab.** Namespace `payments-staging` and group `ir-observers` are synthetic names; OIDC groups must be configured in the real identity provider.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ir-metadata-reader
  namespace: payments-staging
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets", "daemonsets", "statefulsets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["events.k8s.io"]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: ir-metadata-reader-binding
  namespace: payments-staging
subjects:
  - kind: Group
    name: ir-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: ir-metadata-reader
  apiGroup: rbac.authorization.k8s.io
```

**Intentional limitations:** The Role **does not** allow `get secrets`, `pods/log`, `pods/exec`, `pods/ephemeralcontainers`, modifying Pods, editing RBAC, or touching nodes. `get pods` can still return inline environment values if an application is misconfigured; therefore, readers must be trained on evidence protection and export only **necessary metadata fields**.

To view logs, consider granting a separate role with `resources: ["pods/log"]` and verb `get`, tied to a ticket/TTL. Do not add `secrets` merely to investigate a ServiceAccount: prioritize auditing **metadata/permissions/token issuance** and contacting the IAM owner.

### 4.3 JIT, Break-Glass, and Safeguarding Elevated Privileges

- **JIT access:** short duration, specific cluster/namespace/resource scope, tied to a ticket and requester.
- **Break-glass:** used when normal channels fail; emergency credentials/identities must be vaulted, monitored, MFA-protected where possible, logged upon activation, and revoked/post-audited.
- **Separation of duties:** the person executing containment commands should not grant themselves `cluster-admin` and self-approve policy changes.
- **Audit:** log RoleBinding grants/revocations, cloud IAM changes, impersonation if used, and all `exec/debug` calls with actor/time.
- **Periodic review:** review IR permissions after personnel changes, new clusters, API/Pod Security updates, or log retention changes.

**Emergency permissions must be prepared in advance, not granted broadly in advance.** An IR team can hold a standing read-only role; dangerous operations are unlocked only for specific situations/approvals.

## 5. Tools: Ready, Provenance-Verified, and Used at the Right Layer

### 5.1 Minimum Toolkit

| Layer | Tools/sources | Pre-incident preparation |
| --- | --- | --- |
| Kubernetes API | `kubectl`, API discovery, `kubectl auth can-i` | Correct context, CA/OIDC auth, compatible client version |
| Kubernetes workload | Pod metadata, events, authorized `kubectl logs` | Namespace owner, log retention, awareness of `--previous` limits |
| Kubernetes audit | API audit backend, cloud control-plane logs | Audit policy covering `pods/exec`, RBAC changes, secrets read metadata; retention |
| Docker Engine | `docker context`, `docker ps`, `docker inspect --format`, `docker events` | Distinguish local/remote Engine, avoid dumping Env/secrets |
| Node/CRI | `crictl`, journald, runtime/OS logs, EDR | Platform/node forensic team only, standardized tools |
| Network | CNI flows, DNS/proxy/firewall logs, cloud VPC flow | Clock sync, store destination, scope, and retention |
| Runtime alerts | Falco/eBPF/EDR/SIEM | Node coverage, sensor health, field provenance, alert ID |
| Supply chain | Registry audit, image signatures, SBOM, SLSA/provenance | Trust roots, digest, signer, pipeline build ID |
| Identity | Cloud IAM, OIDC, service account federation, Vault/KMS logs | Owner to revoke tokens/roles, do not copy secret values |
| Evidence integrity | SHA-256, controlled artifact repository, timestamped manifest | Data protection, uploader permissions, chain of custody |

**Do not** arbitrarily download `kubectl`, `crictl`, eBPF binaries, or "forensic tools" from unknown sources during an incident. Toolkits must have pinned versions/digests, verified signatures/checksums where available, internal repositories, and prior testing in staging. Do not install privileged debug agents just to "look quickly" without approval.

### 5.2 Context Verification Is a Mandatory Safety Gate

```bash
# Read-only; run on an authorized investigation machine.
kubectl config current-context
kubectl version --client

docker context show
docker context ls
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
```

**Note:** Run Docker commands only if the host has an authorized Docker Engine; a machine running containerd/CRI-O may have no Docker daemon. Docker context and Kubernetes context are **independent**; `kubectl` pointing to the right cluster does not prove `docker` points to the right Engine. `docker version` may error if the daemon is stopped or permissions are lacking: record `INCONCLUSIVE`, and do not switch context to production.

### 5.3 Collection Tools Should Not Alter the Scene

Prefer **existing APIs/telemetry** over SSHing into nodes or running `kubectl exec` into suspect containers. When capturing process/memory/disk is truly required:

1. Incident commander approves the purpose and level of intrusiveness.
2. Select trusted tools with hashes/versions and pre-designed forensic access paths.
3. Record timestamp, actor, target, intended command, and impact on process/container/node.
4. Order collection by volatility and ongoing incident risk.
5. Separate raw evidence from analytical/redacted copies.

Do not treat `docker exec`, `kubectl debug`, `nsenter`, `chroot`, or scripts reading `/proc` as "read-only" just because the inner command looks like `ls`; launching a process itself changes runtime state and can affect telemetry.

## 6. Evidence Map: What Is Needed, Where It Lives, and When It Vanishes

### 6.1 Categorizing Evidence by Volatility

| Evidence source | Investigative value | Why volatile/hard to recover | Pre-incident preparation |
| --- | --- | --- | --- |
| Processes/sockets/state in running container | What is running and where it connects | Container restart/exit; RAM data vanishes | Runtime sensor/EDR, approved node evidence service |
| Container writable layer & tmpfs | New/modified files, temporary artifacts, process traces | Container deleted/rescheduled; tmpfs lost on Pod termination | Approved snapshot or acquisition workflow |
| Pod/container IDs and runtime status | Links processes, controllers, images, and nodes | Pod UID/container ID changes across recreates | Automated inventory, control-plane event stream |
| Kubernetes Events | Scheduling, restarts, admission/eviction hints | Event TTL/aggregation; not a full audit log | Event export with appropriate retention |
| Container stdout/stderr | Application activity and errors at incident time | Log rotation, logging driver, buffer/collector outage | Centralized logs with privacy controls |
| Falco/EDR alerts | Runtime behavior, process, node/container context | Sensor missing on some nodes; event drops; retention | Health/coverage metrics, SIEM correlation |
| Kubernetes API audit | Actor/API verb/subresource/response | Depends on audit policy and provider | Audit policy for sensitive actions, stored in separate system |
| Network/DNS/cloud flow logs | Egress/lateral movement/remote endpoints | Logging disabled or high latency | CNI/VPC/proxy/DNS auditing and clock sync |
| IAM/KMS/registry audit | Credential use, image signing/pull/push, token issuance | Separate sources with distinct retention/permissions | IAM/registry owners and export workflows |
| CI/CD/SBOM/provenance | Supply-chain origin, build ID, digest | Artifacts pruned/registry retention expired | Artifact immutability, signing, attestation preservation |

**Time priority:** volatile sources should be considered early, but do not hastily dump RAM or attach privileged containers because of that. Those operations can capture user data/Secrets and impact nodes; they require owners, approvals, proper tools, and suitable storage.

### 6.2 Kubernetes Metadata Does Not Replace Kubernetes Audit

- `kubectl get pod` shows state **at read time**, not the history of who created/modified the Pod.
- `kubectl get events` is a set of operational events with TTLs and may lack actor/API request details.
- `kubectl logs` is application stdout/stderr if the logging pipeline still holds data—**not** a complete log of all syscalls.
- **API audit** records API requests matching the audit policy, potentially containing user/verb/URI/response; requires plans to protect sensitive fields and maintain retention.
- `Falco` can observe process events but typically **cannot** infer which user called the Kubernetes API; correlate with `pods/exec` audit via Pod UID/time.
- `registry tag` is not immutable; image digests and signature/provenance status are required.

**Example:** A Pod is recreated by a controller during a ReplicaSet rollout. Differences in Pod UID, container ID, and imageID between two observations may be normal behavior; concluding compromise requires checking Deployment revisions, GitOps approvals, events, audit, and runtime alerts.

### 6.3 Priority Order When the Response Window Is Short

1. **Create an incident record** with UTC detection time, alert ID, detection source, cluster/account, and responder.
2. **Validate target:** context → namespace → Pod UID → node → container ID → image digest; do not rely solely on Pod name.
3. **Protect centralized logs/telemetry** from rotation and retention expiry; perform scoped queries.
4. **Collect least-invasive information first:** metadata, conditions, events, owner revisions, audit pointers.
5. **Assess urgent containment need** when ongoing risk outweighs the benefit of further collection.
6. **Capture deeper state** (node/memory/writable layer/network) via an approved forensic toolchain.
7. **Verify hashes/chain of custody** and store originals in the evidence vault.

## 7. Preserving Integrity, Privacy, and Chain of Custody

### 7.1 A Hash Proves Integrity, Not Source Authenticity

SHA-256 can verify whether an evidence file **had any byte altered after hashing**. However, a hash by itself **does not** prove who collected it, the true collection time, where the data originated, or whether the data was altered before being written. Therefore, you need:

- Original files in a vault with access control and appropriate retention/immutability.
- A manifest containing logical source, cluster/account, Pod UID/container ID, collector, UTC timestamp, tool version, file size, and SHA-256.
- Analysis/redacted copies kept **separate** from raw copies; each copy has its own hash/label linking back to the original evidence.
- Handoff chain (who received, when, why, from whom, what action), plus evidence storage audit logs.
- Data redaction procedures and viewer access control; never post kubeconfigs, tokens, env dumps, or secret-bearing process argv into broad chat.
- Legal hold/retention per policy and applicable law when sensitive data is involved.

### 7.2 Sample Evidence Manifest — Synthetic Data, Not an Active Record

```yaml
incidentId: IR-DEMO-001
classification: TRAINING_SYNTHETIC
collectedAtUtc: "2026-12-14T09:00:00Z"
collector: "training-ir-observer"
source:
  platform: kubernetes
  cluster: demo-staging
  namespace: ir-demo
  podUid: "example-pod-uid-not-real"
  containerId: "example-container-id-not-real"
  imageDigest: "sha256:<verified-image-digest>"
  tool: "kubectl"
  toolVersion: "record-exact-version-here"
artifacts:
  - filename: pod-metadata-sanitized.txt
    sha256: "<sha256-of-exact-file-bytes>"
    bytes: 1024
    redaction: "names, token references and literal env values reviewed"
    originalEvidenceId: "EVIDENCE-ORIGINAL-ID"
custody:
  - actor: "training-ir-observer"
    action: "collected"
    atUtc: "2026-12-14T09:00:00Z"
storage: "approved-evidence-vault"
accessScope: "incident responders only"
```

The values above are an **illustrative template**; do not apply this YAML to a cluster. In real environments, manage `collector` via an identifiable identity, exact hashes/bytes, untampered UTC timestamps, and references to a governed evidence store.

### 7.3 Avoiding Unintentional Evidence Modification

| Operation | What can it do? | Rule |
| --- | --- | --- |
| `kubectl get` metadata | Reads current state, generates audit request; may expose inline env in spec | Fetch only required fields, do not dump everything |
| `kubectl logs` | Reads logs, may expose tokens/PII | Need-to-know, filter/redact, store raw evidence securely |
| `kubectl exec` | Spawns new process, can alter state/timeline | JIT, log action, do not use before triage |
| `kubectl debug` ephemeral | Adds container to Pod, alters Pod info; ephemeral containers cannot be removed once added | Approval/PSA, logging, approved image |
| `kubectl debug node` | Creates Pod with host namespaces and node mounts per profile | Privileged forensic escalation; do not use in labs |
| `kubectl delete pod` / `docker rm` | Can destroy volatile/layer/metadata evidence | Only approved containment and after forensic evaluation |
| Restart/rollout | Changes Pod/container IDs, obscures runtime state | Only after impact assessment/evidence preservation |
| Disk/memory snapshot | Can hold large amounts of sensitive data and impact system | Approved tool/permission/legal basis and dedicated storage |

**IR trade-off:** If leakage risk is ongoing, revoking tokens or isolating the network may take priority over a perfect snapshot. The incident commander records the decision/impact and rationale rather than delaying containment indefinitely.

## 8. Investigation Workflow from Alert to Decision

### 8.1 Classifying Evidence Status

| Provisional conclusion | When used | Next step |
| --- | --- | --- |
| `UNTRIAGED` | New alert, source/target unverified | Verify authenticity, event time, owner |
| `SUSPICIOUS` | Out-of-baseline behavior without proof of compromise | Scope, collect logs/audit, contact app owner |
| `BENIGN_AUTHORIZED` | Matches ticket/on-call, approved behavior with no other impact | Close per procedure, tune alert if needed |
| `CONFIRMED_INCIDENT` | Sufficient evidence per organizational criteria (e.g., unauthorized credential use) | Containment/IR escalation |
| `INCONCLUSIVE` | Missing logs/permissions/metadata, insufficient attribution | Record gaps and owner needed to assist |
| `FALSE_SIGNAL` | Tool/rule bug, duplicate data, or non-existent event | Fix detector, add regression test |

A `Falco: shell in container` alert is a **behavioral signal**, not self-sufficient proof of vulnerability exploitation. Conversely, having no Falco alert does not prove normality if the node lacks a sensor or events were dropped.

### 8.2 Five Questions Before Acting

1. **What?** Exactly what was observed, from which source, event ID, priority, and raw/sanitized link?
2. **Where?** Cluster/account, namespace, Pod UID, container ID, node, image digest?
3. **When?** UTC event time, ingestion time, permission/deploy change time, and clock skew?
4. **Who/why?** Kubernetes API caller, service account/cloud identity, approved ticket, process UID—these are **distinct**.
5. **What next?** Ongoing risk, potential data access, and whether containment could destroy evidence or disrupt service?

### 8.3 Decision Flowchart

```mermaid
flowchart TD
    A["Alert from trusted source?"] --> B{"Sufficient event source, ID, time?"}
    B -- "No" --> C["INCONCLUSIVE: restore telemetry"]
    B -- "Yes" --> D["Identify Pod UID, container ID, node, image digest"]
    D --> E{"Indicators of ongoing risk?"}
    E -- "Yes" --> F["Incident commander approves containment + logs risk tradeoff"]
    E -- "Unclear" --> G["Collect minimally invasive metadata + events + audit"]
    G --> H{"Matches approved change/behavior?"}
    H -- "Yes" --> I["BENIGN_AUTHORIZED + evidence"]
    H -- "No" --> J["SUSPICIOUS: expand investigation"]
    F --> K["Preserve feasible evidence + revoke identity"]
    J --> K
    K --> L["Remediate, restore, verify, review"]
```

### 8.4 What Must Be Recorded at Each Decision Point?

| Decision point | Record template |
| --- | --- |
| Alert intake | `alertId`, tool/rule version, source, confidence, raw location |
| Scope determination | Cluster ID, namespace, Pod UID, container ID, node, image digest |
| Impact confirmation | Asset/data class, traffic, IAM usage, user impact, unknowns |
| Containment approval | Proposer, approver, UTC time, action, rollback, impact |
| Collection | Tool/hash/version, collector, time, storage, custody |
| Closure/post-recovery | Root cause, remediation evidence, rotated keys, regression tests, lessons |

## 9. Kubernetes Permissions Must Be Checked Under the Current Identity

`kubectl auth can-i` checks **authorization at call time**; a `yes` answer does not guarantee the network/logging backend is available or that data may be publicly exported. `no` is not a sensor error, and `Forbidden`/API unavailable is **inconclusive**, not a verified `no`.

### 9.1 Basic RBAC Queries — Read-Only

```bash
kubectl config current-context
NS="ir-lab" # Replace with an existing namespace authorized for reading.

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods --subresource=log -n "$NS"
kubectl auth can-i create pods --subresource=exec -n "$NS"
kubectl auth can-i patch pods --subresource=ephemeralcontainers -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i delete pods -n "$NS"
```

**Target for a standard observer role:** `get/list pods/events=yes`; `pods/exec`, `pods/ephemeralcontainers`, `secrets`, `delete pods=no`. `pods/log` may be `no` for a standing role and `yes` via approved JIT. If all return `yes` because the current identity is cluster admin, **do not declare the role least-privilege**; flag it as a finding requiring review and account separation.

Do not use `--as=...` to impersonate another user/ServiceAccount unless authorized by the organization to test impersonation; the `impersonate` permission is itself a separate security surface.

### 9.2 Audit Points for Pods/ServiceAccounts

- Does the Pod spec have the expected `serviceAccountName` and `automountServiceAccountToken`?
- Are there role bindings granting `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, or `create pods`?
- Is there a ServiceAccount token volume projection? **Do not read the token**; only verify metadata and identity design.
- Does the Pod have `hostPID/hostNetwork`, `hostPath`, `privileged`, or runtime socket mounts?
- Is there cloud workload identity federation with overly broad trust policies or unusual group claims?
- Is the `kubectl` context/namespace mistaken, or is the caller identity not the proper on-call role?

Audits **require approval** and must avoid dumping `env.value` fields that may hold literal secrets in non-compliant manifests.

## 10. Initial Kubernetes Collection: Minimally Invasive and Bounded

### 10.1 Exact Object Identification

```bash
set -euo pipefail
kubectl config current-context

# Select an existing namespace and Pod within authorized scope.
NS="ir-lab"
POD="ir-synthetic-app"

kubectl get pod "$POD" -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'

kubectl get pod "$POD" -n "$NS" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
```

**Note:** `ir-lab`/`ir-synthetic-app` are **examples**, not existing namespaces/Pods. Use names provided by the lab owner. If the API returns `NotFound`, `Forbidden`, or the wrong context, **stop** and record `INCONCLUSIVE`; do not switch to production or create unassigned Pods.

### 10.2 Bounded Events and Operational History

```bash
# Read events related to the Pod in the authorized namespace.
kubectl get events -n "$NS" \
  --field-selector "involvedObject.name=$POD"

# Read controller metadata only if the role is authorized.
kubectl get deployments,replicasets -n "$NS" \
  -o custom-columns='KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'
```

`events` may have short TTLs and aggregation, and do not replace API audit; correlating events by object name can miss older events or recreated objects with changed UIDs. Absence of events **does not mean absence of impact**.

### 10.3 Logs Are Sensitive Evidence, Not Part of the Metadata Role

Only when authorized and with approval for log storage/handling:

```bash
# Illustrative commands only; DO NOT run on Pods containing real data
# without authorization, ticket, and redaction procedures.
kubectl logs -n "$NS" "$POD" \
  -c app --since=10m --tail=50 --timestamps

# If the container recently restarted, previous logs may or may not remain:
kubectl logs -n "$NS" "$POD" \
  -c app --previous --tail=50 --timestamps
```

**Do not** assume the container name is `app`. Verify the permitted container name, log destination, and retention first. `--previous` can only retrieve logs from the immediately preceding terminated instance if the runtime/kubelet still holds them; it cannot retrieve every historical container incarnation. Do not store raw logs in public folders or paste them into chat: logs may contain session IDs, tokens, PII, SQL params, or internal details.

### 10.4 When the API Is Insufficient, Who Escalates?

- `kubectl debug pod` adds an ephemeral container via a dedicated subresource; it **modifies the Pod**, requires `pods/ephemeralcontainers` + admission/PSA, and must be logged.
- `kubectl debug node` creates a debugging Pod on the node with privileges and host filesystem views per configuration; requires a node-level runbook, never run in the lab.
- `kubectl exec` spawns a new process, altering evidence/telemetry; requires approval and session recording if available.
- `crictl inspect`, `ctr`, `nsenter`, and host log tools require node/CRI privileges and can return sensitive data.

If elevated privileges are missing, **do not request cluster-admin yourself**; escalate a request to the platform IR owner stating objective, duration, target node/Pod, and impact level.

## 11. Docker Engine: Metadata, Logs, and Events Must Be Classified

A Docker Engine on a lab machine or standalone host differs from a cluster using containerd/CRI-O. If a Kubernetes workload runs on containerd, `docker ps` on that node may not see the Pod and must not be used to assert the Pod does not exist.

### 11.1 Inspection Commands on a Verified Engine

```bash
docker context show
docker context ls

# Select only columns valuable for initial investigation.
docker ps -a \
  --format 'ID={{.ID}} IMAGE={{.Image}} STATUS={{.Status}} NAME={{.Names}}'

# Commands below must use an authorized container ID.
docker container inspect --format \
  'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}} STARTED={{.State.StartedAt}} PRIVILEGED={{.HostConfig.Privileged}} NETWORK_MODE={{.HostConfig.NetworkMode}}' \
  IR_AUTHORIZED_CONTAINER_ID
```

These are **metadata read** commands, yet Engine access remains a high privilege. Do not dump full `docker inspect` output to chat or public tickets: the JSON structure can contain environment values, mounts, labels/paths, and sensitive details. `docker ps --no-trunc` can also reveal sensitive command lines.

### 11.2 Docker Events/Logs Are Not an Immutable Forensic Store

```bash
# Illustrative only; substitute authorized container ID and UTC window.
docker events \
  --since '2026-12-14T08:00:00Z' \
  --until '2026-12-14T08:05:00Z' \
  --filter 'type=container'

docker logs --timestamps --tail 50 \
  IR_AUTHORIZED_CONTAINER_ID
```

`docker events` provides Engine-retained events within a limited window, **not** complete persistent history; `docker logs` depends on logging drivers, rotation, and may vanish once a container is removed. For long-term retention, configure central logging/Engine event collection beforehand. Never deliberately generate suspicious activity on a real container to "see if an event fires."

### 11.3 Docker Operations Requiring Separate Approval

| Operation | Risk |
| --- | --- |
| `docker exec` | Spawns process inside container, alters state and telemetry |
| `docker stop/kill` | Stops workload, loses RAM/process state; may be needed for containment |
| `docker rm` / `docker system prune` | Deletes metadata, writable layer, or volumes; causes evidence loss |
| `docker cp` from suspect container | Copies payloads/Secrets, malicious file risk, protect storage location |
| `docker commit` | Creates an image from container state but is **not** a memory snapshot; may omit mount data and carries secret risks |
| Mounting Docker socket in a debug container | Grants Engine control at daemon privilege |
| Switching Docker context | Risks acting on the wrong remote/production Engine |

Do not use `docker commit` as a substitute for a verified forensic snapshot. It does not guarantee integrity of memory, volumes, host mounts, logs, or all runtime state.

## 12. Standardizing Evidence Quality Before Drills

### 12.1 From Signal to Verifiable Conclusion

| Step | Question | Example substantiated answer |
| --- | --- | --- |
| Alert intake | Are the log/alert source and timestamp authenticated? | Falco event ID ingested by SIEM, linked to original record |
| Identity | Is it the exact Pod/container/node? | Pod UID + container ID + node name match time window |
| Scope | Are other clusters/namespaces affected? | Queried audit/flow logs by identity, no spread observed; **full negative not yet concluded** |
| Threat hypothesis | How does this behavior deviate from baseline? | Shell outside debug window, no approved ticket |
| Evidence | Is there independent corroboration? | K8s audit `pods/exec` + runtime process event |
| Response | What action is approved? | Revoke token after confirming actor/impact, with rollback |
| Revalidation | Has the violation stopped and are controls working? | No more unauthorized IAM usage, trusted image digest, alerts monitored |

**Absence of evidence** is not proof that the system is safe. If a log source was not enabled or retention expired, record `NOT AVAILABLE / INCONCLUSIVE` and open a gap remediation item.

### 12.2 Timestamp and Timezone Conventions

- Use **UTC ISO 8601** when writing the incident timeline, e.g., `2026-12-14T09:30:00Z`.
- Distinguish `event_time`, `collector_time`, `ingestion_time`, and investigator collection time.
- Record clock offset/NTP health when comparing events across nodes, API server, cloud, and Docker hosts.
- Do not match by Pod name alone due to recreates/rollouts; also map Pod UID/container ID/image digest.
- Sort by both source and confidence; an alert can arrive late even though the event occurred earlier.

### 12.3 Provenance of Investigation Tools

A forensic script without provenance can itself become an entry point or corrupt data:

1. Define an approved list of tools, publishers, repositories, and compatible versions.
2. Store binaries/container images with checksums/signatures where available.
3. Test syntax and output against **synthetic** fixtures rather than on production first.
4. Record versions of `kubectl`/Docker/CRI/tools and timezone; never pass kubeconfigs or credentials to unreviewed third-party tools.
5. Never rely on `curl | sh` to install probes on suspect nodes/Pods.
6. For node-level tools, use approved forensic access channels and session logging.

## 13. Lab A — Auditing Kubernetes IR Permissions in an Authorized Namespace

**Objective:** prove that a responder can read required metadata yet **lacks permissions to modify Pods/Secrets** in an observer role. This lab **does not create/modify Pods, RoleBindings, namespaces, Secrets, or DaemonSets**; it only queries the API with the assigned identity.

### 13.1 Prerequisites and Guardrails

- Valid kubeconfig in an organization-approved environment; do not copy kubeconfig contents into the report.
- Assigned an **existing namespace** in a lab/staging cluster by the owner; e.g., synthetic name `ir-prep-lab`.
- At least one non-sensitive lab/app Pod if verifying identification; **do not** search arbitrary Pods in production.
- Use Bash on Linux/macOS/WSL; on PowerShell adapt environment variable syntax accordingly.
- Do not use `--as` impersonation, do not request `cluster-admin`, and do not test creating/deleting real resources.

### 13.2 Verify Identity/Context First

```bash
set -euo pipefail
kubectl config current-context
kubectl version --client

# Specify the ACTUAL namespace assigned by platform, do not guess.
NS="ir-prep-lab"

# Do not require get namespaces (cluster-scoped resource) in a namespace
# read-only Role. Verify name and owner via ticket/platform.
kubectl auth can-i get pods -n "$NS"
```

**STOP** if the context is not the assigned cluster, namespace ownership/permission cannot be verified via ticket, or `can-i` errors. Querying `kubectl get namespace` is **optional** for those holding cluster-scoped rights; do not add that permission just for this lab. Do not run commands against another namespace to "work around" errors.

### 13.3 Positive/Negative Tests for RBAC

```bash
# Positive goal: metadata read (expected yes).
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list events -n "$NS"

# Negative goal: observer MUST NOT have these permissions.
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create pods --subresource=exec -n "$NS"
kubectl auth can-i patch pods --subresource=ephemeralcontainers -n "$NS"
kubectl auth can-i delete pods -n "$NS"
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n "$NS"

# Separate check for sensitive option:
kubectl auth can-i get pods --subresource=log -n "$NS"
```

**Interpreting results:**

| Permission | Expected for sample `ir-metadata-reader` role | Assessment |
| --- | --- | --- |
| `get/list pods`, `list events` | `yes` | Positive PASS if API is reachable and metadata reads succeed |
| `get secrets` | `no` | Negative PASS for RBAC if identity and policy are right |
| `pods/exec` | `no` | Cannot control processes inside Pods |
| `pods/ephemeralcontainers` | `no` | Cannot add debug containers |
| `delete pods` | `no` | Cannot destroy workloads/evidence |
| `create rolebindings` | `no` | Cannot self-escalate permissions |
| `pods/log` | `no` or JIT `yes` when approved | Must record exact status and ticket |

If the learner's identity returns `yes` for dangerous permissions, **do not test** those permissions. Record **GAP: role too broad for read-only responder** and request an IAM/platform review. If `Forbidden`/API unavailable errors occur or context cannot be determined, record `INCONCLUSIVE`—do not explain away errors with assumptions.

### 13.4 Reading Minimal Metadata (Do Not Dump Pod JSON/YAML)

Only after positive RBAC checks return `yes` and the namespace is verified:

```bash
kubectl get pods -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'

# Inspect controller names; do not print arbitrary environments, volumes, or annotations.
kubectl get deployments,replicasets -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'
```

The second controller query is valid only if the role has permission to read `deployments/replicasets`. If unauthorized, **PASS for Pod metadata** can still stand, while the controller inventory portion is `INCONCLUSIVE`. Do not escalate privileges or switch to an admin account merely to populate the exercise.

### 13.5 Evidence to Submit

| Field | Evidence | Do not collect |
| --- | --- | --- |
| Context and UTC time | Verified context alias + check timestamp | Kubeconfig/token contents |
| Namespace owner | Lab namespace ticket/approval | List of all production namespaces |
| Observer permissions | `can-i` results and PASS/GAP assessment | Testing actual `exec`/`delete` |
| Workload identity | Pod UID, node, SA name, phase | `env.value` or raw Secrets |
| Limitations | API/RBAC errors and gaps | Assuming all sources are available |

**Lab A is complete** when run against the right namespace, metadata reading is proven, a least-privilege permission table is documented, and zero workload changes occurred. If `get pods` is denied under the intended role, record **FAIL readiness** (not "no Pods"). If the namespace was not provisioned or the cluster is offline, record **INCONCLUSIVE** with the reason.

## 14. Lab B — Local Docker: Collecting Synthetic Evidence and Verifying SHA-256

**Objective:** practice recording container ID/image ID, status, timestamped logs, collection time, and hash integrity **without touching production containers, exec'ing into suspect containers, or reading real credentials**.

### 14.1 Prerequisites and Boundaries

- Approved **local** Docker Engine with verified context; never point to a remote/shared/production Engine.
- Bash on Linux, macOS, or WSL with Docker CLI, `date`, and `sha256sum` or `shasum`.
- Demo image `busybox:1.36.1` allowed to pull/verified per lab policy; production must pin digests and scan/sign.
- Evidence storage directory is on the learner's machine, holding **synthetic markers** and zero real Secrets.
- Clean up **only** the container and directory created by the lab itself. Never use `docker system prune`, `docker rm -f $(docker ps -aq)`, or restart the daemon.

### 14.2 Verify Context and Prepare Directory

Run **steps 14.2–14.7 in the same Bash session** so `EVIDENCE_DIR` and `LAB_CONTAINER` variables are preserved. If opening another terminal, re-verify context and paths instead of guessing. The container will exit automatically after its sleep duration; if that happens, lab logs/metadata could be lost—record `INCONCLUSIVE` and start a fresh lab session after checking ownership.

```bash
set -euo pipefail
umask 077

docker context show
docker context ls
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'

# Visually cross-check context name and Engine endpoint against lab inventory.
# If remote Engine, unverified ownership, or missing Docker permissions: STOP.
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'

EVIDENCE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ir-synthetic-evidence.XXXXXXXX")"
printf 'Evidence lab directory: %s\n' "$EVIDENCE_DIR"
```

**This is an exercise on the learner's lab machine, not something executed by a worker.** Do not assume an endpoint like `unix://` is guaranteed local: it could be a proxy/tunnel to another Engine. Confirm inventory/owner before creating containers.

### 14.3 Create a Marker Container Without Network or Host Mounts

```bash
LAB_CONTAINER="ir-synthetic-evidence-demo"

if docker container inspect "$LAB_CONTAINER" >/dev/null 2>&1; then
  printf '%s\n' 'STOP: lab container name already exists; do not overwrite' >&2
  exit 1
fi

# Only after verifying local context and permitted image.
docker run --detach --rm \
  --name "$LAB_CONTAINER" \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  --pids-limit 32 \
  --memory 64m \
  --cpus 0.25 \
  busybox:1.36.1 \
  sh -c 'printf "%s\n" "IR_SYNTHETIC_MARKER_NO_SECRET"; sleep 300'
```

The container receives no host mounts, Docker socket, credentials, privileged mode, published ports, or network. `printf` emits a single synthetic marker so evidence can be verified. **Do not** replace the command with a network scan, token read, or simulated exploit on a real node.

If the container fails to start, check image policy, OS mode, and Engine permissions; do not enable `--privileged` or switch contexts to another Engine to force the lab to pass.

### 14.4 Collect Minimal Evidence into a Controlled Location

```bash
printf 'COLLECTED_AT_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
  > "$EVIDENCE_DIR/collection.txt"
printf 'DOCKER_CONTEXT=%s\n' "$(docker context show)" \
  >> "$EVIDENCE_DIR/collection.txt"

docker container inspect "$LAB_CONTAINER" \
  --format 'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}} STARTED={{.State.StartedAt}} STATUS={{.State.Status}} PRIVILEGED={{.HostConfig.Privileged}} NETWORK={{.HostConfig.NetworkMode}} MOUNT_COUNT={{len .Mounts}}' \
  > "$EVIDENCE_DIR/metadata.txt"

# Logs contain only the synthetic marker; do not run similarly on production logs
# without sensitive-data handling approval.
docker logs --timestamps --tail 10 "$LAB_CONTAINER" \
  > "$EVIDENCE_DIR/logs.txt"
```

**Expected:** `metadata.txt` includes container ID, image ID, timestamps, and `PRIVILEGED=false NETWORK=none MOUNT_COUNT=0`; `logs.txt` contains `IR_SYNTHETIC_MARKER_NO_SECRET` with a timestamp. If logs are empty because the process exited or the logging driver does not support `docker logs`, record `INCONCLUSIVE`—do not fabricate log lines.

**Do not use full `docker inspect` in practice** without a secret-storage procedure; use only a reviewed `--format` output. Container ID, image ID, and marker log link evidence together, **not** the integrity of the Linux kernel or provenance of an image tag.

### 14.5 Create Hash Manifest and Re-Verify

```bash
(
  cd "$EVIDENCE_DIR"

  # Linux/WSL: sha256sum; macOS typically has shasum.
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum collection.txt metadata.txt logs.txt > SHA256SUMS
    sha256sum -c SHA256SUMS
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 collection.txt metadata.txt logs.txt > SHA256SUMS
    shasum -a 256 -c SHA256SUMS
  else
    printf '%s\n' 'INCONCLUSIVE: no approved SHA-256 tool available' >&2
    exit 1
  fi
)
```

**Expected result:** every check line returns `OK`. If it fails, **do not alter original evidence to match the hash**; record the mismatch, collector, time, and cause, then perform a fresh acquisition per procedure. `SHA256SUMS` covers the three prior files; to protect the manifest itself, store it in an evidence system with access auditing/immutability or sign it per policy.

### 14.6 Positive/Negative Checks and Lab Limitations

| Test | Expected | PASS when |
| --- | --- | --- |
| Local container | Engine/context belongs to lab environment | Owner/context confirmation exists |
| Least-privilege runtime | `PRIVILEGED=false`, network none, 0 mounts | Metadata matches |
| Synthetic log | Marker + timestamp | `logs.txt` has exact synthetic marker |
| Integrity | Hash files then verify | Every line `OK` |
| Hypothetical tampering | Alter a byte in a copy to test hash (optional) | Tool reports FAILED, **original evidence untouched** |
| Cleanup | Stop/remove only lab container | Other workloads/volumes untouched |

To perform a negative hash test **without modifying original evidence**, create **a file copy in a separate test directory** and verify the copy's hash after editing. Never directly edit collected `collection.txt`/`metadata.txt`/`logs.txt`. Only record PASS if actually observed; never claim execution if you only read the text.

### 14.7 Clean Up Lab Container, Intentionally Retain Evidence

```bash
# Only when local context and container are confirmed yours:
if docker container inspect "$LAB_CONTAINER" >/dev/null 2>&1; then
  docker stop "$LAB_CONTAINER"
else
  printf '%s\n' 'INCONCLUSIVE: container already removed or Engine unavailable; verify context before any cleanup'
fi

# --rm at creation will auto-remove the container on stop.
# Do not delete EVIDENCE_DIR before verifying hashes and recording lab results.
printf 'Synthetic evidence retained at: %s\n' "$EVIDENCE_DIR"
```

For purely synthetic exercises, learners may delete the evidence directory **after the instructor confirms retention is unnecessary** by verifying the exact path, deleting specific files, and removing the empty directory with `rmdir`. In real incidents, transfer evidence to an approved vault; never leave it in `/tmp` indefinitely or share files publicly.

## 15. Lab C — Tabletop Investigation of Kubernetes + Cloud Identity Using Mock Logs

**Objective:** practice investigative sequencing, permission requests, and containment decisions based on **simulated evidence**. Do not log into production clusters, forge `pods/exec`, read tokens, or trigger real malicious alerts.

### 15.1 Scenario

A Deployment processing invoices in `invoice-staging` runs an approved image. Falco alerts on an unexpected shell; Kubernetes audit logs show a `pods/exec` request around the same time; cloud audit shows unusual activity from a ServiceAccount-bound identity. The IR team does not yet know if this is an approved debug task or an incident.

```yaml
# ALL DATA IS MOCK — NOT REAL KUBERNETES OBJECTS.
incident: IR-DEMO-002
detectedAtUtc: "2026-12-14T10:00:00Z"
signals:
  - source: "Falco/SIEM (mock)"
    eventTimeUtc: "2026-12-14T09:58:12Z"
    alertId: "FALCO-DEMO-101"
    rule: "Unexpected shell in application container"
    cluster: "staging-cluster"
    namespace: "invoice-staging"
    pod: "invoice-api-abc"
    podUid: "pod-uid-demo-001"
    containerId: "container-id-demo-001"
    imageDigest: "sha256:<approved-demo-digest>"
    node: "node-staging-02"
    processName: "sh"
  - source: "Kubernetes API audit (mock)"
    eventTimeUtc: "2026-12-14T09:58:11Z"
    auditId: "AUDIT-DEMO-202"
    verb: "create"
    resource: "pods/exec"
    targetPod: "invoice-api-abc"
    user: "alice@example.invalid"
    responseCode: 101
  - source: "Cloud IAM audit (mock)"
    eventTimeUtc: "2026-12-14T09:59:44Z"
    eventId: "CLOUD-DEMO-303"
    identity: "invoice-staging-workload"
    action: "ReadObjectMetadata"
    sourceLocation: "unfamiliar-region-demo"
  - source: "Change system (mock)"
    eventTimeUtc: "2026-12-14T09:50:00Z"
    ticket: "CHG-DEMO-404"
    status: "approval not yet verified"
```

**Do not conclude compromise from this mock data alone.** The `pods/exec` audit log proves a simulated API action, yet actor, outcome, and target UID still require exact correlation. A cloud event from an "unfamiliar region" could be caused by NAT/proxy or telemetry error; verify with the cloud IAM/data owner.

### 15.2 Group Exercise

1. **Alert intake:** verify provenance (mock in tabletop), Falco source, rule revision, and event time/ingestion time.
2. **Workload identification:** who verifies cluster, namespace, Pod UID, container ID, image digest, node, and owner?
3. **API caller check:** actual actor of `pods/exec`, RBAC permissions, audit `responseCode`, and Pod UID/time match.
4. **Change ticket check:** was the ticket approved before the action, within scope, and was the executor authorized to debug?
5. **Cloud identity assessment:** what permissions/token issuances belong to the workload; query cloud audit by identity/correlation.
6. **Containment decision:** if credential abuse is suspected, propose revocation/isolation with impact/rollback and approver.
7. **Evidence logging:** fill out a manifest marked **simulation**, source `MOCK`, without fabricating real collected filenames.
8. **Provisional conclusion:** `SUSPICIOUS / BENIGN_AUTHORIZED / INCONCLUSIVE` along with conditions to escalate to `CONFIRMED_INCIDENT`.

### 15.3 Decision Worksheet (Sample)

| Question | Available data | What else is needed? | Owner |
| --- | --- | --- | --- |
| Did the shell execute in the exact container? | Falco mock event, container ID | Sensor coverage, original raw runtime event | SOC/Platform |
| Who initiated the exec session? | Mock API audit `user=alice...` | Audit ID, authentication details, Pod UID | Cluster/IAM |
| Was this an authorized activity? | Unverified ticket | Approval, window, assignee, purpose | App owner/Change manager |
| Is the cloud identity abused? | Action in unfamiliar region | Trust policy, network/source metadata, workload egress, historical baseline | Cloud IAM |
| Is immediate isolation needed? | Ongoing risk unconfirmed | Data impact, likelihood, least-disruptive options | Incident commander |
| Is evidence trustworthy? | All data is mock | In real operations: raw source, hashes, custody | Evidence custodian |

**PASS for tabletop** when the group avoids calling mock data production evidence, accurately specifies which permissions need JIT requests, chooses minimally invasive investigation paths first, and proposes containment decisions **with owner/approval/risk trade-off**. **FAIL** if proposing immediate Pod deletion, granting `cluster-admin`, or dumping ServiceAccount tokens without analysis/approval.

## 16. Containment: Choose by Attack Path, Not Instinct

**Containment** halts ongoing risk, whereas **evidence preservation** safeguards investigative footing. The two goals can conflict. Runbooks must specify scenarios where one takes precedence and who decides.

| Suspected issue | Containment options | Impact/limitations | Execution prerequisites |
| --- | --- | --- | --- |
| Cloud credential misuse | Revoke/disable session/token/role, tighten trust policy | Can break legitimate apps; token cache or refresh loops | IAM owner + impact assessment + verify revocation effective |
| Pod emitting dangerous traffic | Network policy/CNI quarantine/egress control, service routing | Standard NetworkPolicy is **additive** allow; a deny-all policy does not override another allow rule | CNI owner verifies enforcement, recovery path ready |
| Compromised image digest | Block promotion/rollout of digest, fix registry trust policy | Does not automatically stop already-running containers | Supply-chain owner, protect image/digest evidence |
| Container actively malicious | Stop/isolate per platform, replace workload with trusted image | Loses process/memory state; affects SLO | Incident commander, capture feasible evidence first |
| Suspected compromised node | Cordon, isolate via cloud network/host controls, collect forensics | `cordon` **only stops new Pod scheduling**, does not isolate running Pods; `drain` can evict Pods and lose evidence | Platform/Cloud IR, node replacement plan |
| ServiceAccount over-privileged RBAC | Narrow RoleBindings/workload identity, revoke ephemeral credentials where supported | Abused permissions may have left other artifacts | IAM/Cluster admin, audit and test |
| Leaked registry access key | Revoke PAT/robot token, rotate signer/trust if needed | Build/pull workflows fail until reissued | Registry/supply-chain owner |

### 16.1 NetworkPolicy Is Not Automatically a "Quarantine" Button

In Kubernetes, `NetworkPolicy` objects allow traffic via the additive union of policies selecting a Pod; adding a policy with empty ingress/egress **does not** negate another allow policy. A CNI may offer priority deny/dedicated quarantine features, but behavior and enforcement must be tested on **the corresponding cluster**. `hostNetwork`, traffic to the node, and specialized network paths require separate checks.

If IR plans to isolate Pods via NetworkPolicy, prepare beforehand:

1. Does the NetworkPolicy/CNI engine enforce policies in that node pool?
2. Which policies currently select the Pod, and which egress/ingress flows remain allowed?
3. Test both existing connections (established flows) and new connections after changes.
4. How can SOC retrieve evidence without opening overly broad paths?
5. Who may apply/rollback, what test proves effectiveness, and what are the ticket and TTL?

### 16.2 Cordon/Drain/Scale/Delete Are Not Identical

- `kubectl cordon`: marks node unschedulable; **does not** sever network connections of running workloads.
- `kubectl drain`: actively moves/evicts workloads per conditions; can lose state and impact availability.
- Scale Deployment to 0: controller terminates Pods; not a scene-preservation action.
- Delete Pod: can cause the controller to immediately create a new Pod, changing Pod UID/container ID and losing volatile data.
- Isolate credentials: reduces cloud/K8s API abuse capability but does not necessarily stop local processes/network inside the Pod.

Do not run a single command and declare "isolated." Require **independent tests** proving the abuse path is blocked while legitimate services remain protected.

## 17. Incident-Type Playbook Branches

### 17.1 Image/Supply-Chain Compromise

**Signals:** running image digest mismatches attestation, registry tag overwritten, or malicious dependency discovered.

1. Record image ID/digest, registry repo, signature/attestation, SBOM, CI build ID, deploy revision, and namespace.
2. Verify tools/trust roots, distinguishing invalid signatures from verifier downtime.
3. Block future promotion and assess Pods currently running the affected digest.
4. Decide containment by impact; do not merely delete the registry tag since running workloads use digests.
5. Rebuild from trusted source/builder, re-scan/re-sign, redeploy, and verify the new imageID.
6. Check affected build/signing credentials and revoke if evidence warrants.

### 17.2 ServiceAccount/Cloud Workload Identity Misuse

**Signals:** abnormal API audit, signs of SA token used from an unfamiliar location, cloud role impersonated.

1. Identify ServiceAccount, Pod UID, token issuance/federation metadata, and RBAC/cloud IAM policies; **do not print the token**.
2. Correlate audit actor with `pods/exec`, RoleBinding changes, cloud API actions, and egress.
3. Scope data access, data owners, and credential exposure source.
4. IAM owner evaluates revoke/rotate/disable trust; verify both existing tokens and refresh paths.
5. Reduce RBAC, separate SAs, set `automountServiceAccountToken: false` for workloads not needing the API.
6. Observe post-remediation behavior; check for other persistence/role grants.

### 17.3 Container/Runtime or Node Compromise

**Signals:** Falco alerts on unusual processes, abnormal syscalls, runtime socket access, or invalid hostPath.

1. Verify sensor coverage, event loss, container ID, Pod UID, node, and process ancestry.
2. Collect audit/log metadata before controller recreation or node autoscaler termination.
3. Inspect Linux capabilities, `securityContext`, mount paths, and ServiceAccount/identity exposure.
4. Investigate the node via the platform forensic runbook if escape is suspected; do not ad-hoc debug node/privileged.
5. Isolate ongoing abuse paths per approval; preserve appropriate evidence.
6. Rebuild from trusted image, remove dangerous privileges, and replace the node if node compromise is confirmed.

### 17.4 Data Exfiltration or Secret Exposure

**Signals:** logs contain credentials, network egress to unapproved destinations, inappropriate object storage reads.

1. Never copy raw secrets into incident chat or external translation/utility tools.
2. Check data classification, access logs, identity, egress flows, volume mounts, and read permissions.
3. IAM/data owner triggers revoke/rotate within an appropriate window.
4. Block further egress or unauthorized access using mechanisms that genuinely enforce.
5. Assess personal data handling obligations per regulations/organization, legal hold/notifications.
6. Post-recovery: verify old secrets are rejected and the exposure path is closed.

### 17.5 Kubernetes Policy/Admission or Sensor Bypass

**Signals:** new Pod is `privileged`, PSA labels modified, ValidatingWebhookConfiguration `failurePolicy` relaxed, or Falco rules disabled.

1. Pull authorized audit change records, actor, old/new configs, timestamp, and GitOps revision.
2. Verify whether this was an approved change or unauthorized activity.
3. Restore policy via platform owner and change process; avoid creating circular dependencies that prevent cluster recovery.
4. Revalidate **Pods admitted during the reduced-protection window**, not just current policy state.
5. Perform positive and negative tests on rules/PSA/admission in staging and verify the alerting pipeline end-to-end.

## 18. Before Declaring Recovery Successful

| Layer | Recovery criterion | Evidence |
| --- | --- | --- |
| Workload | Pods running verified image digest, replicas/SLO stable | ImageID, deployment revision, readiness & metrics |
| IAM/secrets | Exposed credentials revoked, new tokens narrowly scoped, no abnormal usage | IAM/KMS/cloud audit, credential rotation record |
| Kubernetes policy | RBAC, PSA, admission/NetworkPolicy match desired state | Policy/GitOps diff, audit, positive/negative tests |
| Runtime | Falco/EDR healthy with full coverage on new nodes | Sensor status, event drops, marker test |
| Registry/CI | Artifact provenance/signature and scanner gates restored | Digest, signed attestation, CI result, release approvals |
| Incident evidence | Originals stored in proper vault, hashes/custody complete, valid retention | Manifest, storage audit, owner signature |
| Extended monitoring | No prohibited behavior over defined observation window | Alerts, network/IAM logs per SLO |
| Post-incident review | Root cause, control gaps, actions, and owners/deadlines | Postmortem, improvement tickets, regression tests |

Do not use `kubectl get pods` showing `Running` as the closure criterion. A Running Pod can still execute the wrong image digest, hold excessive privileges, have an abused token, or lack sensor coverage.

## 19. Common Preparation and Investigation Mistakes

| Symptom | Cause/misconception | Correct handling |
| --- | --- | --- |
| `kubectl get pods` returns Forbidden | Role not granted, wrong context, or expired auth | Verify role/context/JIT; do not switch arbitrarily to an admin account |
| `kubectl auth can-i` returns `no` | Identity lacks the queried API permission | Record `DENIED`; for sensitive rights this can be a least-privilege PASS |
| API timeout or bad kubeconfig | No reliable authorization response | `INCONCLUSIVE`; investigate API/connectivity, do not call it `no` |
| No Kubernetes Events | TTL/aggregation, missing role, or Pod recreated | Check event exporter, API audit, and GitOps timeline |
| Container ID changes between log pulls | Container restart/recreate | Record container ID and Pod UID over time; retrieve logs before rotation |
| `kubectl logs --previous` has no data | Runtime did not retain previous instance, log rotation | Central log retention/sensor/audit; do not fabricate data |
| `kubectl debug` called read-only | Debug adds a container or creates a new Pod on a node | JIT approval, session recording, do not use in read-only labs |
| `docker ps` sees no K8s Pods | Node uses containerd/CRI-O, not Docker Engine | Use supported CRI/platform sources; do not install Docker ad-hoc |
| `docker inspect` leaks secrets | Raw JSON includes Env/labels/mounts or other data | Output allowlist, vault, privacy review, and redaction |
| Hash valid but collector unknown | SHA-256 only proves byte integrity from hashing time | Attach collector ID, tool/version, time, storage audit, and custody |
| Hash fails after editing evidence file | File modified after collection | Keep original, log mismatch, re-acquire; never overwrite manifest |
| Container deleted by autoscaler | Volatile evidence and node terminated | Prepare central logs/telemetry + retention and node acquisition paths |
| Falco does not alert | Missing sensor on node, bad rule, dropped events, or no behavior | Run coverage/positive verification tests and trace source→output |
| Escalating to `cluster-admin` to read logs | Overbroad IR role design, lacking JIT flow | Separate metadata/log/privileged acquisition, time-bound approval |
| Adding only a deny-all NetworkPolicy to "isolate" | Other allow policies may still permit traffic | Verify CNI semantics, test actual ingress/egress and rollback |
| Scaling Deployment to 0 before collecting info | Controller deletes Pods, risking runtime evidence loss | Incident commander weighs containment/evidence trade-off |
| Cordoning a node treated as cutting traffic | Cordon only blocks new scheduling | Choose genuinely effective network/host containment |
| Secret rotated yet old cloud token still works | Token caching/federation or active sessions remain | Verify revocation and monitor IAM/cloud audit post-rotation |
| CI image scan PASS so incident can close | Scan does not verify runtime/identity cleanliness | Revalidate image digest, RBAC, network, credentials, and telemetry |

### 19.1 Distinguishing Observation Limits from Anomalous Behavior

When evidence is absent, there are at least three possibilities:

1. The behavior did not occur.
2. The behavior occurred but was not recorded due to missing coverage, retention, or permissions.
3. Evidence exists but has not yet been authorized/merged into the timeline.

Do not treat possibility (1) as the sole conclusion. Every gap must have an **owner, impact on confidence, and compensating action**.

## 20. Measuring Investigation Readiness and Drills

| Metric | Definition | Why it matters |
| --- | --- | --- |
| Access readiness | Percentage of responders using the right role to read metadata in staging | Reduces RBAC/IAM delays |
| JIT approval latency | Time from approved request until permission is active, then revoked | Avoids both slow response and standing broad access |
| Context error rate | Attempts against wrong cluster/Engine caught by guards | Reduces accidental production impact |
| Evidence retrieval success | Drills successfully pulling audit/logs/Pod UID within retention | Proves logging actually works |
| Evidence integrity success | Files passing SHA-256 verification with complete custody | Proves stable preservation process |
| Identity attribution coverage | Percentage of events linking process/container ↔ API/cloud actor | Distinguishes legitimate debug from abuse |
| Sensor/node coverage | Linux node pools with healthy Falco/EDR and drop monitoring | Prevents claiming cluster-wide detection from partial sensors |
| Time-to-containment | From approved decision until abuse path verified blocked | Measures action effectiveness, not just command speed |
| False-negative/telemetry gap | Lab scenarios missed or lacking data | Prioritizes coverage improvements |
| Recovery verification | Workload restored + identity/controls/trust all PASS | Avoids closing incidents merely because apps are Running |

Measure metrics in **staging or tabletop**, accurately describing test conditions. Never generate real malicious behavior in production to hit an attractive SLO figure.

### 20.1 Recommended Drill Cadence

1. Quarterly or per organizational risk cadence, validate contact lists and on-call backups.
2. Test `kubectl auth can-i` under a real observer identity in a lab cluster, not an admin account.
3. Verify Docker/Kubernetes contexts and proper tool/source selection per runtime.
4. Retrieve Pod UID/container ID and audit links for a non-sensitive fixture.
5. Collect synthetic evidence, generate and verify SHA-256 manifests; rehearse chain of custody.
6. Rehearse containment **approvals** without executing service-disrupting actions.
7. Test the revalidation chain: IAM, image provenance, RBAC, network, and runtime monitoring.
8. Log gap backlog with owner, deadline, severity, and re-verification schedule.

## 21. Pre-Incident Readiness Checklist

### People, Roles, and Approvals

- [ ] Incident commander, SOC/IR, platform/on-call, app/data owners, IAM/registry/CI, and backup contacts designated.
- [ ] Out-of-band communication channels functional when SSO or primary chat fails.
- [ ] Authority matrix for containment, emergency access, rotate/revoke, and legal/privacy escalation approved.
- [ ] Observer, log-reader, node forensic, and containment roles separated; `pods/exec`/`pods/ephemeralcontainers` excluded from default roles.
- [ ] JIT/break-glass uses tickets, owners, MFA/approvals, TTLs, audits, and revocation verification.
- [ ] No shared unattributable `cluster-admin` accounts.

### Tools and Investigation Surfaces

- [ ] `kubectl`, Docker/CRI, SIEM/Falco, cloud CLI, and forensic tools pinned by version and checksum/signature where available.
- [ ] Operators distinguish **Kubernetes context** from **Docker context** and verify before running commands.
- [ ] Inventories exist for clusters, namespaces, node pools, registries, workloads, data owners, and cloud identities.
- [ ] Known which nodes run containerd/CRI-O vs Docker Engine; avoid applying a single command set to all runtimes.
- [ ] Logging policies cover API audit, `pods/exec`, RBAC changes, registry/pipelines, cloud IAM, and network flows.
- [ ] Falco/EDR reports coverage by node and monitors event drops/forwarding errors.
- [ ] Evidence retrieval paths exist when Pods/containers/nodes are deleted or logs rotate.
- [ ] Tools pre-tested on synthetic data; never run `curl | sh` on suspect nodes.

### Investigation and Evidence Procedures

- [ ] Classification standards defined: `UNTRIAGED`, `SUSPICIOUS`, `BENIGN_AUTHORIZED`, `CONFIRMED_INCIDENT`, and `INCONCLUSIVE`.
- [ ] Incident record includes UTC timeline, actor, target cluster/account, Pod UID, container ID, image digest, and alert/audit IDs.
- [ ] Collection starts with minimally invasive sources, escalating to process/memory/node acquisition when warranted.
- [ ] No dumping `env.value`, Secrets, kubeconfigs, or raw PII-bearing logs into public channels.
- [ ] Evidence vault, access controls, retention/immutability, SHA-256 manifests, and chain of custody established.
- [ ] Redacted and raw evidence have separate IDs/hashes; redacted copies never replace originals.
- [ ] Post-transfer hash verification in place, logging mismatches and provenance per file.
- [ ] Process never concludes "no incident" solely from missing log/sensor coverage.

### Containment and Recovery

- [ ] Decision matrices exist for Pods, nodes, registries, cloud IAM, and data exposure; impact of delete/scale/drain understood.
- [ ] Network quarantine tested against actual CNI/allow-policy semantics; never assume deny-all overrides all allows.
- [ ] Revoke/rotate sequences defined, verifying old credentials **actually** fail.
- [ ] Policy/admission changes, node debugging, and break-glass actions controlled and audited.
- [ ] Recover from signed/scanned image digests, not merely restarting old Pods.
- [ ] Revalidate RBAC, identity, NetworkPolicy, admission, registry, runtime sensors, and SLOs after containment.
- [ ] Postmortem and action owners assigned to close detection/permission/retention gaps.

### Lab Outcomes

- [ ] Lab A: right cluster + namespace; read-only role shows positive PASS and negative `no` for dangerous permissions.
- [ ] Lab B: local Docker verified; created low-privilege synthetic marker container, collected metadata/logs, SHA-256 verification PASS.
- [ ] Lab C: mock alerts classified with evidence-backed rationale, identifying data gaps, approvals, and chain of custody.
- [ ] No lab read real Secrets, modified production roles, debugged nodes, mounted Docker sockets, or deleted another team's workloads.
- [ ] Every result marked `PASS / FAIL / INCONCLUSIVE` accurately per conditions; never claim execution after only reading documentation.

## 22. Self-Check Questions

1. Why must permissions, tools, and evidence storage be prepared **before** an incident occurs?
2. State the differences among image CVE scanning, Pod admission, Falco, and Kubernetes API audit.
3. Why are Pod name and image tag insufficient to identify evidence? Which IDs/digests are needed?
4. Which roles in the RACI have authority to decide containment, and who executes the action?
5. What does `kubectl auth can-i get pods` returning `yes` prove? What does it **not** prove?
6. Why should metadata investigators not hold standing `get secrets` or `pods/exec` permissions?
7. What data risks does `pods/log` carry even though it does not modify the Pod?
8. Why must `pods/ephemeralcontainers` be protected? Is `kubectl debug` a read-only command?
9. When Docker Engine runs on a remote context, which resources can `docker ps`/`docker rm` affect?
10. Why may raw `docker inspect` be unsuitable to send into tickets/chat?
11. How do Kubernetes Events differ from Kubernetes API audit in terms of identity, retention, and purpose?
12. Which evidence must be collected before a Pod is restarted/rescheduled or terminated by a node autoscaler?
13. What can SHA-256 prove and **not** prove regarding the source/author of evidence?
14. Which fields and handoffs must chain of custody record?
15. Is a single Falco shell alert sufficient to conclude an exploit? Which sources will you correlate?
16. When permissions or audit logs are missing, should you record `no incident`, `PASS`, or `INCONCLUSIVE`?
17. Why does adding a deny-all NetworkPolicy not always isolate a Pod if other allow policies exist?
18. How do cordon, drain, scale-to-zero, and delete Pod differ regarding scheduling, availability, and evidence?
19. If a ServiceAccount token leaked, why is restarting the Pod insufficient and why check token/federated roles?
20. When must containment take precedence over perfect memory evidence collection?
21. Which evidence suffices to close an incident involving image digest and workload identity?
22. If a hash mismatches after file transfer, what should the investigator do?
23. Why does a Docker lab with a marker and network none only validate **synthetic** collection rather than production IR effectiveness?
24. How should a read-only role result `get pods=yes, get secrets=no, create pods/exec=no` be documented?

## References

- [NIST SP 800-61 Rev. 3 (2025) — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): IR management framework aligned with CSF 2.0, preparation, response, and recovery.
- [NIST — Incident Response Project](https://csrc.nist.gov/projects/incident-response): official IR resources and updates.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit, policies, stages, and backends.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): authorization by resource/subresource/namespace.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): checking permissions under current identity and `--subresource`.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl logs`, `exec`, and ephemeral/node debugging (scene-altering operations).
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): `pods/ephemeralcontainers` requirement and debug container limitations.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI dependencies and additive semantics.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod hardening and privilege boundaries.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): selective metadata retrieval via `--format`.
- [Docker — System events](https://docs.docker.com/reference/cli/docker/system/events/): Docker Engine events and time-query limits.
- [Docker — Container logs](https://docs.docker.com/reference/cli/docker/container/logs/): container logs, timestamps, and logging drivers.
- [Falco — Documentation](https://falco.org/docs/): runtime behavior detection and rule-based alerting.

**Implementation note:** This content serves as a Knowledge template for organizations using Docker/Kubernetes; always verify **Kubernetes/kubectl versions, runtimes, providers, logging backends, RBAC/IAM permissions, CNI, evidence retention, and actual IR policies** before applying in production. Lab commands are solely for practice in authorized environments; authoring this lesson did not execute any Docker/Kubernetes commands on real systems. Procedures for legal evidence or personal data must be approved by the organization's competent authority.

**Key takeaway:** Effective container incident response starts **before an incident occurs**. Prepare properly scoped observer roles, controlled JIT/break-glass paths, trustworthy toolkits, logs/telemetry with adequate retention, an evidence vault with hashing and custody, and runbooks targeting **Pod UID, container ID, image digest, and UTC timelines**. When an incident strikes, collect minimally invasive information first if safe, prioritize approved containment when risk is ongoing, and revalidate identity, runtime, network, and supply chain before declaring recovery.
