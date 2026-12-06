# Verifying Time Synchronization for Logs, Authentication, and Scheduled Tasks

System clocks must be accurate and consistent enough for components recording events, authenticating identities, and executing time-based jobs to behave properly. When servers drift in time, logs across services sort out of order, valid tokens get rejected, TLS certificates appear not yet valid or expired, and scheduled tasks run early, late, or twice.

Time synchronization is an operational control directly impacting observability, security, and reliability. In Operational Readiness, teams must identify time sources, synchronization mechanisms per platform, acceptable skew limits, drift detection, and fallback handling if time sources become unreachable. Merely listing an NTP server in documentation is insufficient; evidence must prove nodes actually synchronize and applications handle time properly.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this topic helps teams verify incident traceability across logs and traces, stability of time-based authentication flows, and predictability of scheduled jobs. Scope spans system clocks, UTC and timezones, NTP/Chrony, containers and orchestrators, time-based authentication, scheduling, observability, and readiness testing.

## Why Accurate Time Matters

Machines in distributed systems maintain separate clocks. Even with matching timezone settings, clocks drift due to hardware differences, oscillators, load, sync configuration, or time sources. Different machines can stamp different times onto the same event chain.

Time skew commonly causes issues across these areas:

| Area | Consequences of clock skew |
|---|---|
| Logs and auditing | Events appear out of order; hard to tell where a request began, whether an error preceded or followed a change, or who acted first |
| Distributed tracing | Downstream spans show earlier timestamps than upstream spans; durations computed across two hosts become negative or nonsensical |
| Tokens and auth sessions | JWTs or tokens with `nbf`, `iat`, `exp` may be rejected prematurely, accepted past expiry, or fail timely refresh |
| TLS and certificates | `notBefore` and `notAfter` checks fail when client or server clocks are wrong |
| Kerberos and anti-replay protocols | Skew exceeding policy thresholds breaks auth or triggers replay-attack rejections |
| Scheduled tasks | Jobs run early, late, skip, or run twice when clocks jump, timezones change, or DST starts/ends |
| Replication and data | Timestamps used for ordering, freshness checks, or conflict resolution produce wrong results when relying on wall time |
| Locks and leases | Leases expire early or late from different nodes' perspectives; two processes may simultaneously claim ownership |
| SLOs and incident investigation | Measurement windows, incident start times, response durations, and correlation with releases skew |

Time synchronization does not give all machines an identical absolute instant. The practical goal is bounding skew within defined limits, knowing measurement uncertainty, and ensuring applications never infer global causal ordering solely from timestamps.

## Distinguishing Wall Clocks, Monotonic Clocks, and Timezones

### Wall Clock

A wall clock represents calendar time, typically provided by the OS system clock. It is used for logging timestamps, checking token lifetimes, comparing certificate expiry dates, and triggering schedules. Values may be adjusted by time sync services, administrators, or configuration changes.

Wall clocks can step forward or backward when systems correct skew. Therefore, never use wall clocks to measure execution durations inside a process. If the clock steps backward between two reads, subtracting timestamps yields a negative duration.

### Monotonic Clock

A monotonic clock measures elapsed intervals. Its value advances steadily throughout uptime without stepping backward due to wall-clock adjustments. APIs like `System.nanoTime()` in Java or `time.monotonic()` in Python suit measuring timeouts, latencies, relative deadlines, and retry durations.

Never share monotonic values across machines or store them as calendar timestamps. Monotonic epochs usually apply only within a single OS boot instance. When passing deadlines between services, use agreed wall-clock timestamps or pass remaining time budgets per contract.

### Timezones and UTC

UTC is the standard reference timescale for exchanging and storing timestamps. A timezone defines rules converting UTC instants to local time, including offsets and historical or legal rule changes. `Asia/Ho_Chi_Minh` is an IANA timezone name suitable for displaying Vietnam local time; never hard-code fixed hour offsets in code, as timezone rules can change.

Common practices:

