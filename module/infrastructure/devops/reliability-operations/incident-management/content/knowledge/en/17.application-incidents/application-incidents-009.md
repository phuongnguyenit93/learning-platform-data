# Evaluating Restarts as a Temporary Mitigation and Limiting Evidence Loss

When a service becomes slow, hangs, spikes errors, or stops responding, the common reflex is to restart it. A restart can free leaked memory, clear a deadlocked process, reload configuration, or open fresh connections. It can also wipe in-memory state, destroy thread/heap/process evidence, interrupt in-flight transactions, trigger retry floods, unleash a connection storm, or erase the only node still holding critical forensic clues.

**A restart is an impactful state change, not a harmless diagnostic step.** One restart may restore service quickly, or it may obscure the root cause and widen the blast radius. The right decision balances user impact, data risk, evidence capture, dependency health, remaining serving capacity, and approval authority.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building service incident management skills from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **evaluating restarts as a temporary mitigation and limiting evidence loss** across Kubernetes, Linux/systemd, VMs, stateful apps, databases, queue consumers, and distributed services. Timelines, service names, and thresholds in examples are hypothetical; production actions must follow organizational policies, access controls, and change procedures.

> **Investigation Principle:** Before restarting, answer three questions: **what are we trying to restore, what state or evidence will be lost, and what condition makes us stop or refrain from restarting?** Whenever data loss, data exposure, compromise, or wide impact is possible, engage the proper owner and Incident Commander immediately.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish restarts across processes, containers, Pods, Deployment rollouts, VMs, nodes, databases, workers, and dependencies.
2. Evaluate when a restart reduces impact versus when it merely masks symptoms or amplifies an incident.
3. Identify volatile vs. durable evidence: logs, events, metrics, traces, thread/process state, heap/core dumps, transaction/queue states, and audits.
4. Execute pre-restart evidence capture bounded by time, permissions, and data-protection rules.
5. Assess blast radius, capacity, in-flight work, state consistency, retries, and dependency load before restarting.
6. Choose between single-instance restart, canary, rolling restart, failover, reload, rollback, or holding state as appropriate.
7. Coordinate Incident Command, approvals, Operator readback, stop conditions, and communications.
8. Verify recovery across SLOs, business outcomes, data integrity, and post-restart stability.
9. Write blameless postmortems and refine runbooks so future responses both recover fast and preserve critical evidence.

## 1. What Does a Restart Actually Do?

A restart terminates a process or instance and starts a replacement. Depending on the platform, it alters multiple state layers:

| Target | What Does Restart Do? | State That May Be Lost or Affected |
| --- | --- | --- |
| **Application process** | Terminates process and spawns a new one. | Heap, thread stacks, in-memory queues, local caches, open sockets. |
| **Container** | Runtime stops and recreates container per policy. | Container writable layer, process state, local temp files; volumes may persist. |
| **Pod** | Deletes Pod so controller recreates it, or replaces container depending on action. | Pod UID/IP, ephemeral storage, process state, local caches, in-flight requests. |
| **Deployment rollout** | Creates new ReplicaSet/revision and cycles replicas per strategy. | Multiple processes cycle; capacity and traffic rebalance. |
| **StatefulSet member** | Restarts/recreates a replica with stable identity/volume. | Leader/follower roles, volume detach/attach, recovery duration. |
| **VM / host** | Reboots OS and services. | Processes, memory, kernel state, network sessions, local buffers. |
| **Database instance** | Restarts DB engine or fails over. | Connections, uncommitted transactions, WAL recovery/replay, leader role. |
| **Queue worker** | Stops consumer and starts a new one. | In-flight messages, lease/visibility timeouts, ack state, retries. |
| **Cache node** | Restarts node/service. | Unpersisted entries, topology, replica promotions, cold cache. |
| **Gateway / proxy / sidecar** | Restarts proxy or reloads config. | Active connections, TLS sessions, routing state, buffers. |

### Restart, Reload, Recycle, and Failover Differ

- **Restart:** terminates and recreates the process/instance.
- **Reload:** reloads configuration or resources inside the running process if supported, often without replacing the process.
- **Recycle connection pool:** closes and reopens connections, usually without restarting the whole app.
- **Rollout:** updates versions or templates across replicas per deployment strategy.
- **Failover:** shifts serving role to another instance without necessarily restarting the old one.
- **Scale:** alters replica/instance counts; scaling up is not restarting.
- **Rollback:** reverts to an earlier revision/config; restarting alone is not a rollback.

Choose the smallest operation that solves the designed failure. If only a TLS context or connection pool failed to refresh, restarting the whole fleet causes unnecessary disruption. If the process is deadlocked, reloading config will not clear it.

## 2. Why Restarts Can Help—and Why They Can Harm

### When a Restart Can Be Useful

- A process is deadlocked or stuck in an unrecoverable internal state.
- A memory or resource leak pushed an instance to its limit.
- A thread pool or connection pool is stuck in an unrecoverable state.
- New credentials/config are read only at startup and reload is unsupported.
- One instance holds corrupted local state while peers stay healthy with enough capacity.
- The runtime requires recovery from an identified internal fault covered by a tested runbook.

### When a Restart Masks Symptoms or Amplifies Incidents

- Dependencies such as DB, identity provider, DNS, or external APIs are still down.
- The fault lies in newly deployed code/config, so the new process crashes identically.
- Many replicas restart simultaneously, triggering cold-start or connection storms.
- Caches go cold, dumping full read traffic onto the database.
- In-flight transactions/messages abort mid-way and retries cause duplicate side effects.
- That process holds the sole thread dump, heap/core dump, or socket evidence.
- Restarting wipes forensic evidence during a suspected security compromise.
- The underlying node has storage/network faults; pod restarts do not heal bad infrastructure.

**A clean restart proves only that the new process started.** It does not prove root cause is fixed, data is intact, or the incident will stay away.

## 3. Restart Decisions: Recovery, Evidence, and Safety

Before acting, the IC/TL must clarify:

1. **Current impact:** hard outage, slowness, corrupted data, or single-instance fault?
2. **Objective:** bring one replica back, free resources, load credentials, or contain harm?
3. **Evidence lost:** process memory, active sockets, local queues, ephemeral files, kernel state, recent logs?
4. **Alternative sources:** have logs/metrics/traces/audits already shipped externally? Does another replica match?
5. **In-flight data:** requests, transactions, messages, uploads, batch jobs, or stream offsets mid-flight?
6. **Dependencies:** will restarting spike load on DB, cache, providers, identity, or downstreams?
7. **Capacity:** after draining this instance, do spare capacity and failure-domain redundancy remain?
8. **Scope:** one process, one Pod, one node, one region, or the entire fleet?
9. **Authority:** who proposes, who reviews technically, who approves, and who executes?
10. **Stop conditions:** which metric, error, data anomaly, or capacity threshold halts rollout/restart?

