# IAM Failure Domains

## 1. What is a failure domain in identity systems?

A **failure domain** is a scope of components that can be affected simultaneously by a single common cause. In IAM, that cause can be an infrastructure zone, database, DNS system, signing key, trust configuration, policy bundle, attribute source, or shared administrative privilege.

For example, three applications use the same IdP. The IdP has multiple instances, yet all depend on a single database. When the database stops responding, adding more IdP instances will not bring login back. The database is a dependency creating a shared failure domain for the instances and the login journeys relying on them.

Failure domains are not solely about servers shutting down. A bad policy published simultaneously can deny all legitimate users; a compromised signing key can destroy credential trustworthiness; a mapping bug can bind users to the wrong accounts. Components may still return HTTP 200 while security goals are no longer upheld.

Failure domain analysis answers: **when a root cause occurs, which IAM functions are affected, which applications and subjects lie within that scope, and what boundaries prevent the failure from spreading?**

## 2. Distinguishing failure domains, points of failure, and blast radius

| Concept | Meaning | IAM example |
|---|---|---|
| Single point of failure | One individual component that can disrupt a critical function | A sole session store without an appropriate recovery path |
| Failure domain | Group simultaneously impacted by one common cause | IdP instances sharing one database or one published configuration |
| Blast radius | Objects and functions actually impacted in a scenario | Only new logins of tenant A, or all APIs across all tenants |
| Redundancy | Multiple alternative components to continue serving | Multiple PDP instances or data replicas |
| Isolation | Limiting error propagation paths or authority | Separating serving cells, resources, quotas, and admin scopes |

Multiple replicas do not automatically create multiple independent domains. If all run the same buggy release, share a revoked key, or receive the same bad configuration, they can still fail together.

Conversely, one failing domain does not necessarily halt every function. An IdP unable to issue new tokens can affect logins and refreshes, while an API still verifies still-valid tokens using local trust configuration. That ability to continue also depends on revocation state, policies, and runtime checks actually required by the API.

## 3. Failure modes to include in the model

### 3.1. Unavailability or increased latency

IdP timeouts, an overloaded PDP, an unqueryable directory, or an unresponsive external MFA service can prevent transactions from completing. Rising latency can also hold connections and workers open, exhausting resources in calling components and triggering cascading failures.

### 3.2. Incorrect access decisions

A failure can cause **false denials**, blocking legitimate users, or **false allows**, granting access outside policy. Both cases may require different handling. A sudden drop in denials after a deploy is not automatically an improvement; the system might have skipped checks or granted overly broad roles.

### 3.3. Loss of identity and trust configuration integrity

A compromised signing key, an unauthorized issuer added to trust, or faulty account mapping can cause the system to accept evidence for the wrong subject. Failing over to another instance using the same material or unfixed configuration will not resolve the root cause.

### 3.4. Stale state and ineffective revocation

The central system revoked permissions, yet caches, sessions, tokens, or replicas still hold old state. Endpoints may keep responding quickly with no errors while the goal of terminating access remains unmet.

### 3.5. Identity data exposure

Logs, profile replicas, or centralized attribute stores accessed out of scope can affect many applications and users. This is a data impact domain; adding standby servers neither reduces shared data volume nor narrows the permissions of an overly broad admin account.

### 3.6. Loss of administrative and recovery capability

If infrastructure consoles, secret stores, and monitoring tools all require signing in through the very IdP currently failing, operations may be unable to reach recovery tools. Incident responders' access paths must be examined, not only end-user paths.

## 4. Mapping dependencies per journey

Do not start with "IAM has three nodes so it is fault-tolerant." Start with a specific journey, listing synchronous dependencies and states required for that journey to succeed.

```text
New sign-in
  → DNS and network
  → IdP endpoint
  → account/credential data
  → additional auth factor if required
  → keys and state needed to issue result
  → callback, mapping, and session at application
```

Another API flow might be:

```text
Request with access token
  → verify credential at API or trusted component
  → check status/revocation if design requires
  → PDP or local policy and attributes
  → resource and tenant checks
  → enforce permission
```

Two journeys can share some components, though not all. This is why failure domains must be identified by function rather than attaching one "IAM down" label to every situation.

| Journey | Dependencies typically needing review | Blast radius question |
|---|---|---|
| New sign-in | IdP, credential source, MFA, trust, and session | Who cannot establish new sessions? |
| Refresh token | Token service, grant store, client authentication | Which clients/devices cannot maintain access? |
| Local token verification | Trusted keys, time, configuration, supplemental status if any | Which tokens remain accepted per contract? |
| Introspection or online status | Verification endpoint, token/permission data | Which APIs depend on fresh per-request outcomes? |
| Authorization decision | PDP, policy, attributes, resource data | Which actions must halt lacking trusted decisions? |
| Revocation/disabling | Admin, events, connectors, downstream sessions/caches | How long until enforcement points deny access? |
| Incident recovery | Admin credentials, console, network, backups, and keys | Can accountable responders reach recovery tools? |

