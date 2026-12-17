# Isolating Runners and Preserving Data for Investigation

Runners, build agents, and deployment hosts execute code and are commonly granted access to source code, registries, signing services, secret managers, or deployment environments. If a pipeline runner is compromised, an attacker may steal credentials, tamper with artifacts, alter logs, reuse workspaces/caches, or leverage the runner's permissions to move laterally into other systems. Rushed actions such as deleting the runner, reimaging the host, or cleaning the workspace can destroy evidence needed to determine scope and root cause.

In `DEVSECOPS_PIPELINE_SECURITY`, runner incident response must achieve two parallel goals: **stop the machine from causing further impact** and **preserve sufficiently trustworthy data for investigation**. You must isolate in a controlled manner at the scheduler, network, or control-plane layer; collect volatile and persistent state in the proper order; record every response action; protect evidence from tampering; and restore runners only after identifying root cause, cleaning trust boundaries, and replacing related credentials.

Do not default to powering off or deleting the machine upon detecting indicators of compromise. On an active machine, RAM, processes, connections, temporary tokens, and workspace data may vanish on shutdown. Conversely, leaving a machine connected without controls may allow an attacker to continue exfiltrating data or using credentials. Containment decisions must weigh severity, network isolation feasibility, volatile evidence value, and operational safety requirements.

## 1. Identifying Which Trust Boundary the Runner Belongs To

Before isolating, identify which machine is affected and what privileges it holds. A "runner" may be a long-lived self-hosted VM, physical machine, Kubernetes runner Pod, autoscaling instance, container executor, build farm agent, or deployment host. Each type has a different lifecycle and evidence-preservation mechanism.

Inventory to collect:

- Runner/agent ID, hostname, instance ID, node UID, or machine identity.
- Runner group/pool, permitted projects/repositories, and trust level.
- Operating system, image/version, agent version, and creation timestamp.
- Most recent job/run ID, workflow revision, commit/ref, and actor.
- Grantable credentials/identities: job tokens, OIDC roles, registry credentials, signing permissions, deployment roles.
- Network paths: subnet, security group, firewall, proxy, DNS, and reachable services.
- Workspaces, caches, artifact staging, and mounted volumes.
- Whether other workloads share the host, executor, or cache.
- Log/audit sources, retention, and evidence storage locations.

Do not rely solely on the runner's display name. Names can be duplicated or changed; use IDs from the control plane and correlate with actual cloud instance/node/resource IDs.

## 2. Detecting Indicators of Runner Compromise

Incidents may be detected by EDR, SIEM, cloud audits, CI providers, registries, secret managers, or operators. Common indicators:

- Unfamiliar processes running under the runner user, service account, or root/Administrator privileges.
- Runner connecting to domains/IPs outside the baseline, especially after jobs not needing Internet access.
- Shells, scripts, or binaries downloaded from unapproved sources.
- Tokens/secrets read or used outside the job execution window.
- Jobs generating artifacts or modifying workspaces after the build step completes.
- Runners re-registering, changing labels/groups, or picking up jobs from unrelated projects.
- Unusual cache modifications or caches containing executables of unknown origin.
- EDR disabled, log agents stopped sending, or audit configurations altered.
- Actions assuming roles, reading secrets, pushing images, or deploying outside expected history.
- Hashes of agents, toolchains, images, or system files not matching baseline.

A single finding is insufficient to conclude a host is hijacked. Record the detection source, timestamp, confidence, and related indicators; then cross-reference against job, process, identity, and network telemetry.

## 3. Opening an Incident and Designating the Response Lead

When credible indicators appear, open an incident per organizational procedure and designate a coordinator. A runner incident can affect multiple repositories or environments, requiring coordination across security, platform/DevOps, cloud operations, service owners, and CI administrators.

The initial incident record should include:

- Incident ID, discoverer, and detection timestamp.
- Runner/host/resource ID and trust domain.
- Initial alert/evidence, source, and confidence level.
- Related job/run, repository, commit/ref, and artifact.
- Permissions/credentials the machine could use.
- Containment actions taken and approvers.
- Log/evidence sources to preserve and current retention.
- Personnel responsible for acquisition, custody, and recovery decisions.