### Decision Matrix

| Situation | Priority Direction | When Restart Is Considered |
| --- | --- | --- |
| One replica broken; peers healthy with headroom | Drain/remove from traffic, capture evidence, check health. | After capturing evidence and confirming in-flight safety. |
| Deadlocked process, unserving, cannot capture dump quickly | Preserve logs/traces/audits and confirm impact. | Controlled restart if leaving it up causes worse harm. |
| Memory leak exhausting node | Collect memory/process metrics and safe heap evidence. | When capacity nears exhaustion and peers exist; canary one instance. |
| Fleet-wide dependency down | Throttle retries/concurrency; keep processes steady. | Only if restart is genuinely required after dependency recovers. |
| Crash loop post-deploy | Pause rollout, diff revisions/configs, keep last known-good. | Restarting broken code/config repeats the loop; evaluate rollback/forward fix. |
| DB/queue state unclear | Halt side-effecting actions; engage Data/DB Owner. | Only after confirming transaction/offset/replication semantics. |
| Suspected compromise or credential misuse | Security containment and preserve audits/evidence. | Under Security direction; restart never substitutes for forensics. |
| Only need to reload reloadable config/cert | Try reload/canary per runbook. | When reload is unsupported or fails. |

### When Not to Wait for Complete Evidence

If a process is actively corrupting data, writing bad records, exhausting an entire node, or widening a security exposure, **containment/restoration outweighs keeping the process alive**. IC coordinates SMEs/Security/Data Owners to grab feasible evidence within a safe time budget and then acts per policy. Never delay critical containment just to obtain a perfect dump.

## 4. Which Evidence Can Be Lost on Restart?

Evidence varies in volatility. Know what persists externally, what lives only inside the process/node, and what ages out via rotation/retention.

| Evidence | Can Restart Lose It? | Suitable Preservation |
| --- | --- | --- |
| Shipped application logs | Usually kept at backend, though unshipped buffers can drop. | Verify collector/shipper lag and flush status if possible. |
| Container stdout/stderr | Lost when container/pod is garbage-collected or logs rotate. | Save current and previous logs within permissions. |
| Kubernetes Events | Short TTL/retention; not a long-term audit log. | Record relevant events and timestamps. |
| Metrics / time series | Stored externally, though scrape gaps happen. | Snapshot timeframe and dashboard queries used. |
| Distributed traces | Subject to sampling or export delay. | Save trace IDs, spans, and collector health. |
| Thread stacks | Lost when process exits. | Take thread dump pre-restart if runtime supports and cost fits. |
| Heap / process memory | Lost when process exits. | Take heap/core dump only if needed, authorized, disk-safe, and secured. |
| Open sockets / connections | Lost when process/host stops. | Record connection counts, states, peers, errors without payloads. |
| In-memory queues / caches | Lost unless persisted/replicated. | Check durability, drain, or snapshot per design. |
| Temp files / ephemeral volumes | Lost when Pod/container is deleted. | Check mount/volume lifecycle; copy needed files under permissions. |
| Kernel / host state | Lost on host reboot. | Capture journal, kernel logs, resource/network metadata pre-reboot. |
| Audit / change history | Usually external. | Record event IDs and authorized links. |
| Database WAL / transactions | Engine recovers, yet restarts impact transactions/availability. | DBA assesses checkpoints, replication, and in-flight transactions. |
| Queue offsets / leases | Can time out/rebalance when consumers stop. | Record partition/offset/ack state via authorized tools. |
| Security volatile evidence | Depending on incident, may require snapshots, disk images, memory captures, or chain of custody per playbook. | Escalate to Security; preserve audit/host evidence per playbook. |

### Evidence Hierarchy

1. **Durable evidence:** deployment history, audit logs, external logs, metrics, traces, DB audits, change tickets.
2. **Short-retention evidence:** container logs, Kubernetes events, local journal buffers, agent buffers.
3. **Process-volatile evidence:** thread states, heaps, in-memory queues, connection pools, runtime diagnostics.
4. **Host-volatile evidence:** kernel state, socket tables, process mappings, ephemeral storage.
5. **Security/forensic evidence:** snapshots, disk images, memory captures, and chain of custody per dedicated playbook.

Not every incident needs a heap/core dump or forensic image. Capture only for a concrete question with authorization, storage headroom, and PII/secret protection. Dumps can hold passwords, tokens, session cookies, customer data, and private keys.

## 5. Pre-Restart Evidence Capture: Minimum Kit

A compact capture usually suffices to justify the restart and inform the postmortem without adding undue risk.

### Context Information

- Incident ID, service, environment, region/zone, namespace/host.
- Workload name, Pod/container/process, version/revision/image digest.
- UTC time and timezone, plus symptom onset timestamp.
- Coordinator, Operator, owners, and approval/change ID.
- Impact: error rate, latency, traffic, Ready/desired capacity, queue lag.
- Recent actions: deploys, configs, secrets, scaling, failovers, dependency changes.

### Technical State

- Process/container state, restart count, exit code/reason.
- Pod conditions, node conditions, events, scheduling, resource pressure.
- Current logs and previous-run logs if available.
- Metric/trace IDs and relevant time windows.
- CPU, memory, file descriptors, thread counts, connection pools, disk/network.
- Dependency health, auth/TLS outcomes, DB/queue connectivity.
- In-flight requests, transactions, messages, jobs, or uploads.
- Whether peer replicas share the same symptoms.

### Pre-Action Evidence Hygiene

- Save queries/dashboards/time ranges or restricted links.
- Record evidence timestamps, sources, and owners.
- Document which evidence could *not* be captured and why.
- For thread/heap/core dumps, verify timing, disk, privacy, approval, and secure storage.
- Verify logs/metrics shipped externally rather than assuming stdout persists.
- Capture pre-change baselines to compare post-restart.

## 6. Kubernetes: Distinguishing Container Restart, Pod Replacement, and Rollout

In Kubernetes, "restart a pod" is often used loosely. Clarify whether the action touches a container, a Pod, or an entire Deployment.

| Action | Impact | Notes |
| --- | --- | --- |
| Kubelet container restart | Restarts container per `restartPolicy`/probe/runtime failure. | Pod UID stays same; container ID changes. |
| Delete controller-managed Pod | Controller typically creates a new Pod. | Pod UID/IP/ephemeral state change; volumes remount depending on type. |
| Deployment `rollout restart` | Updates Pod template annotation to trigger rolling update. | Cycles multiple replicas per rollout strategy. |
| Scale Deployment to 0 and back | Stops all replicas then recreates them. | Causes downtime/capacity loss and risks cold-start storms. |
| Drain node | Evicts eligible workloads for node maintenance. | Must respect PDBs, topology, storage, and capacity. |
| Restart kubelet / container runtime | Broad impact across all workloads on the node. | Platform/Cluster Owner only per runbook. |