Include indirect dependencies on the map: shared DNS, time sources, CAs, key management services, secret stores, release pipelines, and configuration systems. A platform appearing multi-region may still rely on one administrative path or one shared trust store.

## 5. Common failure domains

### 5.1. Processes, nodes, and local resources

An instance can crash, run out of memory, or exhaust connection pools. Multiple instances and proper orchestration can bound impact, but ensure traffic shifting onto remaining instances does not overload them next.

### 5.2. Zones, regions, and networks

Losing an infrastructure zone can affect compute, storage, routing, and paths to dependencies. Multi-zone distribution reduces some common causes, but only when dependencies and failover paths are designed accordingly.

If both regions still call a database or a key service located only in the lost region, having instances in the surviving region is insufficient to serve. Ability to read data also does not imply ability to write sessions, grants, or revocation states properly.

### 5.3. Identity, session, and grant data

A shared database can be a large failure domain. Replicas help in certain scenarios, yet replication lag and consistency have security implications: stale replicas may not yet know an account was locked or a refresh token was revoked.

Transferring write authority requires handling conflicts and preventing multiple sides from emitting conflicting states. Do not prioritize "writable everywhere" while ignoring anti-reuse constraints or credential lifecycle correctness.

### 5.4. Keys, certificates, and trust

Multiple instances sharing one signing key share a blast radius if that key is compromised or needs revocation. Conversely, scoping keys reduces blast radius while increasing trust management, rotation, and recovery demands.

A shared trust root or common admin privilege can still reconnect domains thought to be separated. Inspect who can alter recipient config, add keys, or swap issuers—not only where key files reside.

### 5.5. Policies, configuration, and releases

A buggy policy or software release can deploy simultaneously across all replicas. This is a change-correlated failure. Physical zone separation cannot stop it if every zone receives the faulty bundle at once.

Staged rollouts, bounded scopes, and effective-permission checks help detect issues early before spreading. Rollbacks also need to consider intervening revocations or security changes; do not restore an old policy that accidentally reopens legitimately removed permissions.

### 5.6. Tenants, workloads, and external providers

One high-traffic tenant can exhaust shared IdP or PDP resources, impacting other tenants. Quotas and resource pools must fit each traffic class, including admin, refresh, callback, and provisioning requests.

MFA, recovery email, partner IdPs, or external directories also form dependency domains. A failure on one partner connection should not exhaust workers for all remaining connections due to unbounded timeouts or retries.

## 6. Redundancy does not equal independence

Suppose three IdP instances operate behind a load balancer. A model considering only each instance's independent failure probability will be overly optimistic if it ignores shared databases, networks, configuration, and keys.

In a simple illustrative model, if `q` is the probability the shared dependency is unresponsive and `p` is each instance's independent failure probability when the shared dependency works, then:

```text
P(unable to serve) = q + (1 - q) × p³
```

This formula merely illustrates a dependency structure under specific assumptions, not a complete SLO calculation for real IAM. It shows increasing instance count does not eliminate failures from `q`. In practice, correlated software bugs, failed failovers, load limits, and other dependencies must also be considered.

Similarly, do not multiply availability numbers of multiple services and treat the result as end-to-end availability without knowing dependency relationships and independence assumptions. Measuring actual journeys and analyzing common causes generally provide more actionable insights than multiplying individual SLAs.

## 7. Isolating to limit failure propagation

### 7.1. Separating the administrative path from the runtime serving path

Creating accounts, approving roles, publishing policies, and changing trust are administrative operations. Sign-in, token issuance, credential verification, and authorization decisions are runtime paths. They may share data, yet dependencies and resources of each path should be clearly defined.

A large account import batch should not exhaust pools serving logins. An admin UI error need not halt token verification APIs. However, separating service names is insufficient if they still contend for the same unbounded resources.

### 7.2. Bulkheads, load shedding, and timeouts

Bulkheads divide resources into bounded pools so failure in one group does not consume all resources of another. Connection pools, workers, quotas, or queues can be separated by journey type or IdP connection as appropriate.

Timeouts must fit within the journey's budget; retries need bounds and appropriate jitter/backoff. If multiple tiers retry simultaneously, calls to a dependency can spike right when it is degraded. Never blindly retry side-effecting operations or single-use credentials.

