# Verifying the Recovery Plan When a Failure Domain Is Unavailable

Multi-site systems are typically designed to continue serving when part of the infrastructure fails. However, having multiple regions, data centers, or edge sites does not automatically guarantee recoverability. The standby site may lack capacity, data may be out of sync, application versions may be incompatible, or routing may keep sending requests to the failed domain. A plan that merely lists traffic-switching steps without verifying data, dependencies, and operational readiness can fail right when needed.

A **failure domain** is the scope of infrastructure or components that can be affected by a single root cause, such as an availability zone, region, data center, cluster, network segment, or shared system. A **recovery plan** describes how to maintain or restore service when a failure domain becomes unavailable. Verifying the recovery plan is the process of proving through tests and evidence that the organization can detect outages, isolate the failed domain, shift or restore workloads, preserve data, and bring the service back to a stable state within committed objectives.

## 1. Identifying the failure domain and incident scope

Not every failure requires shifting the entire system to a standby site. First determine which failure domain is down and which components are actually affected.

Common failure domains:

- **Process/container:** a process or group of replicas crashes while nodes and networking still operate.
- **Node/host:** a server, hypervisor, or node pool can no longer serve workloads.
- **Availability zone:** multiple nodes, storage, or networking in the same zone are affected.
- **Region/data center:** the control plane, networking, storage, or foundational services of an entire area are unavailable.
- **Network domain:** WAN links, private links, DNS, routing, or firewalls between sites are disrupted.
- **Shared dependency:** a shared identity provider, registry, database, broker, KMS, or control plane fails.
- **Administrative/security domain:** credentials, policies, or administrative accounts are compromised, forcing a domain to be isolated.

Incident scope must be documented by service, region, cluster, tenant, business flow, and dependency. For instance, a region that loses connectivity to the control plane while workloads keep running may require an independent operating procedure; it differs from a full regional power outage where no requests can be served.

## 2. Distinguishing degraded operation, failover, and disaster recovery

These three states have different objectives:

| Concept | Meaning | Example |
|---|---|---|
| Degraded operation | Service continues operating with reduced features or capacity | One zone is lost; remaining zones keep serving at lower capacity |
| Failover | Transferring roles or traffic from a failing component/site to a standby | Switching primary database to a promoted replica |
| Disaster recovery (DR) | Restoring service and data after a major outage disables or loses a domain | Restoring workloads in another region after the primary region becomes unusable |

Failover can be a step within DR, yet it is not always sufficient. Shifting traffic alone while standby data is stale leaves the service running yet returning incomplete data. If standby capacity is insufficient, failover succeeds at the control plane yet causes immediate overload afterward.

## 3. Defining RTO and RPO objectives

Recovery plans need measurable targets. Two commonly used metrics are:

- **Recovery Time Objective (RTO):** the target time window to restore a service or business flow to a defined operational level after an outage.
- **Recovery Point Objective (RPO):** the maximum acceptable data loss, typically expressed as the time span of data that could be lost up to the moment of failure.

For example, an RTO of 30 minutes means the goal is to restore service within 30 minutes per the agreed definition. An RPO of 5 minutes means the organization accepts losing at most about 5 minutes of recent data in the considered scenario. These are targets requiring verification, not automatic guarantees created by a provider or multi-region architecture.

RTO/RPO can differ by service and data. A static info page can tolerate a longer RTO than a payment system. Caches can be regenerated and have a different RPO than transactional databases. Define measurement scope explicitly: API, full business journey, read capability, write capability, or batch processing too.

## 4. Mapping dependencies and recovery paths

A standby site can serve only if all essential dependencies are also ready or have alternatives. Build the dependency map along business flows, not just an infrastructure list.

Components to check:

- Application workloads, workers, schedulers, and background jobs.
- Primary/replica databases, transaction logs, backups, and promotion mechanisms.
- Message brokers, topics/queues, consumer offsets, and dead-letter queues.
- DNS, load balancers, ingress, gateways, service discovery, and network policies.
- Identity providers, certificate authorities, KMS/HSM, and secret managers.
- Container/package registries, artifact mirrors, and package distribution systems.
- Caches, search indexes, object storage, and shared file systems.
- Monitoring, alerting, log/trace pipelines, and incident communication channels.
- External systems such as payment providers, email, webhooks, or partners.

For each dependency, record its hosting site, which failure domains can affect it, whether redundancy exists, how data synchronizes, how access is granted, and which recovery steps depend on it. Crucially, do not place all DR tooling inside the same failure domain as the system being recovered.

## 5. Choosing an appropriate recovery model

Redundancy architecture determines automation level, complexity, and recovery cost.

| Model | Characteristics | What to verify |
|---|---|---|
| Backup and restore | Restore from backups/snapshots onto new infrastructure | Backups can be restored, recovery duration, and data replay capability |
| Pilot light | Keep minimal core components at standby site | Can dependencies and capacity scale out within RTO |
| Warm standby | Standby site runs pre-provisioned at reduced capacity | Scale-up, data promotion, and traffic shift meet RTO/RPO |
| Hot standby | Standby site is nearly ready to take full load | Replication, fencing, capacity, and state synchronization |
| Active-passive | One primary serving site, another waiting to take over | Failover/failback and single-writer protection |
| Active-active | Multiple sites serve traffic concurrently | Conflict resolution, consistency, routing, and isolating failed sites |

No single model is best for all systems. Choose based on RTO/RPO, data criticality, topology, cost, and operational capability. An active-active architecture can still lose data or stop serving if a shared dependency fails.

## 6. Verifying replication and data consistency

Shifting traffic to a standby site is safe only when data there meets business requirements. Replication can be synchronous, asynchronous, or event/CDC-based; each model has its own limits.

Before failover, know:

- Replication lag by time, transactions, or offsets.
- Last commit acknowledged at the primary site.
- In-flight or uncommitted transactions when the site disconnected.
- Consumer lag, message backlogs, and unapplied events.
- Schema/migration version at the standby site.
- Replication error rate, conflicts, and un-backfilled data.
- Ability to reconcile row counts, checksums, and business invariants.

With asynchronous replication, some transactions committed on the primary may not have reached the standby at outage time. Actual RPO depends on replication lag and the last recoverable data point. Do not claim an RPO of 0 unless architecture and evidence prove it.

After switching over, verify data using critical business invariants such as balances, order totals, payment states, key relationships, and uniqueness. Checking merely that the database process started is insufficient.

## 7. Preventing split-brain and protecting write authority

Split-brain occurs when two sites both believe they are primary or both hold write authority over the same logical dataset. This can cause conflicts, overwrites, or two independent transaction streams.

The recovery plan must define:

- Leader/quorum election mechanisms or authority to promote a primary.
- How the old site is fenced before granting write authority to the new site.
- Leases, epochs, generations, or fencing tokens to reject old writers.
- Rules for handling situations when sites cannot reach each other.
- Writer ownership by database, shard, tenant, or partition.
- How dual active writers are detected.
- Procedures to resolve conflicting data if split-brain occurred.

Do not promote a standby solely because heartbeats from the primary stopped arriving. Lost communication may result from a network partition while the primary still runs and accepts writes. Require a reliable fencing mechanism, such as revoking write permissions, network isolation, or fencing tokens enforced by storage/databases.

## 8. Verifying standby site capacity

A standby site may be healthy at low load yet lack capacity when taking full traffic. Capacity verification must use expected load, including scenarios where other dependencies also absorb shifted load.

Evaluate:

- CPU, memory, disk IOPS, network bandwidth, and connection limits.
- Maximum replicas, node quotas, autoscalers, and scale-up time.
- Database connections, write throughput, read replicas, and storage capacity.
- Broker throughput, partitions, consumer concurrency, and backlog drain rates.
- Load balancers, NAT, firewalls, gateways, and API rate limits.
- Cache warm-up, search capacity, and object storage request limits.
- Reserve capacity while remaining sites continue serving normal traffic.
- Headroom for retry storms, traffic surges, and recovery jobs.