### Read-Only Pre-Restart Evidence

~~~bash
# Verify context and target before making any change.
kubectl config current-context
kubectl get pod -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
kubectl logs <pod-name> -n <namespace> -c <container-name> --since=30m
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
kubectl get deployment <deployment-name> -n <namespace> -o yaml
kubectl get endpointslices -n <namespace>
~~~

These are state-reading examples; YAML/logs may expose env vars, annotations, internal addresses, or sensitive data. Sanitize before sharing. Do not pull full manifests if you only need revision, image, and probe metadata.

### State-Mutating Operations — Examples Only, Do Not Run Blindly

~~~bash
# The commands below are MUTATING. Run only under valid change/approval.
kubectl delete pod <pod-name> -n <namespace>
kubectl rollout restart deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>
~~~

- Deleting a Pod does not behave identically across every workload type; controllers create fresh Pods.
- `rollout restart` mutates the template and cycles replicas per strategy.
- `rollout status` watches the rollout only; it does not verify business recovery.
- Before acting, verify context, namespace, workload, replicas, PDBs, `maxUnavailable`, `maxSurge`, readiness, and available capacity.
- For StatefulSets, inspect ordinals, volumes, leader/replica roles, and disruption policies.

## 7. Kubernetes: Capturing Evidence from Containers and Pods

### Distinguishing States

- `Running` does not mean the process serves properly.
- `Ready=False` pulls the Pod out of traffic even while containers run.
- `CrashLoopBackOff` is backoff after repeated exits; check exit reasons and previous logs.
- `OOMKilled` indicates memory-limit termination without proving leak vs. spike.
- `Evicted` reflects node pressure; restarting on another node may mask symptoms without fixing node pressure.
- `ImagePullBackOff`/`ErrImagePull` are image-fetch errors; restarts will not fix registries or permissions.
- `CreateContainerConfigError` reflects config/secret reference errors; repeated restarts will not fix the source.

### Evidence by Layer

| Layer | Evidence to Save |
| --- | --- |
| Pod | UID, node, phase, conditions, start time, labels/owner refs. |
| Container | ID, image digest, state, `lastState`, exit code, restart count. |
| Probes | Events, probe type, path/port, timeout, threshold, last transition. |
| Init containers | Status, exit reason, logs, dependency/migration waits. |
| Resources | Requests/limits, throttling, OOMs, node pressure, ephemeral storage. |
| Network | DNS, policies, endpoints, sidecars/proxies, connection errors. |
| Controller | Deployment revision, ReplicaSet, rollout history, PDBs. |
| Service routing | Selectors, EndpointSlices, ingress/mesh health. |

### Keeping a Pod Alive for Investigation

If a Pod holds unique evidence, you may isolate/drain it from traffic per runbook while preserving its process for capture. However, leaving a broken Pod running long can continue corrupting data or holding resources. IC/TL must balance trade-offs with clear checkpoints. Never keep a security-compromised workload running solely to collect extra logs.

## 8. Linux/systemd and VMs: Restart Service or Reboot Host?

On VMs, restarting a single service vs. rebooting the host carry vastly different blast radii. Process supervisors auto-restart services; rebooting the host disrupts co-located services, kernels, storage, and networking.

### Read-Only Evidence

~~~bash
# Linux/systemd examples for authorized read-only diagnosis.
systemctl status <service-name> --no-pager
systemctl show <service-name> -p ActiveState -p SubState -p ExecMainStatus -p NRestarts
journalctl -u <service-name> --since "30 minutes ago" --no-pager
journalctl -k --since "30 minutes ago" --no-pager
ps -eo pid,ppid,stat,%cpu,%mem,etime,cmd
ss -s
df -h
free -m
~~~

Outputs can reveal CLI args, usernames, hostnames, or sensitive paths. Filter to relevant processes/services and sanitize before sharing.

### Service Restart vs. Host Reboot

- Restarting a service touches only that unit and its systemd dependencies.
- Reloading applies config without restarting if supported by the service.
- Rebooting the host disrupts every process, mount, agent, network session, and co-located workload.
- If a service is cluster-orchestrated, manual host restarts can conflict with the controller.
- For clustered VMs, check placement, quorum, anti-affinity, and regional capacity.

### Mutating Command Examples — Do Not Run Blindly

~~~bash
# Mutating actions; require approved change and confirmed target.
systemctl reload <service-name>
systemctl restart <service-name>
sudo reboot
~~~

Never reach for `reboot` first when only one service fails. Check service dependencies, shutdown timeouts, restart policies, and owners first.

## 9. Restart Loops, Crash Loops, and Restart Storms

### Restart Loop

A process repeatedly starts and exits. Restarts may be driven by the supervisor/orchestrator rather than human operators.

Inspect:
- exit codes/signals/reasons;
- startup logs and previous logs;
- config/secrets/permissions;
- dependency readiness;
- resource limits and OOMs;
- startup/liveness probes;
- image/build changes;
- backoff and retry schedules.

### Restart Storm

Many replicas or services restart simultaneously, commonly caused by:
- liveness probes coupled to external DB/APIs;
- node/cluster events evicting many Pods;
- secret/cert updates triggering fleet-wide rollouts;
- crash loops after a bad config deploy;
- autoscalers fighting restart controllers;
- synchronized retries/health checks hammering dependencies.

### Reducing Storm Risk

- Use startup/readiness/liveness probes with accurate semantics.
- Cap concurrency and rollout surge.
- Enforce jitter/backoff and bounded retries.
- Preserve healthy capacity and failure-domain diversity.
- Never restart the entire fleet to fix one replica.
- Monitor dependency load before and after restarts.
- Halt rollouts if SLOs, capacity, or downstreams breach guardrails.

### Liveness vs. Readiness

Readiness governs traffic routing; liveness governs process restarts. When liveness queries a database, a DB outage restarts every Pod. Readiness can safely go false while processes stay healthy—restarts will not fix the DB.

## 10. Stateful Workloads: Databases, Queues, Streams, and File Processing

Restarting stateful components requires understanding transaction and persistence semantics.

