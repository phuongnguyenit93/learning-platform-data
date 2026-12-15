# PAM Cluster

## 1. What Problem Does a PAM Cluster Solve?

Privileged Access Management (PAM) sits between humans or workloads and highly privileged accounts on servers, databases, network devices, and sensitive services. A PAM platform may store credentials in a vault, process access requests, open access sessions through a proxy, rotate passwords, and collect audit evidence.

If all of those functions depend on a single machine, a PAM machine failure can prevent the operations team from retrieving credentials or opening sessions to resolve the very infrastructure incident currently underway. Conversely, if redundancy is deployed by giving every machine write permission and letting each act independently when disconnected, two machines could rotate the same account to two different values. The system gains more machines, yet credentials lose consistency.

**A PAM cluster is a group of PAM components that coordinate to provide services, maintain required state, and take over work when a component fails.** The goal is not merely to keep the interface accessible, but also to preserve security rules when failures occur.

A useful cluster must answer four questions simultaneously:

- When a node fails, which operations can users and workloads still perform?
- Which state copy holds authority to decide access permissions and credential versions?
- How is an old node prevented from continuing to perform sensitive operations after coordination authority has moved?
- After an incident, can it be determined who received access, which credential was used, and where the evidence resides?

For example, an organization uses PAM for Linux administrative accounts and a payment application's service account. The cluster must maintain administrative access paths within the designed scope while preventing two rotation workers from changing the service account password at the same time. Availability and credential correctness are two requirements that must be evaluated together.

## 2. Concepts to Distinguish

| Concept | Meaning in PAM | What Cannot Be Inferred from That Concept Alone |
| --- | --- | --- |
| Node | An entity participating in providing one or more PAM functions | That every node can hold the vault or take the leader role |
| Cluster | A collection of components with coordination and state management mechanisms | That merely cloning virtual machines yields a proper cluster |
| High availability (HA) | Maintaining or restoring service within a defined objective under failures it is designed to tolerate | That no sessions are lost or that there is zero downtime |
| Replication | Copying state between storage copies | That a replica is always fresh, valid, and eligible to grant access |
| Failover | Transferring traffic, roles, or work to an eligible component | That all open connections are transferred intact |
| Backup | A copy of data for restoration at a point in time or sequence of points in time | That it can immediately serve as an active node |
| Disaster recovery (DR) | Restoring service after a major incident beyond the fault tolerance of normal deployment | That a single-site cluster already satisfies DR |
| Fault domain | A group of components that can fail together from a common cause | That two differently named machines already belong to two independent fault domains |

HA and DR are related but differ in scope. Two nodes placed on the same physical host can tolerate a PAM process crash, but cannot tolerate the failure of that host. Two nodes in two racks can still depend on the same network device, storage system, or power supply.

Therefore, node count is an input; **the ability to continue executing a PAM business workflow under a specific failure mode** is what must be proven.

## 3. Split the Cluster by Function Instead of Merely Counting Appliances

In a product, multiple functions may be packaged together inside a single appliance. When analyzing architecture, they should still be separated into logical roles because each role has different state requirements and transition mechanisms.

### 3.1. Access Gateway and API

The portal or API receives requests, authenticates user context, calls the policy service, and returns results. If the required state is placed in a backend with an appropriate consistency mechanism, this tier can be replicated to distribute traffic.

However, one should not assume the API tier is completely stateless. A product may hold login sessions, anti-CSRF tokens, decision caches, or in-flight jobs in memory. It is necessary to determine which state is recovered and which state must be recreated when a node is replaced.

### 3.2. Policy and Approval Service

This component decides who can do what, on which resource, within what time window, and under what conditions. It directly relates to least privilege, JIT/JEA, approvals, revocation, and separation of duties.

A replica that has not yet received a new revocation policy could still allow a request that the system has already prohibited. Therefore, serving the API is not sufficient to prove a node is eligible to grant access. Granting access must be bound to the policy version and authoritative state.

### 3.3. Vault and State Store

The vault manages secrets along with metadata such as versions, read permissions, change history, and rotation state. A platform may use an embedded data store, an external database, or a separate vault service.

Three things must be distinguished:

1. Encrypted secret data.
2. Secret metadata and transaction state.
3. The ability to use keys to decrypt or perform valid cryptographic operations.

