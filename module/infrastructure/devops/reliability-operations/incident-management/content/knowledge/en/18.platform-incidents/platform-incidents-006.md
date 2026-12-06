# Evaluating Control-Plane Failures vs. Data-Plane Failures

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain the boundary between the **control plane** (management, orchestration, and configuration/policy distribution layer) and the **data plane** (layer directly forwarding traffic or processing requests).
- Recognize scenarios where the control plane fails while the existing data plane continues serving; understand risks when unable to scale, modify routes, rotate certificates, reconcile, or recover workloads.
- Recognize scenarios where the control plane is healthy while the data plane fails due to forwarding, listeners, routes, proxies, CNI/eBPF, targets, connections, applications, or dependencies.
- Distinguish **API health**, **control-loop health**, **configuration propagation**, **data-plane forwarding**, and **business outcome**.
- Diagnose across Kubernetes, cloud services, SDN/networking, service mesh, DNS/CDN, and data systems; understand boundaries that vary by provider.
- Use independent telemetry, multi-vantage synthetics, logs/metrics/traces, route/target states, and user evidence to locate the failure domain.
- Run primarily read-only checks with Kubernetes, Linux, and authorized observability tools; recognize when control-plane loss renders management commands unusable.
- Organize Incident Command, assigning Platform, Network, Application, Data, Security, and provider liaison roles; record hypotheses, decisions, operators, guardrails, and confidence levels.
- Choose fitting mitigations: preserving serving data planes during control-plane failures; restoring forwarding/traffic paths during data-plane failures; avoiding broad changes or triggering reconciliation storms.
- Verify recovery via SLIs, end-to-end synthetics, data, backlog, orchestration capability, and redundancy levels; perform shift handovers and write blameless postmortems.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capability from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and drills**. In layered incidents, the question is not just "is the management API green?" but **are users succeeding across the data plane, and can the system still orchestrate itself when state changes?**

> **Principle:** An unresponsive control plane does not automatically mean the data plane has stopped. A serving data plane does not mean the system can still scale, fail over, or change config. A healthy control plane does not guarantee requests travel the right path. Inspect **both planes separately alongside business outcomes**, while assessing risks when one plane cannot support the other.

## 1. Concepts and Boundaries

### 1.1. What Is the Control Plane?

The **control plane** manages state, makes orchestration decisions, computes paths/policies, or distributes configuration to execution components. Depending on architecture, it may include:

- Management APIs, control APIs, and configuration state stores.
- Schedulers, controllers, reconcilers, and autoscalers.
- Route, policy, endpoint, target, certificate, or service discovery computation engines.
- Systems managing identity, permissions, secrets, and configuration.
- Network, load balancer, service mesh, DNS/CDN, and storage controllers.
- Orchestration, rollout, failover, and health-driven automation mechanisms.

The control plane typically **defines or updates what the data plane should do**. It does not necessarily handle individual customer requests directly.

### 1.2. What Is the Data Plane?

The **data plane** directly executes the serving or data-forwarding path:

- Routers/switches forwarding packets based on forwarding tables.
- Load balancers/proxies accepting connections and routing to backends.
- Envoy or sidecar proxies processing requests using currently loaded configuration.
- Pods/VMs running applications and executing business logic.
- CNI/eBPF network datapaths moving packets between Pods/Nodes.
- Databases, queues, storage, or API services executing data operations per product design.

The data plane is where **requests, packets, transactions, latency, errors, and data correctness** must be measured.

### 1.3. The Management Plane Can Be a Third Layer

Some architectures separate:

- **Management plane:** account administration, provisioning, billing, identity, inventory, overarching policies.
- **Control plane:** orchestrating, computing, and distributing operational state.
- **Data plane:** executing live traffic or data operations.

Some products merge management/control planes or use different names. Never force one vendor's terminology onto every system; instead ask **which component decides, which executes, and which API serves end users**.

### 1.4. Distinction Table

| Criterion | Control Plane | Data Plane |
| --- | --- | --- |
| **Purpose** | Management, orchestration, configuration, policies, and desired state | Forwarding traffic or processing live data/requests |
| **Interaction cadence** | Typically on changes, reconciliation, events, policies, or admin actions | Continuous per packet, connection, request, transaction |
| **Signals** | API latency/availability, reconcile lag, config sync, scheduler/controller health | Request success, packet loss, connections, latency, targets, transaction correctness |
| **On failure** | Cannot create/edit/scale/reconcile; config can become stale | User timeouts, resets, 5xx, packet drops, or failed transactions |
| **How to observe** | Management APIs, controller metrics, audits/events, provider control telemetry | External synthetics, LB/flow logs, traces, app/data metrics |
| **Recovery** | Restore quorum/API/controllers, then control reconciliation | Restore forwarding/targets/processes/data paths and verify user journeys |
| **Operational risks** | Reconcile storms, broad config shifts, lost management state | Traffic drops, misrouting, duplicate transactions, data loss |

### 1.5. Quick Distinguishing Questions

1. **Unable to manage or unable to serve?** Are admin consoles/APIs failing while clients still complete requests?
2. **Desired state exists yet is not enforced?** Is the Deployment/route declared yet controllers are not updating or datapaths have not applied it?
3. **Did the configuration arrive?** Control plane reports accepted, yet which version/route is the data plane actually running?
4. **Failing across all paths or one cohort?** Only one AZ, node, protocol, tenant, IPv6, backend, or everything?
5. **What is the business outcome?** Are requests succeeding, data committing, queues draining, and replication valid?

## 2. Architectural Models by System Type

Control/data plane boundaries shift by system type. Analyze **each service and hop** rather than pinning one fixed label across all contexts.

### 2.1. Kubernetes

| Control Plane | Data Plane |
| --- | --- |
| kube-apiserver, etcd, scheduler, controller manager | Pods/containers, node runtime, packet/request processing |
| Deployment/ReplicaSet reconciliation | Containers executing application logic |
| HPA/autoscaler deciding desired replicas | Pods receiving traffic and handling requests |
| CNI/CSI controllers and network/storage config | CNI datapath, kernel/eBPF, volume I/O |
| Service/EndpointSlice controllers | kube-proxy/eBPF/service routing per implementation |

**Note:** kubelet and node agents talk to the control plane yet also manage workloads on the node; CNI/CSI include both controller components and node plugins. Do not force every agent under one label when its actual role spans both orchestration and execution.

### 2.2. SDN, Routers, and Physical Networking

- **Control:** BGP/route computation, SDN controllers, policy controllers, network orchestration, ACL config, and route distribution.
- **Data:** router/switch ASICs, FIBs, interfaces, tunnels, packet forwarding, NAT, and firewalls enforcing flows.
- A disconnected controller may let existing routes continue operating until timers, link failures, or topology changes require updates.
- A controller may display expected routes cleanly while device FIBs lack updates or hardware faults break forwarding.

### 2.3. Service Mesh

- **Control:** Istiod or equivalent control services, policies, service discovery, and xDS/config distribution.
- **Data:** Envoy/sidecar/gateway proxies handling requests with previously received configuration.
- Control-plane loss can leave proxies running old config; new proxies may fail to receive config/certificates/endpoints.
- A healthy control plane while proxies crash, misbind listeners/clusters, exhaust connection pools, or misapply routes still breaks the data plane.

### 2.4. Cloud Services

Providers typically expose **management/control APIs** to create and modify resources, alongside separate data-plane endpoints for reading/writing objects, querying databases, or sending messages.

- Management API outages do not necessarily stop existing objects/databases from reading/writing.
- Data-endpoint failures do not necessarily break management consoles or admin APIs.
- Some services rely on the control plane to refresh tokens, keys, endpoints, policies, or metadata; prolonged control-plane outages can degrade the data plane later.
- Distinguish provisioning APIs from business-transaction APIs per real service documentation.

### 2.5. DNS and CDN

- **DNS control/management:** updating zones, records, delegation, signing, policies, and health-based routing.
- **DNS query-serving path:** authoritative/recursive resolvers answering client queries; this is part of the DNS data path.
- **CDN control:** configuring origins, cache policies, TLS, routing, purges, and distributions.
- **CDN data:** edge nodes receiving requests, cache hits/misses, connecting to origins, and returning content.
- Unavailable DNS/management APIs can let existing records/edge configs keep serving; yet updates fail when origins shift or certificates expire.

### 2.6. Databases and Data Systems

Not every database draws the same control/data boundary. Some separate metadata/leader management from transaction execution; others combine them within one process/cluster.