Do not allow multiple people to perform uncoordinated operations on the host. Each action can alter state; record the actor, timestamp, purpose, and result to avoid distorting the timeline.

## 4. Prioritizing Containment Without Destroying Evidence

Containment reduces the attacker's ability to keep executing, accessing secrets, or pivoting to other systems. Select measures that alter evidence as little as possible while still controlling risk.

Typical order of consideration:

1. Prevent the scheduler from assigning additional jobs to the runner.
2. Pause or disable registration/agent identity at the control plane.
3. Block network paths to production, secret managers, signing services, and registries as needed.
4. Collect volatile evidence if safe and authorized by procedure.
5. Snapshot disks/volumes and collect logs and metadata from control planes.
6. Revoke at-risk credentials from an independent management system.
7. Decide whether to keep the host quarantined, perform a controlled shutdown, or move to a forensic environment.

If an attacker is actively exfiltrating data, causing damage, or taking dangerous actions, stopping impact may take priority over capturing all volatile state. Document why that approach was chosen and what evidence may have been lost.

## 5. Stopping New Job Assignments from the Control Plane

The runner must be prevented from receiving additional workloads even while the host remains running. For runner pools, disable the runner, remove it from scheduling groups, pause queues, or set maintenance mode depending on CI platform features.

Before and after the action, record:

- Runner ID and initial state.
- Projects/groups/labels/tags or queues the runner can serve.
- Running jobs and assigned pending jobs.
- Actor performing disable/pause and timestamp.
- API/control-plane event ID and confirmation status.
- Whether any jobs continue executing on the host after disabling.

Disabling a runner does not mean processes on the host have stopped. It only stops the scheduler from dispatching new work per platform mechanics. Inspect agent processes, executors, and child processes to verify actual state. Do not delete the registration record before capturing necessary metadata.

## 6. Network Isolation at the Infrastructure Layer

When a host is suspected compromised, network containment is often more reliable than merely stopping the agent. Prefer controls from the network control plane or hypervisor/cloud firewall to minimize reliance on a host the attacker may control.

Options:

- Move the VM/instance to a quarantine security group or subnet.
- Block egress to the Internet, SCM, registries, secret managers, signing services, and production APIs.
- Retain only an authenticated, monitored administrative/forensic path if remote evidence collection is required.
- Block east-west traffic to runner pools, control planes, and other workloads.
- For physical machines, use upstream switches/VLANs/NAC or firewalls per procedure.
- For Kubernetes nodes, apply tested network/control-plane measures; `NetworkPolicy` does not always control node traffic or host-level processes.

Quarantine rules require an owner, timestamp, scope, and review deadline. Never leave isolation rules unmanaged indefinitely. Before altering security groups/firewalls, save current configurations and audit events; afterward, verify rules took effect and verify which paths remain open.

## 7. Maintaining a Separate Forensic Channel and Access Controls

Sometimes host access is needed to collect memory, process lists, or disk evidence. If keeping an administrative path, separate it from standard runner access paths.

A forensic channel should:

- Permit access only for approved responders.
- Use personal/workload identities with MFA or strong authentication.
- Never reuse credentials that may have been exposed on the runner.
- Log sessions, commands, timestamps, and necessary output.
- Restrict egress and permit only evidence collection destinations.
- Use acquisition tools from trusted sources with verified integrity.
- Prevent the host from re-entering job scheduling during forensics.

If a secure administrative channel cannot be ensured, consider collecting via the hypervisor/cloud provider or offline snapshots. Never log into a host suspected of attacker control using ordinary production credentials.

## 8. Collecting Volatile Evidence Before It Is Lost

Volatile evidence is data that disappears when processes stop or machines reboot/shut down. Depending on the OS and incident, valuable data includes:

- Memory/RAM image or acquisition output supported by forensic tools.
- Process tree, command lines, users/sessions, and loaded modules.
- Network connections, listening sockets, routing, and DNS cache.
- Logged-in sessions, open files, and mounted volumes.
- Runtime/container state, active job processes, and executor state.
- Temporary credentials, token metadata, or credential caches; never read/write plaintext secrets outside approved procedures.
- Kernel/module/driver state, scheduled tasks, and running services.
- System time, uptime, and clock offset.

