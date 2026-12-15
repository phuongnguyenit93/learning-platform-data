# Multi-Region and Failover Design in Network Security Architecture

**Chapter:** Network Security Architecture Decisions  
**Topic:** Multi-Region and Failover Design  
**Scope:** Architecting systems distributed across geographic regions, ensuring service continuity while preserving network defense layers during disruptions.

## 1. Why Design for Multi-Region?

A system deployed in a single region may span multiple availability zones (AZs), servers, and redundant load balancers while still sharing one **common failure domain**: regional service outages, wide-area circuit cuts, loss of shared dependencies, or region-wide configuration failures. A **multi-region** architecture places service capacity across at least two regions with the ability to shift traffic and operations when one region is no longer fit to serve.

However, raising availability does not raise security if backup paths bypass WAFs, firewalls, identity management, logging, or key controls. **Sound failover design must preserve core security boundaries even in degraded mode.**

Within the `SECURITY_NETWORK_SECURITY` module, this lesson ties defensive layers—segmentation, firewalls, VPNs, IDS/IPS, authentication, DNS, traffic monitoring, cloud infrastructure, and threat modeling—into multi-region recovery, operational, and cost decisions.

### Learning Objectives

After this lesson, learners can:

1. Distinguish region, AZ, failure domain, failover, failback, disaster recovery (DR), high availability (HA), and business continuity.
2. Translate business requirements into verifiable RTO, RPO, SLO, and regional-loss scenarios.
3. Compare active–passive, warm standby, pilot light, active–active, and autonomous multi-region models.
4. Design ingress, DNS/routing, internal networking, segmentation, egress, VPN, identity, keys, monitoring, and data handling when one region fails.
5. Identify risks of split-brain, stale DNS, insufficient capacity, security policy drift, and centralized control dependencies.
6. Produce decision records, failover/failback runbooks, and tests with stop conditions and evidence.

## 2. Concepts and Failure Boundaries

| Term | Practical meaning | Questions to ask |
|---|---|---|
| **Availability zone (AZ)** | Relatively independent fault domain for power, network, and infra within one region | Does losing one AZ take down the entire service? |
| **Region** | Geographic/logical deployment area containing one or more AZs | Which components remain shared across regions? |
| **HA** | Keep service running when a routine component fails | Are single points of failure eliminated within each region? |
| **DR** | Recover from major incidents beyond ordinary fault tolerance | How fast can traffic shift to backup? Is any data lost? |
| **Failover** | Shift processing/traffic from an unfit system to an alternate system | Who or what mechanism triggers the shift? |
| **Failback** | Return the system to desired serving state after recovery | Are data and sessions reconciled/synced before switching back? |
| **Fault domain / failure domain** | Set of resources potentially impacted together by a single failure | Are there hidden dependencies causing both regions to fail together? |
| **Control plane** | Where configurations, privileges, and infra state changes occur | If the control plane fails, can the active data plane keep serving? |
| **Data plane** | Where live requests and actual data traffic are processed | Does the user flow depend too tightly on a control API? |
| **Blast radius** | Scale of systems, identities, or data impacted by one error/incident | Can a bad change or leaked identity impact both regions? |

**Multi-AZ** primarily mitigates zone-level faults. **Multi-region** extends resilience to regional outages, yet introduces extra network paths, control points, access rights, and cross-region data flows. Two regions sharing the same provider, deployment pipeline, secret store, or root account still carry correlated risks.

### Do Not Equate Availability with Consistency

A secondary region might accept HTTP requests yet fail to process properly if database replicas lag, key vaults cannot decrypt data, or external payment systems lose connectivity. Health checks verifying only `HTTP 200` on a landing page rarely suffice to determine whether a region is **fit to serve business traffic**.

## 3. Define Requirements Before Choosing an Architecture

### 3.1. RTO, RPO, and SLO

**Recovery Time Objective (RTO)** is the maximum desired time to restore functionality after an outage. **Recovery Point Objective (RPO)** is the maximum tolerable data loss measured in time. These are **design targets**, not guaranteed figures without drills and measurements.

Example for an internal transaction application:

| Function | Assumed RTO | Assumed RPO | Design direction |
|---|---:|---:|---|
| Public informational site | 15 minutes | 1 hour for static content | Multi-region CDN, backup origins |
| User login and API | 5 minutes | Sessions can re-login | Resilient identity, stateless apps |
| Payment/order submission | 10 minutes | Near 0 or business-approved level | Controlled writes, reconciliation, duplicate-write prevention |
| Analytics reports | 4 hours | 30 minutes | Replicas/batch and async recovery |

