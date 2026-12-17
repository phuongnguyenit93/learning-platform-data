# Limitations of Logs When Runners or Log Sources Are Compromised

Logs are vital data sources for investigating CI/CD pipelines, yet logs are not automatically truth. If a runner, host, logging agent, or forwarding component is compromised, an attacker can omit events, alter contents, fabricate records, reorder entries, skew timestamps, or block logs from being sent. A log stored on a remote system may remain intact from the moment of receipt, yet that does not prove the source machine emitted truthful events.

In the **Logs and Evidence** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **limitations of logs when runners or log sources are compromised**. The goal is to distinguish record integrity from event authenticity and truthfulness; recognize blind spots when hosts/agents are hijacked; gather independent evidence from control planes, registries, identity providers, and target systems; and preserve logs in ways that support investigations without creating false certainty.

## 1. What Logs Reveal and What They Cannot Prove

A log typically reflects what a component observed or chose to record. For example, a runner logs that a job ran a deploy command, an agent logs that a secret broker returned a credential, or a script logs that an artifact upload succeeded. If the logging component itself is controlled by an attacker, those entries can be forged or omitted.

Distinguish four properties:

| Property | Question | Examples |
|---|---|---|
| Integrity | Was the record altered after being protected? | Object locks, hash chains, signatures, and audit storage |
| Source authenticity | Did the record actually come from the claimed identity? | mTLS, workload identities, certificates, or signatures |
| Event truthfulness | Did the described event actually happen as stated? | Cross-checking cloud control planes, registries, and target systems |
| Completeness | Are any events missing, lost, or unsent? | Sequence gaps, heartbeats, collector receipts, and independent sources |

A record can have high integrity while still being false about the underlying event. For instance, a compromised host creates a fake log and sends it over mTLS to a collector. The collector stores that record in WORM storage. The record is unaltered after receipt, and the connection identity genuinely belongs to that runner, yet the content was still fabricated by an attacker.

Similarly, a hash chain detects records modified or deleted mid-chain after creation, but does not prove the initial events were truthful. Digital signatures prove a key signed data; if the key or the host holding the key is compromised, signatures do not guarantee events are real.

## 2. Weaknesses When Hosts or Log Sources Are Compromised

When a runner, build host, or agent is compromised, attackers can manipulate logs at multiple layers:

- **Application/job:** skip log statements, write fake success messages, or suppress errors.
- **Shell/process:** swap executables, wrappers, `PATH`, or scripts so logs diverge from executed commands.
- **Runner agent:** alter content, filter events, spoof job IDs, or block log shipping.
- **Operating system:** tamper with log files, process metadata, clocks, user identities, or audit daemons.
- **Kernel/hypervisor:** interfere with syscalls, process visibility, filesystems, and network telemetry.
- **Log forwarder:** drop, delay, duplicate, reorder, or transform records before transmission.
- **Local spool/cache:** delete unsent logs or overwrite buffers under disk pressure.
- **Credentials:** abuse the runner's valid identity to send forged events to the collector.
- **Management plane:** alter agent configs, retention, destinations, or logging policies to lose evidence.

A compromised host can emit an internally consistent yet false sequence of logs. Never draw conclusions from a single log file, job summary, or agent alone when signs of compromise appear.

## 3. What Remote Logging Protects and What It Does Not

Shipping logs immediately to a remote collector reduces the risk of attackers erasing all traces after compromising a host. Collectors can write records into immutable storage, record receipt times, and audit all accesses. However, remote logging does not inherently verify host-submitted contents.

| Control | Reduces risk of | Does not solve |
|---|---|---|
| TLS/mTLS | Eavesdropping, in-transit tampering, and connections from clients lacking valid identities | Valid hosts emitting forged events |
| Remote collector | Local log deletion after events are shipped | Dropping events before shipping or forging events at the source |
| WORM/object lock | Modification/deletion after collector storage | Records already false from the start |
| Hash chain | Reordering/altering chain contents if checkpoints are protected | Forged events legitimately appended to the chain |
| Digital signature | Identifying the signing key and detecting tampering | Compromised keys/hosts or signers signing false content |
| Sequence numbers | Detecting some cases of loss, duplication, or reordering | Source-controlling attackers generating valid sequences without independent checkpoints |
| Clock synchronization | Reducing clock drift across systems | Manipulated host clocks or delayed event logging |

Remote logging remains essential. Understand its exact boundary: it preserves evidence once the collector receives it, while event truthfulness must be corroborated by independent sources and additional checks.

## 4. Building Multiple Independent Sources of Evidence

