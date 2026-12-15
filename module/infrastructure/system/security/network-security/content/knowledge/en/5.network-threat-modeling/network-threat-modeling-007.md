# Repudiation and Auditing in Network Threat Modeling

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Repudiation** in the **STRIDE** model, distinguishing it from identity impersonation (Spoofing), data modification (Tampering), and the cryptographic concept of *non-repudiation*.
2. Map evidence flows across VPNs, firewalls, proxies, bastions, cloud services, and applications to locate points at risk of losing accountability.
3. Design an **audit trail** answering "who, did what, when, where, on which object, with what outcome," and understand the limitations of IP addresses, NAT, TLS, and shared accounts.
4. Propose controls that keep logs trustworthy: strong identity, time synchronization, secure log transport, tamper/deletion protection, access control, missing-log monitoring, and evidence lifecycle management.
5. Analyze network events from multiple sources, assess evidence reliability, and explicitly note conclusions that **cannot yet** be drawn from existing data.

## 1. What Does Repudiation Mean?

**Repudiation** is a situation where an actor performs or is alleged to have performed an action and later **denies** it, while the system lacks sufficiently trustworthy evidence to verify what happened. In threat modeling, it is one of the six threat categories in **STRIDE**:

| STRIDE category | Prompting question in a network environment |
|---|---|
| **S**poofing | Can forged identities, tokens, addresses, or devices be used for access? |
| **T**ampering | Can traffic, configurations, records, or evidence be modified? |
| **R**epudiation | After a change or access, can **the actor and action** be verified to have occurred? |
| **I**nformation Disclosure | Can sensitive data leak via traffic, logs, or observability systems? |
| **D**enial of Service | Can services or the log-collection system itself be disrupted? |
| **E**levation of Privilege | Can privileges be gained beyond what was granted? |

Example: a firewall is edited to open Internet access to an internal server. An administrator says: "I did not change that rule." If only the current configuration exists—without events showing **who authenticated, which rule changed, from which session, when, and what outcome the system recorded**—operations teams struggle to verify the denial.

Repudiation does not necessarily mean the denying party is lying. Data may be missing due to an outage, deleted logs, a stolen account, clock skew, or actions executed through a shared account. Threat modeling seeks to **reduce ambiguity** while avoiding conclusions that go beyond the evidence.

### 1.1. Audit, Accountability, and Non-Repudiation

- **Audit logging:** recording significant events in a structure suitable for investigation or compliance.
- **Audit trail:** a chain of records that can be linked together to reconstruct the steps leading to a state or decision.
- **Accountability:** tying an action to a verified identity or session, backed by corresponding oversight processes and responsibility.
- **Non-repudiation** (in the cryptographic sense): an evidence mechanism enabling an independent party to verify that an operation was signed or confirmed by the corresponding key. **Digital signatures** can provide strong support, yet still require key management, identity verification, certificate policies, and a chain of custody; a signature alone does not prove the rightful owner personally pressed the keys if the key or device was compromised.

A log line stating `user=admin` **does not prove** which individual administrator performed the action. Likewise, HMAC uses a **shared symmetric key** to detect modification, yet any party holding the key can produce the MAC; it does not provide independent non-repudiation the way a properly managed digital signature can support.

## 2. Why Is Repudiation Especially Hard in Networks?

In multi-layered systems, traffic does not carry the same identity from end to end:

- **NAT/PAT** rewrites source IPs and ports; many devices may share one public IP.
- **VPN/ZTNA** can bind sessions to users and devices, yet a tunnel IP address does not inherently carry that identity downstream.
- **Reverse proxies/load balancers** terminate client connections and open new connections to backends; backends may see only the proxy's IP.
- **Bastion/jump hosts** can broker multiple administrative sessions; if shared OS accounts are used, target-host logs may not distinguish operators.
- **Containers, Kubernetes, and cloud networks** have ephemeral IPs and workloads; IPs or pods can be reused after redeployment.
- **TLS, mTLS, and QUIC** protect content in transit, meaning intermediate observers do not necessarily see application requests or inner identities.
- **Sampling, packet drops, timeouts, and clock drift** cause incomplete or out-of-order audit trails.

