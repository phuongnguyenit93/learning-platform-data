# Vault Replication in PAM Systems

## 1. Why Does the Vault Need Replication?

In a Privileged Access Management (PAM) system, the vault protects administrative credentials, service account passwords, SSH keys, and information that grants access to sensitive infrastructure. The vault also stores policies defining who may retrieve credentials, authorization conditions, and the state of secret management operations.

If the data center hosting the vault goes down, the impact is not merely "unable to view passwords." A service may fail to retrieve credentials to start up, rotation tasks may halt mid-flight, and the incident response team may be unable to open the administrative sessions required to restore systems.

**Vault replication is the process of maintaining copies of vault data and state across other components according to a predefined consistency mechanism.** The goal is to enable the system to continue providing controlled access when a component or site suffers an outage.

A sound replication design must answer simultaneously:

- What does the replica contain, and what does it not contain?
- When is a change considered durable?
- Which types of requests can the replica serve?
- Who holds authority to decide a role transition?
- After switching, do credentials, policies, and rotation states still match the target systems?
- Is evidence of access and permission changes still recorded?

In this lesson, "vault" refers to PAM's secret storage and management component. Architectural principles are presented generally. The dedicated section on HashiCorp Vault uses exact product mechanism names; do not assume all PAM products behave identically.

## 2. Distinguishing Replication, High Availability, Backup, and Disaster Recovery

These concepts are related but do not replace one another.

| Concept | Core Question | Typical Approach | Limitations to Remember |
| --- | --- | --- | --- |
| Replication | How to maintain multiple copies of state? | Copying changes between nodes or between clusters | Can also replicate bad changes or accidental deletions |
| High availability — HA | How to continue serving when a component fails? | Multiple nodes, failure detection, traffic/role switchover | Nodes in the same site can still fail simultaneously |
| Backup | How to recover data from an earlier point in time? | Snapshots or copies with history, retention, and restore testing | Restoration usually takes time; latest backup may lack recent changes |
| Disaster recovery — DR | How to restore service after a major outage? | Standby infrastructure, replication/backups, runbooks, staff, and drills | Having standby data is not enough to have usable service |

For example, three vault nodes running in one server room tolerate a single server failure under an appropriate design. If the entire server room loses power and the backup power system depends on the same feed, node count does not solve that shared failure.

Similarly, a replica continuously receiving changes may immediately receive an erroneous secret deletion performed by an administrator. Returning to the state before deletion still requires protected history or backup mechanisms.

For PAM, recovery criteria must extend to business behavior: authorized users obtain needed credentials or open granted sessions, users whose access was revoked continue to be denied, and those operations generate evidence.

## 3. Two Common Replication Tiers

### 3.1. Intra-Cluster Replication

A cluster may consist of multiple nodes maintaining state jointly through a storage backend. When the backend uses a consensus mechanism, nodes participate in voting on accepted state.

For a group of N voting nodes using majority voting:

```text
quorum = floor(N / 2) + 1
```

Three voting nodes require at least two nodes for a majority; five voting nodes require at least three. This calculation applies to voting nodes of the consensus group, not to every node appearing in a deployment diagram.

Failure distribution matters as much as node count. If two of three voting nodes sit in the same failure domain, losing that domain can cost the group its quorum. A remote node without voting rights also does not automatically increase fault tolerance under the formula above.