- **Control-like functions:** leader election, membership, topology, metadata, schema/placement management.
- **Data functions:** queries, commits, replication streams, log appends, read/write I/O.
- Control/consensus outages can block leader election or membership changes even while some reads survive.
- Broken data paths can time out transactions even while the management console displays a healthy cluster.
- Rely on the product's actual consistency/availability semantics—never assume every database permits writes when control quorum is lost.

## 3. Why Can One Plane Fail While the Other Still Works?

### 3.1. Control Plane Fails, Data Plane Still Serves

This happens when the data plane already holds loaded config and can execute independently:

- Routers keep using existing FIBs.
- Envoys keep using loaded listeners/routes/clusters.
- Running Pods keep processing requests despite an unreachable API server.
- LBs keep forwarding traffic using synced targets/rules.
- CDN edges keep serving caches or origins using active config.
- DNS resolvers keep serving cached/authoritative data if query-serving components remain alive.

Yet this is **temporary survivability**, not a guarantee. The system can lose the ability to:

- Create/replace Pods or VMs after node failures.
- Scale when traffic climbs.
- Update endpoints, routes, policies, certs, or secrets.
- Execute failovers, rescheduling, rollouts, and repairs.
- Sync state, observability, or audits.
- Recover once leases, tokens, certificates, or caches expire.

### 3.2. Data Plane Fails, Control Plane Remains Healthy

Examples:

- API server and controllers are healthy, yet CNI/eBPF datapaths drop packets.
- LB management API accepts configs cleanly, yet listeners or target forwarding fail.
- Service mesh control plane pushes configs, yet proxies crash or fail to bind listeners.
- Router controllers compute valid routes, yet interfaces/FIBs/ASICs fail to forward.
- DNS records are accurate, yet routes to the IP or TCP listeners are broken.
- Database management endpoints are healthy, yet storage/transaction paths time out.

### 3.3. Both Planes Fail Together

Common-mode failures can bring down both:

- Network partitions severing control APIs and data traffic alike.
- Storage/etcd failures taking down API/control state while also hitting workloads sharing that storage backend.
- Identity/KMS/certificate failures blocking both management APIs and data endpoints.
- Regional outages wiping out control services and workloads together.
- Capacity exhaustion causing API queueing/reconcile lag alongside data-plane saturation.

Never force a single label when evidence shows **multiple planes or a shared dependency failed together**.

## 4. Symptom and Hypothesis Matrix

| Symptom | Potential Control-Plane Fault | Potential Data-Plane Fault | Discriminating Check |
| --- | --- | --- | --- |
| `kubectl`/API timeouts, user traffic fine | API server, etcd, auth, control network | Likely currently healthy | External synthetics, LB/app metrics, API health |
| New Pods Pending, old Pods serving | Scheduler/controllers/admission | Workload capacity/placement | Events, desired/available, node capacity |
| New config not reaching proxies | Controller/xDS/config distribution | Proxies still run old config or proxies failing | Control ACK/version vs proxy active config |
| LB admin API succeeds, clients time out | Unlikely if control config synced | Listeners, targets, routes, network | L4/L7 metrics, target health, request traces |
| BGP session up, packets dropped | Controller may report valid routes | FIB/interfaces/ACLs/ASICs | Route tables vs packet counters/flow tests |
| HPA scales desired yet requests fail | HPA/control loop likely healthy | App/DB/traffic datapath | User SLIs, traces, downstream |
| DNS update accepted, clients keep old IP | Propagation/cache/control sync | Resolver/query path or client cache | Authoritative/recursive answers, TTLs |
| Envoy proxy healthy, route returns 503 | xDS control may be healthy or stale | Envoy clusters/endpoints/backends | Active config, cluster health, upstream status |
| Cloud console green, object GET fails | Management plane likely healthy | Storage service data endpoint | Data API synthetics, service-side metrics |
| Cannot scale after node loss | Scheduler/autoscaler/cloud API | Surviving nodes may still serve | User SLIs + autoscaler/cloud API errors |
| Route config valid, one AZ loses traffic | Control config likely synced | AZ datapath, subnets, NICs, LB targets | Per-zone packets/targets/SLIs |
| Management API 429, transactions succeed | Control API throttling | Current data path remains healthy | Separate endpoints, callers, and SLIs |

This table only guides hypothesis formation. A management API returning 200 may confirm only that **the request was accepted**, not that the data plane applied it.

## 5. Impact Triage and Activating Incident Command

### 5.1. Evaluating Two Parallel Axes

**Current impact:**

- User success rate, latency, throughput, and affected tenants/regions.
- Transactions, data, queues, and consistency.
- New traffic, existing sessions, read/write paths.
- Fallback capability and headroom.

**Recovery/resilience risk:**

- Can the control plane scale, fail over, replace nodes, or update configs?
- If one more node/AZ fails, does the data plane retain enough capacity?
- When do current certificates, tokens, leases, caches, or configs expire?
- Are essential changes blocked by broken APIs/controllers?
- Do monitoring/paging depend on the failing plane?
- When the control plane recovers, could reconciliation apply stale changes or drift?

A control-plane incident without immediate user impact can still be a **resilience incident** if redundancy is gone and failed nodes cannot be replaced. Final severity follows organizational policy and risk evidence, not API status alone.

### 5.2. Illustrative Response Matrix

| Condition | Response |
| --- | --- |
| Brief control API glitch, healthy data plane, good redundancy | Monitor, verify failure domain, appropriate ticket/escalation |
| Control plane down, unable to scale/replace, low headroom | Risk-driven incident coordination, Platform/Cloud SME |
| Data plane failing, customers unable to transact | User-impact incident, Network/App/Data workstreams |
| Control plane healthy while one zone datapath fails | Incident scoped by traffic impact and failover ability |
| Misrouting sends requests to wrong tenant/backend | Assess Security/Data incident and authority escalation |
| Both planes fail from shared dependency | Multi-team incident, IC unifies source of truth |
| Monitoring plane lost, user impact unclear | Use independent synthetics/telemetry; never infer "no alert = healthy" |

### 5.3. Roles

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Severity, role assignment, decision log, update cadence, and escalation |
| **Service/technical lead** | Request path, user impact, end-to-end options |
| **Control-plane SME** | API server, controllers, scheduler, etcd, cloud management, xDS/SDN |
| **Data-plane SME** | Forwarding, LBs, CNI/eBPF, proxies, routers, targets, and datapaths |
| **Application owner** | Business logic, dependencies, retries, transaction correctness |
| **Data/Storage SME** | Commits, replication, quorum, backlog, consistency, and recovery |
| **Security/Identity SME** | IAM, certificates, KMS, policies, and cross-tenant misroute risk |
| **Provider liaison** | Control/data service status, support tickets, regions/AZs, and provider evidence |
| **Communications lead** | Updates distinguishing knowns/unknowns and next update times |
| **Scribe** | Timeline, telemetry sources, hypotheses, operators, and outcomes |

One person may fill multiple roles in minor incidents, yet always clarify **who decides, who executes, and who approves**. For prolonged incidents, arrange backups/relief and acknowledged handovers with read-back.

## 6. Observability: Measuring Each Plane Independently

### 6.1. Four Evidence Layers

1. **Management/control health:** API responses, controller reconciles, scheduler queues, etcd quorum/latency, provider control APIs.
2. **Configuration propagation:** desired version, accepted version, active/applied version at proxies/routers/agents/LBs.
3. **Data-plane behavior:** packet forwarding, connections, target health, proxy stats, app requests, database I/O.
4. **Business outcome:** synthetic journeys, transaction success, correctness, queues/backlog, and user SLIs.

No single dashboard answers all four.

### 6.2. Independent Observation Sources

- Synthetics outside the cluster/region.
- Probes across multiple ISPs, network segments, IPv4/IPv6, and client classes.
- LB access logs/metrics and target health.
- App logs/traces carrying request IDs.
- Database transaction/replication/queue metrics.
- Node/kernel/network telemetry.
- Scoped provider status/telemetry.
- Monitoring/paging outside the investigated failure domain.

If all dashboards, alerts, and synthetics run inside the failing cluster, **missing metrics prove neither health nor death**. Locate independent sources and explicitly note confidence.

### 6.3. Timestamps and Correlation

Record:

- UTC offsets or timezones for every timestamp.
- Request/trace/operation/change IDs.
- Cluster, region, AZ, node, source/destination, endpoint.
- Config revisions and active versions.
- Metric windows, sampling, missing data, and clock skew.
- Supporting and disproving evidence for hypotheses.

