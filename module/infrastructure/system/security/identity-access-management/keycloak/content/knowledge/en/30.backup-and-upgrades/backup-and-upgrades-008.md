# Rolling Update Conditions and When Maintenance Windows Are Needed

A multi-node Keycloak cluster can keep serving when one node stops. That does not prove the cluster can run two different versions simultaneously. Rolling updates are appropriate only when old and new versions are permitted to coexist during transition, data remains compatible, and remaining nodes hold enough capacity to serve traffic.

This lesson helps you decide whether a Keycloak change can roll out node by node or requires a maintenance window. The focus is compatibility, data, and live authentication behavior across OIDC/SAML, MFA, and federated identity sources—independent of connected application frameworks.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish rolling restarts, rolling upgrades, and configuration changes in a cluster.
- Check prerequisites for two node generations operating together during rollout.
- Assess impacts of database schemas, caches, sessions, providers, and integrated protocols.
- Design steps to drain traffic from a node, introduce a new node, observe, and decide whether to proceed.
- Determine when planned maintenance is required and prepare data-compatible rollback paths.

## 2. Distinguishing Operations Often Lumped Together as "Rolling Update"

### 2.1 Rolling Restart

A rolling restart restarts nodes sequentially with the exact same software version and compatible configuration set—for example, replacing a failed host or cycling pods after an assessed operational change.

No version difference does not mean zero risk. Restarts can still drop in-memory-only state, trigger cache rebalancing, cause database connection storms, or reduce cluster capacity while nodes boot.

### 2.2 Rolling Upgrade

A rolling upgrade introduces a new version while the old version is still serving. For a period, two generations may:

- Read and write the same database.
- Participate in the same cluster mechanism or access the same cache layer.
- Handle different steps of a single login flow.
- Accept tokens or sessions created by the other generation.
- Write and read data structures sharing identifiers yet differing in representation.

That is why you must verify supported upgrade paths. "Container starts up" does not prove those cross-generation interactions are valid.

### 2.3 Configuration or Artifact Changes

Some deployments keep the same Keycloak version while changing the base image, themes, providers, startup arguments, or network settings. Their rolling safety must also be evaluated individually.

For example, two nodes running the same Keycloak version yet different provider versions that interpret credentials differently can still be incompatible. Conversely, a simple UI asset tweak may roll out smoothly if themes, config references, and static assets stay compatible.

| Operation | Runs Mixed Keycloak Versions? | What Must Be Evaluated |
|---|---|---|
| Restart same image digest | No | Sessions, caches, graceful shutdown, remaining capacity |
| Swap base image, keep runtime and config | Runtime may stay identical | TLS, OS libraries, artifacts, startup time, connection behavior |
| Upgrade Keycloak to another version | Yes during transition | Upgrade path, database, cache, sessions, providers, protocol behavior |
| Swap provider or auth config | Runtime may stay identical | Data and flow compatibility while both generations serve |
| Change hostname or cluster topology | Not necessarily | Issuer, endpoints, proxy, trust, cluster membership, app connectivity |

## 3. Decision Principle: Support Requires Evidence

Never deduce rolling capability from version numbering alone. A patch release is not automatically safe for mixed-version operation; a schema change also does not automatically mandate full downtime if the supported upgrade path includes compatibility mechanisms.

For the exact version pair, verify:

1. Whether upgrade guides and release notes permit this upgrade path.
2. Whether running old and new versions concurrently is supported in your exact topology, and under what conditions.
3. Whether the release ships a compatibility checking feature or tool; if so, whether results satisfy vendor conditions.
4. Whether restrictions exist for active features, caches, sessions, databases, providers, or image packaging.
5. Whether old nodes must stop prior to a migration step.
6. How far rollback extends once new nodes start and once new data writes occur.

A compatibility checking tool, if provided in your release, is one source of evidence. It does not automatically inspect custom providers, network setups, external IdPs, or every application behavior.

Never use instructions from a different version to justify your current system. Without proven mixed-version support, choose a maintenance plan or investigate further before touching production. Missing technical proof is not something adding extra replicas solves.

## 4. Six Prerequisite Groups That Must All Hold

An upgrade can roll out sequentially only when every condition group below passes.