Circuit breakers can stop piling load onto a failing dependency, yet do not generate authentication evidence or authorization decisions. An open circuit does not mean bypassing access control is allowed.

### 7.3. Cells and configuration scopes

A cell can serve a group of tenants or applications with partitioned runtime resources and state. This design can bound failures if administrative paths, configurations, keys, and dependencies are also clearly analyzed.

Separating schemas or tagging `tenant_id` does not automatically isolate a bad migration running on a shared database. Using distinct keys is also insufficient if the same admin account can modify trust for every cell. State clearly which domains are separated and which common causes remain.

### 7.4. Rolling out changes in small scopes

Canaries or grouped rollouts can bound the impact of new software, policies, and configurations. For IAM, verify not only success rates but also accesses that must be denied, tenant boundaries, and revocation status.

A new release letting every request pass as allow may show fewer HTTP errors yet represents a severe security failure. Rollout stop conditions must include permission and trust correctness, not solely latency or login success counts.

## 8. Designing bounded degraded modes

### 8.1. Distinguishing errors from policy denials

A PDP timeout does not mean policy just returned `deny`. Applications may block the operation under fail-closed behavior, yet operational data must distinguish evaluation errors from blocked enforcement results. Lumping everything into normal denies can hide a failing dependency domain from operations.

Likewise, an IdP error should not increment "wrong password" counters or lock out legitimate accounts en masse. Handling dependency failures differently from wrong credentials is essential so outages do not spill into account lifecycles.

### 8.2. Using local data only while it still satisfies the contract

An API may verify tokens with cached trusted keys if design conditions hold. A local engine may use verified policies within an allowed duration. Specify clearly:

- Source and integrity of used data.
- Version, lifetime, and maximum acceptable staleness.
- Operation types permitted to use this mode.
- Revocation or bounding mechanisms when updates cannot arrive.
- Conditions forcing a stop rather than continuing on stale copies.

"Last verified copy" does not guarantee reflection of every recent change. If a permission was revoked centrally yet has not reached caches, using caches still risks access under stale permissions. Degraded policies must intentionally accept or eliminate this window per each operation's requirements.

### 8.3. Never expand trust during incidents

Do not skip signature, audience, issuer, mandatory MFA, or account status checks to reduce errors. Do not fail over to an unapproved IdP or accept arbitrary keys upon seeing an unknown key ID.

Privileged actions may require fresh data and must pause when trusted sources are missing. Other operations may continue within designed bounds. Never extrapolate from one working API that the entire system is in a normal, safe state.

## 9. Permission revocation is a separate fault-prone journey

A disable request can pass through governance, IAM, event bus, connectors, session stores, caches, and applications. Each component is a spot where updates can be delayed or lost.

```text
Revocation request
  → write authoritative state
  → distribute change
  → apply at each target system
  → enforcement point denies old permission
  → verify and record outcome
```

If the event bus goes down, new logins might stay normal while revocation lags. Monitoring only login-endpoint availability will miss this failure.

Measure backlog, age of unapplied changes, per-target status, and time until old permissions are actually denied. Retries must prevent duplicates, never restore permissions via old events, and never mark complete merely because an event was emitted.

Self-contained tokens and local sessions create additional validity windows. Plans must identify where fresh state is checked, where only credential lifetime applies, and which operations must not continue with stale data.

## 10. Recovery: accurate state before reopening access

### 10.1. RTO and RPO have security implications

**Recovery Time Objective — RTO** is the target time to restore function. **Recovery Point Objective — RPO** expresses the target data loss bound in time. In IAM, data can include account locks, MFA changes, grants, refresh tokens, trust, and revoked permissions.

A fast recovery missing recent revocations can reopen unauthorized access. Therefore, specify which security states must be reconciled before bringing services back.

### 10.2. Recovering in a controlled environment

An illustrative sequence:

```text
Restore data and config in an isolated environment
  → verify source and version of trust/keys
  → apply sufficiently fresh lifecycle and revocation states
  → check permissions, sessions, and credentials per plan
  → reopen scopes gradually under control
  → monitor and reconcile pending changes
```

Do not rely solely on a ledger inside the old snapshot itself to determine all changes after that snapshot. You need recovery or reconciliation mechanisms from protected, sufficiently fresh sources. Handle late-arriving events and connectors that might recreate accounts.

### 10.3. Key compromises differ from endpoint outages

If an IdP endpoint fails while keys and trust remain safe, recovery differs from a compromised signing key. In a key compromise, bringing the endpoint back up does not restore trust in credentials already issued or potentially forged.