- Synchronize system clocks against reliable time sources.
- Store event instants as UTC or epoch timestamps with defined precision.
- Convert to local timezones only at presentation layers or when business schedules explicitly require local time.
- Store IANA timezone names alongside local-time schedules to handle DST or regional rule changes.
- Distinguish event time, ingest time, and processing time as data flows across systems.

For example, an event occurring at `2026-12-01T03:15:00Z` displays in Vietnam time as `2026-12-01 10:15:00 +07:00`. The UTC value represents the exact same instant, while the offset formats presentation for one timezone.

## NTP and Time Synchronization Mechanisms

Network Time Protocol (NTP) lets clients estimate offset between local clocks and remote time sources, adjusting clocks to minimize drift. NTP typically uses UDP port 123. Time sources may come from internal time servers, network appliances, cloud time services, or organization-approved public sources.

### Key Concepts

- **Offset:** estimated difference between the local clock and a reference source. Signed offsets indicate fast or slow clocks per tool convention.
- **Delay / round-trip delay:** packet exchange duration, affecting precision of offset estimates.
- **Jitter:** variability of offset or delay measurements over time, depending on tool definitions.
- **Drift:** rate at which a hardware clock runs fast or slow relative to reference time.
- **Stratum:** logical distance from a reference clock. Lower stratum sits closer to the reference, though a low stratum number alone does not prove reliability or accuracy.
- **Leap second:** adjustment accounting for differences between UTC and Earth's rotation. Systems and providers handle them via insertion, repetition, or smearing per policy.
- **Holdover:** duration a device maintains acceptable time accuracy when temporarily losing reference sources, governed by internal clock stability.

NTP estimates offset from send and receive timestamps on both ends while assuming certain path properties. Asymmetric routes, high latency, packet loss, or faulty sources degrade accuracy. Even a node reporting "synchronized" requires monitoring for offset, stability, and selected source.

### Choosing Time Sources

Prefer sources managed by your organization or platform provider. In enterprise networks, deploy internal time servers syncing from approved upstreams, then sync nodes to those internal servers. Hierarchical topologies simplify firewall rules, trust management, and traffic control.

When selecting sources, review:

- Are sources organization-approved with clear operational owners?
- Are multiple independent sources configured to detect a faulty or unreachable source?
- Are sources reachable within every network segment, cloud region, and backup site?
- Is UDP 123 allowed in the proper direction and scope?
- Are source authentication or anti-spoofing controls applied appropriately?
- Are offset, reachability, stratum, selected source, and holdover status monitored?
- Does the provider publish leap-smear or leap-second policies?

Never point all nodes to a single time server if high availability is required. A single source creates both a single point of failure and a single vector for propagating wrong time. Use multiple sources per platform guidance and avoid mixing sources with incompatible leap-smear policies.

## Deploying Time Synchronization Across Hosts and Platforms

### Linux with Chrony

Chrony is a widely used NTP implementation on Linux suitable for both always-connected hosts and intermittent links. It typically includes `chronyd` and the `chronyc` inspection tool.

Abbreviated configuration example in `/etc/chrony/chrony.conf` or distro equivalent:

```conf
server ntp-a.internal.example iburst
server ntp-b.internal.example iburst
server ntp-c.internal.example iburst

makestep 1.0 3
rtcsync
```

This is illustrative. Hostnames, step/slew rules, access controls, and sources must match your environment. `iburst` speeds initial sync by sending a burst of probes. `makestep` allows stepping the clock during the first few updates if offset exceeds a threshold; evaluate carefully since time steps affect running apps. `rtcsync` syncs the hardware real-time clock (RTC) per OS behavior.

Common verification commands:

```bash
timedatectl status
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
```

`timedatectl status` displays system clock, timezone, and OS-managed sync status. `chronyc tracking` shows reference source, stratum, offset, and estimates. `chronyc sources -v` lists sources and selection states. Read flag meanings from the installed version's docs rather than relying solely on exit code 0.

Never run multiple independent NTP daemons modifying the system clock simultaneously on one host unless explicitly supported by the platform. Choose one OS- or golden-image-managed sync mechanism with a clear owner and update process.

### systemd-timesyncd and Other Time Services