RPO = 0 for critical business data may require synchronous/quorum writes or specialized transaction protocols; it cannot be inferred merely from “enabling replication.” Cross-region sync also adds latency and can block writes if inter-region links break.

For SLOs, agree on **what users actually experience**: request success rate, p95/p99 latency, transaction completion, and data correctness. DNS propagation time alone rarely equals business recovery time.

Example: targeting RTO = 10 minutes while procedures wait 12 minutes for an on-call responder to answer a page is organizationally infeasible from the start.

### 3.2. Testable Failure Scenarios

At minimum, distinguish:

- **Single-AZ failure:** verify autoscaling/load balancing within the active region.
- **Regional data-plane failure:** requests or transactions fail even while control planes stay reachable.
- **Control-plane failure:** cannot provision or update resources, while active data paths may continue serving.
- **Inter-region link cut:** both sides stay alive yet cannot communicate/sync; split-brain risk.
- **DNS/traffic management failure:** healthy backends cannot receive routed users.
- **Identity, KMS, certificate, or secret-store outage:** app hosts are healthy yet cannot authenticate/decrypt/boot.
- **Simultaneous deployment failure:** a flawed configuration pushes to both regions.
- **Security compromise in primary region:** must isolate and switch regions without syncing compromised data/configs.

Each scenario needs **do-not-serve criteria**: the backup region lacks mandatory logs, lacks WAF, holds invalid certs, has inconsistent replicas, lacks capacity, or cannot verify access controls.

## 4. Multi-Region Architecture Patterns

| Pattern | How it works | Pros | Control points |
|---|---|---|---|
| **Backup & restore** | Secondary region rebuilt from backups and infra configs | Typically lower cost, fits long RTO | Rebuild speed, backup verification, decryption keys, artifact sources |
| **Pilot light** | Keeps only data and minimal core components in backup region | Cheaper than running two full stacks | Scale-out duration and initializing network/security layers |
| **Warm standby** | Secondary region runs pre-provisioned at reduced capacity | Faster cutover than pilot light | Scaling up before/during incidents; bottlenecks under traffic spikes |
| **Active–passive/hot standby** | Secondary nearly full-scale yet normally takes no or minimal load | Simpler write-ownership flow | Idle resources; config drift risk; requires drills |
| **Active–active** | Two or more regions serve live production traffic simultaneously | Uses capacity and cuts geographic latency | Data distribution, consistency, routing, correlated faults, single-region surge headroom |

Terminology varies across organizations; describe **actual behavior**, normal load split, and failure cutover mechanics rather than simply writing “active–active.”

### Selection Guidelines

- RTO in hours, RPO matching backup cadence: start with **backup & restore**.
- RTO in tens of minutes, infra rebuildable via IaC: consider **pilot light** or **warm standby**.
- RTO in minutes, needing ready alternate paths: consider **hot standby** or **active–active** with strict test gates.
- Concurrent multi-region transactions with ultra-low RPO: solve write models, conflicts, and consistency at the data layer first; adding load balancers alone will not solve it.

Designs must always include cost analysis, operational skills, and correlated-fault scenarios—not merely comparing “uptime” percentages.

## 5. Reference Architecture: Two Regions, Equivalent Defensive Layers

Suppose a system spans **Region A** and **Region B**, each with multiple AZs, ingress, web/API, data, egress, firewalls, and dedicated telemetry. DNS/traffic steering routes to eligible serving regions. Identity, secrets, and key management are architected to avoid single points of failure on the recovery path.

~~~mermaid
flowchart TD
    U["Users / partners"]
    D["Authoritative DNS / Global traffic manager<br/>health-based routing"]
    U --> D
    subgraph A["Region A"]
      IA["DDoS/WAF + public LB A"]
      AA["App A<br/>>= 2 AZ"]
      DA[("Database A")]
      EA["Egress controls A"]
      LA["Logs / metrics A"]
      IA --> AA
      AA --> DA
      AA --> EA
      IA -. telemetry .-> LA
      AA -. telemetry .-> LA
    end
    subgraph B["Region B"]
      IB["DDoS/WAF + public LB B"]
      AB["App B<br/>>= 2 AZ"]
      DB[("Database B")]
      EB["Egress controls B"]
      LB["Logs / metrics B"]
      IB --> AB
      AB --> DB
      AB --> EB
      IB -. telemetry .-> LB
      AB -. telemetry .-> LB
    end
    D --> IA
    D --> IB
    DA <-->|"Replication / controlled promotion"| DB
    LA --> SIEM["Event aggregation and retention<br/>in an independent failure domain"]
    LB --> SIEM