In HashiCorp Vault, Integrated Storage uses a consensus protocol to replicate data among nodes within the same cluster. This mechanism provides storage and HA inside a cluster; it should not be called a DR relationship between two independent clusters. See [Integrated Storage](https://developer.hashicorp.com/vault/docs/concepts/integrated-storage).

### 3.2. Inter-Cluster Replication

At this tier, cluster A and cluster B have separate storage, operational lifecycles, and recovery roles. Data is transmitted over a replication link according to product capabilities.

A controllable model is:

```mermaid
flowchart LR
    C[PAM clients and workloads] --> E[Service endpoint]
    E --> A[Serving Cluster A]
    A -->|Replication| B[Standby Cluster B]
    A --> LA[Audit at A]
    B --> LB[Audit at B]
    LA --> S[Independent evidence store]
    LB --> S
```

The diagram shows logical paths only. It does not mean the endpoint is automatically permitted to switch to B, or that B already holds authority to serve all APIs. Role transition mechanisms must be designed separately.

Each cluster may also need internal HA. A standby cluster with only one node can become a single point of failure immediately after being brought into service.

## 4. Scoping What Data Is Replicated

Do not use "replication is enabled" as proof that all of PAM has a complete copy. Build a matrix of data, replication mechanisms, and verification methods.

| State Group | What Must Be Identified | Risk When Missing or Lagging |
| --- | --- | --- |
| Secrets and versions | Values, metadata, versions, delete/destroy state | Standby returns stale credentials or lacks secrets |
| Policies and permissions | ACLs, group mappings, grant conditions | New permissions fail to take effect or revoked permissions persist |
| Auth configuration | Auth methods, roles, trust, and IdP dependencies | Secrets exist, yet users/workloads cannot log in |
| Tokens and leases | Whether replicated and in which cluster valid | Tokens rejected, leases expired, or lifecycle unmanageable |
| Rotation and reconciliation | Schedules, job ownership, in-flight step status | Two jobs rotate the same password or miss a rotation |
| Keys and seal | Startup mechanism, KMS/HSM permissions, decryption capability | Data exists, yet cluster cannot unseal |
| Audit and evidence | Write location, storage location, post-incident retrieval | Access restored, yet audit history missing |
| Operational config | TLS certs, DNS, LB, firewalls, plugins, connectors | Cluster healthy, yet clients or targets cannot connect |

This matrix is an assessment checklist, not a guarantee that every product replicates every row.

In particular, separate **in-vault state** from **out-of-vault state**:

- The vault may store an account's password, while the actual account resides on a database or server.
- The vault may store KMS configuration, while KMS IAM permissions and availability reside outside vault storage.
- The vault may write audit events, while the central audit store has its own lifecycle and protection mechanisms.
- PAM may reference a session recording, while video or session streams reside in another service.

A vault replica is only valuable when required dependencies also function and relationships among them remain accurate.

## 5. Synchronous and Asynchronous Models

### 5.1. Synchronous Replication

In a synchronous design, returning success to a write operation depends on required replicas acknowledging the change under the system's contract.

The advantage is reducing the window of acknowledged data that has not yet reached the mandatory replica set. In return, network links or acknowledging members can affect write latency and write availability.

One must not infer that "synchronous" guarantees zero RPO for every failure. It is necessary to know clearly:

- Does acknowledgment come from memory or durable storage?
- Which replicas are included in the acknowledgment condition?
- Is the fault-tolerance scope one node, one cluster, or an entire region?
- Is there a degraded operating mode that alters the acknowledgment condition?

### 5.2. Asynchronous Replication

In an asynchronous design, the source system may acknowledge a write before a remote replica receives and applies the change.

This model reduces the direct dependency of writes on remote links, but creates a time window where source and replica do not yet share identical state.

Illustrative example:

```text
10:00:00  Source acknowledges write of policy version 18.
10:00:02  Source acknowledges write of secret version 42.
10:00:03  Source stops operating.
10:00:03  Standby has applied up to policy 18, secret 41.
```

The standby may have the new policy yet still lack the latest secret. Systems with different transaction ordering or batching mechanisms will behave differently; the example above merely demonstrates that one cannot look at a "link connected" signal and conclude all business data is synchronized.

For workloads needing read-after-write, it must be known whether reads on a replica guarantee seeing just-written changes. Bounded retries, routing back to source, or product consistency mechanisms may be part of the design. Do not solve this by bypassing permission checks when a replica lacks fresh state.

### 5.3. Lag Is a Signal, Not a Complete Conclusion

Useful metrics include link status, apply lag, backlog, change generation rate, processing rate, and last progress timestamp.

Only compare log indices or sequence numbers if product documentation confirms they belong to the same relationship and are comparable. An index within a Raft group does not automatically carry the same meaning as an index in an inter-cluster replication relationship.

A record count difference also does not automatically convert into seconds of data loss. To evaluate actual RPO, correlate acknowledged write markers with verified recovered state markers.

## 6. Setting RPO and RTO for Privileged Access

**RPO — Recovery Point Objective** is the target for acceptable data loss window upon recovery.

**RTO — Recovery Time Objective** is the target for the time required to bring a service back to an agreed usable level.

For PAM, targets should be set by workflow, not merely by vault process:

| Workflow | Example Hypothetical Target | What to Measure in Drills |
| --- | --- | --- |
| Secret retrieval for critical workloads | RTO no more than 10 minutes | When the workload retrieves the secret and connects successfully to target |
| Operator access revocation | RPO no more than 1 minute | Whether revocation change exists and actually blocks access at recovery point |
| Admin account rotation | No dual writers permitted | Owner state and credential match with target system |
| Evidence persistence | Restore audit write path before reopening normal admin flows | Write and retrieve test events from the new cluster |

The figures above are exercise data, not default recommendations for every organization. Real targets must reflect system criticality, product capabilities, and operational conditions.

RTO typically comprises multiple components:

```text
Measured RTO =
    detection time
  + assessment and decision time
  + old-source isolation time
  + role transition time
  + endpoint/client switchover time
  + business verification time
```

Activities may overlap, so the sum above is an analytical breakdown rather than a mandatory formula for every measurement.

A promotion taking a few seconds does not mean PAM's RTO is only a few seconds. If clients retain stale DNS caches or the new system cannot reach the database, the access flow has not yet recovered.

## 7. Reference Architecture for a PAM Vault

Suppose an organization has two sites, A and B. A serves primarily; B recovers when A is lost.

A design may include:

1. Each site has a vault cluster with sufficient internal HA per product design.
2. A replicates data to B using a supported replication relationship.
3. Clients access through an endpoint with planned switchover, timeouts, and retries.
4. Recovery management paths are restricted to authorized operations personnel.
5. Both sites have network paths to IdP, KMS/HSM, target systems, and audit stores as required by each flow.
6. Backups with history are protected independently from the replication stream.

Independence must be checked at physical layers: power, network, infrastructure admin accounts, key services, and storage domains. Two clusters at two IP addresses can still depend on the same network device or the same compromised administrative credential.

The replication link must protect confidentiality and mutual authentication using product-supported mechanisms. Permissions to set up, modify, or tear down replication relationships are sensitive privileges requiring least privilege, proper approval, and auditing.

Do not use the same unrestricted high-privilege account for everything: daily operations, configuring replication, promoting DR, editing policies, and reading secrets. Separating these responsibilities reduces the blast radius of operator error or account compromise.

## 8. Product Example: Three Mechanisms in HashiCorp Vault

Intra-cluster mechanisms and two inter-cluster replication types in HashiCorp Vault must be distinguished.

| Mechanism | Scope and Goal | Key Points to Understand |
| --- | --- | --- |
| Integrated Storage | Replicating storage among nodes in the same cluster | Supports internal HA; does not itself create an independent DR cluster |
| DR replication | Preparing a standby cluster to replace the source | DR secondary does not serve normal client requests before promotion |
| Performance replication | Distributing some processing to clusters closer to clients | Not a complete replacement for DR |

DR replication and performance replication are features within product/licensing tiers published by HashiCorp; do not assume any given installation includes both features. Inter-cluster relationships propagate changes asynchronously. See [Vault Enterprise replication](https://developer.hashicorp.com/vault/docs/enterprise/replication).

### 8.1. DR Replication

A DR secondary holds a copy for recovery, including source token and lease state per Vault's mechanism. The secondary must be promoted before accepting normal client traffic. Vault does not automatically decide to promote a DR secondary.

This mechanism helps maintain authentication state when moving to the recovery cluster, yet token expiration, TTLs, connectivity, and external system states must still be verified. Replication also does not replace historical backups. See [Disaster recovery replication](https://developer.hashicorp.com/vault/docs/enterprise/replication/disaster-recovery).

### 8.2. Performance Replication

A performance secondary can handle some requests locally, but tokens and leases are managed locally per cluster; not all state is replicated as in the DR model. Writes to replicated data typically need forwarding to the primary, while local mounts have distinct behavior.

Therefore, do not treat a performance secondary as a DR secondary capable of replacing the source without assessing state differences. See [Performance replication](https://developer.hashicorp.com/vault/docs/enterprise/replication/performance).

The architectural lesson is to inventory **request types**, **data types**, and **validity scope** of credentials/tokens. The label "secondary" alone does not tell you what a cluster can do.

## 9. Replication and Rotation Correctness

Rotation has at least two sides that must stay consistent:

- The credential the vault considers current.
- The credential the target system actually accepts.

In addition, there are task ownership, verification status, execution timestamp, and workloads consuming the credential.

### 9.1. Post-Incident Credential Skew Scenario

Consider the password of service account `svc-reporting` on a test database. W1 and W2 are version labels, not password values.

```text
t0: Vault A and Vault B know version W1; database accepts W1.
t1: Rotation coordinator at A changes database to W2.
t2: A records W2; change has not yet been applied at B.
t3: A is completely lost.
t4: B is switched to serve and still knows W1.
```

At this point, reading the secret from B may succeed at the API layer, yet the application using W1 still fails to log into the database.

This cannot be reliably solved by "replicating back from A" while A has not recovered. Nor should an uncontrolled extra rotation be triggered to mask symptoms.

Affected accounts must be handled according to an approved reconciliation runbook:

1. Identify the last rotation task that may have modified the target system.
2. Pause or lock coordination for the specific affected account to prevent concurrent writes.
3. Use an authorized recovery channel to inspect or establish a new credential according to target system capabilities.
4. Update the authoritative vault and verify login using a minimal operation.
5. Allow workloads to fetch the correct version; revoke old credentials when target mechanisms allow and per procedure.
6. Re-enable the rotation schedule after confirming state alignment with evidence.

Do not store passwords in tickets, logs, or result screenshots. Evidence can use account ID, version ID, timestamp, operation ID, and verification result.

### 9.2. Ensuring a Single Coordinator per Account

Two vaults having identical data does not mean two coordinators are allowed to rotate the same account simultaneously.

A useful operational principle is: **at any given time, each managed account has only one entity authorized to perform rotation/reconciliation.**

Enforcing that principle depends on the product: leadership mechanisms, distributed locks, fencing tokens, connector controls, or permissions on the target system. If a mechanism is called "fencing," it must be proven that the old side truly cannot continue writing; a dashboard label is not enough.

During role transition, a controlled rotation pause may be preferable to letting two coordinators run concurrently. Pauses should be monitored, bounded, and paired with handling plans for expiring or suspected-compromised credentials.

## 10. Preventing Split-Brain When Links Break

Split-brain in this operational context occurs when both sides consider themselves authoritative and produce incompatible changes.

For example, A can still reach the database but cannot reach B. The team at B sees A "unreachable," promotes B, and resumes rotation. If A still retains permission to change passwords on the same database, both sides can overwrite each other's results.

Observing that A is unreachable from one location does not prove A has stopped operating.

Before granting B write authority, there must be designed evidence of isolating or revoking A's authority. Measures may involve network paths to target systems, service state, connectors, coordinator permissions, or product-supported fencing mechanisms.

Isolation must cover all paths capable of changing state. Simply switching user DNS to B does not cut off background jobs at A.

Two situations must also be distinguished:

- **Partition within a consensus group:** quorum and storage protocols decide which side may still write.
- **Role transfer between two clusters:** replication transition rules and operational measures are required; do not assume cluster A's quorum resolves cluster B's authority.

In a single-authoritative-writer design, if safe transfer of write authority has not been proven, maintain a restricted state per runbook and use prepared emergency channels for mandatory needs.

## 11. Planned Failover Procedure

Planned switchover fits site maintenance or service migration. Because the source is still healthy, there is an opportunity to drain in-flight changes and verify state before switching.

### Step 1 — Lock Scope and Success Criteria

Clearly identify the outgoing cluster, incoming cluster, client groups, privileged accounts, and target systems in scope.

Success criteria must include verifying valid access flows, denying invalid access, rotation state, and audit paths. Record start timestamp and approver.

### Step 2 — Check Target and Dependencies

Check standby cluster health, ability to unseal/open vault, capacity, replication, clocks, TLS, IdP, target systems, and audit.

Do not check TCP connectivity alone. For critical dependencies, verify corresponding functionality using a restricted test identity.

### Step 3 — Control Changes

Per runbook, pause or limit changes that could create inconsistency during the switchover window: running rotations, sensitive secret issuance tasks, and policy edits.

Do not apply identical pause rules to every product. Know which mechanisms guarantee ordering automatically and which require manual coordination.

### Step 4 — Verify Data Markers

Record the change marker acknowledged by the source, apply status at the target, and measurement limitations. Use a canary object containing no real secrets to confirm required state.

"All charts are green" is insufficient without knowing what point in time those charts reflect.

### Step 5 — Switch Authority and Endpoints

Execute product-supported demote/promote or switchover procedures; verify the old source has lost relevant write authority before enabling writes on the new target.

Switch endpoints and handle existing connections, caches, retries, and client pinning. Do not treat DNS changes as the entirety of failover.

### Step 6 — Verify and Resume Normal Operational Cadence

Run controlled tests for login, secret retrieval, denying unauthorized access, connecting to a test target, and audit logging.

Re-enable rotation in priority order after confirming single-writer authority. Close the switchover window only when business criteria pass, not merely when the role-switch command returns success.

## 12. Emergency Failover When the Source Is Unreachable

In a real incident, the source's exact final change is not always known. Decisions must state what is known, what is unknown, and what risk is accepted.

A minimal decision record can follow this template:

```yaml
# Illustrative operational record template; not a vault product configuration.
incident_id: PAM-DR-EXERCISE-021
source_cluster: site-a
candidate_cluster: site-b
source_last_confirmed_reachable: "2026-01-15T10:00:03Z"
replica_observation_time: "2026-01-15T10:00:10Z"
replica_last_verified_canary: canary-1042
source_fenced: true
fencing_evidence_ref: exercise-evidence-021-fence
possible_unreplicated_changes:
  - privileged-policy-changes
  - rotations-in-flight
decision:
  authorized_by: exercise-incident-lead
  action: promote-according-to-approved-runbook
validation_required:
  - permitted-access
  - denied-access
  - target-credential-consistency
  - audit-pipeline
```

Do not include promote tokens, credentials, or secret data in this record.

After failover, prioritize checking groups prone to skew:

- Credentials recently rotated or reconciling before the incident.
- Permissions recently granted or revoked.
- Expiring tokens/leases and workloads needing renewal.
- Accounts with tasks running from the old site.
- Objects whose replication status could not be verified.

For information lacking evidence, explicitly record "unknown" rather than converting it to "synchronized." If an account's risk is too high, access may need restriction or reconciliation before reopening under incident response decisions.

Emergency procedures must have a break-glass channel independent of the failed component, yet emergency privileges still require bounds, monitoring, revocation, and post-use review.

## 13. Failback: Returning the System to Target State

Failback is not just pointing DNS back to the old site.

After B has accepted writes, B may contain changes that A lacks. Returning A to service from stale state can lose new policies, serve old credentials, or reactivate jobs already moved to B.

General sequence:

1. Keep A out of write-serving paths during evaluation.
2. Establish that B is currently the authoritative state source.
3. Inspect A's infrastructure health and incident root cause.
4. Return A to standby role under B using product-supported procedures; resynchronization or reinitialization of target data may be needed per runbook.
5. Verify data, dependencies, and permissions at A.
6. If roles must move back to A, execute a planned switchover with explicit success criteria.

Do not manually merge two vault datasets by copying files or picking the "newer copy" by file modification timestamp. Encryption systems, consensus storage, and replication have strict contracts; out-of-contract actions can produce invalid state.

If both sides are found to have modified the same account, treat it as an inconsistency requiring reconciliation and evidence analysis. Do not treat a successful resync as proof that all credentials on target systems match.

## 14. Monitoring to Know Whether a Replica Can Recover

Monitoring objectives do not stop at "replication connected."

| Signal Group | What to Observe | Meaningful Action |
| --- | --- | --- |
| Link | Disconnects, auth errors, TLS errors | Inspect network path, trust, and error start time |
| Progress | Apply state stalled, growing backlog | Distinguish idle source from stuck replica |
| Capacity | Disk, IOPS, CPU, memory, bandwidth | Address cause preventing replica from keeping up |
| Internal HA | Quorum, failed nodes, seal state | Assess whether target can serve after promotion |
| Dependencies | IdP, KMS/HSM, managed targets, audit | Verify business flows and prepare recovery paths |
| Operational safety | Both sides running rotation, unexpected role changes | Prevent concurrent writes and verify decision validity |
| Evidence | Audit lag or dropped events | Restore evidence pipeline and record gaps |

Alert thresholds must tie to recovery objectives. For instance, if a flow's RPO is one minute, an alert firing after hours does not help meet that goal. However, do not take "lag reports 20 seconds" as conclusive proof that total data loss risk is only 20 seconds.

A canary should be a dedicated object containing no real credentials and having minimal policy. A test code can be updated at the source, checked on the replica through a supported interface, and the observation timestamp recorded. For replicas that do not permit reading application data before promotion, use appropriate telemetry or verify during drills.

A canary proves only its own scope. A KV canary does not automatically prove tokens, leases, local data, policies, or session recordings are protected.

## 15. Protecting Replication Permissions and Evidence

### 15.1. Least Privilege for Operations

Identities configuring replication, identities performing role transitions, and workload identities have different needs.

A workload needing to read secrets should not have permission to alter topology. A health monitor does not by default need to view secret values. A failover approver does not necessarily hold recovery key material.

If the system supports JIT/JEA, sensitive operational privileges can be granted only within an approved window and scoped to required actions. This granting mechanism must also have a plan when the IdP or normal management channel fails.

### 15.2. Recovery Material and Keys

It is necessary to know by which mechanism the standby cluster unseals the vault, which key resources it depends on, and who has permission to use them.

Do not treat recovery keys, unseal keys, KMS credentials, and DR operation tokens as interchangeable. Exact names and functions depend on product/configuration. The runbook must specify required material types and controlled storage practices.

Drills must verify usability of the recovery mechanism, not merely inventory that "an envelope exists" or "a secret contains keys." If recovery material can only be retrieved from the failed vault itself, the recovery chain may suffer a circular dependency.

### 15.3. Audit Independent of Source Survival

Store decision details, role transitions, operators, and verification results where they remain retrievable when the source is gone.

Sufficient identifiers should exist to correlate events across clusters, PAM gateways, rotation coordinators, and target systems. Time synchronization aids analysis, but does not replace operation IDs or request IDs.

Evidence does not need to contain secrets. Fields such as account ID, policy version, cluster ID, timestamp, operation, outcome, and approval reference are usually more appropriate than password screenshots.

## 16. Lab Exercise: Proving Recoverability

The exercise uses an isolated environment, test accounts, and product-supported replication mechanisms. Do not use production credentials.

### 16.1. Preparation

Prepare two clusters or two roles under a licensed/supported model, a test target system, an authorized secret-reading account, and an identity without permission to read that secret.

Create test objects:

- A dummy secret with a version ID.
- A policy allowing identity A to read the secret.
- An identity B denied read access.
- A target account whose credential can be verified with a minimal operation.
- A canary with a changing code and recorded timestamp.
- An audit collection destination for both sides.

Lock in hypothetical RPO/RTO targets before starting. Document which data parts are or are not covered by the replication mechanism under test.

### 16.2. Single-Node Failure Test

Perform a controlled stop of one node in the serving cluster per lab procedure. Verify whether the cluster remains responsive and measure actual interruption duration.

The goal is distinguishing intra-cluster node failover from inter-cluster DR. Do not promote the standby cluster merely because a single node was already handled by internal HA.

### 16.3. Replication Link Interruption Test

Perform a controlled break of the link between both sides while keeping observability intact.

Write a canary change at the source if the model permits; observe backlog, alerts, and replica behavior. Check which flows continue serving and which depend on the source.

Do not promote just to test "if it works" without isolating source write authority per design.

### 16.4. Planned Switchover Test

Restore the link, wait for progress, and verify data markers. Execute the planned switchover procedure outlined above.

After switching, perform these verifications:

| Check | Expected Result |
| --- | --- |
| Identity A reads secret | Succeeds per policy |
| Identity B reads secret | Denied |
| Test workload uses credential | Connects to target system |
| Test modification operation | Executed only by authoritative side |
| Audit of permitted and denied ops | Retrievable at evidence store |
| Client with stale connection/cache | Behavior recorded and handled per design |
| Test rotation after re-enabling | Completes once, credential matches target |

### 16.5. Credential Skew Scenario Test

In the lab, create a replication outage window and perform a rotation on a test account under a controlled scenario. The goal is creating the state "target changed but replica unaware" if the product/model allows.

Execute failover per runbook, then demonstrate why a successful secret-read API call is insufficient. Use the product's reconciliation workflow to bring the account back into alignment.

If the environment does not allow safe reproduction, conduct a tabletop exercise using W1/W2 state tables, permissions of each side, and required evidence. Do not corrupt storage mechanisms to force errors.

### 16.6. Result Record

The report should record:

- Topology, roles, versions, and feature scope tested.
- Timestamps for detection, decision, isolation, role transition, and business flow recovery.
- Verified data markers, potentially lost changes, and how measured RPO was concluded.
- Allow/deny access results, credential consistency, and audit results.
- Manual steps, dependencies, or permissions still causing delays.
- Failback approach and final state of both sides.

Conclude pass only when actual measurements meet stated targets. A single successful drill also does not prove every incident type is covered.

## 17. Misconceptions to Avoid

| Misconception | Correct Assessment |
| --- | --- |
| Multiple nodes mean DR is covered | Check fault domains and risk of losing the entire cluster |
| Replica connected means data is always fresh | Check apply progress and business markers |
| Replication replaces backups | Preserve ability to restore to before bad changes |
| Both sides have identical secrets so both can rotate | Ensure a single authoritative side per account |
| Successful promote means PAM has recovered | Verify clients, IdP, managed targets, and audit |
| Switching DNS isolated the old source | Check all write paths, including background jobs and connectors |
| All secondaries retain tokens/leases identically | Read the contract for the exact replication type and data type |
| Failback is just pointing back to the old address | Sync from the currently authoritative source, then switch over cleanly |
| Backup copied to B guarantees recoverability | Test opening, decrypting, and restoring under expected conditions |
| Audit sits inside vault so no separate check needed | Verify the entire write, storage, and evidence retrieval pipeline |

## 18. Self-Check

**Why does successfully replicating a secret still not guarantee an application can log in?**

Because the credential on the target system may have changed away from what the vault serves; the application may also encounter authentication, network, or permission errors. The credential usage flow to the target must be verified, not just the secret-read API.

**What risks can a lagging replica introduce besides returning an old password?**

It may not yet have received permission revocations, authentication configuration changes, or related lifecycle management states. Evaluation must be done by data type and replication contract.

**Why not automatically promote whenever connectivity to the source is lost?**

Loss of communication does not prove the source stopped writing. If both sides change credentials or policies simultaneously, inconsistency can cause outages or grant erroneous access.

**What evidence supports concluding failover succeeded?**

The new side has clear authority, data is evaluated against RPO, valid flows work, unauthorized flows are denied, credentials match target systems, and audit is retrievable. At the same time, confirm the old side does not continue performing conflicting writes.