Some Linux distributions use `systemd-timesyncd` or vendor-supplied time services. Where supported, `timedatectl timesync-status` displays sync status. Config paths and service names vary across distros. Before running commands, confirm which sync daemon is active to avoid running two conflicting daemons.

### Windows Time Service

In Windows domains, Windows Time Service (`W32Time`) normally syncs following domain hierarchy and Active Directory policies. Designated domain controllers sync from specified external sources while member machines sync up the domain hierarchy. Avoid pointing individual domain members to separate public sources if time is domain-managed.

Inspect status with administrative commands such as:

```powershell
w32tm /query /status
w32tm /query /source
w32tm /query /peers
```

Changes to `W32Time` must follow domain policies and administrative permissions. Afterward, verify active source, sync status, and measured offset on representative machines.

### Cloud and Virtual Machines

Cloud providers often expose local time endpoints optimized for their infrastructure, sometimes offering high precision or platform-integrated sync. Use published endpoints and configs matching your instance type, network, and region. Never assume one cloud's internal time endpoint is reachable from another cloud or on-premises networks.

Virtual machines can be affected by host clocks, hypervisors, suspend/resume, live migration, or snapshot restores. Guest OSes still need supported sync mechanisms. For time-sensitive workloads, verify offset after VM resume, migration, or snapshot restoration.

### Containers and Kubernetes

Containers normally share the host node's kernel and clock; they lack independent hardware clocks for running NTP themselves. Manage time sync at the host node or platform layer. Do not install NTP daemons inside application containers by default.

In Kubernetes, verify time across every node eligible to run workloads, including node pools, zones, and autoscaling groups. Pods reschedule onto other nodes during rollouts or failures, so checking one node is insufficient. For multi-cluster or multi-cloud workloads, sync within each infrastructure domain and verify cross-domain offsets.

Ensure containers include an appropriate timezone database if apps convert timestamps to local time. Still, keeping system clocks on UTC keeps logs consistent and avoids confusion. Minimal container images lacking `tzdata` can miscalculate or fail timezone conversions even when the host clock is accurate.

## Clock Drift and Correction Strategies

When drift is detected, determine magnitude, direction, duration, affected node count, and dependent services. Two correction methods are common:

- **Slew:** gradually speeds or slows clock rate to absorb offset. Avoids time jumps though convergence takes longer.
- **Step:** jumps the clock immediately to the new time. Fixes large offsets fast yet moves timestamps forward or backward, impacting timeouts, logs, schedules, and running apps.

Correction policies should distinguish startup from active serving hosts. Stepping at boot before accepting traffic is usually acceptable; stepping mid-production requires impact assessment and possibly draining or maintenance windows. Never run manual time-setting commands across many hosts without diagnosing root cause and re-sync plans.

Applications must never assume wall-clock timestamps increase strictly monotonically. Use monotonic clocks for timeouts and durations. For distributed events, rely on request IDs, trace IDs, sequence numbers, message offsets, or causal/version metadata for ordering; timestamps are supporting signals, not sole proof of causality.

### Leap Seconds and Leap Smearing

Leap seconds introduce special adjustments per time-source policy. Some providers smear the adjustment over a window instead of inserting or repeating a second instantaneously. If upstream and downstream sources use conflicting policies, clocks can diverge noticeably during a smear window.

Document the leap-handling policy of your time sources and choose compatible sources across a system. Applications should not assume every calendar day holds the exact same number of seconds. For financial or time-critical workflows, clarify time rules in data contracts and test boundary conditions.

## Time Synchronization for Logs and Incident Tracing

Logs need consistent timestamp formats and precision. Store event timestamps in UTC with offset or `Z`, using standards such as RFC 3339 / ISO 8601. Example:

```json
{
  "timestamp": "2026-12-01T03:15:00.123Z",
  "service": "orders-api",
  "instance": "orders-api-7d8c9",
  "trace_id": "example-trace-id",
  "event": "order_created"
}
```

In logging pipelines, distinguish:

- **Event time:** when the application believes the event happened.
- **Observed/ingest time:** when the collector or log system received the event.
- **Processing time:** when the pipeline processed or stored the event.

