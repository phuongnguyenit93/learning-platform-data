# Failing to Log Denies and Configuration Changes

## 1. Where Is This Mistake Dangerous?

In **SECURITY_NETWORK_SECURITY** systems, enterprises deploy multiple defensive layers: network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, Wi-Fi, and cloud network controls. These layers reject out-of-policy access or alter how traffic is routed. Yet when **denied attempts (denies) are not logged** and **configuration changes are not logged**, operations teams lack evidence of whether controls work as designed, have been altered, or are being abused.

For instance, an engineer receives a report that an application just lost connectivity to its database. The firewall might be blocking intentionally per policy, a new rule might have accidentally blocked a valid flow, or routing/DNS might have failed. Without deny logs and rule-change history, all three scenarios look like timeouts. Operations is forced to guess, extending time-to-recovery and risking overly broad permissions as a "quick fix."

Conversely, an attacker probing administrative services from a low-trust zone may be blocked repeatedly. Blocking works well, yet without generating appropriate signals, the SOC will not know anomalous scanning occurred, cannot correlate with VPN/IDS logs, and cannot tune preventive controls.

**Core issue:** blocking configurations and observability must go together. The goal is not capturing every packet at any cost; the goal is **recording enough useful evidence, in the right places, verifiably**, within performance, privacy, and cost constraints.

### Learning Objectives

After this lesson, learners can:

1. Distinguish denied-traffic logs from authentication, authorization, and configuration-change logs.
2. Describe operational, investigative, and testing consequences when these two critical log groups are missing.
3. Define minimum fields needed to record a deny event or policy change.
4. Design the pipeline for generation, transport, storage, alerting, and event reconciliation.
5. Verify end-to-end logging through authorized scoped tests.
6. Balance coverage against log storms, SIEM costs, secret protection, and retention limits.

## 2. Understanding Three Commonly Confused Log Layers

| Type | Question Answered | Example | Limitation |
| --- | --- | --- | --- |
| **Traffic / policy decision log** | Which traffic was permitted or denied? | Firewall denies TCP from Guest to Management | Does not itself state who modified the rule |
| **Authentication / authorization / accounting** | Which identity logged in, what rights were requested, and what actions ran? | Operator SSH, rejected CLI command, TACACS+ session | May not store complete configuration diffs |
| **Configuration change / audit log** | Who, when, and via which channel changed what configuration? | New firewall rule, VPN group edit, syslog disabled | Does not itself prove the rule works on the data path |

A deny event can originate from multiple sources:

- **Firewall/ACL/NGFW:** rejects a connection or packet per policy.
- **VPN/ZTNA:** rejects an access request or out-of-role resource assignment.
- **AAA/RBAC:** rejects login, command authorization, or administrative action.
- **DNS filtering:** blocks a domain query per policy.
- **Cloud:** some platforms offer flow logs or audit logs reflecting denied actions, depending on service and configuration.
- **NAC/Wi-Fi:** denies network admission or VLAN/SSID assignment.

**There is no single uniform deny-log standard across all products.** Some firewalls log per connection, some log only when logging is enabled on the rule, some apply filtering/rate limiting, and some *implicit deny* mechanisms generate no logs by default. Always inspect the behavior of the specific appliance, version, and traffic path.

Configuration changes also span multiple stages:

1. **Administrative access:** who logged in, from where, and by what method.
2. **Change intent:** requested ticket, pull request, command, or API call.
3. **Configuration delta:** what was added, deleted, or modified; before/after revisions.
4. **Actual application:** did commit, push, reload, HA sync, or deployment succeed?
5. **Operational effect:** did policy behavior actually change as designed?

A log line stating "user ran configure command" **is not equivalent** to proof that changes were saved/committed; nor does it show the final behavioral effect of rules.

## 3. Consequences of Not Logging Denies

### 3.1. Unable to Distinguish Intended Blocking from System Failure

When a TCP connection times out, potential causes include:

- Packets dropped by a firewall per policy.
- Missing route or traffic taking a different path.
- Target down, service not listening, or host overloaded.
- Return packets blocked, NAT broken, or stateful session expired.
- DNS resolving the wrong target, or VPN/link disruption.