| Workload | State Affected | Owner to Engage |
| --- | --- | --- |
| **Database** | In-flight transactions, WAL/recovery, replication, leader election, pools. | DBA / Data Owner. |
| **Message broker** | Partition leadership, consumer groups, unacked messages, redelivery. | Messaging Owner. |
| **Queue worker** | Visibility timeouts, leases, ack/nack, idempotency, retry counts. | Application / Business Owner. |
| **Stream processor** | Checkpoints, offsets, watermarks, state stores. | Data Platform Owner. |
| **File/batch worker** | Partial files, temp outputs, checkpoints, duplicate processing. | Batch / Data Owner. |
| **Cache** | Volatile entries, replication, cold start, stampedes. | Cache Owner. |
| **Search/indexer** | Projection lag, consumer failures, backfills. | Search / Data Owner. |
| **Scheduler** | Lease/leader state, duplicate scheduled jobs. | Platform / Application Owner. |

### Database Restarts

Before restarting or failing over, the DBA assesses:
- active transactions and commit states;
- replication lag, quorum, and leader roles;
- WAL/redo/undo recovery times;
- connection counts, pool saturation, and retry behavior;
- storage/disk pressure;
- backup/recovery readiness and failover targets;
- app behavior when connections drop.

Never kill database processes or promote replicas reflexively. Restarts may be needed, yet the DBA / DB Incident Commander must lead per runbook.

### Queue Consumer Restarts

Before restarting:
- identify exact partitions/queues and consumer groups;
- record offset/ack/lease state with authorized tools;
- check in-flight messages and visibility timeouts;
- verify idempotency and duplicate handling;
- check poison messages / retry loops;
- verify shutdown grace periods and drain semantics.

Unacked messages get redelivered. If the handler already triggered a downstream side effect before acking, restarting causes duplicates. Worker restarts never guarantee exactly-once processing.

### StatefulSets and Volumes

Recreating a Pod preserves persistent volumes, yet detach/attach delays, filesystem recovery, leader elections, or fencing can still impact data. Check storage owners, mount states, volume attachments, and consistency before cycling Pods/Nodes.

## 11. Graceful Shutdown, Draining, and In-Flight Work

Safe restarts give applications time to stop accepting new work and finish in-flight operations.

### Typical Shutdown Sequence

1. Mark instance unready or deregister from routing.
2. Wait for load balancers / service discovery to stop sending traffic across propagation delays.
3. Stop pulling new queue messages/jobs.
4. Finish or checkpoint in-flight work within bounded deadlines.
5. Flush telemetry/log buffers per design.
6. Close connection pools, file handles, and background threads.
7. Exit cleanly within the termination grace period.
8. Start the new process and pass startup checks.
9. Re-admit to traffic only after readiness and business checks pass.

### Questions to Check

- Do load balancers drain connections cleanly?
- How are HTTP keep-alive, WebSockets, or gRPC streams handled?
- Do queue consumers pause and commit offsets accurately?
- Do batch jobs support checkpoints/resumes and idempotency?
- Do shutdown hooks have finite timeouts?
- If `SIGKILL` hits after the grace period, what state is lost?
- Did telemetry buffers flush or stay trapped in memory?
- Could abrupt shutdowns drop events or duplicate side effects?

Not every app implements clean graceful shutdown. Test termination signal handling and shutdown-timeout behavior ahead of incidents.

## 12. Selective Capture of Thread, Heap, and Core Dumps

Dumps preserve process-volatile evidence while carrying real operational costs:
- pausing or stalling the process;
- consuming CPU, memory, and disk;
- adding latency or widening outages;
- capturing PII, credentials, tokens, session cookies, and encryption keys;
- filling disks or leaking sensitive data during uploads.

### When to Consider Capturing

| Artifact | Question It Answers | Risks |
| --- | --- | --- |
| **Thread dump** | Deadlocks, blocked threads, lock contention? | Contains thread names, request context, stack paths. |
| **Heap dump** | Memory leaks, object retention, heap growth? | Huge size; contains sensitive in-memory data. |
| **Core dump** | Crashes or native memory corruption? | Full process memory; requires strict protection. |
| **Profiles / flight recordings** | CPU hotspots, allocations, GC, runtime stalls? | Overhead and internal implementation details. |
| **Packet captures** | Network handshakes, latency, protocol issues? | Can contain payloads/tokens/PII; capture only when authorized and scoped. |

### Capture Procedure

- Define a concrete technical question and assign an analysis owner.
- Verify exact tool/version and production performance impact.
- Check disk headroom, encryption at rest, access policy, and retention.
- Secure approvals whenever artifacts touch sensitive data or latency.
- Log process ID, host/pod, UTC timestamp, build/revision, and artifact checksum.
- Store in access-restricted locations; never send dumps via chat or ordinary email.
- Verify artifact readability and ownership post-capture.
- Restart only once IC/TL confirms evidence suffices or keeping the process up poses greater harm.

### When Capture Is Infeasible

Document why—process already exited, unsupported runtime, insufficient disk, missing privacy approval, or urgent incident impact. Never pretend evidence was preserved when it was not.

## 13. Blast Radius, Capacity, and Failure Domains

Restarting one instance shifts load onto peers. Before pulling an instance out of rotation, check:
- available vs. desired replicas;
- current traffic and resource load per replica;
- `maxUnavailable`/`maxSurge` or equivalent capacity rules;
- PDBs, anti-affinity, and zone/region spread;
- connection pools and downstream capacity;
- startup duration and warmup cost;
- autoscaling reaction lag;
- client retry/reconnect behavior.

### Illustrative Example

A service runs 4 replicas, each handling ~25% of traffic. Restarting 2 replicas simultaneously doubles load on the remaining 2 before accounting for retries and cache warmups. If each replica's DB pool opens 100 connections at startup, concurrent restarts fire 200 connection attempts in seconds.

**Steady-state replica counts do not guarantee cold-start capacity.** Account for steady state, warmup, and downstream pressure together.

### Sample Stop Conditions

- Ready/available capacity falls below policy minimums;
- p95/p99 or error rates breach guardrails;
- DB connection pools, CPU, or replication lag climb excessively;
- queue lag or retry rates climb steadily;
- startup fails to complete within budget;
- data correctness or synthetic transactions fail;
- restarts induce errors in another failure domain.

Exact thresholds must come from each service's SLO/runbook; examples never replace production thresholds.

## 14. When Is Restart Containment vs. Recovery?

Restarts serve different incident roles:

- **Containment:** halting a misbehaving process or isolating an instance.
- **Mitigation:** temporarily clearing a degraded replica to reduce user impact.
- **Recovery:** restoring stable serving after the underlying cause is controlled.
- **Diagnostic experiment:** controlled test of a hypothesis under dedicated scope and guardrails.

