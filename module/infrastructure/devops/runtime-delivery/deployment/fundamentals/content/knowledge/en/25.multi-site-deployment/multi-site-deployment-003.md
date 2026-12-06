# Coordinating Versions When Sites Update Asynchronously

A system deployed across multiple sites may consist of multiple cloud regions, data centers, edge sites, factories, branches, or independent Kubernetes clusters. Sites often cannot update at the exact same time: bandwidth differs, maintenance windows vary, a site may lose connectivity to the control plane, or data may need to synchronize before switching versions. During the transition, sites may run different application versions simultaneously while still having to communicate with one another.

Therefore, multi-site deployment requires a policy to manage **version skew**: the period during which sites run different versions. The goal is to allow phased updates while the system continues operating properly, data is not misinterpreted, and operations knows which sites have updated, which are lagging, and which need halting or recovery.

## 1. Why do sites not update simultaneously?

One site can differ from another in operational conditions:

- **Network:** WAN links are slow, intermittent, bandwidth-constrained, or connected only on a schedule.
- **Change windows:** factories, branches, or customer systems permit maintenance only during specific hours.
- **Data dependencies:** replicas or caches at a site must catch up before the new application is allowed to take traffic.
- **Operational capacity:** some sites have on-site support teams, while others operate remotely or autonomously.
- **Regulatory constraints:** data, keys, or infrastructure components must stay within a specific geographic area.
- **Availability:** a site may currently have an incident, lack capacity, or fail pre-deployment checks.
- **Connectivity models:** continuously online sites, intermittently connected sites, or air-gapped networks.

Consequently, one logical release may be applied as multiple separate deployments. Do not treat completion of a central pipeline as proof that every site is already running the new version.

## 2. Understanding version skew and compatibility windows

**Version skew** is the condition where related components run different versions over the same period. For example, site A runs `3.4` while site B still runs `3.3`, while cross-region services continue exchanging APIs or events between the two sites.

Version skew can appear at many layers:

- Application APIs between sites.
- Event/message producers and consumers.
- Database schemas and replicated data.
- Control plane and site agents.
- Gateways, protocol adapters, or service meshes.
- Caches, search indexes, file formats, and background jobs.
- Configuration, feature flags, and policies distributed independently.

Organizations must define a **compatibility window**: the range of old/new versions permitted to coexist and the communication contracts that must be guaranteed within that range. For example, version `3.4` might support communicating with `3.3` and `3.2`, while dropping support for `3.0`. This is a product policy that must be tested and published explicitly, not inferred from version numbers.

| Concept | Question to answer |
|---|---|
| Version skew | Which versions are currently active together? |
| Compatibility window | Which versions are permitted to communicate during the transition? |
| Minimum supported version | What is the oldest version still supported? |
| Upgrade deadline | By what deadline must lagging sites finish updating? |
| Recovery window | Within what period can a site revert to a prior version while remaining data-compatible? |

## 3. Building a per-site inventory

Coordination is impossible without knowing exactly which sites exist and their current state. Every site needs a stable identifier and enough metadata to determine rollout order.

The inventory should contain:

- `site_id`, display name, site type, and operational owner.
- Region, zone, data center, or logical location.
- Environment, cluster, namespace, and workload group.
- Current application version, artifact digest, and config revision.
- Database/schema version, agent, gateway, and protocol adapter versions.
- Connection state to the control plane and synchronization lag.
- Capacity, load level, health status, and maintenance windows.
- Data residency, key ownership, and deployment constraints.
- Last update timestamp, deployment result, and open incidents.

The inventory must reflect actual state. If a site loses connectivity, its state should be `unknown` or `unreachable`, never left as `healthy` just because the previous heartbeat succeeded. Inventory data also needs timestamps and update sources so operators know its freshness.

## 4. Designing a version compatibility matrix

Before releasing, determine which version combinations can coexist. The matrix should cover bidirectional communication, data reads/writes, and control components.