If event time drifts while ingest time looks normal, you can isolate the issue to the log producer. If both drift, inspect collectors and storage backends. Preserving both timestamps and timestamp sources aids troubleshooting, particularly when logs arrive late or buffer before transmission.

In distributed tracing, compute span durations inside the same process using monotonic clocks whenever possible. When rendering spans across hosts, tracing UIs may adjust for or flag clock skew; never assume negative processing durations solely from start/end timestamps across two machines. Trace IDs and parent/child relationships preserve flow structure even under minor skew.

ORR checks should verify:

- Logs from different nodes use UTC and uniform timestamp formatting.
- Entries carry instance, service, environment, release, and trace/request IDs.
- Collectors retain both event time and ingest time when late-log investigations matter.
- Dashboards can surface anomalous timestamps or delayed log arrivals.
- Incident response procedures record timelines under one shared convention.

## Time Synchronization for Authentication and Security

Many security controls use time to bound validity and block replay attacks. Clock skew causes confusing bugs where one component treats a token or certificate as valid while another rejects it as premature or expired.

### JWTs and Expiring Tokens

JWTs often carry time claims such as:

- `iat`: time the token was issued.
- `nbf`: time the token becomes valid.
- `exp`: time the token expires.

Resource servers compare these claims against local time. If a resource server's clock runs fast, tokens fail early. If slow, tokens stay valid past intended expiry. Libraries often support bounded clock-skew leeway to tolerate slight drift, though leeway must remain tight and consistent; excessive leeway widens token acceptance windows.

When investigating auth errors, check timestamps on the issuer, resource server, and token issuance time. Never log full tokens. Log only sanitized time claims, issuer, audience, error codes, and trace IDs per security policy.

### TLS and Digital Certificates

X.509 certificates define validity with `notBefore` and `notAfter`. A host with a wrong clock rejects valid certificates or accepts certificates outside intended periods. Time sync is necessary for TLS, though it does not replace verifying chains, hostnames, trust stores, or revocation status where applicable.

Monitor certificate expiry and sync clocks across clients, servers, proxies, ingresses, and workloads. When a certificate is newly issued, a lagging clock on one node can make `notBefore` appear in the future. Runbooks must distinguish clock faults from chain or hostname failures.

### Kerberos and Anti-Replay Controls

Kerberos uses timestamps and clock-skew limits to prevent replay attacks. If client and KDC drift past policy bounds, authentication fails even with valid passwords or keys. Other protocols relying on timestamps, nonces, or short lifetimes face similar effects.

Never widen clock-skew tolerances to mask chronic drift. Fix the time source and verify all hosts participating in authentication. In domain environments, follow domain time hierarchies and domain controller policies.

## Time Synchronization for Scheduled Tasks

Scheduled tasks are typically defined in UTC or local time. Choose representation based on business semantics:

- Use UTC for jobs tied to an absolute instant, such as daily batch runs at `03:00Z`.
- Use IANA timezones for jobs tied to local wall time, such as sending reports at 08:00 Vietnam time.
- Store timezone and rule versions with schedules if historical replay or timezone-law changes matter.
- Define behavior if schedulers or workers are down at the scheduled execution instant.

### DST and Nonexistent or Repeated Local Times

In regions observing Daylight Saving Time (DST), springing forward skips a local hour, whereas falling back repeats an hour. For example, a daily "02:30" schedule may have no valid instant on spring-forward day and two matching instants on fall-back day.

Scheduler policies must explicitly define:

- When the specified time does not exist: skip the run, run right after the gap, or shift to the next valid time?
- When the specified time occurs twice: run once or twice, and which offset applies?
- When timezones or laws change: how are timezone databases updated and approved?
- When jobs are missed due to downtime: catch up, skip, or require manual approval?

Never assume every scheduler library handles DST identically. Check documentation and test against the exact business timezone. Vietnam does not currently observe DST on its civil calendar, yet multi-region systems or international data schedules may still encounter DST in other jurisdictions.

### Duplicate Runs, Catch-Ups, and Idempotency

Schedulers can trigger duplicate runs during leader failovers, worker restarts, retries, or jobs overrunning into the next window. A "daily at 01:00" schedule does not automatically guarantee exactly-once execution system-wide.