~~~

**Key characteristics:**

1. Region B possesses full **WAF, certificates, policies, network groups, IAM/service identities, KMS/key access, logging**, and required configs before accepting live load.
2. Regions A and B enforce clear network boundaries; never open cross-region “allow all” merely to simplify replication.
3. Data paths must operate without requiring emergency resource creation or privilege grants in a broken control plane.
4. DNS/traffic managers must be treated as dedicated dependencies with their own availability, protection, and ops plans.
5. Data replication models follow business rules; bidirectional arrows **do not imply both sides accept concurrent writes**.

### Watch for Shared Dependencies

Drawing two regions means little if both depend on one NAT gateway, one VPN concentrator, one IdP endpoint, one key vault, one container registry, one internal DNS server, or one deployment pipeline in Region A. Draw a **dependency graph** down to the operational layer, not just public HTTP paths.

## 6. Designing Inbound Traffic: DNS, CDN, Anycast, and Load Balancers

### 6.1. Selecting Redirection Mechanisms

| Mechanism | Pros | Limits and conditions |
|---|---|---|
| **DNS health-based / weighted routing** | Easy integration, no global IP required | TTL does not guarantee immediate client switch; caches, sticky connections, and negative caching |
| **Global L7 load balancing** | Measures app-layer health and shifts regions quickly | Becomes a global dependency; check DDoS capacity, WAF, certs, and TLS termination location |
| **Anycast / BGP steering** | Advertises one IP from multiple network locations | Convergence speed and session state depend on routing; requires BGP ops and anti-route-leak/hijack controls |
| **CDN + multiple origins** | Protects ingress, caches load, fails over origins | Cannot mask dynamic failures when origin/data is missing; cache policies must be right |
| **Client-side failover** | Clients know multiple endpoints | Must handle retries, idempotency, cert security, and prevent retry storms |

Avoid running multiple independent traffic-steering mechanisms without clear precedence; if their health checks disagree, clients can bounce back and forth between regions.

### 6.2. TTL and Cutover Time

Suppose DNS TTL is 60 seconds and health checks detect failure after 30 seconds. You cannot conclude RTO = 90 seconds: some resolvers honor longer caches; clients keep persistent connections, maintain local DNS caches, or retry old IPs. Observed failover time sums fault detection, decision, route propagation, reconnection, warm-up, and business processing readiness.

Use DNSSEC if architecture/threat models demand DNS response integrity; verify signing configs and key management survive across cutover paths. Confirm destination changes preserve expected hostnames, TLS certificates, and mTLS policies.

### 6.3. Health Checks Must Represent Business Readiness

A practical design layers checks:

| Health layer | Example | Purpose |
|---|---|---|
| L3/L4 | Connect to endpoint on required port | Eliminate broken paths or listeners |
| L7 | API probe with deadline returning valid status | Detect unresponsive web/API tiers |
| Readiness | App reaches required DB/cache/secret stores | Prevent routing into an unready region |
| Business canary | Authorized synthetic transaction creating no real data | Verify end-to-end business path |
| Security readiness | Mandatory WAF, auth, certs, rate limits, logging | Prevent failing over into under-protected paths |

Do not let overly heavy health checks generate load that degrades both regions. Probes need thresholds, timeouts, controlled retries, multiple vantage points, and anti-flap hysteresis. **Losing monitoring in a region** is not automatically equivalent to **the region being dead**.

## 7. Inter-Region Networking and Segmentation

### 7.1. Addressing and Routing Plans

Example non-overlapping CIDR allocation:

| Region | Example range | Regional segments |
|---|---|---|
| Region A | `10.84.0.0/16` | Ingress `10.84.10.0/24`, App `10.84.20.0/24`, Data `10.84.30.0/24`, Management `10.84.40.0/24` |
| Region B | `10.85.0.0/16` | Ingress `10.85.10.0/24`, App `10.85.20.0/24`, Data `10.85.30.0/24`, Management `10.85.40.0/24` |

These ranges illustrate avoiding CIDR overlap; real deployments must check collisions against on-premises networks, VPNs, peering, and vendors. Design route tables by trust domain, avoiding default routes or overly broad prefixes that let Region A's App zone reach Region B's Data zone unchecked.

