# User Data Caching and Change Propagation Latency

In systems using Keycloak connected to LDAP or Active Directory, a directory change does not necessarily appear immediately on account pages, subsequent logins, or application tokens. Data may pass through multiple storage and caching layers before becoming an authorization decision.

Understanding caching properly reduces load on identity sources while controlling latency. The goal is not to delete every cache, but to know which data is stale, which layer holds it, and how much latency the system accepts for each type of change.

This lesson focuses on user federation in Keycloak, applicable to applications using centralized login independently of application language or framework.

## 1. Layers Commonly Lumped Together as "Cache"

Not all stale data originates from Keycloak's user cache. Distinguish at least six layers:

```mermaid
flowchart LR
    D[LDAP / Active Directory] -->|Directory replication if present| R[Directory Endpoint Read by Keycloak]
    R -->|Import or sync| I[Local User Profile]
    R -->|Direct read per provider and mappers| C[Keycloak User Cache]
    I --> C
    C -->|Data used at issuance| T[Tokens and Session Info]
    T --> A[Application Session or Cache]
```

The diagram shows potential data paths; it does not assert every read passes through all steps. Actual paths depend on import, mappers, attribute types, and processing flows.

| Layer | Data Potentially Held | Why It Can Lag |
|---|---|---|
| Directory and directory replicas | Accounts, groups, attributes | Replication between directory servers has latency |
| Imported profile | Linked record and some local attributes | Not yet synced or mappers do not re-read source |
| Keycloak user cache | User representation and related data per cache mechanism | Not yet expired or not yet invalidated |
| Keycloak session | Login state and flow session data | Existing sessions have a lifecycle distinct from source profiles |
| Issued tokens | Claims at issuance time | Token contents do not mutate after signing |
| Application | Sessions, displayed profiles, authorization evaluation results | TTL and refresh mechanisms managed by the application |

An imported profile is durable stored data, not simply a short-TTL cache. Clearing the user cache does not mean the imported record is deleted or automatically re-synced in full from LDAP.

## 2. What Problem Does Keycloak's User Cache Solve?

If every request queried the directory for all attributes, LDAP could become a latency and load bottleneck. User caching reduces repeated reads and lowers the cost of fetching user representations.

For example, within a short window, the same user may be accessed via:

- Lookup during a login flow.
- Flow-based account status checks.
- Reading data to issue tokens.
- Viewing or administering profiles.

Caching keeps those operations from repeating all source-access work. However, do not deduce that profile caching means Keycloak stores LDAP passwords or can authenticate offline when LDAP loses connectivity.

Password verification, local credentials, MFA execution, and SSO reuse are separate concerns. Test each real authentication flow rather than drawing conclusions from whether a user still appears in cache.

### 2.1. A Cache Hit Does Not Prove Fresh Data

A fast cache read only proves Keycloak has data satisfying the lookup. It does not indicate LDAP was just queried or that attributes reflect the latest source changes.

Conversely, a cache miss does not prove LDAP was read. If an attribute comes from the imported profile, a read after cache eviction may simply pull the old value back from Keycloak's database.

## 3. Cache Policies and Their Limits

Keycloak offers cache policies for user storage providers depending on version and provider type. When configuring, check the exact deployed version to verify available options and precise semantics.

Common policy categories include:

| Policy | Directional Meaning | Key Considerations |
|---|---|---|
| Default, often shown as `DEFAULT` | Uses the environment's default cache behavior | Do not assume data is always fresh or never expires |
| Maximum cache lifespan, often `MAX_LIFESPAN` | Caps how long a cache entry is retained per config | Cache expiry does not guarantee imported records are updated |
| Daily or weekly scheduled eviction | Forces cache refresh at configured schedule points | Maximum staleness can be high right after an eviction point |
| Disable provider cache, often `NO_CACHE` | Avoids the provider's user cache layer per mechanism | Does not disable directory, session, token, or application caches |

