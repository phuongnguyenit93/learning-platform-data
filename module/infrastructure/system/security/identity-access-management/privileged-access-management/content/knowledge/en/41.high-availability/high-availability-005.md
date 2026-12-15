# KMS Dependency: Designing High-Availability PAM When Depending on a Key Management Service

## 1. Objectives and Scope

A Privileged Access Management (PAM) system may have multiple vault nodes, multiple session brokers, and a replicated database, yet still fail to issue credentials if every node needs to decrypt using a key management service experiencing an outage. Counting PAM servers is not enough to conclude the system achieves high availability (HA).

This lesson analyzes **KMS dependency**: PAM's reliance on a Key Management Service (KMS) during data protection and privileged access operations. The focus is identifying dependency paths, defining failure behavior, and designing recovery while preserving security boundaries.

After this lesson, you can:

- Identify which PAM operations must call KMS immediately and which can continue with existing valid state.
- Distinguish vault HA from key HA, key-usage permissions, and services supporting KMS.
- Set per-operation timeouts, retries, circuit breakers, and cache bounds.
- Design failover, rotation, and backups with verified decryption capability.
- Build drills for KMS outage, permission loss, region loss, and key recovery.

Key names, figures, and diagrams in this lesson are hypothetical design examples, not defaults of any single product. KMS here may be a managed service or an organization-operated platform; key replication, cross-region transfer, and version management features must be verified on the actual deployment.

## 2. Understanding the Role of KMS in PAM Correctly

### 2.1. KMS, HSM, and Vault Are Not the Same Component

**Vault** manages secrets, credentials, policies, and authorization workflows. **KMS** provides interfaces to manage and use cryptographic keys, such as encrypting, decrypting, wrapping keys, or unwrapping wrapped keys. A **Hardware Security Module (HSM)** is a component protecting and executing cryptographic operations inside a hardware boundary; a KMS may use an HSM underneath.

These three concepts describe distinct responsibilities. Having an HSM does not automatically solve DNS outages, wrong KMS access permissions, or API quota exhaustion. Having a multi-region KMS also does not guarantee the vault replicated data, workloads hold valid identities in the standby region, or the application selects the right key.

Depending on architecture, PAM may use KMS to:

| Function | Common Dependency Pattern | Consequence When Unavailable |
|---|---|---|
| Startup or vault key unsealing | Unwrap root or intermediate key | New nodes fail to reach serving state |
| Reading encrypted credentials | Unwrap DEK or decrypt directly | Cannot issue new credentials |
| Writing secrets or rotation results | Generate, wrap, or use keys | Cannot securely persist new credential version |
| Writing session recordings, backups | Wrap encryption keys for new objects | Cannot complete policy-mandated protected data |
| Signing data or evidence | Call sign operation using managed key | Cannot issue objects requiring signatures |
| Key lifecycle management | Create versions, change permissions, disable | Impacts administrative and recovery operations |

Not every PAM product uses KMS for all items above. The dependency map must come from actual processing flows and be verified via testing, not assumed from component names.

### 2.2. Envelope Encryption and Where KMS Sits on the Critical Path

In a typical envelope encryption design:

1. A Data Encryption Key (DEK) encrypts the secret data.
2. A Key Encryption Key (KEK) managed by KMS wraps the DEK.
3. The vault stores ciphertext, the wrapped DEK, and necessary metadata.
4. On read, an authorized component calls KMS to unwrap the DEK.
5. That component uses the DEK to decrypt data in memory within the permitted scope.

~~~mermaid
flowchart LR
    U["Credential read request"] --> P["PAM checks permissions and approval"]
    P --> V["Read ciphertext and wrapped DEK"]
    V --> K["KMS: unwrap DEK"]
    K --> M["DEK in protected memory"]
    M --> D["Decrypt credential"]
    D --> B["Broker uses credential for authorized session"]
~~~

KMS does not necessarily receive the full credential payload. However, unwrapping the DEK may lie on the mandatory critical path of reading data.

An already-unsealed PAM node does not mean every secret remains readable if KMS is lost. The node might hold only an intermediate key, might require KMS per object, or might reach DEK cache expiration. Answer with observed data: **which operations call KMS, at what frequency, using which key type, and for how long can they continue upon disconnection?**

## 3. Mapping the Full Dependency Graph

### 3.1. Direct and Supporting Dependencies

A KMS call path usually requires multiple conditions to hold simultaneously:

~~~mermaid
flowchart TD
    P["PAM workload"] --> I["Valid identity and token"]
    P --> D["DNS and routing"]
    P --> T["TLS, CA, and system time"]
    P --> N["Network path, proxy, or private endpoint"]
    P --> E["KMS endpoint"]
    I --> A["Permission to use the right key"]
    N --> E
    E --> Q["Quota and throughput capacity"]
    E --> K["Key, version, and crypto backend ready"]
~~~

This is a responsibility graph, not an assertion that every product has identical pieces. For instance, a deployment using short-lived tokens depends on token re-issuance capability; another using client certificates adds certificate lifecycle dependencies.

Easily missed failures include:

- Current token still works, yet the token issuer is broken, causing nodes to fail at next renewal.
- KMS itself is healthy, yet the PAM region's private endpoint or route failed.
- A new node lacks the same trust store, permissions, or key config as running nodes.
- All nodes share one proxy, DNS resolver, or disabled service account.
- Key policy changes while health checks still probe only TCP ports.
- KMS remains healthy, yet quota is exhausted by rotations, backups, or recovery bursts.
- Ciphertext replicas reached the standby region, yet keys or key access conditions do not exist there.

### 3.2. Avoiding Circular Dependencies at Startup

A dangerous circular dependency is:

~~~text
PAM needs KMS to unseal/open the vault
The KMS client needs a credential stored inside that same vault
~~~

When both restart together, neither component can obtain the input it needs. Bootstrap procedures must have an explicit, independently managed root of trust.

One option may be infrastructure-provided workload identity with least privilege to use only the key needed for bootstrap. Another option is a separately designed and controlled recovery mechanism. Do not resolve circular dependencies by placing long-lived KMS admin credentials in unprotected configuration files.

Bootstrap documentation must identify who issues the identity, who approves privileges, which data is used before the vault opens, and how that access path is revoked. Recovery accounts must also avoid depending on the very PAM system currently out of service.

## 4. Setting Availability Targets by Operation, Not by System Label

### 4.1. Response Time and Dependency Budgets

For a secret read operation needing KMS, latency budget can be estimated as:

~~~text
T_request =
    T_auth_and_policy
  + T_vault_read
  + T_KMS
  + T_processing_and_response
~~~

If the total request deadline is 2 seconds, each KMS call cannot have a 2-second timeout with three retries. Timeouts, connection waits, backoff, and retry counts must all fit inside the remaining request budget.

Hypothetical example:

| Component | Illustrative Budget |
|---|---:|
| Authentication, policy, and existing approval | 250 ms |
| Vault data read | 150 ms |
| Total time for KMS, including retries if any | 900 ms |
| Decryption, validation, and response | 200 ms |
| Buffer for jitter and queuing | 500 ms |
| Total | 2,000 ms |

This is a design allocation requiring re-measurement under real load. Component p95 or p99 latencies do not add mechanically into system-wide p95 or p99; correlated failures and queuing can worsen the tail significantly.

### 4.2. SLOs Must Reflect Actual Serving Capability

Separate at least these flows:

- Issuing new credentials for an approved request.
- Creating a new privileged session.
- Maintaining and controlling active sessions.
- Rotating credentials and saving results.
- Starting or replacing a PAM node.
- Restoring the vault from backup.

A running SSH session might not need KMS for some time, while a new vault node cannot unseal. Reporting "PAM is still up" solely because old sessions have not dropped masks the inability to grant new sessions or replace failed nodes.

Also do not count every rejected request as a security success and exclude it from SLOs. A valid request denied because a dependency failed is an availability failure of that flow; a genuinely unauthorized request is a normal policy outcome. Classification rules must be defined beforehand.

### 4.3. RTO and RPO Must Include Decryption Capability

PAM RTO is not merely the time to rebuild a database. It also includes restoring KMS network paths, identities, key-usage permissions, and the ability to unwrap required data.

Zero data RPO does not guarantee successful recovery if the corresponding key was lost or destroyed. For key-wrapped data, minimum recovery conditions are:

~~~text
Correct version of ciphertext exists
AND corresponding wrapped DEK and metadata exist
AND key/version able to unwrap that DEK remains available
AND permissions and access path exist to execute the operation
~~~

Key backup mechanisms depend on KMS/HSM type and deployment policy. Some keys cannot be exported. In those cases, design around supported recovery or replication mechanisms rather than assuming a manual key copy can always be made.