Therefore, **IP + port + timestamp** is supporting correlation data, **not standalone proof of a human's identity**. Information must be stitched across authentication layers, policy enforcement points, network devices, and applications.

### 2.1. Example Administrative Flow Modifying a Firewall

Suppose an operations engineer logs in from a managed personal laptop, passes through a VPN, enters a bastion, and edits firewall policy via a network management system.

```mermaid
flowchart LR
    U["Operator\n+ device"] --> I["IdP / MFA"]
    U --> V["VPN / ZTNA"]
    I -. "Auth decision" .-> V
    V --> B["Bastion"]
    B --> C["Firewall\ncontrol plane"]
    C --> F["Firewall policy"]
    V -. "Session audit" .-> L["Central audit collector"]
    I -. "Auth event" .-> L
    B -. "Command/session audit" .-> L
    C -. "Change audit" .-> L
    L --> S["Controlled storage\ntamper/delete protected"]
    S --> R["Investigation / reconciliation"]
```

**Trust boundaries** to check include: user device ↔ identity system; Internet ↔ VPN/ZTNA; VPN zone ↔ bastion; bastion ↔ control plane; log producers ↔ collector; collector ↔ store; store ↔ investigator.

Every boundary raises the questions: **who can create/modify/delete events, how does the system authenticate the sender, and do records remain trustworthy if one component is compromised?**

## 3. Step-by-Step Repudiation Threat Modeling

### Step 1: Identify Actions Requiring Accountability

Not every packet needs auditing. Prioritize security-sensitive or potentially disputed operations:

- Administrative logins/logouts, failed authentications, granting or revoking VPN/ZTNA sessions.
- Adding, modifying, or deleting firewall/ACL rules, routing, NAT, DNS, VPN, or IDS/IPS configurations.
- Granting, elevating, using, or revoking privileges; rotating certificates, keys, or service accounts.
- Accessing sensitive data, exporting data, connecting to restricted network zones.
- Enabling/disabling auditing, changing retention policies, deleting events, or disabling collectors.
- Executing deployments or changing network policies in Kubernetes/cloud control planes.

For each operation, define the **unit of action**: a rule change spanning multiple API commands should share a common change ID/transaction ID linking all events.

### Step 2: Map Identities and Evidence Sources

| Observation point | Typical evidence | Limitations to note |
|---|---|---|
| Identity Provider (IdP) | User ID, auth method, MFA, device, timestamp | Account or session can be hijacked; login does not prove subsequent actions |
| VPN/ZTNA | Session ID, user/device, assigned tunnel IP, start/end | IPs can be reassigned; some logs lack NAT ports |
| DHCP / NAT / firewall | Leases, IP:port mappings over time, allow/deny decisions | NAT logs may be missing; clock drift causes wrong correlation |
| Bastion / PAM | User, target accessed, session, controlled commands/sessions | Not all access paths may be routed through it; recordings may contain secrets |
| Proxy / API gateway | Authenticated client identity, route, request ID, HTTP method, status | Client-sent headers like `X-Forwarded-For` are untrusted unless normalized by a trusted proxy |
| Application / control plane | Action, resource, authenticated actor, before/after, outcome | If the app is compromised, local logs can be forged or bypassed |
| DNS / IDS / IPS / flow logs | Domain queries, alerts, 5-tuple, bytes, timestamps | Alerts have false positives; NetFlow/VPC Flow Logs lack full app request payloads |
| SIEM / log archive | Cross-source event chains, ingest status, immutable evidence | Still vulnerable to pre-ingest log loss, overly broad admin rights, bad retention |

A **5-tuple** consists of `source IP`, `source port`, `destination IP`, `destination port`, and `transport protocol`. It is very helpful for matching network sessions, yet does not bind directly to an individual person.

### Step 3: Ask "Repudiation" Questions at Trust Boundaries

