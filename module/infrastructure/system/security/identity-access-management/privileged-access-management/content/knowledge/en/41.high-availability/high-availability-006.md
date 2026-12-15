# Network Dependency in High-Availability PAM Architectures

## 1. Why Can Multiple PAM Nodes Stop Serving Together?

A Privileged Access Management (PAM) system may have multiple application servers, multiple session gateways, and a replicated vault, yet still fail to open any administrative sessions when a shared DNS service fails. Similarly, both sites may have plenty of compute capacity while users cannot log in because connectivity to the identity provider is disrupted.

**Network dependency** is a function's reliance on network communication with other components. In PAM, what must be guaranteed is not merely that a portal port stays reachable. A valid request must also traverse authentication, approval, authorization checks, credential retrieval, target resource connection, and policy-mandated evidence capture.

Therefore, design questions do not stop at "how many nodes exist?" Ask:

- Which components must a PAM operation call to complete?
- Which calls must succeed immediately, and which can be deferred?
- Do two paths labeled "redundant" genuinely belong to different fault domains?
- Under partial network failure, does the system still uphold least privilege, JIT/JEA bounds, credential security, and auditability?

This lesson helps you map network dependencies, identify common points of failure, design degraded connectivity behavior, and build HA test evidence for PAM. Timeouts, diagrams, and metrics below are design examples; adjust them to real systems, policies, and service targets.

## 2. Defining the Unit to Protect: The Business Journey

### 2.1. Do Not Use One "PAM Healthy" State for Every Function

PAM provides multiple journeys with distinct dependency graphs:

| Journey | Possible Dependencies | Outcome to Verify |
|---|---|---|
| PAM portal login | DNS, load balancer, IdP, MFA, PKI | User is authenticated at the required assurance level |
| JIT grant issuance | Policy service, grant state store, approval, resource API | Right-scoped, time-bounded, revocable permission |
| Open managed session | Vault, gateway, network to target, recording | Session reaches the right target with controls and evidence |
| Credential rotation | Scheduler, vault, connector, target | Target and vault reach verified consistent state |
| Emergency revocation | Grant state store, gateway, target API | Privilege or session is blocked per response objective |
| Evidence retrieval | Recording store, index, decryption keys, audit service | Evidence is retrievable and integrity-verifiable |

A single successful login does not prove credential rotation is working. An old running session does not prove the system can revoke newly issued grants. Conversely, failing to reach a single target does not mean all of PAM has lost availability.

### 2.2. Distinguishing Three Planes/Streams

To map clearly, separate three stream groups:

1. **Control stream:** login, approvals, policy decisions, grant/revocation, session orchestration.
2. **Access stream:** session protocols from user through gateway to target, or from connector to target API.
3. **State and evidence stream:** vault replication, lease state persistence, session recording, audit, log shipping, and data retrieval.

These three groups may share network infrastructure yet have different requirements. Access streams are typically sensitive to connection drops and throughput. Grant decisions are sensitive to state freshness and identity assurance. State replication is sensitive to latency, ordering, and product consistency semantics.

Grouping helps pick targeted degraded behaviors. It never permits silently dropping the evidence stream or opening access when the control stream fails.

## 3. Mapping the End-to-End Dependency Graph

### 3.1. A Starting Diagram

```mermaid
flowchart TD
    U[Administrator] --> DNS[Name resolution]
    U --> LB[PAM entry point]
    LB --> APP[PAM services]
    APP --> IDP[IdP and MFA]
    APP --> POL[Policy and grant state]
    APP --> VAULT[Vault and key service]
    APP --> GW[Session gateway]
    GW --> TARGET[Target resource]
    GW --> REC[Recording store]
    APP --> AUD[Audit and event queue]
    VAULT --> REP[State replication path]
```

This is a logical graph, not a mandatory deployment diagram. A product may combine roles or use different call paths. DNS, time services, PKI, routing, and firewalls can underlie many edges in the graph and thus are not fully captured by a single arrow from user to DNS.

Record on each edge: **function, call direction, target identity, security conditions, and failure behavior.** Writing only "node A calls node B" is operationally insufficient.

### 3.2. Dependency Cards for Each Edge

An inventory can use the following template:

| Field | Example for Gateway Calling Vault |
|---|---|
| Function | Retrieve credential for an already-authorized session |
| Source | Gateway in management zone A |
| Logical target | Internal vault service name |
| Actual targets | Approved endpoints in defined fault domains |
| Protocol | Protected connection per product configuration |
| Authentication | Gateway workload identity, vault policy |
| Path and intermediaries | Routes, firewalls, NAT, or proxies if any |
| Transitive dependencies | Resolver, PKI, key service, vault state |
| Time budget | Call deadline within session-open budget |
| Failure behavior | Deny opening new session if valid credential cannot be retrieved |
| Retry conditions | Retry only per operation class and defined limits |
| Evidence | Request ID, error class, timestamp, attempted endpoints |
| Owner | PAM team together with owning network path team |

Do not include passwords, tokens, or credential values on dependency cards. For sensitive network data, store inventories with appropriate access controls.

### 3.3. Finding Transitive Dependencies and Cut Sets

Suppose two vault endpoints sit in separate sites. Both can still depend on the same key service, central firewall, or DNS resolver. Adding an endpoint does not remove those shared failure points.

A **cut set** is a component or set of components whose loss severs every valid path for a journey. During reviews, ask: "If this component disappears, does any security-compliant path remain to complete the request?"

Not every shared point must be duplicated at any cost. A dependency may be accepted if its risk, recovery time, degraded behavior, and operational ownership are explicit. The danger lies in an unrecognized dependency overlooked when claiming HA.

## 4. Commonly Overlooked Network Dependency Groups

### 4.1. DNS and Service Discovery

DNS outages can prevent new connections even while target endpoints are healthy. Inspect the actual resolvers each node uses, routes to resolvers, record update workflows, and application caching behavior.

Clarify:

- Do two resolver IPs sit behind the same network point or management platform?
- Does the application hold long-lived connections or cache resolved names longer than expected?
- When records update for site switchover, do clients re-resolve and connect to the new target?
- Do client, proxy, and gateway tiers handle resolution failures identically?
- Does switching targets still satisfy certificate validation, service names, and workload identities?

TTL is not a guarantee every client switches within that exact period. Open connections may not re-query DNS, and caching depends on runtime layers. Multiple address records also do not create business health checks or guarantee failover.

Do not hardcode static IP addresses as a general fix if that breaks certificate hostname checks or bypasses designed service discovery. Standby endpoints must be provisioned with matching TLS configs and access permissions.

### 4.2. Routing, Firewalls, NAT, and Middleboxes

A network path working from the primary site does not automatically work when services shift to the standby site. Common causes include:

- Firewalls permitting only primary-site source ranges.
- NAT translating to an unexpected source IP disallowed by target or vault.
- Asymmetric forward/return paths breaking stateful inspection devices.
- Backup paths having different MTU or link properties, surfacing failures on large payloads.
- Middleboxes closing idle sessions sooner than PAM components expect.
- Two logical paths traversing the same physical device, backbone, or management config.

Succeeding with one small packet or TCP handshake does not prove full administrative sessions and recordings will stay stable. Test connection setup, data transfer, session persistence, teardown, and evidence retrieval.

### 4.3. Load Balancers, Proxies, and Service Entry Points

Load balancers must distinguish a node reachable on the network from a node eligible to serve requests. If a node lost vault connectivity or lacks fresh authorization state, continuing to route session-open requests to it creates failure loops.

Conversely, overly deep health checks can trigger cascading failures: a briefly slow audit service causes all nodes to be pulled from rotation even when valid local queuing exists. Traffic eligibility must tie to request class rather than collapsing all dependencies into one flag.

Verify graceful draining before maintenance, behavior on long-lived connections, timeout settings, session state, and backup-path capacity. Load balancer sticky sessions do not substitute for PAM session-state or recovery design.

### 4.4. IdP, MFA, and Directory Services

A healthy PAM cluster cannot grant new sessions if it cannot verify identities or complete mandatory auth factors. Paths to IdP, MFA, or directory services must be assessed from every site and every calling component.

Already logged-in user sessions may behave differently from fresh logins. That depends on token lifetime, re-authentication rules, revocation checks, and system policy. Never infer that an unexpired token is always sufficient to grant new elevated privileges.

Losing IdP connectivity is no basis for disabling MFA. If the organization maintains a break-glass mechanism, it must be an approved, narrowly scoped, monitored, post-audited flow with separately managed credentials and evidence.