Collection order depends on situation and tooling. Running commands on the host alters state slightly; record the tool, version, command, operator, and timestamp. Where possible, collect via approved snapshot/memory acquisition and write output directly to a separate evidence store.

Do not delay urgent containment just to capture memory. If the network must be severed immediately, record the timestamp and reason, then collect remaining disk/log artifacts.

## 9. Collecting Disk and Volume Snapshots

Disk evidence can contain workspaces, build outputs, shell histories, package caches, toolchains, agent configurations, local logs, temporary files, and persistence traces. Snapshots should be created via hypervisor/cloud/storage provider mechanisms when feasible, after assessing impact and collection order.

Notes:

- Record instance/volume IDs, device mappings, filesystems, and encryption status.
- Record the UTC snapshot timestamp and requester.
- Never mount the original read-write on an analysis machine.
- Create a working copy from the snapshot and keep original evidence immutable.
- Compute hashes for image/evidence files post-acquisition.
- Document whether the snapshot is crash-consistent or application-consistent if provided by the platform.
- Protect snapshots with dedicated IAM/access policies; avoid copying to shared buckets.
- If multiple volumes exist, record mount order and relationships for reconstruction.

A snapshot does not necessarily capture RAM and may not be synchronized across multiple volumes. Document these limitations in the incident record; never describe a disk snapshot as a complete copy of machine state.

## 10. When to Shut Down, Pause, or Keep the Machine Running

No single option fits every incident. Decisions depend on attacker activity level, exfiltration risk, volatile evidence requirements, host type, and off-host isolation capabilities.

| Option | When Appropriate | Considerations |
|---|---|---|
| Disable scheduling | Need to block new jobs while keeping host running to collect | Current processes may keep running |
| Network quarantine | Need to stop attacker communication or access to other resources | Overly strict rules may sever admin/telemetry channels |
| Pause/suspend VM | Need to freeze state in supported environments | Not all platforms preserve all volatile state; verify semantics |
| Memory acquisition then shutdown | Need to preserve RAM and subsequently protect disk | Acquisition alters memory slightly; requires standard tooling/process |
| Graceful shutdown | Need to reduce operational risk after sufficient evidence is collected or host cannot be kept up | Loses RAM/process/socket state; some logs flush on shutdown |
| Immediate power-off | Dangerous ongoing impact that cannot be isolated otherwise | Loses volatile evidence and may cause filesystem inconsistency |

Never run `reimage`, `terminate`, `delete runner`, or `clean workspace` as the default first step. Perform those only after evidence decisions are documented and approved by authorized personnel.

## 11. Handling Ephemeral and Autoscaling Runners

Ephemeral runners often self-destruct after a job; autoscalers may terminate instances when queue depth changes. This causes evidence to vanish rapidly if mechanisms to hold machines are absent.

Upon detecting an incident:

- Pause autoscaler/scale-down for affected instances via approved mechanisms.
- Tag/protect the affected instance/runner ID and prevent reuse.
- Detach the instance from the pool without deleting registration metadata.
- Capture instance metadata, boot logs, image ID, job ID, and lifecycle events.
- Take snapshots or forensic copies before cleanup.
- Preserve logs from orchestrator, cloud-init/user-data, and provisioning services.
- Identify other instances launched from the same image/template and the same jobs.

Do not disable autoscaling globally if doing so impacts production without assessing blast radius. You can quarantine a single instance or specific pool/label. However, if a shared image/template shows signs of compromise, halt scale-out from that image and evaluate all instances of the same lineage.

## 12. Handling Runners in Kubernetes

Runners may run as Pods, Jobs, Deployments, or pool-managing controllers. Identify the affected Pod as well as the node, service account, namespace, persistent volumes, and owning controller.

Information to retain:

- Pod UID, namespace, owner references, node name, and container IDs.
- Image digests, init containers/sidecars, and runtime class.
- Service account, projected token settings, and RBAC bindings.
- `SecurityContext`, volume mounts, `hostPath`, and network policies.
- Job/run ID, labels/annotations, and event timeline.
- Container logs, node logs, audit events, and controller logs.
- PVC/PV, workspace/cache volumes, and snapshot references.