Illustrative matrix example:

| Sending site / Receiving site | Version 3.2 | Version 3.3 | Version 3.4 |
|---|---:|---:|---:|
| Version 3.2 | Yes | Yes | Conditional |
| Version 3.3 | Yes | Yes | Yes |
| Version 3.4 | Conditional | Yes | Yes |

`Conditional` might mean read-only support, requiring protocol negotiation, or having to disable a new feature. A real matrix must describe the specific conditions rather than simply marking yes/no.

Test these scenarios:

1. New site calls an old site's API.
2. Old site calls a new site's API.
3. New producer emits events for an old consumer.
4. Old producer emits events for a new consumer.
5. New site reads data written by an old site.
6. Old site reads data written by a new site during the recovery window.
7. New control plane manages an old agent and vice versa if bidirectional control is supported.
8. Offline site returns after multiple versions have been released.

Do not assume that API compatibility implies database or message format compatibility. Each contract requires its own verification.

## 5. API and protocol change rules during transition

When sites update at staggered times, additive changes are generally safer than breaking changes.

Prefer:

- Adding optional fields with explicit defaults.
- Keeping old endpoints, methods, fields, and semantics within the compatibility window.
- Having consumers ignore unknown fields where the contract allows.
- Handling unknown enum values safely rather than mapping them to the wrong business state.
- Using protocol/schema versions to distinguish formats when needed.
- Adding capability negotiation so both sides know which features are supported.
- Enabling new features only once both sides are ready.

Avoid changing data types, units, or field meanings, or deleting endpoints while sites still run older versions. If a change cannot remain compatible, use adapters, versioned endpoints/topics, or a migration batch with clear stop conditions.

## 6. Expand-and-contract for distributed data

Schemas and data typically update more slowly than code because each site may own a dedicated database or local replica. The expand-and-contract pattern preserves compatibility when sites do not update simultaneously.

A reference sequence:

1. **Expand:** add new fields, tables, or structures that old code can ignore.
2. **Deploy compatibility code:** release a version capable of reading both old and new data.
3. **Backfill:** migrate data in batches with checkpoints and rate limits.
4. **Verify replication:** confirm new data has reached the required sites and lag is within thresholds.
5. **Switch reads/writes:** gradually transition to the new structure once all writers/readers are compatible.
6. **Observe:** monitor mismatches, legacy consumers, and rollback readiness.
7. **Contract:** remove old structures only after all sites and consumers have exited the compatibility window.

Do not contract simply because most sites have updated. An offline site may reconnect with old code and need to read the current schema. If compatibility cannot be maintained for that site, enforce a mandatory upgrade procedure or isolate the site before allowing it to reconnect.

## 7. Wave-based rollout strategy

Wave-based deployment groups sites to limit blast radius and learn from early groups before expanding.

A common grouping:

- **Lab/test sites:** test environments configured close to real sites.
- **Pilot sites:** one or a few representative sites with supportive owners and strong recovery capability.
- **Low-risk wave:** sites with low load or few cross-region dependencies.
- **Regional waves:** expand by region/cluster or groups sharing characteristics.
- **Broad rollout:** the majority of remaining sites after prior waves pass gates.
- **Exception wave:** special, offline, or constrained sites needing dedicated handling.

```mermaid
flowchart TD
    A[Build and verification] --> B[Lab/test sites]
    B --> C[Pilot wave]
    C --> D{Gate passed?}
    D -->|No| E[Pause and investigate]
    D -->|Yes| F[Low-risk wave]
    F --> G{Gate passed?}
    G -->|No| E
    G -->|Yes| H[Regional waves]
    H --> I{All waves passed?}
    I -->|No| E
    I -->|Yes| J[Broad rollout]
    J --> K[Verify and close release]
```

Do not pick waves based solely on site count. Consider shared dependencies, cross-region traffic, local support capability, data ownership, and representativeness. The pilot must be representative enough to surface issues while keeping blast radius small.