Never call a restart a "fix" if it merely clears symptoms temporarily. If the restarted process loads the same bad config/credential, the outage returns. If restarting clears a memory leak temporarily, assign an owner to fix the leak and set a recurrence watch window.

## 15. Step-by-Step Restart Decision Runbook

1. **Confirm incident:** symptom, impact, SEV, service, and scope.
2. **Clarify purpose:** containment, mitigation, recovery, or diagnostic.
3. **Identify exact target:** process/container/Pod/VM/DB/worker and failure domain.
4. **Check healthy alternatives:** surviving replicas, regions, failover, read-only mode, traffic drain.
5. **Capture minimum evidence:** logs, events, metrics, traces, process state, recent changes.
6. **Assess volatility:** which evidence disappears, and can we safely capture it?
7. **Assess in-flight state:** requests, transactions, queue offsets, file writes, sessions.
8. **Assess dependencies/capacity:** DB, cache, identity, providers, network, cold-start load.
9. **Pick smallest viable action:** reload, recycle connections, drain, single-instance restart, rolling restart, rollback, or failover.
10. **Set guardrails:** target, scope, success criteria, stop conditions, fallback.
11. **Get approval and readback:** authorized approver; Operator confirms target and action.
12. **Execute and observe:** one step at a time; log timestamps, results, and mutations.
13. **Verify recovery:** process, routing, SLOs, business/data correctness, downstreams.
14. **Monitor recurrence:** restart counts, crash loops, resource trends, queues/backlogs.
15. **Handoff/postmortem:** evidence links, unknowns, follow-ups, owners, and deadlines.

### Sample Decision Brief

~~~text
INC-309 | 09:42 ICT
Impact: one checkout-api replica is hung; 3 remaining replicas are serving.
Objective: reduce impact by draining the broken replica and doing a controlled restart.
Target: cluster-prod-a / namespace checkout / pod checkout-7d8f.
Evidence saved: Pod events, current/previous logs, traces, CPU/memory,
thread counts, request errors, and deployment revision.
Evidence not captured: thread dump; process unresponsive on diagnostic endpoint.
State: no queue consumer; in-flight requests have 30s timeout.
Dependencies: DB latency normal; healthy capacity meets SLO.
Risk: losing in-memory thread state and active pod connections.
Proposed action: drain one pod, wait for request timeout/drain, restart exact pod.
Approver: per service emergency change policy.
Operator: read back target, cluster, namespace, and stop conditions.
Checkpoint: 09:50 ICT; halt if errors or capacity breach guardrails.
~~~

## 16. Approval, Operator Readback, and Audit

Production restarts can be technically simple yet operationally high-impact. Separate authority per policy:
- TL/SME assesses technical facts and evidence;
- IC coordinates objectives, scope, and priorities;
- authorized approver signs off the change;
- Operator executes and reports outcomes;
- Scribe maintains timeline/decisions;
- Business Owner confirms outcomes whenever data/business flows are affected.

### Sample Readback

~~~text
Operator: I confirm this action applies strictly to pod checkout-7d8f,
cluster prod-a, namespace checkout, container api.
I verified context, owning controller, remaining replicas, and PDB.
Pre-restart evidence is saved in the incident record.
I will drain/restart one instance per CH-309—not the Deployment or node.
Afterward I will verify Ready, endpoints, SLOs, and synthetic checkout.
If capacity or errors breach guardrails, I will halt and report to IC.
~~~

Silence is not approval. If the primary approver is unreachable, use the backup roster or a matching pre-approved runbook. If target or scope changes, re-evaluate and re-approve per policy.

## 17. Executing Restarts Safely: Canary and Step-by-Step

A controlled execution pattern:

1. Record baseline metrics and healthy capacity.
2. Verify target and owner; avoid hitting the wrong cluster/namespace/service.
3. Drain or pause new work intake if supported.
4. Wait for in-flight requests/jobs to finish within the grace period.
5. Execute the approved restart on one instance.
6. Watch startup, readiness, dependency connections, and error rates.
7. Run safe synthetic/business checks.
8. Compare against baseline and control replicas.
9. Proceed to the next instance only when guardrails pass.
10. Halt immediately on crash loops, capacity drops, downstream saturation, or data anomalies.

### Why Canaries Matter

A single restart quickly reveals startup failures, bad secret mounts, migration incompatibilities, or cold-cache spikes. Restarting the whole fleet at once can break every replica simultaneously and wipe out capacity. Canaries preserve serving capacity and let you stop early.

## 18. Post-Deploy Failures: Pause, Roll Back, or Restart?

When symptoms start after a release, restarting the same revision rarely fixes regressions.

| Evidence | Direction to Evaluate |
| --- | --- |
| Crash right after loading new config | Config validation, revert config, or compatible rollback. |
| New binary throws reproducible exceptions | Pause rollout, keep healthy revision, forward fix or rollback. |
| Pod failed to load updated Secret/ConfigMap | Check source, mounts, reload semantics; restart only after verification. |
| Image pull or permission failures | Fix registry/identity/config; restarts will not help. |
| Startup migration stalled | Data/DB Owner inspects migration and locks; never kill processes blindly. |
| Failures isolated to one node | Inspect node/runtime/storage/network; pod restarts may hide node bugs. |
| Fleet-wide dependency outage | Throttle retries and restore dependency; avoid simultaneous restarts. |

Rollback itself carries risk. Check database schemas, event formats, secrets, feature flags, and data written by the new version before reverting revisions.

## 19. Security and Forensic Considerations

When process compromise is suspected, restarting wipes in-memory evidence, ephemeral malware artifacts, and network state. Conversely, keeping a compromised process online risks ongoing data exfiltration or attacker persistence.

### When Security Indicators Appear

- Escalate to the Security Incident Lead immediately.
- Follow containment/forensic playbooks: isolate, preserve logs, snapshots, or memory per policy.
- Never kill processes, reboot hosts, or delete files before Security decides, unless urgent containment policy requires it.
- Never connect ad hoc from personal workstations or run unapproved tools.
- Maintain chain of custody, timestamps, checksums, and access logs for artifacts.
- Keep secrets and PII out of broad bridges.
- Post-containment, rotate/revoke credentials via Security Owner; restarting is only one step of remediation.

## 20. Scenario 1 — Memory Leak on One Replica

One replica climbs steadily toward OOM while three peers remain healthy. Process memory/thread state could pinpoint the leak.

### Considerations

- If time and disk allow, capturing an appropriate heap/profile helps identify retained objects.
- Dumps can be huge, pause the process, and contain sensitive data.
- If the node nears exhaustion and threatens co-located services, isolating/draining that replica may take priority.
- Verify spare capacity after draining one replica.
- Restart only that single replica once minimum evidence is saved and owners approve.