Having a copy of the data does not mean a new node can unseal or open the vault. Conversely, copying key material indiscriminately can expand the scope of exposure. Key redundancy mechanisms must follow the design of the key management system or HSM in use.

### 3.4. Session Proxy and Session Recorder

The session proxy maintains connections with the user and the target. The session recorder stores evidence such as events, commands, video, or metadata corresponding to the platform's capabilities.

This is usually the part with state bound to open connections. Bringing up a second proxy node does not automatically make an active SSH/RDP stream passing through the first node migrate to the second node. Session continuity must be verified separately.

### 3.5. Rotation Workers and Connectors

A worker accesses target systems to change passwords, update application credentials, or verify results. It needs sufficient privileges on the target, but should not have permission to read every secret in the PAM module.

Rotation also produces changes outside the cluster's data store. This is a particularly important reason to control work ownership, avoid duplicate execution, and handle uncertain outcomes.

### 3.6. External Dependencies

Identity, MFA, DNS, time synchronization, databases, KMS/HSM, object storage, network paths to targets, and log collection systems can all affect a PAM operation.

If both PAM nodes call the same non-redundant MFA service, an MFA failure can still halt all new requests. A proper HA analysis must trace down to these shared dependencies rather than stopping at the boundary of the PAM appliance cluster.

## 4. A Logical Architecture for Discussion

The following diagram illustrates how functions are separated. This is a learning model, not a mandatory topology or a configuration directly applicable to every product.

```mermaid
flowchart TB
    U[Administrators and workloads] --> E[Service entry point]
    E --> A[API and policy A]
    E --> B[API and policy B]
    A --> S[Consistent state store]
    B --> S
    A --> G[Session proxy pool]
    B --> G
    A --> Q[Rotation queue and coordinator]
    B --> Q
    Q --> W[Rotation worker]
    W --> T[Target systems]
    G --> T
    G --> R[Session recording and evidence store]
    A --> K[KMS or HSM]
    B --> K
    S --> K
```

The diagram should not be interpreted as meaning every arrow must pass through the same leader. Specific coordination depends on each component. The API tier may have multiple nodes serving concurrently, while a data group has only one leader accepting writes at a time.

The service entry point also needs an HA evaluation. A single load balancer can become a single point of failure even with multiple nodes behind it. DNS can provide part of the routing mechanism, but it depends on TTL, caches, and client behavior; changing a DNS record does not immediately move all connections.

Cluster management, internal synchronization, and user-serving paths should have appropriate access controls. Separating roles does not necessarily require a separate physical network for every function, but it must clearly define who may connect and which identities are accepted on each path.

## 5. Active-Passive and Active-Active in PAM

### 5.1. Active-Passive

In an active-passive model, one component serves the primary role; the standby component takes over the role when failover conditions are met.

For example, the vault has one primary writer node and one standby. When the primary fails, the system must verify that the standby is sufficiently up-to-date, has access to use keys, and is permitted by the coordination mechanism to become the writer node.

The advantage of this organization is that it is easy to identify the entity authorized to modify state. In return, one must account for failure detection time, role transition, service warm-up, and client reconnection. A standby that has never been drilled may lack certificates, network configuration, or KMS permissions that nobody noticed during normal operation.

### 5.2. Active-Active

In an active-active model, multiple components serve work concurrently in normal operation. This fits tiers that can distribute requests or partition load by resource, but it does not mean every replica can write to the same secret independently.

For example:

- Two API nodes receive requests concurrently while sharing a consistent policy store.
- Multiple session proxies open different sessions concurrently.
- Multiple rotation workers process different accounts concurrently, while each account has only one entity performing rotation at a time.

A product may be called active-active at the interface tier while still using a leader at the vault or database tier. When evaluating, one must state explicitly which functions are active-active.

### 5.3. Choosing by Unit of State and Failure Scope

| Design Question | What Must Be Determined |
| --- | --- |
| Can two nodes serve concurrently? | For which requests and which data |
| Who is authorized to change a credential? | The authoritative entity at any given time |
| How far behind the source is the standby? | Acceptable lag and conditions permitting service |
| Does an isolated node keep working? | Rejection, lease, and fencing mechanisms |
| When one node is lost, can the remaining capacity handle the load? | Post-failure capacity, not just total nominal capacity |
| What happens when the old node returns? | Resynchronization before assuming an appropriate role |

Do not choose a topology merely because the label active-active sounds more available. The architecture must fit the characteristics of each workload and the state-preservation mechanisms the platform actually provides.