```mermaid
flowchart TD
    A[Lock old version, new version, and topology] --> B{Rolling path supported?}
    B -- No or unclear --> M[Schedule maintenance window]
    B -- Yes --> C{Database and shared state compatible?}
    C -- No --> M
    C -- Yes --> D{Config, providers, and protocols compatible?}
    D -- No --> M
    D -- Yes --> E{Sufficient capacity and safe node drain?}
    E -- No --> P[Add capacity or revise plan]
    P --> E
    E -- Yes --> F{Rehearsed with failure plan ready?}
    F -- No --> T[Rehearse and finalize runbook]
    T --> F
    F -- Yes --> R[Roll out sequentially with checkpoints]
```

### 4.1 Version and Topology Conditions

Know the exact source version, target version, enabled features, and cache/cluster model. Image digests identify exact bits better than mutable tags.

A rolling path supported in one topology does not automatically apply to another. For example, a single-site cluster differs from a multi-site setup using external data grids or separate failover policies.

Mixed-version operation should be a bounded transition phase. Never treat two versions running together long-term as a supported steady state merely because an upgrade temporarily allows coexistence.

### 4.2 Database Conditions

Both generations must work with the database state during mixed operation. Answer both read and write directions:

- Can new nodes read old records?
- Can old nodes read records written by new nodes?
- Do fields, constraints, and data semantics remain valid for both generations?
- Does migration hold exclusive privileges or long locks that block traffic?
- When does migration run, who triggers it, and can it execute before new nodes take traffic?

A migration that merely adds a column can look low-risk yet still alter constraints, default values, or write behavior. Never infer compatibility solely from SQL operation names.

Database migration locks, if used, coordinate migration execution per their mechanism. They do not turn an incompatible upgrade path into a compatible one or allow skipping requirements to stop old nodes.

Notably, a new node can touch the schema during startup before readiness turns green. Keeping a node out of the load balancer does not mean it has not altered the database.

### 4.3 Cache, Session, and Auth-Flow State Conditions

Beyond schema, reading and writing shared runtime state must remain compatible. User sessions, authentication sessions, coordination data, and cache entries can directly affect node transitions.

For each state type, determine:

| State Type | Question to Answer |
|---|---|
| Authentication session | Can users mid-login continue after a node drains? |
| User session | How do remaining nodes locate and process sessions per design? |
| Refresh tokens and offline sessions | Do required verification states persist and stay compatible? |
| Realm/user data caches | Do changes propagate and invalidate properly between generations? |
| Login protection state | Do temporary lockout or rate-limit decisions remain accurate? |
| Cluster membership | Do new nodes join, old nodes leave, and caches rebalance smoothly? |

Do not assume all sessions live in the database, nor that all sessions live strictly in cache. Follow the storage behavior of your exact version, features, and configuration.

Sticky sessions can reduce cross-node hops or remote state lookups. They do not fix incompatible cluster protocols or data formats. Once a node shuts down, flows pinned to that node still need to migrate or handle interruption per design.

### 4.4 Provider, Theme, and Configuration Conditions

Custom providers must be compatible with the target runtime and with data still read by the old runtime during mixed execution. Check providers involved in user federation, authentication flows, events, or keys if used.

Themes can also break while two generations serve simultaneously. For example, HTML returned by a new node references an asset existing only on new nodes, yet the follow-up asset request gets routed to an old node. Keep asset paths and artifacts compatible during transition or use an asset-serving approach designed for that case.

Nodes must agree on shared settings like public hostnames, per-realm issuers, proxy interpretation, and data sources. A rollout changing hostnames mid-flight can cause intermittent issuer or redirect failures depending on which node serves the request.

One way to reduce risk is upgrading the runtime first while keeping compatible options unchanged, then enabling new features or config shifts after the whole cluster stabilizes on the new version. Splitting steps helps only when that upgrade path permits it; it never substitutes for verifying support.

### 4.5 Capacity and Node Drain Conditions

The cluster must hold enough capacity while missing one or more nodes per rollout strategy. Do not just count replicas; account for CPU, memory, database connections, authentication load, password hashing cost, LDAP/IdP connections, and cache warm-up overhead.

Measure capacity under realistic load, including node startup and cache rebalancing. A cluster sufficient at steady state can overload when new nodes open connections, preload caches, or clients retry simultaneously after errors.

Node draining must coordinate readiness probes, load balancers, and graceful shutdown. Terminating processes immediately on rollout drops in-flight requests even while peer nodes are healthy.

### 4.6 Observability and Failure Plan Conditions

Before rollout, establish:

- Baselines for latency, success rates, database load, caches, and external connections.
- Functional tests using suitable test accounts and clients.
- Clear hold checkpoints after each node or small batch.
- Designated authority to pause rollout and choose the next step.
- Tested backups or recovery set matching the pre-change milestone.
- Clear distinction between when reverting images works and when data restore or forward fixes are required.