Tests should simulate real traffic or representative load, including peaks, bursts, and request mixes. If failover forces a remaining site to carry double load while quotas suffice only for a fraction, shed traffic, prioritize business flows, or add capacity before marking the plan passing.

## 9. Preparing artifacts, configs, and secrets for recovery

During a major outage, the registry or configuration management system at the primary site may be unreachable. The standby site must be able to obtain the right approved artifacts and configuration.

Recovery packages should specify:

- Artifact digests, signatures, and provenance.
- Manifest versions, Helm charts, or deployment bundles.
- Config revisions and secret references/versions suitable for the target site.
- Schema migrations and compatibility windows.
- Required agent, runtime, gateway, and toolchain versions.
- Policies, certificate chains, and workload identities.
- Dependency endpoints and routing configs of the standby site.
- Instructions to verify integrity before applying.

Do not copy raw secret values into standard bundles. Secrets must be provisioned via the target site's secret manager/KMS or protected recovery mechanisms. Verify beforehand that keys are accessible at the standby site; an encrypted database backup without an accessible decryption key is not a usable recovery plan.

## 10. Detecting failure domains and deciding to trigger DR

Automated detection can use health checks, heartbeats, synthetic transactions, metrics, and control plane signals. However, failover decisions must avoid false positives and split-brain.

A detection workflow can include:

1. Confirming multiple independent signals show the site is down.
2. Distinguishing a local application fault from a full-site outage or network partition.
3. Checking the health of dependencies and the standby site.
4. Identifying affected users, tenants, and business flows.
5. Confirming decision authority/approval per incident severity.
6. Recording timestamp, evidence, incident ID, and initiating person/automation.
7. Executing fencing/containment before granting write authority or shifting traffic if required.

For severe outages, pre-approved automated actions may exist. However, automation needs clear conditions, idempotency, auditing, and stop mechanisms when state is indeterminate. If you cannot prove the primary site is fenced, do not automatically grant write authority to the standby site.

## 11. Controlled failover workflow

A reference failover workflow for active-passive:

1. **Declare incident:** confirm the failure domain and open an incident record.
2. **Freeze changes:** halt rollouts, migrations, and unnecessary changes.
3. **Fence primary:** prevent the primary site from continuing to write or serve conflicting flows.
4. **Assess data:** identify replication position, last transaction, and actual RPO.
5. **Promote standby:** grant primary authority using the designed quorum/fencing mechanism.
6. **Start/scale workloads:** launch the right artifacts/configs at the standby site.
7. **Verify dependencies:** databases, brokers, identity, storage, DNS, and networking.
8. **Switch traffic:** update routing/DNS/load balancers following calculated order and TTLs.
9. **Run verification:** health checks, smoke tests, business transactions, and data invariants.
10. **Observe:** monitor metrics, logs, traces, backlogs, and error budgets over the verification window.
11. **Communicate:** share status updates, blast radius, and remaining limitations.

Exact sequences may differ for active-active or orchestrated platforms. What matters is that each step has entry/exit criteria, an owner, a timeout, and evidence. Do not mark failover complete when traffic has shifted if data verification or business checks have not yet passed.

## 12. Coordinating DNS and traffic during site switches

Traffic can be shifted via DNS, global load balancers, anycast, service meshes, or routing control planes. Each method has different propagation times and caching behaviors.

Before executing:

- Determine DNS TTL and how long resolvers/clients can hold stale caches.
- Check health checks and target groups of the standby site.
- Account for connection draining, long-lived connections, and session affinity.
- Verify TLS certificates, hostnames, SNI, and trust chains at the target site.
- Verify routes, firewalls, WAF, rate limits, and network policies.
- Have a plan to shed load or prioritize critical endpoints if capacity is limited.
- Monitor actual request ratios reaching each site after cutover.