Inter-region networking can use peering, transit hubs, cloud backbones, IPsec VPNs, or private circuits. Options differ in availability, in-transit encryption, throughput, data-transfer cost, and control points. When using VPNs, inspect gateways, ISP circuits, keys/certs, IKE/IPsec parameters, and tunnel re-establishment on both ends. A tunnel pair traversing the same edge device retains a common fault point.

### 7.2. East–West Control Matrix

| Source | Destination | Protocol/service | Principle |
|---|---|---|---|
| Internet | Public ingress A/B | HTTPS 443 | Only through DDoS/WAF layer, never direct to app/data |
| Regional public ingress | Same-region App | Published service ports | Allow by workload identity/group, restrict sources |
| Regional App | Same-region Database | Approved DB port | Specific service identities only; least privilege |
| DB A | DB B | Specific replication channel | mTLS/IPsec where supported, replication endpoints only |
| Management A/B | Managed workloads | Role-based admin protocols | JIT/PAM, entry MFA, activity auditing |
| App A | Data B | Default deny | Open only when explicitly required by business architecture |
| Internet | Management/Data | Deny | Never expose sensitive endpoints directly |

Rules must apply **to both directions of applicable sessions**, especially with stateful firewalls, NAT, and asymmetric routes. Network ACLs/stateless firewalls must permit return flows per design; arbitrarily opening ephemeral ports widens attack surfaces.

### 7.3. Stateful Firewall and NAT Challenges

During regional failover, connection tracking (conntrack) tables, NAT sessions, and TCP/TLS states **normally do not transfer**; clients must reconnect. If stateful inspection sits on inter-region paths, verify forward and return paths hit the same appliance/pair. Asymmetric routing causes stateful firewalls to drop valid post-failover packets.

Egress requires redundancy too. If the secondary region uses different egress IPs, partners enforcing IP allowlists may block requests. Never open all egress during emergencies; pre-register backup egress ranges, restrict destinations, and test connectivity beforehand.

## 8. Preserving Security During Failover Mode

### 8.1. Identity, Privileges, and Authentication

- Ensure users and service identities authenticate in the backup region per approved architecture; separate the **IdP control plane** from local token validation in the data plane.
- If a central IdP goes unreachable, define precisely which actions remain permitted via already-issued tokens, token lifetimes, and refresh limits. Never grant indefinite extensions or drop authentication.
- Maintain equivalent **protection levels** across RBAC/IAM, network policies, service accounts, role trusts, and data scopes; resource IDs may differ across regions while policy intent matches.
- Administrators use MFA, PAM/JIT, and audited, periodically tested emergency accounts. Avoid needing ad-hoc broad admin rights during a failover.
- If running self-managed directories, verify DNS, replication, sites/subnets, time sync, and login behavior when one region drops.

**Core principle:** new sessions in Region B must authenticate validly under assumed failure conditions while still obeying mandatory access policies.

### 8.2. Encryption, Keys, Certificates, and Secrets

For data encrypted with regional KMS/HSMs, replicating ciphertext alone is insufficient: Region B needs valid key access. Choosing key replication, multi-region keys, or decrypt/re-encrypt workflows depends on actual key management models and data laws; cloud providers implement differing semantics.

Tests to run:

1. Region B boots applications and reads secrets while Region A is unreachable.
2. Region B decrypts replicated data under least-privilege roles without emergency root/admin intervention.
3. TLS/mTLS certificates, trust chains, revocation policies, and renewal lifecycles run independently of the failed region.
4. Backups holding encrypted data restore using valid keys; backup keys have dedicated recovery and access controls.
5. Suspected compromised keys/secrets follow a dedicated **rotate/revoke/contain** flow; failover must never replicate compromised secrets blindly.

### 8.3. WAF, DDoS, IDS/IPS, and Observability

- WAF/rate-limit/bot defenses need equivalent policies on both ingresses, including exceptions, rule updates, and rollback plans.
- DDoS protection must cover post-cutover endpoints after DNS/Anycast shifts; failover traffic surges can be misread as attack spikes.
- IDS/IPS, NDR, and EDR must cover Region B's east–west and management flows. If decrypting for inspection, define TLS termination points and privacy controls.
- Auth, network, WAF, firewall, DNS, and control-plane audit logs must survive primary-region loss. Consider aggregating/storing logs in an independent failure domain with dedicated retention and read access.
- SIEM rules should recognize `region_id`, `failover_event_id`, traffic shifts, destinations, and service states to retain context.