### Post-Restart

Watch memory slope, GC, allocation rates, traffic, and time-to-threshold. If memory climbs on the same curve, restarting only bought time; fix the leak or reduce exposure.

## 21. Scenario 2 — Deadlock and Unresponsive Process

One API replica stops serving requests and times out health probes while peers stay healthy. TL suspects thread deadlock.

### Investigation

- Save request/error timelines, process CPU/thread counts, and logs.
- If runtime supports it, consider an authorized thread dump weighing pause/overhead.
- Check lock contention, downstream calls, and dependency latency.
- Drain from traffic if possible.
- If capture fails and the hung process keeps pinning resources/impacting users, run a controlled restart.

### Lesson

A restart restores request handling without explaining the lock cycle. Follow up with regression tests, thread dump analysis, and instrumentation. If deadlock stems from dependency locks or thread-pool exhaustion, it will recur under load.

## 22. Scenario 3 — Database Dependency Down

All app replicas time out on DB calls. Someone suggests restarting all Pods to "reconnect."

### Analysis

- Check DB health, connection errors, DNS/network, auth, and failover status;
- check open connection/retry counts;
- check whether liveness probes query the DB;
- check whether retry policies include backoff/jitter;
- check whether apps retain healthy capacity once DB returns;
- check pending transactions and client retries.

### Handling Approach

Throttle retries/concurrency, keep stable processes running, and coordinate DBA recovery. Once the DB is healthy, recycle pools or canary-restart only if runbook and evidence show pools need refresh. Mass restarts while the DB is down trigger a connection storm the instant it recovers.

## 23. Scenario 4 — CrashLoop After Config Change

A deployment receives new config and exits immediately at startup. Kubelet restarts repeatedly with the same exit code in events.

### Investigation

- Previous logs, exit codes, config revisions, and source diffs;
- secret/config references, schema validation, and permissions;
- Pod template/revision and healthy prior ReplicaSet;
- concurrent migrations or dependency changes.

### Handling Approach

Pause rollout and preserve the healthy revision. Restarting the same bad config just repeats the loop. Roll back config safely under compatibility checks and approval, or canary a forward fix. Check whether schemas or data changed during the partial rollout.

## 24. Scenario 5 — Queue Worker Restart Risks Duplicates

A payment worker called the external provider and hung before acking the message. Restarting redelivers the message.

### Investigation

- Partition/offset or queue message ID;
- provider transaction status and idempotency key;
- ack/commit state, visibility timeout, and retry count;
- whether downstream side effects already committed;
- DLQ and duplicate detection.

### Handling Approach

Business/Data Owner determines transaction state before replay. Restart consumers per runbook while verifying idempotency. Never purge queues or reset offsets just to clear backlog counters; doing so drops messages or causes duplicates.

## 25. Scenario 6 — Database Restart with Active Transactions

A database instance slows down with long-running transactions. Restarting could clear bad state while triggering crash recovery, failovers, and connection retries.

### Investigation and Coordination

- DBA inspects transaction states, locks, replication, storage, WAL, and backups;
- Application Owner checks retries/idempotency and connection pools;
- IC weighs availability, data integrity, and failover capacity;
- Operators never manually kill DB processes or promote replicas;
- Business Owner tracks pending transactions for post-recovery reconciliation.

### Recovery

Verify DB crash recovery completed, replication/quorum stabilized, connection pools rebuilt safely, app errors dropped, and transaction outcomes verified. An open DB port alone does not prove data consistency or healthy app service.

## 26. Scenario 7 — Security Incident on a Host

A host shows an unfamiliar process reading secrets and opening unusual outbound connections. Rebooting wipes memory state, while leaving it online risks continued exfiltration.

### Response

- Engage the Security Incident Lead and follow containment playbooks.
- Assess network isolation and preserving snapshots/memory/disk evidence per policy.
- Record host identity, process metadata, network destinations, and audit timestamps.
- Do not kill processes, delete files, or reboot hosts arbitrarily if evidence can be preserved safely.
- If active exfiltration/harm is ongoing, containment may take top priority per Security decision.
- Post-containment, rotate/revoke credentials and audit access logs.
- Return the host/service only after integrity validation and remediation.

Restarting never proves a host is clean. Verify root cause, persistence mechanisms, credential exposure, and restored trust.

## 27. Scenario 8 — Fleet-Wide Restart Triggers Cold-Start Storm

A team runs `rollout restart` across all replicas after a secret update. All processes simultaneously reload config, warm caches, and open DB/IDP connections. Downstreams overload, startup probes fail, and the orchestrator loops restarts.

### Investigation

- Rollout concurrency, `maxUnavailable`/`maxSurge`;
- startup durations, cache misses, connection rates, and DB headroom;
- retries/backoff, probe semantics, and dependency health;
- secret distribution and loaded versions;
- available capacity per zone.

### Recovery

Pause rollout within authority, preserve remaining healthy instances, throttle warmup/connection concurrency, coordinate with downstreams, and resume cohort-by-cohort once guardrails pass. Never keep restarting the fleet to "sync" while dependencies are overloaded.

## 28. Communicating When Restart Is the Mitigation

### Initial Notification

~~~text
[INC-309] 09:45 ICT — Investigating
One instance of the checkout service is processing requests slowly and has
been removed from serving rotation to limit impact. Remaining instances
continue serving while the response team gathers evidence and evaluates a
controlled recovery step. Next update: 10:00 ICT.
~~~

### Post-Canary Restart

~~~text
[INC-309] 10:05 ICT — Monitoring
One instance was restarted under controlled scope and is passing initial
technical checks. The team continues monitoring stability, dependent system
load, and transaction outcomes before confirming full recovery.
Next update: 10:20 ICT.
~~~

### Internal Technical Update

~~~text
10:08 ICT | checkout-api pod checkout-7d8f
Pre-restart evidence: events, current/previous logs, resource metrics,
trace IDs, thread counts, and deployment revision saved.
Action: single pod drained/restarted per CH-309; no fleet rollout.
Verified: Pod Ready and Service endpoint active.
Unverified: p99 under peak load and earlier timed-out transactions.
Owner: App TL + Business Owner. Stop condition: capacity/SLO guardrails.
IC A | Operator B | Scribe C | next checkpoint 10:20 ICT.
~~~

Never claim root cause is fixed merely because restarting brought the process back. Clearly distinguish temporary mitigation, active investigation, and update schedules.

## 29. Sample Incident Record and Decision Log

