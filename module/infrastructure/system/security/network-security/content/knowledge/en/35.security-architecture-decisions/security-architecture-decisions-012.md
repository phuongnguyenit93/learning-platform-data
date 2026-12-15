# Network Configuration Rollbackability — Designing Safe Retreat Paths for Security Architecture

Imagine an operations team updating a firewall to allow a payment service to access a database over TCP/5432. Post-deployment, valid traffic passes, yet a guest network zone suddenly reaches the database too. Operations hits **Rollback** in the policy manager and gets a “success” message. However, one firewall in the HA pair failed to sync; TCP sessions opened before rule revocation linger in the session table; and NAT configs were updated by another workflow after that snapshot. Unauthorized connections can persist even though the policy version looks reverted.

In another scenario, an engineer alters the default route on an edge router and loses management connectivity entirely. A config backup exists yet is reachable only over the very network path just broken. **Having a backup does not equal having rollbackability.**

**Network configuration rollbackability** is a design property demonstrating that an organization can **detect, decide, and return to an acceptable functional and security network state** after an unsatisfactory change, keeping **duration, disruption, data loss, and blast radius** within approved limits. The concept extends far beyond an “Undo/Revert” button in a configuration tool.

This lesson belongs to the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects segmentation, firewalls, routing, VPNs, IDS/IPS, DNS, connection authentication, cloud networking, Kubernetes, network telemetry, and incident response to build an architecture **safe to change and capable of recovery**.

> **Principle:** A rollback succeeds only when **configuration state and live runtime state** are verified to satisfy **business positive tests, security negative tests, operational health, and auditability**. Never equate “the old config loaded” with “all traffic and access rights returned to normal.”

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **backup, revert, rollback, roll-forward, failover, restore, and disaster recovery**.
2. Define **rollback target, recovery objective, blast radius, rollback trigger, preconditions, and verification gates** during architectural design.
3. Model differences across **desired/candidate/running/saved configs**, **RIB/FIB**, **connection state**, **NAT state**, and **business behavior**.
4. Evaluate **candidate + commit, commit-confirmed/timed revert, config checkpoints, versioned Git/IaC, device backups, and out-of-band rescue** mechanisms.
5. Analyze rollback across **firewalls/ACLs, NAT, BGP/OSPF/static routes, VPNs, DNS, HA, cloud routing/security groups, Kubernetes NetworkPolicy, and service mesh**.
6. Spot risks from **partial deployments, concurrent changes, policy drift, immutable artifacts, key rotations, TTLs/caches, session persistence, and distributed convergence**.
7. Design **canary, phased deployment, stop conditions, verification, and owned rollback runbooks**.
8. Build safe lab/staging rollback tests combining **positive and negative controls**, telemetry, and scoped fault injection.
9. Author an **Architecture Decision Record (ADR)** comparing options by risk, cost, and recoverability.
10. Measure **readiness, recovery reliability, rollback duration, and residual exposure** with clearly defined metrics.

## 2. Why Is Rollbackability an Architectural Decision?

In a simple network, toggling one rule back and forth may look sufficient. In enterprise networks, one small request triggers linked changes across:

- Ingress and egress firewall policies.
- Address/service objects, ACLs, groups, and application identities.
- SNAT/DNAT, NAT exemptions, and session tables.
- VRFs, route maps, static routes, BGP announcements, and FIB/hardware programming.
- DNS records/caches, certificate checks, VPN tunnels, and remote-access routes.
- Load balancers, cloud security groups/NACLs, peering, and gateways.
- CNI datapaths, Kubernetes NetworkPolicies, service mesh authz, and mTLS.
- Logging, monitoring, emergency exceptions, and HA synchronization.

**One device may roll back in a second while the full system takes far longer to reach an acceptable state.** Recoverability must be engineered at the **end-to-end service path** level, not one device in isolation.

### 2.1. Dependency Diagram

~~~mermaid
flowchart TD
    APP["Applications / users"] --> DNS["DNS / discovery"]
    APP --> IAM["Identity / TLS trust"]
    APP --> PATH["Actual network path"]
    PATH --> R["RIB / FIB / VRF / VPN"]
    PATH --> FW["Firewall policy & session table"]
    PATH --> NAT["SNAT / DNAT / mappings"]
    PATH --> CNI["Cloud / CNI / mesh controls"]
    FW --> HA["HA sync / control-plane state"]
    R --> HA
    GOV["Version, approval, rollback, OOB, evidence"] -.-> R
    GOV -.-> FW
    GOV -.-> NAT
    GOV -.-> CNI
    HEALTH["Business + security verification"] -.-> APP
~~~

Every arrow is a **dependency needing verification** on rollback. This model does not assume every vendor processes NAT, policy, and routing in the exact same order.

### 2.2. Security Value

Rollbackability does not serve availability alone. A change can:

- Accidentally expose Internet → database or management plane.
- Bypass IDS/IPS/WAF by shifting routes/traffic steering.
- Widen inter-tenant/inter-subnet access beyond design.
- Disable logging or steer flows onto unmonitored paths.
- Break remote-access permissions or mTLS identity boundaries.
- Delete or wrongly extend an emergency exception.

**Rolling back to restore defensive posture** matters just as much as restoring connectivity. If rolling back restores a weaker policy, choose a **safe rollback target** or **compensating control** instead of blindly restoring an old snapshot.

## 3. Terminology: Rollback Is Neither Restore nor Failover

| Term | Meaning | Pitfall to avoid |
|---|---|---|
| **Config backup** | Copy of configuration state at a point in time | File may be incomplete, stale, or unrestorable |
| **Checkpoint/snapshot** | Platform-saved state point for restoration | May exclude live sessions or peer devices |
| **Revert** | Undo a specific set of config edits | May fail to reverse all physical/external effects |
| **Rollback** | Return the system to an acceptable state after a flawed change | Often spans multiple steps and verification gates |
| **Roll-forward** | Deploy a new corrective edit instead of reverting | Requires separate risk review, approval, and tests |
| **Failover** | Shift traffic/role to backup node/path | Useless if the bad config synced across the HA cluster |
| **Restore** | Load data/config from a stored copy | Does not guarantee policy/routing effects converged |
| **Disaster recovery (DR)** | Recover when major infra/failure domains are lost | Usually requires whole-system alternate plans |
| **Compensating control** | Temporary mitigation when direct rollback is unsafe/blocked | Needs owner, expiration, and monitoring |
| **Last-known-good** | State verified at a past milestone | Not automatically safe for current threats/needs |

### 3.1. Target State Is Not Necessarily Byte-for-Byte Identical

If a valid security fix (Change B) landed after T0, and then Change A broke routing, **restoring snapshot T0** wipes out security fix B. The proper rollback **reverts the flawed portion of A** atop state containing B—not resetting everything back to T0.

~~~text
T0: baseline policy version P0
T1: Change B = patch admin privilege -> P1
T2: Change A = broken route -> P2
T3: Fault caused by A detected

Goal:
  Return to P1 + valid route, PRESERVING patch B.

Do NOT default to:
  Restoring P0 and accidentally reopening the old flaw.
~~~

### 3.2. Three State Layers to Inspect

1. **Configuration state:** rules, routes, objects, certificates, VRFs, BGP policies, IAM policies.
2. **Runtime state:** RIB/FIB, conntrack, NAT sessions, VPN/HA states, caches, controller convergence.
3. **Observed behavior:** application SLOs, reachability, denied paths, authentication, and telemetry.

An action may fix (1) while leaving (2) and (3) unrecovered. Rollback reports must state explicitly which layers were verified.

## 4. Defining a “Successful Rollback” via Invariants

### 4.1. Security and Business Invariants

Example Orders system:

~~~text
Business invariants:
  A1. Orders API reaches PostgreSQL TCP/5432.
  A2. DNS/IdP/telemetry/backup paths stay operational.
  A3. Service meets owner-defined latency/error criteria.

Security invariants:
  S1. Internet cannot connect directly to DB.
  S2. Guest/untrusted workloads cannot reach DB TCP/5432.
  S3. Management plane reachable only via bastion + proper AAA.
  S4. Traffic never bypasses mandatory security inspection.
  S5. Both IPv4 and IPv6 enforce matching policies.
  S6. All emergency exceptions have owners/expiry/audits.
~~~

Each invariant needs a **verification source, owner, and evidence**. A `curl 200` check cannot substitute for the remaining invariants.

### 4.2. Positive and Negative Gates

| Gate | Answers | Evidence |
|---|---|---|
| **Positive business** | Do permitted flows still operate? | App health, DB connections, DNS, transaction traces |
| **Negative security** | Are unentitled flows still denied? | Enforcement verdict + healthy target positive control |
| **Control-plane** | Are policies, routing adjacencies, and prefixes accurate? | Config IDs, RIB, BGP/OSPF state |
| **Data-plane** | Do real packets traverse right paths and NAT? | FIB, flow logs, NAT translations, packet counters |
| **Operational** | Are HA, monitoring, OOB, and capacity healthy? | Device health, syslog heartbeats, SLOs |
| **Forensic/audit** | Are changes and decisions traceable? | Change logs, approvals, integrity and timestamps |

**A timed-out negative test** does not prove firewall blocking: a down server, broken DNS, or blackholed route all time out too. Compare against a **positive control from an authorized source** and **enforcement-point decision logs**.

## 5. Rollback Objectives: Quantify Before Changing

No single threshold fits every system. Owners should lock targets by criticality:

| Objective | Contents | Good definition example |
|---|---|---|
| **Target rollback state** | Version/policy/behavior to restore | “P1 + route R7; retain mitigation M2” |
| **Max acceptable rollback duration** | From trigger to **verified recovered** | Bounded by business SLO |
| **Blast radius** | Assets/zones/tenants/regions impacted | One VRF/region first, not global |
| **Detection deadline** | When rollback triggers become visible | Tied to telemetry/review intervals |
| **Rollback execution owner** | Who executes and coordinates | Network lead + IC/approver |
| **Independent verification** | Who verifies security/business gates | SRE/app owner and security reviewer |
| **OOB viability** | Entry path if in-band networking breaks | Tested independent console/management |
| **Exception policy** | Compensating controls and expiry | Explicit owner/expiry/monitoring |

### 5.1. End-to-End Recovery Time

Mental model:

\[
T_{\text{verified rollback}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{execute}} +
T_{\text{converge}} +
T_{\text{validate}}
\]

Phases can overlap, and this is **not a formal SLA formula**. It reminds teams that a 2-second rollback command does not mean **routing convergence, HA sync, session recovery, and business verification** finished.

### 5.2. RTO/RPO Relate Yet Do Not Cover Everything