You can `cordon` a node to prevent the scheduler from placing new Pods on it, but this neither stops running Pods nor isolates networking. `drain` can evict Pods and destroy volatile state; do not execute it before evaluating evidence and coordinating with owners. Work with Kubernetes administrators to quarantine nodes/namespaces and preserve control-plane logs.

Example read-only commands for initial inventory:

```sh
kubectl get pod -n ci-runners runner-abc -o yaml
kubectl describe pod -n ci-runners runner-abc
kubectl get events -n ci-runners --sort-by=.metadata.creationTimestamp
kubectl get node worker-07 -o yaml
```

These commands may return sensitive metadata; store output in a controlled evidence store. Do not delete Pods or PVCs to "clean up" before collection. If a Pod has already terminated, retrieve container logs, node/runtime logs, and controller events before retention expires.

## 13. Handling Shared Build Hosts and Shared Workspaces/Caches

A shared host may execute jobs across multiple repositories or trust levels. When a shared host is compromised, the investigation scope does not stop at the job that triggered detection.

Identify:

- Jobs that executed on the host during the suspected window.
- Repositories, branches/refs, commits, actors, and workflows for each job.
- Workspaces/caches/artifacts another job could have read or written.
- Credentials/secrets exposed to each job.
- Processes persisting across jobs or running as background services.
- Other runners/agents sharing the same image, cache backend, network, or service account.

If a cache may contain poisoned executables or package metadata, quarantine the cache namespace and verify artifacts built from it. Do not delete the cache before snapshotting/hashing if it holds investigative value. After containment, create a new cache from verified sources; never reuse the old cache simply because a new job runs on a different runner.

## 14. Revoking Credentials from an Independent Control Plane

A compromised runner may have read or used credentials provided to jobs. Revoke credentials from a clean control plane or administrative workstation—never rely on the suspected compromised runner.

Assess and revoke as appropriate:

- CI job tokens and runner registration tokens.
- OIDC trust relationships, cloud sessions, and role assumptions.
- PATs/service tokens or deploy keys readable on the host.
- Registry push/pull credentials.
- Signing key access, KMS permissions, or signing service identities.
- Secret manager access and secret versions readable by jobs.
- Kubernetes service account tokens and RBAC.
- SSH keys, certificates, or agent credentials.

You do not necessarily need to rotate every secret in the organization if the host only had access to a small subset. Determine effective permissions, lifetimes, and access audits. However, if you cannot establish which tokens were accessed, expand rotation scope per risk assessment and incident commander procedures.

## 15. Evaluating Ephemeral Tokens and Workload Identities

OIDC tokens or cloud sessions may be short-lived but remain valid while unexpired. If an attacker read a token from process memory, environment, or metadata endpoints, they may use it from another host.

Inspect:

- Issuer, audience, subject, and claims of workload tokens.
- Issuance time, expiration, and session duration.
- Assumed roles/permissions and resource scopes.
- API audit events using that principal/session.
- Whether token exchanges or additional sessions were created from the exposed credential.
- Whether trust policies permit unexpected workflows/refs.
- Whether current sessions can be revoked immediately or must wait for TTL expiration.

Never record token values in incident notes. Store non-sensitive claims, token IDs/session IDs, or identity provider references. If a token cannot be revoked immediately, block network/API scope and monitor until planned expiry while checking whether long-lived credentials were created during that window.

## 16. Preserving Logs from CI Providers and Control Planes

Logs on the host may have been deleted or forwarding altered by an attacker. Gather corroborating evidence from external systems:

- CI job/run logs and job metadata.
- Runner registration, assignment, status, and group/label change events.
- Workflow/repository audit logs, branch protection, and secret access metadata.
- SCM push, tag, pull request, release, and permission events.
- Cloud control-plane audits, IAM assume-role, and resource API events.
- Registry push/pull/delete, manifest digests, and tag mutation events.
- Signing service/KMS requests, key usage, and attestation issuance.
- Secret manager accesses, version reads/rotations, and policy changes.
- Kubernetes API audits, scheduler/controller events, and node logs.
- EDR/SIEM alerts and DNS/proxy/firewall/flow logs.