~~~yaml
# Hypothetical example; store zero customer data or secrets.
incident_id: "INC-2026-309"
service: "checkout-api"
chapter: "Application Incidents"
severity: "Provisional SEV-2 per policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T09:42:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
platform_owner: "D"
data_owner: "E"
operator: "F"
business_owner: "G"
impact:
  - "One checkout-api replica unresponsive"
  - "Three remaining replicas serving; capacity under watch"
target:
  cluster: "prod-a"
  namespace: "checkout"
  workload: "checkout-api"
  pod: "checkout-7d8f"
  revision: "r42"
evidence:
  - "Pod events and conditions [restricted link]"
  - "Current and previous logs [restricted link]"
  - "Resource metrics and traces [restricted link]"
  - "Deployment history [restricted link]"
unknowns:
  - "Root cause of thread stall unconfirmed"
  - "Some timed-out requests require reconciliation"
decision:
  id: "DEC-309"
  proposal: "Drain and restart one replica after evidence capture"
  approval_state: "PENDING"
  guardrails:
    - "Do not restart additional replicas if capacity drops below policy"
    - "Halt if DB latency or error rate breaches guardrails"
    - "Verify transaction idempotency before any replay"
next_checkpoint: "2026-12-01T09:50:00+07:00"
~~~

`approval_state: PENDING` means the gated change has not run yet. Once approved, append a separate event recording approver, timestamp, exact target, action, and outcome—never alter history.

### Timeline Separating Facts, Hypotheses, and Decisions

| Time ICT | Type | Content | Source |
| --- | --- | --- | --- |
| 09:35 | Observation | One replica spikes latency and fails health checks. | Metrics/health. |
| 09:38 | Evidence | Pod events, logs, and thread counts saved. | Platform/App. |
| 09:40 | Hypothesis | Process may be deadlocked. | App TL. |
| 09:42 | Decision | Drain one replica; preserve three healthy replicas. | IC/Approver. |
| 09:48 | Action | Restart exact target after readback. | Operator audit. |
| 09:50 | Interim Result | Pod Ready, endpoint listed. | Platform. |
| 10:05 | Verification | Synthetics pass; peak load and pending items monitored. | Business/SRE. |

## 30. Recovery Criteria: Process Restarting Is Not Enough

| Layer | Pass Criteria | Evidence |
| --- | --- | --- |
| **Process/runtime** | Process/container starts cleanly; no abnormal crash loops/OOMs. | State, exit code, restart count, startup logs. |
| **Orchestration/routing** | Pod/instance Ready, adequate capacity, accurate traffic routing. | Conditions, endpoints, LB/mesh. |
| **Dependencies** | DB/cache/identity/providers healthy; retries/pools stable. | Dependency metrics, handshakes, pool health. |
| **SLOs** | Error rate, latency, throughput, and saturation meet policy. | Dashboards over representative window. |
| **Business/data** | Transactions, queues, batches, data, and permissions accurate. | Synthetic/real journeys, reconciliation, owners. |

### Signals Insufficient to Close an Incident

- Process active or Pod Running;
- health endpoint returns 200;
- restart count stays flat for a few minutes;
- Deployment rollout reports complete;
- cache hit rate rebounds;
- one synthetic request passes;
- the reporter stopped messaging;
- queue backlog dropped because messages were discarded or shed.

### Post-Restart Monitoring

- restart counts and crash loops;
- startup duration and readiness flapping;
- CPU/memory/file descriptors/thread counts;
- DB/cache/provider connections and retries;
- errors/p95/p99 under representative load;
- queue lag, duplicates, DLQ, and pending transactions;
- peer workers/crons/replicas for similar symptoms;
- time-to-recurrence for leaks or credential bugs.

## 31. Pre-, During-, and Post-Restart Checklists

### Before Restart

- [ ] Clear incident/owner, objective, and rationale for restarting.
- [ ] Verified exact target, cluster/host, namespace/service, and revision.
- [ ] Assessed impact, capacity, and failure-domain redundancy.
- [ ] Saved relevant logs, events, metrics, traces, and change history.
- [ ] Considered thread/heap/core dumps if a concrete question and permissions exist.
- [ ] Identified in-flight requests, transactions, messages, jobs, and data states.
- [ ] Checked dependencies and restart/connection-storm risks.
- [ ] Secured approval, readback, fallback, guardrails, and stop conditions.
- [ ] Engaged Security/Data/DB Owners as needed.

### During Restart

- [ ] Drained or stopped new work intake per app semantics.
- [ ] Executed strictly within approved scope.
- [ ] Logged timestamp, action, Operator, and result.
- [ ] Monitored startup, Ready, endpoints, and dependency load.
- [ ] Halted if capacity/SLO/data guardrails tripped.
- [ ] Avoided expanding to other nodes/replicas without re-assessment.

### After Restart

- [ ] Process/runtime stable with no restart loops or OOMs.
- [ ] Service routing and capacity verified.
- [ ] Dependency connections and authentication working.
- [ ] SLOs hold over a representative window.
- [ ] Business transactions, queues, and data verified.
- [ ] Before/after evidence and audits preserved.
- [ ] Backlog assigned owners, deadlines, and reconciliation plans.
- [ ] Root cause and follow-ups documented; restart never mislabeled as permanent fix.

## 32. Common Pitfalls

| Pitfall | Consequence | Right Practice |
| --- | --- | --- |
| Restarting immediately on latency spike. | Wipes process evidence; hides app vs. dependency cause. | Triage, capture minimum evidence, scope carefully. |
| Restarting all replicas simultaneously. | Collapses capacity and triggers cold-start/connection storms. | Canary one instance at a time with guardrails. |
| Restarting to fix a down dependency. | Retry storms and repeated failures. | Restore dependency, cap retries, restart only if needed. |
| Deleting Pods blind to controllers/volumes. | Loses ephemeral state or violates disruption budgets. | Check owners, storage, PDBs, and semantics. |
| Skipping previous logs/events. | Loses short-lived crash evidence. | Capture before Pods/containers get replaced. |
| Taking ad hoc heap dumps. | Pauses processes, fills disks, exposes sensitive data. | Capture only for clear questions with permissions and secure storage. |
| Restarting queue workers and blindly replaying. | Duplicate side effects or dropped messages. | Check offsets/acks/idempotency and transaction state. |
| Restarting databases without DBA. | Complex crash recovery/failover and data risks. | DBA/Data Owner leads. |
| Skipping graceful shutdown. | Aborts in-flight requests and jobs. | Drain, checkpoint, bounded shutdown. |
| Treating Pod Ready as recovered. | Business flows and dependencies may still fail. | Multi-layer recovery criteria. |
| Calling restarts the root-cause fix. | Incidents recur without preventive actions. | Track recurrence and run postmortems. |
| Omitting Operator/approval logs. | Untrustworthy audit trail and timeline. | Readback, decision logs, change IDs. |
| Holding broken process forever for dumps. | User/security impact keeps growing. | Balance evidence capture against containment and safety. |