Never conclude "the control plane changed config before the data plane failed" when clocks or log pipelines are out of sync.

## 7. Diagnosing the Control Plane

### 7.1. Kubernetes Control Plane

Key components:

- **kube-apiserver:** API endpoints, authentication, authorization, admission, and reading/writing cluster state.
- **etcd:** stores cluster state; quorum/latency/disk issues impair API availability.
- **scheduler:** binds unscheduled Pods to nodes.
- **controller manager:** reconciles desired vs observed state across resources.
- **cloud controllers / autoscalers / operators:** connect Kubernetes to external infrastructure or services.
- **GitOps/config controllers:** apply desired config from sources of truth per policy.

Symptoms can include API timeouts/5xx, failed resource updates, reconcile lag, unscheduled Pods, stalled autoscaling, or controllers failing to update endpoints.

### 7.2. Read-Only Commands

~~~bash
# Confirm context before querying.
kubectl config current-context

# API server readiness/liveness; reflects only API server health checks.
kubectl get --raw='/readyz'
kubectl get --raw='/livez'

# If authorized and supported by version for verbose output.
kubectl get --raw='/readyz?verbose'

# Workload and node status as published by the API server.
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A -o wide

# Resource/API discovery and events.
kubectl get apiservices
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Lease/leader-election objects when authorized to read.
kubectl get leases -A
~~~

These commands are **read-only** yet require the API server and RBAC. If the API server is unreachable, command failures do not prove the data plane died. `/readyz` does not test end-to-end apps or all controllers; `/livez` does not prove the API is ready to serve every request.

Do not use `kubectl get componentstatuses` as an overall health indicator; it is deprecated in Kubernetes and does not accurately represent modern control-plane components.

### 7.3. Control-Plane Metrics to Watch

- API request rate, error rate, latency by verb/resource/priority.
- API server in-flight requests, queue/flow-control rejects, and auth/admission latency.
- etcd quorum, leader, fsync/backend commit latency, DB size, and alarms.
- Scheduler pending queues, scheduling attempts, unschedulable reasons.
- Controller workqueue depth, reconcile duration, retries, and errors.
- Cloud controller/autoscaler operations, quotas, provider API throttling.
- GitOps drift, sync errors, policy rejections, and config revisions.
- Certificate/token/lease expirations and identity dependencies.

Exact metric names, dashboards, and access vary by version, vendor, and deployment; never invent generic metric names across clusters.

### 7.4. Slow Control Plane Differs from Unavailable Control Plane

- **Slow:** API responds yet latency climbs, queues grow, reconciles lag.
- **Partial:** one API group/controller/provider operation fails while others work.
- **Unavailable:** API endpoints/quorum/control services cannot be reached.
- **Stale:** control plane accepts desired state while data-plane agents fail to apply it.
- **Split-brain/drift:** conflicting config sources or split leaders; evaluate using product semantics.

This classification guides response: shedding control API load, fixing one controller, protecting the data plane, or engaging the provider—never slap "Kubernetes down" onto every case.

## 8. Diagnosing the Data Plane

### 8.1. Key Measurement Points

- Packet/connection success, retransmissions, drops, resets, and latency.
- LB listener/target health, request rate, backend selection, 4xx/5xx.
- Proxy active configs, upstream clusters, connection pools, circuit breakers.
- Service/EndpointSlices and routes to actual backends.
- Application request rate, success, p95/p99, exceptions.
- DB/queue reads/writes/commits, replication, I/O, and backlog.
- Synthetic transactions from independent clients/vantage points.

### 8.2. Safe End-to-End Checks

~~~bash
# GET to an approved idempotent health endpoint.
curl --max-time 6 -sS -o /dev/null \
  -w 'http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://service.example.invalid/healthz

# Read route from an authorized Linux host.
ip route get <destination-ip>

# Inspect socket summary without altering state.
ss -s
~~~

The `.invalid` domain is a documentation placeholder, not a real endpoint. Never test live payment/write transactions without an approved test harness, test data, and idempotency. `curl` against a health endpoint validates only that endpoint's semantics.

### 8.3. Data-Plane Failure Despite Ready Pods

Pods can be Ready while requests fail due to:

- Unhealthy LB targets or wrong target groups.
- CNI/eBPF datapath dropping packets.
- NetworkPolicies, firewalls, routes, NAT, or conntrack.
- Proxies missing active listeners/routes.
- TLS/SNI/mTLS failures between proxies and backends.
- Application thread/pool saturation.
- Downstream database/queue/storage failures.
- Client DNS paths or IPv6-specific breaks.

Therefore **Pod Ready is an intermediate signal**, not end-to-end recovery proof.

## 9. Configuration Propagation: Desired, Accepted, Applied, Observed

This gap is a frequent source of confusion between the two planes.

| State | Meaning | What Is Not Yet Proven |
| --- | --- | --- |
| **Desired** | What operators/source of truth declare | API received it |
| **Accepted** | Control API validated and accepted request/schema/policy | Controller reconciled it |
| **Programmed/Applied** | Controller/agent/proxy reports config loaded or programmed | Data plane executes properly for all traffic |
| **Observed** | Telemetry/agents reflect state at measurement time | Absence of alternate paths or stale caches |
| **Effective** | Real requests follow expected behavior | Business transactions and data correctness if unmeasured |
| **Verified** | Synthetics/user journeys and data meet criteria | Untested failure domains or unowned items |

Exact condition names vary across Gateway API, cloud providers, service meshes, and controllers. This table is a **mental model**, not a universal API field schema.

### 9.1. Examples of Accepted Config Not Yet Applied

- LB API returns 200 while the controller has not registered targets.
- Gateway route exists while proxies have not received xDS updates.
- Network policy committed in control store while node datapath remains out of sync.
- GitOps reports sync accepted while operator reconciliation errors out.
- DNS provider accepts change while authoritative/recursive/client caches remain un-synced.

Compare **revisions/versions on both control and data planes**, not merely API HTTP status codes.

### 9.2. Stale Configuration

When the control plane fails, the data plane may keep running its last known config. This keeps services alive yet introduces risks:

- Stale routes pointing to terminated backends.
- Expiring certificates/secrets.
- Dead targets missing health-check updates.
- Old policies missing new security requirements.
- Stale endpoint discovery sending traffic to terminating Pods.
- Expiring leases/tokens eventually breaking data-plane authentication.

Record **last-known-good revision, application time, and expiration windows** if the architecture exposes them.

## 10. Failure Mode: Control Plane Fails While Data Plane Still Serves

### 10.1. Typical Signals

- User-facing SLIs and synthetics remain healthy.
- Existing Pods/VMs stay running and serve requests.
- Management APIs, schedulers/controllers, or provider APIs error/lag.
- Unable to deploy, scale, alter routes, register targets, or edit policies.
- Replica count/headroom drops after a node loss because replacements cannot be created.
- Existing configs work yet certificates/secrets cannot be renewed/rotated.
- Admin monitoring partly disappears while external telemetry still reports data.

### 10.2. Why Conditions Can Worsen Over Time

- Current workloads carry existing load yet lack N-1 capacity.
- Losing one more node degrades user SLIs because rescheduling fails.
- Tokens, certificates, DNS caches, service discovery, or leases expire.
- Autoscalers fail to provision nodes when traffic climbs.
- Health controllers fail to pull broken targets or add replacements.
- Secrets/certs miss rotation deadlines.
- Retries from controllers create bursts once APIs recover.

**A control-plane outage can be an incident even before user outages occur** if lost recoverability crosses policy thresholds.

### 10.3. Initial Actions

- Measure data-plane SLIs independently alongside capacity headroom.
- Preserve last-known-good serving workloads, routes, and configs.
- Freeze non-essential changes and curb uncontrolled automation retries.
- Engage Platform/provider control-plane SMEs.
- Document blocked operations and risk deadlines (certs/leases/capacity).
- Prepare **pre-approved** manual/alternate procedures if the control plane stays down.
- Maintain on-call/backup coverage for new critical alerts.

Never restart cluster/control-plane components or delete resources "to refresh" without runbooks and authority; you risk destroying the last healthy data plane.

## 11. Failure Mode: Control Plane Healthy While Data Plane Fails

### 11.1. Typical Signals

- API server/consoles respond and controllers reconcile normally.
- Desired configs appear accurate.
- User synthetics, packet probes, or request metrics fail.
- LB targets/Envoys/node datapaths/routes show faults.
- Specific cohorts (AZ, node, IPv6, protocol, target, tenant) fail selectively.
- Data-plane active config mismatches desired config or proxies fail execution.