Store raw events or exports with provenance, not merely screenshots or dashboard summaries. Record queries/filters, time ranges, timezones, and export timestamps so collection is reproducible.

## 17. Building a Timeline and Defining the Exposure Window

A timeline links attacker activity to jobs, credentials, and artifacts. Start from the earliest credible indicator, not merely the alert creation time.

Timeline should include:

- Job start/end, runner assignment, and process start.
- Credential issuance/assumption, secret access, and token expiration.
- Network connections, DNS lookups, and file creation/modification.
- Source commits/refs, workflow changes, and artifact builds/pushes.
- Signature/attestation creation and release promotions.
- Deployment requests, approvals, and control-plane actions.
- Detection, containment, credential revocation, and evidence acquisition.

Normalize timestamps to UTC while preserving source timestamps and ingest timestamps. Note clock skew across runners, CI providers, cloud APIs, and log collectors. When exact compromise time cannot be pinned down, define a suspected window and evaluate all jobs/credentials/artifacts within it.

## 18. Preserving Runner-Generated Artifacts, Caches, and Outputs

Artifacts built on a compromised runner cannot be assumed trustworthy merely because the build job succeeded. Quarantine outputs and re-verify origin.

Steps:

- Record artifact name, repository, tag, digest, size, and upload timestamp.
- Retain registry audits for pushes, overwrites, deletions, and tag movements.
- Snapshot or copy artifacts into a quarantine store with restricted write access.
- Compute digests independently and compare with registry metadata.
- Save related provenance, SBOMs, scan reports, signatures, and build logs.
- Identify artifacts built on the runner/host during the exposure window.
- Block promotion/deployment of suspected digests until evaluation finishes.
- If rebuild is required, use a clean builder/runner and verified source revision.

Never re-sign a suspected tampered artifact just to make verification pass. If rebuilding is required, the new digest needs new provenance; document its relationship to the old artifact and quarantine/revocation decisions.

## 19. Preserving Workspaces, Package Caches, and Toolchains

Workspaces may contain source checkouts, generated files, temporary credentials, build scripts, dependency caches, toolchains, and persistence artifacts. Cleaning workspaces right after an incident destroys evidence.

Prioritize:

- Recording paths, owners, permissions, filesystems, and mount metadata.
- Snapshotting workspaces/volumes or copying per forensic procedure.
- Hashing evidence files and preserving timestamp metadata.
- Capturing dependency/cache manifests and toolchain versions.
- Saving shell history, CI script outputs, and temporary files if valuable.
- Never opening files suspected of containing secrets in unprotected tools; keep intact and handle per secret-evidence procedures.
- Never rerunning builds inside a suspected compromised workspace.

Once acquisition is complete, work off forensic copies. If analyzing archives or binaries, use an isolated analysis environment, do not mount evidence read-write, and never execute suspicious files on ordinary workstations.

## 20. Preserving Logs and Audit Trails Against Tampering

Logs may be deleted from the host or forwarding configurations altered by attackers. Verify source and integrity of collected logs.

Practices:

- Export logs from centralized systems with documented queries/time ranges.
- Keep raw formats and source metadata; avoid keeping only formatted summaries.
- Record checksums of exported files and evidence manifests.
- Store in buckets/vaults with separate access controls and appropriate retention.
- Enable immutable retention/WORM where supported by the organization.
- Audit all reads, exports, copies, and transfers of evidence.
- Check for log gaps, ingestion delays, parser failures, and audit config changes.
- Cross-check host logs against CI provider, cloud audit, and network telemetry.

Hashes prove a file has not changed since hashing; they do not prove logs were unaltered prior to export. Maintain provenance from the generating source and cross-reference multiple independent sources.

## 21. Digital Evidence Chain of Custody

Chain of custody documents who collected, accessed, copied, transferred, and analyzed evidence. This demonstrates evidence was not arbitrarily altered and supports internal or legal investigations.

Each evidence item needs:

- Unique Evidence ID.
- Description, source, resource ID, and acquisition method.
- Collector, and witness/approver if required by procedure.
- UTC date/time, timezone/source clock, and storage location.
- Size, hash algorithm, and hash value.
- Original/working copy status and relationship between copies.
- All accesses, transfers, analyses, and metadata changes.
- Tool/version, command, and acquisition outcome.
- Limitations or errors encountered during collection.

