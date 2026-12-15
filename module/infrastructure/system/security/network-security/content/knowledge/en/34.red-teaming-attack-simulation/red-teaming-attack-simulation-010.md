# Protecting Production Data During Exercises

## 1. Why Is Data Protection the Most Critical Boundary in Red Teaming?

In a red team exercise, the objective is **evaluating defensive capabilities against simulated attack behaviors**: which systems can be reached, which controls detect anomalous activity, how defenders respond, and which risk paths still need remediation. A successful exercise does not require stealing real customer data, disrupting applications, or proving destructive capability by inflicting real damage.

**Production data** is data serving the organization's live operations, including customer information, employee records, transactions, operational logs, credentials, encryption keys, application secrets, databases, storage objects, system snapshots, and backups. Data that appears "secondary"—such as table names, schemas, object storage listings, hostnames, email addresses, or session IDs—can still be sensitive when combined with other sources.

An insufficiently bounded exercise can cause severe consequences even with well-intentioned operators:

- A read-permission check accidentally pulls thousands of personal records instead of merely verifying access rights.
- Packet captures or proxy tools store decrypted HTTPS contents, session tokens, and customer form inputs.
- Screenshots capture passwords, API keys, or user info, and are later embedded into widely shared reports.
- Data-theft simulations use uncontrolled Internet channels and send real data outside the corporate environment.
- An overly privileged test account performs writes, deletes, encryption, or creates copies containing production data.
- Red team logs, dumps, or temporary files persist past expiry, creating an additional compromise surface.

This lesson belongs to the **Red Teaming and Network Attack Simulation** chapter of the **SECURITY_NETWORK_SECURITY** module. Defensive layers—network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, Wi-Fi, cloud, and connection authentication—provide both access scope and observability. The lesson's goal is uniting security testing with **safeguarding the confidentiality, integrity, and availability of production systems**, even when testing realistic intrusion scenarios.

### Learning Objectives

After this lesson, learners can:

1. Distinguish evidence sufficient to prove risk from real data that need not be collected.
2. Establish **Rules of Engagement (ROE)** explicitly defining data scope, permitted operations, limits, and emergency stop mechanisms.
3. Design synthetic datasets, test accounts, and canaries/honeytokens to verify attack paths without exposing real assets.
4. Apply principles of least privilege, data minimization, short access duration, controlled data transfer, and evidence protection.
5. Handle situations involving accidental exposure to sensitive data or risks to integrity/availability.
6. Report, hand over, clean up, and verify post-exercise state with auditable evidence.

## 2. Six Principles That Must Always Hold True

In any exercise capable of touching production, define **data protection invariants** prior to execution.

| Invariant | Meaning | How to Verify |
|---|---|---|
| **Never copy real data without explicit approval** | Prove access via mock data, metadata, or controlled results | Query/export logs; verify collected volume and data types |
| **Never modify live business data** | Never create, alter, or delete real transactions/customers/orders to prove access | Change audit trails, databases, checksums within appropriate scope |
| **Never move real data over unapproved channels** | Use only canaries/synthetic payloads and controlled receivers to simulate exfiltration | Egress firewalls, proxy/DLP, receiver logs, test payload tags |
| **Never retain secrets longer than needed** | Restrict or avoid capturing tokens, cookies, keys, dumps, PCAPs, screenshots | Evidence inventory, access controls, and retention periods |
| **Never exceed authorized scope or timeframe** | Assets, identities, network zones, tools, windows, and load limits match ROE | Scope inventory, activity schedule, approval logs |
| **Stoppable, isolatable, and recoverable** | Every activity has an owner, stop points, emergency contacts, and rollback plan | Dry runs, comms checks, backup/restore plans, cleanup verification |

**Never infer** that "permission to conduct red teaming" authorizes arbitrary collection of customer data or database extraction. Permission to test systems and permission to handle data are **two separate decisions**, often approved by different owners.

## 3. Classifying and Inventorying Data Before Starting

### 3.1. Sensitive Data Is Not Just Customer Tables

| Data Category | Examples | Exercise Risk | Preferred Alternative |
|---|---|---|---|
| **Personally identifiable information** | Names, phone numbers, addresses, HR records | Privacy violations, exposure, reporting obligations | Fake synthetic profiles untraceable to real people |
| **Financial/transaction data** | Orders, payments, payroll | Report skew or financial data leaks | Separate tagged test records |
| **Accounts and secrets** | API keys, passwords, private keys, session cookies, JWTs | Unintended privilege gain, expanded blast radius | Low-privilege test creds, canary tokens invalid on live systems |
| **Application & product data** | Proprietary source code, configs, formulas, designs | Loss of trade secrets or aiding real attackers | Approved metadata, secret-stripped snippets |
| **Infrastructure details** | Network diagrams, hostnames, IPs, firewall rules, IAM policies | Aids segmentation bypass or management-plane access | Logical zone models, anonymized asset IDs |
| **Logs and packet captures** | HTTP headers, DNS queries, payloads, auth events, traces | May contain PII, secrets, user-linked info | Field filtering, header/flow analysis, anonymization before sharing |
| **Snapshots/backups/DB dumps** | Full disk clones, database exports | Concentrates sensitive data, magnifies leak impact | Snapshots of test environments or simulated outputs |
| **Image and video evidence** | Console screenshots, dashboards, session recordings | Captures secrets, customer data, out-of-scope info | Redacted screenshots, controlled descriptive evidence snippets |