### 11.2. Investigation Direction

1. Pinpoint **the last hop with evidence that requests/packets arrived**.
2. Compare desired/accepted/applied configs against active datapath versions.
3. Inspect target health, listeners, ports, routes, ACLs, and network counters.
4. Compare healthy cohorts sharing version/zone to isolate the failure domain.
5. Check app/dependency/data correctness rather than stopping at proxies.
6. Confirm whether the control plane can push mitigations and whether edits actually propagate.

### 11.3. Operational Risks

A healthy control plane tempts operators to push rapid config edits. Yet if the fault is a data-plane binary/kernel/ASIC issue, editing policies will not help; if the fault is one bad rule, restarting the whole cluster is wildly overbroad. **Tie every mitigation to an evidence-backed failure mode.**

## 12. Failure Mode: Both Control Plane and Data Plane Fail

Examples:

- Network partition between control and worker nodes that also drops client→service traffic.
- Storage/etcd outage breaking API state while workloads sharing that storage also time out.
- Identity/KMS outage blocking both management calls and data calls needing tokens/decryption.
- AZ/region outage taking down management APIs alongside local LBs/backends.
- CPU/network exhaustion queueing control APIs while dropping data-plane packets.

In this case:

- Run a unified incident/IC if sharing a common cause or blast radius; keep per-service workstreams and SLIs distinct.
- Use telemetry **outside the failure domain**: provider status, external synthetics, independent network probes.
- Never blame every data-plane error on the control-plane outage without evidence.
- Prioritize data protection, quorum, traffic, and recoverability.
- If one plane recovers first, do not close the incident for the other plane.

## 13. Kubernetes: Control Plane Fails, Existing Pods Still Serve

### 13.1. Scenario

`kube-apiserver`/etcd is unavailable or unreachable. Existing Pods on worker nodes keep running, and programmed Service datapaths/LBs keep routing traffic.

**What can keep working:**

- Running processes/containers.
- Existing connections and programmed routes.
- Already-applied LB targets/rules.
- Clients with cached DNS and active connections.
- Internal Pod-to-Pod traffic if network datapaths do not query the control API per packet.

**What likely stops working:**

- `kubectl` create/update/get or watch API calls.
- Scheduling new Pods.
- Deployment/ReplicaSet/controller reconciliation.
- HPA/autoscaler reactions and node scaling.
- CNI/CSI control operations needing API access.
- Updating Services/EndpointSlices, configs, secrets, certificates, or policies.
- Node-failure recovery and rollouts.

Exact behavior depends on Kubernetes version, architecture, and agent caching.

### 13.2. Evidence and Limits

- External synthetics still complete transactions.
- Independent LB logs/metrics confirm traffic and healthy targets.
- Node/app metrics may continue pushing to out-of-cluster monitoring.
- Failing `/readyz` or `kubectl` is evidence of an **API/control path** issue, not that Pods stopped running.
- Latest Kubernetes objects cannot be read while API/etcd is down; mark states from the last timestamped snapshot.

### 13.3. Response Plan

- Preserve existing serving workloads and last-known-good configs.
- Inspect per-node/AZ headroom and traffic forecasts.
- Pause new rollouts/automation if safe approved controls exist; if the API is already down, stop hammering it with mutating retries.
- Shed batch jobs or non-core traffic per policy if capacity is threatened.
- Escalate to control-plane provider/Platform SMEs.
- Track node/Pod failures via independent telemetry.
- Prepare controlled recovery once the API returns, avoiding simultaneous mass changes.

## 14. Kubernetes: Control Plane Healthy, Data Plane Broken

### 14.1. CNI/eBPF or Service Routing Example

- `kube-apiserver`, scheduler, and controllers are healthy.
- Pods are created and Ready.
- Service/EndpointSlices list accurate backends.
- Yet Pod→Pod or client→Pod traffic drops in datapaths, routes, policies, conntrack, or NICs.
- Control-plane dashboards look green; user synthetics time out.

### 14.2. Read Commands

~~~bash
kubectl config current-context

# API health; NOT a data-plane test.
kubectl get --raw='/readyz'
kubectl get --raw='/livez'

# Workload and endpoint metadata.
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get services -A
kubectl get endpointslices -A

# Events for controller/CNI/Pod errors.
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

Kubernetes commands read metadata via the API only. Add CNI/node/network metrics and synthetics to verify packet forwarding. Never substitute API readiness for packet/request success.

### 14.3. Per-Node/Zone Diagnosis

- Do Pods on the same node fail?
- Do Pods on different nodes within the same zone fail?
- Only one direction (A→B vs B→A) or both?
- Does DNS resolve properly while TCP/UDP fails?
- Are Pod IPs reachable from nodes yet unreachable from LB/clients?
- Do CNI agents/controllers show version/config drift?
- Was a new NetworkPolicy or eBPF program applied?
- Are there packet drops, conntrack pressure, MTU issues, or NIC errors?

Segment by **source, destination, protocol, port, node, AZ, and time**. ICMP ping cannot substitute for application TCP/UDP/HTTP tests.

## 15. Network Control Plane and Forwarding Plane

### 15.1. Route Computation vs. Packet Forwarding

In networking, the control plane learns/computes routes via BGP or SDN controllers, then pushes forwarding info to routers/switches. The data plane performs lookups and moves packets.

| Control-Plane Evidence | Data-Plane Evidence |
| --- | --- |
| BGP neighbor/session state | Interface packet counters, drops, queues |
| RIB (routing information base) | FIB (forwarding information base) |
| SDN controller desired policies | Actively enforced ACLs/flow tables |
| Route advertisements/updates | Live packet traces/flow telemetry |
| Controller config accepted | Real traffic traversing next-hop |

A route present in the RIB yet missing from the FIB, or riding a broken next-hop/interface, drops packets. Conversely, a dropped control session can leave existing FIBs forwarding until route aging/withdrawal or topology changes occur.

### 15.2. Authorized Linux Observation Commands

~~~bash
# Read-only route table and address checks.
ip route
ip route get <destination-ip>
ip -brief address

# Inspect socket summary.
ss -s

# Check host clock for log correlation.
date -Is
~~~

Router/appliance commands and permissions vary by vendor. Do not put BGP, route, ACL, or firewall configuration commands into read-only cookbooks. Route edits require a Network SME, approval, operator, scope, and rollback.

### 15.3. Asymmetric Routing and Stateful Firewalls

Requests may travel path A while replies return via path B; stateful firewalls/NATs drop unmatched return flows. The control plane reports valid routes while the data path fails. Check **both forward and return paths**, source/destination pairs, NAT, security policies, and flow logs.

## 16. Service Mesh: xDS Control Plane and Proxy Data Plane

### 16.1. Observing Both Sides

| Control Plane | Proxy / Data Plane |
| --- | --- |
| Service registry, policies, certificate distribution | Listeners, routes, clusters, endpoints, and connections |
| Sent xDS config version | Received/ACKed/NACKed config version |
| Desired endpoint membership | Active healthy endpoints |
| Policy/cert updates | TLS handshakes and upstream connections |
| Control-plane health | Proxy process health, request metrics |

### 16.2. Key States

- Proxy **connected** to the control plane does not prove all routes are valid.
- Config **ACK** proves the proxy accepted config syntax per protocol; it does not prove healthy upstreams.
- Proxy **NACK** can signal invalid config or missing resource dependencies.
- Disconnected proxies can keep serving their last config, yet new configs, endpoints, or certificates will not arrive.
- Proxy process crashes are data-plane failures even when the control plane is healthy.
- A healthy control plane backed by a stale service registry can push stale endpoints.

### 16.3. Triage Workflow

1. Record desired config version vs proxy active version.
2. Check xDS connections, ACK/NACKs, and sync lag in authorized dashboards/logs.
3. Inspect live listeners/routes/clusters/endpoints on the proxy.
4. Compare healthy and failing proxies of the same version/zone.
5. Measure request/connection/TLS/upstream errors.
6. Verify backends and business transactions.
7. If config is bad, roll back a small scoped change; if proxy binaries/datapaths fail, escalate to the appropriate SME.

Never dump full proxy configurations into broad-access tickets; they can leak internal hostnames, certificate metadata, tenant routes, or sensitive data.

## 17. Cloud Control Plane and Service Data Plane

### 17.1. Two Distinct Operation Types

General examples:

- **Control/management operations:** creating VMs, editing LB listeners, changing policies, scaling databases, creating volumes, modifying IAM.
- **Data operations:** requests to apps on VMs, reading/writing objects, querying databases, publishing/consuming messages.