Do not rely merely on a changed DNS record to conclude traffic has moved. Verify from client, gateway, and backend perspectives, and monitor requests still hitting the old site. With long-lived connections, traffic may keep using connections opened prior to cutover.

## 13. Restoring background services and async jobs

APIs may run after failover while workers and schedulers remain stopped or misprocess backlogs. The recovery plan must cover all asynchronous flows.

Check:

- Do producers emit events to the right site/cluster broker?
- How far have consumer offsets recovered?
- Can in-flight messages be redelivered?
- Do scheduled jobs run twice across both sites?
- Does scheduler/leader election guarantee only one exclusive runner?
- Are dead-letter queues and retry queues preserved?
- Do side effects such as email, payments, or webhooks carry idempotency keys?
- Can backlogs drain without overloading dependencies?

Before enabling workers at the standby site, verify job ownership and checkpoints. If both old and new sites run schedulers without fencing, a task can execute twice. For messages with uncertain completion status, use operation IDs and reconciliation before replaying.

## 14. Protecting identity, certificates, and key management

A standby site may have running workloads yet fail to serve if it lacks required identities or keys. This dependency is frequently overlooked when drills focus only on the application/database.

Recovery tests must verify:

- Workload identities can obtain tokens with the right audience/scopes.
- Service accounts/roles at the standby site hold least-privilege permissions needed.
- Certificates are valid, match hostnames, and have trusted CA chains.
- KMS/HSM holds required keys and appropriate decrypt/sign permissions.
- Secret manager has secret references/versions and auditing.
- Token/certificate rotation does not depend entirely on the lost site.
- Credential revocation procedures for a compromised site still work.

Do not rely on full-privilege admin credentials as the default DR solution. If break-glass identities exist, enforce access controls, time limits, approvals, auditing, and post-incident revocation procedures.

## 15. Recovery when the control plane or operational tooling is affected

If the control plane, CI/CD, registry, or observability resides in the same region as the primary site, they may also become unreachable during an outage. The recovery plan must define how to operate when central tools are unavailable.

Prepare:

- Runbooks and recovery packages accessible independently of the failure domain.
- Signed config/manifest copies and artifacts in registry mirrors or standby stores.
- Endpoint lists, permissions, and procedures to connect to the standby site.
- Incident communication channels independent of failed infrastructure.
- Ways to verify status directly from the site or backup control plane.
- Controlled manual procedures if automation is unavailable.
- Logs/audits shipped to an independent location or buffered locally.

Offline runbooks need versions, owners, verification dates, and checksums/signatures. Outdated instructions can cause harm if endpoints, commands, or migration sequences have changed.

## 16. Verifying RTO and RPO via drills

RTO/RPO cannot be confirmed solely by reading architecture diagrams or replication configs. Measure actual timings and data points in controlled drills.

Measure RTO across milestones:

- Incident start or simulation timestamp.
- Detection and incident declaration timestamp.
- Fencing/containment completion timestamp.
- Database and dependency readiness timestamp.
- Workload healthy timestamp.
- Traffic switch timestamp.
- Business flow pass and service recovery declaration timestamp.

Measure RPO by:

- Recording transactions/events with IDs and timestamps prior to the drill.
- Identifying the last commit/offset present at the recovered site.
- Comparing recovered data against the set of acknowledged transactions.
- Reconciling missing, duplicate, out-of-order data, and side effects.
- Computing the potential data loss window per the service's RPO definition.

Do not take the Pod Ready timestamp as final RTO if users still cannot complete transactions. RTO must be measured at the service level committed by the organization, such as completing critical business journeys.

## 17. Levels of recovery drills

Realism and blast radius can be increased gradually:

| Format | Execution | What it proves |
|---|---|---|
| Tabletop exercise | Team walks through scenarios and decisions using runbooks | Roles, communications, decision order, and gaps in plans |
| Restore test | Restore backups into an isolated environment | Backups, keys, data, and restore procedures work |
| Component failover | Switch one database, broker, or service to standby | A single dependency can switch roles and recover |
| Site/zone failover drill | Simulate losing one zone/site in a controlled environment | Dependencies, routing, capacity, and RTO/RPO of a domain |
| Regional disaster exercise | Rehearse full region loss within approved scope | End-to-end recoverability and multi-team coordination |
| Game day/chaos experiment | Inject bounded faults and observe system response | Actual detection, containment, and resilience mechanisms |

Escalate levels only with defined scope, an owner, rollback/stop conditions, and a communication plan. Do not start by shutting down an entire production region without evidence from smaller drills and proper approvals.

## 18. Pass/fail criteria for recovery exercises

A drill needs measurable criteria defined before starting. For example:

- Failure domain is detected within target time.
- Responsible responders receive notifications and execute the right runbook.
- Primary site is fenced before the new site receives write authority.
- Artifacts/configs are fetched and verified from standby sources.
- Data loss falls within defined RPO and is reconciled.
- Service meets RTO under the business definition.
- Capacity at recovered site suffices for target load.
- DNS/routing/traffic switch completes with no unintended traffic hitting the failed site.
- Workers, schedulers, and message backlogs operate properly with no duplicate side effects.
- Security identities, certificates, and keys operate under least privilege.
- Metrics, logs, traces, alerts, and communication channels are available.
- Runbooks, contact lists, and evidence are updated after the drill.

Classify results as `pass`, `pass_with_deviation`, or `fail` per policy. A drill that exceeds RTO even if it eventually recovers should not be reported as a full pass. Document deviations, severity, and remediation owners.

## 19. Failback: returning to the original site

Failback is the process of moving workloads or serving authority back to the original site after the outage is resolved. It is a separate change and should not occur automatically the instant the old site reappears.

Before failback:

1. Confirm the old failure domain is fixed and shows no lingering instability.
2. Inspect security posture, credentials, and integrity if the incident involved security.
3. Synchronize data from the serving site back to the old site in the defined direction.
4. Reconcile replication, schemas, event backlogs, and business invariants.
5. Confirm application versions, configs, and protocols are compatible.
6. Check capacity, networking, certificates, and dependencies at the old site.
7. Choose a traffic cutover window, owner, and stop conditions.
8. Shift traffic/roles incrementally, monitoring and retaining the ability to fall back to the serving site.
9. Conclude failback only after business verification and data reconciliation pass.

Never allow the old site to automatically reclaim primary merely because it rebooted. If the recovering site holds stale data, an old writer, or untrusted credentials, it can trigger split-brain or overwrite fresh data.

## 20. Example: losing a region in an active-passive model

Suppose `orders-platform` primarily serves from region A with a warm standby in region B. The database replicates asynchronously; service targets are RTO 30 minutes and RPO 5 minutes. Region A suffers a widespread disconnect.

A recovery exercise can verify:

1. Synthetic checks and health signals confirm region A is unserviceable from multiple vantage points.
2. The incident commander declares a regional incident and freezes release changes.
3. The database team checks the last replication position at B and estimates actual RPO.
4. Fencing prevents A from continuing writes; if fencing cannot be verified, do not promote B yet.
5. Promote the database at B and confirm schema/migration version.
6. Scale applications/workers at B using the approved artifact digest.
7. Verify identity, KMS, brokers, caches, and object storage.
8. Shift traffic via global load balancer/DNS per runbook.
9. Run smoke tests, execute safe test transactions, and reconcile data.
10. Monitor latency, error rates, queue lag, and capacity until service meets recovery criteria.

Drill outputs must record actual step timestamps, missing/duplicate data if any, measured RTO/RPO, and deviations. If RTO exceeds 30 minutes or RPO exceeds 5 minutes, the plan fails targets even if site B eventually serves.

## 21. Example: network partition and split-brain risk