Never overwrite original evidence during analysis. Create a working copy, compute hashes before/after, and log operations. If acquisition fails or files change during copying, preserve both the error record and captured output; never conceal imperfections in evidence.

## 22. Example Evidence Manifest

A manifest can use JSON or another internal format to catalog evidence files. Example:

```json
{
  "incident_id": "IR-2026-0412",
  "evidence_id": "EV-0007",
  "source": {
    "runner_id": "runner-42",
    "instance_id": "i-example-42",
    "volume_id": "vol-example-7"
  },
  "acquisition": {
    "method": "cloud-volume-snapshot",
    "operator": "responder-17",
    "acquired_at": "2026-12-14T13:00:00Z",
    "tool_version": "provider-api-vX"
  },
  "object": {
    "path": "evidence/runner-42-disk.img",
    "size_bytes": 85899345920,
    "hash_algorithm": "SHA-256",
    "sha256": "<computed-digest>"
  },
  "handling": {
    "original_read_only": true,
    "working_copy": "analysis/runner-42-disk-copy.img",
    "custody_record": "custody/EV-0007.json"
  }
}
```

This is an illustrative schema. Never use fabricated IDs, timestamps, sizes, or digests in real evidence; values must be generated during acquisition. Never place secret values in manifests. Protect manifests and custody records as evidence, optionally signing or storing them in an immutable audit system.

## 23. Hashing and Verifying Evidence Copies

Hashing detects file alteration during storage/transfer. For large files or disk images, use approved tools and record version, algorithm, command, and timestamp.