### 4.5. Time Synchronization and Certificate Infrastructure

Time synchronization and PKI are not mere setup details. They can rely on networking and impact authentication, certificate validity checks, tokens, JIT deadlines, event ordering, and incident forensics.

Inventory each node's time sources, skew alerts, and behavior when sources are unreachable. An unreachable time server might not fail immediately, yet clocks can drift beyond tolerances of authentication mechanisms.

For PKI, check trust chains, target names, certificate distribution, and revocation status checks if configured. Online checking or cached CRL/OCSP behavior, plus behavior when unreachable, must be clearly defined. Never disable certificate validation to "achieve HA."

### 4.6. Key Services, Storage, Recording, and Audit

A vault holding data yet unable to reach decryption keys may still fail to serve. A functioning recording store whose key or index path fails can still render evidence unretrievable.

For audit or recording, distinguish:

- Capturing events or session data at the source.
- Durable temporary storage in an approved location.
- Forwarding to central storage.
- Confirming data persistence.
- Querying, decrypting, and replaying evidence.

Slow audit forwarding may be acceptable if local buffering satisfies policy. That differs from losing mandatory recordings. When buffering exists, bound capacity, protect data, detect saturation, handle duplicate writes, and verify post-recovery forwarding.

## 5. Designing Redundancy by Fault Domain

### 5.1. Redundancy Only Matters When Failures Are Sufficiently Independent

A fault domain can be a server, rack, switch, firewall pair, data center, availability zone, WAN link, DNS platform, or shared configuration push.

Two differently named links can both be severed by one ACL edit. Two sites can share one identity system with no surviving path when inter-site links break. Two carriers can still share a physical fiber segment.

Evaluating independence requires both architectural evidence and appropriate testing. Never rely on device names or "dual" labels as sole proof.

### 5.2. Example Two-Site Placement

```mermaid
flowchart LR
    ENTRY[Entry point with target switching]
    subgraph A[Fault domain A]
        GA[Gateway A]
        PA[PAM service A]
        RA[Resolver at A]
        TA[Path to target from A]
    end
    subgraph B[Fault domain B]
        GB[Gateway B]
        PB[PAM service B]
        RB[Resolver at B]
        TB[Path to target from B]
    end
    ENTRY --> PA
    ENTRY --> PB
    PA --> GA --> TA
    PB --> GB --> TB
    PA --> RA
    PB --> RB
    PA <-->|Replication and coordination per supported mechanism| PB
```

The diagram shows placement concepts only. Each site's IdP, vault, key service, recording endpoints, and network permissions still require verification. Both sites reaching a target also does not mean both are permitted to rotate credentials simultaneously.

Data design and coordination mechanisms must follow product-supported capabilities. Never add a witness node casually and claim split-brain protection; a witness works only if it participates properly in the algorithm and meets deployment constraints of that mechanism.

### 5.3. Backup Paths Must Have Sufficient Capacity

After losing one site, the surviving site may simultaneously absorb new sessions, recording streams, rotation jobs, and reconnect storms. A backup link sized only for heartbeats without business bandwidth will fail HA targets.

Budget for normal load, post-failure surge load, and resynchronization traffic. Session-open rate limiting, priority queuing for emergency revocations, or deferring background jobs may be required. Such controls must preserve authorization conditions and be pre-tested.

## 6. Reading Availability Numbers Correctly

### 6.1. Serial Dependencies Reduce Journey Availability

In a simple model, if a journey always requires three independent services available simultaneously, each at `99.9%` availability:

```text
A_journey = 0.999 × 0.999 × 0.999
          = 0.997002999
          ≈ 99.7003%
```

This is an illustrative calculation under strong assumptions: identical measurement windows, consistent availability definitions, all dependencies mandatory for every request, and independent failures. Never take every box on a diagram and multiply mechanically. Caching, surviving sessions, queues, or conditional dependencies alter the model.

### 6.2. Two Redundant Paths Do Not Always Yield Ideal Gains

With two independent paths, each having unavailability probability `0.001`, where only one path is needed:

```text
A_ideal = 1 - (0.001 × 0.001)
        = 99.9999%
```

That figure omits a shared firewall, configuration push, or naming service. If both paths depend on one unavailable component, the second path does not eliminate that shared failure term.