Do not pick a policy by name while ignoring data read paths. Under the exact same user cache TTL, two attributes can differ in freshness if one reads from LDAP while the other updates only during sync.

### 3.1. Why `NO_CACHE` Can Still See Stale Data

Several causes may apply:

1. The queried LDAP endpoint is a replica that has not yet received the change.
2. Keycloak reads the value from an outdated imported profile.
3. Mappers are not configured to update that attribute in the scenario under test.
4. The user is using an existing SSO session, skipping the expected authentication step.
5. The application continues using an old access token.
6. The application copied claims into its own session.

Switching to `NO_CACHE` can increase load without resolving the actual cause.

### 3.2. Scheduled Eviction Is Not Immediate Refresh Upon Change

If cache is evicted daily at a fixed time, a change occurring right after that time might wait nearly a full day unless another invalidation mechanism applies. That may be acceptable for low-sensitivity data, but unsuitable as the sole mechanism for urgent privilege revocation.

With scheduled policies, verify time zones, execution schedules, and behavior after restarts or cluster scaling. Do not use an observation on one node to assume the entire cluster holds the same state.

## 4. Import, Mappers, and Sync Determine Which Authoritative Data Is Read

When import is enabled, Keycloak can store part of the user profile locally. LDAP mappers define how each attribute is read and updated.

Identify which case each attribute falls into:

```text
A. Primarily uses imported local data
B. Updated when synchronization runs
C. Re-read from LDAP on access per mapper configuration
D. Local data managed by Keycloak
```

A real configuration may combine multiple cases, for example:

| Data | Authoritative Place | Chosen Change Propagation Method |
|---|---|---|
| Full name | LDAP | Periodic sync |
| Department | LDAP | Read or sync via verified mapper |
| Authorization groups | LDAP | Dedicated policy for group mappers and token lifecycles |
| MFA credentials | Keycloak | Managed locally per enrollment and revocation flows |

Do not call clearing the user cache an "LDAP sync." The two operations serve different purposes:

- **Sync** pulls changes from the source into managed data per configuration.
- **Cache invalidation** forces subsequent reads not to reuse certain current cached copies.

Depending on the code path, sync may trigger related invalidation mechanisms. Therefore, when calculating latency, measure real behavior; never assume the two durations always add independently or cancel out.

### 4.1. Changed Users Sync Has Its Own Scope

Changed sync depends on how the provider detects modified data. An account deleted, moved outside base DN, or hidden by ACLs may not be processed like a recently updated attribute.

For groups and account status, separately test events:

- Adding or removing a membership.
- Deleting a group or changing a group's DN.
- Locking or disabling the source account.
- Deleting an object or moving it outside search scope.

Do not assume a user sync schedule covers all such changes automatically.

## 5. SSO Sessions and Tokens Introduce Another Freshness Boundary

### 5.1. SSO Sessions Can Avoid Re-Entering Passwords

A user with a valid Keycloak session can access another client without re-entering their directory password. Thus, "logging in to an application again" is not necessarily a fresh LDAP password verification.

When testing the effect of password changes or account lockouts in LDAP, distinguish:

- Logging in with no existing SSO session.
- Accessing a new client using an existing SSO session.
- Refreshing a token.
- Re-authentication forced by flow and configured policy.

Each scenario can traverse different validation steps. A profile cache setting alone does not govern behavior across all these scenarios.

### 5.2. Tokens Are Issued Snapshots

Suppose an access token issued at 10:00 contains:

```json
{
  "sub": "user-example-123",
  "department": "operations",
  "resource_access": {
    "finance-api": {
      "roles": ["payment-approver"]
    }
  }
}
```

This is only an abbreviated claim example; real tokens also include issuer, audience, expiration, and other fields requiring verification.

If approval rights are removed in LDAP at 10:01, that token does not lose the `payment-approver` claim automatically. Distinguish:

1. When does Keycloak receive the source change?
2. When do new tokens reflect that change?
3. Do applications still accept old tokens or sessions?