## 8. Choosing update order across sites

Rollout order affects communication throughout the process. Several principles:

- Update gateways/protocol adapters first if they must understand both old and new formats.
- Update consumers to read new messages before producers start emitting them.
- Expand schemas before deploying code that depends on those schemas.
- Update central or hub sites in a tested order if they coordinate cross-region traffic.
- Pilot at a site with full observability and fast recovery.
- Avoid simultaneously updating all sites that depend on the same database, broker, or control plane.
- Retain sufficient capacity on the old version while the new wave is being verified.

Exact ordering depends on topology. In active-active, two sites may accept writes concurrently; in active-passive, the standby site may have different version requirements before failover. Simulate both rollout and failover under version skew.

## 9. Managing the control plane and site agents

Many multi-site systems have a central control plane and local agents/controllers. If the two sides update out of sync, management protocols can also break.

The design should define:

- Which agent versions the control plane supports.
- Whether older agents can ignore new fields/commands.
- Whether the control plane can discover an agent's capabilities before sending new commands.
- Whether agents can continue operating safely when disconnected from the control plane.
- Whether locally cached configs/commands have versions and expirations.
- How desired state and actual state are reconciled when an agent reconnects.
- Whether an agent can be rolled back without losing site state or access.

A useful rule is **the control plane does not send commands that the target agent has not declared support for**. Capability negotiation or versioned APIs prevent a newer control plane from inadvertently sending an unintelligible command to an un-updated site.

## 10. Disconnected or late-updating sites

Offline sites are normal in some edge or constrained-network models. Do not let a central pipeline wait indefinitely or mark a site succeeded without evidence.

When a site disconnects:

1. Mark the site `unreachable`/`unknown` along with the last heartbeat timestamp.
2. Leave the site's deployment status as unverified.
3. Do not resend non-idempotent commands when it is unknown whether the previous command ran.
4. Retain the signed artifact/config bundle and target version in the release record.
5. Set an expiration policy on deployment commands so a site does not apply a stale release upon reconnecting.
6. When the site comes online, verify actual version, data lag, and compatibility before proceeding.
7. Re-run preflight checks; if the release has exited the compatibility window, require an upgrade along a supported path.

Offline sites should not be counted as pass or fail for a wave without their own distinct status. Release reports should show `partially_deployed`, `pending_sites`, or an equivalent status.

## 11. Distributing artifacts to bandwidth-constrained sites

For remote or air-gapped sites, pulling images directly from a central registry can be slow or unfeasible. Use registry mirrors, regional caches, or offline release bundles.

Principles:

- Distribute artifacts by digest and preserve the exact tested content.
- Sign bundles/manifests and verify signatures at the site before installation.
- Include per-file checksums and verify integrity after transfer.
- Use authenticated, encrypted, and audited distribution channels.
- Restrict permissions to import into local registries.
- Record source, timestamp, digest, and receiving person/agent for bundles.
- Enforce expiry or release policies to prevent accidentally installing outdated packages.
- Maintain sufficient storage and resume mechanisms so interrupted transfers do not corrupt artifacts.

When using OCI images, you can sync images via registry mirrors while still pinning digests. When using offline bundles, manifests must list all required artifacts, dependencies, and versions; do not ship only a binary without its corresponding base image or migrations.

## 12. Steering traffic across sites with different versions

During a rollout, traffic may flow across new and old sites. Routing must ensure clients reach a site capable of handling the corresponding request and data.

Points to evaluate:

- Do both old and new sites support the API/protocol the client is using?
- Can routing be done by version/capability or tenant?
- Are sessions shared or pinned to the initial site?
- Can retries/failover hit a site running a different version?
- Does the receiving site have the latest data or tolerate data lag?
- Do DNS TTL, connection draining, and long-lived connections keep sending traffic to the old site?
- Can a faulty site be isolated without overloading remaining sites?