The calculation aims to show how dependency structure shapes outcomes. SLO commitments must rest on real journeys and measured evidence, not nominal per-node probabilities alone.

### 6.3. Latency Can Be a Form of Unavailability

A network link does not need to break completely to cause an outage. Slow connections can hold workers, connection pools, and queues too long, exhausting cluster resources.

Therefore, monitor at least success rates, tail latency, queued request counts, pool saturation, and per-dependency errors. Good averages can hide session-open requests timing out.

## 7. Timeouts, Deadlines, Retries, and Load Limits

### 7.1. Using an Outside-In Time Budget

Suppose a session-open request must return within a set interval. Authentication, policy checks, credential retrieval, and target connection must share that budget, including queuing and retries.

Illustrative example for part of a journey:

```text
Request deadline: 8 seconds
  Queuing and input validation: target budget 1 second
  Read policy decision:         target budget 2 seconds
  Retrieve credential:          target budget 2 seconds
  Connect to target:            target budget 3 seconds
```

This is not a universal recommended config. When an early step consumes extra time, downstream steps must see the remaining deadline. Never let each layer wait 8 seconds and retry multiple times, pushing total time far beyond the deadline.

Distinguish connection-establishment timeouts, operation timeouts, and session idle timeouts. Limits appropriate for short APIs do not fit long-lived administrative sessions.

### 7.2. Retries Must Understand Operation Semantics

Retries can overcome transient glitches, yet can amplify load onto struggling components. If three layers each retry up to three times, one external request can trigger `3 × 3 × 3 = 27` deep attempts in the worst case.

For reads, retry only when API contracts and error classes permit. Use bounded counts, backoff intervals with jitter, and respect the deadline.

For state-mutating operations, losing a response creates a critical state: **unknown outcome**. The target may have changed the password even if the connector never received confirmation. Blindly resending makes state harder to recover.

Operation IDs, deduplication, or outcome reconciliation are required per system capabilities. Putting a request ID in a log does not create idempotency; the receiving service must genuinely enforce corresponding semantics.

### 7.3. Isolating Dependency Failures

Useful mechanisms include:

- Concurrency limits per dependency so one failing target cannot starve all resources.
- Bounded and monitored queues instead of unbounded growth.
- Temporarily halting calls to a failing endpoint via designed circuit breakers.
- Switching to endpoints verified as valid and eligible to serve.
- Rate-limiting post-recovery reconnections to avoid thundering herds.

A circuit breaker is not a permission-bypass mechanism. When mandatory conditions cannot be verified, the system must return a reasoned status and maintain security constraints.

## 8. Partial Disconnection and the State Problem

### 8.1. Partitions Differ from Dead Nodes

When networking between two sites splits, both sides may stay alive serving local users. Each sees the other unresponsive, without knowing whether the peer stopped or merely disconnected.

In PAM, if both sides are permitted to execute incompatible operations, consequences can include:

- Two rotation processes changing the same account's credential concurrently.
- One site granting access based on stale state while the other just revoked it.
- Exclusive locks or session-count caps no longer enforced consistently.
- Evidence and session state left unreconciled.

Do not solve this by letting both sides run and hoping data reconciles later. Identify which operations require a single decision authority, conditions to become that authority, and how the old side is stopped from writing.

### 8.2. Quorum, Fencing, and Practical Limits

Quorum helps a distributed mechanism determine which side may keep making decisions. Fencing prevents a component that lost authority from continuing impactful operations. Both must be designed around concrete mechanisms, not diagram labels.

For credential rotation, an application-layer lock is safe only if a process losing the lock cannot keep creating unintended external effects, or has corresponding controls and reconciliation. Targets may not understand PAM fencing tokens; evaluate that limitation rather than assuming the whole chain is protected.

In some situations, halting grants or rotations on the side lacking consistent state is the right behavior. The system is unavailable for that operation, yet avoids creating unauthorized access or corrupting credentials.

### 8.3. Running Sessions and New Requests Need Different Policies

A gateway disconnected from the control plane yet still reaching targets might keep open sessions alive. Whether that is permitted depends on product capabilities, remaining valid policy data, and operational requirements.

Clearly define:

- Does the session require continuous monitoring?
- Is recording still working and storing to a protected location?
- What TTLs govern leases or JIT grants, and where are they enforced?
- When revocation commands cannot arrive, what is the maximum exposure window?
- If mandatory conditions fail, how are sessions terminated?

Never use the fact that an old session keeps running as justification to open new sessions from an insufficiently fresh policy cache. Conversely, do not assume every telemetry hiccup must kill all sessions if an approved local evidence buffer exists.

## 9. Designing Degraded Behavior per Failure

The matrix below is an example for design discussion, not a universal policy:

| Incident | New Requests | Running Sessions or Jobs | Recovery Conditions |
|---|---|---|---|
| Cannot resolve vault name | Do not open sessions needing fresh credentials without valid path | May vary depending on remaining session dependencies | Restore resolution, verify endpoint and readiness |
| IdP/MFA unreachable | Never silently drop mandatory auth factors | Apply defined lifetimes and re-auth rules | Test fresh logins and expired cases |
| Path to one target lost | Deny or restrict for that target | Determine which sessions actually lost connectivity | Check paths from every authorized gateway |
| Replication link partitioned | Only eligible side accepts consistency-sensitive writes | Track uncertain outcomes for in-flight rotations | Verify write authority, freshness, reconcile before reopening |
| Central recording store down | Continue only if buffering meets policy | Monitor durability and buffer capacity | Reconcile forwarding and playback capability |
| Monitoring lost while service runs | Per mandatory monitoring level and alternate controls | Record observation gap; use independent channel if available | Restore signals and document evidence gaps |
| Primary path recovers post-failover | Do not auto-shift all load back immediately | Keep stable state; sync per plan | Meet stability, data, and capacity checks before failback |

The matrix needs decision owners, alert thresholds, verification steps, and authority to activate emergency procedures. "Fail-open for convenience" is not an acceptable default HA behavior for privileged access.

## 10. Observing Networking from a Business Perspective

### 10.1. Combining Shallow and Deep Checks

Shallow checks answer whether a node runs or a port listens. Deep checks answer whether a node has sufficient dependencies to complete a specific journey.

A test suite may include:

- From each site, resolving names through the actually configured resolvers.
- Testing protected connectivity and verifying expected endpoint identities.
- Testing least-privilege reads of policy or vault state.
- Running a synthetic journey against a test target using a dedicated account.
- Verifying audit events appear and test recordings are retrievable.

Probes must use bounded frequency, dedicated credentials, least privilege, and non-sensitive data. Never use real admin accounts or spawn production session floods to prove health.

Process liveness and request-serving readiness must not share a single undifferentiated check. Continuously restarting a node just because an external dependency is down can worsen an outage.

### 10.2. Metrics Tied to Dependency Edges

| Metric Group | Operational Question |
|---|---|
| Journey success | Do logins, session opens, rotations, and revocations complete? |
| Per-endpoint/site latency | Which step is burning the deadline? |
| DNS and connectivity | Do errors happen before or after connection setup? |
| TLS and identity checks | Does the target have the right identity and remain trusted? |
| Pools, queues, retries | Are resources saturating or amplifying load? |
| Replication and write authority | Does the site remain eligible to handle state? |
| Recording and audit | Is there backlog, dropped data, or near-full buffers? |
| JIT grants and revocations | Are deadlines enforced and revocations reaching targets? |

Define SLI rules before measuring. Valid-request success rate must not mix in legitimate policy denials. However, do not exclude valid requests failing due to IdP or vault outages just to make numbers look prettier.

### 10.3. Logging Enough to Distinguish Causes

An error event should link request or session, site, caller, logical dependency, failure stage, elapsed time, attempt number, and handling decision. Protect identifiers and avoid logging credentials.

Distinguish name resolution failure, connection refused, timeout, authentication failure, and uncertain outcome. Collapsing everything into "network error" destroys decision-making accuracy, especially for rotation or revocation.

## 11. Scenario: Application Healthy, Yet Sessions Fail to Open

### 11.1. Context

An organization deploys PAM across two sites. Each site has gateways and application services. Vault redundancy is configured. Users can log in, yet when opening sessions to target servers, requests hang and fail.

Application dashboards stay green because they check only processes and ports. Both sites use two resolvers with distinct IP addresses, yet traffic to both traverses the same central firewall undergoing a config change. Existing connections to the vault survive for a while, while new connections needing name resolution fail.