For critical actions such as fetching credentials, signing artifacts, publishing packages, or deploying to production, collect evidence across multiple systems with separate administrative boundaries.

| Action | Runner-side log | Independent sources to cross-check |
|---|---|---|
| Workflow start/end | Job logs, runner events | CI control-plane audit/API, workflow run metadata |
| OIDC token issuance | Deploy script logs | Identity provider/token exchange audits, STS role session logs |
| Secret reads | Agent/broker responses | Vault/secret manager audits, lease issuance/revocation records |
| Artifact pushes | CLI output | Registry audits, package digests, immutable tag histories |
| Artifact signing | Signer client logs | KMS/HSM audits, certificate/transparency evidence, attestations |
| Workload deploys | Script output | Cloud audits, Kubernetes API audits, deployment controller events |
| Policy/runner changes | Admin console logs | Organization audit logs, IAM change histories, infrastructure control planes |

Independent sources must have separate administrative permissions or write paths. If runners and collectors share administrative credentials or run on the same host, attackers can compromise both simultaneously.

For example, a runner log claims a package published cleanly. Cross-check the registry audit to verify which actor pushed, which package/version was created, and what digest was returned. If a runner log claims a deploy updated a workload, check cloud/Kubernetes control-plane audits and runtime image digests. When sources conflict, keep both records and investigate; never pick whichever source looks more convenient.

## 5. Shipping Logs by Identity over Protected Transport

Collectors should authenticate every source using manageable identities rather than relying on client-declared IP addresses or hostnames.

Measures:

- Use mTLS or short-lived workload identities to authenticate sources.
- Bind certificates/identities to runner groups, instance IDs, or workload classes.
- Grant append-only permissions per source; runners cannot read/delete other runners' logs.
- Enforce schemas, record sizes, send rates, and accepted event types.
- Record collector receipt timestamps while keeping source timestamps as separate metadata.
- Use bounded encrypted queues/spools; monitor overflows, drops, and retries.
- Separate collector, storage, retention, and audit administrative rights.
- Ship collector admin logs to another independent system.
- Alert when sources drop heartbeats, shift identities, or send malformed schemas.

mTLS proves a connection came from an identity holding a valid certificate. It does not prove host processes are uncompromised. If a compromised runner still holds its private key/certificate, an attacker can emit false logs under that runner identity. Source identity must therefore be paired with runner attestation, instance lifecycles, and control-plane metadata.

## 6. Protecting Events with Sequences, Hash Chains, and Checkpoints

An event envelope can carry metadata helping detect missing, duplicate, or altered records:

- Source identity and instance/boot ID.
- Workflow run ID, job ID, and repository ID.
- Monotonically increasing sequence number within a session.
- Source timestamp and collector receipt timestamp.
- Event type, schema version, and payload digest.
- Previous-event hash or chain reference.
- Key ID/certificate identity used for signing.
- Runner image/version and attestation reference if available.

Illustrative envelope example:

```json
{
  "schema": "ci-event/v1",
  "source": "runner-group-prod-02",
  "instance_id": "runner-instance-8f2a",
  "boot_id": "boot-2026-12-14T08:00:00Z",
  "workflow_run_id": "run-48152",
  "job_id": "deploy-production",
  "sequence": 1842,
  "source_time": "2026-12-14T08:14:22Z",
  "event_type": "deployment.requested",
  "payload_digest": "sha256:<DIGEST>",
  "previous_event_hash": "sha256:<PREVIOUS_HASH>",
  "key_id": "runner-attestation-key-07"
}
```

This example only shows structure; values are not real evidence. Collectors can validate sequence continuity, hash chains, and signatures if sources have managed keys. Periodically emit checkpoints or signed receipts to an independent system to detect rollbacks or whole-chain replacement.

Limitations of this approach:

- If an attacker controls the host before an event is generated, they can emit fake events with valid sequences.
- If the signing key resides on the host and can be arbitrarily invoked, attackers can sign fake events.
- If the collector accepts hash chains without independent checkpoints, attackers can regenerate a new chain.
- If sources reset or runners recreate, sequences must bind to instance/boot IDs to avoid confusion.

Sequences/hashes/signatures boost detection of tampering and data loss; they do not replace independent evidence sources.

## 7. Handling Timestamps, Clock Skew, and Event Ordering

Host clocks can drift due to misconfiguration, lost sync, or attacker tampering. Logs across runners, cloud services, and registries can carry inconsistent timestamps.

Store separately:

- **Source time:** timestamp recorded by the host or application.
- **Collector receipt time:** when the collector received the record.
- **Provider event time:** timestamp recorded by control planes or external services.
- **Monotonic sequence:** relative order within a source/boot session.