## 5. Classifying Incidents Before Deciding to Retry or Fail Over

A "decrypt failed" error string can stem from multiple causes with different handling.

| Error Class | Examples | Priority Handling |
|---|---|---|
| Transient network or service | Connection drop, timeout, overloaded service | Bounded retry; inspect call-path health |
| Quota | Throttling, quota exceeded | Shed load, backoff, prioritize critical flows |
| Identity | Token expired, unable to mint new token | Check identity flow; avoid infinite loops |
| Authorization | Workload no longer has permission on key | Verify policy changes; do not auto-escalate privileges |
| Key state | Key disabled or scheduled for deletion | Block affected operations; escalate to authorized owners |
| Data or context mismatch | Wrong key, missing context, corrupted ciphertext | Check integrity and mapping; do not switch keys randomly |
| Configuration | Wrong endpoint, region, trust store | Fix per verified configuration |
| Application bug | Wrong version used or metadata dropped | Fix consistency; avoid load-amplifying retries |

**A timeout does not prove an operation did not execute.** For state-mutating administrative operations, the system must query or reconcile before resending. For read/decrypt operations, retries must still obey deadlines and avoid emitting additional sensitive records.

Failures caused by revoked permissions or disabled keys must not automatically trigger fallback to a stronger KMS credential. Doing so could defeat an intentional revocation.

## 6. Defining Behavior When KMS Is Unavailable

### 6.1. Fail-Closed Does Not Mean Everything Halts Instantly

Fail-closed means not allowing an operation to bypass mandatory controls simply because a dependency failed. It does not automatically dictate that all running sessions must sever at the exact same moment.

Define each case separately:

| Operation | When Can It Continue? | When Conditions Are Unmet |
|---|---|---|
| Read new credential | Valid cached key exists, policy permits, all grant conditions remain active | Deny or return controlled transient error |
| Grant new session | Auth, approval, credential, and monitoring requirements met per policy | Do not create session lacking mandatory controls |
| Running session | Within lifetime and still meeting mandatory controls for that session | Transition state, restrict, or terminate per policy |
| Write new encrypted data | Valid encryption and durable storage mechanism available | Do not write plaintext instead |
| Rotation | Can complete and safely persist new credential | Defer before mutation point or handle uncertain state |
| Node startup | Bootstrap and unseal conditions are valid | Keep node out of request-serving pool |

A valid DEK cache satisfies only the cryptographic need. It does not replace authentication, JIT/JEA, approvals, session deadlines, or account revocation checks.

### 6.2. Decrypted State Is Not Automatically Revoked by KMS

Disabling a KMS key can prevent subsequent key uses at KMS. It does not automatically wipe DEKs sitting in RAM, already-issued credentials, or sessions already logged into target systems.

Therefore, when an incident involves suspected compromise or emergency revocation, combine:

- Disabling or restricting affected identities.
- Flushing caches via application-supported mechanisms and controlling affected nodes.
- Revoking leases, tokens, or credentials per target system capabilities.
- Terminating privileged sessions per policy.
- Rotating credentials and checking alternate access paths.

Never promise that key cache TTL equals the maximum lifetime of all issued privileges. Those two lifetimes may differ and require separate controls.

## 7. Key Caching: Increases Availability but Alters the Risk Model

### 7.1. Distinguishing Cached Data Types

In-memory DEK caching, ciphertext caching, plaintext credential caching, and approval-decision caching carry different risks. Assessing one type cannot substitute for assessing the others.

For example, caching ciphertext can reduce storage load while still requiring KMS to decrypt. Caching DEKs can reduce KMS calls, yet extends how long plaintext keys remain in process memory. Caching credentials can preserve login capability even without KMS calls, yet expands the sensitive data surface requiring protection.

This lesson prioritizes DEK caching because it sits directly on the KMS boundary. If the PAM product does not support secure caching or configurable bounds, do not build an ad-hoc plaintext cache to fill the gap.

### 7.2. Explicit Cache Contracts

An intentionally designed key cache must specify:

| Attribute | Questions to Answer |
|---|---|
| Scope | Which tenant, vault, object, or version may use the key? |
| Cache key | Does it distinguish key ID, wrapped DEK, and cryptographic context accurately? |
| Lifetime | What is the max TTL, start time, and expiration condition? |
| Usage bounds | Are there operation-count or data-volume limits if cryptography requires? |
| Invalidation | When policy or key state changes, how is the cache invalidated? |
| Storage location | Process-only or copied elsewhere? Any risk of swap, dumps, or logs? |
| Isolation | Do nodes, tenants, and environments share the cache? |
| Eviction | Which entries are evicted when full; does it trigger a KMS burst? |
| Expiration | Does it reject on time or auto-extend because KMS is failing? |
| Restart | How many KMS calls does a cold start need, and is it rate-limited? |

Do not use cache keys consisting solely of mutable aliases. The cache must retain binding to exact key material/version and the corresponding ciphertext or wrapped key. If the system uses encryption context or additional authenticated data, matching must preserve that context and never mix data across scopes.

Context info should normally not contain secrets; its visibility in audits or APIs must be verified for the specific KMS.

### 7.3. Do Not Arbitrarily Extend TTL to "Save" an Incident

Suppose max TTL is 5 minutes and a DEK has been cached for 4 minutes 50 seconds when KMS drops. That entry has at most 10 seconds left under the current contract; it does not gain another 5 minutes.

Total system continuation time also does not equal max TTL: entries have varying ages, nodes have different caches, and requests may target objects never previously unwrapped.

If a pre-approved degraded mode exists, its bounds must be explicit and measurable. Never let error-handling code extend TTLs indefinitely, pull keys from peer nodes unchecked, or persist key caches to disk to avoid cold starts.

In garbage-collected runtimes, clearing references does not guarantee all copies of a key immediately vanish from RAM. Minimizing lifetime, limiting copies, managing core dumps, and using appropriate memory-protection primitives remain implementation responsibilities.

## 8. Timeouts, Retries, Circuit Breakers, and Queues

### 8.1. Retrying Within Remaining Time Budget

A conceptual handling structure:

~~~text
handle(request):
    authorization = authorize_current_request(request)
    if authorization is not valid:
        deny

    cache_entry = find_exact_key_cache_entry(request)
    if cache_entry satisfies cache_policy:
        return decrypt_and_complete_under_current_policy(cache_entry)

    if request has insufficient remaining_time:
        return dependency_unavailable

    if circuit_breaker refuses this dependency partition:
        return dependency_unavailable

    repeat within remaining_time and bounded_attempts:
        result = call_kms_with_bounded_timeout()

        if result is success:
            validate_response_and_binding()
            cache_only_if_policy_allows()
            return decrypt_and_complete_under_current_policy(result)

        if result is not a retryable_failure:
            return classified_failure

        wait randomized_backoff_that_fits_remaining_time

    return dependency_unavailable
~~~

This is pseudocode illustrating decision order, not a ready-to-use implementation. Completing the request must still check conditions that could expire while waiting per system policy. Never log DEKs, credentials, or full KMS responses for debugging.

If the client library already retries, the application layer must know total actual attempts. Three layers each retrying three times can multiply calls and push latency far beyond expectations.

### 8.2. Circuit Breakers Must Be Appropriately Scoped

A circuit breaker stops continuously hammering a failing dependency. However, if errors across all keys share one breaker, a permission denial on one key could halt unrelated tenants.

Breakers can be partitioned by endpoint, region, or operation class, paired with per-key error handling when needed. Partitioning must avoid both extremes: overly broad scope causing cascading impact, or overly granular scope creating excessive state and still overloading the service.

Half-open probes must be bounded. When the dependency returns, do not open the entire queue at once and knock the service back down.

### 8.3. Queues Are Bounded Buffers

Every queued request needs a deadline, capacity limit, and priority rules. Never push plaintext credentials or DEKs into a durable queue not designed to protect them.

Jobs such as backups or rewraps can be deferred per policy to yield quota to critical authorization flows. However, deferral must not silently exceed mandatory credential rotation deadlines. When all goals cannot be met simultaneously, the system should surface degraded state and alert the right responders.

## 9. KMS Failover in Multi-Region Architectures

### 9.1. Switching Endpoints Does Not Equal Transferring Keys

For a standby region to decrypt existing data, all of the following must be present simultaneously:

1. Ciphertext data and corresponding wrapped DEKs.
2. Keys compatible with that data via a supported mechanism.
3. Accurate mapping between data and keys/versions.
4. Workload identity and key-usage permissions in the standby region.
5. Network path, DNS, TLS, and quota sufficient for recovery load.
6. Application policy permitting operations in that region.