**Encryption does not make data non-sensitive.** Ciphertext, encrypted backups, or TLS packet captures still require classification and protection; metadata alone can reveal sensitive relationships.

### 3.2. Create a Minimal Data Map

Before the exercise, align with system owners on:

- **Source systems:** databases, object storage, file shares, SIEM, APIs, network devices, logs, and endpoints that may hold real data.
- **Data types:** presence of PII, other sensitive data, credentials, logs, or internal documents.
- **Data paths:** where data is processed, copied, backed up, synced to cloud, or transmitted across networks.
- **Sensitivity and access:** who holds read rights, which info is strictly off-limits, and where only metadata may be observed.
- **Evidence limits:** are screenshots, object names, record counts, hashes, a few synthetic values, or only SOC confirmation permitted?
- **Storage location and retention:** approved evidence vault, retention period, and owner responsible for post-exercise deletion.

Example data map (hypothetical):

| Component | Role | Data Potentially Encountered | Exercise Rule |
|---|---|---|---|
| Production Web API | Receives user requests | Session tokens, PII, transactions | Use test accounts and synthetic requests only |
| Application database | Stores operational records | Customer/transaction data | Never read real rows or export; use fixture tables or witnessed checks |
| SIEM | Collects security logs | IPs, usernames, headers, payloads depending on source | Access scoped logs only; extract redacted evidence |
| Cloud object storage | Holds files and backups | Copies of real documents/data | Inspect configs and provisioned canary objects only |
| VPN/IdP | Issues sessions and identities | Tokens, identity attributes | Dedicated test accounts; never borrow employee accounts |
| DNS/Proxy | Resolves and routes egress | Queries, URLs, access metadata | Collect detection-relevant metadata only; cap log retention |

## 4. Rules of Engagement: Conditions for Touching Production Systems

**Rules of Engagement (ROE)** must answer **who** authorizes, **what** is tested, **where**, **when**, **by what techniques**, **what data types may be observed**, and **when testing must stop**.

### 4.1. Mandatory Scope Fields

- Explicit asset list: domains, IPs/CIDRs, apps, APIs, tenants/cloud accounts, network zones, accounts, and owning units.
- **Out-of-scope** addresses/zones: partner systems, customers, shared environments, sensitive OT/IoT gear, payment systems, backups, or core identity unless explicitly approved.
- Approved techniques/tasks: discovery, misconfiguration checks, segmentation tests, controlled logins, mock exfiltration with synthetic data.
- Prohibited or separately gated tasks: bulk queries on production tables, modifying real data, DoS exploitation, self-propagating payloads, using real user credentials, deleting logs, deploying persistence, reading/writing real backups.
- Schedules, query rates, connection counts, request size caps, and concurrency aligned with SLAs.
- Approvers, live observers, involved SOC/NOC teams, hotlines, and **stop signal / kill switch** mechanisms.
- Permitted artifacts to collect and approved storage/receiving targets; handling process for unexpected incidents.
- Completion criteria, reporting rules, and cleanup standards.

When discovering unlisted systems connected via production architecture, the exercise team **never expands scope unilaterally**. Escalate findings to approvers and proceed only after updating the ROE.

### 4.2. Example ROE as a Configuration Document

~~~yaml
# Illustrative principle description, NOT a directly executable config file.
exercise_id: "RT-PROD-DATA-010"
environment: "production_with_synthetic_fixtures"
approved_assets:
  - "staging-like API endpoint explicitly assigned in production"
  - "dedicated test account"
approved_data:
  - "synthetic_customer_records tagged RT-010"
  - "canary_object with non-sensitive marker"
prohibited:
  - "bulk retrieval of real customer records"
  - "modifying or deleting real business data"
  - "copying real credentials, tokens or secrets"
  - "moving production records to external destinations"
  - "running disruptive payloads"
egress_destination: "approved internal test receiver only"
evidence:
  allowed: ["metadata", "sanitized screenshot", "test marker ID", "SOC alert reference"]
  forbidden: ["raw production dumps", "plaintext secrets", "unredacted PCAP payload"]
stop_conditions:
  - "unexpected access to real sensitive data"
  - "impact on production integrity or availability"
  - "out-of-scope asset reached"
  - "unexpected data egress"
contacts:
  exercise_lead: "defined_in_runbook"
  business_owner: "defined_in_runbook"
  security_incident_lead: "defined_in_runbook"
cleanup:
  retention: "defined by approved data handling policy"
  verification_owner: "defined_in_runbook"