**Timeouts do not prove a deny.** Without policy decision logs, engineers struggle to separate valid firewall blocks from infrastructure failures. This leads to fixing the wrong cause, widening rules excessively, or breaking other business flows.

### 3.2. Lost Investigation and Detection Signals

Certain deny events carry high value for the SOC:

- Repeated attempts to reach the management plane from Guest zones or unauthorized Internet sources.
- Standard VPN identities persistently probing unpermitted subnets.
- A cloud workload attempting connections across multiple sensitive zones.
- Devices querying unauthorized DNS resolvers or domains repeatedly blocked by filters.
- Unusual deny spikes immediately following a firewall or group-membership change.

Missing these events hinders correlating lateral activity, testing threat-model hypotheses, and validating IDS/IPS. However, **an isolated deny does not confirm an attack**: it may stem from a misconfigured app, authorized scanning, or automated retries.

### 3.3. Inability to Prove Protection Effectiveness

In network security testing, checks like "Guest must be blocked from reaching Management" require evidence from the right source. If a tester sees only a timeout while the firewall has no logs or no matched rule ID, the verdict must remain **inconclusive** until corroborating evidence is found. Logging policy decisions catches regressions and reduces reliance on guesswork.

## 4. Consequences of Not Logging Configuration Changes

A device may work properly today and drift from baseline after a single edit:

- A temporary firewall rule opened for maintenance is never revoked.
- Appliance admin privileges or VPN roles are expanded without an approver.
- IPS switches from `block` to `monitor` during troubleshooting and stays there.
- The syslog/SIEM target is deleted or pointed to a defunct collector.
- Cloud console security groups are edited directly outside Git/IaC.
- DNS policies or Wi-Fi settings change after an upgrade with no change log.

When the audit trail is missing:

| Investigative Question | Difficulty Without Logs |
| --- | --- |
| Who modified the allow rule? | Only current config is visible; hard to trace actor |
| When was the rule modified? | Cannot align accurately with incident timeline |
| Was the change approved? | Cannot link to a ticket/change window |
| What was the previous state? | Difficult to roll back safely or compare diffs |
| Was the config deployed completely? | Unknown which apply/commit steps failed |
| Did the change affect live traffic? | Lacks effective-policy verification and regression testing |

Important note: **periodic config backups do not replace audit logs**. Backups help restore systems and compare point-in-time snapshots, yet rarely identify the actor and detailed sequence between two snapshots.

## 5. Essential Fields in a Deny Event

Not every appliance emits the same field set. Define the **minimum fields needed for investigation**, normalized via schemas at the collector:

| Field | Purpose |
| --- | --- |
| `timestamp`, timezone, precision | Align log sources on a unified timeline |
| `device_id`, hostname, site/zone | Identify which enforcement point made the decision |
| `action=deny/drop/reject` | Distinguish actual outcome and reason if provided |
| `rule_id` / policy ID | Trace back to rule, change record, and owner |
| `src_ip`, `src_port`, `dst_ip`, `dst_port`, `protocol` | Correlate flows with probes, IDS/IPS, and apps |
| `src_zone` / `dst_zone`, interface or VRF | Analyze paths and segmentation |
| `nat_original` / `nat_translated` when supported | Avoid confusing pre-NAT and post-NAT addresses |
| `user` or device/workload identity if available | Link to VPN, IAM, or AAA |
| `event_id` / `session_id`, action reason | Correlation and deduplication |
| `policy_revision` / firmware version | Understand behavior at event time |

Not every dropped packet carries user identity; pure network traffic may have only IP/port. Never assume an IP belongs to a specific person, especially behind NAT, proxies, or DHCP. When fields are absent, reporting should state **unavailable/unknown** rather than inventing values.

### Normalized Deny Event Example

This is **illustrative JSON** for a normalized log; it is not raw output from a specific vendor:

```json
{
  "event_id": "deny-lab-000182",
  "event_type": "network.policy.deny",
  "timestamp": "2026-11-28T09:12:11+07:00",
  "device_id": "fw-lab-edge-01",
  "policy_revision": "rev-018",
  "rule_id": "deny-guest-to-mgmt",
  "action": "deny",
  "src_zone": "guest",
  "dst_zone": "management",
  "src_ip": "192.0.2.25",
  "src_port": 49152,
  "dst_ip": "198.51.100.10",
  "dst_port": 22,
  "protocol": "tcp",
  "transport": "syslog-tls",
  "correlation_id": "authorized-test-044"
}
```