If sites are protocol-incompatible, do not distribute requests arbitrarily between them. You may need capability-based routing, compatible adapters, or temporarily preventing the old site from receiving certain new request types.

## 13. Active-active, active-passive, and data write authority

The multi-site operating model determines how versions are updated and traffic is shifted.

| Model | Characteristics | Risks under version skew |
|---|---|---|
| Active-active | Multiple sites serve traffic and may write concurrently | Different versions may apply different business rules or schemas to shared data |
| Active-passive | One primary site serves, another stays standby | Standby may not be current enough or compatible during failover |
| Regional ownership | Each site/region owns a portion of data or tenants | Moving tenants between sites requires checking versions and schemas on both sides |
| Edge/offline-first | Site processes locally while disconnected, syncs later | Accumulated events and data may have been created by an older version over a long period |

In active-active, clearly define writer ownership, conflict resolution, and data compatibility between old/new versions. Do not allow two different versions to write to the same data source with incompatible semantics.

In active-passive, test failover while primary and standby run two different versions. If standby has not been upgraded, know whether it can accept traffic and process current logs/replication.

## 14. Data synchronization and replication lag

A site may have installed the new version yet lack the data needed to serve requests. Conversely, a data replica may have received a new schema while the site's application remains on an older version.

Metrics to track:

- Replication lag by time and transaction/offset count.
- Consumer lag and event stream backlog.
- Event apply error or conflict rate.
- Schema version and migration checkpoint at each site.
- Backfill remaining count and reconciliation mismatches.
- Latest snapshot/CDC watermark timestamp.
- Ability to read both new and old data during the compatibility window.

Before shifting traffic or failing over, set acceptable lag thresholds according to consistency and RPO requirements. Do not use a single threshold for all systems: payment data has different requirements than caches or rebuildable content.

If replication lag exceeds thresholds, keep the site from receiving write traffic, restrict request scope, or wait for sync. Do not mark a rollout complete merely because the site's processes are healthy.

## 15. Managing feature flags and capabilities per site

When sites run different versions, feature flags can enable new capabilities per group. However, flags must be tied to a site's actual capabilities and version.

Recommendations:

- Use a capability inventory to identify which sites support a feature.
- Enable flags only after code, schema, and dependencies at the site meet conditions.
- Define safe defaults when a site does not receive flag updates.
- Record flag revisions, cohorts, and change timestamps.
- Avoid enabling features requiring new protocols on sites running older versions.
- Set expiration dates and owners for transition flags; do not leave temporary flags around indefinitely.
- Test behavior when flags are stale or the control plane loses connectivity.

Feature flags do not replace compatibility. If the old version cannot understand data created by a new feature, merely turning off the flag after an incident does not guarantee already-written data can be read back.

## 16. Per-site gates and statuses

Each site needs independent pre-, mid-, and post-deployment gates. The overall release is considered complete according to defined policy only once the status of all mandatory sites is verified.

Pre-deploy gates:

- Site is reachable or has an approved offline deployment plan.
- Capacity, disk, network, and storage meet requirements.
- Artifact digest, signature, and provenance are valid.
- Agent/runtime supports the target version.
- Data replication and migrations meet prerequisites.
- Appropriate backups/checkpoints and recovery paths exist.
- No incident or change freeze blocks deployment.

Post-deploy gates:

- Workloads run the exact digest and config revision.
- Readiness, smoke tests, and business checks pass.
- Routing directs traffic to the right site/version.
- Replication lag and queue backlog are within thresholds.
- Per-version/region metrics remain stable over the observation window.
- The site reports a heartbeat and deployment result with a fresh timestamp.

Site statuses can include `pending`, `preflight_failed`, `deploying`, `verifying`, `succeeded`, `paused`, `failed`, `unreachable`, `rollback_in_progress`, and `rolled_back`. Enum names vary by platform, but clearly distinguish sites that have not run, are running, failed, and are unverified.

## 17. Per-site pause, resume, and rollback