Never disable WAF, MFA, mTLS, or logging just to raise success rates during an incident. Any approved **degraded operation** mode must specify which functions pause and which data remains protected.

## 9. Data: Replication, Split-Brain, and Transactions

### 9.1. Replication Models

| Model | Characteristics | Primary risk |
|---|---|---|
| **Asynchronous replication** | Secondary receives changes after primary | Replication lag, RPO likely > 0 |
| **Synchronous replication** | Writes complete only upon ack/quorum | Cross-region latency, reduced write availability if link cuts |
| **Single-writer + replica promotion** | Only one valid writer at a time | Must fence old writer before promoting secondary |
| **Multi-writer** | Multiple regions accept writes concurrently | Conflicts, ordering, partitions, reconciliation logic |
| **Backup/snapshot** | Restore state at a point in time | Potential data loss and restore speed; test backups independently |

Select models around **business invariants**: an order is charged once, inventory stays non-negative, balances reconcile, events process idempotently. Never let a traffic manager send writes to both regions if the database lacks matching consistency guarantees.

### 9.2. Split-Brain and Fencing

Scenario: the A–B link breaks while both regions stay alive. If each assumes the other died and accepts writes, data diverges. Health checks from one vantage point cannot distinguish **region down** from **network partition**.

Platform-dependent mitigations:

- Establish a single **authoritative writer arbiter** (quorum/consensus/lease under valid conditions) rather than two independent failover controllers.
- **Fence** the old writer before promoting the new one; on platforms lacking reliable fencing, prefer halting writes over accepting conflicting writes.
- Use transaction IDs, idempotency keys, outbox/inbox patterns, or duplicate-processing guards on retries.
- Reconcile and verify replication lag/commit index/LSN per database engine before resuming.
- If failing over due to intrusion, establish a **clean recovery point**; synchronous replicas may already hold maliciously altered data.

### 9.3. Distinguish Application Failover from Data Failover

Web/API tiers can shift to B rapidly while the database stays in A. Such designs remain dependent on A at the data tier; losing all of Region A breaks apps in B. Explicitly document both normal data paths and paths when A vanishes completely.

## 10. Calculating Spare Capacity and Load Limits

Suppose system peak load is **9,000 requests/second**, split 50/50 across two regions. Normally each region serves 4,500 requests/second.

If each region caps at 6,500 requests/second, losing A forces B to receive 9,000 requests/second—overloading by **2,500 requests/second**. Calling this “active–active, therefore HA” is unsubstantiated.

Simple sizing model:

\[
C_{\text{per region}} \geq \frac{L_{\text{peak remaining load}}}{N-k} \times (1+m)
\]

Where `N` is normal active regions, `k` is simultaneous regional failures tolerated, `L` is total load to serve, and `m` is headroom factor. With two regions surviving one regional loss, `N-k=1`. With 25% headroom:

\[
C_{\text{per region}} \geq 9{,}000 \times 1.25 = 11{,}250\ \text{requests/second}.
\]

This is only a **request-layer capacity estimate**, excluding DB connection limits, queues, cache misses, upstream APIs, WAF/DDoS rate limits, NAT ports, egress bandwidth, and cross-region transfer costs. For warm standby, measure **scale-out duration while the surviving region is already under heavy load** and verify cloud provider quotas.

Apply load shedding, backpressure, bounded queues, exponential backoff with jitter, and retry budgets. Client retry storms can topple a backup region even when sized for normal peak traffic.

## 11. Failover Automation: Triggers and Preventing Bad Cutovers

### 11.1. State Machine Pattern

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Suspect: Fault indicators
    Suspect --> Normal: Recovers within confirmation window
    Suspect --> Assess: Persistent fault with sufficient evidence
    Assess --> Blocked: Fails security/data/capacity readiness
    Blocked --> Assess: Remediated, re-verify
    Assess --> Failover: Eligible and authorized to switch
    Failover --> ServingB: Steer traffic + business verification
    Failover --> Blocked: Post-cutover checks fail
    ServingB --> Recovery: A recovers / data reconciled
    Recovery --> ServingB: Failback criteria not yet met
    Recovery --> Normal: Failback approved and verified
~~~

A “single failed probe” never justifies failover. Triggers should require:

1. Multi-vantage failure signals exceeding duration/count thresholds, verified for authenticity.
2. Target region passing application + data + security readiness gates.
3. Database holding unambiguous write ownership; if promoting, execute fencing and state checks per supported mechanics.
4. Target region confirming sufficient capacity, quotas, network/egress paths, and logging.
5. Audited cutover decision with accountable owner/process, scoped rights, and rollback plan.
6. Post-cutover verification of synthetic transactions and error budgets—not merely HTTP ping/health.

### 11.2. Decision Pseudocode

~~~text
if persistent_region_failure(A) and confidence_from_multiple_probes():
    freeze_concurrent_failover_decisions()
    assert approved_change_window_or_incident_authority()
    assert region_B.application_ready()
    assert region_B.security_controls_ready()
    assert region_B.capacity_ready_for_peak()
    assert region_B.data_promotion_safe()
    if write_owner_must_change:
        fence_old_writer_A()
        promote_writer_B_with_quorum_or_approved_procedure()
    steer_new_traffic_to_B()
    validate_end_to_end_business_canaries()
    if validation_failed:
        stop_new_promotions_and_follow_runbook()
    else:
        record_failover_event_and_notify_operators()
else:
    keep_current_state_and_investigate()
~~~

This is **illustrative logic**, not a runnable script. Checks like `data_promotion_safe` and `fence_old_writer_A` must map to real database/cluster capabilities. Crucially, rolling back traffic routing does not automatically undo data already written in B.

### 11.3. Avoiding Flapping and Hazardous Automation

Require hysteresis, cooldowns, minimum dwell times, and explicit approval for failback. Failback is typically harder than failover because it requires data reconciliation, cache warming, secret/cert re-sync, return-path checks, and security policy verification. During an active attack, auto-steering based purely on traffic anomalies can simply redirect attackers to the backup region; combine security signals with health signals.

## 12. Threat Modeling for Multi-Region

| Scenario | Impact | Design control | Verification test |
|---|---|---|---|
| Complete loss of Region A | Ingress/data-plane disruption | Independent Region B, health routing, ready data and secrets | Isolate A in lab/staging; measure RTO/RPO |
| A–B network cut while both live | Split-brain, data loss/duplication | Quorum, fencing, single-writer policy, idempotent retries | Controlled network partition drill |
| Compromised CI/CD account | Malicious config deployed to both regions | Least privilege, required approvals, signed artifacts, staggered rollouts | Test revoking pipeline rights in staging |
| B lacks WAF rules | Failover becomes a bypass path | Policy-as-code, drift detection, security readiness gate | Compare policies cross-region before switching |
| KMS/secrets available only in A | B has data yet cannot decrypt | Multi-region key plan, minimal grants, decrypt tests | Sever connectivity to A and run canary in B |
| Unauthorized DNS alteration | Redirects users to rogue endpoints | Minimal DNS IAM, MFA/approval, audit, DNSSEC where appropriate | Drill detecting unapproved record edits |
| DDoS shifts from A to B | B saturates | DDoS controls in both regions, capacity, rate limiting | Authorized load/attack simulation in isolated env |
| Backups encrypted/wiped by attacker | Cannot restore cleanly | Immutable/isolated backups, separate delete rights, restore drills | Restore from verified clean checkpoint |
| All traffic/logs route through one hub | Hub failure kills service/forensics | Local buffering, independent log sinks, backup paths | Cut path to log collector, verify buffering |

**Key distinction:** a physical hardware failure and an intrusion incident rarely share the same runbook. When suspecting malware compromised CI/CD/accounts or tampered with data, prioritize **containment and clean-state recovery**; promoting a replica carrying the same malicious edits spreads the breach.

## 13. Configuration Parity, IaC, and Safe Releases

### 13.1. Components Requiring Drift Control

- Security groups, network firewalls, route tables, endpoint policies, ingress WAF, and rate limits.
- IAM roles, trust policies, workload identities, PAM/JIT, service-to-service access rights.
- TLS/mTLS, CA trust, renewals, secrets, KMS grants, backup encryption policies.
- DNS/health-check policies, traffic weights, LB listeners, canaries, and rollbacks.
- Logging sinks, SIEM agents, alert thresholds, retention, time sync, and EDR/NDR configs.
- Quotas, auto-scaling, reserved capacity, NAT/egress, private endpoints, external links.

Regions need identical **security invariants**, not necessarily identical IDs/IPs. Express policies via reviewed templates/variables, test cross-region, and compare deployed states (drift) rather than copying network resources manually.

### 13.2. Illustrative Invariant Policy Specification

~~~yaml
service: order-api
regions:
  primary: region-a
  recovery: region-b