Two keys sharing a name or alias do not share cryptographic material. Creating a new key and attaching the old alias will not let the new key decrypt DEKs wrapped by the old key.

Not every KMS has the same multi-region mechanism. Some platforms support explicit replicated-key relationships; some require wrapping DEKs under multiple keys; some require recovery via specialized HSM procedures. Design must rest on supported capabilities and real decryption tests.

### 9.2. Two Conceptual Models to Distinguish

| Conceptual Model | Key Requirement | What Must Be Verified |
|---|---|---|
| Platform-supported replicated or multi-region keys | Compatible crypto mechanism and key relationship | Per-region status, policies, permissions, data, and switchover time |
| Multiple DEK copies wrapped by independent keys | Each object carries all required envelopes | Consistent writes, mapping management, expanded decryption boundary |

In the second model, a secret may carry one DEK wrapped for region A and another for region B. This opens an additional decryption path, so permissions and compromise blast radius must be evaluated alongside HA benefits.

If policy requires new data to be recoverable in both regions, the application must not report write success after creating only region A's envelope. If policy allows lag on region B's protection, track a "not yet fully protected" state, an explicit RPO bound, and remediation before considering that replica DR-ready.

### 9.3. Controlled Region-Switch Runbook

A runbook might include:

1. Classify the outage: region A endpoint outage vs intentional security revocation of keys/identities.
2. Verify region B can unwrap a known test object via the intended access path.
3. Inspect recoverable data scope and in-flight rotations.
4. Select region B processing path per approved policy, applying rate limits.
5. Measure success rate, latency, throttling, and queue depth.
6. Halt or roll back the switchover if mapping errors, missing data, or wrong-credential risks appear.
7. Post-incident, verify return conditions and avoid two regions writing conflictingly.

An intentional key revocation must never be treated as a network fault to automatically route around via a standby key. The meaning of revocation must be designed cross-region from the start.

## 10. Key Lifecycle and Credential Rotation Are Separate Chains

### 10.1. Do Not Confuse KEK Rotation with Password Rotation

Credential rotation changes the secret accepted by a target system, such as an administrative account password. KEK rotation changes the key protecting DEKs or data. Performing one does not automatically perform the other.

When KMS creates a new key version, historical data may still need older versions to decrypt. Some platforms embed version info inside ciphertext; others need extra metadata. Never delete old key versions solely because creating a new version succeeded.

Rewrapping means re-encrypting a DEK under another key or version. Depending on the mechanism, it may avoid re-encrypting all payload data, yet must still preserve ciphertext, context, and mapping. Rewrapping consumes KMS load and requires resumable progress tracking after interruptions.

### 10.2. Credential Rotation Has Points Where Blind Retries Fail

Consider the sequence:

~~~text
Generate new credential
    -> change credential on target system
    -> encrypt and store new credential in vault
    -> verify login
    -> publish active version
~~~

If the target accepted the new credential yet KMS fails before the vault persists durably, PAM may lose the current login credential. There is no default atomic transaction spanning KMS, the vault, and an arbitrary target system.

Workflow design must predefine:

- Which steps can be prepared and protected before modifying the target.
- When a credential version may be published as active.
- How to log job progress without exposing secrets.
- How to securely store the new credential during transition if needed.
- How to verify which credential the target accepts after a timeout.
- What idempotency or reconciliation mechanisms the target genuinely supports.
- When an independent recovery account or controlled intervention is required.

Never treat an arbitrary "change password" operation as idempotent. Resending can generate a different value, increment versions, or cause unexpected state changes.

If the target has not been modified yet and KMS is failing, deferring rotation is usually easier to control. If past the mutation point with unknown outcome, place the job into reconciliation-required state; never falsely return "rotation succeeded" and never keep serving the old credential simply because it remains cached.

## 11. Backups, Key Deletion, and Recovery

### 11.1. Backups Must Preserve Cryptographic Relationships

Backups must preserve enough data and metadata to recover, such as:

- Ciphertext and wrapped DEKs.
- Key identifiers and version info where needed.
- Algorithm, format, and context info needed for decryption.
- Secret versions and their relation to target credentials.
- Integrity checks and appropriate manifests.

Do not place plaintext keys inside the manifest to make backups "self-decrypting." Under envelope encryption, separating data from unwrap authority is part of the security boundary to preserve.

Manifests also do not replace restore testing. A set of readable files on storage may still lack a required key version.