## 6. Quorum, Leader, Lease, and Fencing

### 6.1. Why Can't We Rely on Heartbeats Alone?

Heartbeats allow a node to observe that it has not received a response on time. However, missing a response could be because the peer died, the network link broke, the machine is overloaded, or the system paused.

Suppose node A cannot reach B. A cannot conclude from that observation alone that B has stopped all activity. B may still be connected to the target server and continue changing passwords.

If both claim to be the primary node, the cluster falls into **split-brain**: multiple sides simultaneously act as the authoritative source for the same state.

### 6.2. Quorum Determines the Authoritative Side

In a consensus design using majority voting, quorum requires more than half of the voting members to make a decision. With three voting members, the majority is two. When the network partitions into a group of two and a group of one, only the group of two can continue making decisions that require quorum under that protocol.

This does not mean every PAM deployment must have three identical appliances. The data store may use its own cluster mechanism; some designs use a witness under specific constraints. A witness is not automatically a vault replica capable of serving secrets. Voting roles must be distinguished from data storage and serving roles.

Tolerance to a single failure also depends on vote placement. Three voting members placed in the same fault domain provide no tolerance against losing that fault domain.

### 6.3. Leases Bound Ownership Duration

A lease is time-bounded ownership of a role or job. The owner must renew it according to the designed mechanism; when unable to renew, it is no longer permitted to continue acting as before.

For example, a rotation worker holds a lease for the account `svc-reporting`. The lease helps prevent another worker from picking up the same account during valid ownership. However, a worker that hangs and then wakes up could still resume executing old code if there are no checks and mechanisms to prevent late side effects.

Leases therefore do not replace all external operation safeguards.

### 6.4. Fencing Prevents the Old Owner from Continuing to Cause Side Effects

Fencing is a mechanism that prevents a node or worker that has lost ownership from continuing to write or control resources.

One approach is attaching a monotonically increasing generation number, often called a fencing token, to each grant of ownership. The system receiving operations accepts only currently valid tokens and rejects stale tokens. This works when the target resource or an authoritative intermediary actually validates the token.

Many target systems only provide a password-change operation and do not understand PAM fencing tokens. In that case, checking the token in an internal database is not enough to stop a password-change command that has already left the worker. The design needs appropriate measures such as revoking the old node's access paths, isolating it before role transition, or using exclusivity mechanisms supported by the target, combined with reconciliation when outcomes are uncertain.

**A new node must not be allowed to perform sensitive operations merely because a timeout expired, if the old node can still perform the same operation unchecked.**

### 6.5. Without Quorum, Which Operations Are Permitted to Continue?

The answer must reside in policy and platform capabilities. One design principle is not letting a component that lost authority independently grant new access or write credentials as if state were still normal.

For reading secrets, it is necessary to examine whether the read depends on the latest version, revoked permissions, TTL, or mandatory auditing. One cannot assume all read operations are safe simply because they do not modify data.

Some functions may continue in a predefined degraded mode. For example, existing sessions may continue or must terminate depending on proxy capabilities and monitoring policies. Every decision must have corresponding limits and evidence.

## 7. Which States Must Replication Preserve?

### 7.1. Credentials and Versions

For a managed account, data requiring tracking may include:

- Account identifier and target system.
- Current credential version and historical versions retained per policy.
- Update timestamp, verification status, and encryption key reference.
- Consumers that need to receive the new credential.
- State of an unfinished rotation.

One should not merely check that "the secret record exists on the standby node." It is necessary to verify whether that version matches target state and has sufficient metadata to continue the workflow.

### 7.2. Policies, Approvals, and Revocations

Replicas must preserve the ordering of policy changes. A request approved before an incident does not mean it is always permitted to open a session after the incident: the validity window may have expired, the account may have been locked, or access may have been revoked.

It is necessary to define when an approval is considered durably stored and when another node is permitted to use it. Returning "success" to the client before required state is preserved can create discrepancies that are hard to resolve after failover.

### 7.3. Leases, Locks, and In-Flight Jobs

Queues and workers must handle the situation where a job is reassigned after the old worker loses connectivity. A redelivered message must not automatically create an additional access grant or an additional password change.

Idempotency keys help identify the same request when a client or worker retries. However, merely recording an idempotency key inside PAM does not turn an external operation into an exactly-once transaction. It must be combined with execution state, target system capabilities, and reconciliation procedures.