security_requirements:
  ingress_tls: required
  waf: required_in_all_serving_regions
  admin_access: privileged_jump_and_mfa
  public_database_endpoint: forbidden
  identity_validation: required
  application_audit_log: required
  network_flow_log: required
  encryption_at_rest: required
  inter_region_replication_encryption: required
failover_gates:
  business_canary: passing
  security_readiness: passing
  database_writer_fenced: true
  capacity_peak_rps: 9000
  replication_state: acceptable_to_rpo
~~~

The snippet above is a **custom conceptual policy specification**, not default Terraform/Kubernetes/cloud syntax. It can translate into policy-as-code evaluated before deployment or failover approval. Explicitly decide which tool is the source of truth and how failed checks behave.

### 13.3. Avoiding Correlated Release Faults

Pushing a bad config simultaneously to A and B defeats redundancy. Split pipelines into staggered waves (regional canary/staggered rollout) with security tests and observation windows before wider release. Simultaneously, avoid leaving Region B “frozen” too long, lest software versions, schemas, WAF rules, and certs grow incompatible with live traffic.

## 14. Failover and Failback Runbooks

Runbooks must be rehearsed; a document merely saying “switch DNS to B” is inadequate.

| Phase | Action | Minimum evidence |
|---|---|---|
| **Detect** | Confirm incident and scope via multiple signals; record start time | SLO/errors/latency, network health, incident ID |
| **Assess** | Check B's app, data, privileges, keys, WAF, logs, and capacity readiness | Per-region readiness report |
| **Decision** | Engage authorized person/mechanism; finalize failover or isolation plan | Audited decision |
| **Protect data** | Control writer, execute fencing/replica promotion if needed | Replication state, write owner |
| **Switch traffic** | Adjust traffic weights, global LB, or DNS per architecture | Change event, route records |
| **Verify** | Run valid read/write canaries; verify auth, business logic, latency, security | Transaction IDs, SIEM/EDR/network logs |
| **Stabilize** | Watch load and error budgets, prevent retry storms, maintain policies | Dashboards, incident timeline |
| **Recover & failback** | Restore A, reconcile/sync, verify security, schedule controlled return | Reconciliation, readiness, approval, canary results |
| **Review** | Compute actual RTO/RPO, gaps, improvement actions | Postmortem and owned backlog |

### Illustrative Simulated Timeline

| UTC | Event | Interpretation |
|---|---|---|
| 08:00:00 | Region A degrades, business canary fails | Start of outage measurement window |
| 08:00:45 | Monitors confirm sustained failure from multiple vantage points | Hold switch until B is verified |
| 08:02:10 | B passes security/capacity readiness, data eligible | Switch decision logged |
| 08:03:20 | Traffic shift completes | New traffic flows to B |
| 08:05:40 | Synthetic transactions and most SLIs return within thresholds | Business recovery point per definition |

If recovery is defined as transactions passing SLO at 08:05:40, **measured RTO = 5 minutes 40 seconds**, not 3 minutes 20 seconds (when routing flipped). RPO must derive from evidence of the last intact committed records by transaction/data class—never inferred solely from a replication-lag dashboard.

### Failback: Never Rush Back

Once Region A recovers, reconcile writes in B, re-establish the primary writer, sync data, check sessions and connections, load-test, validate IAM/WAF/logs, and prepare a rollback plan. Many systems operate safest by **keeping B primary longer** rather than auto-failing back the instant A turns “green.”

## 15. Controlled Testing and Acceptance Criteria

A drill program can progress across tiers:

1. **Tabletop:** walk through outage scenarios on diagrams, reviewing decisions, responders, dependencies, timing, and required evidence.
2. **Readiness test:** run canaries in Region B, matching security policies, keys, identities, and logs without shifting real users.
3. **Partial traffic shift:** steer a small supervised percentage of test traffic, confirming transaction/session handling.
4. **Controlled regional failover:** execute in staging or approved production with rollback, accountable owner, and blast-radius limits.
5. **Failure injection:** isolate links or fault dependent services/DNS/egress in appropriate environments to verify fault behaviors.
6. **Failback rehearsal:** return traffic post-reconciliation, measure impact, and verify security posture.

**Stop conditions:** any data integrity loss, ambiguous dual-writers, suspected real intrusion, missing mandatory telemetry, breached error thresholds, or broken recovery paths. For chaos/failure injection, impact only pre-approved resources and time windows.

### Reference Acceptance Criteria