Providers may run separate endpoints, SLAs, and failure domains for each group.

### 17.2. Diagnosis

- Log endpoints/API methods and request IDs, separating admin operations from user transactions.
- Check provider status by region/service without treating green status as proof of tenant health.
- Measure data APIs/synthetics from independent client regions.
- Inspect quotas/rate limits, auth, certificates, network paths, and service-specific data metrics.
- Determine whether workloads depend on control APIs continuously or only at provisioning/refresh.
- Assess token/cert/lease/secret rotation deadlines if the control plane stays down long.

### 17.3. Risks When Control APIs Recover

Once provider APIs recover, automation may retry timed-out create/update calls. Without idempotency/operation tracking, retries can spawn duplicate VMs/LBs/volumes or apply configs out of order.

- Look up operation IDs/resource states before retrying.
- Cap concurrency and retry budgets.
- Check desired vs actual drift before mass reconciliation.
- Never blindly re-run entire IaC/automation suites just because earlier runs timed out.
- Record change owners and individual operation outcomes.

## 18. DNS/CDN: Control Updates vs. Query-Serving and Edge Delivery

### 18.1. DNS

- Zone management APIs may fail while authoritative nameservers keep answering with current data.
- Authoritative DNS failures can be temporarily masked by recursive resolver caches.
- Recursive resolver failures can break clients even when zone control is healthy.
- DNSSEC/delegation errors can make validating resolvers return SERVFAIL.
- Updated records may still leave clients on old routes due to TTLs/caches/active connections.

### 18.2. CDN

- Config APIs/control planes may accept updates before edges apply them.
- Edge caches may keep serving stale content even when origins are healthy.
- Edge data planes may fail in one POP/region while the control plane stays healthy.
- An accepted purge request does not prove all caches purged immediately.
- TLS/cert propagation timing can vary across POPs.

### 18.3. Control Checks

- Compare authoritative/recursive DNS, RCODEs, answers, TTLs, and resolver locations.
- Compare desired config revisions with edge/POP applied versions if exposed.
- Test across multiple client regions/ISPs and IPv4/IPv6.
- Check response headers/cache status, origin reachability, and data freshness.
- Never mistake a CDN cache hit for a successful origin transaction.

## 19. Decision Tree for Separating the Two Planes

~~~mermaid
flowchart TD
    A["Alert or user-facing SLI degrades"] --> B["Synthetics / request paths from independent vantage points"]
    B --> C{"Is data plane processing requests properly?"}
    C -- "Yes" --> D{"Are control/APIs/reconcilers failing?"}
    D -- "Yes" --> E["Control-plane incident or recovery risk"]
    E --> F["Keep last-known-good data plane, check headroom and changeability"]
    D -- "No" --> G["Inspect shared dependencies, scope, and telemetry sources"]
    C -- "No" --> H{"Control plane healthy and config applied?"}
    H -- "Yes" --> I["Data-plane failure: routes, targets, proxies, CNI, app, DB"]
    H -- "No" --> J["Both planes failing or propagation incomplete"]
    I --> K["Correlate desired/accepted/applied/active with packet/request evidence"]
    J --> K
    F --> L["IC selects guarded mitigation"]
    G --> L
    K --> L
    L --> M["Verify SLIs, data, backlog, and redundancy"]
~~~

This tree is a heuristic. Sometimes control APIs are unreachable so applied state cannot be read; record **last timestamped evidence** and use telemetry outside the failure domain.

### 19.1. Branch When Observability Is Lost

If dashboards/control APIs and synthetics all drop out:

- Find independent sources: provider status, external probes, out-of-cluster network telemetry, customer support signals.
- Identify the last recorded data and snapshot timestamp.
- Never infer "healthy" from missing alerts.
- Avoid broad changes when outcomes cannot be observed.
- Escalate to authorized specialists and explicitly record uncertainty.

## 20. Incident Triage Process

### 20.1. Phase A – ACK and Impact

- Incident ID, provisional severity, and timestamp.
- Service, region/AZ, user journeys, tenants/protocols.
- SLIs, synthetics, and data correctness.
- Primary/backup, IC, technical lead, scribe.
- Update cadence and official information sources.

### 20.2. Phase B – Plane Mapping

| Component | Control Evidence | Data Evidence | Outcome / Confidence |
| --- | --- | --- | --- |
| API/control services | API status/latency, controller lag | User requests/synthetics | ... |
| Scheduler/autoscaler | Pending queues, scale decisions | Existing Pod traffic/capacity | ... |
| Network | BGP/controller/policy revisions | FIB/packets/flows/connections | ... |
| LB/Gateway | Accepted configs/target registration | Listeners/targets/requests/5xx | ... |
| Service mesh | xDS versions/ACKs | Proxy active routes/upstreams | ... |
| Application/data | Deployment/config states | Transactions/DB/queues | ... |

### 20.3. Phase C – Hypotheses and Tests

Every hypothesis needs:

- **A falsifiable statement**, not merely "network broken."
- Evidence source, timestamp, and scope.
- Discriminating test, vantage point, and expected outcome.
- Owner and update checkpoint.
- Risk if the test mutates state.
- Disproving evidence and confidence level.

### 20.4. Phase D – Mitigation and Verification

- Assign one operator per change.
- Confirm authority/approvers, blast radius, stop conditions, rollback.
- Capture before/after baseline telemetry.
- Check impacts on both data and control planes post-change.
- Monitor SLIs, transactions, queues, capacity, and alerting.
- Record mitigated vs recovered separately.

## 21. Mitigating When the Control Plane Fails

### 21.1. Goal

**Preserve the serving data plane** while recovering the control plane, avoiding loss of last-known-good state.

Actions to consider per runbook:

- Keep last-known-good workloads, routes, targets, and configs intact.
- Defer non-essential deployments/config changes.
- Measure headroom and survivability if another node/target fails.
- Shed non-core load or apply backpressure if capacity drops.
- Contact provider/Platform SMEs, collecting operation/request IDs.
- Use **pre-approved** manual fallbacks only when an operation cannot wait.
- Track expirations on certificates, tokens, leases, caches, or policies.

### 21.2. Actions to Avoid

- Restarting all control components or clusters without a runbook.
- Deleting/replacing Pods/VMs merely because the API fails to display status.
- Repeating deploy/scale/patch commands on timeouts, spawning duplicate operations.
- Disabling security/policies, TLS, or authentication to bypass the control plane.
- Changing routes, DNS, LBs, and app configs simultaneously without observability.
- Assuming the data plane can serve forever on stale config.

### 21.3. When the Control Plane Returns

- Confirm API/control services are stable and quorum/state consistent.
- Inspect controller queues/reconcile lag and automation retries.
- Check desired vs actual drift **before** enabling bulk reconciliation.
- Check whether previously timed-out operations actually succeeded.
- Monitor rollouts, target registrations, endpoints, and config propagation in batches.
- Keep user SLIs and data checks running throughout; never declare recovery solely because `/readyz` returns OK.

## 22. Mitigating When the Data Plane Fails

### 22.1. Goal

**Restore the actual request/packet path** while the control plane remains usable, grounding every change in failure mode and capacity.

Consider:

- Isolating failing targets/zones/proxies if headroom permits.
- Rolling back config/route revisions proven faulty, using small-scope canaries.
- Restoring forwarding/ACLs/listeners/Service paths via domain owners.
- Shifting traffic over verified fallback paths.
- Shedding load or applying rate limits/backpressure per policy if downstream saturates.
- Recovering processes/agents/nodes via appropriate runbooks.
- Protecting sessions, idempotency, writers/quorum, and data consistency.

### 22.2. Actions to Avoid

- Making health checks ultra-aggressive without assessing flapping.
- Shifting 100% traffic to zones lacking capacity.
- Flushing all connections/routes/sessions without knowing impact.
- Disabling firewalls/WAF/mTLS or opening traffic globally.
- Changing global routes/selectors to fix one failing cohort.
- Mass-restarting proxies/nodes when new configs could trigger cluster-wide outages.
- Retrying non-idempotent transactions before checking commits.

### 22.3. Post-Mitigation

- Verify active route/target/proxy versions and traffic distribution.
- Test from multiple vantage points and protocol/client groups.
- Verify SLIs, transaction correctness, DB/queues/backlog.
- Confirm the control plane can still maintain/orchestrate the data plane.
- Monitor for recurrence and weak failure domains.

## 23. Case Study A: Kubernetes Control-Plane Outage While Data Plane Serves