~~~

This template expresses boundaries. In practice, real asset names, access levels, exceptions, and owners must be recorded in the formal approval document.

### 4.3. Two-Tier Approval Mechanism

Separate:

1. **Exercise approval:** permission to execute activities on target assets within defined windows and methods.
2. **Data-handling approval:** which data classes may be accessed, redaction/logging rules, retention periods, and permitted usage.

If a test genuinely requires viewing a portion of production data, require **explicit written authorization**, minimization principles, live supervision, and policy-compliant safeguards. Default to proof methods with minimal data contact.

## 5. Using Synthetic Data and Canaries Instead of Real Data

### 5.1. Synthetic Data and Fixtures

**Synthetic data** is generated to mirror business data structure, scale, and relationships without representing real people or transactions. For example, an e-commerce app can create:

- Fake customers with emails under documentation domains or organization-controlled test domains.
- Mock orders and transaction amounts carrying IDs and statuses tagged `RT-010`.
- Mock PDFs containing test marker strings and zero real customer info.
- Test accounts authorized solely for one test dataset or bucket.
- Test tokens invalid in live production or scoped read-only to canary assets.

**Never take real data, alter a few characters, and call it synthetic.** Partially "masked" data can still be re-identified or retain sensitive content. Generating fake data from real statistics also requires risk review if datasets are small or contain rare fields.

### 5.2. Canaries / Honeytokens

A **canary** is a test object designed to leave a trace when accessed or moved: fake files, inactive mock keys, records in test systems, controlled internal URLs, or unique markers.

Example documentation object:

~~~json
{
  "record_type": "synthetic_exercise_marker",
  "exercise": "RT-010",
  "marker_id": "CANARY-RT010-42",
  "contains_real_customer_data": false,
  "purpose": "validate access-control and detection",
  "owner": "security-test-team",
  "expires_at": "defined_in_exercise_plan"
}
~~~

Each canary needs an **owner, expiry, placement, permissions, expected alert, and cleanup steps**. Place canaries where the exercise team is permitted to reach; never turn canaries into real credentials or allow access to unapproved systems.

### 5.3. Proving Access Along Graduated Evidence Tiers

| Proof Tier | Evidence Collected | Impact on Data |
|---|---|---|
| **Config/permissions** | ACL/IAM policies, access model, test principal permissions | Zero record reads required |
| **Metadata** | Permitted resource names, connection state, authz responses | Minimizes payload exposure |
| **Canary object** | Reading exact synthetic marker or fixture access notice | Zero real rows read |
| **Defender-side observation** | SOC captures request, account ID, policy decision, flow | Red team never holds real data |
| **Conditional access review** | System owner verifies privilege scope via logs or configs | Zero real data extraction required |

When a lower tier already suffices to prove "unauthorized access risk," **never escalate to real dumps, exports, or exfiltration**. A critical authorization flaw can be accurately documented even when testers deliberately avoid reading data.

## 6. Controlling Production Access During Exercises

### 6.1. Isolated, Least-Privilege Identities

Use **exercise-dedicated accounts** separated from personal/real admin accounts, protected by MFA or strong policy-compliant auth, clearly identifiable in audit logs, and configured with automatic expiry.

Principles:

- Grant access strictly to **in-scope assets** and **required fixtures**; never use global admin accounts unless the test demands it.
- Restrict real-data access at the data store itself using RBAC/ABAC, row-level security, object policies, or appropriate API policies.
- Use short-lived credentials with controlled revocation and zero post-exercise reuse.
- When testing privilege escalation paths, prefer **clones containing no real data** or metadata analysis to prove elevation potential.
- Record identity, network source, session timeframe, and assignee mapping so the SOC separates approved activity from real incidents.

**Never disable production controls just to "ease testing"**: MFA, DLP, firewalls, logging, EDR, certificate verification, and encryption-at-rest must remain active unless an explicit change is approved with a rollback plan.

### 6.2. Network Zone and Path Controls

Configure or verify relevant defensive layers:

| Layer | Exercise Requirement |
|---|---|
| **Network segmentation / firewall** | Allow test flows strictly from approved sources to in-scope assets; deny out-of-scope zones |
| **VPN / bastion** | Accounts and access sources logged; never share admin sessions; enforce time and privilege limits |
| **IDS/IPS / WAF** | Remain enforcing; standardize labels/timestamps for simulated activity for detection analysis |
| **DNS / egress proxy** | Allow only planned test queries/targets; prevent data from leaving via uncontrolled channels |
| **Wi-Fi / NAC** | Dedicated test VLAN/SSID; never move test devices onto sensitive-data VLANs |
| **Cloud / IAM / security groups** | Dedicated roles, tag-scoped resources, alerts on permission or object-storage changes |
| **Logging / SIEM** | Enable telemetry for test sessions and related changes; avoid logging sensitive payloads |