### 11.2. Root-Cause Identification Sequence

1. Identify the failing journey as opening new sessions; do not treat login success as proof the vault is reachable.
2. Follow request IDs to see requests stalling before reaching vault endpoints.
3. From each gateway's network context, test name resolution and compare with monitoring nodes.
4. Confirm both resolver IPs share a common network-path fault domain.
5. Correlate firewall changes and restore per approved change procedures.
6. After restoration, test opening new sessions from both sites and verify evidence.

If gateways run in a different network segment from admin workstations, testing solely from an admin workstation misleads. Measurement vantage point is part of the evidence.

### 11.3. Design Fixes Required

Rather than just adding gateways, operations must update dependency graphs, verify independence of resolver paths, add per-site probes, and refine readiness criteria. Health checks must not overload DNS or vault, so design frequency and limits carefully.

Follow-up testing must cover losing each resolver, losing shared paths, cache expiration, and new connection behavior. Immediate success on one attempt might merely reflect lingering cache entries.

## 12. Scenario: Lost Response During Rotation

A connector sends a credential-change request to a target. The target completes the change, yet the return path drops. The connector sees only a timeout; the vault retains the old credential because confirmation never arrived.

At this moment, "retry on site B" is not always the right answer. If a second process keeps modifying while the first remains active or state is undetermined, competing changes can occur.

A recovery workflow requires:

1. Record uncertain operation status and retain correlation IDs.
2. Block competing tasks on the same account via supported coordination mechanisms.
3. Verify actual state safely with bounded, pre-designed methods.
4. Complete vault/target sync or invoke a controlled credential recovery procedure.
5. Record full reconciliation outcomes and re-enable tasks only when conditions pass.

Recovery details depend on target APIs and PAM features. Never brute-force guessed passwords sequentially to infer status; that risks account lockouts, sensitive logs, or heightened exposure.

This scenario shows that network path HA and state correctness must be co-designed. Extra network paths to targets do not resolve an in-flight partial transaction.

## 13. Network Fault Testing Plan

### 13.1. Designing Conclusive Tests

Each test needs a goal, scope, coordinator, entry conditions, fault injection method, stop criteria, recovery steps, and required evidence. On production systems, test only within authorized scope with corresponding recovery plans.

Simulated faults must go beyond clean link drops. Include packet loss, added latency, asymmetric/one-way drops, traffic-class-specific failures, and disconnects right after a target executes an operation.

| Test | What to Observe | Example Pass Criteria |
|---|---|---|
| Loss of active resolver | Cache, switchover time, errors per site | New connections handle per target; identity checks intact |
| Loss of route from site A to test target | Selected gateway and site B ACLs | Only affected target impacted; valid path serves |
| Increased latency to vault | Deadlines, pools, queues, retries | Bounded duration; no cluster-wide resource exhaustion |
| Inter-site link partition | Decision authority and writes | No competing rotation tasks arise |
| Lost response after credential change | Uncertain state, reconciliation | No false success; clear recovery workflow |
| Loss of central recording store | Buffers, capacity, session policy | Mandatory evidence preserved; full-threshold handled |
| Loss of IdP or MFA | New logins, re-auth, emergency flows | Auth requirements preserved and decisions logged |
| Primary path restoration | Reconnect bursts, sync, failback | No overload spike or flapping role transitions |

### 13.2. Measuring Recovery Time Across the Right Scope

Endpoint switchover time does not equal journey recovery time. Total time may include failure detection, decision, rerouting, connection setup, state loading, and completing the first request.

Tie RTO to journeys: opening sessions, revoking access, or rotating credentials may have different targets. For data, define state classes and acceptable loss or sync lag. "RPO = 0" for all of PAM is underspecified without addressing grants, rotation states, recordings, and audits.

Beyond recovery time, verify post-fault state correctness: no expired JIT grants active, no unresolved skewed credentials, no missing mandatory evidence, and no orphaned unmonitored sessions.

### 13.3. Storing Re-Auditable Evidence

Reports must link fault-injection and recovery timestamps to metrics, request/session IDs, observed behavior, and per-criterion verdicts. Where audit gaps occurred, state scope and reconciliation outcomes rather than writing a vague "failover passed."