Design jobs with:

- **Idempotency:** re-running the same period produces no duplicate side effects.
- **Execution keys:** unique run keys per job and schedule period, such as `daily-report:2026-12-01`.
- **Concurrency policies:** specify allow concurrent, skip new, queue, or replace old.
- **Misfire policies:** specify behavior when a scheduled window is missed.
- **Timeouts and retries:** bound runtime, backoff, and attempt limits.
- **Checkpoints:** persist progress for long jobs so restarts resume cleanly.
- **Auditing:** log scheduled time, actual start, finish, result, and retry count.

Use timestamps to identify the business period while enforcing idempotency keys or durable state to block duplicate execution. Never key idempotency solely on `now()` if retries generate fresh keys for the same period.

### Distributed Schedulers and Leader Election

In multi-replica clusters, if every replica registers the same cron job, duplicate runs occur. Use centralized schedulers, leader election, distributed locks, or atomic job-claiming mechanisms. However, time-based distributed locks require care: clock skew, long GC pauses, or network partitions can let one process believe its lease remains valid after another takes over.

With leases, use fencing tokens or monotonically increasing epochs so target resources reject stale holders. Never rely purely on two hosts' wall clocks to arbitrate sole ownership. Lease durations must factor in clock skew, network latency, pause times, and renewal mechanics.

## Drift Monitoring and Alerting

Time synchronization must be monitored continuously. Checking once during provisioning fails to catch lost upstreams, stopped daemons, or hardware clock drift later.

Signals to track include:

| Signal | Operational meaning |
|---|---|
| Clock offset | Estimated skew from reference source, used to judge threshold compliance |
| Root dispersion / uncertainty | Accumulated uncertainty of estimated time, depending on protocol and tool |
| Source reachability | Whether the node can reach configured time sources |
| Selected source / stratum | Which source is active and logical distance from reference |
| Synchronization state | Whether the clock is synced, in holdover, or missing sources |
| Frequency / drift estimate | Rate at which the local hardware clock runs fast or slow |
| Cross-node offset | Skew across nodes in the same cluster, region, or auth domain |
| Time jump events | Large manual/automatic clock steps or abnormal jumps |
| Job lateness | How late scheduled tasks start relative to scheduled time |

Base alert thresholds on application sensitivity and measurement error. Systems with short-lived tokens, Kerberos, or strict audit timestamps need tighter thresholds than nightly batch jobs. Alert before applications breach tolerable limits while avoiding noise on negligible skew.

Define response severities:

- **Info:** offset rises above baseline yet stays within bounds; watch trends and upstreams.
- **Warning:** offset, dispersion, or holdover approaches limits; inspect sources, network, and daemons.
- **Critical:** prolonged loss of sync, offset exceeding security/app limits, or abnormal time steps; assess impact, pause rollouts, or cordon/drain workloads per runbook.

Dashboards should show per-node and node-group views, not just a cluster average. One badly drifted node causes sporadic failures whenever load balancers route requests there. In Kubernetes, correlate offset with node name, zone, node pool, and hosted Pods to isolate blast radius.

## Runbook for Loss of Time Synchronization

When alerts fire, on-call engineers must scope the problem before adjusting clocks. Reference procedure:

1. **Identify symptoms:** misordered logs, rejected tokens, TLS errors, mis-timed jobs, or offset alerts.
2. **Scope impact:** which nodes, clusters, zones, domains, or services are affected; check multiple hosts independently.
3. **Inspect sources and state:** is the daemon running, which source is active, are peers reachable, and what are offset and dispersion?
4. **Check network paths:** DNS, routes, firewalls, UDP 123, packet loss, latency, and recent network changes.
5. **Check host and platform:** did a VM just resume/migrate, did a node restore a snapshot, or are two sync daemons running?
6. **Assess application impact:** are auth, certificates, logs, schedulers, leases, replication, or SLOs impacted?
7. **Restore trusted sources:** fix upstream config or network, restart the proper sync service per procedure, and verify sync state and offset.
8. **Handle large offsets:** decide between slew and step, and whether draining workloads or maintenance is needed; avoid manual adjustments before finding root cause.
9. **Verify post-recovery:** inspect multiple nodes, tokens/TLS, log ordering, job schedules, and alerts.
10. **Document and prevent:** record timeline, affected nodes, peak offset, sync-loss duration, root cause, and remediation items.