Synchronize time using managed sources, monitor drift, and alert past thresholds. Do not rely solely on source timestamps to order all events. During investigations, combine sequences, receipt times, provider event times, and causal links such as run IDs, request IDs, lease IDs, and artifact digests.

If a host claims an event occurred before credentials were issued yet secret manager audits show issuance afterward, suspect clock skew or log manipulation. Never alter timestamps in original records; document time normalization in analysis reports while keeping original evidence intact.

## 8. Detecting Missing, Blocked, or Forged Logs

Absence of logs does not mean absence of activity. A runner emitting no events may be idle, disconnected, have a stopped agent, or have logs blocked by an attacker. Detect gaps via:

- Periodic heartbeats from runners/agents.
- Sequence gaps and missing event IDs.
- Queue depth, retry counts, dropped records, and disk pressure.
- Collector receipt latency and source clock drift.
- Runner lifecycle events from the CI control plane.
- Job/run start and completion counts compared against received event counts.
- Mismatches between deploy requests, cloud audits, and runtime state.
- Changes to logging configs, agent versions, certificates, or collector endpoints.
- Duplicate events, schema errors, or events arriving after a runner was destroyed.

Establish baselines by runner group and job type. For example, a normal deploy job always emits start, identity exchange, approval, deployment request, and outcome events. If mid-chain events vanish, mark evidence `incomplete` rather than assuming those steps never occurred.

Alerts should distinguish disconnected sources, collector outages, retention issues, and compromise indicators. Regardless of cause, never treat a job as fully audited until gaps are explained.

## 9. Using Attestation and Measured Boot Within Proper Bounds

Runners can provide attestations covering images, boot state, or execution environments. TPM, secure boot, and measured boot help prove a machine booted from an approved configuration and certain components match baselines.

Attestations help verify:

- Runner instances belong to managed pools/groups.
- Image/boot measurements match approved baselines.
- Workload identities bind to specific instances or platforms.
- Runners have not drifted out of declared policy.
- Instances were provisioned and destroyed per expected lifecycles.

However, attestation does not prove every application log is truthful. An authorized process on a host can still log false information; runtime vulnerabilities can still be exploited post-boot; and measurement scope depends on the platform. Treat attestation as an additional trust signal alongside CI control-plane, cloud, registry, KMS, and target-system audits.

If a runner is suspected of compromise, stop trusting new logs from that identity even if its certificate remains valid. Isolate the instance, gather independent evidence, and provision new runners from verified images.

## 10. Distinguishing Operational Logs from Audit Evidence

Operational logs optimize for debugging: verbose, easy to query, and sometimes rotated rapidly. Audit evidence demands integrity, provenance, retention, access controls, and the ability to reconstruct decisions.

| Criterion | Operational logs | Audit evidence |
|---|---|---|
| Purpose | Debugging, performance monitoring, troubleshooting | Proving who did what under which policy |
| Sources | Applications, runners, agents | Control planes, identity providers, registries, signers, collectors, targets |
| Retention | Per operational needs | Per retention/compliance/incident policies |
| Edit/delete rights | Limited operational permissions possible | Append-only/WORM with independent administration |
| Content | Potentially rich technical details | Structured metadata linking IDs/digests/approvals |
| Trust level | Depends on source and host condition | Verified, cross-checked, with explicit limitations noted |

Never rely on raw `stdout`/`stderr` as your sole audit evidence. Emit structured audit events for critical actions: secret issuance, signing, publishing, policy changes, approvals, and deployments. Keep debug logs separate with secret scrubbing and appropriate retention.

## 11. Protecting Collectors, Storage, and Analysis Workflows

Collectors are themselves critical links in the evidence chain. If an attacker can delete logs, alter retention, or edit collector trust configurations, remote logging loses value.

Controls:

- Isolate collectors from runner networks and CI administrative accounts.
- Use storage with object lock/WORM or retention locks for audit records.
- Separate append, query, export, delete, and retention admin permissions.
- Audit all queries, exports, policy edits, and deletions.
- Encrypt data in transit and at rest; manage encryption keys independently.
- Back up logs and metadata to independent accounts/regions.
- Periodically test restore capability and verify integrity.
- Restrict analyst privileges; evidence exports must log actor, query, timestamp, and hash.
- Preserve originals intact; any transforms, redactions, or timeline normalizations must produce derivatives linked to original records.
- Never grant runners or CI jobs admin rights over collectors/storage.

If logs contain secrets, tokens, or personal data, scrub before sending to broad-access systems. Raw evidence may require restricted vaults; never delete or modify originals without documented procedures and approvals.