The red team may need to evaluate SOC detection capability, yet **deconfliction** never justifies bypassing data protection. Specify clearly which details may be withheld from the SOC, while keeping **emergency communication channels** live at all times.

### 6.3. Minimizing Risk of System Disruption

Although the focus is data, losing availability can also cause data loss or disrupt business workflows.

- Enforce limits on traffic rate, concurrent requests, timeouts, response sizes, and query rates.
- Run **read-only** operations only after confirming zero side effects (even an HTTP GET or SQL SELECT can trigger heavy processing or expensive queries).
- Never test data encryption, data deletion, disabling backups, disk exhaustion, destructive commands, or broad IAM edits in production.
- Ensure **system-owner-verified** backups and recovery plans exist; never create production snapshots and download them to red team laptops.
- Schedule proper test windows, monitor CPU/memory/DB connections/latency, and ensure on-call personnel hold stop authority.

## 7. Simulating Data Leaks Without Moving Real Data

An **exfiltration simulation** tests whether systems block or detect attempts to move information out, which indicators are logged, and how the SOC responds.

### 7.1. Safer Verification Methods

1. **Marker-only:** send a tiny canary string containing no real data to a receiver inside an organization-controlled network and account.
2. **Telemetry-only:** generate simulated events with unique IDs to test DLP/IDS/SIEM rules without transmitting data across production boundaries.
3. **Tabletop:** provide sample logs/flows to the SOC for triage when sending simulated traffic is disallowed.
4. **Dry-run / blocked egress:** verify policy blocks requests to a hypothetical destination and collect logs at the denial point.
5. **Lab reproduction:** replicate configs and control logic in a data-free environment to verify behavior without risky production traffic.

**Never use real customer samples, DB dumps, secrets, or real credentials as payloads.** There is no need to prove you can steal 10 GB to conclude an account holds excessive read rights; tests should seek the **smallest evidence sufficient for proof**.

### 7.2. Structure of a Simulation Check

~~~mermaid
flowchart TD
  A["Define leakage hypothesis"] --> B["Select canary or simulated log, zero real data"]
  B --> C["Approve source, receiver, protocol, & window"]
  C --> D["Verify firewall/DLP/IDS & rate limits"]
  D --> E["Execute single probe with unique ID"]
  E --> F["Correlate network, DLP, SOC, & test receiver logs"]
  F --> G{"Out-of-scope data or anomalous impact?"}
  G -->|Yes| H["Halt immediately, handle incident, preserve minimal evidence"]
  G -->|No| I["Record outcome, delete canary/session, verify cleanup"]
~~~

A check succeeds only when **the authorized test receiver receives the exact canary**, send counts/bytes match approvals, zero production documents are transmitted, and collected telemetry suffices to evaluate defenses. If DLP blocks it, that may be the **expected security outcome**, not a reason to attempt out-of-ROE bypasses.

### 7.3. Avoiding Misconceptions Around "Bytes Transferred"

Flow logs report only byte counts between two endpoints and rarely prove whether data was sensitive or what file was sent. A successful HTTP status also does not prove records were retrieved. Combine **canary IDs**, app logs, DLP/proxy verdicts, and receiver logs; never extrapolate beyond observed facts.

## 8. When Unexpected Sensitive Data Appears: Where to Stop?

Suppose while verifying an authorization flaw, a tool displays real customer records, production tokens, or out-of-scope backup file listings. Handling must prioritize **preventing additional copies and limiting spread**.

### Minimum Procedure

1. **Stop data-generating actions immediately:** do not scroll further, do not export, do not open more files, and do not query again to "confirm" without permission.
2. **Never paste contents into broad chats/tickets:** record minimal metadata—timestamp, asset, data class, account, general response—without pasting passwords, tokens, or PII.
3. **Preserve necessary evidence under strict control:** prefer request IDs, response codes, masked resource IDs, policy decisions, server logs, or data-owner confirmation. If tools auto-saved payloads, secure the files and restrict access.
4. **Notify ROE contacts:** exercise lead and data owner/security lead; if a real incident is suspected, trigger incident response rather than continuing the drill.
5. **Check secondary leak paths:** clipboard, terminal scrollback, shell history, proxy captures, screenshots, cloud sync, log aggregators, or auto-upload tools.
6. **Decide whether to continue or halt:** resume only after the owner assesses and approves a path forward; if needed, switch to canaries, lab environments, or non-data checks.

### When Authentication Secrets Are Accidentally Exposed

Real secrets (passwords, private keys, API keys, session tokens) must be treated as **highly sensitive**, even if unused. Never paste them into reports. Recommend the system owner evaluate revocation, rotation, or invalidation as appropriate, noting discovery time and where copies may have landed. If signs indicate credentials were already used by someone else, escalate to incident investigation per policy.

### When Signs Indicate Real Data Left the System

Halt testing and trigger incident triage: determine **source, destination, timestamp, volume, data class, who has access to copies**, and blast radius. Never unilaterally declare whether breach notification is required or delete traces; organizational data-governance and legal/privacy teams determine statutory obligations.

