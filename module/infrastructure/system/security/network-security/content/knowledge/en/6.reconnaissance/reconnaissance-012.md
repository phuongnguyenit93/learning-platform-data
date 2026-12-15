# Distinguishing authorized testing from malicious activity

During the **reconnaissance** phase, security testers and malicious actors may use similar observation techniques: looking up public information, identifying Internet-facing assets, analyzing service responses, or spotting signs of misconfiguration. Inspecting a single packet or tool name is usually **insufficient** to conclude whether activity is legitimate testing or an attack.

The deciding factors are **authorization, scope, agreed purpose, impact controls, and actual behavior**. An authorized test can still exceed its mandate by targeting unlisted assets, exceeding time windows, or using prohibited techniques. Conversely, an IDS/IPS port-scan alert may reflect an approved assessment. Defensive teams must verify evidence rather than guessing intent from isolated traffic.

In the **SECURITY_NETWORK_SECURITY** module, the ability to make this distinction supports planning network security assessments, enforcing segmentation/firewalls/VPNs, interpreting IDS/IPS alerts, protecting DNS and wireless networks, governing cloud permissions, and designing sound monitoring and incident response workflows.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what constitutes authorized security testing versus out-of-scope or unauthorized activity.
- Identify essential elements of authorization records, **scope**, and **Rules of Engagement**.
- Distinguish passive from active behavior, and understand why low technical impact does not determine authorization.
- Analyze scenarios involving service scanning, authentication testing, DNS, VPNs, web apps, wireless networks, and cloud environments.
- Evaluate signals from firewalls, IDS/IPS, VPNs, application logs, and monitoring systems to verify testing activity.
- Describe how to halt testing, preserve evidence, report, and handle out-of-scope discoveries.

## 2. Two concepts to distinguish

### 2.1. Authorized security testing

**Authorized security testing** is an information security assessment or validation activity approved by an **authority empowered over the assets**, within a defined scope and set of conditions. Depending on context, this may be attack surface inventorying, a vulnerability assessment, penetration testing, configuration validation, network segmentation testing, or a coordinated purple/adversary-simulation exercise.

An activity is considered **within authorization** only when all necessary conditions hold simultaneously:

1. **Competent authorizing party:** the person or entity genuinely empowered to authorize testing of the relevant resources.
2. **In-scope assets:** domains, IPs, subnets, applications, devices, cloud accounts, or physical locations defined clearly enough.
3. **In-scope methods:** active steps like port scanning, auth testing, config checks, or controlled exploitation explicitly approved.
4. **Appropriate timing and conditions:** respecting test windows, load limits, allowed data, stop conditions, and communication channels.
5. **Consistent intent and behavior:** validating risk and producing recommendations within agreed bounds, without expanding unilaterally to other systems or data.

For example, a security team is authorized to test segmentation between the **DMZ** and the **application zone** using defined connection flows. That approval does not automatically include logging into network device admin accounts, accessing customer data, or extending into partner services.

### 2.2. Malicious activity or exceeding authorization

**Attack / malicious behavior** in security refers to actions intended to intrude, disrupt, hijack, tamper with, or extract systems and data without authorization. When evaluating real incidents, distinguish **technical signals**, **granted authority**, and **intent**; an isolated connection log cannot prove all three.

Even hired testers can cross into **out-of-scope** behavior if they:

- Pivot to scanning unapproved IPs or domains.
- Test authentication mechanisms against real user accounts when Rules of Engagement prohibit it.
- Continue generating impact after reaching an operations-mandated stop threshold.
- Collect or copy sensitive data beyond the minimum agreed evidence level.
- Probe third-party provider or customer infrastructure lacking authorization from those parties.

Exceeding scope must be **halted and handled per procedure**. Assessing specific legal liability rests on contracts, ownership, applicable laws, and complete evidence; never automatically accuse an individual of a crime merely because a technical alert fired.

### 2.3. Comparing practical criteria

| Dimension | Testing within authorized scope | Suspicious or out-of-scope activity |
|---|---|---|
| Authorization | Valid approval from an empowered authority | Missing approval proof or revoked authorization |
| Assets | Matches assigned IP/domain/account list | Expands to unapproved systems |
| Techniques | Within approved list with stated limits | Uses excluded or unapproved methods |
| Timeframe | Inside approved test window | Outside schedule or after stop order |
| Impact control | Load limits, contacts, and rollback plan exist | Disregards impact on services and data |
| Data | Accesses and stores only permitted evidence | Accesses, copies, or discloses data beyond rights |
| Traceability | Task logs, reporting, and accountable contacts | Missing reconciliation trail or deliberate evasion |