## 12. Investigation Procedure When a Host or Log Source Is Suspected Compromised

When signs indicate a runner/agent is compromised, shift from routine debugging to evidence preservation:

1. Isolate the runner from networks and pools; block it from taking new jobs.
2. Record instance ID, boot ID, runner group, workflow run/job ID, image version, and detection timestamp.
3. Preserve remote logs, collector receipts, sequence gaps, identity audits, and provider control-plane logs.
4. Keep snapshots/evidence per incident procedures; never run destructive cleanup before scoping the incident.
5. Revoke workload identities, certificates, tokens, and credentials that may have been abused.
6. Inspect KMS/HSM, secret manager, registry, cloud, and Kubernetes audits for actions independent of the runner.
7. Cross-check artifact digests, signatures, provenance, and deployment state; identify potentially impacted artifacts.
8. Explicitly document which sources are trustworthy, which may be compromised, and any evidence gaps.
9. Provision new runners from verified images; never reuse workspaces, caches, or credentials from the old instance.
10. Post-investigation, fix collector/agent/policy flaws, add detections, and retest the logging chain.

Never attempt to "clean up" logs by overwriting or deleting conflicting entries. Keep raw logs, analysis derivatives, and conclusions with clear provenance. If truth cannot be established from independent sources, document limitations rather than claiming certainty.

## 13. Example: Cross-Checking Runner Logs Against Control Planes and Registries

Suppose a runner log claims an image was published and deployed. An investigation can cross-check these sources:

```text
Runner log:
  workflow_run_id = 48152
  source_sha = <COMMIT_SHA>
  claimed_image = registry.example/team/app:release

CI control plane:
  repository_id = <REPOSITORY_ID>
  workflow_id = <WORKFLOW_ID>
  event = push
  ref = refs/heads/release
  conclusion = success
  runner_instance = <RUNNER_INSTANCE>

Registry audit:
  actor_identity = <PUBLISHER_IDENTITY>
  image_digest = sha256:<DIGEST>
  push_time = <PROVIDER_TIME>

Deployment control plane:
  environment = production
  deployment_id = <DEPLOYMENT_ID>
  requested_digest = sha256:<DIGEST>
  runtime_image_id = sha256:<DIGEST>
```

Placeholders must be replaced with real records from each system. Verify repository/workflow identities, source SHA, and run ID match; the registry digest matches the scanned/signed artifact; the deployment request has approval; and the runtime image ID matches the approved digest. If the runner log states one digest while the registry audit records another, treat it as a mismatch requiring investigation—never edit runner logs to make them match.

## 14. Log Trustworthiness Assessment Checklist

- **Source state:** Could the host, runner, or agent have been compromised during the investigative window?
- **Identity:** Is source identity authenticated via certificates/workload identities and tied to instance lifecycles?
- **Remote receipt:** Does the collector track receipt times, sequences, and ingestion status?
- **Integrity:** Is storage append-only/WORM, with hashes/signatures/checkpoints independently protected?
- **Truthfulness:** Are critical events cross-checked against cloud, CI control-plane, registry, KMS, and target audits?
- **Completeness:** Are heartbeats, sequence gaps, dropped records, retries, and queue overflows monitored?
- **Time:** Are source time, receipt time, provider time, and monotonic sequences stored separately?
- **Key custody:** Could signing keys/agent identities be abused by a host compromise to forge events?
- **Collector:** Do runners have permissions to edit/delete logs or alter retention/trust configurations?
- **Evidence handling:** Are originals kept intact, with hashes and audits on transforms/exports?
- **Incident:** Can runners be isolated, identities revoked, and evidence preserved without erasing traces?
- **Conclusion:** Do investigation reports explicitly note limitations, contradictions, and evidence gaps?

Security gates or incident policies should mark evidence `incomplete` whenever collector heartbeats drop, unexplained sequence gaps appear, source identities cannot be verified, or independent sources contradict one another. For privileged actions, never accept logs from a single host as final proof.

## Conclusion

Logs from a compromised machine or agent can be forged, omitted, or reordered even if records were shipped and stored immutably elsewhere. Remote logging, mTLS, signatures, hash chains, and WORM protect distinct segments of the evidence chain; no single control proves source events are truthful. Cross-check critical actions against control-plane audits, identity providers, secret managers, registries, KMS, and target systems; monitor sequences/heartbeats/gaps; preserve original evidence intact; and document limitations during investigations. A trustworthy conclusion requires multiple independent sources and must distinguish verified facts from claims merely reported by a host.
