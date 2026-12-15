# Rule hit count: measuring and optimizing firewall policies with data

Suppose a firewall has 800 rules. One was created during a test three years ago, another permits connections to a payment system, and several block anomalous traffic. Reading names and IP addresses in the config alone is insufficient to know **which rules are actually used**, which are shadowed by other rules, or which show sudden traffic spikes. **Rule hit count** is a useful metric to start an investigation, though it does not by itself answer those security questions.

In the **Firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson shows how to interpret counters, analyze measurements over time, and combine logs and connection flows to evaluate policy effectiveness. These concepts apply to network segmentation, traditional firewalls and next-generation firewalls (NGFWs), VPN/ZTNA connections, IDS/IPS, and hybrid/cloud architectures. The goal is to **preserve valid business flows, shrink excessive access scope, and detect anomalies** based on evidence rather than guesswork.

## 1. What is a rule hit count?

A **rule hit count** is the number of times a firewall rule is recorded by the traffic processing engine as **matching that rule's counting condition**. The exact condition and counting unit **depend on the product, software version, and rule type**:

- Some platforms increment counters per **packet** matching the rule.
- Some platforms record per **flow, session, connection, or session initiation**.
- Some platforms display **bytes**, packet counts, concurrent sessions, or multiple distinct counters.
- Some platforms provide only **allow/deny logs**, aggregate statistics, or metrics at another layer without per-rule hit counts.

Therefore, `10,000 hits` **does not automatically equal** 10,000 users, 10,000 HTTP requests, 10,000 TCP connections, or 10,000 packets. Always verify the **counting unit**, when the counter increments, and which policy is recorded.

### 1.1. What does a rule contain?

A typical rule:

~~~text
Rule ID: 120
Name: allow-app-to-db
Source zone: application
Source: 10.20.10.0/24
Destination zone: data
Destination: 10.30.5.20/32
Service: TCP/5432
Action: ALLOW
Logging: enabled
Hit count: 18432
~~~

This is an **illustrative record**, not syntax or output from a specific appliance. It states zoning conditions, source/destination, service, action, and observed telemetry. Other firewalls also include identity, application ID, URL category, schedule, user group, device, interface, or security profile.

### 1.2. Distinguishing different metrics

| Metric | Typical meaning | What not to infer |
|---|---|---|
| **Hit count** | Times a rule evaluated as matched per engine semantics | Number of users, app requests, or business necessity |
| **Packet counter** | Packets traversing a counting point | Number of sessions or business actions |
| **Byte counter** | Bytes recorded at a counting point | Presence/absence of unauthorized access; that all bytes are benign |
| **Session/flow counter** | Sessions/flows created or tracked | All requests multiplexed over a long-lived connection |
| **Last-hit timestamp** | Most recent hit time, if supported by product | Earlier access frequency; permanent history |
| **Log count** | Log events stored or exported | That every packet/session was logged; logs may be sampled, filtered, or dropped |
| **Throughput/rate** | Bytes, packets, or sessions per unit time | That access privileges match design |

For instance, an HTTPS connection using HTTP/2 can carry many requests over one connection. A **session-based** counter may increment once for that connection while a packet counter increments many times, and a gateway log may record each HTTP request separately.

### 1.3. Where do counters typically sit?

~~~mermaid
flowchart LR
    A["Inbound flow"] --> B["Interface / zone"]
    B --> C["NAT, routing, and pipeline classification"]
    C --> D["Policy lookup"]
    D --> E{"Which rule matches?"}
    E -->|"ALLOW"| F["State/session and further processing"]
    E -->|"DENY"| G["Drop or reject"]
    F --> H["Logs / Counters / Telemetry"]
    G --> H
~~~

This is a **logical model for asking questions**, not a fixed processing pipeline for every firewall. Pre-/post-policy NAT, security profile ordering, hardware offload, state tables, and counter update points vary by product. To know which stage a hit count measures, consult vendor docs and verify within authorized scope.

## 2. How do hit counts relate to rule order and actions?

### 2.1. Rule ordering and rule shadowing

Many firewalls scan rule lists sequentially in priority order: on the first applicable rule, they take its action. However, this is **not universal**; rulebases may be hierarchical, use explicit priorities, policy packages, or chains. Always verify actual semantics.

Hypothetical **first-match firewall** example:

| Order | Rule | Source | Destination | Port | Action |
|---|---|---|---|---|---|
| 10 | `allow-internal-db` | `10.20.0.0/16` | DB | TCP/5432 | ALLOW |
| 20 | `allow-app-db` | `10.20.10.0/24` | DB | TCP/5432 | ALLOW |
| 30 | `deny-other-db` | ANY | DB | TCP/5432 | DENY |

Every address in `10.20.10.0/24` also falls inside `10.20.0.0/16`; absent other conditions and under true **first-match**, rule 20 can be completely **shadowed** by rule 10. In that case, zero hits on rule 20 occur **not** because the API stopped calling the DB, but because traffic already matched rule 10.

Distinguish:

- **Shadowed:** a rule is never reached or cannot match because higher-priority rules already handle all matching traffic.
- **Redundant:** a rule may be unnecessary because removing it leaves the intended effective outcome unchanged; analyze post-change behavior carefully.
- **Overbroad:** a rule permits a wider scope than needed in practice, even with a high hit count.
- **Unused:** a rule recorded zero hits during a specific observation window; not necessarily unneeded.
- **Expired:** a temporary rule past its expiration or business context; verification differs from merely watching hits.

**You cannot prove a rule is redundant or safe to delete from a zero hit count alone.** Analyze ordering/priority, match criteria, surrounding rules, traffic direction, job schedules, and exceptions.

### 2.2. Implicit deny and final rules

Many systems enforce an **implicit deny** when no allow rule matches. Implicit denies may not appear as regular rules or carry dedicated counters. Therefore:

- Seeing no deny hits in the UI does not mean all access is permitted.
- Blocked traffic may appear in default logs or only in device-wide aggregate statistics.
- Special-precedence rules such as system policies or vendor defaults must also be inventoried.

When optimizing, distinguish unused allow rules, rarely hit deny rules, and critical segmentation deny rules. **A zero-hit deny rule is no reason to remove a protective guardrail.**

### 2.3. Stateful firewalls and return traffic

Stateful firewalls store connection state for permitted sessions. In many implementations, return packets of a valid session are processed via the **state table** without re-running the entire rule lookup like session-initiating packets.

Example client opening TCP to an HTTPS server:

~~~mermaid
sequenceDiagram
    participant C as Client (user zone)
    participant F as Stateful firewall
    participant W as Web server (app zone)
    C->>F: TCP SYN to W:443
    F->>F: Match allow rule, create/record state
    F->>W: Forward SYN
    W-->>F: SYN-ACK
    F->>F: Handle via recorded state
    F-->>C: SYN-ACK
    C->>F: Subsequent session packets
    F->>W: Forward per state/policy
~~~

Counter semantics vary by product; do not expect an allow rule's hit count to increment on every return packet. With asymmetric routing, NAT, or sessions predating a policy edit, behavior becomes even more nuanced.

## 3. Understanding measurements over time: absolute counters and deltas

### 3.1. Cumulative counters do not show current activity

Assume the device provides cumulative counters per **rule match**, with no resets during the interval:

| Rule | 09:00 | 09:10 | 10-min delta | Initial interpretation |
|---|---:|---:|---:|---|
| R-101: allow-app-db | 1,200 | 1,680 | 480 | Traffic matched the rule |
| R-102: allow-backup | 80 | 80 | 0 | No new hits observed in 10 minutes |
| R-103: deny-public-db | 4 | 1,204 | 1,200 | Sharp increase; investigate source |
| R-104: allow-legacy | 2,300 | 15 | Indeterminate | Counter likely reset or mismatched source |

For R-101:

\[
\Delta H = H(t_2) - H(t_1) = 1680 - 1200 = 480
\]

Over 10 minutes with unchanged counting semantics:

\[
\text{Hit rate} = \frac{480}{10} = 48\ \text{hits/min} = 0.8\ \text{hits/sec}
\]

This is the **rule match rate**; do not convert it into requests/second or packets/second without verifying the hit definition. R-102 shows a 0 delta over 10 minutes, which is completely normal if backups run every Sunday. For R-104, **never compute a negative delta and report "negative traffic"**; investigate resets, failovers, reboots, rule edits, or data sources.

### 3.2. Causes making counters non-comparable directly