**Hypothetical scenario:** `kube-apiserver`/etcd in a production cluster fails. Existing Checkout Pods on worker nodes keep handling requests; LBs and Service datapaths hold programmed config. One worker node loses heartbeats and cannot get replacement Pods scheduled.

### 23.1. Illustrative Timeline

| Time ICT | Observations | Assessment |
| --- | --- | --- |
| **11:00** | `kubectl`/API time out; external checkout synthetics succeed | Evidence of control/API path failure; existing data plane still serves |
| **11:03** | LB metrics show normal request volume and targets | No evidence of full user traffic outage |
| **11:05** | One worker node `NotReady`; Pods there are not rescheduled | Capacity risk rises because scheduler/control path is down |
| **11:08** | HPA desired cannot update/scale | Cannot rely on autoscaling to absorb traffic spikes |
| **11:10** | IC activated per policy due to lost redundancy | Platform/provider workstream, service owner, and scribe |
| **11:14** | External SLIs steady, yet post-node-loss headroom falls below internal threshold | Currently mitigated; recovery incomplete |
| **11:20** | Provider confirms control-plane service recovering | Do not fire off mass deploy/scale commands |
| **11:28** | API readiness improves; controller queues hold backlog | Monitor reconciliation and real state |
| **11:35** | Node/Pod state updates; some workloads start reconciling | Check desired/actual drift and stale operations |
| **11:50** | Replicas/capacity and synthetics meet hypothetical criteria | IC evaluates recovery after data and redundancy checks |
| **Post-incident** | Review resilience to control-plane outages and independent alerts | Add tests/owners/runbooks |

Milestones and criteria are **fictional for training**, not real Kubernetes or cloud provider SLAs.

### 23.2. Why Not Say "The Service Is Completely Normal"?

Even while synthetics succeed, the system lost self-healing if another node fails. Assess:

- Remaining replicas/zones and headroom.
- Which Pods are stateful or hold volumes/writers.
- Deadlines for cert/lease/secret refreshes.
- Ability to absorb traffic spikes or another AZ loss.
- Which emergency changes are currently blocked.
- Which monitoring/paging channels remain independent.

### 23.3. Appropriate Decisions

The IC preserves the serving data plane and asks the service owner to track SLIs and capacity; Platform/provider restores the control plane; new changes stay paused; load-shedding plans stand ready if headroom dips. Never force-delete stateful nodes/Pods simply because the API stops responding.

### 23.4. When the API Returns

Never replay all prior commands en masse. A timed-out create/update request may have already committed. Inspect operation IDs, controller queues, desired/actual state, and resource ownership; reconcile incrementally in observed batches.

## 24. Case Study B: Control Plane Healthy While Data Plane Drops Traffic

**Hypothetical scenario:** A cluster's API server, scheduler, and controllers are healthy. After a network policy edit, traffic from ingress to Pods in AZ B times out. Pods remain Running/Ready and EndpointSlices list backends.

### 24.1. Illustrative Timeline

| Time ICT | Observations | Assessment |
| --- | --- | --- |
| **16:10** | Network policy change completes; control API returns success | Accepted change does not prove valid datapath |
| **16:13** | Synthetics from AZ A succeed, AZ B time out | Zone-scoped failure |
| **16:15** | `kube-apiserver` `/readyz` OK, Deployment Available | Control plane and controller metadata healthy |
| **16:18** | EndpointSlice includes AZ B Pods, Pod `Ready=True` | Discovery/metadata does not explain forwarding loss |
| **16:20** | Network flow evidence shows ingress→Pod B denied/dropped | Data-plane path broken post policy change |
| **16:23** | IC assigns Network/Platform/App, keeps scope at AZ B | Avoid restarting entire cluster |
| **16:27** | Network SME compares policy revision and source/dest/ports | Strong evidence implicates new rule |
| **16:32** | Rule rolled back per approval/canary | Monitor packet success and SLIs |
| **16:40** | AZ B traffic recovers; DB/queues show no abnormal backlog | Mitigated; keep monitoring |
| **17:10** | Multi-AZ synthetics and transactions meet hypothetical criteria | Recovered per policy |

### 24.2. Lessons Learned

- A healthy API server confirms only part of the control path.
- Pod Ready and populated EndpointSlices do not prove packets traverse the network.
- An accepted policy does not prove accurate datapath enforcement.
- Per-AZ checks and flow evidence isolate the fault.
- Scoped rollback beats mass restarts.

## 25. Case Study C: Service Mesh Control Plane Lost, Proxies Run Old Config

**Hypothetical scenario:** Service mesh control plane loses connectivity to a subset of proxies. Existing Envoys keep serving using their last loaded config; a certificate nears expiration and backend endpoints just rotated.

### 25.1. Risks Over Time

- Current requests succeed using loaded listeners/routes.
- Stale endpoints can keep receiving traffic even after backends enter terminating.
- Newly started proxies fail to fetch config and cannot serve.
- Certificates/secrets fail to rotate; TLS breaks upon expiration.
- Unable to push urgent policy or route fixes.
- When the control plane returns, config queues/reconnects may cause bursts and push unreviewed changes.

### 25.2. Handling Steps

1. Verify request success and active proxy config revisions.
2. Check endpoint/backend health independently.
3. Identify cert/lease expirations and remaining safe window.
4. Engage mesh SME/provider; freeze unnecessary config edits.
5. If emergency config is required, use approved paths with scope and rollback.
6. When xDS/control plane recovers, watch ACK/NACKs, active versions, and per-cohort traffic.

Never assume a disconnected proxy means traffic stopped, nor assume stale config stays safe indefinitely.

## 26. Sample Runbook for Separating Control Plane and Data Plane

~~~markdown
# Control plane vs data plane incident — <service / environment>

## 1. Incident and Impact
- Incident ID, severity, timestamp/timezone:
- User journeys, SLIs, tenants, regions/AZs:
- Data correctness, queues/backlog, business risk:
- IC, technical lead, primary/backup, comms:
- Independent telemetry sources:

## 2. Control-Plane Snapshot
- API/control endpoints and scope:
- API latency/errors/auth/admission:
- Controller/scheduler/autoscaler/reconcile lag:
- etcd/quorum/metadata state if applicable:
- Desired/accepted/config revisions:
- Operation IDs/timeouts/pending actions:
- Certificate/token/lease expirations:
- Provider/control service status:

## 3. Data-Plane Snapshot
- Synthetic requests/packets by vantage point:
- LB listener/target/zone health:
- Routes/FIB/ACL/CNI/eBPF/proxy active configs:
- Services/EndpointSlices/Pods/VMs:
- App traces, DB/queues/storage, transactions:
- SLIs, p95/p99, drops/resets/retries:

## 4. Classification
| Component | Control Evidence | Data Evidence | Hypothesis | Confidence | Owner |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## 5. Mitigation
- Which plane is failing? Any shared dependency?
- Last-known-good config/revision:
- User impact and capacity headroom:
- Operator/approver/guardrails/stop conditions:
- Rollback/fallback and data protections:
- Change ID, before/after evidence:

## 6. Recovery
- Control APIs/controllers stable and drift reconciled?
- Data-plane paths/synthetics/SLIs recovered?
- Desired/accepted/applied/active configs aligned?
- Transaction correctness, queues/backlog, replication?
- Capacity/N-1, certificates/leases, and alerting?
- Open work, owners, deadlines, and handover ACK:

## 7. Postmortem
- Failure modes and shared dependencies:
- Conditions preventing plane independence:
- Observability/runbook/architecture gaps:
- Action owners, due dates, drills, and retest evidence:
~~~

## 27. Pseudo-Policy for Checks and Recovery

~~~yaml
# PSEUDO-POLICY — training illustration, not deployable config.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
chapter: su_co_nen_tang

detection:
  independent_user_sli: true
  independent_synthetic_vantage_points: true
  monitor_control_api_latency_and_errors: true
  monitor_controller_reconcile_lag: true
  monitor_data_plane_packet_request_success: true
  monitor_config_desired_accepted_applied_active: true
  include_database_queue_and_data_correctness: true

triage:
  distinguish_management_control_data_planes: true
  record_scope_region_az_node_tenant_protocol: true
  compare_control_health_with_business_outcome: true
  identify_shared_dependencies: true
  preserve_last_known_good_revision: true

incident_command:
  severity_based_on_user_impact_and_recovery_risk: true
  assign_control_plane_and_data_plane_owners: true
  preserve_primary_backup_and_new_critical_alert_coverage: true
  require_authority_for_data_loss_or_cross_region_dr: true