| Threat scenario | Why repudiation could succeed | Recommended controls |
|---|---|---|
| Admin changes rule and denies it | Only final config remains; no `actor_id` or change audit | Individual admin IDs, MFA, change ID, control-plane audit, approvals for sensitive changes |
| Shared `admin` account used over SSH | Server only logs generic username | Access via bastion/PAM tying sessions to individual users; restrict shared accounts |
| Intruder deletes logs on host | Host holds logs modifiable under same root privilege | Forward early over authenticated channel to separate-privilege store; missing-log alerts |
| Attacker injects fake logs into collector | Collector trusts data from any client | Authenticate sources via mTLS/keys, authorize per producer, validate schema and ingest trails |
| Change made via API lacks request ID | Cannot link API call to change record | Generate ID at trusted gateway/app and propagate across services |
| NAT puts hundreds of hosts behind one public IP | Missing IP:port mappings by time range | Store NAT/lease mappings with accurate timestamps; protect retention |
| Cloud workload deleted after incident | Ephemeral IP reused; audit logged only IP | Log workload ID, namespace, service account, cloud resource ID, and deployment revision |

**Design boundary:** auditing improves detection and event verification; it does not by default stop an already-authorized person from making a change. For critical operations, combine **least privilege, approvals, monitoring, and rollback capability**.

### Step 4: Assess Risk and Trust Assumptions

A simple matrix can help:

| Subject and scenario | Impact | Likelihood | Illustrative priority |
|---|---|---|---|
| Deletion of all active firewall audit logs | High: cannot trace critical changes | Medium if log admin rights are shared | High |
| Missing correlation ID on ACL-modifying API | Medium–high: hard to prove operation chain | High if system does not generate IDs | High |
| A few sampled flows lack payload | Low–medium if app change audit exists | Common given telemetry characteristics | Medium |
| 2-minute clock skew between VPN and bastion | Medium–high: miscorrelates sessions | Depends on time-sync operations | High during sensitive investigations |

These are **relative rankings**; calibrate them to assets, actors, recovery times, investigative obligations, and existing controls. For each risk, document **needed evidence, protections, owner, and test criteria**.

## 4. Designing Investigation-Grade Audit Events

A good record distinguishes **when the event occurred at the source** from **when the log pipeline ingested it** and the authenticated source of the record.

### 4.1. Minimum Field Set

| Group | Suggested fields | Explanation |
|---|---|---|
| Event identity | `event_id`, `event_type`, `schema_version` | Unique ID, event type, structure version |
| Timing | `occurred_at`, `ingested_at` | In UTC with timezone; detects lag or clock drift |
| Actor | `actor.id`, `actor.type`, `auth_session_id` | Authenticated identity or service principal; avoid display names as keys |
| Device / source | `device_id`, `source.ip`, `source.port` | Connection context, **not equivalent to human identity** |
| Action | `action`, `resource.id`, `change_id` | Behavior and affected object |
| Outcome | `outcome`, `reason_code` | Distinguish requested, denied, succeeded, failed |
| Correlation | `request_id`, `trace_id`, `vpn_session_id` | Links across independent log sources |
| Evidence provenance | `producer.id`, `collector.id` | Producer/collector verifiable through ingest system |
| Access control | `authorization.policy_id`, `approval_id` | Policy and approval governing the decision |

Not every field appears in every event. When missing, **explicitly mark null/unknown**—never fabricate identities, IPs, or outcomes. Systems should also define an event catalog and required fields per action type.

### 4.2. Example Firewall Rule Change Record

Addresses below come from documentation ranges; data is illustrative only.

```json
{
  "schema_version": "1.0",
  "event_id": "evt-fw-000127",
  "event_type": "firewall.rule.updated",
  "occurred_at": "2026-11-28T04:15:02.320Z",
  "ingested_at": "2026-11-28T04:15:02.880Z",
  "producer": { "id": "fw-control-plane-1" },
  "collector": { "id": "central-audit-ingest" },
  "actor": { "id": "usr-481", "type": "human" },
  "auth_session_id": "iam-session-719",
  "vpn_session_id": "vpn-session-036",
  "source": {
    "ip": "198.51.100.24",
    "port": 53120,
    "device_id": "device-managed-095"
  },
  "action": "update",
  "resource": {
    "type": "firewall_rule",
    "id": "fw-rule-1042"
  },
  "change_id": "chg-2047",
  "request_id": "req-0a81",
  "authorization": {
    "policy_id": "policy-net-admin",
    "approval_id": "approval-890"
  },
  "outcome": "succeeded",
  "reason_code": "change_applied",
  "changed_fields": ["source_cidr", "destination_port"],
  "config_version_before": "v182",
  "config_version_after": "v183"
}
```