- **RTO (Recovery Time Objective)** tracks service restoration duration after disruption.
- **RPO (Recovery Point Objective)** tracks tolerable data loss, not ACL/routing accuracy directly.
- Network rollback adds **security exposure duration**, policy integrity, route propagation, and authenticated access checks.

For stateful apps, network rollbacks can trigger **retries, duplicate requests, or replication lag**; coordinate with app/database owners to protect integrity rather than altering payloads or DBs unilaterally.

## 6. Threat/Risk Model When Rollback Fails

### 6.1. Failure Tree

~~~mermaid
flowchart TD
    BAD["Rollback fails to reach safe state"] --> C["Config fails to revert properly"]
    BAD --> R["Runtime state unrecovered"]
    BAD --> V["Unable to verify"]
    C --> C1["Broken backup / stale snapshot"]
    C --> C2["Partial commit / concurrent edits"]
    C --> C3["Controller reapplies bad desired state"]
    R --> R1["RIB/FIB unconverged"]
    R --> R2["Stale NAT/sessions/caches"]
    R --> R3["HA nodes out of sync"]
    V --> V1["Missing sensors/clocks/source IDs"]
    V --> V2["Missing negative tests"]
    V --> V3["Management/OOB lost"]
~~~

### 6.2. Non-Obvious Traps

- **Backups exist yet secrets fail to restore** because they live off-device.
- **Candidate config reverts** yet session tables preserve prior permitted flows.
- **BGP policy reverts** yet peer route advertisements lag convergence.
- **Cloud API succeeds** yet regional route/SG updates propagate asynchronously.
- **Kubernetes policy reverts** yet CNI datapath drifts from a controller bug.
- **Old certificates** lost trust or were revoked; reverting TLS trust opens holes.
- **Old NAT pools** are unassigned or reassigned to new owners.
- **GitOps reconcilers** overwrite manual emergency fixes immediately.
- **Management routes** break with no OOB path to execute restores.
- **Restoring old snapshots** wipes newer legitimate emergency mitigations.

Rollback designs must cover all change-linked failure modes rather than assuming devices “support undo.”

## 7. Baseline Architecture: Versioning, Ownership, and Safe Checkpoints

### 7.1. Source of Truth Differs from Telemetry Source

| Component | Holds | Limitations |
|---|---|---|
| **Source of truth (Git/IaC/CMDB)** | Desired policy, topology, owners, dependencies | Can drift from running state |
| **Device config/version** | Candidate/running/committed/startup | Does not guarantee dataplane realization |
| **Controller state** | Resources/policies under reconciliation | Can reapply bad state or lag |
| **Network telemetry** | Forwarding/session/flow behavior | Can be sampled, missing vantage/identity |
| **Application telemetry** | Real user/business transactions | Does not prove network denies alone |
| **Audit trail** | Who changed what when per logs | Incomplete on collector outages/clock skew |

A version earns **last-known-good** status only when **appropriate security/business verification passed at that checkpoint**—not merely because a deploy succeeded.

### 7.2. What Belongs in a Checkpoint?

~~~yaml
# PSEUDO-CHECKPOINT: design metadata, NOT a real device manifest.
checkpointId: "NET-ARCH-LAB-012-C18"
environment: "approved-lab"
approvedBy: "change-authority"
capturedAtUtc: "2026-11-28T09:00:00Z"
components:
  - id: "edge-router-a"
    desiredVersion: "git-commit-reference"
    runningVersion: "device-checkpoint-reference"
    forwardStateDigest: "RIB/FIB reference, not exact restoration artifact"
  - id: "firewall-ha-pair"
    policyPackage: "verified-policy-version"
    haConfigSync: "verified"
  - id: "cloud-network"
    desiredVersion: "IaC module revision"
  - id: "kubernetes-network"
    desiredVersion: "GitOps/network-policy release"
securityInvariants:
  - "Untrusted zone cannot reach database"
businessInvariants:
  - "Orders API reaches approved database service"
recovery:
  oobOwner: "network-oncall"
  rollbackArtifact: "encrypted-versioned-backup"
  verificationPlan: "approved test-matrix"
evidence:
  repository: "restricted-evidence-vault"
  actualSha256Digests: "recorded-per-artifact"
limitations:
  - "Runtime sessions and external DNS caches are not part of checkpoint"
~~~

**This is a descriptive sample**, not an executable schema, and placeholder strings like `actualSha256Digests: recorded...` are not real digests. Compute real hashes from exact artifact bytes and restrict access.

### 7.3. Backup/Restoration Readiness

An adequate plan answers:

1. Does the backup capture **rule objects, NAT maps, route policies, identity refs, certs, and secret dependencies**, or only subsets?
2. Does it match active **OS/firmware/cluster modes/versions**?
3. How are keys/credentials rotated or revoked post-backup handled?
4. Is restore atomic or multi-step with partial-completion risks?
5. Are backups **encrypted under RBAC**, digest-verified, and audited?
6. Have restores been rehearsed in **lab/staging** rather than merely checking file existence?
7. Can restores run while **IdP, VPN, DNS, routing, or management nets are down**?

Never paste raw firewall/router backups into open tickets—they often hold passwords, PSKs, private keys, address maps, and infra internals.

## 8. Rollback Mechanisms: Common Architectural Options

### 8.1. Candidate Configurations and Commit Transactions

Some platforms support editing a **candidate configuration** prior to committing:

- Inspect diffs before policy hits live traffic.
- Validate syntax and constraints pre-apply.
- Store transaction/commit history to roll back by revision.
- Prevent intermediate half-edited states from exposing traffic.

Yet **candidate/commit is rarely an end-to-end atomic transaction**: multiple appliances, controllers, line cards, policy engines, and external systems may lag behind or diverge even after one commit reports success.

### 8.2. Commit-Confirmed or Timed Revert

Where supported, commits can carry an **auto-revert timer if unconfirmed within a bounded window**:

~~~mermaid
flowchart TD
    C["Reviewed candidate"] --> S["Commit with revert timer (if supported)"]
    S --> A["Check management/OOB"]
    A --> T["Business + security + dataplane tests"]
    T --> G{"Acceptance gates PASS?"}
    G -->|"Yes"| OK["Confirm commit within window"]
    G -->|"No / lost connectivity"| RB["Automatic/manual revert per platform"]
    RB --> V["Verify runtime, HA, routing, flows"]
    OK --> E["Archive version and evidence"]
~~~

**Important limitations:**

- Not every router/firewall/controller offers commit-confirmed.
- Timer and failover/reboot/HA-sync semantics vary across products and versions.
- Config revert **never undoes side effects**: BGP convergence, DNS caches, NAT sessions, revocations, external API calls.
- If operators **confirm too early**, timed revert fails to catch negative security defects spotted later.
- Commit-confirmed **never replaces out-of-band access**, backups, or validation.

Never assume a vendor-specific CLI sequence works universally. Read exact OS-version docs and practice in authorized labs first.

### 8.3. Snapshots and Restores

Snapshots work well when:

- The platform exports/imports complete components and versions cleanly.
- Change scope is self-contained with restorable dependencies.
- Integrity and restore compatibility can be verified.
- Recovery does not depend on the very service at risk of failing.

Stale snapshots, however, can **erase newer security patches** or valid secret rotations. Restores may require **targeted merges** rather than blind full overwrites.

### 8.4. Git Revert / IaC Rollback

Under infrastructure as code:

1. All desired-state changes live in version control.
2. Pull requests enforce peer review and policy checks.
3. Pipelines deploy approved versions, logging artifact IDs.
4. Rollbacks revert commits, redeploy prior versions, or ship corrective patches.
5. **Reconciliation** must drive runtime to the target state—not just update Git.

**Never equate `git revert` with network rollback.** Git edits only versioned source; devices and controllers can remain stale, broken, drifted, or offline.

### 8.5. Manual Rescue / Out-of-Band

For critical networks, keep a path **independent of the control path being changed**:

- Console servers, out-of-band management networks, or vetted remote hands.
- Protected, audited, scoped break-glass identities.
- Rehearsed local recovery artifacts and minimal step checklists.
- Secondary comms channel between change authority and implementer.
- Power/reboot/failover only when authorized; avoid actions wiping volatile evidence.

**OOB paths must be live-tested**, not merely listed as a console server row in an inventory.

### 8.6. When Rollback Is Unsafe: Roll-Forward or Compensating Controls

Sometimes reverting software/certs **reopens a patched vulnerability**, or old IP/NAT pools are gone. In those cases:

- **Roll-forward** with a reviewed, tested corrective configuration.
- Apply **temporary narrow denies/segmentation** to cap exposure during recovery.
- Never restore revoked or compromised secrets/trust bundles.
- Require incident authority, owner, expiration, and evidence for temporary mitigations.
- Track residual risk—never call an exposed service “fully safe” merely because health checks pass.

## 9. Designing Out-of-Band and Rescue Management Paths

### 9.1. The Lockout Problem

If an operator manages a router over the exact VPN/VRF/default route being edited, deployment can sever their own session. If one IdP, DNS, or firewall guards both production and rescue paths, **the rescue path shares the same fault**.

Sound OOB design examines:

| Layer | Question |
|---|---|
| **Connectivity** | Are console/management links independent of edited routes/ACLs? |
| **Identity** | If the primary IdP fails, is break-glass protected and audited? |
| **Power/location** | If primary site/circuits fail, do consoles/OOB keep power and reachability? |
| **Authorization** | Who may invoke, approve, and terminate rescue sessions? |
| **Recovery artifacts** | Are backups/versions/runbooks accessible while sites are offline? |
| **Testing** | Was OOB safely tested on schedule recently? |
| **Privacy** | Are admin credentials/logs protected without exposing management publicly? |

### 9.2. Never Turn Rescue Paths into Backdoors

An OOB path must never be public SSH without MFA, a shared common password, or an unmonitored account. Enforce **least privilege, credential vaulting, privileged session logging, break-glass reviews, and periodic tests/rotations**.

### 9.3. Failure-Domain Model

~~~mermaid
flowchart LR
    OP["Operator / change authority"] --> IN["In-band VPN / IdP / routing"]
    OP --> OOB["Independent OOB / break-glass"]
    IN --> EDGE["Edge router / firewall"]
    OOB --> EDGE
    EDGE --> PROD["Production services"]
    SAFE["Recovery artifacts & approvals"] -.-> OOB
~~~

**“Independence” is relative**; if OOB and in-band share a cloud account or physical conduit, document the common-mode failure. Cost and operational bounds belong in the ADR.

## 10. Firewall/ACL Rollback: Reverting Policy Is Not Enough, Sessions Matter

### 10.1. What Must Revert