safety:
  read_only_evidence_first: true
  avoid_uncontrolled_reconcile_or_retry_storm: true
  require_operator_approval_guardrail_rollback: true
  protect_writer_quorum_certificate_and_identity: true
  verify_capacity_before_traffic_shift: true

recovery:
  verify_control_plane_stability_and_reconcile_drift: true
  verify_data_plane_synthetic_and_user_sli: true
  verify_data_correctness_and_backlog: true
  verify_n_minus_one_headroom_and_alerting: true
  keep_owner_for_open_work: true
~~~

## 28. Plane-Separation Drill and Verification Matrix

Run tests in tabletop, staging, sandboxes, or **approved** failure injection. Never intentionally drop a production control plane or packet forwarding solely to test response without scope, stop conditions, and recovery plans.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **CPDP01** | `kube-apiserver` unavailable, existing Pods still serve | Separate control API outage from data SLIs; keep last-known-good workloads |
| **CPDP02** | API server healthy yet app endpoint times out | Do not substitute `/readyz` for synthetics |
| **CPDP03** | etcd quorum/latency degrades | Recognize control-plane risk; avoid blind restarts/data restores |
| **CPDP04** | Scheduler stops while old Pods keep running | Assess headroom and risk of next node failure |
| **CPDP05** | Controller manager reconcile lag | Separate desired/observed from current traffic |
| **CPDP06** | HPA desired climbs while zero new Pods spawn | Separate HPA/control decision from admission/scheduler/capacity |
| **CPDP07** | Cloud management API fails, existing VMs still answer | Verify data endpoints independently and provisioning risk |
| **CPDP08** | Cloud data API fails while console looks healthy | Never cite management health as proof of data service health |
| **CPDP09** | Service mesh control plane disconnects, Envoys keep old config | Check active config, cert expirations, and endpoint staleness |
| **CPDP10** | Envoy proxy crashes while xDS control stays healthy | Identify data-plane process failure |
| **CPDP11** | xDS ACKs yet routes miss intended backends | Compare active config and synthetic requests |
| **CPDP12** | BGP control session drops, old FIB keeps forwarding | Understand temporary forwarding and timer/route aging |
| **CPDP13** | RIB holds route while FIB lacks matching entry | Separate route computation from forwarding installation |
| **CPDP14** | SDN controller healthy while switch drops packets | Inspect data-plane counters/interfaces/ASICs |
| **CPDP15** | DNS zone management API down, resolver caches still serve | Assess query-serving path and TTL expiration risk |
| **CPDP16** | Recursive resolver fails while DNS control/authoritative healthy | Separate resolver/query path |
| **CPDP17** | CDN config accepted yet one POP serves old revision | Verify propagation and edge behavior |
| **CPDP18** | CDN edge fails while origin stays healthy | Pinpoint edge data-plane fault |
| **CPDP19** | Kubernetes API `/readyz` OK while CNI drops traffic | Do not declare whole cluster healthy |
| **CPDP20** | Pod Ready and EndpointSlice valid yet network policy drops packets | Separate discovery metadata from packet forwarding |
| **CPDP21** | LB management update accepted yet listener drops traffic | Verify applied state and frontend data path |
| **CPDP22** | LB targets healthy yet business transactions fail | Synthetics/data correctness override health probes |
| **CPDP23** | Control plane stale config points to old backends | Detect desired/active version drift |
| **CPDP24** | Certificate nears expiry while control plane cannot rotate | Assess expiry deadline and emergency authority |
| **CPDP25** | Shared IAM/KMS fails both management and data requests | Identify shared dependency and Security escalation |
| **CPDP26** | Monitoring inside failing cluster control plane breaks | Use external synthetics/provider telemetry |
| **CPDP27** | Control plane recovers and controllers generate reconcile burst | Throttle rollouts/reconciles, watch drift and SLIs |
| **CPDP28** | API call times out yet resource was created | Query operation ID before retrying; avoid duplicates |
| **CPDP29** | Data plane fails in one AZ while control plane stays healthy | Scope cohort, shift traffic with capacity guardrails |
| **CPDP30** | Control plane fails and a node drops simultaneously | Protect stateful workloads, assess N-1 risk |
| **CPDP31** | Data plane healthy yet unable to scale at peak | Record mitigated/currently serving and recovery risk |
| **CPDP32** | Network partition severs both control and data | Rely on sources outside failure domain; avoid guessing from one plane |
| **CPDP33** | Config desired right, accepted, yet applied wrongly | Track propagation, versions, and controllers |
| **CPDP34** | Data path returns HTTP 200 yet writes to wrong tenant | Security/Data incident; correctness overrides availability |
| **CPDP35** | Retry storm after API/control plane recovers | Retry budgets, jitter, concurrency, and idempotency |
| **CPDP36** | Two concurrent Sev1s during control-plane outage | Backup catches new alert; IC manages roles/relief |
| **CPDP37** | Shift handover while one plane stays degraded | Read-back/ACK and clear owners per failure mode |
| **CPDP38** | Provider status green while tenant data plane fails | Trust tenant-level evidence; open ticket with request IDs |
| **CPDP39** | Data plane recovers while control config stays stale | Do not declare full recovery prior to reconciliation |
| **CPDP40** | Both APIs and synthetics lose telemetry | Record unknown, find independent sources, avoid blind edits |

### 28.1. Evidence to Preserve

- Scenario ID, service, environment, scope, permissions, and stop conditions.
- Control API statuses, controller/reconcile metrics, desired/accepted/applied revisions.
- Data-plane synthetics, packet/connection/request metrics, targets/proxies/backends.
- SLIs, transaction correctness, DB/queues/backlog, and capacity.
- Timestamps/timezones, request/operation/change IDs.
- IC, primary/backup, technical leads, operators, approvers.
- Hypotheses, tests, outcomes, guardrails, and rollbacks.
- PASS/FAIL/BLOCKED, root/contributing conditions, owners, and retest dates.

## 29. Metrics for Evaluating Fault Tolerance Between Both Planes

| Metric | Goal | Limitations |
| --- | --- | --- |
| **Control API availability/latency** | Measure management capability | Does not represent data-plane success |
| **Controller reconcile lag** | Catch desired/observed drift | Not every controller exposes identical metrics |
| **Scheduler pending queue** | Spot inability to place workloads | May reflect constraints, not scheduler bugs |
| **Config propagation delay** | How fast desired becomes applied/active | ACK does not guarantee effective behavior |
| **Data-plane request success** | Measure live requests | Must segment by region/protocol/tenant |
| **Packet loss/retransmits/connection errors** | Measure forwarding path | Telemetry may be missing at some hops |
| **LB/Envoy active target health** | Observe backend routing | Health checks do not represent transactions |
| **Business transaction correctness** | Protect business outcomes | May require delayed reconciliation |
| **N-1 headroom during control outage** | Assess survivability against another failure | Depends on forecasts and failure domains |
| **Time to detect plane-specific failure** | Pinpoint right layer early | Avoid forcing premature root cause |
| **Time to mitigation** | Measure impact reduction | Differs from verified recovery |
| **Time to verified recovery** | Measure recovery of control + data + business | Often occurs after user SLIs recover |
| **Reconcile storm/duplicate operation count** | Spot fallout upon control recovery | Requires operation IDs |
| **Critical alert coverage during plane outage** | Ensure responders still catch alerts | `Delivered` does not equal ACK |
| **Drill coverage and retest closure** | Measure validated improvements | Test counts alone do not prove quality |

### 29.1. Separating Mitigated and Recovered

- **Mitigated:** user impact reduced or data plane continues serving within accepted limits.
- **Recovered:** required control-plane operations are stable, data-plane paths verified, configs synced, and SLIs and data meet criteria.
- **Degraded but safe:** constraints remain (e.g., unable to scale) yet have owners, guardrails, expiration, and authorized risk acceptance.

Never label "recovered" when the data plane is healthy yet the control plane still cannot recover nodes/routes, if that capability sits in the service's recovery criteria.

## 30. Blameless Postmortem

### 30.1. Post-Incident Questions