Also record policy-expected denials. During a partition, an out-of-quorum side refusing grants may be the expected safe outcome, even though those requests failed availability.

## 14. Failback Is Also a System Change

When networking recovers, do not shift traffic back to the old site immediately by default. Before failback, verify:

- Endpoints and connectivity stayed stable across the defined observation window.
- Replication, write authority, and coordination mechanisms returned to valid state.
- Uncertain-outcome rotations have been reconciled or remain isolated.
- Buffered recordings and audits shipped and verified per policy.
- Routes, ACLs, DNS, TLS, and capacity on the receiving site all pass checks.
- Drain plans and active-session handling match product capabilities.

Traffic can be shifted gradually while observing before ramping further. Prevent rapid back-and-forth flipping on flapping links. Post-failback, re-test business journeys and retrieve evidence spanning the whole incident window.

## 15. Design Practice Exercise

### 15.1. Prompt

You have two sites A and B. Each site has PAM services and gateways. Current characteristics:

- All nodes use two resolvers passing through one central firewall.
- IdP resides at site A; site B reaches IdP over the inter-site link.
- Vault has redundancy, yet paths to the key service have not been inventoried.
- Targets allow only the NAT source IP of gateway A.
- Recording has a local buffer with no capacity alerts and untested post-outage forwarding.
- Rotation retries on timeout without distinguishing whether the operation took effect.

Map dependencies for opening a new session and rotation. Identify at least four points that could defeat the claim "losing one site still preserves access." Then choose three tests and specify required evidence.

### 15.2. Solution Hints

Issues to address include shared DNS path, IdP dependency on site A, uninventoried key service, target ACLs missing site B's path, unprepared recording buffer operations, and rotation retries risking uncertain state.

Three valuable tests:

1. **Loss of site A:** from B, attempt fresh login and opening a session to a test target. Gather evidence on IdP, name resolution, actual source IP, TLS checks, and policy decisions. If login fails, document the exact blocker; do not treat gateway B running as passing.
2. **Loss of central recording store:** run an approved session and observe local buffering, alerts, admission-stop conditions, and replayability after forwarding. Do not run tests past defined capacity bounds.
3. **Lost rotation response:** in a test environment, create a case where the target changed while the connector missed confirmation. Capture operation state, competing-task prevention, reconciliation flow, and vault/target recovery outcomes.

Fix order should reflect mandatory journeys and risk. Adding a network route helps little if standby endpoints lack permissions, valid identities, or required state.

## 16. Self-Check Questions

**1. Do two resolvers with different IP addresses suffice to prove DNS HA?**

No. Network paths, underlying platforms, configs, shared fault domains, and actual client failover behavior must be checked. Two IPs can fail together from one firewall change.

**2. Why does a password-change timeout not mean the operation failed?**

Because the target may have applied the change before the response dropped. The accurate state then is uncertain outcome; reconcile or use supported deduplication before retrying.

**3. Can running sessions continue when the control plane is unreachable?**

Only when product capabilities and policy allow, while mandatory conditions like grant expiration, recording, and session controls remain satisfied. Risk bounds for missed revocation commands must be defined.

**4. Is a probe opening TCP to the gateway enough to conclude admin session opening works?**

No. The journey may also require policy, vault, target, PKI, and recording. Least-privilege business probes with per-dependency metrics are needed.

**5. Why not use unlimited retries to boost availability?**

Because retries tie up resources, amplify load, blow past deadlines, and repeat state-mutating actions. Bound retries, classify errors, and handle uncertain outcomes explicitly.

**6. During an inter-site network partition, why might halting grants on one side be the right outcome?**

Because that side may lack sufficient state or decision authority to grant consistently. Allowing writes on both sides risks out-of-policy grants or competing rotations.

## 17. Principles to Bring into Design

PAM HA must be evaluated across the entire privileged management journey. Node lists do not replace maps of DNS, identity, policy, vault, keys, network paths to targets, and evidence.

Every standby path needs proper identity, network permissions, capacity, and state. Every fault must lead to defined behavior: continuing within approved bounds, controlled deferral, denial, or transitioning to managed emergency procedures.

The most convincing evidence comes from fault-injection testing, real journey observation, and post-recovery reconciliation. Good design protects both legitimate access availability and the correctness of privileges, credentials, and audit data when networks behave imperfectly.