| Factor | On config revert | Post-rollback verification |
|---|---|---|
| Rule order/actions | Returned to target revision | Effective match/deny/allow |
| Address/service objects | Can impact multiple policies | Dependencies and expanded scope |
| Zones/interfaces | Can shift with route/interface edits | Actual source/destination zones |
| User/dynamic tags | External sync sources may lag | Identity membership, tag resolution |
| Security profiles | Are IPS/App-ID/TLS checks still active? | Inspection paths and logs |
| Stateful sessions | Can **linger** after rule revert | Session lifecycle/revocation policies |
| NAT/route ties | Often separate edits | Pre/post-NAT 5-tuples, return paths |
| HA policy sync | Nodes may hold differing versions | Per-node applied config versions |

### 10.2. Statefulness and Already-Granted Access

Some firewalls let **existing established sessions** continue across rule changes; others re-evaluate or purge matching sessions. Vendor behavior varies widely.

When rolling back an **overly permissive allow**, always:

1. Verify the corrected rule is active on the real dataplane.
2. Inspect **existing sessions** opened during the exposed window.
3. Under approved procedures, decide whether risky active sessions must be terminated.
4. Never wipe the entire session table blindly and trigger a massive outage.
5. Positive control: legitimate flows stay healthy.
6. Negative control: unauthorized new flows and targeted stale sessions stay blocked.

**Blocking new connections does not prove pre-existing unauthorized connections were closed.**

### 10.3. Shadowing and Additivity

Reverting one narrow rule may still leave **another broad allow rule** permitting traffic. Reviewers must inspect effective policies considering:

- Platform firewall/ACL ordering and first-match/last-match semantics.
- Overlapping objects, dynamic groups, and profile attachments.
- Host/zone policies and cloud security groups acting as additive or distinct layers.
- Standard Kubernetes NetworkPolicy's **additive allow** model lacking priority-based explicit denies.

Never conclude access is closed simply because a rule named “temporary allow” was deleted.

## 11. NAT Rollback: Address Translations and Active Sessions

### 11.1. Why NAT Is Harder Than Reverting One Object

SNAT/DNAT/PAT affects:

- Allocated public IPs and inbound return routing.
- Connection mappings, source ports, port exhaustion, and session timers.
- Platform-specific firewall policy evaluation order (pre-NAT vs. post-NAT).
- VPN traffic selectors, NAT exemptions, and cloud egress.
- Partner allowlists tied to public source IPs.
- Log attribution linking source workloads to translated addresses.

Lab example:

~~~text
Before NAT:
  10.20.1.7:51123 -> 198.51.100.20:443
After SNAT:
  203.0.113.50:62010 -> 198.51.100.20:443

Rollback policy:
  Restore IP/pool rule?                     Possible
  Auto-restore active NAT mappings?         Uncertain
  Partner firewall allowlist updated?       Depends
  Established application sessions?         Depends
~~~

Addresses are documentation examples, not real operational targets.

### 11.2. When NAT Pools Change

Safe rollback requires:

1. Confirming old addresses/pools **remain owned and properly routed**.
2. Recording timestamps, mappings, and impacted active sessions.
3. Checking whether upstream firewalls or partner allowlists changed concurrently.
4. Estimating connection churn, retries, API idempotency, and app impact.
5. Verifying pre/post-NAT log attribution still correlates.
6. Testing IPv4 and IPv6/NAT64 where applicable.

**Never restore a public IP already released or reassigned to another tenant** simply because it sits in an old backup.

## 12. Routing Rollback: More Than Putting Prefixes Back

### 12.1. RIB, FIB, and Convergence

Routers hold **control-plane state** (neighbor sessions, routing protocols, RIB) and **data-plane state** (FIB/kernel/ASIC forwarding, ACL offload). After reverting routes/policies:

- BGP/OSPF need time to converge per topology and timers.
- Peers/upstreams may lag re-accepting advertisements.
- PBR/ECMP/VRFs can preserve unintended paths.
- ASIC/hardware route programming can diverge from control-plane state.
- Stateful firewalls can drop traffic if forward/return paths become asymmetric.
- Route leaks or default-route blackholes can linger.

### 12.2. BGP: What to Compare

| Element | Before/baseline | Post-rollback |
|---|---|---|
| Neighbor state | Exact peers/roles | Not just Established—verify reachability |
| Prefix import/export | Policy allowlists | No out-of-scope prefixes advertised/accepted |
| Route preference | Intended paths/communities | Active and backup paths match design |
| Default route | Exact path and VRF | Management/traffic not blackholed |
| RIB/FIB | Prefix present and installed | Real data-plane tests from representative sources |
| BFD/convergence | Expected health and timings | No abnormal route flapping |
| ISP/provider | Expected filtering/propagation | Confirmed if change touched upstreams |

**RPKI origin validation** curbs invalid prefix origins at the Internet edge where deployed, yet **does not validate full AS-paths** or replace route-policy rollback tests.

### 12.3. OSPF/IGP and Route Redistribution

When reverting cost, area, summary, or redistribution edits:

- Verify adjacencies and link-state databases.
- Check for prefix leaks across VRFs/areas.
- Check loops, blackholes, and failover paths.
- Ensure **return paths** cross valid stateful controls.
- Watch overload/route churn—never treat “OSPF Full” as proof of healthy apps.

### 12.4. Roll Back or Hold a Temporary Safe Route?

If the old route crossed a compromised firewall or dead circuit, reverting verbatim creates severe risk. Use an owner-approved **safe route alternative** preserving security inspection and testing—documenting it as a **roll-forward/compensating action**, never claiming “back to baseline.”

## 13. HA, Cluster, and Multi-Device Rollback

### 13.1. HA Does Not Mean “We Have a Spare Copy of the Good Config”

In active/standby firewall pairs, flawed policies **sync immediately to standby**. On failover, traffic hits **the exact same flawed policy**. Therefore:

- Check roles and health across all nodes.
- Understand vendor policy/config sync semantics.
- Store versions and backups **outside the cluster**.
- Document session/state sync behavior, especially when rolling back denies.
- Avoid forcing production failovers outside maintenance windows and safety reviews.

Some platforms only support **cluster-wide atomic policy pushes**, preventing single-node canaries; compensate with deeper preflight validation and independent timed recovery/OOB.

### 13.2. Multi-Device Partial Commit

Suppose a distributed rollout hits:

~~~text
Change A:
  Router R1: update route        APPLIED
  Firewall F1: allow new flow    APPLIED
  Firewall F2: deny old flow     FAILED
  Cloud Gateway G1: NAT update   PENDING
~~~

This is **partial success**; the network sits stranded between two designs, potentially **opening an abnormal path or creating a blackhole**.

Sound architectures enforce:

1. Reviewed **dependency graphs** and rollout ordering.
2. Per-device/region **transaction/version tracking**.
3. **Idempotent operations**, bounded retries, and state checks before re-applying.
4. Failure-step recovery via subset rollback or roll-forward.
5. Security gating between steps so broad temporary allows never linger.
6. Rollout halt switches and preserved telemetry if control planes lose contact.

### 13.3. Not Every Platform Has Distributed Transactions

“Two-phase commit” or atomic commits exist only in specific controllers/resource types. **Never assume** firewalls, clouds, Kubernetes, and network OSes share **cross-vendor atomic transactions**. Without atomicity:

- Break rollouts into **verifiable phases**.
- Order steps to **avoid new security exposures** where possible.
- Accept brief availability dips only with owner sign-off and plans.
- Track per-device state and **reconcile after faults**.

### 13.4. Example Migration Ordering

~~~mermaid
flowchart TD
    B["Baseline + backup + OOB"] --> P["Provision new safe path (closed by default)"]
    P --> V["Validate path without broadening privilege"]
    V --> S["Steer canary traffic with auth/policy intact"]
    S --> G{"Business + security gates?"}
    G -->|"PASS"| W["Expand waves then decommission old"]
    G -->|"FAIL"| X["Stop, revert steer, validate old path"]
    X --> R["Reconcile all device/controller versions"]
    W --> A["Audit final desired/effective state"]
~~~

Across many infrastructures, **provision first, steer second, decommission last** cuts risk. Yet if the old path holds severe exposure or expiring leases, adapt order to incident risk assessment.

## 14. Cloud Networking: Rolling Back Across Multiple Control Planes

### 14.1. Commonly Involved Resources

| Component | Change | Rollback nuance |
|---|---|---|
| **Security groups / NSGs** | Interface/workload ingress/egress | Multiple attachments, statefulness, policy semantics |
| **Network ACLs** | Subnet rules, stateless on some clouds | Return traffic and ephemeral ports |
| **Route tables** | VPC/VNet routes/next hops/peering | Per-subnet associations, convergence |
| **NAT gateways / public IPs** | Source translation and outbound identity | Allocated IPs/ports, partner allowlists |
| **Transit/peering gateways** | Inter-network/tenant links | Route propagation and shared blast radius |
| **Private endpoints** | Private routing/DNS replacing public | Split DNS, service identity, ownership |
| **LB/WAF/CDN** | Entry points, backends, inspection | Origin bypass, caching/connection draining |
| **Cloud firewall services** | Centralized effective policies | Multi-region propagation and precedence |
| **IAM/API roles** | Who alters network controls | Break-glass, scoped automation, auditing |

### 14.2. Eventual Consistency and Applied State

A cloud API returning success may only acknowledge receipt; propagation to network dataplanes or regions takes time. Rollbacks must:

- Record **request IDs, resource IDs, and desired-state versions**.
- Read back **effective attachments/routes/policies**, not just API HTTP status.
- Test flows from **representative subnets/regions/tenants**.
- Measure propagation and cloud audit/flow logs, accounting for ingest lag.
- Track **new vs. existing connection semantics** per resource type.

Never hardcode a “default 30-second convergence” across cloud vendors; verify against platform docs and empirical testing.

### 14.3. Never Roll Back Revoked Identities or Reassigned Resources

Rolling back an old stack might attempt recreating:

- Public IPs already released/reassigned.
- Revoked IAM roles or service account credentials.
- Expired certificates or compromised private keys.
- Disallowed private endpoints/peering links.

In such cases, verbatim rollback is **impossible or unsafe**; switch to pre-architected recovery targets.

## 15. Kubernetes and CNI: `git revert` Does Not Prove the Dataplane

### 15.1. Which Objects Shape Network Paths?

In Kubernetes/network security:

- **NetworkPolicies** select Pods and define standard allowed ingress/egress.
- **Services/EndpointSlices** select backends; service routing can shift.
- **Ingress/Gateway/mesh proxies** control TLS termination/HTTP routes.
- **CNI/dataplanes** enforce flows via iptables/nftables/eBPF.
- **Cloud LBs/SGs/NACLs/routes** remain separate layers outside Pod policies.
- **HostNetwork/node traffic** and multi-NIC pods carry distinct semantics.