Key points to note:

- `actor.id` is an identifier from a **trusted authentication system**, verified at the control plane—not taken directly from client-supplied data.
- `source.ip` may reflect VPN/proxy/NAT translation. Linking it to a device/user requires consulting corresponding mapping logs and sessions.
- `outcome=succeeded` should have a precise meaning: request accepted, configuration saved, or **enforced on the device**? If those are separate steps, emit **separate events**.
- `changed_fields` / config versions aid change reconciliation, while avoiding logging secrets or entire sensitive configurations.
- `ingested_at` is generated by the ingestion pipeline; helpful to compare against `occurred_at`, though it does not strictly prove the source clock was accurate.

### 4.3. Avoid Exposing Secrets and Personal Data

**Do not log** passwords, API keys, session cookies, bearer tokens, private keys, MFA codes, or full sensitive payloads just to "have extra evidence." For command/session logs, apply masking rules for sensitive data. When detail is required, use immutable references, filtered diffs, or access-restricted evidence stores.

Enforce role-based access control, log **who read/exported/deleted audit records**, apply retention policies, delete on schedule, and limit searches by personal data. Retention periods depend on risk and applicable regulations; **do not invent one universal retention period for all systems**.

## 5. Protecting Audit Trail Integrity and Availability

Auditing can be neutralized when the party performing an action also holds permissions to alter or delete records. A typical pipeline:

```text
[IdP / VPN / Firewall / Bastion / API / Cloud audit]
                     |
             [Agent or native export]
                     |
         [Source-authenticating collector]
                     |
         [Queue/buffer + schema validation]
                     |
     [Privilege-separated log store + retention]
                     |
    [Integrity checks / SIEM / alerts / investigation]
```

### 5.1. Safeguards Across the Log Lifecycle

| Stage | Control | What to test |
|---|---|---|
| Event generation | Every critical action audited; event ID and session ID | Are both succeeded and denied/failed events logged? |
| Time sync | NTP or protected time service, UTC with explicit offset | Does clock drift exceed thresholds; are timezone-less logs rejected? |
| Transport | Authenticated and protected channel like TLS/mTLS; verify producer | Can a spoofed source inject logs; what happens on network outage? |
| Ingestion | Authenticate, validate schema, add ingest time, restrict write scope | Are replays, duplicates, out-of-order, and dropped logs detected? |
| Storage | Privilege-separated store, append-only/immutable retention if available, restrict delete | Can source admins alter or delete stored logs? |
| Verification | Hashes, signatures, or hash chains where appropriate; independent key management | Are edits/deletes/insertions detected, even if a segment is lost? |
| Monitoring | Source heartbeats, gap alerts, ingest lag, sudden volume drops | If a collector fills disk or stops, who gets alerted? |
| Investigation | Record who accessed/exported evidence, chain of custody | Can original copies, accessors, timestamps, and checksums be traced? |
| End of lifecycle | Retention, legal hold when required, policy-driven deletion | Is unauthorized deletion detected while valid scheduled deletion completes on time? |

**Append-only** restricts modifying old data; **immutable storage/WORM** restricts deletion/modification during the lock window. However, neither mechanism resolves cases where an event **was never generated or never reached the collector**. Monitor for missing logs and sequence completeness.

### 5.2. Example Hash Chain to Detect Tampering

A system may generate a chain:

```text
H0 = hash("audit-stream" || stream_id || epoch_id)
H1 = hash(H0 || canonical(event1))
H2 = hash(H1 || canonical(event2))
H3 = hash(H2 || canonical(event3))
...
```

`canonical(event)` denotes a **deterministic, consistent** record encoding; `||` is byte concatenation. Periodically emit a checkpoint (e.g., H3) and **digitally sign or anchor the checkpoint in an independent system**. Consequently, altering an older record breaks verification of the chain; an actor capable of rewriting the entire chain cannot easily legitimize tampering if the original checkpoint is protected outside their control.