IPs belong to documentation-reserved ranges (RFC 5737). Real tests require authorized sources, targets, and methods. `transport` here describes the delivery path to the collector; it is neither a mandatory device field nor proof the transport is secured without corresponding monitoring and verification.

## 6. Essential Fields in a Configuration Change Event

A configuration change event sufficient for investigation should include:

| Field | Meaning |
| --- | --- |
| Operator/service account identity | Who or what system requested the change |
| Auth/session/bastion ID | Links session and administrative source |
| Device, asset group, environment | Scope affected by the change |
| Exact timestamp | Correlates incidents and related logs |
| Change channel | CLI, API, GUI, IaC, controller, or automation |
| Change ticket / PR / approval | Authorization basis if required by process |
| Operation type | Add/delete/update, commit, rollback, apply |
| Modified object | Rule ID, object group, interface, AAA/DNS/VPN setting |
| Baseline revision and before/after hash | Detects divergence, supports investigation/rollback |
| Execution outcome | Requested, succeeded, failed, partial, not verified |

Separate **change request logs from change application logs**. An API returning HTTP 200 or a CI job finishing green does not guarantee every HA peer synchronized the policy. Readback, revision/commit IDs, and regression tests may be needed to prove actual state.

Example event:

```json
{
  "event_id": "change-lab-0031",
  "event_type": "network.config.commit",
  "timestamp": "2026-11-28T09:14:00+07:00",
  "device_id": "fw-lab-edge-01",
  "actor": "network-operator-042",
  "source": "managed-bastion",
  "session_id": "bastion-session-778",
  "channel": "api",
  "change_ticket": "CHG-LAB-031",
  "object_type": "firewall_rule",
  "object_id": "deny-guest-to-mgmt",
  "before_revision": "rev-018",
  "after_revision": "rev-019",
  "operation": "update",
  "apply_result": "succeeded",
  "verification": "pending"
}
```

`verification: pending` reminds operators that the device accepted the change, yet **behavior has not been verified**. Full diffs may contain internal addresses, user details, keys, or passwords. Restrict read access to authorized personnel, redact secrets, and consider keeping sensitive diffs in protected storage instead of shipping raw secrets to the SIEM.

## 7. Log Pipeline Architecture from Device to Responder

```mermaid
flowchart LR
    F["Firewall / ACL / VPN"] -->|deny and audit events| C["Protected collector"]
    N["Network devices / DNS / NAC"] -->|system and policy logs| C
    A["API / IaC / AAA / bastion"] -->|change and session logs| C
    C --> P["Parse, normalize, enrich asset and identity"]
    P --> S["Storage + integrity protection + retention"]
    P --> R["Correlation / SIEM rules"]
    R --> T["SOC / NOC triage"]
    S --> H["Investigation / audit / regression testing"]
    T --> H
```

Depending on scale, pipelines may span multiple collectors, queues, and stores. Verify clearly:

1. **Source:** are events generated at the actual decision point or only at the app tier?
2. **Transport:** does the collector receive logs within required latency, encrypted and authenticated as needed?
3. **Normalization:** do parsers preserve action, rule ID, identity, and timestamp without dropping fields?
4. **Storage:** can logs be retrieved by asset, timeframe, and correlation ID?
5. **Detection:** do critical events trigger alerts and route to the right queues?
6. **Resilience:** if the collector disconnects, does the device buffer or report log loss?
7. **Protection:** can someone authorized to edit policies unilaterally delete all evidence?

### Choosing Transport Mechanisms

- **UDP syslog:** simple to configure, yet can drop records under congestion; offers no delivery guarantee.
- **TCP syslog:** reduces some transit loss, yet does not inherently guarantee encryption or durable receiver storage.
- **Syslog over TLS** (implemented per product standards): protects the channel; still requires target verification, certificate management, and ingest pipeline checks.
- **Agents/APIs/cloud-native log export:** have distinct mechanisms and latencies; verify quotas, batching, retries, and access rights.

No transport turns every log into "guaranteed received." Use heartbeats, drop counters, queue lag, ingest alerts, and periodic end-to-end event retrieval tests.