**Rolling back a NetworkPolicy manifest** is just step one; verify CNI enforcement across nodes/Pod identities, and remember other policies can **additively permit the same Pod**.

### 15.2. Standard Kubernetes NetworkPolicy Lacks Priority Explicit Denies

Standard NetworkPolicy semantics:

- A Pod is isolated in ingress/egress once applicable policies select it.
- Permitted policy flows **union additively**.
- Standard NetworkPolicy APIs lack explicit deny rules/priorities; CNI extensions may differ.

When rolling back a broad allow policy, enumerate **every policy selecting the Pod**, including selectors/namespace labels and flow verdicts. Deleting one YAML file accomplishes nothing if another allow-all policy remains.

### 15.3. GitOps/Controller Drift

A classic failure:

~~~text
Git desired state:            Version K7 (new safe policy)
Cluster actual state:         Version K6 (old policy still active)
Human emergency patch:        Version K6a (temporary deny)
GitOps auto reconcile:        Re-applies K7 or K6 depending on commits

Without controller coordination:
  Manual rollbacks get overwritten.
~~~

Architectural fix: **single source of truth with an emergency-override workflow**, owner/controller visibility, revision pinning, properly authorized rollout pause/unpause, and subsequent reconciliation. Never leave GitOps controllers disabled indefinitely; build governed exception paths.

### 15.4. Rolling Back CNI Upgrades Differs from Policy Rollbacks

If a change includes a **CNI binary/datapath upgrade**, reverting a NetworkPolicy YAML will not fix kernel/eBPF map/iptables bugs. Evaluate:

- Compatibility across CNI version, Kubernetes/OS/kernel, and node pools.
- Node-group/canary rollouts and safe node draining/rollback.
- Workload rescheduling, IPAM addressing, DNS/Service routing.
- Preserving reachability for control-plane/etcd/observability.
- Positive/negative tests across **distinct nodes**, including IPv4/IPv6 where used.

Never tweak privileged Pods, kernel parameters, or raw dataplane state directly in production without approved runbooks and authority.

## 16. Service Mesh, mTLS, and Policy Rollback

### 16.1. Common Layers

A flow may traverse:

~~~mermaid
flowchart LR
    C["Client workload"] --> NC["CNI / node policy"]
    NC --> SP["Sidecar / ambient proxy"]
    SP --> GW["Mesh ingress/egress gateway"]
    GW --> SV["Server workload"]
    AUTH["mTLS trust / workload identity / authorization"] -.-> SP
    AUTH -.-> GW
    CFG["Service mesh control plane"] -.-> SP
    CFG -.-> GW
~~~

Rollbacks can affect:

- DestinationRules/traffic policies, retries, circuit breakers, outlier detection.
- mTLS modes/peer authentication and certificate distribution.
- Authorization policies by workload identity/namespace/trust domain.
- Egress gateways and service routing.
- Trust bundles/CA rotations and key material.

### 16.2. Why mTLS Rollback Requires Caution

If a CA/certificate was **revoked or suspected compromised**, rolling back trust stores to “get connections working again” **restores trust in unsafe credentials**. Coordinate with PKI/IAM:

1. Inspect root/intermediate/leaf trust and credential lifecycles.
2. Verify permitted service identities, not merely TLS handshakes.
3. Plan clean trust transitions and remaining cert validity.
4. Avoid blanket `PERMISSIVE` modes or stripping authorization just to silence errors.
5. Test handshakes and policies from both trusted and untrusted workloads.

**Healthy TLS connectivity never replaces application authorization.** Mesh mTLS authenticates peer workloads without granting business-layer data rights.

### 16.3. “Rolling Back Traffic Splits” and Retries

Canary splits in meshes/gateways can shift weight back to old upstreams, yet:

- Connection pooling/HTTP2/QUIC keeps reusing established connections.
- Retries/timeouts/circuit breaking can amplify load.
- Sticky sessions keep routing subsets to the new backend.
- Origin/DB schemas may already have migrated incompatibly with older code.

**Network rollbacks cannot replace application rollbacks** once dependencies evolve incompatibly.

## 17. DNS Rollback: TTLs, Caches, and Split-Horizon

### 17.1. DNS Has No “Flush Every Client Cache” Button

Reverting an A/AAAA/CNAME/SRV/HTTPS record fixes authoritative DNS, yet:

- Recursive resolvers cache old records until TTL expires.
- Applications/browsers/OSes maintain local DNS caches.
- CDNs may serve geo/weighted views differing by region.
- DNS64/NAT64 and split-horizon return network-specific endpoints.
- Negative caching (NXDOMAIN/NODATA) can delay recovery.

### 17.2. DNS Rollback Needs Its Own Plan

| Step | Goal |
|---|---|
| Snapshot zones and current TTLs | Know records, alias chains, and versions |
| Verify authoritative DNS permissions | Avoid editing wrong account/zone |
| Estimate TTL/cache windows | Forecast propagation and residual requests |
| Consider running old/new backends concurrently | Cut failures while clients hold stale IPs |
| Query from multiple resolvers/views | Avoid assuming global state from one lookup |
| Verify app/certificate identity | Right IP fails if TLS/SNI mismatches |
| Log historical answers and edits | Preserve provenance for postmortems |

**Never execute DNS cutovers blind to HTTPS/SVCB/AAAA records and TLS cert coverage**, as some clients may stick to alternate addresses/certificates.

### 17.3. Split-Horizon Example

~~~text
Internal view:
  db.example.test -> 10.30.8.15
External view:
  db.example.test -> NXDOMAIN

If an external/public zone mistakenly rolls back to:
  db.example.test -> 203.0.113.22

it can expose endpoints or open unintended access paths.
Never test solely from an internal resolver.
~~~

## 18. VPN / Remote-Access Rollback

### 18.1. Related States

- IKE/IPsec phase states, proposals, rekey/session lifetimes.
- Peer identities/certs/PSKs and cryptographic policies.
- Traffic selectors, route-based tunnels, split/full tunnels.
- AAA/MFA/ZTNA policies, device posture, active sessions.
- DNS resolvers/routes pushed to clients.
- NAT-T, MTU/MSS, DPD, return routing paths.

### 18.2. Risk of Severing Your Own Investigation Access

If an operator administers systems over the exact VPN being rolled back, their session can drop mid-fix. Maintain **independent OOB/bastions**, valid emergency rights, and guaranteed return paths.

### 18.3. Rollback Must Not Re-Authorize Bad Credentials

If the latest change **revoked a compromised account**, never restore a full old policy/version that reactivates it. Pick a safe target keeping revocations intact and test **active sessions**, not just new logins.

### 18.4. Test Both Directions

| Positive | Negative |
|---|---|
| Entitled user reaches exact app | Disabled/revoked account has zero access |
| DNS/split tunnel follows policy | Unapproved subnets stay unreachable |
| mTLS/IdP trust valid | Weak TLS/old VPN credentials rejected |
| Session monitoring active | Direct management bypasses blocked |

## 19. Multi-Component Rollback Order: Design from the Dependency Graph

No single sequence fits every network. Derive order from:

- **Current network paths** (forward/return, NAT, VRF).
- **Enforcement layers** (firewalls, security groups, CNI, mesh, WAF).
- **Identity/trust** (PKI, VPN, IdP, certs).
- **Concurrently changed systems** (DNS, load balancers, services).
- **Transient risks** across intermediate states.

### 19.1. Pre-Rollback Dependency Graph

Example:

~~~mermaid
flowchart TD
    S["Restore safe source identity"] --> P["Restore minimal firewall policy"]
    P --> NAT["Confirm NAT and return path"]
    NAT --> RT["Revert route steering if needed"]
    RT --> LB["Re-enable canary service flow"]
    LB --> V["Business + security validation"]
    C["DNS / TLS compatibility"] -.-> LB
    H["OOB / HA / telemetry"] -.-> P
    H -.-> RT
~~~

Illustrative only. If the old route bypassed a firewall or identity sources were compromised, re-order per **risk assessment**. Recovery order is never blindly “router before firewall” or vice versa.

### 19.2. Safety in Intermediate States

A common anti-pattern:

1. Open firewall allow-all to “ensure the network path.”
2. Restore routing.
3. Re-close policy at the end.

If step 2 stalls or fails, allow-all lingers exposed. Instead, apply **minimal pre-approved policies from the start**, verify canary flows before steering traffic, and enforce timeouts/expirations on waivers where feasible.

### 19.3. Rollback Plan as a State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> RollingOut: approval + prechecks
    RollingOut --> Validating: changes applied
    RollingOut --> RollbackDecision: deployment error
    Validating --> Stable: all gates PASS
    Validating --> RollbackDecision: security/business gate fails
    RollbackDecision --> Reverting: safe previous state exists
    RollbackDecision --> Compensating: previous state unsafe/unavailable
    Reverting --> VerifyingRecovery: revert applied
    Compensating --> VerifyingRecovery: mitigation applied
    VerifyingRecovery --> Stable: security and business gates PASS
    VerifyingRecovery --> IncidentResponse: recovery fails or active harm
    IncidentResponse --> VerifyingRecovery: coordinated remediation
    Stable --> [*]
~~~

**Every transition needs an owner.** Without verified runtime state, never mark “completed” just because rollback was clicked.

## 20. Canary, Staged Rollouts, and Shrinking Blast Radius

### 20.1. Canary Is a Risk-Partitioning Decision

Canary units may scope by:

| Canary unit | Suited for | Limits |
|---|---|---|
| **One lab/staging device** | Checking syntax/candidate/versions | Does not replicate full production traffic |
| **One subnet/VRF** | Segmentation, route policies | Shared objects/routes can still leak network-wide |
| **One site/region** | Cloud/hybrid rollouts | Cross-region dependencies and data flows |
| **One source identity/group** | Firewall allowlists, access policies | NAT/identity tags can shift dynamically |
| **One narrow prefix** | Controlled BGP steering | Route exports/aggregation can spread widely |
| **One node pool** | CNI/cluster networking updates | Pod rescheduling affects other nodes |
| **One app or request cohort** | LB/mesh routing | Shared state, session stickiness |

### 20.2. Gates Allowing Wave Expansion

Before expanding to more scopes:

1. **Exact desired/effective version** on canary, zero drift.
2. Both **business positive** and **security negative** tests pass.
3. RIB/FIB, NAT, connection states, HA, and route failover are healthy.
4. Log pipelines/IDS/IPS/WAF and time sync show full coverage.
5. Error/latency/packet-drop metrics stay inside approved gates.
6. **Rollback windows and OOB paths** remain viable for the next wave.
7. Accountable human sign-off or pre-approved automated policy gates clear.

### 20.3. When You Cannot Canary

A single default route at a shared edge or a global trust-bundle swap cannot easily split. Compensate with:

- **Dry-runs/policy simulations** against known traffic matrices.
- Rollback rehearsals in version-matched labs.
- Maintenance windows with zero overlapping changes.
- Independent **timed rollback/OOB/consoles**.
- Real-time monitoring of SLOs and security controls.
- Recording unverifiable residual risks in ADRs/approver sign-offs.

**Never claim a canary** if the change still mutates the whole network at once.

## 21. Designing Rollback Triggers and Stop Conditions

### 21.1. Triggers Must Be Measurable

| Trigger | Observation | Response |
|---|---|---|
| **Unauthorized path opened** | Untrusted segment reaches DB | Halt rollout, revert/contain under incident authority |
| **Management path lost** | SSH/API to appliance unreachable | OOB/timed revert; send zero blind commands |
| **BGP prefix leak** | Prefix outside export policy advertised | Withdraw/revert per routing runbook |
| **Route blackhole/loop** | FIB mismatch, packet drops, app timeouts | Halt steering/rollback path |
| **Security inspection bypass** | Flows take path missing required sensors | Revert routing/policy or place compensating controls |
| **TLS identity failure** | Hostname/chain/mTLS rejects spike | Revert to trusted service path; never disable verification |
| **NAT pool exhaustion** | New connections fail, high port usage | Revert translation plan if old pool stays valid |
| **HA node drift** | Configs/roles out of sync | Stop expansion, restore cluster integrity |
| **App SLO regression** | Error budget breached past owner thresholds | Rollback/canary stop |
| **Telemetry blind spot** | SIEM/flow collectors stop ingesting | Block security acceptance sign-off |
| **Out-of-scope effect** | Unrelated tenant/subnet reachability shifts | Stop and assess blast radius |
| **Loss of emergency stop** | Operator loses contact with owner/safety lead | Halt deployment per runbook |

**Quantitative thresholds** must be set upfront by service/security owners—never invent generic latency/loss figures across all systems.

### 21.2. Security Triggers Can Override Healthy SLOs

If apps return green 200s while Internet→DB opens unintentionally, never mark the change “successful.” Trigger containment/rollback under delegated authority despite rosy business charts.

Conversely, if firewall logs show valid denies while business apps fail due to an unrelated DNS outage, reverting firewalls **will not fix the outage**. Correlate evidence rather than blindly hitting rollback on every alert.

### 21.3. Emergency Authority and Pause

Runbooks must separate:

- **Pause rollout:** halt subsequent waves, hold state for triage.
- **Rollback/revert:** execute changes to restore safe state.
- **Contain:** stop active harm via narrow controls while root cause is unknown.
- **Escalate to incident:** engage SOC/NOC/SRE/IAM/Legal on active breaches or data impact.

No single “rollback button” replaces judgment balancing **security, safety, data integrity, and business continuity**.

## 22. Sample Procedure: Rollback Inside a Change Window

### 22.1. Preflight

- Confirm asset IDs, topology, firmware/versions, owners, and environment.
- Capture **verified checkpoints**, Git/commit IDs, and RIB/FIB/HA/NAT snapshots.
- Verify **OOB and backups** with named accountable responders.
- Baseline SLOs, security denies, and cloud/CNI flow coverage.
- Review dependency graphs and concurrent changes.
- Stage **rollback targets**, trigger thresholds, and change windows.
- Clarify **who executes and who signs off on security/business gates**.

### 22.2. Controlled Deployment

~~~text
T0:    Approved change starts
T+1:   Apply candidate / canary / scoped route/policy
T+2:   Check in-band & OOB management
T+4:   Check device/config applied versions, HA sync
T+6:   Check business positive tests
T+8:   Check security negative tests
T+10:  Monitor convergence, sessions, DNS/TLS dependencies
T+12:  Decision: confirm, expand, pause, revert, or compensate
T+20:  Reconcile versions, audit evidence, ongoing monitoring

Timestamps are LAB EXAMPLES ONLY, not SLAs or universal
commit-confirmed timers across vendors.
~~~

### 22.3. When a Trigger Fires

1. Log **signal time/source**, scope, owner, and live applied state.
2. Notify change authority/IC and freeze further rollout waves.
3. Assess **is rollback safe?** considering newer security fixes, secrets/certs, shared states, and resource ownership.
4. Pick **targeted revert**, roll-forward, or approved compensating controls.
5. Use OOB/timed revert if needed—never issue blind commands.
6. Record per-component applied/reverted versions and state convergence.
7. Run **positive/negative tests**, verify established sessions, HA/routing/NAT/telemetry.
8. Close only once verification and ownership sign-offs complete.

### 22.4. When Rollback Itself Fails

Never:

- Wipe all firewall/session tables without impact assessment.
- Revert entire Git repos and erase unrelated security fixes.
- Disable IDS/IPS or TLS verification to force green health checks.
- Loop apply/revert commands endlessly when control planes reject updates.
- Purge logs/PCAPs “to clean up.”

Instead, escalate to **incident response**, preserve evidence, pinpoint the last verified safe state, and execute a **recovery path under delegated authority**.

## 23. Lab Rollback Testing: Two Controlled Scenarios

### 23.1. Lab Topology

~~~mermaid
flowchart LR
    A["Allowed client A"] --> FW["Lab firewall"]
    U["Untrusted client U"] --> FW
    FW --> R["Lab router"]
    R --> D["Lab DB service TCP/5432"]
    O["OOB admin / backup"] -.-> FW
    O -.-> R
    SIEM["Lab logs + flow sensor"] -.-> FW
    SIEM -.-> R
~~~

**Labs must be org-owned or explicitly authorized.** Never induce production route outages or probe third-party/public targets outside authority.

### 23.2. Test A — Reverting an Overbroad Firewall Allow

1. Baseline: A→D TCP/5432 ALLOW, U→D TCP/5432 DENY.
2. In **lab**, stage a candidate edit unintentionally allowing U.
3. Pre-confirm verification catches the negative test failing.
4. Trigger revert via lab platform mechanism.
5. Read back effective policy; test **new connections** from A/U.
6. If established sessions opened during the exposed window, inspect handling per vendor semantics.
7. Audit logs/HA nodes to confirm no residual allow path persists.

**PASS** when A connects legitimately, U blocks at the exact enforcement point, and no unauthorized sessions survive per approved rules. “Old policy version displayed” is **insufficient**.

### 23.3. Test B — Reverting a Route Change That Cut Management Access

1. Baseline: admin manages router over test path; OOB works independently.
2. Lab stages a candidate route severing in-band management under an approved safe plan.
3. Verify in-band times out while OOB connects cleanly.
4. Trigger lab-tested timed revert/console restore.
5. Verify RIB/FIB, return paths, apps, and security inspection.
6. Log convergence time, recovery duration, and impacted sessions.

**PASS** when OOB holds and all acceptance gates recover. Never inject this fault on production routers without dedicated safety design and sign-off.

### 23.4. Synthetic Checks When Outages Are Prohibited

Validate readiness safely via:

- Staging **hypothetical flawed config diffs** through semantic policy linters/simulators.
- Running **containerized/emulated routers or virtual labs** matching production features.
- Replaying synthetic firewall/flow logs to test rules/alerts/rollback triggers.
- Tabletop drills on OOB loss and concurrent edits.
- Testing backup restores in staging without forcing live production failovers.

Synthetic checks validate **logic and procedures**, not full hardware/data-plane parity. Reports must separate live experiments from tabletop exercises.

## 24. Layered Rollbackability Test Matrix

These cases form a **selectable template**, not mandatory on every minor edit. Each case needs an owner, scope, expected outcome, evidence pointer, and preconditions.

| ID | Test | Expected result | Evidence |
|---|---|---|---|
| P01 | Device backup stored | Right version, hash, read ACL | Backup register |
| N01 | Backup missing secret dependency | Preflight flags insufficient for restore | Restore drill report |
| P02 | OOB management via independent path | Accessible under RBAC and audited | Console login audit |
| N02 | In-band route lost in lab | Timed revert/OOB succeeds | Management/rollback timeline |
| P03 | Vendor commit-confirmed simulated | Unconfirmed edit reverts as expected | Commit history |
| N03 | Timer expires while external state lingers | Not prematurely marked recovered | Flow/RIB/app checks |
| P04 | Narrow A→DB policy restored | A allowed | Firewall verdict + DB health |
| N04 | Untrusted U→DB post-rollback | Denied by exact rule | Deny log + positive control |
| P05 | Old established allow sessions | Evaluated/revoked per policy | Session inspection |
| N06 | Overlapping rule keeps allowing after revert | Effective policy gap caught | Policy evaluation |
| P05 (NAT) | Old NAT pool remains valid | Translation/reachability intact | NAT allocation/logs |
| N07 | Old public IP reassigned | Unsafe rollback target rejected | Resource ownership |
| P06 | BGP import/export restored | Exact prefixes, zero leaks | RIB/advertised routes |
| N08 | RIB matches yet FIB wrong | Withhold sign-off | Data-plane probes |
| N09 | Return path splits across stateful firewall | Asymmetry caught | Bidirectional flow logs |
| P07 | Valid VPN user reaches app | Allowed per entitlements | VPN/IdP/app logs |
| N10 | Revoked VPN credential post-rollback | Remains denied | Active-session revocation test |
| P08 | DNS rollback returns per-view records | Resolver/app tests PASS | DNS logs/answers |
| N11 | DNS cache holds stale answers | Overlap/monitoring plan handles | Multi-resolver/app views |
| P09 | HA pair holds consistent version | Configs/roles/health aligned | Per-node evidence |
| N12 | HA standby synced bad policy | Failover never substitutes for rollback | HA sync/snapshots |
| P10 | Cloud SG/route applied version | Dataplane matches region | Cloud audit/flow logs |
| N13 | API succeeds before propagation finishes | Gated; withhold sign-off | Effective state/readbacks |
| P11 | K8s NetworkPolicy reverted | Trusted flow ALLOWED | CNI verdict |
| N14 | Another allow policy keeps path open | Additive union caught | All policies + negative probe |
| N15 | GitOps overwrites manual emergency rollback | Drift/reconciliation conflict caught | Controller audit |
| P12 | Service mesh mTLS trusted peers | Handshake and auth PASS | Proxy/app logs |
| N16 | Compromised old CA restored | Insecure trust restoration blocked | PKI policy check |
| P13 | Canary rollout rolled back | Old safe path restored | SLO/flow/path evidence |
| N17 | Route steering reverted yet sticky sessions linger | Residual state logged/monitored | LB/session logs |
| P14 | Multi-device edits fully reverted | Versions and dataplane converge | Per-component audit |
| N18 | Partial rollback on one firewall | Hold open; escalate/reconcile | Cross-device diff |
| N19 | Concurrent Change B wiped by snapshot | Blind full restore rejected | Git/change graph |
| P15 | Negative test inside monitoring window | Unauthorized path blocked | Policy verdict |
| N20 | DB down causes U timeout | Never marked PASS deny | Healthy DB control |
| N21 | IPv4 PASS while IPv6 bypasses | Gap caught | Dual-stack probes/logs |
| N22 | Inspection path bypassed | Rollback sign-off blocked | Sensor path validation |
| P16 | Evidence timestamps carry timezone | Accurate timeline correlation | UTC/raw offsets |
| N23 | SIEM stops ingesting post-rollback | Security audit gate fails | Collector heartbeat |
| P17 | Emergency exception expires | Reviewed/removed per policy | TTL/audit |
| N24 | Rollback exposes management plane | Trigger containment/stop | Independent access test |
| P18 | Post-rollback service SLO | Owner confirms recovery | Health dashboards |
| N25 | Traffic hits out-of-scope tenant | Halt and assess blast radius | Scope/tenant flow audit |
| N26 | “Success” based solely on CLI exit code | Gate fails without runtime validation | Test/gate status |