| Cause | Symptom | Handling |
|---|---|---|
| Reboot or manual reset | Counter abruptly drops to 0 or decreases | Record epoch/reset markers; start a fresh window |
| Policy deploy/reorder | Rule IDs, counters, or semantics shift | Correlate policy versions and stable IDs rather than positional indices |
| HA failover / active node switch | Observing node changes or counters unsynced | Record device/node/cluster ID; verify counter sync behavior |
| Multiple devices / multi-region | Each node holds separate counters | Aggregate intentionally; avoid double-counting |
| Different counting units | One platform counts sessions, another counts packets | Never add or substitute without normalization |
| Counter rollover/overflow | Value drops without reset; rare depending on bit width | Check counter type docs and system events |
| Hardware offload / fast path | Fast-path packets skip expected counter increments | Verify counter scope and hardware offload caveats |
| NAT/routing/policy-route change | Flows shift paths and match different rules | Correlate with topology changes and effective timestamps |

Never massage counters to make numbers look "clean." Store snapshots with **timestamp, timezone, device ID, rule ID, policy version, counter unit, and observation window**. These fields preserve auditability when comparing before and after changes.

### 3.3. How long an observation window is enough?

Windows should match **business cycles**; no universal day count fits all systems:

- Continuous API traffic can be observed hourly/daily and compared to peak hours.
- Backups, DR drills, audits, or report syncs may run weekly, monthly, or quarterly.
- Standby systems may carry zero traffic in normal operations yet prove **vital during failover**.
- Rules for rare incidents, recovery workflows, or deployments may see very low hits.

When marking a rule "unused," state explicitly **no new hits observed from date X to date Y**, the scope checked, and which exceptions were reviewed. Never label a rule "useless" from a single snapshot.

## 4. Investigating spikes in hit counts

High hit counts **do not automatically mean an attack**, and low hit counts **do not automatically mean safety**. Correlate signals:

| Observation | Benign possibilities | Investigative possibilities |
|---|---|---|
| Sharp rise in API allow rule | Sales campaign, user growth, autoscaling | Bots, retry loops, app-layer DDoS, out-of-scope access |
| Sharp rise in DB deny rule | Approved security tests, internal inventory scans | External port scans, lateral movement, misconfigured workload |
| Denies to unapproved DNS resolvers | Egress policy working as designed | Apps bypassing standard resolvers, potential DNS tunneling |
| Remote admin rule hit off-hours | Emergency on-call shift | Compromised admin account or process abuse |
| Backup allow rule drops to 0 | Backup schedule changed | Failed backups, broken routing, misapplied policy |
| Broad rule with millions of hits | NAT/gateway serving real load | Unrelated traffic piggybacking on an overly broad rule |

### 4.1. Investigative analysis chain

~~~mermaid
flowchart TD
    A["Detect hit count change"] --> B{"Same counter unit and epoch?"}
    B -->|"No"| C["Check resets, failover, rule edits, measurement source"]
    B -->|"Yes"| D["Compare against baseline and business calendar"]
    D --> E["Correlate rule with flow logs, source, destination, app"]
    E --> F{"Is traffic approved?"}
    F -->|"Yes"| G["Update baseline; consider rule tightening"]
    F -->|"Unclear"| H["Verify owner, topology, and related events"]
    F -->|"No"| I["Investigate incident and contain risk per process"]
~~~

Investigations should examine:

1. **Source:** subnet, host, workload, user/device identity where supported by evidence.
2. **Destination:** pre-/post-NAT IPs as needed, service, zone, port, DNS, and impacted assets.
3. **Action:** allow, deny, drop, reject, reset, or specialized policies.
4. **Timing:** time of day, day of week, deployments, route changes, maintenance, backup windows.
5. **Context:** application, flow type, sessions, packets/bytes, IDS/IPS/WAF logs, and endpoint alerts.
6. **Authorization:** whether a business owner, approved flow list, and change ticket exist.

**Counters show match frequency, not whether payloads are malicious or users have app permissions.** Even when an allow rule behaves properly, apps and DBs still need object-level authentication and authorization.

### 4.2. Counters on DENY rules

Rising hits on a deny rule can show **the control is blocking unauthorized traffic**. Still, distinguish among:

- A buggy application retrying repeatedly to the wrong port.
- Authorized monitoring or configuration-scanning tools.
- A compromised host probing for lateral paths to other networks.
- Random Internet background scanning against public IPs.

Never disable a deny rule or open an allow rule just to "quiet the logs." First verify the flow, target criticality, timing, frequency, and alerts across other layers.