## 8. Log Denies by Risk, Do Not Blindly Log Every Packet

Enabling logging on high-volume rules on busy networks can cause event surges. A **log storm** can overload the firewall, collector, or SIEM, dropping the very events that matter most.

| Deny Category | Suggested Priority | Configuration Guidance |
| --- | --- | --- |
| Out-of-policy management-plane access | High | Log full rule/source/zone; alert with context |
| Access across distinct privilege zones | High | Log on monitored trust boundaries |
| Anomalous VPN/AAA authorization denies | High | Correlate identity, role, resource, and session |
| Detection-scenario DNS security denies | Risk-based | Log domain, policy, identity within privacy rules |
| High-volume background drops from Internet noise | Policy-based | Optimize with rate limiting, sampling, aggregation where permitted |
| Routine health traffic intentionally blocked | Lower once verified | Tune rule/log volume while retaining periodic testability |

**Never disable logging on sensitive rules just because alerts are noisy.** Separate three concerns:

- **Event generation:** whether the deny is recorded.
- **Event collection:** whether records are retained or dropped by quotas/rate limits.
- **Detection:** whether an alert requiring triage is fired.

A rule can **log thoroughly to storage** while **alerting only above thresholds**, when originating from sensitive zones, or upon correlated sequences. This preserves forensic evidence within budget far better than turning every deny into an alert.

### Estimating Log Volume Cost

Suppose an average of 100 events/second at 600 bytes per event:

\[
100 \times 600 \times 86\,400 = 5\,184\,000\,000\ \text{bytes/day}
\]

That equals roughly **5.184 GB of raw data per day** (decimal units), before metadata, indexing, replication, and retention. Over 30 days, roughly 155.52 GB raw. This illustrates storage sizing, not throughput of any specific device.

For higher traffic rates, measure actual events per second, bytes per event, drop rates, and latency before enabling detailed logging broadly. Roll out in phases and watch appliance performance.

## 9. Frequently Overlooked Logging Locations

### 9.1. Implicit Deny and Default Policies

Many systems apply a default rule rejecting traffic that matches no allow rule. **Do not assume implicit deny logs automatically.** To observe blocked flows at critical boundaries, inspect default-deny logging settings or add an explicit logged deny per platform semantics. Adding rules must not alter rule order or intended policy behavior.

### 9.2. IPv6 and Parallel Paths

An appliance may enforce IPv4 logging properly while IPv6 lacks corresponding logging or segmentation. Check both stacks wherever used. Likewise, SD-WAN, secondary VPNs, network VRFs, or cloud private endpoints may traverse different enforcement points than the main path.

### 9.3. Cloud and Containers

Cloud security groups, network ACLs, routes, firewall services, and Kubernetes NetworkPolicies differ in logging capabilities. A VPC-level flow log may omit the exact rule ID causing a deny; API audit logs prove **who changed the policy**, while flow logs help show **where traffic went and how it was handled**. Link account, region, resource ID, and timestamps to avoid misattributing dynamic workloads.

### 9.4. GUI/API Configuration Edits

If only CLI command accounting is enabled, edits via GUI, controller, or API may go unrecorded. Collect audit events from management UIs, controllers, IaC systems, CI/CD, and cloud control planes, and reconcile deployment results. Never rely solely on login logs to infer configuration edits.

### 9.5. Modifying Logging Mechanisms Themselves

Actions such as **disabling syslog**, **switching collectors**, **lowering severity**, **disabling auditing**, **altering SIEM rules**, or **shortening retention** can blind subsequent visibility. Monitor these edits via an independent layer where feasible: controller logs, OS logs, change management, drift detection, and "missing heartbeat" alerts.

## 10. End-to-End Deny Logging Verification

Checking an "Enable logging" box in the UI is not enough. Verification requires behavior and evidence:

1. **Approval:** RoE or ticket specifying source/destination, test method, duration, intensity, and owner.
2. **Select control:** identify the exact policy/rule and flow that must be blocked; use lab/staging assets or approved targets.
3. **Run safe probe:** send a small number of valid in-scope requests; record test ID, timestamp, source identity, and connection tuple.
4. **Observe source:** confirm the event was generated at the expected firewall/enforcement point with exact action and rule ID.
5. **Observe destination:** confirm the collector/SIEM ingested the same event within SLA with required fields and aligned timestamp.
6. **Reconcile behavior:** separate policy block from DNS/routing/target fault; run a positive control when permitted.
7. **Store evidence:** retain event ID, policy revision, test ID, log query, and outcome for regression tracking.