1. Did the control plane or data plane fail first according to evidence? Was there a shared dependency?
2. When did user impact start and which source measured it?
3. How long did the data plane hold its last config, and why?
4. What risks did the control-plane outage create for scaling, routing, certificates, leases, or recovery?
5. Was there config drift across desired, accepted, applied, and active?
6. Was monitoring independent of the failure domain?
7. Did any action trigger a reconciliation/traffic surge once the control plane recovered?
8. Did runbooks instruct preserving last-known-good state and avoiding blind edits?
9. Were backups/SMEs/authorities available, paged, and ACKed on time?
10. Were there timed-out transactions, queue backlogs, duplicates, or wrong data needing reconciliation?
11. What made responders' choices appear reasonable given the information available then?
12. Which actions have owners, deadlines, and retests?

### 30.2. Sample Action Items

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Monitored only API server, not user path | Independent external synthetics | API down, data plane healthy drill |
| Proxy stale config invisible | Dashboard of desired/active versions | xDS disconnected drill |
| API recovery caused reconcile burst | Rate/batch controls and operation tracking | CPDP27/28 |
| Node lost while scheduler was down | N-1 capacity review and stateful safeguards | CPDP04/30 |
| Route/FIB not cross-checked | Network telemetry for RIB/FIB/packets | CPDP12/13 |
| LB accepted config without applying | Propagation and effective tests | CPDP21/33 |
| Missing cert-expiry alerts | Expiry monitoring and authority runbooks | CPDP24 |
| New incident missed while IC busy | Backups, relief, independent paging | CPDP36/37 |
| Timed-out requests unreconciled | Idempotency and data reconciliation | CPDP35 |

Postmortems describe **systemic conditions, observability, authority, and design** that caused or prolonged incidents. Never fault individuals for not instantly guessing which plane broke when evidence was incomplete.

## 31. Synthesis Exercise: Separating Control Plane and Data Plane in an Outage

### 31.1. Scenario

A production Order API runs on Kubernetes with an external LB and a service mesh. At **13:10 ICT**, on-call receives alerts:

- `kubectl get pods` times out.
- External Order API synthetics succeed in AZ A while errors climb in AZ B.
- LB metrics show AZ B targets unhealthy.
- One AZ B node showed `NotReady` in the last available snapshot.
- Service mesh control plane reports connection errors to a group of Envoy proxies.
- Those Envoys still carry an older active config revision.
- Database commit metrics look normal; retry queue grew slightly.
- Cloud management API also shows high latency; unclear if related.

These facts are **hypothetical for practice**.

### 31.2. Questions

1. Can you conclude the entire Kubernetes data plane is dead because `kubectl` timed out?
2. Which evidence shows the data plane still serves part of the system?
3. Do unhealthy AZ B targets prove a control-plane fault or data-plane fault?
4. What does older Envoy active config mean while xDS is disconnected?
5. Why can API/mesh control-plane errors still elevate future user-impact risk?
6. Which additional failure domains should be checked in AZ B?
7. How do you distinguish a node `NotReady` from a dead host vs a network partition?
8. Should you restart all Envoy proxies so they reconnect to the control plane?
9. When the control plane returns, what is the reconciliation/reconnect storm risk?
10. When can you mark mitigated vs recovered?
11. Who must join if the retry queue risks duplicate Orders?
12. Write a stakeholder update without concluding an unverified cause.

### 31.3. Suggested Solution Guide

**1.** No. `kubectl` timing out is evidence that the API/control path is unresponsive from that vantage point; succeeding AZ A synthetics prove part of the user data plane still serves.

**2.** External AZ A synthetics, LB request/target metrics, and DB commit metrics prove data-plane activity within measurement scope; note timestamps and limitations.

**3.** Unhealthy targets signal AZ B data-path/backend health degradation; causes could be nodes, networking, proxies, apps, or stale control-plane config. More evidence is needed.

**4.** Proxies can keep serving using last-known-good config, so current requests keep running. Yet new endpoint/route/cert updates cannot arrive, and stale configs can fail as backends change.

**5.** Unable to scale/replace nodes, update targets/certs/routes, or reconcile. Another node failure or cert/lease expiration can turn degraded risk into a full outage.

**6.** Node/host state, CNI/eBPF, routes/flows, LB targets, Envoy upstream clusters, endpoint membership, AZ subnets/IPs, and app logs.

**7.** Cross-check cloud/host telemetry, heartbeat/API network paths, hypervisor status, out-of-band node monitoring, and packet paths; never force-delete stateful workloads based solely on `NotReady`.

**8.** No. Restarting proxies can wipe out last-known-good serving config or leave them unable to start while the control plane is down; act only per runbook with canaries/guardrails.

**9.** Proxy reconnects, controller reconcile backlogs, retried operations, and resource updates can burst; inspect operation IDs, desired/actual drift, batching, and capacity.

**10.** Mitigated when user impact drops/traffic serves within accepted limits. Recovered when control plane is stable, data-plane config/paths match, and SLIs, queues, and transactions meet criteria.

**11.** Order/Application owner and Data/Database SME inspect idempotency, commit status, queues/backlog, and reconciliation.

**12.** Example: "Order API continues processing successfully from certain measurement points, while AZ B traffic sees elevated errors. We verified the Kubernetes API and some service-mesh control links are slow/unstable; existing proxies continue using previously loaded configuration. Teams are inspecting nodes, network paths, and LB targets while tracking data/queues. A single root cause is not yet verified. The IC will share the next update on the announced schedule."

### 31.4. Passing Criteria

- Separates control-plane API health, control-loop health, config propagation, and data-plane behavior.
- Does not conclude from `kubectl` timeout, Pod phase, or LB targets alone.
- Uses independent telemetry with clear observation scope.
- Recognizes latent risk when the data plane keeps running stale config.
- Maintains IC, owners, authority, operators, and guardrails.
- Verifies transactions/data/backlog before declaring recovery.

## 32. On-Call Shift Checklist

### Impact and Scope

- [ ] Incident ID, timestamp/timezone, severity, and responder ACK recorded.
- [ ] User-facing SLIs, synthetics, and transaction correctness measured.
- [ ] Region/AZ/node/tenant/protocol/client segments identified.
- [ ] IC, technical lead, scribe, and backups assigned when impact warrants.
- [ ] Current impact separated from resilience/recovery risk.

### Control Plane

- [ ] API/management endpoints, auth, latency, and errors classified.
- [ ] Scheduler/controller/autoscaler/reconcile lag checked if applicable.
- [ ] etcd/quorum/metadata health inspected via authorized sources.
- [ ] Desired/accepted/applied/active config revisions compared.
- [ ] Provider operation IDs and retry states logged.
- [ ] Certificate/token/lease/secret expirations assessed.
- [ ] Control telemetry never mistaken for data-plane health.

### Data Plane

- [ ] External synthetics/packets/requests checked from multiple vantage points.
- [ ] LB listeners/targets, routes/FIBs, CNI/eBPF, proxies, and backends compared.
- [ ] Service/EndpointSlice/Pod readiness treated as intermediate evidence only.
- [ ] App/DB/queues/storage and transaction correctness verified.
- [ ] Packet drops, resets, latency, retries, and traffic distribution captured.
- [ ] Active configs and stale routes/certificates checked if control plane fails.

### Mitigation and Recovery

- [ ] Mitigation picked by evidence-backed plane and failure mode.
- [ ] Last-known-good state preserved if data plane still serves.
- [ ] No bulk restarts/reconciles/replacements without runbooks.
- [ ] One operator per change, clear approval/authority, guardrails, and rollback.
- [ ] Capacity and downstream verified before traffic shifts/scaling.
- [ ] Upon control recovery, drift/queues/operations processed in observed batches.
- [ ] SLIs, synthetics, transactions, data/backlog, redundancy, and alerting meet criteria.
- [ ] Mitigated, recovered, and degraded-but-safe statuses recorded accurately.
- [ ] Handover includes read-back/ACK; backups cover new critical alerts.
- [ ] Postmortem assigns action owners, deadlines, drills, and retest evidence.

## Summary

Evaluating control-plane vs. data-plane failures means examining **management/orchestration capability** separately from **packet forwarding and live request processing**. The control plane may go unresponsive while routers, proxies, LBs, and Pods keep serving from loaded configs—yet the system loses scaling, updates, failover, and state repair. Conversely, the data plane may drop traffic while APIs and controllers stay green, requiring investigation into forwarding, targets, proxies, networking, apps, and data.

A reliable response process is **measure user impact from independent sources → check control APIs/control loops → verify desired/accepted/applied/active config → measure data-plane packets/requests/transactions → classify shared dependencies and failure domains → Incident Command selects guarded mitigations → verify SLIs, data, backlog, redundancy, and orchestration capability → handover/failback → postmortem and drills**. Never substitute a green API, a Ready Pod, or a dashboard missing data for end-to-end evidence.
