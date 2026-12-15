# Alerting on malware signals

## 1. Objective of malware signal alerting

A **malware signal** is observation data or a conclusion from a detection source regarding malware or potentially malware-related behavior. Sources may include antivirus, endpoint detection and response (EDR), file-scanning services, behavioral analyzers, email protection, or network telemetry.

A **malware signal alert** is a requirement to turn qualifying signals into an alert carrying evidence, scope, priority, and an accountable handler. Generating an alert does not prove a host is infected, malware executed, or the incident is resolved.

For instance, a scanner flags a file with a malicious verdict in an unpublished upload staging area. The system must block serving the file per policy, store evidence, and route an appropriate alert. That differs from observing a process modifying data in bulk on a critical server.

This lesson belongs to the Monitoring and Detection chapter of the security requirements module. The focus is turning risks into contracts: what signals are ingested, how far they are trusted, when alerts fire, which responses are permitted, and what evidence confirms effectiveness.

[NIST SP 800-83 Rev. 1](https://csrc.nist.gov/pubs/sp/800/83/r1/final) discusses malware prevention and incident handling on desktops/laptops. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) frames detection, response, and recovery within security risk management. This lesson applies those objectives to specify an alert pipeline; do not treat a single product or signature as comprehensive assurance.

All rules, thresholds, deadlines, resource names, and verdicts in examples are hypothetical designs, not mandatory values for every system.

## 2. Classifying signal sources and their limitations

| Source | Illustrative signals | Limits to preserve during interpretation |
|---|---|---|
| Antivirus/file scanner | Signatures, verdicts, or content identity | Content detection does not prove the content executed |
| EDR/runtime sensor | Processes, lineage, behavior, tampering, or action outcomes | Requires asset/process identity, coverage, and sensor status |
| Email/upload gateway | Blocked files, attachment analysis outcomes | Do not assume all copies or sharing paths are blocked |
| Reputation/threat intelligence | Digests, domains/IPs, or risk-rated publishers | Indicators have expirations, sources, and legitimate-context overlap |
| Network telemetry | Suspicious connections or traffic patterns | Connecting to a destination does not prove malware ran |
| Sandbox/controlled analysis | Behaviors observed in an analysis environment | Observed scope does not equate to what happened in production |
| Container/cloud workload protection | Verdicts or activity tied to specific images/workloads | Needs version/instance; vulnerability findings are not malware findings |

Signals can complement one another. However, two alerts emitted by the same engine and forwarded through two systems do not become two independent sources confirming each other.

A file lacking reputation or matching no known signatures may still need analysis per policy. Conversely, a legitimate admin tool can be flagged suspicious due to context. Requirements must distinguish conclusions established by sources from hypotheses.

## 3. Do not collapse verdicts, execution, and handling into one state

### 3.1. Scan outcomes must stay separate from scan errors

| Outcome | Meaning under illustrative contract | What must not be inferred |
|---|---|---|
| `MALICIOUS` | Engine concluded malicious per profile/version | Definitely infected every related asset |
| `SUSPICIOUS` | Signs warrant further evaluation | Confirmed a malware family or compromise behavior |
| `NO_DETECTION` | Nothing detected in completed scan within stated scope | Content is definitely safe under all conditions |
| `UNSCANNABLE` | Unable to inspect adequately due to format, encryption, limits, or other conditions | Equivalent to no malware |
| `ERROR` | Scan failed to complete due to errors | Safe to pass through as a clean file |
| `UNKNOWN` | No trustworthy conclusion yet | A negative finding |

Enum names may vary by product. Adapters must preserve meaning, scan status, coverage, and reasons; never force every non-positive outcome to `CLEAN`.

Password-protected archives, unsupported formats, or oversized files require separate handling paths. This lesson sets no universal rule to accept or reject all; profiles must decide, and audits/alerts must reflect the truth.

### 3.2. Impact and handling milestones are separate facts

```text
signal detected
  -> file delivery prevented or unknown
  -> execution observed or no evidence yet
  -> quarantine/isolation requested
  -> quarantine/isolation confirmed within scope
  -> investigation and remediation
  -> verification/recovery per decision
```

A tool may block a file while distribution sources still need investigation. An isolation request dispatched may not have reached the agent yet. A quarantined file does not prove previously spawned processes stopped or related credentials escaped exposure.

Never close an incident merely because a response API returned success, unless contracts and evidence genuinely satisfy defined closure criteria.

## 4. Threat model and detection objectives

| ID | Scenario | Risk to address |
|---|---|---|
| R1 | Relying solely on signatures or a single source | Misses behaviors or content outside coverage |
| R2 | Mis-binding file/version/asset or trusting self-asserted verdicts | Wrong blocks, wrong allows, or mis-scoped impact |
| R3 | Unscannable files, silent sensors, or late data treated as safe | Undetected blind spots |
| R4 | Positives, execution, and containment collapsed together | Misjudged impact or premature case closure |
| R5 | Repeat alerts or hash-only suppression | Noise or missing newly affected assets |
| R6 | Overbroad automated actions or destroying evidence | Business disruption, loss of investigative capability |
| R7 | Files, command lines, URLs, tokens, or suspicious samples leaked via alerts | Data leaks or creating new access paths to dangerous artifacts |
| R8 | Unowned alerts, failing channels, or untested rule edits | Alerts fail to drive accountable handling |

Illustrative objectives:

- Detect content concluded malicious by trusted engines in file-intake flows.
- Prioritize higher when execution evidence or impactful behavior exists.
- Link affected assets/workloads without confusing duplicates with new spread.
- Detect coverage loss or incomplete protective actions.
- Deliver evidence safely to the right owner and verify responses by scope.

## 5. Signal normalization and source verification

### 5.1. Minimum input schema

```json
{
  "eventId": "malware-event-demo-341",
  "schemaVersion": 1,
  "eventType": "MALWARE_SCAN_COMPLETED",
  "occurredAt": "2026-01-12T09:15:00.123Z",
  "observedAt": "2026-01-12T09:15:00.520Z",
  "tenantRef": "tenant-demo-a",
  "sourceRef": "upload-scanner-demo",
  "engineVersion": "engine-demo-12",
  "detectionContentVersion": "content-demo-88",
  "artifact": {
    "objectRef": "upload-demo-71",
    "objectVersion": "version-demo-3",
    "contentDigestRef": "digest-record-demo-83"
  },
  "scanStatus": "COMPLETED",
  "verdict": "MALICIOUS",
  "executionState": "UNKNOWN",
  "containmentState": "PENDING",
  "evidenceRef": "evidence-demo-19"
}
```

This is synthetic data. `contentDigestRef` points to an appropriately protected digest record, not a fake string pretending to be a hash value. Production schemas need digest algorithms/formats when used for content matching.

Event sources must be verified via producer channels and identities. A `sourceRef` field in JSON or a client header saying "scan clean" cannot establish a verdict.

### 5.2. Asset and process identities must hold within exact scopes

Filenames or paths can be renamed and reused. Scan outcomes must bind to exact object/versions or specific content. Another file written to the same path must not inherit the prior file's verdict.

PIDs can be recycled. Process correlation requires instance identities compatible with host/boot/start or source-provided mechanisms—not PID alone. Hostnames, pods, or workload names can also be reused across deployments; instance references and point-in-time inventories are required.

For images/containers, distinguish scanned artifacts from running workloads. An unchanged tag name does not prove every running instance uses the same content.

### 5.3. Timestamps, coverage, and observation limits

Preserve occurrence time, ingestion time, and engine/sensor freshness status. Late events must never replace source time with current time to hide backlogs.

If a source omits an attribute, keep `unknown` or the matching quality status. Never infer "execution not observed" into "definitely never executed" when telemetry does not span the full period of interest.

## 6. What malware signal rules need beyond a verdict

### 6.1. Illustrative use-case set

| Rule | Illustrative condition | What alerts must preserve |
|---|---|---|
| MAL-A01 | Valid `MALICIOUS` verdict for an artifact/version in a monitored flow | Source, version, location/scope, delivery, and confirmed/unconfirmed containment |
| MAL-A02 | Suspicious signal linked with process execution and supplemental behavior within window | Process lineage, asset instance, time relationship, and evidence independence |
| MAL-A03 | Bulk data-modification pattern above baseline paired with related runtime signals | Data-impact hypothesis; distinguish backups, encryption, or legitimate tools |
| MAL-A04 | Behavior degrading sensors or controls alongside anomalous signals | Distinguish approved maintenance from unexplained tampering |
| MAL-A05 | Related artifact/signal appearing across multiple instances within correlation scope | New asset list, per-location evidence, and timing |
| MAL-H01 | Sensor, scanner, rule, or response channel loses capability per contract | Health/coverage alert; do not masquerade as confirmed malware |

Do not wait for multiple signals before alerting on a sufficiently trusted positive. Correlation enriches context and priority; it is no excuse to delay critical alerts.

For ransomware hypotheses, [MITRE ATT&CK T1486](https://attack.mitre.org/techniques/T1486/) describes data encryption for availability impact. Yet seeing one encryption operation or many renamed files does not confirm ransomware; context and proper evidence are required.

### 6.2. Timing and threshold conditions must be concrete

For example, a behavioral rule might inspect the same process instance making many document modifications within 60 seconds plus supplemental evidence. Thresholds, change types, document scopes, baselines, and legitimate behaviors must be specified per environment.

If setting an illustrative count threshold for testing, verify boundaries, legitimate load, and slow/distributed patterns. Never lift a desktop number verbatim onto a batch-processing server.

Specify event time vs. ingest time, window boundaries, cadence, lateness, and how alerts update on late evidence. Arrival order is not always occurrence order.

### 6.3. Reputation and allowlists have lifecycles

Indicators carry sources, assessment times, scopes, and expirations. A hash absent from bad lists is not proof of safety; a bad-reputation IP may host shared services.

Allowlists must bind to exact content, publishers/profiles, scopes, and conditions, with owners and review dates. Filenames, paths, publisher signatures, or image tags alone do not guarantee content cannot be abused.

When verdicts or detection content change, retain versions and links to prior conclusions. Never overwrite history so it becomes impossible to explain why an object was once passed or blocked.

## 7. Connecting alerts to file-intake gates without confusing functions

### 7.1. Prevention and detection are two contracts

An upload flow may have states like pending scan, allowed to serve, quarantined, or under review. Alerts may run asynchronously, so they must never be the sole reason to assume a file was blocked before user download.

Serving decisions must inspect valid verdicts, artifact versions, freshness, and policy right at the relevant gate. Detector failures must not let gates skip mandatory scanning checks.

If an archive cannot be fully scanned, follow unsupported/unscannable profiles rather than converting it to `NO_DETECTION` to keep traffic flowing. Direct downloads, signed URLs, caches, copies, and aliases must also be evaluated across serving scope.

### 7.2. Preserving binding between results and content

An object's content can change after scanning. Use versioning/immutability or appropriate binding checks so old results never apply to new bytes.

Rescanning after engine or intelligence updates can alter verdicts for prior content. Require rules governing impact on currently served copies, related cases, and accountable people; never auto-delete old verdict histories.

### 7.3. Positive in upload does not prove host infection

A file received into quarantine may never have executed. Alerts should state known delivery/execution states and keep others unknown or evidence-bound.

Conversely, a successful quarantine does not negate evidence that the file ran earlier. Investigation and response must inspect timelines across every milestone.

## 8. Alert contents: sufficient for investigation, without over-inference

### 8.1. Which questions must an alert answer?

| Group | Required information |
|---|---|
| Detection | Rule/version, source, signal type, verdict, and detection content |
| Hypothesis | What is suspected, confidence level, and rationale |
| Scope | Tenant, asset instance, artifact/version, or process reference |
| Timing | Appropriate first/last observations, window, and receive time |
| Impact | Known delivery, execution, related data, or functions |
| Controls | Actions requested/confirmed/failed/unknown with scope |
| Quality | Sensor coverage, missing sources, late data, or uncertain correlation |
| Handling | Owner, playbook, evidence reference, severity, and case status |

Example upload alert:

```json
{
  "alertId": "malware-alert-demo-501",
  "ruleId": "MAL-A01",
  "ruleVersion": 4,
  "hypothesis": "MALICIOUS_CONTENT_IN_UPLOAD",
  "tenantRef": "tenant-demo-a",
  "artifactRef": "upload-demo-71",
  "artifactVersion": "version-demo-3",
  "signalVerdict": "MALICIOUS",
  "executionEvidence": "UNKNOWN",
  "containment": {
    "action": "QUARANTINE_OBJECT",
    "status": "REQUESTED",
    "scopeRef": "object-scope-demo-71"
  },
  "severity": "MEDIUM",
  "status": "OPEN",
  "evidenceSetRef": "evidence-set-demo-708",
  "playbookRef": "malicious-upload-triage-demo-2"
}
```

Severity in this example is an illustrative choice; not all positive uploads are medium. Without execution evidence, do not mark hosts infected; when an action is merely requested, do not mark the incident contained.

### 8.2. Severity, confidence, and impact are separate axes

Severity should weigh asset criticality, data sensitivity, execution evidence, spread potential, and active controls. Confidence reflects how solid the conclusion is per sources/evidence. The two axes do not replace each other.

A high-confidence positive blocked before publication has different impact from ongoing data destruction on critical systems. A low-confidence anomaly on a critical asset still warrants careful handling per profile.

If a source supplies a risk score, preserve its meaning/version and limits. Never convert a score into compromise probability or absolute certainty without basis.

### 8.3. Alert channels carry only minimum data

Notifications should carry summaries, minimum scopes, and links to authorized evidence. Never attach suspicious samples or raw command lines containing tokens/passwords to routine emails/chats.

Filenames, paths, URLs, usernames, and file contents can carry PII, secrets, or untrusted strings. Project, encode, and bound them appropriately; detailed evidence stays in separately authorized stores.

Evidence links are not bearer bypasses. Knowing an Alert ID or URL must not grant permission to download samples, view other tenants' data, or trigger responses.

## 9. Correlation, deduplication, and suppression must preserve blast radius

### 9.1. Do not deduplicate whole incidents solely by hash

The same content appearing on two new assets is scope information, not merely two duplicate log lines. Suppressing globally by hash can hide the second asset.

Separate:

- Transport duplicates: the same event redelivered, not a new detection.
- Repeated detections on the same object/asset per policy: can update the same incident.
- Detections on new instances or object versions: must preserve new scope evidence.
- New verdicts, new sources, or new execution evidence: may shift severity and workflows.

Correlation can group related cases into a campaign while preserving each asset, timestamp, and handling status. Never use stale cached asset lists to send isolation commands to a different instance that reused the name.

### 9.2. Suppression throttles notifications, not events

Rules need scope, duration, rationale, owner, and escalation conditions. During suppression, key evidence or counters continue updating per contract.

New execution evidence, new critical assets, or failed containment may need to break suppression per policy. Do not stay silent solely because the initial case was marked "handled" by one provider.

An allowlist for a test tool or maintenance build does not exempt every file with that name or all activity by a user group. Define bindings and review dates appropriately.

### 9.3. A multi-tier pipeline does not create multiple independent sources

A scanner verdict forwarded through a gateway, SIEM, and case tool can still be the exact same original source. Evidence lineage prevents stacking confidence as if three tools independently confirmed it.

When combining multiple sources, check whether they observed the same artifact, the same time, or different activities. Never merge two processes just because names match, or two files just because paths match.

## 10. Alert delivery and authorized response

### 10.1. Alerts, notifications, and incidents have separate states

```mermaid
flowchart LR
    S[Verified signals] --> R[Normalize and evaluate rules]
    R --> I[Incidents and evidence]
    I --> N[Owned delivery channel]
    N --> T[Scoped triage]
    T --> A[Authorized response]
    A --> V[Verify effectiveness and follow-up]
```

Incidents must be persisted durably, with delivery jobs supporting proper retries. Channel acceptance does not mean an on-call responder viewed it; require acknowledgment, handoffs, and priority-based escalation.

If channels fail, provide status tracking and fallback paths. Never create a new incident for each retry of the same notification, and never close an incident simply because a webhook succeeded.

### 10.2. Responses need exact targets and impact bounds

| Action | Evidence to confirm | What must not be assumed |
|---|---|---|
| Block intake/serving of artifact | Exact object/version and serving paths in scope blocked | Every copy or related host is now safe |
| Quarantine file/object | Artifact storage/access changed per contract | Already-running processes stopped or exposed credentials resolved |
| Terminate process | Exact process instance handled and outcome verified | Persistence or other processes eliminated |
| Isolate asset | Required network scope blocked on exact instance | Malware eradicated or ready for immediate production restore |
| Revoke related credentials | Scoped credentials/sessions blocked per profile | Prior impacts before revocation were undone |
| Cleanup/rebuild/recovery | Steps and checks completed under authorized decision | One clean scan suffices for every case |

Automated responses need conditions, least-privilege identities, blast-radius limits, idempotency, and audits. Never delete every file with the same name or isolate every host sharing a network address on weak signals.

For critical assets, profiles must weigh impact and owner coordination. For signs of active ongoing harm, do not enforce rigid rules requiring full forensic collection before blocking damage.

### 10.3. Balancing harm prevention and evidence preservation

Playbooks must define volatile data, collection permissions, actions that alter scenes, and priority choices per risk level. Do not automatically delete, reboot, or destroy artifacts on every alert.

Nor wait indefinitely while damage spreads just because evidence is imperfect. Requirements must assign authority and record decisions, scope, observed outcomes, and unknowns.

This balance sits within risk-aligned response and recovery design; refer to [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final). Alerts are only one input, not the entire workflow.

## 11. Protecting evidence and suspicious artifacts

### 11.1. Do not turn the alert store into a sample distribution hub

Evidence may include artifacts, digests, process metadata, command lines, or network observations. Require role/case-based authorization, encryption, and retention; suspicious samples need segregated storage and handling.

Never automatically preview, render, extract, or index sample contents using production document processors just to enrich case UIs. If analysis is needed, require isolated environments, appropriate permissions, resource limits, and egress controls.

Never let enrichment jobs automatically fetch URLs extracted from files or command lines using production credentials/networks. Those values are untrusted data, not execution directives.

### 11.2. Provenance and integrity of evidence

Reference exact objects/versions, collection times, sources, handling users/workloads, proper digests, and performed operations. Hashes help check items did not change after recording; they do not prove source accuracy or verdict correctness.

Verdict, containment, and override histories must follow retention policies. Never overwrite a past event with a new conclusion lacking lineage, breaking reconstruction.

Separate permissions to alter rules, delete events, and read samples appropriately. Auditing evidence access/exports is also a control, including for privileged personnel.

### 11.3. Data sent to external tools

Submitting samples, paths, hashes, or telemetry to external analysis services can leak sensitive data or inventories. Require policies on approved services, minimized data, permissions, processing locations, and retention; never upload samples to public services by default for extra verdicts.

Routine notification channels must not carry secrets, tokens, raw memory, or suspicious attachments. Links and metadata still need scope checks—not solely sample buckets.

## 12. Health, latency, and detection quality

### 12.1. Zero positives does not ensure coverage

Disabled sensors, stale engines/content, backed-up scanner queues, unsupported artifact types, or parsers failing on verdicts can all eliminate alerts. Require coverage inventories by asset/flow type plus separate health signals.

A heartbeat proves only agent connectivity per contract, not that all detection features, scan permissions, or response paths remain functional. Synthetic events or controlled checks measure each required segment.

Source silence on a terminated workload can be normal; a lost source on an active protected asset is different. Health rules must tie to inventories and asset lifecycles.

### 12.2. Separating time intervals

Example technical target:

> Under design load, upon receiving a valid `MALICIOUS` verdict under rule MAL-A01, the incident must be persisted and delivered to the accountable channel within at most 60 seconds from the defined intake milestone.

This is a hypothetical threshold. It excludes total time from file arrival until the scanner finishes unless separate scanning/ingest requirements exist.

Measure separately: occurrence-to-scan, scan-to-ingest, rule-to-incident, incident-to-owner, action-request-to-confirmation, and recovery progress. Each milestone needs timestamp sources, operating conditions, and overdue handling.

If reporting only p99, publish metric limits and tail-handling policies. An enqueued isolation command does not meet an "isolated" target without evidence the scope is actually blocked.

### 12.3. Quality and false positives

Track reviewed positives, undetermined conclusions, action successes/failures, overdue cases, and missing-data scopes. Never assume lack of analyst feedback equals false positives.

Precision on labeled cases and recall on ground-truth scenario sets answer different questions. Detecting one test file does not prove coverage of all malware or execution paths.

Changing engines/content, parsers, rules, or allowlists requires compatibility and false-positive impact checks. Never disable rules system-wide because one legitimate artifact triggered falsely; use scoped, reviewed, time-limited exceptions.

## 13. Sample verifiable security requirements

| ID | Requirement | Risk and evidence |
|---|---|---|
| MALERT-01 | Maintain inventories of sources, artifact/asset types, and use cases; publish coverage limits | R1, R3; threat-to-signal map and inventory |
| MALERT-02 | Verdict, scan status, execution, and containment stay separate per source semantics | R3, R4; adapter tests, unscannable/error, and pending actions |
| MALERT-03 | Event sources are verified; outcomes bind accurately to object/version, process, and asset instance | R2; spoofed verdicts, content swaps at same path, and recycled PIDs/hostnames |
| MALERT-04 | Rules define conditions, windows, lateness, scope, and versions; do not rely solely on contextless indicators | R1, R2; scenario replay, baselines, and source lineage |
| MALERT-05 | Alerts carry hypothesis, evidence, quality, impact, and owner without overclaiming infection/remediation | R4, R8; payload inspection and actual timelines |
| MALERT-06 | Dedup/suppression preserves evidence and new assets without collapsing all scopes solely by hash | R5; duplicates, multi-instance, and severity escalations |
| MALERT-07 | Incidents and notifications have durability, status tracking, retries, and measurable escalation | R8; lost acks, channel failures, and shift handoffs |
| MALERT-08 | Intake/serving gates enforce scan policies and content binding without assuming alerts already blocked | R2, R3; TOCTOU versions, direct downloads, and scanner errors |
| MALERT-09 | Reactions have authorization, scope, blast limits, and outcome verification; requests differ from confirmations | R4, R6; wrong targets, unresponsive agents, and isolation scopes |
| MALERT-10 | Evidence/samples/telemetry enforce permissions, lineage, retention, and authorized analysis/sharing | R6, R7; UI/API/export checks, sample stores, and enrichment |
| MALERT-11 | Health/latency measured per stage; missing signals never reported as safe | R3, R8; lost sensors, stale content, queues, and parser errors |
| MALERT-12 | Safe test suites, ground truth, and regression exist for engines/rules/content without overclaiming | R1, R5, R8; test plans, tuning, and rollbacks |

Example rule specification:

```yaml
id: MAL-A01-DEMO
hypothesis: Malicious content observed in a monitored upload
eligibleSignal:
  eventType: MALWARE_SCAN_COMPLETED
  sourceTrust: VERIFIED
  scanStatus: COMPLETED
  verdict: MALICIOUS
requiredBinding:
  - tenantRef
  - objectRef
  - objectVersion
  - contentIdentityEvidence
requiredAlert:
  - Preserve engine and detection-content versions
  - Keep execution and containment states separate
  - Link to protected evidence and the assigned playbook
notificationBudgetSecondsFromAcceptedSignal: 60
reactionProfile: upload-quarantine-demo-v2
qualityBehavior: Preserve unknown or unsupported context explicitly
owner: application-security
```

This sample is not a deployable config for a specific engine. It shows sufficient detail for consistent implementation and acceptance. Quarantine actions still need separate policy and effectiveness checks rather than being assumed complete by this rule.

## 14. Safe testing and acceptance matrix

### 14.1. Choosing the right test types

Use synthetic events, scanner stubs, fault injection, and approved test artifacts. [EICAR](https://www.eicar.org/download-anti-malware-testfile/) provides a non-viral test file to verify products supporting that mechanism.

An EICAR test verifies one detection/alerting path, not that the engine catches all malware, runtime behaviors, or ransomware. If browsers or networks block the test before it reaches the upload scanner, it has not verified the upload scanner either.

Cases below specify properties to verify with synthetic data or approved test artifacts in authorized environments.

### 14.2. Test matrix

| Scenario | Expected outcome |
|---|---|
| Valid positive from trusted source for exact object version | Incident/evidence/owner created per rule without inferring execution beyond evidence |
| Client asserts clean/malicious verdict or spoofs source | Never ingested as trusted conclusion |
| Scanner returns error, unsupported, or partially inspected archive | Not converted to `NO_DETECTION`/clean |
| Content changes while path/name stays identical post-scan | Old verdict does not apply to new bytes/version |
| Same artifact appears across multiple new assets | Per-location scope retained; not globally suppressed by one hash |
| Duplicate transport events or replays | No redundant cases/actions; lineage preserved |
| Recycled PID, hostname, or workload name | No wrong correlation or isolating the wrong instance |
| Second source merely relays first source's verdict | Does not boost confidence as independent confirmation |
| Backups, batch rewrites, or legitimate tools | Rules weigh baseline/context; responses follow appropriate policy |
| Execution evidence arrives after initial upload alert | Incident updated/escalated per policy |
| Quarantine requested but not yet confirmed | Case not closed as resolved |
| Agent receives isolation command but scope not yet effective | Tracked incomplete; measured at specified boundary |
| File blocked but prior execution evidence exists | Does not erase impact hypothesis solely from current block status |
| Scanner/detector fails during file intake | Serving gate enforces fallback policy; health shows status |
| Active suppression when new asset/impact appears | Crucial evidence and escalations are not dropped |
| Notification channel fails or unstaffed queue | Retries/escalation retain explicit status and owner |
| Alert containing canary tokens/PII or unauthorized links/samples | No out-of-scope data/artifacts emitted |
| Enrichment encounters untrusted URLs/paths/command lines | Never treats them as access/execution directives |
| Lost sensor, stale engine content, or parser schema error | Health alert triggers; does not conclude environment is malware-free |
| Test file/event hits only a layer ahead of target scanner | Evidence records exact tested path; coverage not falsely marked |
| Verdict adjusted as false positive or policy changes | Lineage, review, and release checks preserved; history not overwritten |
| Engine, rule, allowlist change, or version rollback | Regression covers positives, benign, unknowns, and reactions |

Inspect rule outputs, incidents, delivery, action requests, and actual control behavior. An HTTP API success or a dashboard saying "handled" does not confirm the asset is protected in scope.

Content/version cases must verify at serving boundaries. Isolation cases must verify exact instances and blocked connections; evidence cases must inspect exports, sample stores, and reader permissions.

## 15. Detection governance and case-closure criteria

Rules, parsers, detection content, baselines, and reaction profiles require owners and versions. When sources change verdict enums or action semantics, re-evaluate mappings before treating the pipeline as compatible.

Case closure needs criteria per incident type: verified false positive, artifact blocked in appropriate scope, or investigation/containment/remediation/recovery meeting approved conditions. Never use one generic closed label to hide unknown impacts.

Releasing a falsely flagged item is also an action requiring authorization, binding/version verification, and auditing. Fixing a signature does not prove all prior activity was benign.

Common specification mistakes:

- **"Positive means the host is infected."** Confuses artifact detection with execution evidence.
- **"No detection means safe."** Ignores coverage, unscannable files, errors, and novel content.
- **"Quarantine requested means handled."** Lacks effectiveness confirmation or prior-impact assessment.
- **"Deduplicating by hash eliminates duplicates."** Loses new assets and per-scope statuses.
- **"Filename/PID suffices to identify objects."** Can assign verdicts or reactions to different instances.
- **"Attach samples to alerts for easier triage."** Moves dangerous items and sensitive data outside controlled zones.
- **"One detected test file proves full malware coverage."** Overgeneralizes beyond tested paths and file types.
- **"No alerts means sensors protect well."** Ignores health, freshness, and lost sources.

A strong malware signal alert specification preserves source semantics, artifact/asset bindings, and observation bounds. Alerts must provide enough evidence to prioritize accurately, route to accountable people, and drive verified responses while protecting data and avoiding harm from wrong actions.