Lacking image-only rollback does not automatically forbid every rolling update, provided recovery and remediation paths are clearly accepted. However, you must know this limit before deploying, because it changes risk and incident recovery time.

## 5. Capacity While Missing a Node: An Initial Calculation

Suppose four nodes exist, each measured to sustain 300 authentication requests/sec within target latency. Current load is 600 requests/sec.

When draining one node:

```text
Remaining nominal capacity = 3 × 300 = 900 requests/sec
Load utilization           = 600 / 900 ≈ 66.7%
```

If operations caps rollout utilization at 75% of measured capacity, the initial check passes. If load rises to 780 requests/sec:

```text
780 / 900 ≈ 86.7%
```

That exceeds the set ceiling even though nominal capacity still exceeds load. Scale up first, pick a quieter window, or use a different plan.

This is only a screening calculation. A single requests/sec figure mixing password logins, token refreshes, and admin tasks does not fully describe load. Account for traffic mix, payload sizes, MFA, external system latency, rebalancing, and the database itself. Adding another Keycloak node helps nothing if the database is already out of connections.

In container orchestrators, unavailability budgets and surge settings must align with this math. Voluntary disruption budgets do not replace controller rollout strategy; check specifically how controllers update and how the platform handles drains, evictions, and node failures.

## 6. Safe Node-Drain Sequence

A typical sequence requires:

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant L as Load balancer
    participant K as Old Keycloak node
    participant C as Remaining cluster
    O->>K: Start draining node
    K-->>L: Stop taking new traffic via readiness/drain
    L->>C: Route new requests to remaining nodes
    K->>K: Finish in-flight requests within grace window
    K->>C: Leave cluster via supported mechanism
    O->>K: Terminate process after grace period
    O->>C: Verify service before next step