Mandatory caveats to state:

- Hashing a log file and storing the hash **in the same place under the same privilege** does not resist an actor able to alter both.
- Tamper detection does not prove **completeness**. Sequence numbers, heartbeats, checkpoints, and gap monitoring are required.
- A hash chain does not prove records were truthful when generated; trustworthy log sources and verified identities are still required.
- Digital signatures require key management, rotation, revocation, private key protection, timestamping, and verification procedures; do not assume automatic legal admissibility in every jurisdiction.

## 6. Correlating Evidence: From IP to Action

Suppose at **11:15:02 ICT (04:15:02 UTC)** a firewall rule is opened. An investigator wants to test a hypothesis: was this action linked to VPN session `vpn-session-036`?

**Evidence-reading workflow**:

1. From the **control plane**, fetch the `firewall.rule.updated` event, `event_id`, `change_id`, `actor.id`, `auth_session_id`, timestamps, and enforcement status.
2. From the **IdP**, look up `auth_session_id`: authenticated identity, authentication time, MFA, device, access decision outcome.
3. From **VPN/ZTNA**, look up `vpn_session_id`, tunnel IP mapping over the **time window**, account/device, and session end time.
4. From **bastion/proxy**, link request/command/session IDs to operations sent to the control plane; check proxy filtering and the truly authenticated client identity.
5. From **NAT/firewall/flow logs**, match `protocol`, source/dest IP:port, and matching times; if NAT is present, inspect **exact-time mappings** rather than treating every public IP as one device.
6. From **change management**, reconcile approvals, approvers, tickets, and before/after config versions.
7. Check **ingest lag**, clock skew, missing logs, integrity/checkpoints, and original storage locations.
8. Report **direct observations**, **plausible hypotheses**, and **insufficiently supported claims** in separate sections.

Example sound conclusion: "The control plane recorded change `chg-2047` under authenticated session `iam-session-719`, linked to VPN `vpn-session-036`; config records confirm version incremented from v182 to v183. Independent evidence is insufficient to confirm the account owner physically typed at the keyboard."

### 6.1. Time Correlation Must Allow Tolerance

Suppose VPN logs have up to ±3 seconds clock skew and bastion logs have ±2 seconds. When joining events by timestamp, pick an **explainable window** (covering skew and actual latency) instead of forcing exact equality. If skew is unknown or logs only have minute resolution, mark the correlation with lower confidence.

Keep **event time** (`occurred_at`) and **receipt time** (`ingested_at`) separate. Logs may be buffered and arrive at the SIEM minutes late while the event still occurred at the source-recorded time.

## 7. Auditing and Detecting Signs of Concealment

Audits support both post-incident investigation and detection of attempts to erase traces.

| Signal | How to detect | What to cross-check |
|---|---|---|
| System stops shipping logs | Lost heartbeat, ingest rate drops to 0, rising ingest lag | Maintenance, network outages, overloaded collectors |
| Audit configuration altered | Events disabling logs, changing retention, lowering log level | Change approvals, operator privileges, maintenance windows |
| Log objects deleted or edited | Storage audit, checkpoint/hash validation failures | Valid deletion policies, retention expiry |
| Firewall changes outside maintenance window | Compare `change_id` against tickets/approvals and schedules | Authorized emergency changes |
| Shared account changes multiple devices | Same principal, multiple sessions/locations, odd hours | Automation tasks, NAT/proxies |
| Operation chain missing steps | `change_applied` present without `change_requested` or approval | Dropped logs, ingest lag, workflow bypasses |

Conceptual monitoring rule example:

```sql
-- Pseudocode SQL: table/column names depend on the actual log platform.
SELECT change_id, COUNT(*) AS applied_events
FROM audit_events
WHERE event_type = 'firewall.rule.updated'
  AND outcome = 'succeeded'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
  AND (authorization_approval_id IS NULL
       OR authorization_approval_id = '')
GROUP BY change_id;
```

The output is a **list for review**, not proof of malfeasance. Some automated/emergency changes may be valid under a separate policy; if exceptions exist, record `exception_id`, approver, and expiry rather than disabling auditing.