## 33. Practice Exercises

### Exercise A — One Failing Pod, Three Healthy Peers

One Pod shows rising memory and latency while three peers stay healthy with 20% spare capacity. Which evidence do you collect, and should you restart right away?

*Hint:* Check Pod conditions, logs, resource trends, thread/heap evidence if warranted, in-flight work, post-drain capacity, and dependencies. Perform a single-instance controlled restart under approval/guardrails if keeping it up carries higher risk.

### Exercise B — Database Outage

All app replicas time out on DB calls. An engineer suggests restarting the fleet to refresh connection pools. How do you respond?

*Hint:* Verify DB/network/auth first, throttle retries, and preserve capacity; fleet restarts trigger a connection storm. Recycle/restart via canary only after DB recovers and evidence shows pools actually need refreshing.

### Exercise C — CrashLoop After Config Change

New Pods crash right after a config deploy; previous logs show a config parse error. Should you keep deleting Pods?

*Hint:* No. Pause rollout, preserve the healthy revision, and fix/roll back config with compatibility checks and approval; restarting the same config will keep failing.

### Exercise D — Queue Worker Before Ack

A worker called the payment provider and has not acked the message. Restarting will redeliver it. What must be verified before retrying?

*Hint:* Real transaction status, idempotency keys, provider outcome, offset/ack/visibility timeout, duplicate handling, and Business/Data Owner review.

### Exercise E — Security Evidence

A host runs an unknown process with suspicious outbound traffic. Rebooting restores service quickly. Who decides, and what evidence must be preserved?

*Hint:* Security Incident Lead / IC per forensic playbook; weigh network isolation, memory/disk snapshots, logs/audits, network metadata, and chain of custody. Balance containment with evidence preservation.

### Exercise F — 30-Minute Game Day

Assign IC, TL, App Owner, Platform, DBA, Operator, Security, Business, and Scribe. Facilitator delivers injects:

1. **Minute 0:** One API replica stops responding; three peers remain serving.
2. **Minute 4:** Memory climbs steadily; node headroom is tight.
3. **Minute 8:** A thread dump could aid investigation but takes time and disk.
4. **Minute 12:** DB latency rises due to app retries.
5. **Minute 16:** Someone proposes restarting the entire Deployment.
6. **Minute 20:** IC demands a decision brief, capacity check, and stop conditions.
7. **Minute 24:** Approver signs off draining/restarting one Pod after minimum evidence capture.
8. **Minute 27:** Pod returns Ready while p99 and DB pool wait remain elevated.
9. **Minute 30:** IC chooses continued monitoring without extra restarts, assigning owners for memory trends and pending transactions.

Evaluation: did the team preserve evidence, pick exact scope, protect capacity, monitor dependency load, perform readback, and verify business recovery?

## 34. Prevention and Blameless Postmortems

### Designing Safe Restarts

- Support graceful shutdown, bounded draining, and checkpointing.
- Align readiness, liveness, and startup probe semantics cleanly.
- Enforce bounded retries/backoff/jitter and connection-pool caps.
- Test rolling strategies, PDBs, and failure-domain capacity.
- Enforce clear worker idempotency and message ack semantics.
- Prevent startup dependency checks from unleashing connection storms.
- Ensure local state is either reconstructible or persisted cleanly.

### Observability and Evidence Readiness

- Ship logs durably with adequate retention.
- Synchronize timestamps across events, metrics, and traces.
- Document runtime diagnostics in runbooks with explicit overhead limits.
- Dashboard restart counts, exit reasons, startup durations, and resource trends.
- Maintain workload-specific evidence-capture checklists.
- Enforce encryption, RBAC, and retention on dump/snapshot stores.
- Store restricted evidence links in incident records—never raw secrets/PII.

### Postmortem Questions

1. Was the restart proposed for containment, mitigation, or recovery?
2. Why did the process/instance enter a state requiring restart?
3. What evidence was lost, what was preserved, and why?
4. Could reload, drain, or partial connection recycling have replaced a broad restart?
5. Did restarting trigger retry storms, connection storms, or capacity loss?
6. Were in-flight transactions, messages, and jobs handled cleanly?
7. Was a dependency the root cause making restarts futile?
8. Were approvals, Operator readback, and stop conditions explicit?
9. Did recovery verify business, data, and SLOs or merely process health?
10. Do runbooks clearly warn about mutating actions and their side effects?
11. Do dump tooling, log shipping, or retention policies need upgrades?
12. Who owns each corrective action and retest?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Restart wiped previous logs prematurely. | Evidence-capture checklist and log retention. | Pod replacement Game Day. |
| Liveness coupled to DB. | Separate readiness/liveness and dependency checks. | DB outage chaos test without fleet restarts. |
| Fleet restart caused connection storm. | Rollout concurrency caps, jitter, bounded warmup. | Cold-start burst test. |
| Worker restart caused duplicates. | Idempotency, checkpoint, and ack design. | Kill worker between side effect and ack. |
| Missing graceful shutdown. | Drain hooks, bounded shutdown, checkpoints. | Termination test under active load. |
| Missing capacity guardrails. | Restart decision matrix and stop conditions. | Zone/replica loss tabletop. |
| Uncontrolled secrets inside dumps. | Secured artifact store with access/retention rules. | Security review and access audit. |
| Restart treated as permanent fix. | Recurrence tracking and root-cause action owners. | Watch for symptom recurrence post-restart. |

Every action needs an **owner, deadline, completion criteria, and retest**. Never blame an on-call responder who restarted under pressure; upgrade telemetry, decision authority, runbooks, graceful shutdown, and evidence preservation instead.

## Key Takeaways

**A restart is a state-changing action that can relieve user impact while destroying evidence, aborting in-flight work, and amplifying downstream load.** Before restarting, clarify objective, exact target, blast radius, evidence volatility, in-flight state, dependency headroom, approval, and stop conditions. Capture necessary logs/events/metrics/traces and process state safely—remembering dumps carry overhead and sensitive data. Distinguish restarts across processes, containers, Pods, Deployments, VMs, databases, and workers; favor smaller actions, canaries, draining, and graceful shutdown. Never fleet-restart across dependency outages, config crash loops, or stateful workloads with unclear transaction semantics. **Recovery is sufficient only when runtimes stabilize, routing and capacity hold, dependencies and SLOs pass, business/data integrity is verified, and backlog items have owners.** Blameless postmortems turn these lessons into evidence checklists, restart guardrails, graceful shutdown, idempotency, and stronger runbooks.