### 11.2. Key Deletion Must Account for Historical Data

Before destroying a key or version, inventory not just current secrets, but also:

- Backups still within retention.
- Session recordings and audit evidence.
- Un-rewrapped DR replicas.
- Database snapshots and long-term archives.
- Objects mid-key-migration.

If a key is the sole decryption path and is permanently destroyed, creating a new key with the same name cannot recover the data. Therefore, key deletion permissions, approval controls, and waiting periods if supported must be designed according to risk.

Restoring an old snapshot can also revert metadata pointing to old keys. Test decryption capability at the exact backup point in time, not only on objects created after the latest rotation.

### 11.3. Break-Glass Is Not Plaintext Fallback

A proper emergency mechanism must be pre-designed with scope, independent identity, approval controls, expiration, and evidence. Depending on infrastructure, it may restore the KMS path or use a separate approved target-management path.

That mechanism must never silently become:

- A plaintext copy of all administrative passwords.
- Permanent KMS admin rights granted to every PAM node.
- Auto-disabling encryption when a dependency fails.
- Allowing logins without recording policy-mandated evidence.
- Bypassing an active revocation decision.

Drills must test closing the emergency path and rotating post-use credentials, not just opening access.

## 12. Throughput Capacity and Recovery Load

### 12.1. Estimating KMS Call Demand

A simple model:

~~~text
Q_KMS = Q_reads_requiring_unwrap
      + Q_writes_and_wraps
      + Q_rotation
      + Q_backup_and_rewrap
      + Q_bootstrap_and_recovery
~~~

If each cache miss requires one DEK unwrap, estimate:

~~~text
Q_reads_requiring_unwrap ≈ R_read_requests × (1 - cache_hit_ratio)
~~~

This formula holds only under those assumptions; add calls if a single request unwraps multiple keys or performs extra operations.

For example, if the system sees 200 read requests per second with a 95% cache hit ratio, estimated DEK unwrap load is 10 calls per second. When all nodes restart, cache hit drops near 0%, surging read load alone toward ~200 calls per second before counting retries, bootstrap, and rotation.

Capacity must be verified against actual quotas of the exact key, identity, endpoint, or account per platform limits. Service-wide totals do not guarantee one workload can consume all of it.

### 12.2. Avoiding Thundering Herds

To limit many nodes hitting KMS simultaneously upon recovery:

- Start and admit nodes into service in staggered batches.
- Limit concurrent KMS requests.
- Coalesce concurrent requests needing the same key if implementation supports doing so safely.
- Apply backoff with jitter.
- Throttle background jobs such as rewrapping and backups.
- Bound queues and fail clearly when budgets run out.
- Reserve capacity for recovery flows and priority operations per policy.

Do not shed load by sharing plaintext keys across nodes over an ad-hoc channel. Such a change adds new dependencies and widens key boundaries requiring separate assessment.

Health checks also consume quota if they perform cryptographic operations. Check frequency and scope must detect failures without creating self-inflicted overload.

## 13. Observability and Drills

### 13.1. Metrics and Evidence to Collect

Monitor at minimum:

| Signal | Operational Meaning |
|---|---|
| Success rate per KMS operation | Distinguish decrypt, wrap, sign, and key management |
| Latency and timeouts | Spot degradation before total outage |
| Throttling and actual retry counts | Detect load amplification |
| Identity and permission errors | Separate unavailability from access decisions |
| Cache hits, misses, entry age, expirations | Estimate remaining continuation window |
| Unsealed vs sealed/unready nodes | Spot loss of node replacement capability |
| Pending rotations and uncertain states | Spot credential skew risks |
| Replica age and standby envelope coverage | Assess DR readiness |
| Key state, permission, and config changes | Aid root-cause investigation |

Process liveness and per-function readiness must not be collapsed into one. Temporary KMS loss is not necessarily a reason to restart every node holding valid state. Widespread restarts wipe caches and worsen the outage.

A canary can test unwrapping a non-sensitive object via the representative identity and key path. Yet a passing canary does not prove every key, tenant, or policy works. Choose sensible coverage and show those limits on dashboards.

Logs should contain only reference IDs, operation types, classified error codes, timestamps, and correlation IDs. Never log credentials, DEKs, tokens, or sensitive session contents. Log read access and retention must also be governed.

### 13.2. Drill Matrix with Pass Criteria

Execute in an authorized environment using test accounts and test keys. Never disable or destroy production keys to test recoverability.