**44 scenarios in matrix** (note: P05 appears twice for NAT and firewall checks in the source numbering): positive cases (P01–P18) and negative cases (N01–N26). Scenarios must be **selected and scoped** to products and risks—never break production solely to check off a row.

### 24.1. Never Judge Rollback from One Signal

Example: firewall policy rolls back and client U hits a TCP timeout:

- Does U truly have a route to the DB?
- Is the DB listening/healthy, and can client A connect?
- Did the firewall actually receive and **deny** packets, or did an upstream router blackhole them?
- Does U have an alternate IPv6/VPN/peering path?
- Were sessions already established before rollback?

Only when evidence answers every relevant question can you confirm **security invariants** are restored.

## 25. ADR — Recording the Choice of Rollback Mechanism

An **Architecture Decision Record (ADR)** must clarify **context, options, criteria, consequences, and verification**—never just “use tool X because the team knows it.”

### 25.1. Complete ADR Template

~~~markdown
# ADR-NET-012: Rollback Strategy for Edge Firewalls and Routers

## Status
Proposed / Accepted / Superseded

## Context
- Production runs 2 edge routers, an HA firewall pair, private routes,
  and controller-deployed policies.
- Route/PBR edits can sever in-band management paths.
- All changes must preserve permitted business flows while maintaining
  denies from guest/Internet -> DB.
- Cloud/Kubernetes dependencies exist with no shared atomic commit.

## Decision Drivers
- Security invariants, blast radius, verified recovery time.
- OOB availability and independent access.
- Per-device/version traceability, HA consistency.
- Partial failure handling, concurrent changes.
- Operating cost, operator training, vendor/version support.

## Options
A. Manual config backups + command-by-command revert.
B. Native candidate/commit-confirmed + independent OOB.
C. Versioned IaC/GitOps + staged rollouts + policy tests + OOB.
D. Cluster-wide full snapshot restore.

## Decision
Adopt B + C where verified supported by devices,
with A as lab-tested recovery fallback and OOB.
Reject D as default due to risk of erasing newer valid changes.

## Consequences
Pros: auditability, clear rollback triggers, staged verification.
Cons: added complexity and pipeline/OOB upkeep;
      requires drills and per-device effective-state checks.

## Failure Modes and Residual Risk
- HA sync faults; controllers reapplying desired state.
- Existing sessions and route convergence do not revert instantly.
- DNS caches and external partner NAT allowlists.

## Verification
- Staging restore drills; lab loss-of-inband tests.
- Critical business positive and security negative controls.
- Cloud/Kubernetes path and HA version verification.

## Owners / Date / Review Trigger
Architect, SOC, NOC, SRE, security approver.
Review on vendor/firmware shifts, topology edits, or incidents.
~~~

This is a **hypothetical Markdown template**, not an approved decision in any organization.

### 25.2. Comparing Options by Criteria

| Criterion | Manual revert | Native commit-confirmed | Versioned IaC + gated rollout | Snapshot restore |
|---|---|---|---|---|
| **Auditability** | Depends on discipline/logs | Platform commit history | High if repo/pipeline protected | Platform snapshot history |
| **In-band link loss** | Needs OOB/manual access | Auto-reverts after timeout | Still needs OOB if control path breaks | Needs recovery channel |
| **Multi-device consistency** | Hard across many appliances | Rarely atomic cross-device | Needs orchestration/per-node state | Can overwrite linked dependencies |
| **Semantic policy tests** | Usually external to tool | Must supplement | Easy to gate in pipeline | Must supplement |
| **Concurrent changes** | Prone to wrong-edit reverts | Platform-specific conflicts | Clearer Git diff/rebase/reconcile | Risks erasing newer edits |
| **Data-plane/session state** | Not handled automatically | Not handled automatically | Not handled automatically | Not handled automatically |
| **Execution speed** | Depends on staff | Fast where supported | Fast with mature pipelines | Fast yet high risk |
| **Operational cost** | Training/on-call | Vendor feature/training | CI/CD, policy models, controllers | Storage/restore drills |
| **Portability** | Vendor-specific CLI | Vendor-dependent | IaC abstractions still vendor-tied | Snapshots vendor/version-bound |
| **Security recovery evidence** | Must build separately | Config history exists | Can bind test artifacts | Requires post-restore verification |

**No single winner fits all environments.** At critical edges, mechanisms **complement one another**: vendor features prevent local syntax lockouts, GitOps brings reviews/audits, OOB rescues broken admin networks, and runtime tests prove actual state.

### 25.3. Scoring Is Only an Aid

You can score options on **security recovery**, **operational reliability**, **time to verify**, **multi-system coordination**, and **cost**. Yet any option failing the minimum mandate **“recoverable when in-band management drops”** must be rejected regardless of high total score.

Separate:

- **Non-negotiable safety gates:** never restore compromised credentials, require authorization, enforce security tests, keep management rescue viable.
- **Weighted trade-offs:** cost, speed, existing tooling, maintainability.
- **Known residual risks:** drift, external dependencies, session lifecycles.

## 26. Rollback Architecture Maturity Levels

| Level | Characteristics | Remaining risks | Next improvement |
|---|---|---|---|
| **0 — Ad hoc** | Operators recall inverse commands; irregular backups | Wrong reverts, unknown live state | Inventory, versioned backups |
| **1 — Documented** | Change tickets and rollback steps have owners | Untested restores | Restore drills, OOB tests |
| **2 — Repeatable** | Checkpoints, consistent approvals, pre/post checks | Weak dependency coverage | Policy simulation, canaries |
| **3 — Controlled** | Candidate/commits, semantic reviews, gates | Multi-device and runtime gaps | Per-component reconciliation, state tests |
| **4 — Resilient** | OOB, rollback orchestration, evidence-rich monitoring, drills | External/common-mode faults | Chaos/tabletops, continuous risk reviews |

This is an **educational maturity rubric**, not a formal certification score. One organization may sit at different levels across network zones.

### 26.1. Readiness Self-Check Questions

1. Do you know **which config is live** on every router/firewall/node?
2. Are desired-state snapshots **hashed and access-controlled**?
3. Can you recover if primary routes/AAA/VPN fail?
4. Can you revert **one change** without wiping other valid edits?
5. Do negative tests cover critical trust boundaries?
6. Do you have visibility into **sessions/HA convergence/RIB/FIB/paths**?
7. Do runbooks exist if **automation/commit-confirmed fails**?
8. Have restores been rehearsed in firmware/architecture-matched labs?
9. Is there an audit trail of who approved/executed/verified rollbacks?
10. Do emergency exceptions/temporary mitigations have formal close-out?

Answering “we have backup files” satisfies only a tiny slice of readiness.

## 27. Metrics Measuring Rollback Reliability

### 27.1. Metrics to Track

| Metric | Suggested definition | Interpret carefully |
|---|---|---|
| **Rollback readiness coverage** | % critical devices/paths with tested restores + OOB + gates | Define “tested” and denominator cleanly |
| **Verified rollback success rate** | % rollbacks passing all acceptance criteria | Never count CLI success as business/security pass |
| **Time to verified recovery** | Trigger to security + business sign-off | Includes convergence and validation |
| **Time to contain exposure** | Discovery of bad reachability to evidenced block | Distinct from service recovery time |
| **Rollback trigger detection latency** | Failure onset to alert/decision | True onset may be hard to pinpoint |
| **Out-of-band recovery availability** | % OOB drills passing within scope | Does not guarantee every disaster scenario |
| **Backup restore pass rate** | % versioned artifacts restoring cleanly in lab | Snapshot existence alone is insufficient |
| **Policy invariant coverage** | % critical boundaries covered by negative tests | Missing tests do not imply safety |
| **Concurrent-change reconciliation rate** | % rollbacks preserving unrelated valid edits | Requires clear version/change ancestry |
| **Post-rollback drift count** | Desired/effective mismatches post-recovery | Separate intentional exceptions |
| **Residual exposure duration** | How long bad trust boundaries stayed open | Can persist even after config revert |
| **Repeat failure rate** | Incidents recurring from identical root causes | Track actions through re-validation |

### 27.2. Never Reward “Zero Rollbacks” Blindly

If KPIs demand “0 rollbacks” or “deploy without reverting,” teams may:

- Skip negative tests to avoid spotting bugs.
- Call unverified roll-forwards “completed.”
- Leave unsafe policies live to hide failure counts.
- Avoid practicing real rollback paths.

Balanced metrics weigh **change failure rates, time-to-recover, customer impact, security regressions, and evidence quality**. An early, clean, blast-radius-contained rollback signals a **healthy architecture working as intended**.

### 27.3. Timestamping Clear Recovery Milestones

~~~text
T0 = change begins
T1 = first observed regression
T2 = rollback trigger confirmed / decision made
T3 = revert/compensating action applied
T4 = data-plane convergence verified
T5 = business + security gates signed off
T6 = incident/change closure (often much later)

Detection latency = T1 - actual onset (if known)
Decision latency  = T2 - T1
Execution time    = T3 - T2
Convergence time  = T4 - T3
Verification time = T5 - T4
Verified rollback duration = T5 - T2 (if measured from trigger)

Milestones are illustrative; record clock offsets and ingest lag.
~~~

**T5 matters far more than T3** for real recovery assurance.

## 28. Threat Model: 28 Causes of Unsafe Rollbacks