In an active-active system, two sites lose connectivity with each other while both still reach subsets of clients or local databases. If both keep accepting writes, the same order or account can be updated along two diverging histories.

The recovery plan must verify:

1. Quorum/leader mechanisms determine which site retains write authority.
2. Expired fencing tokens or leases are enforced by storage.
3. The site lacking quorum switches to read-only or rejects writes as designed.
4. Routing avoids sending write requests to the site that lost authority.
5. When networking recovers, divergent data is detected and reconciled per business rules.
6. Event replay is idempotent and creates no duplicate side effects.

If both sites accepted writes during the partition, do not pick one version as truth solely based on timestamp. Apply domain-based conflict resolution, auditing, and owner-led data remediation procedures. Some transactions may require compensation or manual review.

## 22. Common mistakes

- **Assuming multiple regions equals DR:** standby sites may lack data, capacity, or dependencies.
- **Measuring only Pod Ready time:** overlooks routing, business transactions, and actual RTO.
- **Assuming zero replication lag:** standby may miss transactions committed at primary.
- **Promoting standby before fencing primary:** creates split-brain and dual writers.
- **Not checking capacity:** standby site overloads immediately upon taking real traffic.
- **Forgetting identity/KMS/certificates:** workloads start yet cannot access secrets or dependencies.
- **Hosting runbooks and registries in the failed region:** cannot retrieve instructions or artifacts when needed.
- **Ignoring workers and schedulers:** APIs recover while duplicate jobs, queue backlogs, or stuck transactions occur.
- **Marking DR passing without data reconciliation:** missing or corrupted data goes undetected.
- **Failing back the moment the old site comes online:** site may still hold stale data or security risks.
- **Running drills without pass/fail criteria:** unable to tell whether the plan meets RTO/RPO.
- **Not updating runbooks after drills:** identical operational mistakes recur during real outages.

## 23. Recovery plan verification checklist

**Scope and objectives**

- [ ] Affected failure domains, services, tenants, and business flows are identified.
- [ ] RTO/RPO are defined by specific user outcomes and datasets.
- [ ] DR model matches service criticality and dependencies.
- [ ] Dependency map and owners exist for every essential component.

**Data and write authority**

- [ ] Replication lag, transactions/offsets, and recoverable data points are measured.
- [ ] Schemas, migrations, and compatibility windows match the standby site.
- [ ] Fencing/quorum/leases exist to prevent split-brain.
- [ ] Procedures exist to reconcile, replay, and compensate data/events.
- [ ] Backups, encryption keys, and restore procedures have been tested.

**Infrastructure and operations**

- [ ] Standby site has sufficient capacity and quotas for target load.
- [ ] Artifact digests, signatures, provenance, and config bundles are independently accessible.
- [ ] Identity, certificates, KMS, and secret managers work at the recovery site.
- [ ] DNS, routing, TLS, firewalls, and connection draining are verified.
- [ ] Workers, schedulers, queues, and background jobs have recovery procedures.
- [ ] Runbooks, contact lists, incident channels, and break-glass permissions are verified.

**Drills and evidence**

- [ ] Tabletop, restore test, and failover drill schedules match risk levels.
- [ ] Pass/fail criteria cover RTO, RPO, capacity, and business verification.
- [ ] Actual timelines, replication positions, and data reconciliation results are recorded.
- [ ] Failback is tested separately with fencing and data sync conditions.
- [ ] Every deviation has an owner, deadline, and remediation plan.
- [ ] Runbooks and recovery packages are updated, versioned, and integrity-checked.

## 24. Operational conclusion

Recoverability when a failure domain goes down must be proven with data and drills. Define the fault scope, RTO/RPO, dependencies, and DR model; verify replication, fencing, capacity, identity, artifacts, and routing; then measure recovery times and reconcile data in controlled drills. Failover is complete only when business flows operate properly, and failback must be managed as a separate change. Every deviation from drills must have an owner and be resolved before the recovery plan is considered trustworthy.