A failure at one site does not necessarily require rolling back the entire system. If sites are independent and data is compatible, you can pause just the affected site while other sites proceed per policy.

Before deciding:

- Determine whether the failing site shares a database, queue, or control plane with other sites.
- Check whether traffic and data can be safely shifted to other sites.
- Determine whether the site has applied migrations or emitted new events.
- Check whether the old version at the site remains compatible with current data.
- Determine whether rollback creates version skew exceeding the compatibility window.
- Record a decision record and owner for the paused site.

Resuming requires re-running preflight checks, verifying the actual version, and checking whether the release is still inside the compatibility window. If not, upgrade via intermediate versions or apply a supported recovery bundle.

Per-site rollback can create a mixed-version state longer than expected. Update inventory, routing, and version policies after each action so no site is mistakenly treated as synchronized.

## 18. Minimum version policies and overly stale sites

A site can miss multiple releases due to disconnection or deferred maintenance. If a site runs an overly old version, updating directly to the latest version may be unsupported due to schema, protocol, or agent changes.

Policy should specify:

- Minimum supported version and mandatory intermediate versions.
- Maximum duration a site may remain outside the compatibility window.
- How stale sites are detected and who is responsible.
- Whether backups, snapshots, or data exports are required before upgrading.
- How multi-step schema/protocol migrations are handled.
- Conditions for isolating old sites from traffic or the control plane.
- Re-entry procedures after upgrading and verifying data.

Do not allow an overly stale site to rejoin an active-active cluster immediately upon network recovery. First verify version, schema, identity, certificates, backlog, and local data to prevent replaying old events or creating conflicts.

## 19. Example: updating three regions in batches

Suppose the `orders-platform` system has three regions: `ap-southeast-1`, `eu-west-1`, and `us-east-1`. Version `4.2` adds an optional field to events and supports reading old/new schemas. Sites currently run `4.1`; the database has been expanded but not yet contracted.

A deployment plan:

1. Verify image digest `4.2`, signature, provenance, test reports, and schema compatibility.
2. Update gateways/consumers in the test environment to read both old and new events.
3. Deploy pilot in `ap-southeast-1` with limited traffic; monitor error rates, consumer lag, and data mismatches.
4. Once the pilot passes gates, update `eu-west-1`; keep `us-east-1` on `4.1` while verifying the compatibility matrix for cross-region communication.
5. Monitor replication lag and event backlogs between the two updated regions and the remaining old region.
6. When `us-east-1` enters its maintenance window, run preflight and deploy the same digest `4.2`.
7. Verify all three regions, routing, failover, and business outcomes.
8. Retain the old schema during the recovery window; contract only after all sites and consumers have left `4.1`.

If `us-east-1` is offline for several days, the overall release remains in a partial/pending state. Do not delete old fields merely because the other two regions updated. When the site returns, verify version, backlog, and data before allowing it to receive traffic.

## 20. Example: an edge site disconnects during an update

An edge site receives bundle `5.1` but disconnects after installing the artifact and before sending verification results. The control plane does not know whether the site finished updating.

Handling procedure:

1. Keep the deployment in `unknown`/`unreachable` status; do not guess and mark it failed or succeeded.
2. Look up the operation ID and state from the last connection if the local system maintains a journal.
3. When the site comes online, the agent reports actual artifact digest, config revision, and migration state.
4. If the artifact is installed but traffic is not yet open, resume idempotent verification.
5. If migrations partially ran, use migration history/checkpoints to determine the continuation point.
6. If the bundle has expired or the compatibility window has closed, do not apply it automatically; require a supported upgrade plan.
7. Emit a reconcile event, update inventory, and save evidence for the execution.

This example shows that a timeout between the control plane and a site does not mean the operation failed to execute. A journal or operation ID is needed to reconcile before retrying.

## 21. Observability for multi-site rollouts

Observability must show both per-site status and the overall release picture.

Useful dimensions:

- `release_id`, `deployment_id`, `site_id`, and `execution_id`.
- Artifact digest, source revision, config revision, and schema version.
- Site version, agent version, and capability set.
- Region, cluster, environment, and rollout wave.
- Deployment phase, status, attempt, and completion time.
- Replication lag, queue lag, health, error rate, and latency by site/version.
- Last heartbeat timestamp and event ingestion lag.

Dashboards should display a site × version matrix or wave timeline, while allowing drill-down into logs/traces and evidence per deployment. Metric labels need bounded cardinality; unique IDs like deployment ID can be stored in events/logs or traces rather than attached to every metric series.

Change markers should be emitted per site and phase: started, artifact applied, traffic shifted, verification completed, paused, and rolled back. Overall release markers can summarize status, but do not replace detailed per-site events.

## 22. Common mistakes

- **Assuming every site runs the same version:** stale inventories or offline sites distort overall status.
- **Deploying to all sites simultaneously:** a common bug spreads before there is a chance to observe a pilot.
- **Not defining a compatibility window:** two versions run simultaneously without an explicit communication contract.
- **Checking APIs only:** overlooking schemas, messages, caches, control plane, and replicated data.
- **Contracting schemas while old sites remain:** offline sites returning cannot read current data.
- **Marking offline sites succeeded:** release records fail to reflect actual state.
- **Retrying commands after timeouts without reconciliation:** may apply migrations or create resources twice.
- **Letting stale sites rejoin active-active immediately:** old events and skewed data can cause conflicts.
- **Using tags instead of digests:** sites may pull different content despite identical tags.
- **Enabling new features before all consumers support them:** old sites cannot understand new events or protocols.
- **Rolling back per site without updating routing/inventory:** traffic may route to incompatible versions.
- **Treating a rollout as done when the control plane finishes:** some sites may not have received or verified the artifact yet.

## 23. Multi-site version coordination checklist

**Inventory and compatibility**

- [ ] Inventory exists with `site_id`, owner, region, version, digest, config, and heartbeat.
- [ ] Compatibility window and minimum supported version are defined.
- [ ] Bidirectional compatibility matrix exists for APIs, events, schemas, agents, and control plane.
- [ ] Writer ownership, replication lag, and failover conditions are defined.
- [ ] Migrations follow expand-and-contract and preserve an adequate recovery window.

**Rollout plan**

- [ ] Waves are chosen based on risk, topology, and supportability.
- [ ] Pilot is representative and has a recovery option.
- [ ] Artifacts are pinned by digest and distributed with signature verification.
- [ ] Update ordering across consumers, producers, gateways, schemas, and applications is clear.
- [ ] Offline sites have dedicated statuses, expiry, and reconciliation procedures.
- [ ] Each site has preflight, verification, and an owner.

**Traffic and data**

- [ ] Routing does not send new requests to sites lacking protocol/capability support.
- [ ] Replication lag, queue backlogs, and schema versions are within thresholds.
- [ ] Sessions, caches, events, and local data are compatible across versions.
- [ ] Active-active/active-passive failover is tested under version skew.
- [ ] Old structures are not contracted while dependent sites or consumers remain.

**Control and recovery**

- [ ] Site states distinguish pending, deploying, verifying, succeeded, failed, and unreachable.
- [ ] Timeouts are reconciled via operation ID/journal before retrying.
- [ ] Pause/resume/rollback are scoped by site and checked for compatibility.
- [ ] Decision records, change markers, and evidence are saved for each wave/site.
- [ ] Overall release accurately reflects completed sites and pending sites.

Coordinating versions across multiple sites is about managing a period of coexistence between versions, not just pushing the same package to many places. Maintain an accurate inventory, test the compatibility matrix, roll out in waves, and expand only when each site passes gates. For lagging or offline sites, preserve unverified status, reconcile before retrying, and do not remove old structures until every relevant site has exited the compatibility window. This approach keeps the system serving during distributed updates while maintaining control over data, traffic, and recoverability.