## 9. Protecting Evidence: Collect Less, Encrypt, Limit Sharing

High-quality evidence does not require raw data. To prove an overly permissive policy, you can save:

- IDs of test accounts, permission groups, and canary resources.
- Policy/rule IDs, request IDs, response statuses, and timestamps.
- IAM/firewall/SIEM logs stripped of sensitive fields.
- Access check outcomes against mock markers.
- Screenshots with sensitive values **redacted** and clear annotations.

### 9.1. Data Handling Pipeline

~~~mermaid
flowchart LR
  A["In-scope finding"] --> B["Select minimal evidence"]
  B --> C["Strip/redact tokens, PII, unneeded payloads"]
  C --> D["Encrypt at rest, assign owner & permissions"]
  D --> E["Inspect content before sharing"]
  E --> F["Report using references & redacted facts"]
  F --> G["Retention expires -> verify deletion per policy"]
~~~

Controls should fit each evidence category:

| Type | Recommended Collection | What to Avoid |
|---|---|---|
| **UI screenshots** | Relevant region only, mask PII/secrets, keep restricted originals if policy demands | Capturing full screens with customers, browser profiles, tokens, out-of-scope windows |
| **HTTP request/response** | Method, masked path, status, request ID, safe headers | `Authorization` headers, Cookies, bodies holding real data |
| **SQL/database evidence** | Approved schema/permissions, test accounts, fixture ops, approved row counts | Exporting real tables or screenshotting personal rows |
| **Cloud IAM/object storage** | Resource policies, roles, test/canary buckets, audit events | Downloading real objects, production snapshots, secret manager values |
| **PCAPs** | Flow metadata, scoped capture filters, minimal fields | Full multi-user payloads, unnecessary bulk TLS decryption |
| **Endpoint/logs** | Process/network metadata, audit event IDs, timestamps | Memory dumps or collecting entire user directories without approval |

**Pre-sharing redaction** applies to exported reports, attachments, and thumbnails. If unredacted originals exist for investigation requirements, store them in a restricted vault with an accountable owner—never duplicate freely.

### 9.2. Integrity and Chain of Custody

For each retained artifact, record:

- Collector, timestamp, purpose, asset, and related test case.
- Storage path or ID inside the approved evidence vault.
- Artifact hash if required by process, format, tool version, and redaction status.
- Every access, transfer, report export, and sharing-scope change.
- Retention period, deletion decision, and deletion verifier.

Hashes detect file tampering yet **do not prove legal collection, completeness, or absence of sensitive data**. Pair hashing with provenance, audit trails, and access control.

Example evidence manifest:

~~~yaml
exercise_id: "RT-PROD-DATA-010"
artifact_id: "EVID-010-03"
source: "application security audit event"
collected_at: "2026-11-28T14:35:00+07:00"
collector: "authorized_exercise_operator"
description: "Attempt to access synthetic record was denied"
contains_real_personal_data: false
contains_credentials: false
sanitized: true
storage_reference: "approved-evidence-vault/item-03"
classification: "internal-restricted"
access_owner: "security-assessment-lead"
retention_and_deletion: "per-approved-policy"
~~~

## 10. Minimizing Data Exposure When Handling PCAPs, Logs, and Screenshots

### 10.1. Packet Capture in Production Networks

Raw PCAPs can hold **unencrypted HTTP contents, TLS metadata, DNS, credentials, and many out-of-scope flows**. When checking IDS/IPS or segmentation efficacy during an exercise:

1. Select **capture point, time window, IP/port, and test source** per ROE; avoid capturing entire VLANs with real users unless required.
2. Prefer **NetFlow/IPFIX, firewall allow/deny logs, Zeek metadata, IDS alerts**, and app logs whenever sufficient.
3. If PCAPs are unavoidable, use strict capture filters and minimal retention; verify tools do not auto-sync to personal clouds.
4. Never decrypt TLS, extract cookies/session tokens, or capture full payloads outside approved test scopes.
5. Redact sensitive fields in reports and note visibility limits caused by encryption, sampling, or sensor placement.

An offline analysis command extracting zero payload content:

~~~bash
# Analyze an authorized, validly collected offline capture file.
# Extract minimal metadata for relevant connections only; zero payload extraction.
tshark -r approved-exercise.pcapng \
  -Y "ip.addr == 192.0.2.10 && tcp.port == 443" \
  -T fields \
  -e frame.time_utc -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.len
~~~

Address `192.0.2.10` is in the documentation range; replace with the approved fixture IP. The PCAP itself may still contain sensitive payloads, so run this command only on authorized evidence stores; exporting minimal fields **does not sanitize the original file**.

### 10.2. Logs Often Contain More Data Than Needed

Many access logs record URL query strings holding tokens, user IDs, or search terms. Debug logs may record bodies and authorization headers. Reduce real-data exposure in logs by:

- Using fixture accounts and requests instead of real users.
- Choosing appropriate log levels; avoid enabling production-wide debug payload logging.
- Configuring collector masking/redaction where supported.
- Restricting raw log access; investigate via event IDs and open raw records only with approval.
- Checking whether log receivers, alert emails, and dashboards forward sensitive fields into chat/email.

**A redacted record can still be sensitive** if retained IPs, usernames, and timestamps combine to identify individuals. Apply appropriate protection policies.

## 11. Preventing Data Leaks Through Tools and Work Channels

Exercise teams use laptops, terminals, intercepting proxies, SIEMs, reporting tools, code repos, tickets, clipboards, and collaboration apps—all potential paths for accidental leaks.

### 11.1. Workstation and Receiver Controls

- Use organization-managed test devices with full-disk encryption, security patches, and policy-compliant EDR.
- Restrict storage mounts, USB, clipboard sync, and tools that auto-upload data to personal storage.
- Deploy test receivers in organization-controlled zones with access logging, accepting **synthetic markers only**.
- Enforce quotas on artifact counts, file sizes, and retention; restrict outbound access via firewalls/proxies.
- Never place secrets/PII in command lines, shell histories, log-exposed environment variables, or issue trackers.

### 11.2. CI/CD and External Services

Never send production logs, PCAPs, memory dumps, screenshots, or data samples to SaaS tools, Git repos, online analyzers, third-party ticket systems, or external AI models without matching data-processing approval. Use anonymized or simulated versions when preparing documentation, demos, and training.

**Best practice:** reports contain **references** to evidence stored in an access-controlled vault; viewers access underlying contents only when authorized by the data owner.

## 12. Blue Team Coordination Channels and Emergency Stop Mechanisms

Red teams often evaluate SOC detection and response. Some engagements are **blind exercises** known to only a few people. Yet data protection requires safety mechanisms capable of **overriding exercise secrecy during emergencies**.

### 12.1. Required Roles

| Role | Responsibilities |
|---|---|
| **Exercise sponsor / scope owner** | Approves objectives, risk levels, and operational boundaries |
| **System/data owner** | Defines assets/data permitted for contact and approves exceptions |
| **Red team lead** | Executes strictly within ROE, maintains activity inventory, halts on threshold breach |
| **Safety controller / white cell** | Maintains independent comms, resolves conflicts between exercise secrecy and production safety |
| **SOC/blue team** | Monitors, detects, and handles per scenario; receives safety stop signals |
| **NOC/SRE / IT operations** | Tracks performance, availability, dependencies, and coordinates rollbacks |
| **Incident response / privacy/legal** | Assesses real incidents, data exposure, and regulatory obligations |

### 12.2. Stop Conditions

Immediately halt the corresponding activity if any of the following arise:

- Sensitive production data is viewed, captured, or exfiltrated outside approved scope.
- Capability to write/delete/modify real data outside ROE appears, or business-logic corruption occurs.
- Availability degradation (latency, errors, queue backlogs, DB saturation) exceeds approved thresholds.
- Discovery that out-of-scope assets or shared partner environments were touched.
- Loss of monitoring visibility, loss of safe communication channels, or inability to verify test traffic.
- Alerts that may indicate a real attack coinciding with the exercise and cannot be safely distinguished.
- Real credential exposure, unplanned outbound flows, or tools accidentally saving sensitive raw dumps/PCAPs.

Whenever uncertain whether a threshold was crossed, **err on the side of pausing the relevant work** and escalating to the safety controller. Halting a test does not mean shutting down production services; mitigation follows proper authority and runbooks.

### 12.3. Response Workflow

~~~mermaid
flowchart TD
  A["Execute tests within ROE"] --> B{"Real data, impact, or scope breach detected?"}
  B -->|No| C["Continue verification with synthetic evidence"]
  C --> A
  B -->|Yes or unclear| D["Halt relevant action, create no new copies"]
  D --> E["Notify white cell / lead / data owner"]
  E --> F["Preserve minimal evidence & assess impact"]
  F --> G{"Signs of real security incident?"}
  G -->|Yes| H["Trigger incident response per procedure"]
  G -->|No or undetermined| I["Review scope & remediation measures"]
  H --> J["Decide to continue, move to lab, or cancel test"]
  I --> J
  J --> K["Log decision, owner, timestamp, cleanup & verification"]
~~~

## 13. Post-Exercise Cleanup and Verification

**Cleanup is a mandatory phase of security assessments**, not merely deleting a few files from red team laptops.

### Items to Inventory

- Test accounts, IAM roles, keys/API tokens, VPN sessions, temporary rules, and ROE-granted permissions.
- Canaries/honeytokens, synthetic records, bucket objects, fixture files, test inboxes.
- VMs/containers/tooling agents, reverse proxies/test receivers, debug services, port forwards, DNS records, and cloud resources built for the drill.
- Capture files, screenshots, terminal outputs, log exports, draft reports, local caches, and clipboard histories under control.
- Snapshots/test backups created specifically for the exercise; verify routine production backups were not altered without approval.
- Alert suppression/tuning exceptions, temporary firewall rules, or authorized bypasses.