### Suggested Test Matrix

| ID | Scenario | Expected Behavior | Required Evidence |
| --- | --- | --- | --- |
| D-01 | Guest → management device TCP/22 | DENIED | Correct rule ID, event at firewall and collector |
| D-02 | Bastion → management device TCP/22 | ALLOWED | Legitimate connection still succeeds |
| D-03 | Standard VPN user → management subnet | DENIED | Corresponding VPN/AAA or firewall policy, matched identity |
| D-04 | DNS client to prohibited resolver | DENIED per policy | Resolver/firewall event and source info |
| D-05 | IPv6 Guest → Management | DENIED | IPv6 control and actual captured log |
| D-06 | Sample deny generated right as collector recovers | Ingested or log-loss alert raised | Buffering/retry/health evidence matching platform capability |

Never mark D-01 PASS solely because the probe timed out. If source logs do not appear or lack confirmation of blocking by the right rule, the verdict must be **UNKNOWN/ERROR** as appropriate, while the logging test itself **FAILS** if a record was expected and never emitted.

## 11. End-to-End Configuration Change Logging Verification

Design a **harmless, approved test change in an appropriate environment**, such as editing the description of a lab object or creating an unattached object outside production policy. A routine test should not edit critical production security rules without full change control.

1. Record baseline: asset ID, revision, actor, source, ticket, and current state.
2. Perform the approved change through one channel: CLI/GUI/API/IaC.
3. Confirm the appliance/controller emitted an audit event with right actor, object, action, and timestamp.
4. Confirm the log arrived at the collector and is searchable by ticket or correlation ID.
5. Read back configuration to confirm apply/commit status; never confuse "requested" with "effective."
6. Once verified and accepted, archive snapshots, protected diffs, and test results.
7. Repeat corresponding tests across all authorized edit channels; never infer API logging from CLI logging.

### Example Log Configuration Checklist

- [ ] Logging exists for logins, logouts, auth failures, and privilege escalations.
- [ ] Logging exists for ACL, firewall policy, NAT, VPN role, AAA, and service hardening edits.
- [ ] Actor/service identity links to session, device, ticket, and timestamp.
- [ ] Before/after revision or commit IDs are captured where supported.
- [ ] Separate logging tracks actions that disable, redirect, or lower log levels.
- [ ] Readback confirms whether changes applied or failed.
- [ ] Affected network flows and detection events are re-tested.

## 12. Validating Log Quality Using Offline Data

The example below reads only pre-collected test events, **making no network connections and changing no configurations**. `events.json` models both a deny and a config change with minimal fields.

```json
[
  {
    "event_id": "deny-001",
    "event_type": "network.policy.deny",
    "timestamp": "2026-11-28T09:12:11+07:00",
    "device_id": "fw-lab-edge-01",
    "action": "deny",
    "rule_id": "deny-guest-to-mgmt",
    "src_ip": "192.0.2.25",
    "dst_ip": "198.51.100.10",
    "protocol": "tcp",
    "dst_port": 22,
    "correlation_id": "authorized-test-044"
  },
  {
    "event_id": "change-001",
    "event_type": "network.config.commit",
    "timestamp": "2026-11-28T09:14:00+07:00",
    "device_id": "fw-lab-edge-01",
    "actor": "network-operator-042",
    "object_id": "deny-guest-to-mgmt",
    "before_revision": "rev-018",
    "after_revision": "rev-019",
    "change_ticket": "CHG-LAB-031",
    "apply_result": "succeeded"
  }
]
```

A minimal validator checking schema per log type:

```python
import json
import sys
from datetime import datetime
from pathlib import Path

REQUIRED = {
    "network.policy.deny": {
        "event_id", "event_type", "timestamp", "device_id",
        "action", "rule_id", "src_ip", "dst_ip",
        "protocol", "dst_port", "correlation_id",
    },
    "network.config.commit": {
        "event_id", "event_type", "timestamp", "device_id",
        "actor", "object_id", "before_revision",
        "after_revision", "change_ticket", "apply_result",
    },
}

def valid_timestamp(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.utcoffset() is not None
    except ValueError:
        return False

events = json.loads(Path("events.json").read_text(encoding="utf-8"))
issues = []
seen_ids = set()
seen_types = set()

if not isinstance(events, list):
    raise ValueError("Expected a list of events")

for index, event in enumerate(events):
    if not isinstance(event, dict):
        issues.append(f"Item {index}: invalid event object")
        continue
    event_type = event.get("event_type")
    if event_type not in REQUIRED:
        issues.append(f"Item {index}: unexpected event type")
        continue
    seen_types.add(event_type)
    missing = [k for k in REQUIRED[event_type] if event.get(k) in (None, "")]
    if missing:
        issues.append(f"Item {index}: missing {sorted(missing)}")
    if not valid_timestamp(event.get("timestamp")):
        issues.append(f"Item {index}: invalid timestamp")
    if event.get("event_id") in seen_ids:
        issues.append(f"Item {index}: duplicate event ID")
    seen_ids.add(event.get("event_id"))
    if event_type == "network.policy.deny" and event.get("action") != "deny":
        issues.append(f"Item {index}: unexpected deny action")

for required_type in REQUIRED:
    if required_type not in seen_types:
        issues.append(f"Missing event type: {required_type}")

if issues:
    print("\n".join(issues), file=sys.stderr)
    sys.exit(1)

print("PASS: sample deny and change events contain required fields")
```

Running against the sample data passes for **field completeness in those two events**. It **does not prove** the appliance generated every event it should have, or that collectors never dropped logs. End-to-end proof requires comparing count and identities of generated test runs against retrieved records, checking sequence/correlation IDs, clocks, queue lag, duplicates, and missing events.

In practice, different product types need dedicated adapters/schemas; never force every device to emit exact fields it does not support. Missing critical fields must be documented openly as coverage limitations rather than filled with guesses.

## 13. Correlating Denies with Config Changes During Investigation

A deny event occurring after a rule edit does not by itself prove the edit caused it: timing could be coincidental or another layer could be responsible. Correlate across:

- **Device or policy enforcement point** and rule/policy ID.
- **Change and effective timestamps:** requested, committed, applied, synchronized, and readback.
- **Source/destination, zone, protocol, and port** of the affected flow.
- **Config revision:** under which policy version was the event logged?
- **Change ticket, user/service identity, and approval conditions.**
- **Other controls:** routing, NAT, DNS, VPN, cloud policies, and app health.

Example investigation timeline:

```text
09:10  Change ticket requests updating App -> DB policy
09:14  Audit: operator updates firewall rule, commit succeeds
09:15  Readback: policy revision increments rev-018 -> rev-019
09:16  Firewall deny: App -> DB, rule_id = deny-app-to-db
09:17  App health check: database connection failed
09:18  SOC/NOC correlates deny with recently applied change
09:25  Configuration restored per approved runbook
09:27  Positive test: App -> DB works again
09:29  Negative test: Guest -> DB remains denied
```

This is a hypothetical timeline illustrating how to use evidence to establish root cause and post-fix checks. Real rollbacks require approval, snapshots, and impact checks; never auto-revert configurations merely because a deny event appeared near a change timestamp.

## 14. Actionable Alerts Instead of Alerting on Every Event

Practical SIEM/SOC use cases:

| Use Case | Signal | Action |
| --- | --- | --- |
| Out-of-policy management access | Multiple denies from Guest/Internet to admin ports | Verify source, rule, scope, authorized activity |
| Sensitive firewall rule change | Config permits broad source to Management | Check ticket, review diff, risk, and effective state |
| Logging disabled or lowered | Config audit shows log policy changed; or heartbeat lost | Verify owner and log path; escalate priority on lost visibility |
| Syslog/flow export failure | Collector gap, queue errors, sudden ingest drop | Investigate source, TLS/quota, pipeline, and buffers |
| Post-deploy deny spike | Denies on a rule or app flow surge alongside change ID | Check legitimate flows; roll back if needed |
| Repeated VPN authorization denies | Denies for an identity or resource | Distinguish provisioning errors, app bugs, and suspicious behavior |

