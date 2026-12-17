# Indicators of Container Compromise and Incident Response Activation Criteria

An alert stating "container running shell" is not sufficient to conclude that the system has been compromised; likewise, a container with a signed image does not guarantee that the running application is safe. An indicator is meaningful only when placed in the context of **which workload, which image digest, which node, which identity, what action, at what time, and with what evidence**. When multiple signals together indicate that an unauthorized actor has executed code, accessed credentials, modified a workload, moved laterally to a node, or exfiltrated data, the organization must activate its incident response (IR) process according to the severity of the impact.

The lesson **"Indicators of Container Compromise and Incident Response Activation Criteria"** belongs to the **Incident Response** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module. The module builds container security thinking across build, distribution, and runtime: image design, vulnerability scanning, SBOM, registry, Linux privilege restrictions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on identifying compromise signals and deciding **when an alert should be escalated into an incident**, while preserving evidence and reducing blast radius without destroying investigative capability.

> **Operating principle:** detect → verify → classify → activate → preserve evidence → controlled containment → eradicate root cause → verified recovery → lessons learned. Every decision must have an accountable owner, timestamp, scope, and evidence. Do not wait for "100% certainty" to declare an incident when severe indicators are present; conversely, do not turn every CVE or legitimate shell behavior into a compromise incident.

The cluster names, namespaces, Pods, images, digests, IPs, and logs in this lesson are synthetic examples. The labs use only synthetic logs, Docker/Kubernetes sandboxes, and metadata read operations; do not exploit vulnerabilities, read real Secrets, extract tokens, run payloads, delete production Pods/containers, or isolate production nodes. In a real incident, the Incident Commander (IC) and IR/platform teams decide service-impacting actions according to organizational procedures.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish between an event, alert, security finding, suspected compromise, and confirmed incident.
2. Identify compromise indicators across image/build/registry, container process/filesystem/network, Kubernetes API/identity, node/host, and data.
3. Distinguish anomalous behavior from legitimate activities of debugging, sidecars, init containers, operators, and CI/CD.
4. Determine incident activation criteria, SEV levels, and escalation based on blast radius, sensitivity, exploitability, persistence, and business impact.
5. Perform read-only triage using Docker/Kubernetes metadata, logs, events, image digests, and audit evidence.
6. Preserve evidence, record chain of custody, synchronize timestamps, compute hashes, and limit credential exposure.
7. Select appropriate containment measures across workload, namespace, node, registry, identity, and network.
8. Distinguish containment, eradication, and recovery; avoid confusing Pod deletion with complete remediation.
9. Investigate common attack paths: application RCE, credential theft, SA/RBAC abuse, image substitution, registry compromise, node escape, and data exfiltration.
10. Execute safe labs, using decision matrices, runbooks, and checklists to produce evidence-backed incident reports.

## 1. How Do Events, Alerts, and Incidents Differ?

### 1.1. Event

An **Event** is something that occurred or was recorded by the system: container start/stop, Pod restart, image pull, API request, file change, DNS lookup, network connection, node reboot, or a user login. An event can be completely normal.

### 1.2. Alert

An **Alert** is a signal raised by a rule, model, or analyst for review. Examples:

- A container spawns a `/bin/sh` process.
- A Pod begins connecting to a previously unseen domain.
- A ServiceAccount calls the `list secrets` API.
- A new image digest is pushed to a production repository.
- A container exceeds its CPU baseline.

An alert may be a false positive or an approved activity. An alert requires triage and does not automatically equate to a compromise.

### 1.3. Security finding

A **Security finding** is an identified weakness or policy violation: an image containing a CVE, a Pod running as root, `allowPrivilegeEscalation` enabled, a mutable registry tag, an unpatched node, or an over-privileged ServiceAccount. A finding can exist without evidence of exploitation. It requires risk-based remediation; it only warrants opening an incident if there are indicators of exploitation, severe exposure, or actual impact.

### 1.4. Suspected compromise

A **Suspected compromise** is a situation where one or more credible indicators suggest an unauthorized actor may have executed code, used credentials, or modified resources. There is not yet sufficient evidence to determine the full scope, but it requires escalating handling, preserving evidence, and notifying accountable owners.

### 1.5. Confirmed security incident

A **Confirmed incident** is a security event that has been verified or backed by sufficiently strong evidence according to organizational criteria: successful unauthorized access, malicious code execution, credential abuse, data access/exfiltration, unauthorized workload/node/control-plane modification, or a breached security boundary.

### 1.6. Do Not Conflate "Has a Vulnerability" with "Is Compromised"

| Observation | Initial classification | Required action |
| --- | --- | --- |
| Image has a critical CVE but no exploit evidence | Security finding / high-risk exposure | Assess exploitability, exposure, patch/mitigation; monitor threat intel |
| Scanner does not support OS/arch | Coverage gap / UNKNOWN | Block release per policy, add scanner coverage; insufficient to claim compromise |
| Container spawns shell from an approved startup script | Event or benign alert | Cross-check image, command, owner, and change record |
| Web container spawns shell absent from baseline, opens unusual egress | Suspected compromise | Escalate to IR, preserve evidence, and perform controlled containment |
| ServiceAccount reads Secrets in bulk outside normal function | Suspected/confirmed compromise depending on audit | Check identity, bindings, request result, and potentially exposed data |
| Registry digest changes outside pipeline, invalid signature | Severe supply-chain incident | Halt promotion/pull per procedure, preserve registry audit |
| Pod restarts due to OOM | Availability event | Investigate resource pressure; do not assume a security incident |

## 2. Container Incident Scope Model

A container is one layer in a system. An incident can start in an application but propagate across identity, Kubernetes API, node, registry, or cloud. Triage must inspect by layer and relationship:

~~~mermaid
flowchart TD
  SRC["Source / CI / Build"]
  REG["Registry / Image index / Child digest"]
  K8S["Kubernetes API / Admission / RBAC"]
  POD["Pod / Container / Process / Filesystem"]
  NODE["Node OS / Kernel / Container runtime"]
  ID["ServiceAccount / Secrets / Cloud identity"]
  NET["DNS / Network / Egress / Service mesh"]
  DATA["Database / Object storage / Customer data"]
  SRC --> REG
  REG --> K8S
  K8S --> POD
  POD --> NODE
  POD --> ID
  POD --> NET
  NET --> DATA
  ID --> DATA
  NODE --> K8S
  POD --> K8S
~~~

### 2.1. Trust Zones

- **Build zone:** source repository, dependency mirror, CI runner, builder, signing identity.
- **Distribution zone:** registry, tag/digest, image signatures, SBOM, provenance, promotion pipeline.
- **Control plane:** API server, etcd/control-plane services, admission, RBAC, controllers.
- **Workload zone:** Pod spec, container process, filesystem, mounted volumes, ServiceAccount token.
- **Node zone:** host kernel/OS, kubelet, CRI/containerd/Docker, CNI, CSI, node agents.
- **External services:** cloud IAM, secret manager, database, message queue, object storage, and third-party APIs.

### 2.2. Distinguishing Workload Incidents from Node Incidents

A container compromise may remain confined to a single process/container; however, if the container has privileged rights, host mounts, runtime sockets, a kernel exploit, or node credentials, the scope can cross onto the host. Conversely, a node compromise can affect multiple unrelated Pods on the same node. Do not restrict investigation to a single namespace when indicators of host-level access appear.

### 2.3. Blast Radius

Record at minimum:

- Cluster, region/account, environment (dev/staging/prod).
- Namespace, workload/controller, Pod UID, and node.
- Image repository, root index digest, selected child digest, image signature/provenance.
- ServiceAccount, Kubernetes username/groups, cloud identity, and related Secrets.
- Affected services/endpoints, network peers, data stores, and tenants.
- Earliest possible compromise time, detection time, and containment time.

## 3. Indicators in Images, Build Pipelines, and Registries

### 3.1. Abnormal Changes to Image Identity and Content

Signals:

- Production tag updated outside a release/promotion window.
- Digest differs from the release manifest or GitOps desired state.
- Index contains a new unapproved child manifest/OS/architecture.
- Image pulled from a registry/domain not on the allowlist.
- Signature/attestation verification fails or signer identity is incorrect.
- SBOM subject digest does not match the running image.
- Image layers contain unexpected files, binaries, entrypoints, or packages compared to the build baseline.
- Base image changed outside process or build provenance lacks source revision.

**Do not conclude from tag alone:** tags can be mutable. Compare immutable digests, registry audit logs, signature subjects, and actual child digests.

### 3.2. Indicators of CI/CD Compromise

- Pipeline executed by an unexpected actor/service identity.
- Runner makes network egress to an unknown host or fetches unpinned scripts.
- Build job accesses secrets unrelated to the project.
- Signing key/OIDC identity used outside allowed workflows, branches, or environments.
- Build provenance shows source revision, builder, or materials differing from the approved release.
- A job modifies Dockerfile, base image, build args, or promotion policy outside a PR.
- Artifact pushed without a corresponding run/build record.

### 3.3. Indicators of Registry Abuse

- Manifest push/overwrite/delete by an unusual user/service account.
- Creation of a new repository/tag containing an image with the same application name but a different digest.
- Abnormal spike in pull volume, especially from IPs/regions not belonging to node pools.
- Pull secret used from a different namespace/cluster.
- Signature missing, invalid, expired, or from an unknown issuer.
- Referrers/attestations/SBOMs disappear after copy/promotion.

### 3.4. What Must Be Preserved

The registry owner must preserve manifest/index bytes, child digests, push/pull/delete audit events, principal/credential identity, source IP, timestamps, replication/sync logs, and signing/attestation metadata. Do not delete tags or garbage-collect layers before IR determines what evidence must be retained.

## 4. Runtime Indicators Inside Containers

### 4.1. Abnormal Processes and Commands

Signals requiring investigation:

- Web/API container suddenly spawns a shell (`sh`, `bash`, `ash`, PowerShell) without a debug session/change ticket.
- Process tree includes an interpreter/compiler/downloader absent from the image baseline.
- Process runs from a writable directory such as `/tmp`, `/dev/shm`, a mounted volume, or an unexpected cache directory.
- New binary appears, masquerades as a system process name, or executable is not in the package inventory.
- Application process has altered parent/child relationships, abnormal restart loops, or runs under a different UID/root than baseline.
- Cron/task/scheduled process not part of the workload design.
- Command line shows signs of downloading/extracting/running payloads, reverse shells, credential dumpers, or miners.

A shell process is not automatically a compromise: debug sidecars, init scripts, health tooling, and maintenance jobs can be legitimate. Check owner, image digest, parent process, command, timestamp, change record, and audit session.

### 4.2. Filesystem and Integrity

- Executable, library, startup script, package database, or config file modified outside deployment.
- New file with execute permissions in a writable path.
- `/etc`, application directory, trust store, SSH/config, or cron entries modified without authorization.
- Root filesystem is supposed to be read-only but has unexplained writes.
- Mounted volume/PVC contains files not belonging to the workload.
- Container restarts yet modified files persist in a persistent volume.

`docker diff` or a file integrity monitor can highlight container filesystem changes; however, the ephemeral writable layer is lost when the container is deleted. Preserve evidence before restarting/recreating if the incident requires forensics.

### 4.3. Abnormal Privileges and Namespaces

- Container runs as root or a different user than expected.
- `privileged: true` or sensitive Linux capabilities (e.g., `SYS_ADMIN`, `SYS_PTRACE`, `NET_ADMIN`) added without justification.
- `allowPrivilegeEscalation: true` or seccomp/SELinux/AppArmor disabled.
- Host root, `/var/run/docker.sock`, containerd socket, kubelet paths, or sensitive `/proc`/`/sys` mounted.
- `hostPID`, `hostNetwork`, `hostIPC`, `hostPath`, or device mounts appear outside baseline.
- Windows Pod enables HostProcess outside the platform-agent allowlist.
- Process accesses host namespace, runtime socket, or node API abnormally.

### 4.4. Resource Consumption and Cryptomining Behavior

- Sudden CPU/GPU spike while the workload is not serving requests yet sustains high utilization.
- Unknown process consuming CPU, spawning many threads, or connecting to mining pools.
- Continuous network egress to endpoints unrelated to functionality.
- Abnormal disk writes, file churn, or memory usage.

Resource spikes can also result from traffic, batch jobs, memory leaks, autoscaling, or bugs. Correlate process/network/destination and deployment changes before concluding.

## 5. Network, DNS, and Data Exfiltration Indicators

### 5.1. Abnormal Egress

- Pod calls an IP/domain never seen in baseline or not on the allowlist.
- Connections to newly registered domains, dynamic DNS, proxies/anonymizers, or threat-intel IOCs.
- Sudden egress spike by bytes/flows, especially from workloads with no internet requirement.
- DNS tunneling indicators: long/random subdomains, high query rates, unusual TXT records.
- Direct outbound connections bypassing the egress gateway/service mesh.
- Container scanning internally or connecting to node metadata/service endpoints outside design.

### 5.2. East-West Movement

- Pod calls APIs of another service/namespace without a valid dependency.
- A workload begins connecting to another tenant's database/object storage.
- Lateral traffic from one Pod to multiple nodes, kubelet endpoints, or control-plane endpoints.
- Service account/network identity used from a mismatched source Pod/node.

### 5.3. Data Access and Exfiltration

- Database/object storage audit shows an unusual principal or query.
- API returns more records than baseline; abnormal bulk download or export job.
- Secret/config accessed immediately prior to an egress spike.
- Logs/traces containing credentials or customer data sent to an external endpoint.
- Storage snapshots, backups, or object permissions modified without approval.

Network telemetry often cannot inspect plaintext under TLS; use DNS, flow metadata, destination reputation, workload identity, application audit, and egress controls to piece together the picture. Do not decrypt traffic or access user data without authorization.

## 6. Kubernetes Control Plane, Identity, and Policy Abuse Indicators

### 6.1. API Audit and RBAC