PowerShell example:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'E:\Evidence\runner-disk.img'
```

Linux example:

```sh
sha256sum /evidence/runner-disk.img
```

After copying to an evidence vault or forensic workstation, recompute hashes and compare. If hashes differ, halt analysis on that copy, inspect the transfer/storage process, and record an incident note. Never replace the original hash with the new hash to hide discrepancies.

Hashing does not replace access control, encryption, immutable storage, or chain of custody. For stronger origin assurance, use acquisition system signatures/attestations and control-plane audit events.

## 24. Classifying Sensitive Data in Evidence

Runners can contain private source code, secrets, customer data, tokens, certificates, and architectural details. Evidence stores must be protected commensurate with data sensitivity.

Classification:

- Public metadata: runner version, OS image ID, non-sensitive job IDs.
- Internal configuration: network topology, repository names, resource IDs, policy settings.
- Confidential source: source checkouts, proprietary binaries, build artifacts.
- Credential evidence: token caches, private keys, secret files, or credential material.
- Sensitive operational data: customer data, request payloads, production logs.

Restrict access on a need-to-know basis, encrypt at rest and in transit, enable access auditing, and set retention per incident/legal requirements. Never copy evidence into chats, public tickets, or shared workspaces. If sharing is required, produce a redacted copy or access-controlled reference.

## 25. Handling Secrets Found on a Compromised Machine

If acquisition uncovers tokens or private keys, preserve evidence per procedure but never use those credentials to log in or test by calling APIs. Record required metadata and execute rotation/revocation via an independent control plane.

Steps:

1. Identify credential type, owner, scope, and issuing system.
2. Identify which jobs/processes could read or use the credential.
3. Revoke or rotate based on severity and impact likelihood.
4. Query audit events to identify anomalous usage.
5. Search for credential copies in logs, artifacts, caches, image layers, and backups.
6. Quarantine artifacts/caches that may contain the credential.
7. Store redacted evidence for reports; retain originals in a restricted vault.

Never include plaintext secrets in incident timelines or command outputs. If legal procedures require keeping raw credential material, only authorized personnel may handle it inside the evidence vault; do not weaken containment measures.

## 26. Assessing Impact Scope from Runner to Artifacts and Deployments

A runner may produce signed or promoted outputs, requiring full traceability of all products generated during the suspected window.

Compile a list of:

- Jobs/runs executed on the runner.
- Corresponding commits/refs/workflow revisions and actors.
- Dependencies, caches, and toolchains used.
- Artifact/image/package digests built or pushed.
- Signatures/attestations/provenance issued by the runner or associated identities.
- Registry tags/manifests that could have been overwritten.
- Downstream releases/promotions and deployments.
- Secrets/roles/sessions accessible by the runner.

If the runner held signing permissions, evaluate all signatures produced during the suspected timeframe and key/identity status. A mathematically valid signature does not prove an artifact was built on a clean host. It may be necessary to revoke trust for the signer identity, quarantine digests, and rebuild on a verified builder.

## 27. Determining Lateral Movement Scope

Runners have network and credential access to other systems. Investigation must evaluate lateral movement potential rather than stopping at files on the runner.

Correlate:

- DNS/proxy/firewall/flow logs to spot unusual connections.
- Cloud audits for role assumptions, resource enumeration, and API mutations.
- Registry logs for anomalous pulls/pushes/deletions.
- SCM audits for repository access, token creation, and branch/tag mutations.
- Secret manager audits for secret reads/lists/rotations.
- Kubernetes audits for exec, secret access, RBAC changes, and Pod creation.
- Signing/KMS audits for signing/decrypt operations.
- Other runners sharing credentials, images, caches, or networks.

Do not conclude there was no lateral movement just because EDR detected no unfamiliar processes. Cross-check multi-layer telemetry and explicitly document missing sources or insufficient retention.

## 28. Preserving the Scene and Avoiding Unnecessary State Changes

Certain response operations accidentally destroy or modify evidence:

- Rebooting/shutting down before capturing volatile data.
- Deleting Pods/VMs/runner registrations, losing metadata or logs.
- Running cleanup scripts, package updates, or antivirus quarantine on originals.
- Opening suspicious files in tools that auto-execute macros/scripts.
- Rerunning jobs/builds in the old workspace.
- Rotating credentials by logging directly into the compromised host.
- Overwriting disk snapshots or copying evidence read-write.
- Modifying firewalls/security groups without saving prior configurations.

Prefer acting from a clean control plane, saving snapshots, and working on forensic copies. If an action likely to alter state is necessary, record the rationale, timestamp, executor, and expected impact. System safety still takes priority if active harm is occurring.

## 29. Deciding to Restore, Rebuild, or Decommission a Runner

Never return a machine to the pool merely because alerts cleared or antivirus reports clean. Require restoration criteria:

- Cause of compromise is identified or residual risk is evaluated.
- Host/image is rebuilt from a trusted baseline or forensically cleared per procedure.
- Agent, OS, toolchain, and dependencies are updated/verified.
- Old runner registrations/tokens are revoked or rotated.
- Potentially exposed credentials are handled.
- Network policies and runner groups/labels are verified.
- Old workspaces/caches are not reused without verification.
- EDR/logging/monitoring are operational and shipping data centrally.
- Owner/security approver approves returning the runner to service.

For ephemeral runners, instances can usually be destroyed after evidence is secured and new instances launched from verified images. For physical machines or long-lived hosts, a full rebuild may be required instead of attempting file-by-file cleanup if integrity cannot be proven.

## 30. Rebuilding from Trusted Sources and Re-verifying the Trust Chain

After containment, new runners must be provisioned from verified sources. Check:

- Golden image/base image has trusted digest and provenance.
- Provisioning scripts, bootstrap packages, and runner agent have verified signatures/checksums.
- IaC and configuration management revisions are reviewed.
- New runner identity has narrow scope, TTL, and an owner.
- Workspaces/caches are not restored from the old host.
- Network egress and secret access conform to allowlists.
- Job permissions, isolation, and ephemeral lifecycles meet baseline.
- A non-privileged test job confirms agent functionality.
- A negative test proves the runner cannot pick up out-of-scope projects/environments.

Do not copy configurations verbatim from the old host without verifying what the attacker could have altered. If caches must be restored, rebuild caches from verified registries/sources and produce new digests.

## 31. Documenting Decisions and Incident Communication

Incident records must separate verified facts, hypotheses, and decisions. Avoid recording speculation as fact. Every containment or credential revocation action needs an owner and timestamp.

Record:

- Detection source and confidence.
- Hypotheses on initial access, execution, and persistence.
- Evidence IDs/hashes and chain-of-custody references.
- Runner/host/job/artifact/credential scope.
- Containment actions, approvers, and outcomes.
- Credential revocations/rotations and audit references.
- Quarantined or revoked artifacts/releases.
- Recovery conditions and approvers.
- Telemetry gaps or lost evidence.

Share information strictly on a need-to-know basis. Never send tokens, private keys, raw memory dumps, or sensitive source code over unapproved channels. If an incident impacts multiple teams, provide verified status and impact rather than distributing raw evidence.

## 32. Runner Containment Checklist

When a runner/agent shows signs of compromise, verify:

- [ ] Incident ID, incident commander, and evidence custodian are designated.
- [ ] Runner/host/instance/node ID and trust boundary are identified.
- [ ] Running jobs, queues, repositories, commits/refs, and actors are recorded.
- [ ] Scheduler is blocked from assigning new jobs to the affected runner.
- [ ] Network containment is applied at the appropriate layer and audited.
- [ ] Any retained forensic channel is authenticated and monitored.
- [ ] Decisions on volatile evidence and pause/shutdown are clearly documented.
- [ ] Potentially exposed credentials/tokens are evaluated and revoked/rotated from a clean control plane.
- [ ] Runner cannot continue accessing signing services, secret managers, or production out of scope.
- [ ] Autoscaler/controller cannot automatically delete or recycle the affected machine.
- [ ] Other runners/hosts sharing the same image, cache, identity, or network are evaluated.
- [ ] Containment actions and actual state are verified.

## 33. Evidence Collection and Protection Checklist

Before releasing or destroying a runner, verify:

- [ ] Volatile evidence is collected when safe and per procedure.
- [ ] Disk/volume snapshots, workspaces, and caches are retained per forensic decision.
- [ ] CI, SCM, cloud, registry, secret manager, signing, and runtime logs are exported.
- [ ] Timeline includes UTC timestamps, source time, and clock-skew notes.
- [ ] Artifacts, signatures, provenance, and digests within the suspected window are inventoried.
- [ ] Evidence has ID, source, acquisition method, operator, and timestamp.
- [ ] Hashes are computed and verified after transfer.
- [ ] Originals are kept read-only; analysis runs on working copies.
- [ ] Chain of custody records all accesses, copies, and transfers.
- [ ] Evidence vault has appropriate access controls, encryption, and retention.
- [ ] Secrets are redacted from reports; raw credential material is protected separately.
- [ ] Acquisition limitations, errors, or gaps are documented.

## 34. Safe Runner Recovery Checklist

Before returning a runner to service:

- [ ] Compromise scope and root cause have been investigated sufficiently to support decisions.
- [ ] Host is rebuilt/cleared to trusted baseline; suspicious state is not reused.
- [ ] Runner agent, OS, toolchain, and image versions/integrity are verified.
- [ ] Old tokens/credentials are revoked or rotated; new permissions are restricted.
- [ ] Old caches/workspaces are quarantined or rebuilt from trusted sources.
- [ ] Runner groups, labels, repository access, and environment permissions are reviewed.
- [ ] Network egress and control-plane access follow allowlists.
- [ ] EDR, audit logging, and monitoring are active.
- [ ] Positive test jobs and negative tests pass.
- [ ] Security/platform owners approve recovery.
- [ ] Incident record retains evidence, decisions, and open actions.

## 35. Application Principles

When a runner or execution host is suspected of compromise, first prevent it from receiving more jobs and restrict connections according to risk. Execute containment from a clean scheduler/network/control plane when possible; preserve volatile state, disks, workspaces, caches, and logs before shutting down, deleting, or reimaging if circumstances allow. Revoke credentials from an independent control plane and evaluate all artifacts, signatures, releases, and deployments produced during the suspected window.

All evidence must record source, timestamp, hash, collector, and chain of custody; protect originals and analyze working copies. Do not treat a disk snapshot as complete machine state, do not treat a hash as absolute proof of origin, and never return a runner to the pool merely because alerts cleared. Restore only after the host/image, identity, credentials, caches, network, and monitoring are verified against baseline. Doing so reduces the likelihood of ongoing compromise while preserving the data needed to determine root cause and pipeline blast radius.