| Group | Example verifiable criteria |
|---|---|
| Availability | Critical functions recover within agreed RTO |
| Data | Measured data loss does not exceed RPO; zero double-writes or corrupted transactions |
| Security | WAF/TLS/identity/segmentation/egress enforce exact policies in B |
| Capacity | B handles regional failover load + reasonable retries within SLO latency |
| Observability | Control, auth, app, and network logs exist per region and correlate by incident |
| Governance | Authorized decision-maker, change evidence, cleanup, and failback schedule exist |
| Recovery | Restorable from clean backups, tested even when keys/secrets or primary region are lost |

Never declare “PASS” just because health checks turn `green`; verify against pre-approved drill criteria.

## 16. Architectural Decisions via ADR

An **Architecture Decision Record (ADR)** preserves why an option was chosen, accepted risks, and review triggers.

Example:

~~~text
ADR-006: Multi-region for order-api
Status: Proposed

Context:
- Need order API recovery within <= 10 minutes.
- Business requires tracking exact committed transactions.
- Each region has >= 2 AZs; cannot rely on DB in a failed region.
- Preserve WAF, TLS, IAM, firewall segmentation, and audits in backup region.

Decision:
- Adopt active-passive with Region B hot standby.
- Single database writer; promotion requires DB-supported fencing/quorum.
- Global routing shifts traffic only when health, security, and data gates pass.
- Manage config via IaC, monitor drift, drill DR on schedule.

Consequences:
- Higher cost to maintain B than backup-and-restore.
- Must regularly test replication, routing, and capacity.
- Failback is a separate approved operation post-reconciliation.

Rejected alternatives:
- Multi-AZ only: fails full-region loss scenario.
- Active-active multi-writer: raises consistency and dedup complexity
  unjustified by current needs.

Review triggers:
- Load exceeds B's capacity, RTO/RPO changes,
  national data-residency limits emerge, or DB platform changes.
~~~

Numbers and decisions above are **examples**. Real ADRs should add flow diagrams, dependency inventories, threat models, benchmark results, costs, and approvers.

### Questions When Reviewing a Design

1. If all of Region A vanishes **mid-write**, who is the valid writer and how are duplicate writes prevented?
2. With Region B alive yet A's IdP/KMS/secret store down, which requests can genuinely still execute?
3. Does inbound traffic to B traverse WAF, TLS, auth, and segmentation identically to A? Are there shortcuts?
4. If 100% of peak traffic lands on B, what saturates first: CPU, database, NAT, WAF, or partners?
5. If the A–B link cuts while both regions live, who decides writer promotion and what proves fencing?
6. If an attacker hijacks the pipeline or admin account, can both regions be altered simultaneously?
7. Are RTO/RPO measured via real drills or merely inferred from cloud vendor SLAs?

## 17. Applied Exercise

**Context:** an API platform runs in Region A across two AZs, fronted by WAF, with primary database and SIEM in A. Region B already has web/API tiers yet **lacks eligible KMS key copies**, and B's egress firewall is not yet allowlisted by partners. The system uses DNS health-based routing with TTL = 60 seconds. Business targets are RTO 8 minutes, RPO 2 minutes.

**Requirements:**

1. List at least four reasons the current state **fails** failover targets.
2. Build a readiness checklist before B enters the serving endpoint pool.
3. Choose database handling guaranteeing a clear writer and measurable RPO.
4. Propose telemetry sources to distinguish DNS, data, and identity faults.
5. Define an RTO measurement method that does not treat the DNS switch timestamp as completion.

**Solution guidance:** verify KMS decryption rights in B, partner egress allowlists, log/SIEM continuity when A drops, data/replication, and B's load capacity; readiness checks cover WAF/TLS/IAM, firewalls, EDR/IDS, business canaries, backup/restore, and quotas. Use a single-writer model with proper fencing/promotion and gather evidence of the last committed transactions to measure RPO. Correlate DNS answers, LB/HTTP metrics, apps, DB, KMS/IdP, firewall, and egress logs. RTO ends when critical business transactions succeed again within agreed SLO thresholds.

## 18. Key Takeaways

A multi-region architecture is truly resilient only when **the backup region can serve business safely under assumed failure modes**. Design access flows, data, writer arbitration, identity, keys, firewalls, DNS, WAF, telemetry, capacity, and people together. Failover is a **conditional, evidence-backed operational procedure**, not just a DNS flip; failback is an independent decision requiring reconciliation and verification.