Never disable token lifetime checks or certificate validation to work around bad clocks. Doing so weakens security controls and hides root causes. If service continuity requires temporary mitigations, an authorized owner must approve bounded scope and expiration.

## Pre-Release Time Synchronization Testing

Testing should verify both infrastructure and application behavior. Execute scenarios in test environments or under approved plans:

| Scenario | Test method | Expected result |
|---|---|---|
| Fresh node boot | Check sync before admitting critical workloads | Node meets offset threshold and locks valid reference before taking traffic |
| Lost NTP upstream | Block access to one source in test env | Node enters holdover or switches to backup source; state is monitored and alerted |
| Faulty time source | Use isolated mock source | Source selection detects disagreement and refuses blindly trusting one peer |
| Gradual drift | Simulate drift or use controlled test tooling | Alert fires before applications breach tolerable limits |
| Time step | Execute in isolated test VM without critical workloads | App avoids data corruption; logs and schedulers follow defined behavior |
| Near-expiry JWT | Test issuer and resource server with simulated offset | Tokens accepted/rejected accurately per configured skew leeway |
| Certificate validity boundaries | Test `notBefore` and `notAfter` under controlled clocks | Validation behaves consistently with clear diagnostic logs |
| Job across DST transition | Test with DST timezone and schedules on skipped/repeated hours | Misfire/duplicate policies match contract |
| Duplicate job triggers | Restart scheduler or swap leader mid-job | Idempotency and concurrency policies block duplicate side effects |
| Skewed node in cluster | Simulate offset on one test node | Dashboard identifies the exact node; alerts and isolation workflows trigger |

Clock-manipulation tests can disrupt TLS, tokens, databases, and other processes. Run them only in isolated environments, via application-level time mocking where appropriate, or under change plans with abort triggers. Never alter production node clocks casually to test.

## Example: Time Verification in a Kubernetes Cluster

An API service runs across multiple nodes in two regions. Short-lived JWTs are issued by an identity service, logs ship to centralized analytics, and a CronJob runs daily aggregation at 02:00 business time.

The readiness team executes these steps:

1. Lists node pools, zones, and OS images; verifies every node enforces the same platform-managed time sync policy.
2. Collects offset, active source, and sync state from each node. Sets alert thresholds from token bounds, audit rules, and scheduler precision.
3. Confirms Pods inherit node clocks, container images ship required `tzdata`, and apps log event timestamps in UTC.
4. Tests JWTs at issuer and API near issuance, `nbf`, and `exp`; confirms bounded library clock-skew leeway.
5. Inspects TLS certificates at ingress, service mesh, and API; verifies expiry alerts.
6. Verifies the CronJob declares its timezone explicitly per the running Kubernetes version. If tied to local time, documents DST behavior in relevant regions.
7. Restarts a scheduler/worker in test env to confirm jobs enforce execution keys, idempotency, and concurrency policies.
8. Submits results, limits, and owners to ORR; approves readiness only once every in-scope node proves sync and key app flows pass.

If one unsynchronized node keeps accepting Pods, errors appear randomly per node. The team must define how to stop out-of-sync nodes from taking critical workloads—such as node health checks, automation, or controlled cordon/drain workflows. Exact implementation depends on the platform; having clear owners and automated or runbook actions is essential.

## Time Synchronization Policy Template

The YAML below illustrates fields for operational documentation. This is not a mandatory standard schema.