Alert thresholds must reflect traffic baselines, asset criticality, and live testing. Never pick one global threshold across the entire network without measuring noise. Tag authorized test events via correlation IDs so the SOC separates tests from unexpected activity.

**If no events exist**, SIEM rules alone cannot confirm "no attack occurred." A log gap is an **absence of evidence** and needs its own representation and alerting.

## 15. Protecting Integrity and Traceability

Logs can contain sensitive information and are also prime targets for deletion or tampering to hide activity. A secure logging design requires:

1. **Privilege separation:** separate firewall-rule edit rights from log management/deletion rights where feasible.
2. **Protected transport:** authenticate collectors, encrypt as needed, restrict network paths and certificates.
3. **Time synchronization:** secure NTP per architecture, monitor clock drift, and log consistent timezones.
4. **Raw preservation:** retain raw events or original data under proper access control alongside normalized records for search.
5. **Tamper resistance:** apply tamper-evident/append-only storage where required, audit log access, run integrity checks, and enforce retention policies.
6. **Redundancy:** buffering/queues, heartbeat loss alerts, and defined behavior during storage/collector outages.
7. **Privacy:** data minimization, secret redaction, clear read permissions, and retention aligned with organizational policy.
8. **Recovery:** periodically test retrieval of historical logs for investigations and audits.

Do not assume shipping logs to a shared SIEM guarantees immutability. Check who administers the SIEM, who can delete indices, alter parsers, disable detections, or shorten retention, and design appropriate controls.

## 16. Post-Change and Operational Logging Lifecycle

### 16.1. Before Change

When preparing to edit firewalls, ACLs, VPNs, DNS, Wi-Fi, or cloud policies:

- Identify affected flows and assets.
- Define required deny events and audit events post-change.
- Check log settings, retention, load limits, and path to collectors.
- Prepare positive/negative regression tests, operators, and rollback plans.
- Reconcile change authorization against tickets and admin roles.

### 16.2. During Change

Record operator, session, request, before/after configs, commit status, and timestamps. Watch for unexpected business-flow denies, log-disablement events, and app impact. If a log source drops, note the temporary blind spot and approved stop conditions.

### 16.3. After Change

- Read back configuration and verify active rules/versions on the real appliance.
- Verify **permitted** flows still work.
- Verify **prohibited** flows remain blocked.
- Verify both event types arrived at the collector/SIEM and are searchable.
- Save evidence, policy revision, test results, and exception assessments.

### 16.4. Scheduled Operations

Monitor log-source liveness, event loss rates, ingest lag, critical-rule logging coverage, and audit trails across every edit channel. Run tests on a regular cadence, especially after firmware upgrades, SIEM/parser changes, log-route changes, or cloud audit policy updates.

## 17. Distinguishing Missing Logs by Design from Pipeline Outages

| Symptom | Likely Cause | Check |
| --- | --- | --- |
| Device shows deny logs, SIEM does not | Collector/TLS/network, parser, or ingest filter | Compare raw logs on device vs. collector; check queues |
| No deny logs on device | Rule logging off, implicit deny unlogged, traffic on another path | Inspect matched rule, traffic path, and enforced policy |
| Audit shows login but lacks config diff | Only auth accounting enabled; GUI/API under-audited | Enable proper config audit source; capture before/after revisions |
| Events delayed by minutes | Batch exports, retries, SIEM ingest lag | Measure source vs. ingest time; set realistic SLOs |
| Logs arrive missing key fields | Parser normalization, source format, or schema mapping | Compare raw event vs. parsed event; fix parser |
| Events lack accurate timestamps | Wrong NTP, mismatched timezones, device bug | Inspect time sources and metadata |
| Duplicate events | Collector double-forwarding, reconnect retries, HA | Deduplicate using event ID, source, and correlation |
| Events drop under load | Rate limits, queue overflow, SIEM quotas | Monitor drop counters, sizing, buffers, and priority policies |
| Config change logs lack human name | Shared accounts, controller service identities | Bind bastion/IdP/PR sessions to service accounts; reduce sharing |

**Do not fix missing logs by enabling all logging everywhere immediately.** Locate the drop point, size capacity, test on a small device group, and verify end-to-end signals.

## 18. Scenario Exercise: Widened Rule and Disabled Logging