| ID | Risk | Consequence | Design mitigation |
|---|---|---|---|
| RB01 | **Backup missing** | Zero fallback point | Automated backups + monitoring |
| RB02 | **Backup unrestorable** | Recovery fails in crisis | Version-matched restore drills |
| RB03 | **Backup leaks plaintext secrets** | Credential/topology exposure | Encryption/RBAC/audits |
| RB04 | **In-band management lost** | Cannot run revert | Independent OOB / timed revert |
| RB05 | **OOB shares IdP/VPN** | Common-mode failure | Break-glass and independence reviews |
| RB06 | **Commit confirmed too early** | Timed rollback lost pre-test | Business+security gates before confirm |
| RB07 | **Multi-device partial commit** | Blackholes/exposures | Per-device state and recovery graphs |
| RB08 | **Concurrent changes** | Revert erases valid fixes | Targeted diff/reconciliation |
| RB09 | **GitOps reapplies bad config** | Manual emergency revert overwritten | Controlled reconciliation |
| RB10 | **Bad HA sync / both nodes flawed** | Failover fails to help | Independent checkpoints and node checks |
| RB11 | **Old sessions stay open** | Unauthorized access persists | Existing-flow checks and scoped revocation |
| RB12 | **NAT mappings linger** | Mismatched attribution/flows | State monitoring and mapping analysis |
| RB13 | **Old public IP reassigned** | Rollback hits wrong owner | Ownership checks, alternate targets |
| RB14 | **BGP unconverged** | Prefix leaks/blackholes | RIB/FIB/peer verification |
| RB15 | **Asymmetric return routes** | Stateful firewall drops | Bidirectional path analysis |
| RB16 | **DNS caches hold old TTL** | Clients hit wrong backend | Dual-backend/TTL/drain plans |
| RB17 | **Compromised old CA/cred restored** | Re-grants attacker access | Safe new trust states |
| RB18 | **Broad policy still allows** | Deleting one rule fails to deny | Effective policy/union analysis |
| RB19 | **IPv6 overlooked** | Security invariant bypassed | Dual-stack scope/tests |
| RB20 | **Inspection path bypassed** | IDS/IPS/WAF coverage lost | End-to-end path verification |
| RB21 | **Cloud propagation lag** | API green while rule inactive | Effective state + flow tests |
| RB22 | **CNI dataplane drift** | Manifest rollback unenforced | CNI verdicts/node coverage |
| RB23 | **Mesh retries/sticky sessions** | Traffic sticks to wrong backend | Proxy/session monitoring |
| RB24 | **Negative test only checks timeout** | False PASS on deny | Healthy target + enforcement verdict |
| RB25 | **Sensor pipeline outage** | Cannot prove restoration | Heartbeats and independent telemetry |
| RB26 | **Emergency bypass left active** | Long-term backdoor | Owners, expiry, cleanup audits |
| RB27 | **Unsafe rollback test in prod** | Causes outage or data loss | Staging/tabletop/approved windows |
| RB28 | **Closing change on CLI success** | Residual exposure missed | Independent sign-off, runtime gates |

### 28.1. Rate Risks by Context

RB04 (lost OOB) in a lab causes minor delay, whereas in critical OT/safety infrastructure it can be severe. RB17 (restoring compromised trust) sustains unauthorized access even while services look healthy. **Score risks by asset and context**, never statically by ID.

### 28.2. Distinguish New Incidents from Rollback Faults

If an independent DNS outage hits mid-rollback, open a separate incident or merge per governance. Never blame every fault in the same window on rollback without evidence. Timelines, change logs, approved actions, and cross-source telemetry establish causality.

## 29. Troubleshooting: Rollback Done, Yet System Still Misbehaves

| Symptom | Hypotheses to separate | Safe observational check |
|---|---|---|
| Git reverted yet flows stay wrong | Controller lagged, apply failed, another policy layer | Desired vs. actual vs. effective versions |
| Old firewall rule back yet U reaches DB | Existing session, another allow, bypass path | Session/flow verdicts + enumerate rules |
| New sessions denied yet old session lives | Stateful policy semantics | Scoped session-lifecycle inspection |
| BGP Established yet traffic times out | Wrong prefixes, unconverged FIB, wrong return route | RIB/FIB, import/export, bidirectional flows |
| Route reverted yet management SSH fails | AAA/VRF/source ACL/session/PBR still broken | OOB console, audits, `route get` |
| Active HA works yet failover breaks | Stale/flawed standby config, lacking capacity | Per-node versions, HA health |
| NAT pool restored yet partner API fails | Invalid old IP, partner allowlist, live sessions | Resource ownership, NAT/flow + partner logs |
| Authoritative DNS right yet one region fails | Resolver cache, split DNS, AAAA/HTTPS records | Multi-view DNS/app logs, TTLs |
| TLS handshake fails after trust rollback | Revoked/expired CA, SAN mismatch, clock skew | Safe PKI checks, no insecure mode |
| VPN connects yet apps fail | Selectors/routes/DNS/IdP/AuthZ mismatch | VPN gateway/app logs, approved flow tests |
| Cloud SG API succeeds yet public exposure stays | Propagation, other SG/NACL/route, direct origin | Effective attachments and controlled external probes |
| CNI NetworkPolicy reverted yet Pod reachable | Additive allow, `hostNetwork`, wrong selector, CNI bug | All policies + CNI verdicts |
| Mesh rolled back yet requests hit canary | Sticky connections, retries, gateway state | Proxy/route and request ID logs |
| Route restored yet IDS sees zero traffic | Bypass path, tunnel, dead sensor | Flow paths and collector heartbeats |
| App returns 200 yet DB sees unauthorized hits | Missing security negative tests | DB/ACL policies, identity/app audits |
| Rollback wiped recent security fix | Stale snapshot, unmerged concurrent change | Version ancestry and change graphs |
| Recovery drags unusually long | Convergence, auto-reapply, stale sessions, dependencies | Per-component timelines and health |
| All logs go silent | Monitoring outage or zero traffic | Independent heartbeats and known-good controls |
| PCAP shows zero replies | Wrong interface/filter, asymmetric route, drops | Capture scope, counters, logs |
| One region recovers, another lags | Per-region policy propagation/route attachments | Region-specific effective tests |

### 29.1. Layer-by-Layer Diagnosis

~~~mermaid
flowchart TD
    START["Rollback command reported success"] --> D{"Desired/running versions match target?"}
    D -->|"No"| CFG["Reconcile controller/device versions"]
    D -->|"Yes"| P{"Dataplane path + sessions correct?"}
    P -->|"No"| FLOW["Inspect RIB/FIB/NAT/HA/session/CNI"]
    P -->|"Yes"| S{"Business + security gates PASS?"}
    S -->|"No"| DEP["Check DNS/TLS/IAM/app/alternate paths"]
    S -->|"Yes"| AUD{"Telemetry & audit healthy?"}
    AUD -->|"No"| LOG["Restore observability / independent verification"]
    AUD -->|"Yes"| DONE["Verified recovery with sign-off"]
    CFG --> P
    FLOW --> S
    DEP --> AUD
~~~

Never turn this diagram into an infinite blind retry loop: verify state per iteration, cap duration, keep clear owners, and escalate to incident response whenever active harm appears.

## 30. Read-Only Commands for Lab Verification

No single CLI fits all routers/firewalls. Cisco, Junos, FortiOS, PAN-OS, VyOS, FRRouting, clouds, and CNIs differ in CLI/API/policy semantics. Run only **show/get/list/describe** commands matching your exact OS docs and authorization; never run config-mutating commands just to check state.

### 30.1. Linux: Routing, Source Paths, and Interface Status

~~~bash
# Read-only inspection on an authorized Linux host.
ip -br address
ip -4 route show
ip -6 route show
ip rule show
ip -s link show

# Local host routing decision; does not represent upstream routers.
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:20::20

# Read-only TCP sockets; does not alter connections.
ss -tan
~~~

**Never treat a host's route table as the full end-to-end path** when VRFs, container namespaces, PBR, tunnels, or stateful firewalls sit in between.

### 30.2. Windows: Read-Only Network Snapshot

~~~powershell
Get-NetIPConfiguration
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-DnsClientServerAddress
Get-NetTCPConnection | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-Date -Format o
~~~

Outputs may include internal IPs, DNS, and active sessions; apply data classification and never paste verbatim into public channels.

### 30.3. Kubernetes API State

~~~bash
# Only on authorized lab clusters/namespaces.
kubectl config current-context
kubectl get networkpolicy -n orders
kubectl get pods -n orders -o wide
kubectl get services -n orders
kubectl get endpointslices -n orders
kubectl get events -n orders --sort-by=.lastTimestamp
~~~

These inspect **API state**, not whether the CNI enforces it or where Pod packets flow. Confirming denies requires **CNI flow verdicts and a known-good positive control** within authorized test scope.

### 30.4. Multi-Vendor Firewalls/Routers

Runbooks should list **required state categories** rather than assuming universal commands:

~~~text
Device-specific read-only inventory:
  - Running/candidate/committed configuration version
  - Configuration history/checkpoints
  - HA roles, config sync, health state
  - Firewall effective rules and session table
  - NAT mappings and translation failures
  - Routing table, RIB/FIB, VRF, BGP/OSPF neighbors
  - Interface errors, drops, utilization and MTU
  - AAA/admin sessions and syslog delivery

Actual commands:
  Must be selected and approved for vendor + OS version.
~~~

**Even “show” commands can print secrets or sensitive data** if dumping full configs. Prefer scoped fields and restricted access.

### 30.5. Never Confuse Debugging with Production Repairs

In this lesson, avoid:

- Altering production default routes.
- Clearing all firewall sessions or BGP neighbors.
- Rebooting HA nodes to “test rollback.”
- Disabling TLS cert validation, IPS, or MFA.
- Pasting full plaintext running configs into chats.
- Flushing org-wide DNS caches without impact sign-off.
- Manually deleting CNI/eBPF dataplane state.

Such actions turn validation into a second outage. When unavoidable, require **vendor-specific runbooks, authority, and change/incident approvals**.

## 31. Simulated Realistic Scenario: Desynchronized Firewall and Route Rollback

### 31.1. Context

The Orders system spans two zones:

~~~mermaid
flowchart LR
    WEB["Web clients"] --> LB["Public LB/WAF"]
    LB --> API["Orders API / zone-app"]
    API --> FW["HA firewall pair"]
    FW --> RT["Core router / VRF-data"]
    RT --> DB["PostgreSQL / zone-data"]
    OOB["Independent OOB / break-glass"] -.-> FW
    OOB -.-> RT
    SOC["SOC / NOC / SRE logs"] -.-> FW
    SOC -.-> RT
~~~

Valid requirement: **Orders API** reaches DB TCP/5432; guest/untrusted zones blocked. Change C12 includes:

1. A firewall object group adding a new source list.
2. A static/PBR route shifting the path toward the data zone.
3. A new NAT exemption for VPN service flows.

Steps deploy via three separate tools with no shared distributed transaction.