- ServiceAccount makes unusual `list/get/watch secrets` calls.
- Workload identity calls `create pods`, `patch deployments`, `create rolebindings`, or modifies ClusterRoles.
- `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, CSR approval, or `nodes/proxy` used outside duties.
- RoleBinding/ClusterRoleBinding/ServiceAccount created, modified, or deleted outside a GitOps window.
- A group/subject unexpectedly receives `edit`/`admin`/`cluster-admin` privileges.
- API requests from a Pod/SA call control-plane endpoints not in baseline.

### 6.2. Pod and Workload Spec Changes

- Unauthorized change to Deployment/StatefulSet/DaemonSet/Job/CronJob image digest or command.
- `serviceAccountName` changed to a higher-privileged SA.
- `automountServiceAccountToken` enabled on a workload that does not need API access.
- New Secret/ConfigMap/volume mount, hostPath, privileged setting, host namespaces, or HostProcess.
- Node selector/toleration/affinity altered to move a workload onto a sensitive node pool.
- Unknown init container/sidecar added to harvest credentials or proxy traffic.

### 6.3. Admission and Policy Drift

- Pod Security Admission switched from enforce to warn/audit or namespace labels altered.
- Admission webhook deleted or its `failurePolicy`, selector, or endpoint modified.
- ValidatingAdmissionPolicy/OPA/Gatekeeper/Kyverno constraints modified or exceptions broadened.
- NetworkPolicy deleted/patched; namespace labels used by policy selectors altered.
- Runtime security agent/DaemonSet scaled down, disabled, or image changed.

### 6.4. Identity Misuse

- Sudden spike in ServiceAccount token requests.
- Token/audience/subject used from another Pod or unrelated workload.
- Cloud workload identity assume-role/access token used outside expected project/environment.
- gMSA/credentialSpec used outside approved Windows workloads.
- User/group impersonation occurring outside operator workflows.

### 6.5. Events Are Not Sufficient to Replace Audit Logs

Kubernetes Events are useful for inspecting scheduling, pulls, admission, and lifecycle, but they have TTL/retention limits and do not record all API operations. Audit logs are the authoritative source for who called the API, verb/resource, and result—provided the audit policy logs enough detail. Do not conclude "no changes occurred" merely because `kubectl get events` shows no suspicious events.

## 7. Node, Kernel, and Container Runtime Compromise Indicators

### 7.1. Linux Node

- Kubelet/containerd/Docker daemon process or configuration modified outside a patch window.
- Kernel/audit/EDR alerts on unusual modules, eBPF programs, namespaces/cgroups, or syscalls.
- Host file integrity changes in `/etc`, systemd units, kubelet config, container runtime config, or trusted binaries.
- Node has outbound connections not belonging to management/monitoring.
- Multiple Pods on the same node simultaneously exhibit process/network anomalies.
- Runtime socket accessed from an unauthorized workload.
- Node Ready flapping, kubelet restarts, or container runtime errors accompanied by compromise indicators.

### 7.2. Windows Node

- Windows Event Logs/EDR record processes or services not in baseline.
- Container/host process runs as `ContainerAdministrator`/SYSTEM without requirement.
- HostProcess Pod/credentialSpec/gMSA mapping modified.
- Windows Defender/EDR tampering, event log clearing, or service/task persistence indicators.
- Abnormal changes to NTFS ACLs, Secret volumes, node configuration, or container runtime files.
- Node patch/build, kubelet/containerd, or CNI modified outside change control.

### 7.3. Indicators Across Multiple Workloads Simultaneously

If multiple Pods on the same node/zone show abnormal behavior at the same timestamp, investigate the node, runtime, CNI, admission, registry pull, or shared identity before handling individual Pods separately. If multiple clusters share a builder/registry/credential, expand scope to the supply chain and shared control plane.

## 8. Secrets, Cloud Identity, and Data Exposure Indicators

- Secret read or mounted by a workload not in the owner/allowlist.
- Credential appears in command lines, env dumps, logs, crash dumps, build args, or image layers.
- Secret manager logs access from an unusual principal/IP/region.
- Cloud API calls inconsistent with the workload's role/purpose.
- Credential rotation/revocation disabled or IAM/Key Vault/KMS policies altered.
- Database/object storage audit shows bulk read/export, permission changes, or unusual queries.
- New token/certificate/CSR created or approved outside workflow.

**Never place Secret values into IR tickets/chats/logs.** Record the secret reference name, namespace, resource UID/version, principal, access time, and storage system. Only the authorized credential owner/IR decides rotation/revocation and confirms downstream dependencies.

## 9. Signal Correlation: From Anomaly to Compromise Evidence

### 9.1. A Single Signal Is Often Insufficient

For example, a container spawning a shell:

- Could be an approved debug session.
- Could be a legitimate init/entrypoint script.
- Could be an operator performing maintenance.
- Could be an attacker running commands after exploiting the application.

To evaluate, correlate with identity, parent process, image digest, deployment revision, time, network egress, and audit trail. Independent signals can become strong evidence when they point together to a chain of actions.

### 9.2. Confidence Model

| Level | Description | Example |
| --- | --- | --- |
| Low confidence | Baseline deviation, unclear cause | CPU spike, new process but within a change window |
| Medium confidence | Anomalous behavior, actor/impact unconfirmed | Unexpected shell + unusual DNS; unclear token access |
| High confidence | Multiple independent sources corroborate unauthorized action | Audit logs SA accessing Secrets + unusual Pod egress at the same time |
| Confirmed | Proof of success or forensic verification | Malicious image executed; unauthorized RBAC binding created; data export confirmed |

This is a guiding model, not a statistical scoring scale. Do not delay escalation when a single high-impact indicator meets activation criteria.

### 9.3. Correlation Keys

Use the following keys to join data:

- UTC timestamp and source time offset.
- Cluster ID, namespace, Pod UID, container ID, node name/UID.
- Image repository, index digest, child digest, and imageID/runtime reference.
- ServiceAccount username, user/groups, cloud principal.
- Source/destination IP, DNS query, service name, flow ID.
- Deployment/ReplicaSet/Job UID, revision, Git commit, CI run ID.
- Kubernetes audit event ID, registry event ID, EDR/Falco/runtime alert ID.

Do not join solely on Pod name: a Pod can be deleted/recreated with the same name but a different UID/container ID.

### 9.4. Concerning Signal Combinations

| Combination | Assessment | Escalation |
| --- | --- | --- |
| Web process spawns shell with no ticket + new binary + IOC egress | Suspected RCE/payload execution | Immediate IR, preserve process/filesystem/network |
| SA calls list Secrets + new Pod spec + bulk data egress | Suspected credential/data compromise | High SEV, identity/data owners |
| Unauthorized registry push + digest mismatch + image already running | Supply-chain compromise with runtime impact | Halt promotion, open incident |
| Privileged Pod + hostPath/runtime socket + node EDR alert | Suspected host boundary breach | Node/cluster incident |
| Windows HostProcess outside allowlist + node service changes | Suspected Windows host compromise | Windows node IR, isolate per plan |
| Critical CVE with no exploit evidence, low workload exposure | Vulnerability finding | Vulnerability response; monitor threat intelligence |

### 9.5. Evaluate Disconfirming Signals as Well

A hypothesis must be tested against both supporting and refuting evidence. For example, a shell process spawned during a maintenance window with a ticket, matching operator identity, expected image, and full audit session can lower confidence. However, a ticket alone does not prove every command in the session was legitimate; verify scope, actor, target, and timestamp.

## 10. Incident Activation Criteria and Severity Levels

### 10.1. Activate Immediately When Any Condition Holds

Notify IR/Incident Commander immediately via the organization's emergency channel if:

1. There is evidence of unauthorized code running in a production container, Pod, or node.
2. There are indicators that node/host kernel, kubelet, container runtime, or control plane is controlled.
3. A credential/ServiceAccount/cloud identity is misused or at risk of accessing sensitive assets with concrete evidence.
4. Registry/build/signing pipeline is compromised or an unauthorized image has been deployed.
5. There are indicators of data exfiltration, unauthorized bulk access, ransomware/destructive behavior, or tenant/customer impact.
6. Admission/RBAC/network guardrails are disabled or modified without authorization while an actor can exploit them.
7. Multiple workloads/clusters share the same IOC, shared credential, or suspicious image digest.
8. Active exploitation is underway or persistence has been established, even if full scope is not yet determined.

These conditions do not require the analyst to prove the entire attack chain before opening an incident. The goal is to engage the right people, preserve evidence, and assess impact quickly.

### 10.2. Do Not Necessarily Open a Security Incident Solely Because

- An image has a CVE without exploitation indicators; still remediate the vulnerability per SLA.
- A Pod crashes/restarts/OOMs without accompanying security behavior.
- A shell/process is fully explained by a change record, owner, and complete audit.
- A scanner/EDR rule reports an unsupported platform or missing coverage; this is a security control gap, which can become an incident if it leads to exposure/exploitation.
- A single failed login or API 403 occurs with no successful action.

When in doubt, create a suspected incident/triage record per policy rather than closing the alert without documenting rationale.

### 10.3. Sample Severity Matrix

An organization's official severity levels may differ; the following table is a sample classification template to map to actual on-call/SLAs:

| Level | Impact / indicators | Container example | Response |
| --- | --- | --- | --- |
| **SEV-1 Critical** | Widespread active compromise, control-plane/node compromise, sensitive data exfiltration, ransomware/destructive, multi-tenant/region | Runtime escape with host access indicators; signing/registry compromise affecting production fleet | Activate major incident, immediate IC, emergency containment per authority, notify leadership/legal/compliance |
| **SEV-2 High** | Production workload/identity compromise potentially impacting critical data or services; blast radius unclear | SA reading Secrets without authorization; malicious image running in a production namespace | IR lead + platform/app owner; prioritize evidence and containment within short deadline |
| **SEV-3 Moderate** | Single workload/namespace suspected, limited impact, no observed data/host compromise | Unusual shell/egress in one Pod, success unverified | Time-boxed triage, verify IOCs, check credentials/adjacent workloads |
| **SEV-4 Low / Security event** | Policy violation or weak signal, no compromise evidence, limited scope | Container running as root due to misconfiguration; unexploited CVE | Log finding, remediation SLA, monitor and escalate severity if evidence emerges |

### 10.4. Severity Modifiers

- **Impact:** availability, integrity, confidentiality, safety, customer trust.
- **Scope:** single container, namespace, node, cluster, region, or fleet.
- **Data sensitivity:** secrets, signing keys, personal/customer/regulated data.
- **Privilege:** root, privileged, host access, cluster-admin, cloud admin.
- **Persistence:** image backdoor, startup script, RBAC binding, node service, CI workflow.
- **Exploitability:** attacker-controlled entry point, public exposure, known exploited vulnerability.
- **Confidence:** independent evidence sources, verified action, audit success/failure.
- **Business context:** production criticality, multi-tenant, regulatory/contractual obligations.

Do not substitute a single numeric score for judgment. A dev workload holding production signing key permissions can warrant high severity; a production Pod restart loop may merely be an availability bug.

### 10.5. Escalation Rules

- Any new evidence of credential use, lateral movement, host access, or data exfiltration requires re-evaluating severity upward.
- When blast radius is unknown, provisionally classify according to the highest plausible impact scenario supported by current evidence; downgrade only once narrow scope is proven.
- If an incident affects a shared builder, registry, node image, or shared ServiceAccount, expand scope to all affected consumers.
- Downgrade severity only when IC/IR lead explicitly documents evidence and rationale.

## 11. Who Decides and Who Executes?

### 11.1. Minimum Roles

| Role | Responsibilities |
| --- | --- |
| Incident Commander (IC) | Decides severity/priority, assignments, containment trade-offs, status, and incident closure |
| IR/Security lead | Technical triage, hypotheses, evidence, threat hunting, and remediation verification |
| Platform/Kubernetes owner | API audit, RBAC, admission, node/CRI/CNI, cluster containment |
| Application owner | Business impact, application logs, dependencies, recovery, and functional tests |
| Registry/CI owner | Image digest, build provenance, push/pull audit, signing, and promotion |
| Cloud/Identity owner | Revoke/rotate credentials, IAM/gMSA/secret manager, downstream access |
| SRE/Operations | Availability, traffic routing, canary/rollback, service communications |
| Scribe/Coordinator | Timeline, decision log, action owners, evidence references, and handoffs |
| Legal/Privacy/Compliance/Communications | Assess notification obligations, personal data, contracts, and external statements |

One person may wear multiple hats in smaller organizations, but decisions and executors must still be explicitly recorded. The discoverer must not unilaterally delete evidence or alter production policies outside their authority.

### 11.2. When to Notify Stakeholders

- Production/customer impact or potential data breach: IC notifies leadership and privacy/legal/compliance per policy.
- Shared node/cluster/registry/build system: notify platform and supply-chain owners.
- Cloud identity/Secret access: notify credential owner, cloud security, and data owner.
- Third-party image/base image/vendor compromise: open vendor coordination channel per contract and evidence.
- Multi-tenant cluster: assess other tenants sharing the same node, secret, service account, or image exposure.

Do not post IOCs, customer data, tokens, or unapproved investigation details in public channels.

## 12. Pre-Incident Preparation (Prepare)

### 12.1. Rapidly Queryable Inventory

Maintain readiness of:

- Cluster/node inventory: version, OS, arch, region, account, node pools, runtime, CNI/CSI.
- Workload inventory: owner, namespace, ServiceAccount, image index/child digest, exposure, data sensitivity.
- Registry inventory: repository, immutable digest, signing policy, pull/push identities.
- Dependency/secret inventory: Secret references, external secret manager, cloud IAM roles, databases.
- Security controls: Pod Security labels, admission policies, NetworkPolicies, runtime agents, EDR.
- Contacts: IC/on-call, app/platform/registry/cloud/data owners, legal/privacy, vendor contacts.

### 12.2. Required Logging and Telemetry

| Source | Required fields | Purpose |
| --- | --- | --- |
| Kubernetes audit | user/groups, verb, resource/subresource, namespace/name, source, response, timestamp | Determine who called the API and whether the request succeeded |
| Kubernetes Events | Pod scheduling, image pull, admission, restart, node lifecycle | Lifecycle triage |
| Runtime detection | process tree, container ID, image digest, UID, syscall/event, node | Detect execution/privilege anomalies |
| Node EDR/OS audit | process, service, file integrity, kernel/Windows events, network | Detect host compromise |
| CNI/Network | DNS, source/destination, ports, bytes, policy verdict | Lateral movement/egress |
| Registry | push/pull/delete, principal, digest, source, timestamp | Supply-chain and artifact access |
| CI/CD | actor, workflow, commit, builder, materials, secret access, attestation | Verify build integrity |
| Cloud/IAM | principal, token issuance, role assumption, data access | Credential misuse/data access |
| Application/data | auth events, tenant, query/export, error and business events | Impact assessment |

### 12.3. Time Synchronization and Retention

- Use UTC in the incident timeline; retain original timezone/source timestamp.
- Synchronize NTP/time services across nodes, CI runners, registries, and log backends.
- Store audit/security logs centrally, access-controlled, and tamper-resistant per policy.
- Retention must be long enough to uncover initial access and scheduled jobs, not just a few hours.
- Verify fast query capability by Pod UID/container ID/digest/identity.
- Document which sources lack auditing or coverage; do not interpret missing logs as "no activity."

### 12.4. Tools and Break-Glass Access

Prepare read-only kubeconfig/registry access, approved forensic tooling, a secure evidence store, immutable log export, hash utilities, an incident ticket template, and a contact tree. Break-glass identities must have MFA/approval, auditing, time limits, and revocation procedures. Do not use day-to-day admin kubeconfigs for every analyst.

### 12.5. Rehearsed Runbooks

At minimum, maintain runbooks for:

- Compromised Pod/container, suspected RCE.
- ServiceAccount token/Secrets compromise.
- RBAC/admission/network policy tampering.
- Node/runtime/kernel compromise.
- Registry/image/signing/CI compromise.
- Data exfiltration and cloud identity abuse.
- Windows HostProcess/Windows node incident.

Each runbook must include triggers, owners, read-only checks, evidence requirements, containment options, rollback, communications, and closure criteria.

## 13. Initial Triage Process

### 13.1. Goals for the First 15 Minutes

The initial goal is not to prove every technical detail. You must:

1. Identify who is taking intake and the IC/on-call.
2. Confirm alert/source, timestamp, and environment.
3. Record cluster, namespace, workload, Pod UID, node, container ID, and image digest if available.
4. Check whether the action succeeded (e.g., HTTP/API status, audit response).
5. Estimate blast radius, data sensitivity, and privilege.
6. Decide suspected incident/confirmed incident, severity, and escalation.
7. Preserve evidence that could be lost if the Pod/container restarts or is deleted.

### 13.2. Triage Question Set

| Category | Questions |
| --- | --- |
| Identity | Which user/SA/group/cloud principal acted? Was there impersonation? |
| Execution | Which process/command ran? Parent? Image digest? User/UID? |
| Target | Which Pod/container/node/resource/tenant? |
| Result | Did the request succeed or get denied? Was the File/Secret/data actually accessed? |
| Network | Source/destination/domain/bytes/time? Egress via gateway or direct? |
| Change | Is there a deployment/PR/maintenance window/change ticket? |
| Scope | Are there other Pods on the same node/image/SA/registry/CI identity? |
| Persistence | Are there remaining workload/role/volume/host/service/CI changes? |
| Impact | Availability, integrity, confidentiality, tenant/customer? |
| Evidence | Which logs/audits/snapshots remain, who holds them, could they be lost on restart? |

### 13.3. Kubernetes Read-Only Triage

The following commands only read metadata/status in a sandbox cluster or authorized production scope. Replace namespace/Pod names with verified values:

~~~sh
# Pod information, node, and image reference.
kubectl -n payments get pod api-7d9f6c7d9b-abcde -o wide
kubectl -n payments describe pod api-7d9f6c7d9b-abcde

# Metadata, spec, and container status; output must be redacted before sharing.
kubectl -n payments get pod api-7d9f6c7d9b-abcde -o yaml

# Current and previous container logs (if available); do not dump env/secrets.
kubectl -n payments logs api-7d9f6c7d9b-abcde --all-containers --since=30m
kubectl -n payments logs api-7d9f6c7d9b-abcde -c api --previous --since=30m

# Recent events; Events do not replace audit logs.
kubectl -n payments get events --sort-by=.metadata.creationTimestamp

# Pod template and rollout history metadata.
kubectl -n payments get deployment api -o yaml
kubectl -n payments rollout history deployment/api
~~~

**Note:** Pod YAML/describe/logs may contain environment values, URLs, annotations, or sensitive data mislogged by the application. Read only when authorized, redact before attaching to tickets, and do not use `kubectl get secrets -o yaml`.

### 13.4. Recording Container Identity and Image

~~~sh
kubectl -n payments get pod api-7d9f6c7d9b-abcde \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.image}{"\t"}{.imageID}{"\n"}{end}'
~~~

Save Pod UID, node, SA, containerID, image reference, and imageID; runtimes may format `imageID` differently. Correlate with registry root/child digests; do not assume `imageID` is always the child manifest digest without verifying via runtime/registry evidence.

### 13.5. Docker Standalone Read-Only Triage

On an authorized Docker host, the following commands assist with collecting metadata:

~~~sh
docker ps --no-trunc
docker inspect <container-id>
docker logs --timestamps --since 30m <container-id>
docker stats --no-stream <container-id>
docker diff <container-id>
docker image inspect <image-id>
docker network inspect <network-name>
docker events --since 30m
~~~

`docker inspect` may contain env variables, mount paths, labels, and secrets if misconfigured by an operator; redact before exporting. `docker diff` only shows filesystem layer changes per runtime capability and does not replace a forensic snapshot. Do not run `docker rm`, `docker system prune`, `docker image prune`, `docker compose down`, or restart before evidence is preserved and IC approves.

### 13.6. Checking Registry and Supply-Chain Evidence

- Resolve image tag to immutable index digest.
- Fetch raw index/manifest bytes and child digest by platform.
- Verify signature/attestation identity, subject digest, source revision, and builder.
- Cross-check SBOM/scan against child digest and scanner database timestamp.
- Inspect registry push/pull/delete audit by principal/source/time.
- Compare against release record/GitOps desired state and node imageID.

Do not pull or run a suspicious image on an analyst machine holding credentials; use an isolated forensic environment and approved copies.

## 14. Evidence Preservation and Chain of Custody

### 14.1. Why Preserve Before Making Changes?

Restarting/recreating a Pod can lose process state, ephemeral filesystem, and container ID. Deleting a container can destroy its writable layer. Draining/rebooting a node can wipe volatile data. Rotating/revoking credentials can alter state and complicate reconstruction. However, if ongoing risk threatens data/hosts, the IC may prioritize immediate containment; document the rationale and any evidence that could not be preserved.

### 14.2. Evidence Priority Order

Depending on the incident, consider:

1. **Volatile:** alert context, process tree, network connections, active sessions, runtime state, memory/ephemeral data collected by the forensic team.
2. **Short-lived:** container logs, Kubernetes Events, ephemeral writable layer, node-local runtime metadata.
3. **Durable:** audit logs, registry events, CI logs, image manifests/digests, SBOM, provenance, Git history, cloud audit, storage logs.
4. **Business evidence:** app logs, database audit, transaction IDs, customer impact, and support records.

Do not attempt to take memory dumps/host forensics with an insufficiently privileged account; hand off to an authorized IR/forensics team.

### 14.3. Evidence Manifest

Each evidence item needs:

| Field | Example |
| --- | --- |
| Evidence ID | `EV-2026-0042-001` |
| Source | Kubernetes audit export / registry event / Pod log |
| Object identity | Cluster, namespace, Pod UID, node, digest |
| Collected by | Name/role or responder ID |
| Collected at | UTC timestamp |
| Source timestamp | UTC + original timezone if applicable |
| Method/tool | Tool/version, command, or API |
| Scope | Query window, selectors, fields |
| Integrity | SHA-256 hash of the exported file |
| Storage | Evidence store path/reference, access group |
| Transfer | Handoff giver/receiver, timestamp, approval |
| Redaction | Fields removed and rationale |

### 14.4. Computing Hashes and Protecting Files

On an authorized export stored in a dedicated evidence directory:

~~~sh
# Windows PowerShell example:
Get-FileHash -Algorithm SHA256 -LiteralPath .\evidence\audit-export.json

# Linux example:
sha256sum ./evidence/audit-export.json
~~~

A hash only proves the file has not changed since hashing; it does not prove the original content is truthful or that the collection source was valid. Record tool/source, timestamp, and access controls, and keep the original read-only/immutable. Do not modify the original file to redact; create a separate redacted copy and maintain mapping/approval.

### 14.5. Protecting Sensitive Data in Evidence

- Do not store tokens, passwords, private keys, Secret values, kubeconfigs, or customer payloads unnecessarily.
- If logs contain credentials, restrict access, create a redacted copy, and notify the credential owner to rotate.
- Collect only the minimum data needed to test the hypothesis; do not dump an entire namespace/cluster unnecessarily.
- Use encryption at rest/in transit, access logging, retention, and deletion policies.
- Do not share raw evidence in chat/public issues or unapproved emails.

### 14.6. Incident Timeline and Decision Log

Record milestones:

~~~text
UTC TIME | EVENT / EVIDENCE ID | OBSERVATION | DECISION | OWNER
---------|---------------------|-------------|----------|------
10:02:11 | ALERT-...           | shell process in Pod UID ... | suspected | IR
10:05:40 | AUDIT-...           | SA list secrets allowed | SEV-2 | IC
10:09:00 | REG-...             | image digest differs from release | scope expanded | Registry
10:14:20 | DEC-...             | pause rollout approved | containment | Platform
10:26:03 | EV-...              | evidence export hashed | preserve | Scribe
~~~

Distinguish observation (what logs prove), hypothesis, and decision. Do not rewrite the timeline by deleting inconvenient events; add a timestamped/authored correction entry.

## 15. Containment: Limiting Impact While Preserving Investigative Capability

### 15.1. Containment Goals

- Prevent the attacker from continuing to access data/credentials/control plane.
- Reduce lateral movement and spread.
- Block abused images/identities.
- Maintain essential services where feasible.
- Preserve evidence and the ability to determine root cause.

Containment does not mean malware/persistence has been eliminated. A deleted Pod may be recreated by its controller from an image that is still malicious; an SA whose token was deleted may still hold cloud credentials or other Secrets.

### 15.2. Containment Scopes

| Scope | Example actions to consider | Risks/conditions |
| --- | --- | --- |
| Request/traffic | Block ingress/egress route, rate limit, disable endpoint | Affects availability; retain flow evidence |
| Workload | Pause rollout, remove from Service endpoints, scale/canary isolate | Do not delete Pod before preserving; controller may recreate |
| Namespace | Apply quarantine NetworkPolicy/egress deny, restrict workload changes | NetworkPolicy requires CNI enforcement; avoid locking out IR |
| Identity | Revoke/rotate token/secret, disable compromised principal | Must know downstream dependencies and rotation order |
| Registry | Halt promotion, block digest/tag, revoke push identity | Do not garbage-collect images/layers needed for investigation |
| Node | Cordon, isolate network, preserve disk/memory, replace node after forensics | Cordon does not stop running Pods; drain can destroy evidence |
| Cluster/control plane | Restrict API access, protect admission/audit, escalate to provider | Broad impact; IC/platform authority only |

### 15.3. Kubernetes Workload Containment

Before acting, the IC/platform owner determines whether to:

- Remove workload from traffic via service/ingress/gateway routing.
- Pause deployment rollout to prevent a new version from spreading.
- Apply network isolation/namespace quarantine per CNI support.
- Suspend job/cron triggers to prevent spawning additional instances.
- Restrict RBAC or revoke abused credentials.
- Cordon node if node compromise indicators exist alongside an evidence/evacuation plan.

Do not treat `kubectl delete pod` as the default containment measure. Deployment/DaemonSet/Job controllers can recreate the Pod while wiping ephemeral evidence. `kubectl cordon` only prevents scheduling new Pods onto the node; it does not isolate the network or stop running Pods. Drain/reboot requires an IC/platform decision and an evidence plan.

### 15.4. NetworkPolicy Quarantine

NetworkPolicy can restrict Pod traffic when the CNI supports and enforces policies. A deny-all policy for a namespace can also cut off DNS, logging, control channels, and IR access; design allowlists for forensic/management channels or isolate at an external network layer. Do not apply policies arbitrarily to production.

~~~yaml
# Illustrative sample for a sandbox namespace; confirm CNI support.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine-demo
  namespace: incident-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This sample denies ingress/egress per NetworkPolicy semantics when enforced by the CNI. It does not block traffic to host/network paths outside the CNI model and does not guarantee all node traffic is isolated. Use only in a sandbox.

### 15.5. Docker Standalone Containment

On an authorized Docker host, it may be necessary to block traffic at the firewall/orchestrator or remove the container from the load balancer. Do not run `docker rm -f` or restart before evidence is collected. `docker pause` freezes processes but can affect evidence/availability and does not replace network isolation; only the forensic/IR lead decides.

### 15.6. Identity Containment

When credentials may be exposed:

1. Identify credential class: Kubernetes SA token, cloud federated token, database password, registry token, signing key, gMSA/AD credential.
2. Identify principal, audience, expiry, scopes, resources, and consumers.
3. Choose revoke/rotate order to avoid outages and preserve audit attribution.
4. Replace the secret in the source of truth/secret manager and update workloads per change plan.
5. Verify the old credential is no longer accepted and downstream sessions/tokens are revoked where the provider supports it.
6. Monitor for any usage attempts after the revocation timestamp.

Do not merely delete a Kubernetes Secret if the underlying credential remains active in the database/cloud/registry.

### 15.7. Registry/Build Containment

- Pause promotion or quarantine the digest per registry capabilities.
- Disable/rotate compromised push credentials/signing identities.
- Preserve image manifest/layers, logs, and attestations.
- Verify other images sharing the same builder/repository/identity within the time window.
- Publish a clean digest from a trusted pipeline after root cause is resolved.
- Do not overwrite evidence tags or delete malicious images before copying/hashing and obtaining approval.

## 16. Eradication: Eliminating Root Cause and Persistence

### 16.1. Do Not Just Delete Containers

Attackers may leave persistence in:

- Image/base image or registry tag/manifest.
- Deployment/DaemonSet/Job/CronJob/sidecar/init container.
- RBAC Role/RoleBinding/ClusterRoleBinding/ServiceAccount.
- Secret, cloud IAM role, access key, gMSA/credentialSpec.
- PVC, object storage, database scheduled job, or application plugin.
- Node systemd/service/task, kubelet/container runtime config, host binaries.
- CI workflow, runner image, dependency mirror, signing identity.
- Admission webhook/policy exception, NetworkPolicy, or namespace labels.

### 16.2. Eradication Process

1. Finalize IOCs, initial access hypothesis, affected identities, and affected artifact digests.
2. Fix the root issue in source/CI/base image/dependency or application.
3. Revoke/rotate all potentially exposed credentials, including downstream tokens.
4. Remove unauthorized workloads, bindings, webhook/policy changes, and persistence after preserving evidence.
5. Rebuild nodes from trusted images if node/host integrity cannot be trusted.
6. Rebuild application images from clean source/base/builders; never reuse writable layers.
7. Recreate affected workloads from verified immutable digests.
8. Scan other namespaces/clusters/registries sharing the same image, builder, credential, or identity.

### 16.3. Handling Node Compromise

If there is evidence of kernel/runtime/host tampering, do not assume "deleting the Pod cleans it." The node may need isolation, forensic snapshotting, and rebuilding/reimaging from a trusted source and rejoining per platform runbook. Check kubelet credentials, node certificates, runtime sockets, host network, persistent volumes, and neighboring Pods. Provider-managed control plane/worker nodes require escalation via the cloud/provider process.

### 16.4. Handling Registry or Build Compromise

- Inspect signing identities, OIDC trust conditions, runner credentials, protected branches, and pipeline permissions.
- Revoke signing keys/identities per procedure; issue new trust policies/keys and handle old signatures per policy.
- Identify all artifacts signed/pushed within the compromise window.
- Rebuild/re-sign from trusted commits and isolated builders.
- Verify index/child digests, SBOM/provenance, base image digests, and promotion paths.
- Locate old image digests across all clusters/regions and plan redeployment.

### 16.5. Do Not Destroy Evidence to Achieve a "Clean" State

Retain forensic copies of the image, container layer, logs, and node snapshots under chain of custody. Build clean artifacts in a separate pipeline; never patch a suspect image in place and continue using it. Clearly record which artifacts are evidence and which are authorized to run in production.

## 17. Recovery: Verified Service Restoration

### 17.1. Prerequisites Before Returning Workloads to Service

- Root cause is fixed or has an IC/security-owner-approved mitigation.
- Image is built from trusted source/base/builder and digest-pinned.
- Signature, provenance, SBOM, and vulnerability scan are verified.
- No unauthorized RBAC bindings, ServiceAccounts, Secrets, admission exceptions, or workloads remain.
- Credentials have been rotated/revoked and confirmed by downstream consumers.
- Node/cluster integrity is verified; untrusted nodes have been rebuilt/rejoined properly.
- NetworkPolicy/egress, Pod Security, and runtime monitoring are restored in enforce mode.
- Data integrity/backup/restore is confirmed if databases/storage were affected.

### 17.2. Safe Rollout

1. Deploy a canary to a representative node pool/namespace matching OS/architecture.
2. Verify image digest/child digest and runtime identity.
3. Check health, latency, error rate, business transactions, and security telemetry.
4. Gradually shift traffic according to defined rollback thresholds.
5. Monitor old IOCs/alerts and new behavior during an observation window.
6. Expand rollout after owner/IC confirmation.

### 17.3. Post-Recovery Verification

- No unexplained process/file/network anomalies.
- API audit shows no unauthorized actions; required permissions function properly.
- No unauthorized Secret reads/assume-role calls after rotation.
- Registry tag/digest/signature/provenance match the release.
- Node security agents and logs have coverage.
- SLOs and data integrity are at normal levels.
- Rollback artifact/digest and incident contacts are ready.

### 17.4. Do Not Conclude "Clean" Simply Because Alerts Disappeared

Alerts can disappear when a Pod restarts, a node shuts down, or an agent is disabled. Close an incident only after verifying root cause, persistence, credential exposure, scope, remediation, and telemetry. If audit/EDR coverage is missing, record residual uncertainty and an owner for follow-up.

## 18. Post-Incident Review and Control Improvements

### 18.1. Blameless Review

Post-incident reviews focus on systemic conditions that allowed the incident to happen or persist: insufficient least privilege, missing logging, non-immutable registry policies, overly broad CI credentials, slow node patching, admission exceptions, unclear runbooks, or delayed escalation.

### 18.2. Retrospective Questions

1. What was the initial access vector? Is there evidence or only a hypothesis?
2. Which detection source fired first? How long elapsed between initial access and detection?
3. Did the alert provide enough context to identify Pod/node/image/identity?
4. Were there false negatives due to missing runtime, audit, Windows/ARM coverage, or log retention?
5. Who decided severity and did escalation occur on time?
6. What evidence was lost during restart/delete/rotate? How can preparation be improved?
7. Did containment reduce blast radius or cause unnecessary outages?
8. Which credentials were exposed? Were any downstream dependencies missed?
9. Are image/registry/build provenance trustworthy?
10. Was persistence left in RBAC, CI, nodes, registries, volumes, or cloud IAM?
11. Did recovery verify digests, identities, data integrity, and security controls?
12. Which action items have owners, deadlines, success metrics, and verification?

### 18.3. Improvement Metrics

| Metric | Meaning |
| --- | --- |
| MTTD | Time from initial malicious activity (evidence-based estimate) to detection |
| MTTA | Time from alert to responder acknowledgement |
| MTTC | Time from confirmation to effective containment |
| MTTR | Time to restore services and controls |
| Evidence completeness | Percentage of incidents with Pod UID, image digest, identity, timeline, and audit refs |
| Coverage | Percentage of nodes/workloads/OS/arch with runtime and audit telemetry |
| Credential rotation completion | Percentage of affected credentials revoked/rotated and downstream-validated |
| Recurrence rate | Percentage of incidents recurring with the same root cause/control gap |

Define start/stop times consistently; do not use metrics to incentivize unsafe containment or hiding incidents.

## 19. Lab A — Signal Classification from Synthetic Logs

### 19.1. Objective

Learners distinguish events, alerts, suspected compromises, and confirmed incidents using synthetic logs. This lab does not access real clusters, registries, or systems; there are no payloads or credentials.

### 19.2. Synthetic Dataset

~~~text
2026-12-01T10:00:00Z app=orders pod=orders-api-7f9 uid=POD-A event=container_started image=sha256:111... actor=deployment-controller
2026-12-01T10:03:12Z app=orders pod=orders-api-7f9 uid=POD-A event=process_exec process=/bin/sh parent=/app/server actor=unknown
2026-12-01T10:03:14Z app=orders pod=orders-api-7f9 uid=POD-A event=dns_query domain=telemetry.example.invalid actor=container
2026-12-01T10:03:18Z app=orders pod=orders-api-7f9 uid=POD-A event=egress bytes=8400000 destination=203.0.113.44
2026-12-01T10:04:01Z app=orders pod=orders-api-7f9 uid=POD-A event=audit user=system:serviceaccount:orders:orders-api verb=list resource=secrets response=200
2026-12-01T10:05:00Z app=orders pod=orders-api-7f9 uid=POD-A event=alert rule=unexpected_shell_and_egress severity=high
2026-12-01T10:07:00Z app=orders pod=orders-api-7f9 uid=POD-A event=change_record id=CHG-0000 status=unknown
2026-12-01T10:12:00Z app=orders pod=orders-api-7f9 uid=POD-A event=deployment_change image=sha256:222... actor=unknown
~~~

The IPs/domains and IDs are documentation-only examples. The `.invalid` domain and IPs belong to the documentation block `203.0.113.0/24`; do not treat them as real IOCs.

### 19.3. Tasks

1. Distinguish which events are normal, anomalous, alerts, and verifiable evidence.
2. Name three correlation keys to use.
3. Identify which API action succeeded based on status in the logs.
4. Explain why Secret data exfiltration cannot yet be concluded solely from `list secrets`.
5. Decide whether to activate a suspected incident and determine the initial severity.
6. List evidence to preserve before Pod restart/recreation.
7. State an alternative hypothesis and evidence that could refute the compromise hypothesis.

### 19.4. Analysis Guide

The sequence unexpected shell → DNS/egress spike → ServiceAccount listing Secrets with response 200 → image digest changing via an unknown actor is a **high-confidence suspected compromise**. Activate IR per organizational criteria—at least SEV-2 in a production example—because there is process execution, a successful API request, and egress tied to the same Pod UID/time window. However, an audit record of `list secrets` does not prove the caller read every Secret payload or that data left the cluster; inspect audit details, API semantics, logs, and downstream data access.

### 19.5. PASS Criteria

Learners clearly distinguish observation/hypothesis/decision, avoid claiming exfiltration without evidence, escalate promptly, and do not delete the Pod to "clean up."

## 20. Lab B — Read-Only Triage in a Kubernetes Sandbox

### 20.1. Objective

Produce a triage ticket based on Pod metadata, events, and logs in an authorized sandbox namespace. Do not read Secret data, run exec, modify workloads, or cordon/drain nodes.

### 20.2. Prerequisites

- Kubeconfig pointing to the right sandbox; record context/cluster.
- Namespace and Pod provided by the instructor.
- Permissions limited to get/list/describe/logs for the lab scope.
- Output saved in an access-controlled lab/evidence directory, never committed to a repo.

### 20.3. Read-Only Commands

~~~sh
kubectl config current-context
kubectl -n incident-lab get pods -o wide
kubectl -n incident-lab describe pod <pod-name>
kubectl -n incident-lab get pod <pod-name> -o json
kubectl -n incident-lab logs <pod-name> --all-containers --since=15m
kubectl -n incident-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n incident-lab get deployment -o wide
kubectl get nodes -o wide
~~~

`-o json`/`describe` can expose annotations, env references, and internal metadata. Save only necessary fields and redact before sharing. If node read access is not granted, record node evidence as `NOT AVAILABLE` and ask the platform owner.

### 20.4. Triage Ticket

~~~text
LAB B — KUBERNETES READ-ONLY TRIAGE
Context / cluster:
Namespace:
Pod name / UID:
Container name / containerID:
Node:
ServiceAccount:
Image reference / imageID:
Restart count / last termination:
Recent events:
Relevant log time window:
Unexpected process/network indicators:
Deployment revision / change record:
Evidence IDs and redactions:
Initial classification:
Severity / activation decision:
Unknowns and owner:
~~~

### 20.5. PASS Conditions

The ticket includes full identity, Pod UID, node, image, and timestamps; distinguishes `image` from `imageID`; contains no Secret values/tokens; and executes no mutate/exec commands. If a field cannot be read, record `UNKNOWN` and the owner.

## 21. Lab C — Docker Host Read-Only Evidence Collection

### 21.1. Objective

Practice collecting standalone container metadata from a Docker sandbox. This lab does not stop/delete containers, read host secrets, install agents, or pull suspicious images.

### 21.2. Observation Commands

~~~sh
docker context show
docker ps --no-trunc
docker inspect <container-id>
docker logs --timestamps --since 15m <container-id>
docker stats --no-stream <container-id>
docker diff <container-id>
docker image inspect <image-id>
docker network inspect <network-name>
~~~

Do not run `docker exec` to look for tokens/credentials. If `docker inspect` contains environment secrets, do not copy raw output into a ticket; create a redacted copy. Do not call `docker stop`, `docker rm`, prune, or restart.

### 21.3. Tasks

1. Record necessary container ID, image ID, image tag, command, user, mounts, and networks.
2. Compare process/config against the baseline provided by the instructor.
3. Record filesystem changes reported by `docker diff` and state the limitations of the output.
4. Identify what information would be lost if the container were deleted.
5. Create an evidence manifest, hash the redacted export, and record collector/time/tool.

### 21.4. PASS Criteria

Evidence is minimized, redacted, hashed, and accompanied by chain of custody. Learners explain that `docker diff` is not full memory/host forensics and do not delete the container.

## 22. Lab D — Tabletop: Suspected ServiceAccount/Secret Abuse

### 22.1. Scenario

Namespace `payments` runs workload `invoice-api` using ServiceAccount `invoice-reader`. Synthetic audit records:

- Pod UID `POD-77` calls `list secrets` in the namespace and receives response 200.
- In the same time window, the Pod spawns an unexpected process and egress bytes spike.
- RoleBinding `invoice-debug` is added outside the GitOps pipeline.
- Normally the application only needs `get configmaps` and accesses the database with credentials supplied by a secret manager.
- There is not yet evidence that a specific Secret payload was read or the database was accessed.

### 22.2. Tasks

1. Should an incident be activated? Select initial severity and explain.
2. What evidence must be preserved before a Pod restart?
3. Who are the IC, IR lead, platform owner, credential owner, and data owner?
4. What does a successful `list secrets` prove and what does it not prove?
5. Which RoleBindings, creating actor, and modified workload templates must be checked?
6. Which containment reduces risk while preserving service and evidence?
7. Which credentials need rotation/revocation, and in what order?
8. How do you verify after containment and recovery?

### 22.3. Reference Response

Activate a suspected/confirmed incident per policy—severity typically SEV-2 due to successful API access, process/egress anomalies, and an unauthorized binding. Preserve Pod UID/containerID/image, audit logs, binding object/resourceVersion, registry digest, network flows, and application/data logs. IC assigns platform/security/identity/data owners.

Containment can include pausing rollout, removing the Pod from traffic, controlled egress isolation, restricting the abnormal RBAC binding, and rotating potentially exposed credentials after identifying consumers. Do not merely delete the Secret or Pod; inspect downstream database/cloud/registry sessions. Scale/recreate from a clean digest only after root cause/persistence are addressed.

### 22.4. Rubric

| Criterion | Points |
| --- | ---: |
| Justified activation and severity | 2 |
| Evidence preservation/chain of custody | 2 |
| Distinguish API access from confirmed data exfiltration | 2 |
| Containment and credential rotation with owners | 2 |
| Recovery verification and follow-up | 2 |
| **Total** | **10** |

## 23. Lab E — Registry Digest Mismatch and Image Supply-Chain Incident

### 23.1. Scenario

The approved production deployment uses index digest `sha256:INDEX-A`. Registry audit records push actor `unknown-ci` updating the same tag name to point to `sha256:INDEX-B`. A subset of Pods is already running `INDEX-B`; signature verification fails and the child image digest is absent from the SBOM catalog. There is no data showing whether the attacker executed a payload.

### 23.2. Tasks

1. Is this an incident or just a vulnerability finding? Explain.
2. Who must be notified: registry, CI, security, platform, app owner?
3. What registry manifest bytes, push logs, and signing/CI evidence must be preserved?
4. How do you find all workloads/clusters running `INDEX-B`?
5. Should the tag/image be deleted immediately?
6. Should the containment and rollback target be a tag or an immutable digest?
7. How must signatures, child manifests, SBOM, provenance, and base image be re-verified?

### 23.3. Reference Response

This is a severe supply-chain incident because production image identity changed without authorization and the image is already running, even without exploit evidence. Pause promotion/pulls per registry/platform runbook; preserve digest/index/layers/audit events and identify the push credential/CI actor. Search Pod image references/imageIDs across all clusters. Roll back to **approved immutable digest `INDEX-A`** after verifying artifact/registry integrity; do not use a mutable tag. Rebuild/re-sign from trusted source if `INDEX-A` is also affected.

### 23.4. PASS Criteria

Learners do not delete evidence, distinguish registry integrity compromise from runtime exploit proof, scope by digest, and propose owner-assigned rollback/verification.

## 24. Decision Tree: When to Call IR?

~~~mermaid
flowchart TD
  A["Receive event/alert/finding"]
  B{"Evidence of successful or ongoing unauthorized action?"}
  C{"High-impact signal: credential, data, host, control plane, registry/signing?"}
  D["Open suspected/confirmed incident; notify IC/IR"]
  E["Time-boxed triage; preserve evidence; check scope"]
  F{"Explained by change/owner/baseline and independent evidence?"}
  G["Record benign/false positive; retain record and tune rule"]
  H["Escalate suspected incident; preserve evidence"]
  I["Assign severity, containment, and response owners"]
  A --> B
  B -->|Yes| D
  B -->|Unclear| C
  B -->|No| E
  C -->|Yes| D
  C -->|No| E
  E --> F
  F -->|Yes| G
  F -->|No or missing evidence| H
  D --> I
  H --> I
~~~

The decision tree is a guide, not a replacement for incident policy. If data breach, node compromise, or credential misuse is suspected, escalate per organizational thresholds even without enough data to traverse every branch.

## 25. Common Misconceptions in Container Incident Response

| Misconception | Correct understanding |
| --- | --- |
| "One alert equals one incident." | An alert is a signal requiring triage; an incident meets defined evidence/impact thresholds. |
| "A critical CVE means compromised." | A CVE is a finding; exposure/exploit evidence is needed to conclude compromise. |
| "No alerts means no compromise." | Could be missing runtime/audit/OS/arch coverage, log retention, or rules. |
| "A container running a shell is always malware." | Debug, init, and maintenance can be legitimate; check identity, parent process, ticket, and baseline. |
| "A signed image is safe." | A signature proves digest/identity under trust policy, not absence of CVEs or runtime abuse. |
| "An image tag suffices to identify what is running." | Tags are mutable; need root/child digests and runtime image identity. |
| "Pod name suffices for correlation." | Pods can be recreated with the same name; use Pod UID/containerID. |
| "Events suffice to know who changed RBAC." | Events do not replace Kubernetes audit logs. |
| "HTTP 403 proves the attacker couldn't get access." | Only proves that specific request was denied; another identity/route may exist. |
| "Audit logging list Secrets means Secret values were exfiltrated." | It proves API request/result; payload/data exfiltration requires separate evidence. |
| "Pod restart is remediation." | Controller can recreate from compromised image/config; restart also destroys volatile evidence. |
| "Deleting the Pod removes the attacker." | Persistence may reside in images, RBAC, volumes, nodes, CI, registries, or cloud. |
| "Cordoning a node isolates the node." | Cordon only stops new scheduling; it does not stop Pods or block network. |
| "Drain is a harmless operation." | Drain evicts/moves Pods and can destroy evidence or cause outages. |
| "NetworkPolicy always blocks all traffic." | Enforcement depends on CNI; host/other network paths may sit outside the model. |
| "Deny-all egress is always the best containment." | Can sever DNS, logging, control channels, and IR access; requires planning. |
| "Rotating only the Kubernetes Secret is enough." | Underlying credentials may stay active in databases, cloud, registries, or downstream sessions. |
| "Clean image means clean node." | Host kernel/OS/runtime has separate persistence and patch scope. |
| "Node compromise can be handled like Pod compromise." | Host/runtime compromise affects multiple workloads; requires node forensics/reimaging. |
| "Only one cluster affected means no need to check others." | Shared builders, registries, credentials, images, and identities can widen scope. |
| "No logs means no activity." | Missing logs are a coverage gap, not negative proof. |
| "Grabbing all logs/Secrets speeds up investigation." | Over-collection increases data exposure risk; collect minimally per hypothesis. |
| "Raw kubeconfig/tokens can be pasted in tickets for IR." | No; credentials must be protected/rotated and evidence redacted. |
| "Analysts should run exec themselves to inspect containers." | Exec alters state and can expose secrets; prefer authorized telemetry/forensics. |
| "Docker inspect output is always safe to share." | Can contain sensitive env values, mounts, and labels; must redact. |
| "Docker diff is a full forensic snapshot." | Only describes runtime-observed filesystem layer changes; does not capture memory/process/network. |
| "`docker rm -f` cleans up malware." | Can destroy evidence and does not remove persistence outside the container. |
| "Registry tags can be deleted immediately upon seeing an unknown digest." | Preserve manifests/layers/audits first; quarantine per runbook. |
| "Rebuilding a new image is enough." | Must fix root cause, rotate credentials, remove persistence, and verify all consumers. |
| "When alerts disappear, the incident is closed." | Alerts can stop when Pods/nodes/agents stop; closure evidence is required. |
| "Severity depends only on Pod count." | Data sensitivity, privilege, scope, persistence, and business impact matter more. |
| "Only Security needs to handle it." | Needs IC, platform, app, registry, cloud/identity, data, SRE, and legal/privacy depending on impact. |
| "Containment and eradication are the same step." | Containment limits impact; eradication removes root cause/persistence. |
| "Just lower severity when no new events appear." | Requires evidence proving scope/impact and an IC/IR lead decision. |
| "A false positive does not need to be recorded." | Record rationale/evidence and tune rules/baselines to avoid alert fatigue. |

## 26. Thirty-Five Review Questions and Suggested Answers

**1. How do event, alert, and incident differ?**  
An event is a recorded occurrence; an alert is a signal needing triage; an incident is a security event meeting defined thresholds based on evidence/impact.

**2. Is a security finding always an incident?**  
No. CVEs, root containers, or missing scan coverage can be findings/control gaps without evidence of exploitation.

**3. When must IR be activated immediately?**  
When there is evidence of unauthorized code running, credential misuse, data exfiltration, host/control-plane compromise, unauthorized image deployed, or persistence/active exploit.

**4. What does a shell process inside a container prove?**  
Only that the process existed if telemetry is trustworthy; parent, actor, command, image, ticket, and network must be identified to classify it.

**5. Why correlate by Pod UID?**  
Pod names can be reused; UID/containerID identifies the exact instance and joins logs accurately.

**6. What are indicators of unauthorized image replacement?**  
Digest deviating from release, unknown push actor, invalid signature, provenance/SBOM subject mismatch, or running image lacking a build record.

**7. What does a successful `list secrets` prove?**  
That the API request was authorized per audit result; it does not by itself prove Secret payloads were used/exfiltrated.

**8. Why don't Events replace audit logs?**  
Events primarily reflect lifecycle/scheduling with limited retention; audit logs record identity/verb/resource/result if policy is configured.

**9. How do node compromise indicators differ from Pod compromise?**  
Node compromise can affect multiple Pods and host runtime/kernel; requires investigating the host and node identity.

**10. When should SEV-1 be applied?**  
Widespread active compromise, host/control-plane compromise, severe data exfiltration, ransomware/destructive activity, or multi-tenant/region impact.

**11. If blast radius is unclear, what should severity be?**  
Provisionally assess according to the highest plausible impact scenario in current evidence and update once scope is verified.

**12. Who is the Incident Commander?**  
The person accountable for coordination, severity, assignments, containment trade-off decisions, and closing the incident.

**13. Why record the timeline in UTC?**  
To correlate logs across multiple sources/timezones; still preserve original source timestamps and offsets.

**14. What does chain of custody require?**  
Evidence ID, source, collector, time, method/tool, scope, hash, storage, access/transfer, and redaction.

**15. What does a SHA-256 hash prove?**  
File integrity since the time of hashing; it does not prove the original source/content was truthful.

**16. Why not delete the Pod immediately?**  
It can destroy process state, container ID, ephemeral filesystem, and evidence; the controller may also recreate it from a compromised image.

**17. Does cordoning a node isolate the network?**  
No. Cordon only stops the scheduler from placing new Pods; running Pods and networking continue operating.

**18. Is a deny-all NetworkPolicy always enough for containment?**  
Not always. The CNI must enforce it; DNS/logging/IR channels must be accounted for, as well as host/other network paths.

**19. How does containment differ from eradication?**  
Containment reduces spread/impact; eradication eliminates initial cause, unauthorized resources, and persistence.

**20. Should recovery use a tag or a digest?**  
Use an immutable approved digest; a tag is just a mutable alias.

**21. When is credential rotation required?**  
When there is evidence or reasonable risk that a credential was exposed/abused; determine credential class, consumers, downstream sessions, and rotation order.

**22. Does deleting a Kubernetes Secret revoke a database password?**  
No if the underlying database credential remains active; rotate/revoke at the source of truth and downstream provider.

**23. How must an invalid registry signature be handled?**  
Halt promotion/deployment per policy, preserve registry evidence, verify signer/digest/provenance, and locate consumers.

**24. Why check multiple clusters?**  
Shared builders, registries, credentials, images, and identities can spread an incident.

**25. What can `docker inspect` expose?**  
Environment variables, mount paths, labels, commands, and secrets if misconfigured.

**26. What are the limitations of `docker diff`?**  
It is not a memory dump/full host forensic tool; it only reports filesystem layer changes observed by the runtime.

**27. Why not run `docker exec` in the lab?**  
Exec alters runtime state and can expose secrets; metadata/logs/approved forensic processes suffice for the lesson.

**28. Does missing audit logs mean no compromise occurred?**  
No. It is an evidence gap; record uncertainty and improve logging/retention.

**29. What does it mean when an alert disappears after Pod restart?**  
The process may be gone, but root cause/persistence/credential exposure may still remain.

**30. When are legal/privacy/compliance needed?**  
When there is potential data breach, personal/regulated data, customer impact, or contractual/notification obligations.

**31. Can data exfiltration be concluded solely from increased egress bytes?**  
No. Destination, protocol, payload/data audit, or other evidence is needed to determine what data left the system.

**32. Why preserve registry manifests/layers before quarantine/deletion?**  
To analyze artifacts, hashes, provenance, child digests, and chain of custody; garbage collection can destroy evidence.

**33. Is a clean image enough to recover a compromised node?**  
No. The node host/runtime requires forensics, rebuilding/reimaging, and verification of node identity/integrity.

**34. What does incident closure require?**  
Root cause, scope, persistence, credentials, remediation, recovery tests, monitoring, residual risks, and owners/action items.

**35. Should false positives be documented?**  
Yes. Save rationale/evidence and tune rules/baselines to reduce alert fatigue without creating blind spots.

## 27. Production Checklist: From Detection to Incident Closure

### 27.1. Detection and Activation

- [ ] Alert/event has source, rule ID, severity, timestamp, and raw evidence reference.
- [ ] Cluster/environment, namespace, workload, Pod UID, container ID, and node identified.
- [ ] Image repository, index/child digest, imageID, and release revision identified.
- [ ] ServiceAccount, Kubernetes username/groups, cloud principal, and actor identified.
- [ ] Request result/status checked: allowed/denied, success/failure, object/action.
- [ ] Process, filesystem, DNS/egress, audit, registry, and CI events correlated.
- [ ] Change tickets, maintenance windows, deployment revisions, and owners checked.
- [ ] Data sensitivity, privilege, scope, persistence, exploitability, and business impact assessed.
- [ ] Event/finding/suspected/confirmed incident selected with documented rationale.
- [ ] IC/IR activated per threshold; do not wait for the entire attack chain if high-impact evidence exists.
- [ ] Severity and on-call/response owners assigned; acknowledgement timestamp recorded.

### 27.2. Evidence and Triage

- [ ] Pod UID/containerID/node/image identity recorded; not relying solely on Pod name/tag.
- [ ] Logs, events, audit, registry, CI, network, EDR, and app/data evidence have clear time windows.
- [ ] UTC timeline preserves source timezone/offset.
- [ ] Evidence ID, collector, method/tool version, scope, and source recorded.
- [ ] SHA-256 hash or integrity method recorded for evidence exports.
- [ ] Evidence store has encryption, access control, and immutable/retention policies.
- [ ] Secrets/tokens/private keys/customer payloads redacted or excluded from collection.
- [ ] Original untouched; redacted copy has mapping/approval.
- [ ] Missing telemetry/audit coverage recorded as an evidence gap.
- [ ] Observation, hypothesis, and decision distinguished.
- [ ] Both supporting and refuting evidence evaluated for compromise hypotheses.

### 27.3. Containment and Eradication

- [ ] IC/platform owner approves containment scope and availability trade-offs.
- [ ] Volatile evidence preserved unless it delays urgent containment.
- [ ] Traffic/ingress/egress restricted per verified network/CNI capability.
- [ ] Rollout/job/Pod recreation controlled to prevent recurrence from compromised image/config.
- [ ] Pods/containers/images/layers/logs not deleted before preservation and approval.
- [ ] Cordon/drain/reboot used only per node incident plan.
- [ ] Credential classes, owners, consumers, and downstream sessions inventoried.
- [ ] Potentially exposed tokens/Secrets/registry/signing/cloud credentials revoked/rotated.
- [ ] RBAC, ServiceAccount, admission, webhooks, NetworkPolicy, and workload persistence checked.
- [ ] Registry digests, build identities, CI workflows, and base images checked.
- [ ] Node/runtime/host integrity assessed; untrusted nodes rebuilt per runbook.
- [ ] Other clusters/workloads sharing the same image, builder, credential, or identity scoped.

### 27.4. Recovery and Closure

- [ ] Root cause fixed or owner-approved/time-bound mitigation in place.
- [ ] Clean image rebuilt from trusted source/base/builder and pinned to immutable digest.
- [ ] Signature, provenance, SBOM, and scan verified for exact subject digest.
- [ ] SecurityContext, RBAC, NetworkPolicy, admission, and runtime agents restored.
- [ ] Node/cluster integrity and patch status verified.
- [ ] Canary across workloads/platforms/regions passes functional/security tests.
- [ ] Data integrity/backup/restore and downstream credentials confirmed.
- [ ] Old alerts/IOCs and new telemetry monitored during observation window.
- [ ] Rollback target is an approved digest/manifest with owner and thresholds.
- [ ] Customer/legal/privacy/compliance notifications evaluated by authorized personnel.
- [ ] Timeline, evidence manifest, decisions, and unresolved unknowns finalized.
- [ ] Post-incident review includes action items, owners, deadlines, and success metrics.
- [ ] IC/IR lead approves incident closure; residual risk has an owner.

### 27.5. Sample Incident Record

~~~text
CONTAINER SECURITY INCIDENT RECORD
Incident ID:
Status: OPEN / CONTAINED / RECOVERING / CLOSED
Severity: SEV-1 / SEV-2 / SEV-3 / SEV-4
IC / IR lead / Scribe:
Opened at (UTC):
Detected at (UTC):
Environment / cluster / region:
Affected namespaces / tenants:

INITIAL SIGNAL
Alert IDs / sources:
Observation:
Hypothesis:
Evidence confidence:
Trigger criterion:

IDENTITY AND ARTIFACT
Pod UID / container ID / node:
Workload/controller:
ServiceAccount / user / groups:
Cloud principal / registry actor:
Image repository / tag:
Index digest / child digest / imageID:
Build / Git / CI run:

IMPACT
Availability:
Integrity:
Confidentiality / data classes:
Credential exposure:
Affected customers / tenants:
Scope known / unknown:

EVIDENCE
Evidence IDs:
Timeline reference:
Hash / evidence store:
Redactions:
Missing telemetry:

RESPONSE
Containment decisions / approvers:
Credential rotation/revocation:
Eradication actions:
Recovery digest / canary:
Monitoring / validation:
Communications:

OUTCOME
Root cause:
Persistence checked:
Residual risk / unknown:
Post-incident actions / owners / deadlines:
Closure approver / timestamp:
~~~

Do not insert Secret values, raw tokens, private keys, kubeconfigs, or personal data into the template. Use access-controlled evidence references.

### 27.6. PASS/FAIL/UNKNOWN Criteria

- **PASS:** trigger evaluated, evidence/identity/scope clear, containment/eradication/recovery verified, no unexplained persistence remains, and closure approved.
- **FAIL:** uncontained compromise exists, credentials remain active, image/host is untrusted, policy is bypassed, or remediation is incomplete.
- **UNKNOWN:** missing audit, runtime visibility, image digest, identity, data-access evidence, or node forensics. Assign owner/deadline and residual risk; never declare "no impact" without telemetry.

## 28. Official References

The sources below support procedure development. Organizations must check exact Kubernetes/runtime/cloud versions and internal policies before using them as production runbooks.

| Source | Content |
| --- | --- |
| [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident response integrated with cybersecurity risk management: prepare, detect, respond, and improve |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policies, audit event stages, backends, and log evidence |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Hardening control plane, nodes, workloads, and policies |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, workload creation, and privilege escalation risks |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted policies for Pod configurations |
| [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) | Ingress/egress policy semantics and CNI enforcement considerations |
| [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) | Workload API identities and token handling |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, namespaces, capabilities, and host trust |
| [Docker Engine Protect Access](https://docs.docker.com/engine/security/protect-access/) | Securing Docker daemon remote access and TLS |
| [Falco Documentation](https://falco.org/docs/) | Runtime detection rules, event sources, and alerting |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image manifests/configs/digests used as evidence identity |
| [CISA Incident Response Resources](https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-response) | Coordination guidance, reporting, and incident handling |

### 28.1. Environment-Specific Customization Needed

- Kubernetes audit backend/policy, retention, redaction, and managed control-plane services.
- Container runtime: containerd, CRI-O, Docker Engine, and node OS.
- Runtime detection: Falco/eBPF/EDR/vendor sensors, rule tuning, and data coverage.
- CNI enforcement and egress/namespace/node isolation capabilities.
- Registry signature/attestation/referrer support and artifact immutability.
- Cloud IAM/workload identity/secret manager and token revocation semantics.
- Windows HostProcess/Windows node Event Logs/EDR if the cluster has mixed OS.
- Legal/privacy/customer notification obligations per jurisdiction/contract.

### 28.2. Application Notes

Public documentation describes technical mechanisms; severity, SLAs, escalation contacts, evidence retention, and authority must be approved by the organization. Never copy containment commands into production without verifying scope, dependencies, rollback, and approver.

## 29. Conclusion: Activate Based on Evidence and Impact

Indicators of container compromise can appear across many layers: image/build/registry, container processes/filesystem/network, Kubernetes API/RBAC/ServiceAccounts, node/kernel/runtime, cloud identities, and data. A single alert usually warrants triage; however, unauthorized process execution combined with abnormal egress, successful API access, out-of-pipeline digest changes, host-level signals, or unauthorized data access are grounds to escalate and invoke IR per organizational thresholds. CVEs or policy violations without exploit evidence must be addressed seriously, but do not automatically prove compromise.

When activating an incident, establish exact identity, Pod UID/container ID, node, image digest, action result, data sensitivity, and blast radius. Preserve evidence, synchronize a UTC timeline, maintain chain of custody, hash exports, and avoid storing tokens/Secret values. Containment must reduce impact while preserving investigative ability; eradication must address images, RBAC, credentials, volumes, nodes, registries, and CI persistence; recovery must use only verified artifacts/nodes, canaries, and telemetry monitoring.

Within **DEVSECOPS_CONTAINER_SECURITY**, incident response connects build, distribution, and runtime. Signed images do not replace process monitoring; scanning does not replace auditing; NetworkPolicy does not replace identity controls; deleting a Pod does not replace eradication. Maintain inventories, logs, contact trees, break-glass governance, and rehearse container/registry/node scenarios. Every decision requires an owner, evidence, timestamp, and rollback.

The goal is to **detect early enough, activate at the right time, preserve evidence, limit blast radius, and recover from a trusted state**. Where data is missing, explicitly record UNKNOWN and assign an owner to supplement it; never turn monitoring silence into proof that no incident occurred.