**Context:** an enterprise segments its network into Guest, Application, Database, and Management. Firewalls block Guest → Management; VPN assigns permissions by group. During maintenance, an operator adds a temporary rule permitting a broader admin subnet and sets the deny rule's log level to `none` to reduce event volume. Afterward, the SIEM stops seeing denies in sensitive zones, and on-call receives an alert that an app lost DB connectivity.

**Tasks:**

1. Explain why missing deny logs and missing change audit logs create two separate blind spots.
2. Specify the minimum data to pull from firewalls, AAA, controllers/IaC, tickets, and SIEM to build a timeline.
3. Distinguish three hypotheses: policy blocking App → DB, routing/NAT fault, or the DB service itself being down.
4. Write two acceptance tests: Guest → Management must be DENIED and App → DB must be ALLOWED, including source/dest and log evidence.
5. Describe how to verify re-enabling logging does not cause overload and events reach the SOC.
6. Propose a temporary-rule workflow covering ticket, owner, expiry, readback, audit, and regression.
7. Explain why a test showing only a timeout and no matching log cannot be marked PASS.

**Evaluation hints:** good solutions use factual evidence, confirm owner and approval, restore useful logging without breaking valid flows, and trace events from appliance to monitoring system.

## 19. Self-Check Questions

**Q1.** A firewall has an implicit deny, yet the SIEM shows zero deny records. Can you conclude the firewall allowed the traffic?

*Hint:* No. Some appliances do not log implicit deny by default, logs may drop, or traffic took another path. Check configs, paths, hit counters, and test evidence.

**Q2.** An operator's SSH session appears in AAA accounting without before/after configuration. Is that sufficient change audit?

*Hint:* No. Actual config-change audit sources, revision/commit IDs, and ticket correlation are needed; session logs rarely contain full diffs.

**Q3.** Why shouldn't alerts fire on every deny event?

*Hint:* Denies occur frequently during normal operation; alerting on all creates alert fatigue. Store evidence by criticality, correlate, and alert with context.

**Q4.** A test times out with no deny event found. How should the result be recorded?

*Hint:* UNKNOWN/ERROR for the policy-block conclusion; note the missing evidence, inspect service, routing, and log path. If logging criteria required an event, the logging test failed.

**Q5.** Staff edited a firewall through the GUI; CLI logs show nothing. How do you audit the change?

*Hint:* Collect GUI/API/controller audit logs and change management records, tying identity/session, ticket, and before/after revisions; never restrict audits to CLI.

**Q6.** Device deny logs are intact locally, yet the SIEM missed all events for 20 minutes. Which controls could have failed?

*Hint:* Transport, collector, parser, queue, ingest quota, or storage. Compare source raw logs with destination, locate the gap, and trigger pipeline health monitoring.

## 20. Operational Checklist

- [ ] Inventory rules, traffic boundaries, and audit sources needing logging by risk level.
- [ ] Know exactly which appliances log explicit/implicit denies and when they do not.
- [ ] Capture action, timestamp, source/dest, rule/policy ID, and asset identity where supported.
- [ ] Log changes across CLI, GUI, API, IaC, and controllers with actor and ticket.
- [ ] Perform readback or snapshots to prove changes took effect.
- [ ] Ship events over protected pipelines and verify retrieval in SIEM/collector.
- [ ] Monitor heartbeats, drop counters, ingestion lag, and disconnected log sources.
- [ ] Manage load limits, retention, secret protection, and log read/delete privilege separation.
- [ ] Alert on anomalous admin behavior, sensitive policy edits, and logging disablement.
- [ ] Negative tests prove prohibited flows are blocked with trustworthy evidence.
- [ ] Positive tests confirm valid flows remain unaffected.
- [ ] Regression tests cover logging and auditing after config changes or upgrades.
- [ ] Assign owners, runbooks, and investigation workflows when expected log evidence is missing.

## Conclusion

**Failing to log denies and configuration changes** makes network defenses hard to verify, hard to operate, and hard to investigate during incidents. Operations must know **what the control point decided** and **who altered that control's behavior, when, and under what approval**. Logs must be generated at the right source, delivered reliably to monitoring, hold sufficient data for correlation, be protected, and be tested regularly. Combining deny logging with change auditing, positive/negative tests, and drift management enables early detection of deviations, faster troubleshooting, and sustained security assurance across network changes.