```

Exact sequence depends on platform. Measure how fast readiness propagation reaches the load balancer, open connections close, and graceful shutdown finishes. If container termination grace periods are shorter than the time the app needs to drain, graceful shutdown misses its purpose.

Never configure liveness probes as full login tests that fail on slow external IdPs and trigger cascading restarts. Readiness, liveness, and synthetic tests serve distinct purposes. Synthetic tests monitor real user flows; they should not directly drive pod restart loops.

After a node leaves, watch cache rebalancing and cluster logs before draining the next node. "All pods show Running" does not mean the cluster has returned to full capacity.

## 7. Checkpointed Rolling Upgrade Runbook

The runbook below applies only after the rolling path for the version pair and topology is confirmed. It does not authorize mixed-version operation on an unsupported path.

### 7.1 Prep Before Replacing the First Node

1. Lock source version, target version, image digest, providers, themes, and configuration.
2. Save compatibility evidence and conditions that must hold during mixed operation.
3. Rehearse on a representative data copy inside an isolated environment.
4. Confirm pre-upgrade recovery set, backup retrieval rights, decryption rights, and measured restore time.
5. Check remaining capacity minus one node; pre-scale surge nodes if needed and verify database limits.
6. Freeze unrelated changes—such as editing auth flows, rotating keys, or changing mappers—to avoid overlapping variables.
7. Set up synthetic tests for critical flows and record baselines.
8. Lock go/no-go criteria, pause thresholds, recovery steps, and decision owners.

A new node pointed at the production database can cause impact before receiving user traffic. Never launch it as a "harmless canary" without checking migrations, cluster membership, and shared state.

### 7.2 Updating the First Node

Introduce the new node and drain an old node per the upgrade path's guidance. Some setups scale up new before draining old; others require draining first. Ordering must respect capacity, resource limits, migrations, and cluster mechanics.

After the first node, verify:

- New node finishes starting cleanly with right config and zero migration or provider errors.
- Cluster membership stabilizes without join/leave flapping.
- Zero cache read/write errors, database timeouts, or connection exhaustion.
- Login and refresh flows succeed across both old and new generations within supported scope.
- Zero per-node errors in issuer, redirects, signatures, or theme assets.
- Latency and error rates stay within agreed thresholds.

Never advance solely because the process is alive or health endpoints return success.

### 7.3 Updating Remaining Nodes

Proceed in planned small batches. After each step:

1. Wait for cluster stability and adequate capacity.
2. Run relevant functional checks.
3. Compare telemetry against baseline.
4. Record outcomes and make an explicit go decision.

Do not hold rigid fixed waits when stability metrics have already verified cleanly; conversely, never advance just because a timer expired while caches or the database remain unsettled.

### 7.4 Closing the Mixed-Version Phase

Confirm every node runs the exact target version and no stray old workloads linger outside the main orchestrator. Check batch jobs, secondary sites, or self-healing controllers that might respawn old images.

Only afterward apply changes deferred for cross-generation compatibility, if planned. Keep monitoring throughout a stabilization window before closing the change and updating baselines.

## 8. Observe What Actually Determines Service Health

### 8.1 Functional Testing

Pick tests matching active capabilities:

| Flow | What to Verify |
|---|---|
| OIDC authorization code | Correct redirects, login, code-to-token exchange, issuer, and signature |
| Refresh token | Refresh per policy; test cross-node requests within designed scope |
| Client credentials | Confidential client obtains token with accurate roles/scopes |
| SAML | Redirect or POST works; assertions and trust relationships match |
| MFA | Second factor succeeds; test enrolled and unenrolled users per policy |
| User federation | Directory login and attribute mapping succeed |
| Identity brokering | Redirect to external IdP, callback, and account linking succeed |
| Authorization | Permitted accounts succeed; unprivileged accounts remain denied |
| Sessions and logout | Session continuation or termination matches published design |

Token checks must inspect security-relevant contents, not just signatures. A validly signed token with broken role mappings is still a critical defect.

In multi-tenant systems, one test realm does not represent all realms. Sample across distinct configuration profiles: local-user realms, LDAP realms, SAML realms, or custom MFA flows. Tenants with unique requirements need dedicated checks.

### 8.2 Telemetry

Monitor at minimum:

- Success and error rates across login, token, and critical endpoints.
- Latency percentiles, not averages alone.
- Errors broken down by node and version to catch regressions exclusive to the new generation.
- Database connections, query durations, locks, and timeouts.
- Cluster status, rebalancing, cache errors, and relevant cache miss rates.
- CPU, memory, queues, restarts, and actual time until new nodes become ready.
- Errors and latencies calling LDAP, IdPs, SMTP, or key services.

Do not classify every login failure as an upgrade bug. Wrong passwords, bad client requests, or policy denials differ from server errors. Classifying errors prevents missing outages while avoiding halting rollouts over password-guessing spikes.

### 8.3 Stop Thresholds

Base thresholds on baseline data, service criticality, and sample size. Group conditions:

- **Stop immediately:** corrupted writes, wrong permission grants, schema errors, cluster incompatibility, or signs of lost credentials.
- **Pause to investigate:** repeated synthetic test failures, server errors exceeding thresholds, or latency breaching targets.
- **Monitor:** brief fluctuations within budget that settle after rebalancing.

Halting a rollout means stopping further node replacements and assessing current state. It does not automatically mean instantly reverting to old images. If new nodes made incompatible data changes, unverified reversion can make things worse.

## 9. When Is a Maintenance Window Needed?

A maintenance window fits when service correctness cannot be preserved while two generations coexist, or when capacity and operations cannot support controlled sequential rollout.

| Situation | Why Rolling Does Not Fit Current Conditions | Path Forward |
|---|---|---|
| Upgrade path requires stopping old nodes | Concurrent generations are unsupported | Schedule maintenance and follow supported upgrade order |
| Migration is incompatible with old version | Old nodes may read or write incorrectly post-migration | Stop all old writers before the breaking step |
| Cache format or cluster protocol incompatible | Cluster may fail exchanging state | Use supported transition procedure; may require full stop |
| Custom provider changes data contract incompatibly | Two generations misinterpret shared records | Redesign into staged rollout or use maintenance window |
| Single-node cluster unable to scale up | No serving node remains when stopped | Announce planned downtime |
| Insufficient capacity minus one node | Remaining nodes risk overload | Add capacity, shed load intentionally, or pick maintenance |
| Topology shift requires resetting shared state | Consistency cannot hold mid-switch | Rehearse and execute cutover window |
| Key compromise or intrusion response | Must stop affected generation/material immediately | Combine containment, key rotation, and planned recovery |
| No proof of mixed-version support | Safe coexistence is unverified | Investigate or use a verified maintenance plan |

A maintenance window does not magically eliminate all risk. It prevents concurrent cross-version writes and provides controlled migration time, yet still requires valid backups, testing, rollback plans, and emergency access.

Some changes can be staged to avoid downtime—such as shipping an intermediate provider compatible with both old and new data formats before switching formats. Use that pattern only after proving bidirectional read/write contracts and cutover mechanics. Never modify Keycloak's internal schema directly to dodge upgrade requirements.

## 10. Running a Maintenance Window

### 10.1 Communicate Accurate Impact Scope

When Keycloak stops serving, fresh logins, token refreshes, and operations calling Keycloak may fail. Applications verifying access tokens locally may keep serving requests with unexpired tokens per policy. Impact therefore varies by application.

Determine beforehand:

- Which systems need continuous logins or refreshes.
- Which service accounts and background jobs will hit token-fetch failures.
- Which apps handle retries/backoff properly versus causing retry storms.
- Which sessions are expected to survive and which may require re-login.
- How user notices are displayed and expected reopening time.

Never disable token verification, drop authorization checks, or arbitrarily extend token lifetimes to mask maintenance. Any policy shift must be evaluated and governed as a separate security change.

### 10.2 Pre-Window Preparation

Pre-pull artifacts, verify digests, stage configs, and confirm required privileges. Backups can run beforehand per supported methods, yet the rollback data point must lock cleanly relative to when writes stop.

Pre-staging environments does not mean booting the new version against the production database early. Strictly separate pulling images and checking artifacts from launching processes that could migrate data.

### 10.3 Stop Writes and Lock Recovery Point

In a full-stop plan:

1. Block incoming requests per designed mechanism and drain active work.
2. Stop old Keycloak nodes and related writers within change scope.
3. Confirm no old nodes respawn via self-healing or scheduled jobs.
4. Capture a consistent backup or recovery point per database mechanism.
5. Record timestamps, versions, and related artifacts.

Blocking load balancer traffic alone does not guarantee zero writes. Lingering processes, background jobs, or admins might still write depending on topology. Conversely, you do not need to stop the database itself just to stop writers unless backup and upgrade procedures require it.

### 10.4 Migrate and Start Target Version

Run migration following the official procedure for your exact upgrade path. Control which process executes migration and how completion is verified. Never boot multiple uncoordinated processes hoping they sort themselves out.

Boot target nodes with pinned artifacts and configs. Keep user traffic out until technical and functional checks pass. Inspect logs for missing providers, invalid options, schema issues, truststore errors, or external connection failures.

### 10.5 Open Service and Monitor

Before reopening:

- Confirm hostnames, issuers, metadata, and keys are right.
- Test login, refresh, MFA, federation, and permissions with chosen fixtures.
- Check themes, redirects, and account recovery flows.
- Verify sessions match expected policy.
- Confirm cluster stability with zero old nodes remaining.

Open traffic observably, then watch client retry waves and cache warming. Services can overload right after maintenance despite passing low-load checks.

## 11. Rollback Must Account for Data

### 11.1 Three Levels of Rollback

| Level | When Appropriate | What Must Be Verified |
|---|---|---|
| Revert artifacts/config | Data and cluster state remain supported by old version | No incompatible data or feature changes occurred |
| Fix forward on new version | Defect is fixable quickly within accepted risk | Fix scope, blast radius, and testability |
| Restore pre-upgrade dataset | Current data cannot run on target revert version | Stop all writers, restore matching data and artifacts, handle lost writes |

Orchestrator deployment rollback normally reverts only images or configs. It does not undo database migrations. Never cite a platform rollback button as proof Keycloak supports downgrades.

### 11.2 Milestones Where Image-Only Revert Ends

Identify milestones such as:

- New node starts migration.
- Data is written in formats old nodes cannot parse.
- New features enable and create durable state.
- Providers alter credentials or user records.
- Keys or secrets rotate alongside the upgrade.

Past those milestones, reverting requires data restoration or a dedicated transition plan. Pre-upgrade backups enable recovery, yet cannot erase outage time or lost writes created after the backup point.

### 11.3 Post-Upgrade Writes

If defects surface after opening the new version to traffic, new users, password changes, permission revocations, or account locks may have occurred. Restoring an old backup loses those updates and can resurrect revoked permissions.

Runbooks must therefore specify how to identify, reconcile, and reapply critical security changes within system capabilities. Never promise to merge arbitrary records from two databases via a generic import. Credentials, sessions, user links, and keys carry security relationships a naive row copy cannot preserve.

If the old version or old keys are tied to an actively exploited vulnerability, reverting to them may be unacceptable. Prioritize remediation, containment, or safe recovery decided by incident response.

## 12. Does Blue-Green Replace Maintenance Windows?

Blue-green helps prepare target environments and shift traffic rapidly, yet does not solve data compatibility on its own.

### 12.1 Two Clusters Sharing One Database

If blue runs the old version and green runs the target version against one database, two generations still read and write shared data. Separate load balancers or deployment names do not remove migration or format incompatibility risks.

The new cluster can modify the database on startup before receiving user traffic. Thus, shared-database blue-green must still obey upgrade path rules.

### 12.2 Two Clusters with Two Databases

Cloning the database and running two isolated clusters raises questions about post-clone writes:

- Who is the authoritative writer?
- How do passwords, permissions, sessions, and new accounts stay consistent?
- How does traffic shift while users are mid-login?
- If reverting, are writes made in the new cluster lost?
- How are issuers, signing keys, and metadata managed so apps verify tokens accurately?

Without a supported and verified data-sync mechanism, you typically still need a write freeze to finalize data and switch over. Never improvise dual-writes across two Keycloak databases as a general solution.

Blue-green is a deployment technique. Data consistency, trust relationships, and rollback mechanics still need explicit resolution.

## 13. Estimating Maintenance Duration

A useful estimate breaks down phases:

```text
Planned window duration
    = traffic drain and writer stop time
    + recovery point finalization time
    + migration time
    + startup and stabilization time
    + pre-open verification time
    + contingency buffer based on rehearsal results