**No single indicator replaces thorough reconciliation.** An approved activity causing disruption past agreed thresholds must stop, while scan-like packets from an unknown address still require investigation before attributing motive.

## 3. Passive and active reconnaissance: two axes independent of authorization

Reconnaissance can be divided into:

- **Passive reconnaissance:** leveraging pre-existing third-party or published data without probing target infrastructure directly. Examples: reading Certificate Transparency data, domain registrations, passive DNS, or public indexes.
- **Active reconnaissance:** directly interacting with target systems or connectivity paths to discover or verify. Examples: sending server requests, testing service reachability, or running approved network surveys.

This distinction is based on **technical method**, not a verdict on authorization. An active test can be wholly legitimate within scope; passive collection can still breach data policies, source terms of service, or engagement limits.

| Scenario | Interaction level | Authorization question |
|---|---|---|
| Reading existing CT logs from a data provider | Passive toward target | Are the source and data used within approved work scope? |
| Checking a TCP service on a designated test server | Active | Are the IP, port, time, and test type approved? |
| Visiting a public website to view content | Active toward web server | Is access normal browsing or part of a bounded test plan? |
| Reading public docs then testing discovered credentials | Reading may be passive; credential testing is active | Is using those credentials explicitly authorized? |
| Capturing Wi-Fi signals at another entity's facility | May be receive-only observation | Do you have permission to be present, collect, and process radio data? |

An action can have **minimal technical impact** yet remain unauthorized. Conversely, an authorized high-load test must still obey impact caps; "having permission to test" is not permission to use every method.

## 4. Who can grant authorization and for what?

### 4.1. Identify the proper authority

Test requesters must distinguish **consuming unit**, **operating unit**, **data owner**, and **infrastructure owner**. For example:

- An enterprise manages its own app, yet infrastructure runs on a cloud provider's platform.
- A company website may rely on a third-party CDN, payment gateway, or identity provider.
- Office networking may be operated by a managed service provider.
- A dev team may manage a repository yet lacks authority to approve penetration tests across all production systems.

One administrator's account permissions **do not automatically cover** all partners, users, data, and underlying platforms. Read contracts, responsibility matrices, and provider testing policies. When uncertain, place the asset in **pending clarification** and pause active operations.

### 4.2. Bug bounty and vulnerability disclosure programs

Bug bounty or Vulnerability Disclosure Programs (VDPs) may permit participants to test certain assets under published terms. However, a public program page is **conditional authorization**, not consent for every system bearing the brand.

Verify the current policy version, **in-scope** assets, **out-of-scope** targets, banned techniques, data limits, reporting rules, and stop conditions. A subdomain appearing in Certificate Transparency does not automatically enter program scope.

### 4.3. Boundaries between contracts, technical reachability, and testing authority

**Having credentials** proves only ability to authenticate; it does not grant testing permission. **Being able to route to an address** does not mean permission to scan it. **Having a tool installed** does not mean it may be used against any target.

Treat an activity as approved only when scope, methods, and authority are documented clearly enough that both testers and operators agree.

## 5. Rules of Engagement (ROE): turning permission into enforceable rules

**ROE** (*Rules of Engagement*) specify how testing is conducted to protect targets and let both sides verify whether activity stays in scope. ROE must be more concrete than "permission to test the system."

| Required field | Details to clarify |
|---|---|
| Authorizing entity | Organization, approver, role, and verification method |
| Objective | E.g., verify firewall configuration, segmentation, or service exposure |
| Asset list | Domains, IPs/CIDRs, subnets, apps, cloud accounts/projects, allowed environments |
| Exclusions | Excluded IPs/hosts, third-party tenants, sensitive data, or fragile services |
| Permitted techniques | Config review, passive assessment, reachability checks, bounded vuln scans if approved |
| Prohibited techniques | E.g., DoS, data destruction, malware deployment, exploitation beyond verification need |
| Timing | Timezone, test windows, maintenance schedules, and expiration date |
| Impact limits | Rate/concurrency caps, test data, system metrics to monitor |
| Contacts | Testers, asset owners, SOC/NOC, emergency contacts, notification channels |
| Stop conditions | Service degradation, hitting out-of-scope data, discovering third-party paths, owner stop order |
| Data handling | Evidence storage, redaction of sensitive info, location, retention, and deletion |
| Closure | Reporting, completion sign-off, handling exceptions, and re-test approvals |