### 7.4. Audit and Session Recording Data

Evidence may be stored in a different system from the secret store. When testing HA, both the content data and the link from the session to that data must be inspected.

For example, after failover the session list is still visible, but the session recording file resided on the failed node's disk. In that case, interface recovery does not equal evidence recovery.

Policy must specify acceptable audit lag, how gaps are detected, and behavior when evidence cannot be stored. If session recording is mandatory, the system must not silently open an unrecorded session and still report policy compliance.

### 7.5. Synchronous and Asynchronous

Synchronous replication may require a number of replicas to acknowledge before an operation is considered successful; that typically ties write latency and continued write availability to replica health per configuration.

Asynchronous replication can reduce latency on the write path, but the standby may not have received the latest changes when the source fails. The window of potentially lost data must be evaluated by state type.

Do not assign a single RPO to the entire system while ignoring that secrets, policies, jobs, and recordings have different storage paths. Nor should one infer "zero RPO for all of PAM" solely from a database with synchronous replication.

## 8. How Does a PAM Failover Unfold?

A controlled role transition sequence may include the following steps. Specific ordering and automation conditions must match the platform.

1. **Detect failure signals:** collect heartbeats, service status, dependency reachability, and client errors.
2. **Determine authority:** the coordination mechanism determines which side is eligible to decide to continue operations.
3. **Control the old owner:** prevent the old node from executing operations belonging to the lost role when the design requires fencing.
4. **Verify takeover node state:** data version, policies, key usability, certificates, and target connectivity must meet conditions.
5. **Switch role or traffic:** bring only eligible components into serving the corresponding operations.
6. **Reconcile jobs with uncertain outcomes:** especially rotations, secret checkouts, and target permission changes.
7. **Record evidence:** log who or what mechanism decided the transition, timestamps, and any remaining degraded states.

Failover is not necessarily a single button switching all of PAM from A to B. The API tier may shift traffic first, while rotation waits for reconciliation and part of recording is still recovering.

### Recovery Time Example

Suppose an exercise scenario sets an objective to restore new session opening within 90 seconds. This is only an illustrative target.

| Work Segment | Measured Time in an Exercise |
| --- | --- |
| Failure detection and confirmation | 12 seconds |
| Role establishment and old-node control | 18 seconds |
| New service ready with dependencies | 15 seconds |
| Client reconnects and opens new session | 10 seconds |
| Observed total for the selected flow | 55 seconds |

The 55-second result applies only to the measured scenario and flow. It does not prove rotation completes in 55 seconds or that old sessions were preserved. Work segments may overlap in real deployments; end-to-end experience timestamps must be used to draw conclusions.

RTO is the recovery time objective, while RPO is the data loss objective measured in time. For PAM, security invariants must also be verified: no out-of-policy grants appear, no two entities change the same credential without control, and no mandatory evidence trail is lost.

## 9. Critical Scenario: Failover Mid-Rotation

Suppose PAM manages the password of service account `svc-reporting` on a database. The vault currently holds version `v17`. A job starts transitioning to `v18`.

A simple logical workflow might be:

```text
Acquire job ownership
    -> Prepare change
    -> Change credential on target system
    -> Verify new credential
    -> Persist and finalize state per platform mechanism
    -> Update relevant consumers
```

Products may use different ordering and state persistence methods. What matters are the points where PAM and the target system are no longer inside a single atomic transaction.

### 9.1. Node Fails Before Sending the Password Change Command

If there is definite evidence that the operation was never sent and old ownership has been revoked, the system can return the job to an appropriate state for retry.

Merely receiving no response from the worker is not sufficient proof that the command was not sent.

### 9.2. Target Changed Password but Worker Did Not Confirm Completion

This is the uncertainty window. If the new worker fetches `v17` from the vault and assumes it is still the active credential, it may fail to log in. If it generates `v19` without controlling the old worker, both sides may continue overwriting each other.

Handling must rely on durably persisted job state, ability to verify credentials on the target, and an approved reconciliation mechanism. If verification is impossible, the account or job should be placed into a reconciliation-required state, corresponding access policies applied, and an alert raised.

Reconciliation does not mean infinitely trying passwords or using an uncontrolled shared administrative account. A reconciliation account, if any, needs its own scoped permissions, auditing, and protection.

### 9.3. Vault Has the New Version but Consumers Have Not Updated