## 5. Zero-hit rules: when can removal be considered?

A rule with **0 hits in an observation window** is a **review candidate**, not a final verdict. At least six scenarios exist:

1. **Decommissioned asset or retired workflow:** server retired or app rerouted; likely obsolete.
2. **Shadowed by an earlier rule:** requires shadowing analysis and post-change impact checks.
3. **Traffic bypasses this firewall:** routing/NAT/SD-WAN or another appliance handles it.
4. **Infrequent traffic:** backups, failover, disaster recovery, quarter-end closing.
5. **Required preventive guardrail:** blocks an attack path that has never occurred; never delete just for zero hits.
6. **Incomplete telemetry:** resets, offload, collection bugs, counters tracking new sessions only, or missing HA nodes.

### 5.1. Safe rule-decommissioning workflow

~~~mermaid
flowchart TD
    A["Zero-hit / low-hit rule list"] --> B["Identify owner, purpose, creation date, ticket"]
    B --> C["Cross-check logs, flows, topology, dependencies"]
    C --> D{"Backup/DR need or periodic event?"}
    D -->|"Yes"| E["Retain with justification; schedule periodic review"]
    D -->|"Unclear"| F["Gather more evidence / confirm with owner"]
    D -->|"No"| G["Analyze shadowing and removal impact"]
    G --> H["Approve change and rollback plan"]
    H --> I["Test in staging/canary or maintenance window"]
    I --> J["Monitor errors, other rule hits, business connectivity"]
    J --> K["Finalize change or roll back"]
~~~

Recommended sequence:

1. **Inventory:** rule ID, name, action, source/destination zones, addresses, services, owner, justification, last modified date.
2. **Adequate window:** gather daily/weekly deltas and align with operational calendars.
3. **Technical verification:** check shadowing, higher-priority rules, NAT, routing, HA, dynamic addresses, or identity mappings.
4. **Business verification:** confirm with owners, failover systems, recovery procedures, and compliance needs.
5. **Change impact analysis:** would deleting the rule **break needed access**, **expose unintended paths**, or shift traffic onto another rule?
6. **Approval and rollout:** follow change management with config backups and tested rollback.
7. **Post-change monitoring:** watch drop/allow logs, health checks, SLOs, connection errors, and stakeholders.

Deleting an allow rule may drop traffic into default deny, or it may cause traffic to fall through to **a broader allow rule** elsewhere. Thus, **removing a rule does not always narrow effective permissions**. Evaluate effective policy post-change, not merely rule count reduction.

### 5.2. High-hit rules that still need tightening

Suppose an allow rule permits `10.0.0.0/8` to reach database `10.30.5.20:5432` and logs 50,000 hits/day. That is no justification to keep `/8`: most hits likely come from one small API cluster.

How to improve:

- Collect actual sources over a representative window, accounting for NAT and proxies.
- Reconcile against approved workloads/systems and standby flows.
- Author a **narrower** rule by zone, group, IP, or service/identity where supported.
- Run positive/negative tests along each path and verify rule ordering.
- Monitor hits on the new rule and network behavior before retiring the old rule.

**High traffic volume is not proof that the entire permitted scope is legitimate.**

## 6. Example analysis from two snapshots

Suppose operations exports hit counters from **the same device**, same policy version, with no reset between 09:00 and 09:10:

~~~csv
rule_id,rule_name,action,hits_0900,hits_0910
101,allow-api-db,allow,1200,1680
102,allow-weekly-backup,allow,80,80
103,deny-internet-db,deny,4,1204
104,allow-legacy-admin,allow,0,0
~~~

### 6.1. PowerShell analysis on exported data

The snippet below **operates solely on synthetic CSV data saved and authorized for reading**—it does not connect to firewalls, reset counters, or edit configs:

~~~powershell
$rows = Import-Csv -LiteralPath ".\rule-hit-snapshots.csv"

$rows | ForEach-Object {
    $before = [long]$_.hits_0900
    $after  = [long]$_.hits_0910
    $delta  = if ($after -ge $before) { $after - $before } else { $null }

    [pscustomobject]@{
        RuleId      = $_.rule_id
        RuleName    = $_.rule_name
        Action      = $_.action
        Delta       = $delta
        HitsPerMin  = if ($null -ne $delta) { [math]::Round($delta / 10.0, 2) } else { $null }
        NeedsReview = ($null -eq $delta) -or ($delta -eq 0)
    }
} | Format-Table -AutoSize
~~~