### 5.1. Illustrative ROE template

The example below uses **example.org** and **192.0.2.0/24**, both reserved for documentation. Role names and schedules are hypothetical. This is an educational template for declaring limits, **not authorization to test** any system.

~~~yaml
engagement:
  id: TRAINING-ROE-012
  purpose: "Verify network segmentation and published services"
  approval:
    authorizedByRole: "Test system owner"
    approvalRecord: "Signed internal approval record"
  scope:
    included:
      - "app-test.example.org"
      - "192.0.2.10/32"
    excluded:
      - "Production systems and all unlisted assets"
      - "Third-party services, accounts, and data"
  window:
    start: "2026-12-02T09:00:00+07:00"
    end: "2026-12-02T12:00:00+07:00"
  permitted:
    - "Configuration review with asset owner"
    - "Verify approved connections at low load"
    - "Verify denied flows using test accounts"
  prohibited:
    - "Service-disrupting attacks"
    - "Accessing or exporting out-of-scope real data"
    - "Testing unlisted assets and accounts"
  stopConditions:
    - "Responsible owner requests halt"
    - "System shows abnormal degradation"
    - "Discovery of resources outside approved list"
  communication:
    primaryRole: "Assessment team lead"
    incidentRole: "On-duty SOC/NOC"
  evidenceHandling:
    classification: "Internal - restricted audience"
    useSyntheticData: true
    retention: "Per agreed retention policy"
~~~

The **included** section can list specific IPs or explicitly identified resources. If testing includes all subdomains, specify how subdomains are determined and how third-party-hosted domains are excluded; listing a root domain **does not automatically** authorize every associated asset. For cloud, accounts/projects, regions, resources, and provider policies must be evaluated together.

### 5.2. Authorization is always bound by time and context

An approval letter for a completed assessment does not carry over automatically to the next cycle. Whenever scope, target lists, or methods change, update and re-approve per workflow before executing added items.

## 6. Decision diagram before any test action

~~~mermaid
flowchart TD
    A["Proposed reconnaissance / test action"] --> B{"Valid approval exists?"}
    B -->|No or unclear| X["Do not execute; clarify authority"]
    B -->|Yes| C{"Asset, identity, and technique in scope?"}
    C -->|No| Y["Halt action; request scope update"]
    C -->|Yes| D{"Within window and safe conditions?"}
    D -->|No| Z["Defer or request change approval"]
    D -->|Yes| E["Execute within limits, log activity"]
    E --> F{"Stop condition / abnormal impact triggered?"}
    F -->|Yes| G["Stop; notify contact; preserve evidence"]
    F -->|No| H["Reconcile results; report; close"]
~~~

Two key lessons emerge from this diagram. First, **initial approval does not remove pre-step verification**. Second, once a stop condition triggers, prioritize halting impactful actions and notifying accountable contacts—never push through merely to finish technical checks.

## 7. Common boundary scenarios

### 7.1. Port scanning and service discovery

**Permitted:** an assessment team is assigned to check specific test hosts during a maintenance window using approved methods. They log source, target, time, and results, then report whether firewall rules match policy.

**Out of scope:** the team also scans partner IP ranges reachable across the same VPN despite the contract omitting them. The technique may be identical, yet authorization differs.

**Defensive perspective:** sequential scan flows can trigger IDS. The SOC must verify tickets, source IP lists, targets, methods, and schedules—never classifying purely by scanner tool presence.

### 7.2. Login and authentication testing

**Permitted:** testing MFA or account lockout rules using **test accounts** and agreed attempt counts under owner supervision.

**Out of scope:** harvesting staff names publicly and testing logins against real accounts when the plan permits only MFA checks on synthetic accounts. Reconnaissance findings do not turn into permission to test live auth.

**Risk:** real accounts may lock out, disrupting business or generating false security incidents. Scenarios require explicit limits, targets, notice channels, and stop rules.

### 7.3. Business websites and APIs