The credential may be valid on the target and in the vault, yet the application still uses the old version. The cluster needs to track each consumer's update status rather than marking the entire workflow complete as soon as the vault write succeeds.

This case shows that application availability depends on the entire integration chain, not solely on the ability to fetch a secret.

### 9.4. Invariants to Preserve

- An account must have only one entity permitted to perform the change step at the corresponding time.
- Uncertain outcomes must be identified and reconciled before proceeding in ways that could cause conflicts.
- Retries must be tied to job identifiers and state checks, rather than blindly repeating the password change command.
- Audit must link the request, actor, version, and verification result without logging plaintext secrets.

This is the core of HA for rotation: continuing the workflow correctly when failures occur, not merely launching more workers.

## 10. Open Sessions, New Sessions, and Degraded Mode

### 10.1. Open Sessions

If the proxy holding a connection stream stops, the session may be disconnected. Intact recovery depends on mechanisms supported by the product and protocol; session migration must not be assumed.

If the proxy remains running but loses the control plane, it is necessary to know how it handles grant expiration, revocation requests, command restrictions, and session recording. A session continuing past its granted duration can introduce risk even if the user notices no interruption.

### 10.2. New Sessions

Opening a new session usually requires authentication, checking current policy, retrieving a valid credential, and initializing auditing. If a mandatory condition is not met, the system must return a clear failure or degraded state according to policy.

System errors must not be turned into default access grants. An emergency access path is a pre-designed procedure with accountable owners and evidence, not an implicit behavior when a cluster loses connectivity.

### 10.3. Illustrative Behavior Matrix

| Condition | Question That Must Be Answered Before Operations |
| --- | --- |
| Loss of one API node | Does the client retry automatically, and can the old request be executed twice? |
| Loss of one proxy | What happens to sessions on that proxy, and where are new sessions routed? |
| Loss of vault write authority | Which operations are blocked, and what message is returned? |
| Recording store unable to write | Are new sessions blocked, where is the buffer bounded, and what happens when full? |
| Identity or MFA service outage | Who is still permitted access under approved emergency procedures? |
| Loss of connectivity to target | Are PAM errors distinguished from target resource errors? |
| Unsynchronized policy | Is the node permitted to grant new access and based on which version? |

The matrix must not be treated as an excuse to relax policy during an incident. It is a way to turn security requirements into pre-testable behavior.

## 11. Cluster Health Must Be Measured by Business Function

A running process is not guaranteed to serve PAM requests. Observation layers can be distinguished:

- **Liveness:** is the process alive and responding at a minimal level?
- **Readiness:** is the node eligible to receive the intended type of traffic?
- **Role state:** is the node leader, follower, standby, or resynchronizing?
- **Authority and consistency:** does the node have quorum or required authority conditions, and do data and policies meet serving bounds?
- **End-to-end capability:** can a test account complete the authorization flow, open a session, or retrieve a secret per policy?

Liveness must not replace readiness. A node still responding on a health endpoint yet unable to use keys to open the vault may not be eligible to serve secrets.

Conversely, continuously restarting every node solely because a transient dependency failed can make an incident worse. Restart, drain/removal from traffic, and role transition actions must serve distinct purposes.

### Signals Worth Monitoring

| Signal Group | Example Values to Observe |
| --- | --- |
| Roles and coordination | Leader election count, authoritative members, lease renewal failures |
| Replication | Replica lag, sync state, log apply errors |
| Vault and keys | KMS/HSM reachability, decryption errors, vault seal/unseal state |
| Access | Session open success rate, secret retrieval latency, errors by category |
| Rotation | Stuck jobs, reassigned jobs, unreconciled accounts, un-updated consumers |
| Evidence | Audit write lag, recording errors, buffer capacity, and data gaps |
| Infrastructure | Inter-node network, disk space, clock skew, expiring certificates |

Logs and metrics themselves must also avoid containing secrets. Job, session, internal account identifiers, or credential versions can be used to correlate events; passwords do not need to be logged to prove failover.

Synthetic checks must use test identities and resources with limited privileges. Repeated health checks using a production administrative account can introduce extra risk and cause unintended side effects.

## 12. Fault Domain Distribution and Post-Failure Capacity

### 12.1. Avoid Shared-Failure Dependencies

When placing nodes, inventory at minimum:

- Virtualization hosts or host groups containing the nodes.
- Power sources, racks, switches, and network paths.
- Storage systems shared by the nodes.
- Identity, key, certificate, and name resolution services.
- Paths to target systems and evidence stores.
- Configuration deployment or update pipelines that could impact all nodes simultaneously.

A misconfiguration automatically pushed to every node can cause a cluster-wide outage even if hardware sits across separate domains. HA requires both change isolation and configuration recovery capabilities.

### 12.2. Remaining Capacity Determines Whether Load Can Be Absorbed

Suppose there are two proxies, each verified to sustain 400 concurrent sessions under specific test conditions. Current total running load is 600 sessions. If one proxy is lost, the remaining proxy lacks sufficient capacity to sustain equivalent load or reopen all dropped sessions.

This is an illustrative example, not a product specification. Actual capacity depends on protocol, recording resolution, bandwidth, encryption, operation types, and target resources.

HA planning must account for post-failure load, maintenance load, and reconnection spike load. There should be queue limits, admission control, and predefined prioritization for emergency needs.

### 12.3. Do Not Stretch a Cluster Across Sites Merely by Opening Networking

Distance and latency can affect coordination mechanisms, write times, failure detection, and the ability to achieve quorum. A topology that works well on a local network does not automatically meet requirements when stretched across multiple sites.

Use platform-supported topologies, place voting members according to the failure model, and distinguish internal failover from DR activation. In some architectures, a local HA cluster paired with a separate DR system is clearer than trying to turn every node everywhere into a single write cluster.

## 13. Protecting the PAM Cluster Itself

A PAM cluster concentrates sensitive privileges, so the cluster's internal network must not be assumed trustworthy merely because it sits in the same data center.

### Node Identity and Inter-Node Connectivity

Each node needs a verifiable identity. Synchronization and coordination channels must be protected for confidentiality, integrity, and authentication appropriate to the design, such as via certificates and mTLS when supported by the platform.

Node join procedures must verify the source, issue appropriately scoped identities, and log audit events. A rogue node joining the cluster can pose greater risk than a normal client because it may access internal state or sensitive material.

### Administrative Privilege Separation

Cluster administrators should not necessarily be able to read all secrets or approve permissions for themselves. Member management, policy management, credential usage, and evidence viewing should be separated.

Similarly, rotation workers only need permissions on their assigned accounts or systems. Do not grant a global administrative account to every worker merely so they can substitute for one another.

### Keys and Certificates

Redundancy must include the ability to use valid keys and handle expiring certificates. Rotating certificates or keys requires considering both compatibility across nodes and recoverability of historical data.

Do not copy private keys onto unprotected shared files to "make failover work." If the key mechanism requires recovery material, protect recovery material under dedicated procedures.

### Node Revocation

A node removed from the cluster must have its identity, dependency access, and target system permissions revoked according to the granted scope. Removing it from a load balancer pool is not enough to stop it from continuing to operate.

For a node returning after failure, determine whether it is still trustworthy, synchronize state via standard mechanisms, and admit work only after conditions are met. Do not blindly copy data from an old node into the authoritative source.

## 14. Exercises and Evidence Collection for a PAM Cluster

An exercise should clearly define a hypothesis before injecting a fault. For example: "losing one API node creates no duplicate approvals and clients can open new sessions within the set objective."

Execute in a test environment or approved scope. Do not use production secrets in learning examples, and do not arbitrarily shut down production nodes to test theory.

### 14.1. Preparing the Test

Record the topology, current roles, configuration versions, expected limits, and test resources. Create at least three independent observation streams:

1. A new session request through appropriate policy and approval.
2. A running session with session ID and recording evidence state.
3. A rotation job on a test account with a verifying consumer.

Synchronize time recording across observation sources. Do not store secret values in reports; use versions or reference identifiers.

### 14.2. Scenarios Worth Proving

| Scenario | What to Observe | Security Criteria Paired with Availability |
| --- | --- | --- |
| Stop API process | Client rerouting, time to open new session | Already-received requests are not executed twice |
| Loss of writer node | Role election or transition, data freshness | Old node loses write permission before causing conflicts |
| Network partition between members | Which side holds authority, response of the other side | Two sides do not write concurrently without control |
| Stop proxy with running sessions | Fate of old sessions, path for new sessions | Session recording or grant duration is not bypassed |
| Loss of recording store | Buffer, alerts, and session admission behavior | Policy is enforced properly when evidence cannot be saved |
| Interrupted rotation | Target, vault, job, and consumer state | Uncertain outcome is reconciled before proceeding |
| Old node returns | Sync and work admission conditions | Expired leases or invalidated policies are not resurrected |