On the hypothetical sample, interpret results as:

| Rule | Delta | Hits/min | Investigative direction |
|---|---:|---:|---|
| `allow-api-db` | 480 | 48 | Compare against normal API traffic |
| `allow-weekly-backup` | 0 | 0 | Check backup schedule; do not rush to delete |
| `deny-internet-db` | 1,200 | 120 | Analyze deny sources, alerts, and baselines |
| `allow-legacy-admin` | 0 | 0 | Verify owner and fallback/emergency access conditions |

In production analytics, also store **timezone-aware timestamps, device ID, policy version, reset epoch, stable rule identifier, and hit unit**. This snippet uses two fixed column names solely to illustrate the math, not as a complete monitoring pipeline.

### 6.2. Handling counter resets

If a rule shows `hits_0900=2300` and `hits_0910=15`, the script sets delta to `null` to avoid reporting negative counts. Yet even when a counter **increases**, two snapshots are not automatically comparable (for example, HA switched to a peer with higher counters, or a rule's definition changed under the same name). Confirm identical **measurement epochs and rule semantics** before calculating.

## 7. Reading counters across different systems

No single CLI command works across all firewalls. The examples below are **read-only inventory commands**, run only on authorized hosts or environments.

### 7.1. Linux iptables

~~~bash
# View FORWARD chain counters without resetting them.
sudo iptables -L FORWARD -n -v --line-numbers

# Inspect config and counters in the IPv4 filter table only.
sudo iptables -t filter -L -n -v
~~~

`pkts` and `bytes` count **packets and bytes** at each rule/chain, **not necessarily sessions**. Inspecting `FORWARD` alone misses `INPUT`/`OUTPUT` flows; check NAT and other tables/chains if relevant. For fast-path or hardware-offloaded traffic, verify the platform's measurement scope.

**Never pass reset flags such as `-Z` during inspection**; resetting counters destroys reference baselines and disrupts other observers.

### 7.2. Linux nftables

~~~bash
# View active ruleset, including counters where rules configure the counter expression.
sudo nft -a list ruleset
~~~

Not every `nftables` rule displays counters; rules normally require an explicit `counter` expression. Maps, sets, chains, and priorities can also cause counters to appear in places different from a flat linear firewall model.

### 7.3. NGFW, cloud, and containers

| Platform | Typical telemetry | What to verify |
|---|---|---|
| **Commercial NGFW** | Policy hits, last hit, sessions/bytes, traffic logs, app, user; product dependent | Whether counters count sessions or packets, reset rules, policy layers/order, HA sync |
| **Cloud security group / NACL** | Rules, config audit, flow telemetry, or provider metrics | Flow logs **are not inherently per-SG-rule hit counters**; log-to-rule mapping may be absent or non-unique |
| **Centralized cloud firewall** | Rule logging and policy metrics where supported | Rule ID fields, sampling, region/instance scope, log retention |
| **Kubernetes NetworkPolicy** | Policy objects, plus CNI metrics/logs if available | **Standard NetworkPolicy does not mandate hit counts**; depends on CNI plugin and policy type |
| **Service mesh / proxy** | Request/connection counts, authz denies, L7 identity telemetry | Proxy/L7 telemetry, not automatically equivalent to L3/L4 firewalls |

A cloud VPC Flow Log shows **flows and accept/reject verdicts within what the platform exports**, usually without naming the exact deciding rule unless a dedicated field or correlation mechanism exists. Avoid building a fake "rule hits" table by counting all `ACCEPT` flow logs and assigning them arbitrarily to one security group rule.

## 8. Optimizing visibility: logs, sampling, and cost

### 8.1. Hit counts do not replace logs

Counters are compact, yet omit **sources, destinations, users, individual event timestamps, and security context**. Logs assist investigations but have their own limits:

- Not every rule enables logging, or it may log only session start/end.
- Log export pipelines can apply sampling, aggregation, rate limits, or suffer packet loss.
- Excessive logging adds CPU load, storage cost, and processing lag.
- Logs can hold personal IPs, accounts, domains, URIs, or sensitive metadata; apply proper access controls and retention.

A balanced approach uses **periodic counters to detect shifts**, then inspects targeted logs for the specific rules, time windows, or flows under investigation. If only deny rules are logged, you cannot deduce granular allow-rule usage from deny logs.

### 8.2. Monitoring model

~~~mermaid
flowchart LR
    FW["Firewall / NGFW"] -->|"Counter snapshots"| M["Collect with timestamp and rule ID"]
    FW -->|"Traffic / threat logs"| L["Controlled log store"]
    M --> D["Compute deltas/rates; detect resets"]
    D --> B["Hourly/daily/cyclical baselines"]
    L --> C["Source, destination, action, and context"]
    B --> A["Alerts and dashboards"]
    C --> A
    A --> R["Investigate and approve changes"]
~~~

An internal dashboard should separate:

- **Rule usage:** delta hits per window, last hit, hourly/daily trends.
- **Deny anomalies:** deny rate shifts vs. comparable historical baselines.
- **Policy hygiene:** zero-hit/low-hit review candidates, overbroad rules, expiring rules, unowned rules.
- **Telemetry quality:** silent devices, counter resets, inconsistent HA node figures.
- **Security outcomes:** blocked unauthorized flows, valid connection failures, service impact, and residual risk.

Never apply a single **absolute hit count threshold** across all rules. An admin rule used once a month and a web gateway rule hit millions of times daily need distinct thresholds.

## 9. Rule hit counts in segmentation and Zero Trust architectures

### 9.1. A rule is active yet the boundary may remain weak

Suppose `allow-any-internal-to-db` has a huge hit count. That shows traffic matches the rule (assuming counters work), yet does not prove:

- All source workloads are authorized.
- Connection identities are verified via mTLS or equivalent mechanisms.
- APIs query only authorized tenant data.
- Shared services are not abused to pivot across segments.

In **microsegmentation**, counters help discover real flows to craft tight allow matrices. Still, pair them with **identities/groups/tags, traffic observation, business flow catalogs, and application authentication**.

### 9.2. Flows that are easy to miss

Do not audit only Internet → web rules. Easily overlooked flows include:

| Flow | Why hits or logs may be sparse | Impact of breaking it |
|---|---|---|
| Backup → database | Nightly or weekly schedules | Inability to back up or restore |
| DR systems → applications | Active only during failover | Service fails to recover |
| API → DNS/NTP/IdP | Cached, periodic, execution-dependent | Auth failures, TLS errors, or resolution loss |
| CI/CD → control plane | Tied to release schedules | Blocked deployments and rollbacks |
| Admin via VPN/ZTNA | Infrequent, incident-only access | Unable to respond to incidents |
| Telemetry → collector | Sampled logs, aggregated streams | Lost security/monitoring visibility |
| Tenant A → shared service | Proxied/NATed, obscuring source | Unable to differentiate tenant permissions |

Cross-check every rule against data-flow diagrams, trust boundaries, and appropriate **identity telemetry**. Permitting network reachability to a DB does not govern row-level permissions inside the DB.

## 10. Risk analysis and change scenarios

### 10.1. Common misconceptions

| Misconception | Why it is wrong | Accurate assessment |
|---|---|---|
| "0 hits means safe to delete" | Could be periodic jobs, backup rules, shadowing, or telemetry gaps | Verify owner, schedule, effect, shadowing, rollback |
| "High hits mean a good rule" | Broad rules may serve many unauthorized actors | Audit actual sources and legitimate access needs |
| "High hits mean an active attack" | Could be valid traffic plus per-packet counting | Compare baselines and investigative telemetry |
| "Rising deny hits mean add an allow" | Firewall may actively be blocking attacks | Check sources, targets, alerts, app changes |
| "Counting flow logs equals SG rule hits" | Many platforms lack 1:1 rule attribution in flow logs | Verify provider telemetry capabilities |
| "HA node counters can simply be summed" | Risk of duplication, resets, or sync differences | Track node/epoch and aggregation rules |
| "Deleting an allow always tightens access" | Traffic may fall through to a broader allow elsewhere | Analyze full effective policy |

### 10.2. Example review of a low-use SSH rule

Rule `allow-admin-ssh` permits an admin group over TCP/22 to two production servers. Counters have not moved in three weeks.

Review steps:

1. Check operational schedules: is this path reserved for recovery or emergency response?
2. Check current SSH paths via bastion/VPN/ZTNA, identity mappings, and other rules.
3. Verify counters on the right appliance, active HA node, epoch, and session mode.
4. Confirm owner, break-glass requirements, and tested alternative paths.
5. If unneeded, submit a change request **with rollback**, verify valid admin access still works, and ensure no broader fallback path opens.

Never disable or reset a firewall rule live in production just "to test what breaks." Use staging or controlled incremental changes under approved change control.

### 10.3. Example abnormal deny-rate spike

Rule `deny-internet-db` normally records 3–10 hits/min. Over the last 10 minutes, the delta jumps to 1,200 (120 hits/min). This warrants investigation, **not an immediate declaration of an attack**.

Check source IPs and zones, whether the DB target is real, ports, time distribution, NAT/routing changes, scheduled security tests, IDS/IPS logs, and app health. If external scanners are probing admin/DB ports, confirm the firewall blocks them cleanly and track sources. If one misconfigured internal app is retrying, fix the app rather than opening firewall access recklessly.

## 11. Practice exercise

An organization operates a firewall in front of its API, database, and management networks. The table simulates snapshots from the same appliance, where each hit is **one rule match as defined by the device**, with no resets over 60 minutes:

| Rule | Action | Hits 13:00 | Hits 14:00 | Notes |
|---|---|---:|---:|---|
| A: allow-web-api | ALLOW | 15,000 | 21,000 | Continuous website traffic |
| B: allow-backup-db | ALLOW | 40 | 40 | Backups run daily at 02:00 |
| C: deny-guest-to-db | DENY | 200 | 3,800 | Guest network prohibited from DB |
| D: allow-old-vpn-admin | ALLOW | 0 | 0 | Migrated to ZTNA; DR unconfirmed |
| E: allow-all-internal-db | ALLOW | 5,000 | 13,000 | Permits entire internal network to DB |

**Tasks:**

1. Calculate delta hits and hit rate/minute for each rule.
2. Which rule merits priority **security investigation**, which needs **hygiene review**, and why?
3. Why should you not delete B or D merely for having 0 hits in one hour?
4. Rule E has high hits: what steps belong in a plan to narrow its scope?
5. If rule D sits below a broader allow rule, what does a 0 hit count indicate?

**Suggested answers:**

- A: 6,000 hits/hour = 100 hits/min.
- B: 0 hits in that hour; check against the 02:00 backup window.
- C: 3,600 hits/hour = 60 hits/min; investigate guest-network sources, device count, and anomalous behavior.
- D: 0 hits; likely redundant post-ZTNA migration, yet confirm DR/break-glass paths first.
- E: 8,000 hits/hour ≈ 133.33 hits/min; high hits **do not prove every internal host needs DB access**. Inventory real sources, owners, apps, and failover needs; test a narrow rule and observe before retiring the broad one.
- If D is shadowed by an earlier rule, `0 hits` reflects **match ordering**, not proof that the admin path is unused.

## 12. Rule hit count review checklist

- [ ] Identified exact counter unit: packet, byte, flow, session, or other per product.
- [ ] Verified at which pipeline stage counters increment, including return packets/state/offload.
- [ ] Recorded snapshots with timestamp, timezone, device/node, rule ID, policy version, and reset epoch.
- [ ] Avoided direct deltas across resets, failovers, counter rollovers, or rule edits.
- [ ] Chose observation windows covering backups, DR, deployments, break-glass admin, and periodic jobs.
- [ ] Distinguished zero-hit, shadowed, redundant, overbroad, and preventive deny rules.
- [ ] Evaluated rule order/priority, implicit deny, NAT, routing, and product defaults.
- [ ] Combined hits with logs/flows, source-destination IPs, identity, apps, baselines, and IDS/IPS data.
- [ ] Avoided equating high hits with legitimacy or attacks without corroborating evidence.
- [ ] Avoided fabricating flow-log-to-SG-rule mappings when the provider supplies none.
- [ ] Verified **full effective policy** when tightening rules, not just a single line item.
- [ ] Confirmed owners, change tickets, positive/negative tests, post-change monitoring, and rollback plans.
- [ ] Protected logs, limited sensitive exposure, and managed observability costs.
- [ ] Kept app/DB authorization and workload identity independent of network firewall rules.

**Key takeaway:** **Rule hit count signals rule usage according to the device's counting model**, not a direct measure of security posture or business necessity. Interpreting units accurately, computing deltas across reliable windows, correlating logs and topology, and applying verified change processes enable firewall optimization without losing protection or causing outages.