**Permitted:** validating authorization on a staging API endpoint using synthetic data and assigned test accounts.

**Out of scope:** switching to the production API or reading real customer data simply because it shares a hostname, reverse proxy, or tech stack.

**Principle:** HTTPS reachability is not content access authorization; holding a standard account does not authorize privileged test actions.

### 7.4. VPN and management zones

**Permitted:** measuring isolation between the employee VPN and management zone across approved connection flows without accessing unlisted admin devices.

**Out of scope:** using a valid VPN connection to sweep every internal subnet without owner approval. **A successful VPN connection does not create network-wide testing authority.**

### 7.5. DNS and public records

**Permitted:** analyzing organization-managed DNS records or reading third-party historical data to build inventories within scope and source terms.

**Needs review:** sending high-volume queries directly to authoritative DNS, attempting zone transfers, generating abnormal load, or impacting third-party domains may cross into active steps exceeding a passive assignment.

**Principle:** public data informs asset hypotheses; it does not grant permission to test services named in that data.

### 7.6. Wireless networks

**Permitted:** responsible teams testing Wi-Fi at a specified site, within an approved window, and strictly targeting listed SSIDs/devices.

**Out of scope:** probing neighboring tenants' networks simply because radio signals fall within adapter range. A visible SSID is not an authorized test target.

### 7.7. Cloud, SaaS, and third-party providers

**Permitted:** reviewing IAM permissions, security groups, and service configs inside owner-approved cloud accounts/projects using assigned assessment accounts.

**Out of scope:** touching other accounts, shared provider infrastructure, or other customers' tenants without matching approval.

Many platforms maintain **dedicated testing policies**. Check provider terms and contract boundaries; owning a workload does not automatically grant permission to test every underlying platform layer.

## 8. SOC perspective: distinguishing operational evidence from guesswork

In intrusion monitoring, firewalls, IDS/IPS, and detectors commonly spot **behavioral patterns**: bursts of denied connections, many targets/ports in a short span, repeated auth failures, or unusual traffic shifts. These signals appear in both authorized tests and suspicious activity.

An effective SOC **reconciles context and approval records**, neither muting alerts just because traffic looks like a test tool nor asserting compromise solely from a matching IDS signature.

### 8.1. Data fields to correlate

| Source | Useful info | Limitations |
|---|---|---|
| Firewall / flow logs | Source/dest IPs, ports, protocols, timestamps, allow/deny, byte volume | Does not always reveal operator identity or app commands |
| IDS/IPS | Signatures, anomaly types, affected assets, severity | Can false-positive or miss; signatures do not prove authority or intent |
| VPN / ZTNA | User, device, session, access policy | Internal IPs may be NATted and shift across sessions |
| IAM / cloud audit | Principal, API/action, resource, execution time | Legitimate permissions can still be abused; verify approval |
| DNS logs | Queries, timestamps, resolver, resolved names | Does not prove connections were made to resolved hosts |
| WAF / API logs | Endpoint, method, auth outcome, status code | May lack backend details or be masked by proxies |
| Tickets / ROE | Assets, test sources, timing, purpose, contacts | Records may be stale or omit ad-hoc changes |

### 8.2. Simulated monitoring event example

~~~json
{
  "event_time": "2026-12-02T09:42:00+07:00",
  "event_type": "connection_pattern_alert",
  "source_ip": "198.51.100.20",
  "destination_ip": "192.0.2.10",
  "destination_zone": "test-dmz",
  "observed_behavior": "several service connection attempts",
  "sensor": "network-ids",
  "ticket_candidate": "TRAINING-ROE-012",
  "authorization_verified": false,
  "triage_state": "pending-correlation"
}
~~~

Addresses **198.51.100.0/24** and **192.0.2.0/24** are reserved for examples. This illustrative event remains **authorization unverified**. Only after reconciling the ticket, assigned source IP, target asset, time window, and method can the SOC confirm alignment with ROE.

Note: a single source IP may be shared by many users behind NAT, proxies, VPNs, or test infrastructure. Correlate session identity, host, timestamps, and corresponding logs; **an IP allowlist is not absolute proof** of identity.

### 8.3. Triage workflow for a reconnaissance alert