```

Alongside total duration, set a decision deadline. If checks have not passed by that cutoff, execute the predetermined contingency rather than troubleshooting indefinitely.

The illustration below uses hypothetical rehearsal figures:

| Phase | Measured Duration |
|---|---:|
| Drain traffic, finish requests, stop nodes | 4 minutes |
| Finalize and verify recovery point | 6 minutes |
| Migration | 8 minutes |
| Cluster startup and stabilization | 7 minutes |
| Functional verification | 10 minutes |
| Core work subtotal | 35 minutes |

You cannot conclude from this table that a 35-minute window suffices. Budget variance and failure execution time too. If restoring data takes 40 minutes, deciding to roll back at minute 34 of a 45-minute window already breaches the original commitment.

Measure with representative data volumes and artifacts, including backup retrieval, secret fetching, and operator access. Trials on tiny databases routinely underestimate migration and restore times.

## 14. Two Decision Scenarios

### 14.1 Eligible for Rolling

A four-node cluster has an exact upgrade path confirmed to support mixed-version operation in its topology. Checks confirm schema, caches, providers, and config meet conditions. Deployment-hour load fits comfortably within capacity minus one node. Rehearsal tested OIDC, SAML, MFA, and cross-generation refreshes.

Operations can roll out sequentially, starting with one node, observing, and proceeding. They leave unnecessary new features disabled until every node upgrades, matching upgrade-path rules. Backups and failure plans remain ready.

### 14.2 Runtime Supported, Provider Incompatible

A three-node cluster has a supported runtime rolling path, yet a custom provider converts credential records into a format old providers cannot read. In tests, users handled by a new node fail when follow-up requests hit an old node.

Adding replicas or enabling sticky sessions does not fully solve the issue. Two paths exist:

1. Build a staged provider sequence supporting both old and new formats, verify conversion, and drop legacy format support only after transition completes.
2. Absent that compatible bridge, schedule a maintenance window, stop all old writers, convert, and start all nodes on the new provider, keeping a failure data plan ready.

Decisions must reflect the entire deployment bundle. Keycloak core rolling support is a necessary condition here, not a sufficient one.

## 15. Applied Exercise

You operate a Keycloak cluster serving three tenant groups: local users with MFA, employees logging in via LDAP, and partners using SAML. The cluster has four nodes, a custom theme, and a custom provider. Prepare an upgrade decision covering:

1. Evidence needed to confirm rolling support between two specific versions.
2. Compatibility matrix covering database, cache, sessions, providers, themes, and configs.
3. Capacity math minus one node and remaining measurements needed.
4. Scenarios for in-flight logins, refresh tokens, and access denials as requests cross generations.
5. Runbook with a stop point after node one, failure thresholds, and decision authority.
6. Maintenance plan if the provider is incompatible, including write-freeze, backup, and pre-open checks.
7. Handling plan if new nodes migrate the database yet functional tests fail.

A strong design specifies when mixed-version running is allowed, which state must stay compatible, when to halt, and what data may be lost on revert. That forms the basis for choosing rolling updates or maintenance windows per specific change.