### 31.2. Hypothetical Timeline

| Relative time | Event | Assessment |
|---|---|---|
| T-30m | Backups/config versions, OOB, and baseline tests done | Recovery preconditions met |
| T0 | Firewall object group deploys | Unintended source group also allowed |
| T+2m | Route steers traffic onto new path | API reaches DB yet bypasses security inspection |
| T+4m | NAT exemption applies on one gateway; peer pending | Partial commit |
| T+6m | Negative test from untrusted zone to DB **succeeds** | Security invariant fails |
| T+7m | IC/change authority halts rollout expansion | Proper response |
| T+8m | Git workflow reverts object group | Desired state reverts; runtime stays inconsistent |
| T+10m | Active/standby HA hold mismatched effective rules; old sessions live | Cannot sign off |
| T+13m | Targeted reconciliation of route/NAT/firewall with approvers | Recovers along dependency graph |
| T+18m | Business positive and security negative tests PASS | Service + policy recovered |
| T+22m | SIEM/HA/RIB/FIB/flow monitoring confirmed | Verified rollback |

This is a **fictional scenario** with illustrative timings for analysis; no default SLA is implied.

### 31.3. Three Failures to Separate

1. **Policy exposure:** new object group exceeded approval, admitting untrusted sources.
2. **Data-plane bypass:** new route skipped intended inspection.
3. **Partial state:** NAT and HA/candidate versions diverged during revert.

A Git revert fixes (1) in desired state yet **does not automatically fix (2) or (3)**. Checking only the control plane leads teams to declare “rolled back” prematurely.

### 31.4. Sound Response Plan

- **Stop rollout**, preserve before/after config snapshots, event timestamps, and source/NAT logs.
- Contain unauthorized DB paths within required scope under rollback/incident authority.
- Pick a safe target preserving unrelated valid security patches.
- Verify OOB and per-device effective versions and HA state.
- Run targeted reverts of route steering/policy/NAT along the dependency graph, checking return paths.
- Review established sessions created during exposure and handle per platform/approval.
- Run positive controls (Orders API→DB, DNS, auth, monitoring) and negative controls (guest/Internet→DB, IPv6, alternate routes).
- Sign off only once business SLOs, security denies, sensors, and audits all provide evidence.

### 31.5. Never Assume Data Was Exfiltrated—Nor Ignore It

An unauthorized permitted connection proves **exposure/unauthorized reachability**, not automatically data exfiltration. If evidence shows DB access occurred, engage app/DB audits, SOC, and privacy/legal under incident response—never wait until rollback finishes to address sensitive data exposure.

## 32. Exercise: Comparing Two Rollback Architectures

### Architecture A — Manual Backups and SSH

- Weekly backup stored on an internal share.
- No commit-confirmed/timed revert.
- Management plane shares the same default route.
- Rollback runs per device with no version linkage.
- Has app smoke tests, zero security negative tests.

### Architecture B — Revisions, Gates, and OOB

- Versioned desired state, per-device checkpoints, restore drills.
- Candidate/timed revert where platform supports.
- Independent OOB with MFA/break-glass and auditing.
- Canaries/phased rollouts, per-device effective-state checks.
- Positive business and negative security tests.
- Reconciles concurrent edits, expires emergency policies.

**Questions:**

1. Which architecture has stronger **rollbackability**, and why can't you measure it solely by command execution minutes?
2. If last week's backup holds a revoked certificate, should you restore it verbatim?
3. A network has a single router and cannot canary: what compensating controls should be added?
4. If Git reverted yet a controller reapplies the bad version, which control is missing?
5. If HA standby synced the bad config, what does failover accomplish?
6. If the bad rule was deleted yet established sessions keep reaching the DB, what test was missing?
7. When DNS rolled back yet clients hold caches, what must the recovery plan cover?
8. An old NAT IP was released; why is rolling back the old pool unsafe?
9. Which timestamps should be logged to compute **verified recovery time**?
10. Draft a short ADR picking a rollback strategy for a mid-sized enterprise's edge services, listing trade-offs and residual risks.

**Hint:** Architecture B is far easier to control due to **rescue paths, versioned recovery targets, and verification gates**. Still, it can fail when cloud/controller external state drifts or OOB shares a failure domain. Sound decisions log **residual risks** rather than claiming “automated rollback guarantees safety.”

## 33. Rollback Decision and Operations Checklist

### 33.1. Pre-Incident Architecture Design

- [ ] Topology, trust boundaries, critical flows, owners, and dependencies mapped.
- [ ] Defined **safe rollback targets**, never defaulting blindly to “oldest snapshot.”
- [ ] Distinguished desired/candidate/running/committed, RIB/FIB, and real data-plane states.
- [ ] Versioned configs, encrypted backups, hashes, and restore compatibility checks exist.
- [ ] Backups **tested via restore drills** in matching environments, not merely stored.
- [ ] Independent management/OOB path works when primary routes/VPN break.
- [ ] Break-glass access enforces RBAC, auditing, credential protection, and close-out workflows.
- [ ] Plan exists when commit-confirmed/timed revert **is unsupported by vendors**.
- [ ] Per-device/region/state audits cover HA and multi-device deployments.
- [ ] Documented common-mode failures across in-band and out-of-band paths.
- [ ] Git/IaC desired state pairs with reconciliation for emergency/manual edits.
- [ ] Plan prevents snapshot restores from wiping newer valid security patches.
- [ ] **Roll-forward/compensating controls** ready if direct rollback is unsafe.
- [ ] Security gates cover IPv4/IPv6, VPN/peering, alternate routes, and management.
- [ ] Ownership and review cycles exist for emergency exceptions/temporary policies.
- [ ] ADR records options, trade-offs, residual risks, and acceptance criteria.

### 33.2. Before Deploying a Potentially Rollback-Needing Change

- [ ] Change ID, affected assets, blast radius, approver, and implementer clear.
- [ ] Mapped source/destination identities, NAT, routing, firewall zones/objects.
- [ ] Flagged components that **do not roll back atomically** with devices.
- [ ] Verified per-device versions, HA health, controller sync, and neighbor states.
- [ ] Snapshots/config artifacts reachable via recovery paths if in-band breaks.
- [ ] Recorded concurrent edits, dependency graph, return paths, and commit windows.
- [ ] Baselined SLO/app health and critical business positive tests.
- [ ] Prepared negative tests for unauthorized segments/identities/IPv6 paths.
- [ ] Confirmed telemetry/counters/flow logs, pipeline heartbeats, and time sync.
- [ ] Defined rollback triggers across **security/availability/observability**.
- [ ] Planned canary/phased rollout or compensating safeguards if un-canaryable.
- [ ] Designated who holds pause/revert/roll-forward authority.
- [ ] Tested OOB and emergency stop procedures within authorized schedule/scope.
- [ ] Requires zero out-of-scope tools/trust bypasses, excess privileges, or exploits.

### 33.3. During Rollback Execution

- [ ] Halt further rollout waves; log decision and trigger timestamp.
- [ ] Identify safe target preserving **recent valid edits**, avoiding blind snapshots.
- [ ] If active harm exists, coordinate containment and incident command.
- [ ] Separate **config revert** from **runtime/session convergence**.
- [ ] Execute steps along dependency graph using vendor-approved runbooks.
- [ ] On in-band loss, use OOB/timed revert instead of blind commands.
- [ ] Record applied versions and transaction statuses per device/region/node.
- [ ] Monitor HA roles, policy sync, BGP/OSPF, RIB/FIB, NAT, and session tables.
- [ ] Never wipe all sessions/routers/PKI trust without impact review.
- [ ] Ensure controllers/GitOps do not overwrite rescue edits prematurely.
- [ ] Preserve identity revocations and security fixes meant to survive rollback.
- [ ] Check DNS TTL/caches, TLS trust, external partner allowlists, and cloud resource ownership.
- [ ] Keep health checks and stop triggers ready for unexpected failures.
- [ ] Preserve evidence, config diffs, audit logs, and action timelines.

### 33.4. Post-Rollback — Verification Marks Completion

- [ ] Exact **effective config version** verified, not just CLI success.
- [ ] Per-node HA aligned and routing dataplane converged per criteria.
- [ ] NAT sessions/translations show valid sources/destinations with zero stale exposure.
- [ ] Business positive tests PASS: app/API/DB, DNS, identity, telemetry.
- [ ] Security negative tests PASS at **exact enforcement points** with healthy controls.
- [ ] Unauthorized existing sessions evaluated or terminated per policy.
- [ ] IPv4 and IPv6, alternate VPN/peering, and management paths show zero bypasses.
- [ ] TLS/mTLS validation and access boundaries remain unweakened during “recovery.”
- [ ] Cloud/Kubernetes/mesh actual states checked; controller drift reconciled.
- [ ] SLO/error rates, packet loss/latency, and route stability hold through watch window.
- [ ] Evidence includes actor/time/commit IDs, per-component applied states, and integrity digests.
- [ ] Emergency exceptions carry owners/expiry; rollback preserved unrelated security fixes.
- [ ] Business owner, security reviewer, and incident/change authority sign off.
- [ ] Recorded limits, untested regions, and accepted residual risks with owners.
- [ ] Post-incident review captures root/contributing causes, action items, and replay tests.

## 34. Key Questions for Architecture Reviews

With only minutes in a rollbackability review, prioritize asking:

1. **“If this edit severs management connectivity, who rescues it and over which path?”**
2. **“Which state is a safe target to return to, and which security fixes must not be lost?”**
3. **“If one out of five appliances succeeds and four fail, what state is the network in?”**
4. **“How will controllers, HA, DNS caches, NAT sessions, and route convergence behave after revert?”**
5. **“How do we prove forbidden traffic is blocked without mistaking timeouts for firewall denies?”**
6. **“If rollback is unsafe, is there a tested roll-forward or compensating control?”**
7. **“Has recovery actually been rehearsed in a lab matching production versions?”**
8. **“Does completion mean CLI success, service SLO, or security + business sign-off?”**
9. **“Who decides and who independently verifies during an incident?”**
10. **“Which parts of the plan remain untested assumptions?”**

If these cannot be answered, the ADR must log a **design gap** and resolve it prior to high-blast-radius changes.

**Takeaway:** **network configuration rollbackability is a pre-engineered architectural recovery capability measured by verified post-change state—not merely having backups, revert commands, or an Undo button.** It requires **safe targets, versioned restores, OOB paths, multi-device dependency analysis, control over sessions/NAT/routing/HA plus cloud/Kubernetes/DNS/PKI dependencies**, paired with **canaries, rollback triggers, positive business and negative security tests, audits, and regular drills**. Whenever returning to an old state reopens a vulnerability, pick **approved roll-forward or compensating controls** rather than trading safety for “rollback success.”