1. **Intake and preserve initial facts:** timestamp, source/target, ports, rule, anomaly signals, impact.
2. **Cross-check test records:** is there a valid ticket and owner? Do assets, schedule, and tools/methods match?
3. **Verify via registered channels:** check with the assessment contact or asset owner; never accept an unverified claim of "just testing" as sufficient.
4. **Assess impact:** are there outages, account lockouts, unusual data access, config changes, or lateral spread?
5. **Classify and act:** matches ROE → log as authorized test and retain metrics; unclear or out-of-scope → clarify and pause affected tests; signs of intrusion → invoke incident response.
6. **Update detections and lessons learned:** refine notification plans, drift detection, stop conditions, and defenses.

Even an activity with a valid ticket may require **immediate intervention** if it breaches limits or impacts production. Conversely, labeling logs "pentest" without verification weakens real detection.

## 9. Detecting out-of-scope activity and handling incidents

### 9.1. Signals requiring review

- Connections targeting assets **outside the scope list**, especially management and data zones.
- Activity occurring outside the test window or from undeclared sources.
- Request volumes or auth failures exceeding agreed caps.
- Signs of config changes, data deletion, or pivoting to unapproved accounts/systems.
- Data transfers, outbound connections, or service degradation inconsistent with objectives.
- Assessment team unreachable via on-duty contacts while stop conditions occur.

These are **investigative indicators**, not complete proof of an actor's intent.

### 9.2. When testers encounter out-of-scope assets or data

Proper sequence: **stop the triggering step**, avoid expanding impact, record minimal facts to identify the situation, safeguard inadvertently observed data, notify designated contacts, and wait for scope decisions. Do not use accounts, copy data, or continue probing to "confirm further" beyond authority.

If an exposed secret is found, record only location and info type sufficient for the owner to act; never test that secret to prove access without authorization.

### 9.3. When systems show signs of degradation

Halt potentially impactful activities, notify NOC/SOC and system owners, record timestamps and recent actions, and coordinate service health checks. Depending on ROE, recovery or full-session termination rests with system owners. Do not continue actions to gather extra evidence once stop conditions are reached.

## 10. Controls in network security systems

Distinguishing authorized testing from suspicious activity is not solely an HR/process matter; it ties directly to network defensive layers.

### 10.1. Segmentation and firewalls

Firewalls protect **connectivity boundaries**. A pentest team authorized for the DMZ should not automatically have routes to the data zone. Rule matrices must follow business needs, and approved test exceptions require owners, expiration times, and strict source–destination scopes.

**Never open entire networks** or disable controls during tests merely to cut alert noise. If temporary adjustments are needed for a specific scenario, get approval and restore configurations immediately after completion.

### 10.2. VPN, ZTNA, and connection authentication

VPNs provide protected tunnels; ZTNA or access controls can enforce identity- and context-aware decisions. However, **being connected** does not mean **permission to test every host**. Govern both network reachability and task authorization.

### 10.3. IDS/IPS and SIEM

IDS/IPS provide technical telemetry, while SIEM correlates it with tickets and auth logs. For legitimate testing, use event tagging or correlation to distinguish activity during analysis. However, avoid permanent allowlists that suppress all alerts from a source, especially shared sources.

### 10.4. DNS and wireless networks

Public DNS records or visible SSIDs only identify **asset candidates**. Direct behavioral testing against authoritative DNS, Wi-Fi access points, or controllers requires explicit permission. Controls typically include DNS admin RBAC, zone change monitoring, guest/management Wi-Fi separation, and authorized device management.

### 10.5. Cloud and management APIs

In the cloud, boundaries extend beyond subnets: IAM, accounts/projects, org policies, API permissions, and audit logs all matter. A **read-only** assessment account has no right to edit security groups or spin up resources merely to prove a hypothesis; write actions require separate approval.

## 11. Distinguishing testing, exercises, and incident response

| Activity | Purpose | Authorization details to clarify |
|---|---|---|
| Attack surface inventory | Know assets and public traces | Data sources, org scope, asset verification methods |
| Vulnerability assessment | Identify potential weaknesses | Targets, methods, and scanner impact limits |
| Penetration test | Evaluate exploitability within scope | Permitted verification depth, test accounts, data limits |
| Red team / adversary emulation | Simulate adversary behavior to test defense | Objectives, techniques, monitoring, stop rules, trusted insiders |
| Purple team | Collaborative testing to improve detection/response | Scenario execution rights, data sharing between teams |
| Incident response | Contain, scope, and remediate a security event | Investigation authority, evidence access, data handling |