For partitions, pay attention to a node isolated from the cluster that can still reach target systems. This scenario differs from powering off a node and commonly exposes fencing gaps.

### 14.3. Minimum Evidence

A technical report may record:

```yaml
scenario: leader-network-partition
environment: pam-lab
request_id: req-lab-1042
credential_reference: svc-reporting
credential_version_before: v17
credential_version_after: v18
old_owner: rotation-a
new_owner: rotation-b
observations:
  old_owner_blocked: true
  new_request_completed: true
  uncertain_rotation_jobs: 0
  required_audit_available: true
secrets_included: false
```

This is an illustrative exercise evidence sample, not a PAM configuration. Values such as `true` or `0` may only be recorded when backed by supporting observations; attach log references, timestamps, sessions, or appropriate state checks.

To conclude, compare results against initial objectives and document limitations. One passing scenario does not replace testing every failure domain, session type, or account type.

## 15. Common Misconceptions

**"Having two nodes means HA."** Two nodes can fail together due to power, storage, DNS, or configuration. Business paths must be proven functional under the chosen failure mode.

**"The load balancer sees the TCP port open, so the node is ready."** An open port does not prove updated policies, keys, or the vault are ready. Readiness must match the request type.

**"Active-active means every node can change the same secret."** Concurrent serving does not eliminate the need for write coordination, ownership control, and handling of external side effects.

**"Lost heartbeat means the other node is dead."** The other node may only have lost cluster communication while still reaching target systems. Authority and fencing must be evaluated.

**"A vault replica replaces backups."** Replication can also propagate bad changes or accidental deletions. Backups and restore testing address a different set of risks.

**"Once failover succeeds, all sessions continue."** An open connection may be tied to the lost proxy. Existing sessions and new requests must be measured separately.

**"If audit is unreachable, let users in first."** Behavior when evidence is unavailable must be defined in advance. Do not silently lower security conditions during recovery.

**"When the old node returns, immediately put it back into traffic."** The node must be verified for identity, synchronization, and role before serving, especially if stale jobs or leases remain.

## 16. Self-Check Exercises

### Scenario 1: Two Active APIs, Single-Machine Vault

An organization has two API nodes behind a load balancer but only one vault host. When the vault machine fails, the API still serves the login page but cannot issue credentials.

Explain why this is not yet HA for administrative access workflows. Draw the dependency path from a session open request to the secret and identify the components needing redundancy evaluation. Distinguish interface liveness from business recovery.

### Scenario 2: Primary Node Loses Internal Network

Node A loses communication with other members but can still reach the target database. Node B is selected to take over rotation. A holds a password-change command whose completion is unknown.

Identify the evidence needed before B makes a new change. Analyze why a simple timeout is insufficient and why an idempotency key in a queue does not by itself prevent A's command from affecting the target.

### Scenario 3: Session Continues but Recording Stops

A proxy preserves a session after losing connectivity to the recording store. It buffers temporarily to local disk, but capacity lasts only for a limited duration.

Propose the states to display, alerts, and behavior when the buffer fills under a hypothetical policy. Specify the data to collect to verify that the session remained policy-compliant, even when the user experienced no interruption.

### Scenario 4: RTO Met but Credentials Inconsistent

After an exercise, the operations team reports new sessions opening in 40 seconds, meeting the 60-second objective. However, a service account has a password on the target different from the version marked current in the vault.

Explain why one cannot yet conclude the cluster meets operational objectives. Determine which state the account must enter under organizational procedures, who handles reconciliation, and what evidence proves proper recovery.

## 17. Key Takeaways

A PAM cluster combines multiple components with distinct state characteristics: API, policy, vault, proxy, rotation, and evidence stores. Each component requires fault tolerance and serving conditions suited to it.

Evaluate a cluster by three simultaneous outcome groups: which business operations recover and in what time; which sensitive states remain consistent and authoritative; and what evidence remains sufficient to explain every access grant and credential change.

When designing or operating, always pair "which node takes over?" with "why does that node have authority to take over, how was the old node controlled, and how are jobs with uncertain outcomes reconciled?". That is the foundation for building high availability for PAM while preserving least privilege, credential control, and auditability.