| Scenario | Mandatory Observations | Illustrative Pass Criteria |
|---|---|---|
| Block KMS call path | Cache, timeouts, queues, old/new sessions | Right per-flow behavior; no out-of-policy cache extension |
| Inject latency or throttling | Actual retries, load, deadlines | Within deadline; no unbounded load amplification |
| Revoke test workload permission | Error classification and failover path | No auto-escalation or revocation bypass |
| Block token re-issuance | When current tokens expire | Detected before all nodes lose call capability |
| Restart one node during KMS outage | Bootstrap and readiness | Failed node takes no traffic; healthy peers not restarted |
| Controlled multi-node restart | Cold cache and quota | Recovery load stays within measured budget |
| Primary region loss | Data, keys, permissions in standby region | Meets chosen RTO/RPO via actual decryption test |
| Failure mid-rotation | Target and vault state | No false success reported; credential reconciles cleanly |
| Restore backup from pre-key-rotation | Mapping and historical key versions | Data readable at exact recovery point |
| Session revocation and cache flush | Issued credentials/sessions | Policy enforced; KMS disablement not confused with session kill |

For every drill, record start time, detection time, user-impact time, recovery time, and evidence. A test where "endpoint returned 200" does not replace testing "PAM decrypts real data accurately and grants only still-authorized requests."

## 14. Practice Scenario: Vault Alive, Yet New Sessions Fail

### 14.1. Context

An organization operates three vault nodes and two session brokers. Credentials are encrypted with DEKs, and DEKs are wrapped by KMS. Max DEK cache TTL is 5 minutes. Rotation and backup workflows share KMS quota with read flows.

At 09:00, network connectivity to region A's KMS endpoint drops. Some open sessions continue running. Infrastructure dashboards check only processes and stay green. At 09:02, the system auto-restarts one vault node due to failed dependency probes. The restarted node cannot unseal. By 09:05, many new session requests start failing as cached entries expire.

### 14.2. Analysis

The issue is not a shortage of vault nodes. The whole cluster shared one KMS path, while auto-restarts reduced the count of nodes holding valid state. Caches masked symptoms for a few minutes without replacing the dependency.

Verify:

1. Is this a network fault or intentional security revocation of keys/permissions?
2. Which objects still have valid DEKs in cache and how much time remains?
3. Do active sessions still satisfy control and evidence requirements?
4. Did any rotation change target credentials without finishing vault persistence?
5. Does region B have complete data, compatible keys, permissions, and quota—or just an endpoint?
6. How much load are multi-node retries and background jobs generating?

One cannot conclude everything works until 09:05. An uncached object fails immediately at 09:00; older cache entries expire earlier.

### 14.3. Handling Under the Defined Contract

During the incident, operations classifies the error, halts counterproductive restart loops, throttles background tasks, and ensures bounded timeouts/retries. Requests ineligible to proceed receive explicit errors; never issue credentials from an uncontrolled copy.

If region B is verified and policy permits, execute region switchover per runbook starting with throttled load. For uncertain rotations, reconcile target and vault before publishing active versions. If emergency access is needed, follow the exact approved mechanism and record evidence.

Post-recovery, verify credential reads, session creation, session controls, rotations, encrypted writes, and new node bootstrapping. Ramp load gradually and drain residual queues rather than merely waiting for KMS to reply again.

### 14.4. Design Exercise

Write a brief operational contract for the system above answering four questions:

- How long may a new session request wait, and within what bounds may it retry?
- What behavior follows DEK cache expiration during a KMS outage?
- What exact conditions make region B eligible to take over?
- How will a rotation interrupted after target password change be detected and reconciled?

A strong answer ties policy to measurable technical state. "Has three nodes," "has caching," or "multi-region enabled" are not sufficient conditions.

## 15. Design Principles to Uphold

KMS is part of the privileged access delivery path, not merely an encryption box outside PAM operations. Every operation must know which key it uses, when it calls the dependency, and how it reacts when the dependency fails.

HA must cover data, key material, identities, permissions, networking, and recovery capacity. Caching provides a bounded continuation window; failover provides another verified decryption path. Both must preserve access boundaries and the semantics of revocation.

The strongest proof is end-to-end drills: restoring the right data, unwrapping with the right keys, granting only still-valid access, preserving session controls, and reconciling in-flight operations. That is the basis for confirming PAM is highly available against KMS failures.