### Completing Cleanup with Evidence

1. **Terminate all test sessions and jobs.** Confirm zero lingering processes, schedulers, or autonomous agents.
2. **Revoke temporary privileges:** revoke tokens/sessions, disable accounts, and restore policy configs to approved state.
3. **Remove fixtures/canaries:** reconcile against creation lists, delete within authorized environments per policy; avoid wildcard delete commands that could hit real data.
4. **Purge evidence from unauthorized locations:** remove unneeded copies and confirm remaining data sits solely in the approved vault with retention rules.
5. **Verify integrity and availability:** system owners confirm business data, backups, services, and logging operate normally; investigate any discrepancy.
6. **Close access paths:** confirm firewalls/ACLs/IAM, temporary rules, DNS, object permissions, and monitoring exceptions returned to target state.
7. **Issue cleanup record:** audited assets, evidence, verifiers, open exceptions, target closure dates, and artifact retention deadlines.

### Distinguishing Artifact Cleanup from Destroying Incident Evidence

If a **real security incident** occurred during the exercise, do not delete related evidence under routine cleanup schedules. Responders and data owners govern preservation, access rights, retention, and destruction conditions. "Cleanup" to restore environments **must never destroy necessary incident evidence**.

## 14. Practical Examples

### Scenario A — Discovering a Database User with Overly Broad Read Rights

**Context:** a service account can query multiple production tables beyond necessity. The red team is permitted to evaluate privileges but forbidden from reading customer details.

**Safe verification:**

1. Cross-check roles, object privileges, and account rights from metadata/audit logs.
2. Use a fixture table containing mock markers if prepared by the system owner.
3. Once metadata suffices to prove the risk, log the finding **without querying real rows**.
4. Deliver recommendations to narrow privileges, apply row-level access, and enable logging to the data owner.

**Evidence:** test account, redacted permission table, request ID, fixture result. **Not needed:** `SELECT` across full customer tables or DB exports.

### Scenario B — Cloud Bucket Exposes Object Listing Rights

**Context:** a cloud bucket policy may let the test principal list unexpected object names. The bucket also stores real business documents.

**Verification:** validate policy via control-plane audits or permission analyzers, using controlled canary prefixes/buckets. If real object-listing rights are clearly proven via policy, do not download object contents.

**Outcome:** report the privilege risk of information disclosure and recommend restricting principals/resources. Download only approved synthetic objects.

### Scenario C — Simulating Exfiltration over HTTPS

**Context:** the SOC wants to verify whether proxy/DLP detects large outbound transfers from an app server. The ROE forbids transferring customer data.

**Solution:** generate a synthetic payload with a unique marker, sending strictly to an internal endpoint or approved test channel with byte and rate caps. Correlate firewall, proxy, DLP, SIEM, and receiver logs. If policy dictates blocking, a block result is a **defensive PASS**.

**Do not do:** upload backups, logs containing PII, tokens, or connect to unapproved external receivers.

### Scenario D — Proxy Auto-Saves Authorization Headers

**Context:** a testing tool logs full requests/responses and accidentally captures a production token in history.

**Response:** stop capturing, restrict access to the storage file, notify the safety controller, recommend the account owner evaluate revocation/rotation, and identify all copies and linked telemetry. Configure filters/masking and switch to a new fixture account before continuing.

**Lesson:** data protection applies to **testing tools**, not just target systems.

### Scenario E — Unexpected Database Impact from a Test

**Context:** an ostensibly read-only operation slows DB queries, exhausts connection pools, and increases app errors.

**Response:** halt testing per availability thresholds, notify NOC/SRE and system owners, monitor recovery, and preserve query IDs/timestamps/metrics without copying data. Shift remaining checks to a lab or metadata/permission reviews.

**Lesson:** read-only does not guarantee harmlessness; resource caps and availability monitoring protect production data.

### Scenario F — Screenshots Containing Real Employee Data

**Context:** a dashboard screenshot proves an access control flaw yet shows employee names and contact info.

**Response:** never share the raw image in project channels; redact shared versions, lock down originals if needed for investigation, document what was used, and purge unnecessary copies per retention rules. Prefer reproducing screenshots from a fixture environment instead of production.

**Lesson:** "evidence" is still data requiring role-based access and clear purpose.

## 15. Measuring and Reporting Data Protection Outcomes

Alongside detected techniques, reports should demonstrate how the exercise **controlled production impact**.