### 7.1. Audit Coverage Matters More Than Log Volume

Having massive packet captures or flow logs does not guarantee traceability of rule changes. Network captures generally cannot inspect TLS-encrypted payloads; a packet showing "allow TCP/443" does not reveal which API executed. Therefore, capture **audits at business decision points** (control plane/applications), using network telemetry as supporting corroboration.

Conversely, application audits alone have blind spots if the application is compromised. Correlating **independent sources** (IdP, bastion, firewall/NAT, app audit, cloud control plane, storage audit) strengthens verifiability.

## 8. Hands-On Threat Modeling: Cloud ACL Change

**Context:** An engineer uses SSO and MFA, accessing the cloud console from the corporate network. They hold permissions to edit Network Security Groups (NSGs/security groups). Later, a new rule is discovered allowing SSH from an overly broad source. Operations needs to confirm whether the change was approved and who triggered it.

### 8.1. Assets, Actions, and Boundaries

- **Assets:** security group/NSG, internal instances, audit records, cloud accounts, and SSO sessions.
- **Sensitive actions:** add/edit/delete ingress rules, modify logging config, delete audit objects.
- **Trust boundaries:** device → SSO/IdP → console/API → cloud control plane → data plane; control plane → audit log service → log archive.

### 8.2. Questions to Answer Before Finalizing Design

1. Does every ingress rule update emit a **control-plane event** with resource ID, principal ID, timestamp, outcome, and request ID?
2. Can the SSO session be reliably joined to the assumed cloud role/service principal, device, and MFA event? Can multiple people share a role/session without attribution?
3. Who can disable auditing or delete records? Can infrastructure edit rights be separated from log management rights?
4. Are logs shipped to an independent account/archive with edit/delete restrictions, retention, and gap alerts?
5. Is **API acceptance** distinguished from **effective enforcement** on the resource?
6. If keys or tokens are stolen, what can logs still prove and what supplementary data is needed?

### 8.3. Security Requirements and Acceptance Criteria Table

| Requirement | Example test | Acceptance criterion |
|---|---|---|
| Identify modifier | Perform change from two accounts with similar privileges | Audit captures **distinct principal IDs** and matching auth sessions |
| Record changes | Add then revert an ingress rule in a test environment | Events exist for each change with object ID, request ID, outcome, before/after or version ref |
| Tamper/delete protection | Attempt to edit/delete stored logs using normal ops rights | Action blocked or detected; original copy remains intact |
| Missing-log detection | Temporarily pause agent/export in authorized lab | Gap/heartbeat alert triggers within defined SLO |
| Correlation | Trace from change ID to IdP, control plane, and network session | Full event chain reconstructed with documented clock tolerance |
| Privacy | Inspect log payloads after testing | No passwords, tokens, private keys, or non-audit sensitive data |

**Residual risk:** even with all controls above, a hijacked session or remote-controlled admin device can still cause logs to attribute actions accurately to the **account** without proving the **human** directly issued the command. Flag this risk in reports and add endpoint defenses, phishing-resistant auth, two-person approval, or session controls for ultra-sensitive changes.

## 9. Common Design Mistakes

| Unreliable practice | Consequence | Improvement |
|---|---|---|
| Logging only source IP | Easy misattribution behind NAT, proxies, VPNs | Join authenticated identity, session ID, mappings, and time windows |
| Logging only successes | Misses privilege probing, denied edits, suspicious attempts | Log denied/failed events with explicit schemas |
| Trusting all `X-Forwarded-For` headers | Clients can forge headers | Trust headers only from listed trusted proxies |
| Keeping logs only on the investigated host | High-privilege actors can erase/edit traces | Forward promptly to separate-privilege immutable store with missing-source alerts |
| Inconsistent time sync | Misordered events and mismatched actors | Sync time reliably, store UTC, measure clock drift |
| Capturing full payloads "for easy investigation" | Leaks PII, secrets, or customer data | Collect minimally, redact secrets, restrict access, limit retention |
| Storing checksums next to logs | Anyone able to edit logs can recompute checksums | Anchor checkpoints and keys outside the same privilege boundary |
| Treating IDS alarms as conclusive proof | False positives cause misattribution | Corroborate with packets/flows, hosts, IdP, app audit, and alternate hypotheses |
| Not tracking completeness | Seeing remaining logs and assuming all events arrived | Sequence numbers/heartbeats/gap alerts, end-to-end ingest checks |
| Attributing shared-role actions to one person | Cannot separate sessions, automation, and users | Per-user sessions, JIT/PAM, protected session recording |