Clearing the user cache cannot alter signatures or contents of already-issued tokens. Logging out or revoking sessions also does not automatically notify every API verifying JWTs locally that an unexpired access token must be rejected.

### 5.3. Refresh Tokens Are Not a Promise of Latest Data

Refreshing creates an opportunity to issue new tokens, yet data used to build claims still depends on provider, mappers, caches, and sessions. Test actual claims after refresh rather than assuming refresh always queries all LDAP attributes live.

If an application keeps its own session, receiving a new token must also connect to how permissions are refreshed in that session. An application might preserve permissions from the initial login even though new tokens changed.

## 6. Setting Freshness Targets by Impact Level

Not all data needs updating within the same timeframe.

| Change | Illustrative Target | Design Consequence |
|---|---|---|
| Edit display name | Within hours | Can use periodic sync and longer caching |
| Department transfer for reporting | Within tens of minutes | Check sync schedule and application data |
| Remove admin or approval permissions | Within a short committed window | Must account for source, tokens, and API permission checks |
| Employee offboarding or account compromise | Per emergency revocation workflow | Must coordinate accounts, sessions, tokens, and enforcement points |

Numbers must be driven by system requirements. This table only illustrates classification, not fixed defaults or recommendations for Keycloak.

A well-formed requirement reads:

> After the source system records removal of approval permissions, all new approval requests must be rejected within at most 60 seconds across all relevant APIs.

This requirement measures enforcement behavior. "Cache expires after 60 seconds" only describes a parameter; it does not prove the requirement is met.

## 7. Modeling End-to-End Latency from Source to Access Decision

Total latency can be viewed across stages:

```text
W_source : change appears on the directory endpoint being read
W_ingest : provider or sync receives the change
W_local  : relevant caches and internal data reflect the change
W_token  : old tokens or sessions are no longer accepted per policy
W_app    : application discards old results or sessions
```

In a sequential model where every stage has a verified bound, a conservative upper bound is:

```text
W_effective ≤ W_source + W_ingest + W_local + W_token + W_app
```

This is a design model, not Keycloak's internal formula. Stages may overlap or invalidate together; any stage lacking a clear bound undermines the entire commitment. Sync failures and retries can also push latency past expectations if omitted from the model.

### 7.1. Upper Bound Calculation Example

Suppose a system measured and confirmed these bounds under normal operating conditions:

```text
Source replication:                30 seconds
Change ingestion via sync:         5 minutes
Internal data max staleness:       1 minute
Old token max acceptance:          4 minutes
Application permission cache:      30 seconds
```

The conservative upper bound is 11 minutes. If sync actively invalidates relevant user cache entries, real latency may be shorter. Claiming a shorter bound requires evidence of that mechanism and observed latency cluster-wide.

If the permission-removal requirement is 60 seconds, this configuration fails to meet it. Lowering the user cache TTL to 10 seconds alone will not fix the 5-minute sync stage and 4-minute old token window.

### 7.2. Accounting for Degraded Conditions

If sync fails twice in a row, "runs every 5 minutes" no longer means data is fresh within 5 minutes. Track the latest successful sync timestamp and enforce policy when staleness exceeds thresholds.

For sensitive operations, organizations may require failing closed when permission freshness cannot be confirmed, or using a supplemental permission check service with an appropriate SLA. That decision must be designed at authorization enforcement points; never invent a fallback login path bypassing the identity source when LDAP fails.

## 8. Choosing Cache Policies by Load and Freshness

### 8.1. Start from the Data Read Path

For each critical attribute, trace:

```text
Canonical source
→ Provider or mapper mechanism reading source
→ Local data if any
→ Relevant caches
→ Claims or decisions consuming data
→ Application refresh mechanism
```

Without knowing where an attribute is read, tweaking various TTLs usually just adds noise.

### 8.2. Measure Load Before Slashing TTLs