Processes are needed to bound scope, replace/revoke material, and update verifiers per design. Do not keep trusting a compromised key just to avoid disruption, nor rotate a shared key without identifying which applications and workloads are affected.

## 11. Emergency administrative paths also have failure domains

Inspect the dependency chain for operators accessing consoles, secret stores, backups, and monitoring tools. An emergency credential stored in a vault accessible only through the failing IdP does not create an independent recovery path for that scenario.

Break-glass mechanisms, if designed, need appropriate scope, accountable owners, authentication, and usage controls. Usage must be logged, time-bounded, and reviewed post-incident. Never create a shared all-powerful admin account skipping audits to achieve backup access.

Independence should tie to specific scenarios. Separating a login path while still sharing the same network or same keys may address only part of the cause. Rehearse recovery paths under the exact lost-dependency conditions the design intends to survive.

## 12. Observing blast radius

### 12.1. Measuring journeys and separating outcomes

Signals to view together include:

| Signal | Issue it can identify |
|---|---|
| Login completion rate by app/connection | Scoped IdP, federation, or callback errors |
| Token issuance/refresh errors and latency | Token service, grant store, or dependency issues |
| Verification errors and unknown keys | Trust, key rotation, or receiver config issues |
| Authorization evaluation errors and enforcement results | PDP/attributes unavailable, fail-closed |
| Policy/cache version and age | Instances on stale state or stalled distribution |
| Revocation lag and backlog age | Permission lifecycle not reaching enforcement points |
| Lost telemetry and audit queues | Loss of observability or evidence |

A 0% error rate when zero transactions are recorded does not prove a healthy system. Watch denominators, traffic volume, coverage, and pipeline health. Similarly, an instance returning a simple health check does not prove journeys needing database/MFA work.

### 12.2. Segmenting along meaningful boundaries

Aggregating by service, region, cell, journey type, connection, or controlled version helps isolate scope. Do not put user ID, email, or dynamic tenant IDs into metrics by default; control cardinality and data scope. Detailed events can aid investigation under proper access controls.

Markers for software releases, policies, trust config changes, and key rotations are very useful for finding correlated failures. Keep version IDs and change references rather than logging raw tokens, credentials, or full profiles.

## 13. Illustrative scenario: many nodes, one decision domain

An organization has three applications using a multi-instance IdP and a remote PDP. An attribute sync batch puts heavy load on the database shared by the PDP and admin functions. PDP latency rises; services wait for decisions and retry simultaneously.

Initially, operations only scaled up PDP instances. Database query load kept climbing, failing to resolve the shared dependency. Meanwhile, some APIs failed closed and returned errors; APIs verifying tokens locally with policies not needing that source continued serving per their contracts.

Analysis identified the failure domain as the shared data path and resources between policy evaluation and sync. Design fixes included batch load limits, separate budgets/pools per journey, budgeted timeouts, bounded retries, and dependency protection. Caching was applied only to decisions with clear freshness conditions, never as a switch to allow on timeout.

After recovery, the team verified both permissions that must be allowed and those that must be denied, cache age, delayed revocation requests, and sync backlogs. They did not close the investigation merely because PDP CPU dropped or endpoints returned 200 again.

This scenario shows bounding blast radius starts from common causes and actual dependency paths, rather than simply scaling replicas of the component visibly failing.

## 14. Scenarios to rehearse in design

| Scenario | What to demonstrate |
|---|---|
| Loss of an instance or node | Traffic shifts cleanly and remaining capacity does not cascade-overload |
| Loss of a zone/region | Required dependencies and read/write state still satisfy contracts |
| PDP or attribute source timeout | No auto-granting; degraded mode obeys bounds |
| New key has not reached an API group's cache | Arbitrary key sources are not accepted; failure scope is visible |
| Faulty policy rolled out | Stop conditions exist based on permission correctness and release scope |
| Revocation events delayed or redelivered | Not marked done prematurely; old events do not restore permissions |
| One tenant/connection causes abnormal load | Other groups retain protected resources and limits |
| Restoring an old snapshot | Sufficiently fresh revocation and trust state applied before opening access |
| Admin IdP goes down | Authorized team can still use designed recovery paths |
| Audit/telemetry pipeline fails | Clear visibility and handling exist for lost evidence or full buffers |

Rehearsals must have scope, stop conditions, evidence, and recovery plans suited to the environment. The goal is verifying fault-tolerant design, not randomly shutting down production systems without a plan.

IAM failure domains must be examined across infrastructure, data, trust, policy, and operations. Knowing which common causes affect which journeys allows the architecture to isolate failures, continue eligible operations, and recover without reopening unintended permissions or identities.