```yaml
service: example-api
time_policy:
  system_timezone: UTC
  storage_format: RFC3339_UTC
  sync_mechanism: chrony
  approved_sources:
    - ntp-a.internal.example
    - ntp-b.internal.example
  max_offset_ms: 100
  max_holdover_minutes: 30
  leap_policy: "provider-documented-policy"
  owner: "platform-operations"
application_requirements:
  token_clock_skew_seconds: 30
  scheduled_jobs:
    - name: daily-report
      timezone: Asia/Ho_Chi_Minh
      schedule: "08:00 daily"
      misfire_policy: catch_up_once
      concurrency_policy: forbid
      idempotency_key: "job-name:business-date"
monitoring:
  offset_warning_ms: 50
  offset_critical_ms: 100
  alert_owner: "on-call-platform"
```

Sample thresholds are illustrative only and not universal recommendations. Teams must size limits from application requirements, protocols, time sources, measurement uncertainty, and organizational policy. In particular, base `max_holdover_minutes` on hardware clock stability and upstream outage risk rather than picking arbitrarily.

## Checklist for Operational Readiness Review

- [ ] Time sources are organization-approved, owned, and properly redundant.
- [ ] All in-scope hosts/nodes synchronize via a managed mechanism with no conflicting daemons.
- [ ] Offset, dispersion/uncertainty, reachability, and source state are monitored.
- [ ] Alert thresholds reflect auth, audit, scheduler, and application precision needs.
- [ ] Timezone policy is clear; stored and exchanged timestamps use UTC or offset-qualified formats.
- [ ] Applications use monotonic clocks for durations, timeouts, and latencies.
- [ ] Logs include event time, ingest time where needed, trace/request IDs, and instance identifiers.
- [ ] JWTs, TLS certificates, and time-based auth are tested against realistic clock skew.
- [ ] Scheduled jobs explicitly declare UTC or IANA timezones with DST and misfire policies.
- [ ] Jobs enforce idempotency, execution keys, and concurrency policies for retries or duplicates.
- [ ] Distributed locks/leases protect against stale holders, such as with fencing tokens where needed.
- [ ] Runbooks exist for lost upstreams, threshold breaches, or abnormal time steps.
- [ ] Test evidence spans representative nodes, regions, and workload types.
- [ ] Open discrepancies and exceptions have owners, deadlines, mitigations, and re-evaluation criteria.

Mark non-applicable items with justification; back passed items with measurements or test outputs. Never declare time sync ready simply because an NTP daemon is running or a single node reports synchronized.

## Common Pitfalls

- **Configuring NTP without monitoring offset:** daemons may run yet fail to reach sources or pick bad ones. Monitor live status and actual offset.
- **Using a single time source:** source failure or faulty time affects the whole fleet. Deploy multiple independent sources and monitor selection.
- **Syncing only a subset of nodes:** Pods can schedule onto unsynced nodes. Verify every node pool and zone in scope.
- **Running NTP daemons inside every container:** containers typically share host clocks, causing conflicts or needless complexity. Manage time at the node layer per platform standards.
- **Using wall clocks for timeouts:** time steps yield negative or wildly skewed durations. Use monotonic clocks for elapsed intervals.
- **Storing local times without timezones:** when timezone rules change, historical timestamps become ambiguous. Store UTC or offset-qualified timestamps with timezone names where needed.
- **Widening clock-skew allowances to mask drift:** tokens or protocols remain valid outside intended windows. Fix synchronization and keep leeway tightly justified.
- **Treating timestamps as absolute causal order:** distributed clocks always carry uncertainty. Pair timestamps with traces, sequences, offsets, or causal metadata.
- **Ignoring DST and misfires:** jobs skip or double-execute. Define timezones and repeated/skipped hour policies explicitly.
- **Assuming cron guarantees exactly-once execution:** scheduler restarts or leader swaps trigger duplicates. Enforce idempotency and concurrency controls.
- **Manually setting clocks in production:** stepping clocks disrupts tokens, TLS, logs, leases, and schedulers. Diagnose root cause, assess impact, and follow change control.
- **Never testing after time-source loss:** systems work normally yet fail during extended holdover. Rehearse upstream loss and verify alerts and application behavior.

Reliable time synchronization depends on managed sources, measured drift, consistent UTC/timezone policies, and applications using the right clock type for each purpose. When verified across all nodes and tied to logs, authentication, schedules, and runbooks, teams can trust ORR evidence and post-handoff incident investigations.