Short TTLs or `NO_CACHE` can increase LDAP queries, increase login latency, and heighten dependency on source availability. During peak hours, impact can be far greater than single-account testing suggests.

A rough estimate can be based on:

```text
Source queries ≈ operations needing data
                 × source-read ratio
                 × average queries per operation
```

This is only a modeling aid. Measure in practice because one flow can trigger multiple queries for users, groups, and attributes; a partial cache hit does not guarantee the entire flow skips LDAP.

### 8.3. Avoid Unnecessary Thundering-Herd Refreshes

Clearing realm-wide caches can trigger query spikes as many users resume activity simultaneously. In a cluster, this can become a source load and latency incident, especially if LDAP is already degraded.

If only a subset of data has issues, identify targeted update or invalidation mechanisms supported by your version and APIs. If clearing the entire user cache is needed, schedule timing, monitor load, and verify outcomes rather than repeating the operation whenever stale data is reported.

## 9. Caching in a Keycloak Cluster

Cluster caching and invalidation depend on deployment configuration. Do not assume every user cache entry is replicated identically to every node or that every change takes effect across all nodes instantaneously.

Verify the following:

- Whether nodes properly join the cluster and exchange invalidation messages as designed.
- Whether every node shares identical provider and mapper configurations.
- Whether every node hits the same directory endpoint or different replicas.
- Whether any node retains stale data longer or fails to receive updates.
- Whether load balancers and session affinity route all test attempts through a single node.

For instance, all admin test requests hit node A and show the update. Other users land on node B and still see old values. Inspecting only node A can mislead operations into thinking changes are live system-wide.

When measuring freshness, cover real routing paths and record which node processed requests via proper internal observability tools. No need to expose detailed topology info in end-user UIs.

## 10. Repeatable Latency Testing

### Step 1: Pick Test Data

Use a test account and a non-sensitive attribute first, such as a test department. For permission tests, use a test role or group that grants no real production privileges.

Record:

- Source UUID or stable object key.
- Keycloak user ID.
- Relevant provider and mappers.
- Active cache policy, sync schedule, and token lifespans.
- Observation application or API.

### Step 2: Log Timestamps at Each Layer

Example measurement log:

| Timestamp | Event |
|---|---|
| `t0` | Change recorded in canonical source |
| `t1` | LDAP endpoint used by Keycloak returns new value |
| `t2` | Keycloak observes new value along tested read path |
| `t3` | New token contains new claim |
| `t4` | API or application exhibits new behavior |

Synchronize clocks across components. When inspecting tokens for claims, use internal inspection tools and never paste real tokens into external web services.

### Step 3: Run Independent Variants

1. Fresh SSO session and fresh access token.
2. Existing SSO session issuing a new token via supported flows.
3. Valid refresh token.
4. Old unexpired access token.
5. Application holding its own session.
6. Different Keycloak nodes and directory backends.

Do not alter multiple parameters at once within a single test. Keeping a clear link between config changes and observed results isolates which layer causes delay.

### Step 4: Test Under Failure Conditions

In a controlled environment, simulate LDAP timeouts, sync failures, node disconnects, and freshly emptied caches. Observe:

- Which logins succeed or fail, and why.
- Which attributes remain readable from local data.
- Whether stale values are used beyond thresholds.
- Whether alerts fire on the last successful update time.
- Whether sensitive operations obey policy when permission freshness is insufficient.

Do not use results from an already-signed-in account to conclude the system can still perform new authentications when LDAP is unavailable.

## 11. Handling Urgent Change Propagation

A change such as removing administrative permissions requires a multi-layer workflow matching the architecture:

1. Record the change in the authoritative authorization source and verify reading endpoints reflect it.
2. Trigger or verify the mechanism for Keycloak to ingest the change for the exact user, group, or mapper.
3. Invalidate related caches if needed using supported mechanisms.
4. Evaluate Keycloak sessions, refresh tokens, offline sessions, and application sessions per revocation scope.
5. Ensure APIs enforce policy on old access tokens per system requirements.
6. Verify actual rejection behavior and record effective timestamps.