| Metric | How to Measure | Illustrative Target |
|---|---|---|
| Unauthorized real data captured | Reconcile inventories, logs, and incident reports | 0 events |
| Real data sent to out-of-scope targets | Egress/receiver audits, DLP, network flows | 0 events |
| Out-of-scope writes/deletes | DB audits, API audits, cloud trails | 0 events |
| Out-of-scope assets touched | Inventories, network flows, and alerts | 0 events |
| Canaries recognized | Share of markers appearing properly in telemetry | Per exercise detection goals |
| SOC alerts delivered | Alert latency, tickets/timelines | Per internal SLO |
| Availability impact | Transaction errors, CPU/DB saturation, latency | Below approved thresholds |
| Artifacts outside approved vaults | Closing inventory and copy reconciliation | 0 unapproved copies |
| Lingering temporary privileges | Post-cleanup IAM/network config diffs | 0 unneeded privileges |
| Traceability | Share of test cases with owner, timestamp, scope, evidence ref | Per approved audit standards |

Never declare "zero data leaked" simply because no DLP alert fired. Cross-check observation scope, receiver checks, workstation copies, and channels lacking telemetry. Reports must explicitly state **coverage, blind spots, and unverified items**.

### Sample Finding Report

~~~yaml
finding_id: "RT-010-F01"
title: "Test principal has overly broad read permission"
environment: "production"
affected_asset: "business-api-role-example"
classification: "access-control-risk"
proof_method: "IAM metadata review and approved synthetic record"
real_data_accessed: false
real_data_exported: false
production_data_modified: false
evidence_refs:
  - "approved-vault/evidence-010-f01"
assumptions:
  - "Policy grants a broader resource scope than business requirement"
confidence: "high"
observed_limitations:
  - "No attempt to retrieve real customer records"
business_risk: "Potential unauthorized access to sensitive records"
recommendations:
  - "Reduce IAM resource scope"
  - "Add regression test for principal/resource mapping"
  - "Monitor denied and unusual access to sensitive resources"
cleanup_state: "test fixture and temporary role removed, owner verified"
~~~

The `confidence` level ties strictly to **what was observed**, never inflated into claiming data was stolen.

## 16. Pre-, During-, and Post-Exercise Checklists

### Before Starting

- [ ] ROE and separate approvals exist for assets, data classes, operations, and transfer channels.
- [ ] Owners, white cell, SOC/NOC, emergency contacts, and stop conditions defined.
- [ ] Data map completed: PII, secrets, backups, logs/PCAPs, object storage, and partner systems.
- [ ] Synthetic fixtures, canaries, test accounts, and organization-controlled test receivers ready.
- [ ] IAM/RBAC, network segmentation, egress, rates, volumes, and session lifetimes bounded.
- [ ] Encrypted, access-controlled evidence vault, artifact inventory, and retention policies ready.
- [ ] Availability thresholds and rollback/recovery plans verified by system owners.

### During Execution

- [ ] Every action carries test case ID, asset, operator, and timestamp.
- [ ] Collect minimum evidence needed for conclusion; never extract real data by default.
- [ ] Never disable logging/DLP/MFA/firewalls or alter business data outside ROE.
- [ ] Use synthetic payloads and approved test channels only for leakage simulations.
- [ ] Monitor performance/availability and loss-of-control alerts; halt if thresholds breached.
- [ ] Immediate escalation workflow ready if PII, secrets, out-of-scope objects, or real incidents appear.

### After Completion

- [ ] All tools/jobs halted and zero test traffic confirmed.
- [ ] Temporary tokens, sessions, accounts, privileges, rules, or configs revoked.
- [ ] Necessary evidence inventoried, redacted, and stored in the proper vault.
- [ ] Canaries, fixtures, test receivers, test snapshots, and data copies handled per policy.
- [ ] System owners confirm integrity, backups, availability, and logging work normally.
- [ ] Cleanup record documents open exceptions, deadlines, and verifiers.
- [ ] Report states evidence, findings, test limits, and avoids extrapolating beyond scope.

## 17. Self-Check Questions

1. Why does having permission to pentest an app not automatically allow exporting customer records from the production database?
2. Compare three ways to prove an authorization flaw: checking IAM metadata, reading a canary record, and downloading real records. When are the first two sufficient?
3. What sensitive data can a production-VLAN PCAP contain, even when most traffic uses TLS?
4. How would you design an "HTTPS exfiltration" test so the SOC gets telemetry without a single byte of real data leaving the system?
5. If a very slow `SELECT` fills the connection pool, why must even a read-only check stop?
6. When an intercepting proxy accidentally captures an `Authorization` header with a production token, what handling and reporting steps are required before resuming?
7. What details belong in the chain of custody of a screenshot redacted for sensitive information?
8. What properties should a canary placed in a cloud bucket have so it is easy to detect, easy to clean up, and causes zero business impact?
9. Why is deleting artifacts on red team laptops insufficient to confirm cleanup?
10. Draft an ROE for simulating unauthorized access between two VLANs where reading or modifying real data is forbidden. Specify positive evidence, negative evidence, stop conditions, and the person accountable for verification.

**Remember:** Protecting production data in red teaming is a **design boundary established upfront**, enforced in every operation, and verified upon closure. The best evidence proves both the vulnerability and defensive detection capability without creating a new security incident from the test itself.