Never lump all these activities into "authorized to attack anything." Each has **distinct action and data boundaries**, even inside the same organization. A team authorized to read logs during incident response does not automatically hold permission to exploit applications.

## 12. Integrated scenario: scan alert during a maintenance window

Suppose the SOC receives an IDS alert at **09:42 (UTC+7)**: a source is making multiple connections to test host **192.0.2.10**. An assessment team holds an active ticket for **09:00–12:00**, yet the SOC has not verified the actual origin.

### 12.1. Information to gather and reconcile

- Is the ticket still valid and approved by the system owner?
- Does the active traffic source match the declared test source list or session identity?
- Is target **192.0.2.10** in scope and approved for testing the reported services?
- Do connection patterns fit permitted tests, stay within rate limits, and fall inside the window?
- Are there accompanying events like account lockouts, app errors, latency spikes, or sensitive data access?

### 12.2. Three possible conclusions

**Case A – Full match:** verified contact, identity, target, technique, time window, and limits align. The SOC logs this as authorized testing and preserves data to evaluate detection visibility.

**Case B – Ticket exists, yet out of scope:** e.g., the source pivoted to an unapproved subnet. The SOC notifies the contact, halts out-of-scope activity, preserves evidence, and updates the system owner.

**Case C – No authorization evidence:** cannot label as pentest. The SOC handles it as a suspicious event per risk level, verifies affected assets, and applies response measures per procedure. Never infer personal identity or legal guilt from a single IP.

**Key lesson:** technical telemetry tells "what is happening"; authorization records and operational evidence tell "whether that activity fits approved scope."

## 13. Self-check questions and exercises

### Question 1: Analyzing authority

An employee holds internal firewall admin rights and wants to scan an entire partner network connected via VPN. Is this already authorized?

**Hint:** No. Administering one system does not grant testing rights over partner assets; identify competent authorities and obtain approved scope.

### Question 2: Analyzing technique

An Internet indexing provider scanned services previously. Today, the security team only reads the pre-indexed results. Is reading those results active reconnaissance toward the target server?

**Hint:** Reading existing data does not probe the target system directly, though the indexing platform may have used active techniques. Reading still generates requests to the data provider.

### Question 3: Monitoring alerts

An IDS logs bursts of connections to many ports from an IP listed on a pentest ticket. Can the SOC close the alert immediately?

**Hint:** Verify which session the IP belongs to, targets, timing, techniques, and limits. Stale tickets or shared IPs are insufficient to prove all activity is legitimate.

### Question 4: Stop conditions

During an approved production API test, 5xx errors spike and operations reports service degradation. What should testers do?

**Hint:** Halt potentially impactful actions, contact designated points, and preserve logs; never keep running test cases once a stop condition is reached.

### Question 5: Scope expansion

While testing an approved application, the pentest team sees a redirect URL to a third-party payment service. Can they continue testing the payment service?

**Hint:** Do not expand unilaterally. Identify system boundaries and seek proper approval from competent authorities; third-party services generally require separate review.

### Paper exercise

Draft a **compact ROE** for evaluating segmentation between two test subnets: fill in approver, assets, methods, timeframe, test sources, permitted flows, denied flows, stop conditions, contacts, and evidence handling. Then craft three simulated log events: one matching ROE, one out-of-scope, and one lacking sufficient data. For each event, note **what evidence is still missing before concluding**.

## 14. Key takeaways

- **Authorization and scope are core criteria.** Never classify behavior solely by tool names, network ports, or connection counts.
- **Passive or active methods do not determine permission.** Every activity must comply with data, asset, and operational limits.
- **Authorization must be specific and current.** Identify approvers, assets, techniques, timeframes, third parties, and stop conditions.
- **Network access does not equal testing permission.** VPNs, cloud accounts, credentials, or API access never replace ROE.
- **SOC teams must reconcile traffic against records and real identities.** An IDS alert needs analysis; a pentest ticket is no excuse to ignore anomalies.
- **When exceeding scope or causing abnormal impact, stop and notify.** Preserve minimal evidence, protect data, and resume only once conditions are clarified.
- **Properly governed testing strengthens real security:** validating segmentation, firewalls, VPNs, IAM, DNS, wireless, cloud, and detection/response capability.