## 10. Self-Check Exercises

**Question 1.** Two engineers share the `netadmin` account to SSH into a router. The router saves timestamps and config commands. Has this audit prevented Repudiation?

**Suggested answer:** Insufficient. It records commands under `netadmin` but lacks independent evidence of which individual used the account at that time. Require individual identities, MFA, session-binding PAM/bastion, and protected router logs.

**Question 2.** A firewall log records `src_ip=203.0.113.7`, `dst_port=443` for suspicious access. Can we conclude employee A made the request because A previously held that IP?

**Suggested answer:** No. Check exact timing, NAT/PAT and DHCP leases, VPN sessions, proxies, user authentication, and IP reassignment. One IP address can represent many devices or sessions.

**Question 3.** A system uses a log hash chain but stores checkpoints in the same store as the logs, where all admins have overwrite permissions. An attacker deletes several events and recomputes all hashes. Where is the flaw?

**Suggested answer:** Missing **independent trust anchor** and privilege separation. Move checkpoints/signatures outside the same actor's control; add sequence numbers and missing-log monitoring.

**Question 4.** VPN logs successful login at 10:00; bastion logs an admin session at 09:59:58. Is that proof the bastion was accessed before the VPN?

**Suggested answer:** Not necessarily. Check timezones, clock skew, `occurred_at` vs. `ingested_at`, timestamp granularity, and session IDs. Unnormalized timestamps cannot establish causality.

**Question 5.** A network ACL change appears in cloud audit as `succeeded`; no flow logs show traffic to the backend server. Can we conclude no traffic abused the new rule?

**Suggested answer:** No. Flow logs may be sampled, delayed, disabled, retention-limited, or record only subsets of traffic. Verify logging configs, collection points, visibility scope, host/app logs, and when the rule took effect.

## 11. Design Review Checklist

- [ ] Identified all **repudiable actions** and impact if untraceable.
- [ ] Every sensitive action audited at **decision/enforcement points**, not just packet layer.
- [ ] Actors bound to **individual authenticated identities**, sessions, devices, and effective privileges.
- [ ] Logs include **standardized UTC time**, event/request/change IDs, resource, outcome, and producer.
- [ ] IdP, VPN, bastion, proxy, NAT/firewall, and app/cloud audits can be correlated in time.
- [ ] Ingest channel authenticates producers; central logs protected from edit/delete by operational actors.
- [ ] Mechanisms detect **missing logs**, ingest lag, clock drift, and audit policy changes.
- [ ] Chain of custody and log access are audited; conclusions separate **observations from inferences**.
- [ ] Log data minimized, secrets masked, access controlled, and retained/deleted per approved policy.
- [ ] Tested valid flows, denied flows, disconnects, compromised accounts, and deliberate log-deletion attempts.

## 12. References

- **Microsoft STRIDE**: taxonomy covering Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): principles for collecting, analyzing, and retaining logs.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): **AU (Audit and Accountability)** control family and related access, identification, and system integrity controls.
- [RFC 5424 — The Syslog Protocol](https://www.rfc-editor.org/rfc/rfc5424): syslog format and message structure.
- [RFC 5425 — Transport Layer Security (TLS) Transport Mapping for Syslog](https://www.rfc-editor.org/rfc/rfc5425): transporting syslog over TLS.
- [RFC 5848 — Signed Syslog Messages](https://www.rfc-editor.org/rfc/rfc5848): an approach to authenticating and integrity-checking syslog messages.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): unambiguous timezone-aware timestamp representation.

**Core principle:** design to **reconstruct actions from multiple evidence sources with known trust boundaries**. Good auditing helps verify events and operational accountability; it never justifies inferring human identity with certainty from a single IP, account name, or isolated log line.