Step 4 alone does not address all issued access tokens. APIs validating JWTs locally may keep accepting unexpired tokens unless supplemental status checks or fresh permission checks meet revocation requirements.

When SLAs are shorter than token lifespans, enforce appropriate controls at enforcement points—such as querying current permissions from an authoritative service for sensitive actions, or a system-supported, verified token status check. Account for the TTL of that check's result as well.

Do not treat any arbitrary revocation option or introspection call as a universal guarantee. Behavior across token types, session states, and related caches must be verified in your deployment configuration.

## 12. Diagnosis by Symptom

| Symptom | Possibilities to Check |
|---|---|
| LDAP returns new value, Keycloak profile stays stale | Import, mappers, sync schedule, or user cache |
| Keycloak profile is fresh, access token is stale | Token was issued prior to the change |
| Fresh token still carries old claims | Protocol mapper data path, session, or related caches |
| Fresh token is right, UI shows stale data | Application session, profile cache, or app-local storage |
| Only some users see delay | Mappers, source scope, unimported accounts, or alternate access paths |
| Only some nodes see fresh data | Clustering, cache invalidation, config drift, or differing directory endpoints |
| Clearing cache repeatedly still does not update | Staleness lives in import layer, source, or mappers; not just user cache |
| Disabling cache slows logins without fresher data | Another read path still serves stale data; LDAP becomes a bottleneck |

Start at the canonical source and trace forward to the application decision. This prevents tweaking Keycloak TTLs when the root cause sits in tokens or API caches.

## 13. What to Monitor?

A federation system needs visibility into both performance and freshness:

- LDAP connection, bind, and query durations per infrastructure measurement capabilities.
- Query error rates and failed sync counts.
- Latest successful sync timestamp alongside failed record counts.
- Cache metrics available in the deployed version and per-node latency.
- Time from a test change until APIs reflect the change.
- Query spikes after deployments, node restarts, or cache clears.

Do not claim the system achieves freshness solely based on high cache hit rates or low login latency. Both metrics can look great while permission data remains stale.

Set alerts on business-impacting staleness thresholds. For instance, alert when the last successful sync exceeds its permitted window, rather than firing a single error alert and going silent while background retries keep failing.

## 14. Real-World Scenario

An organization required payment approval rights to be revoked within at most one minute of an offboarding decision. They set user cache max lifespan to 30 seconds and assumed the requirement was met.

Testing revealed:

- LDAP groups only propagated through a 10-minute sync schedule.
- Access tokens remained accepted by APIs for 5 minutes after issuance.
- The application cached approval rights in its session until user logout.

In this design, a 30-second user cache TTL was not the effective bound on permissions. Application sessions even meant latency had no upper bound aligned with the one-minute requirement.

The team redesigned the revocation path: verified source updates, adopted appropriate change ingestion, coordinated session revocation, and added live permission checks on approval actions. They measured from decision recording until API rejection across different nodes and under degraded conditions.

They kept caching for low-sensitivity profile data because reducing LDAP load remained valuable. Freshness policies were tied to data categories and enforcement points instead of applying a single TTL to every problem.

## 15. Completion Criteria

A clear caching and freshness design must answer:

- Is each critical attribute read from LDAP, imported profiles, or local data?
- Which caches can hold that value, and what invalidates them?
- How do syncs, mappers, sessions, and tokens impact when changes appear?
- Is behavior consistent across every node and directory endpoint?
- Is maximum latency committed at profiles, tokens, or API authorization enforcement?
- When the source or sync fails, how long does the system tolerate stale data?
- Has the emergency workflow been tested against existing tokens and sessions?

Once these questions have measured evidence, caching becomes a manageable performance choice. When only a single TTL is known without tracing the data path, the system lacks a sound basis to promise identity or permission changes take effect on time.