# Detecting Unusual Connections, Lateral Movement, and Cryptomining

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Runtime Monitoring  
> **Lesson:** Detecting Unusual Connections, Lateral Movement, and Cryptomining  
> **Objective:** Collect and correlate network, DNS, identity, process, and resource telemetry to detect anomalous activity in containers/Kubernetes; distinguish indicators, hypotheses, and evidence; investigate, contain, and recover safely.

## 1. Learning Objectives and Scope

A container may run the exact signed image with no critical CVEs at deployment time, yet still be exploited through an application bug, exposed credential, or abused dependency. In such cases, critical signals often appear **after the workload is already running**: a Pod starts connecting to never-before-seen destinations, a ServiceAccount calls Kubernetes APIs outside its normal behavior, a process opens many east-west connections, or CPU/GPU remains elevated for a prolonged period alongside outbound traffic.

This lesson focuses on three categories of activity to detect:

1. **Unusual connections:** egress to domains/IPs/ports/protocols not used by the workload, anomalous DNS, long-lived or spiking connections, and communication violating the dependency map.
2. **Lateral movement:** a compromised workload or identity attempting to reach other services, Pods, nodes, APIs, or tenants within the same environment.
3. **Unauthorized cryptomining:** abnormal CPU/GPU consumption, mining-related process/network patterns, unfamiliar binaries, or persistence contrary to the workload's intended purpose.

After this lesson, learners can:

- Explain why a single alert is rarely sufficient to conclude a compromise.
- Design network baselines by workload, namespace, ServiceAccount, node pool, and time.
- Collect/read network flows, DNS, proxy, service mesh, cloud flow logs, Kubernetes audit, and runtime process events.
- Detect anomalous egress, east-west connections, discovery/scanning patterns, and off-baseline API activity.
- Distinguish legitimate high-CPU/GPU workloads from unauthorized cryptomining.
- Build detection logic with time windows, thresholds, allowlists, suppressions, and severity.
- Correlate process identity with Pod UID, container/image digest, namespace, ServiceAccount, node, and network flow.
- Investigate along a timeline, preserve evidence, scope blast radius, and distinguish confirmed/suspected/unknown.
- Contain workloads/egress/identities under an approved process, avoiding evidence destruction or widespread disruption.
- Practice 8 safe labs using synthetic telemetry, read-only commands, and tabletop exercises; without running miners or simulating real intrusions.

**Scope:** Linux containers and Kubernetes are the primary examples; principles also apply to VMs, cloud workloads, and service meshes. Tool names, flow log schemas, and runtime events depend on the CNI, CRI, cloud provider, SIEM/EDR, and deployment version.

**Safety Rules:** Do not download/run miners, malware, scanners, or exploits to generate signals. Do not attempt to connect to other tenants, scan ports, access node/metadata/Secrets, perform lateral movement, or exhaust CPU/GPU. Use synthetic data, dummy endpoints, test policies, and authorized sandbox clusters. Commands in this lesson are read-only examples; run them only in the authorized context/namespace.

## 2. Threat Model: What Needs to Be Detected?

### 2.1. Assets and Boundaries

- Application data, customer records, databases, object storage, queues, and secrets.
- Kubernetes API server, etcd, kubelet, node OS, container runtime, and admission controllers.
- ServiceAccount tokens, cloud workload identities, CI/CD credentials, and registry credentials.
- East-west services, service mesh identities, DNS, ingress/egress gateways, and network policies.
- CPU/GPU, memory, storage, bandwidth, quotas, and cluster capacity.
- Image registries, signing/attestation services, logs, audit pipelines, and detection rules.

### 2.2. Threat Scenarios

| Scenario | Observable Signals | What Must Be Verified |
|---|---|---|
| App RCE or abused dependency | New process, new DNS/egress, unexpected child shell/tool | Process lineage, image, request/timeline, data access |
| Compromised credential | ServiceAccount/cloud identity calling APIs outside baseline | Actor, token audience/scope, API audit, source Pod |
| Workload discovery | Many connections to unused services/ports, increased DNS queries | Dependency map, policy, intended job behavior |
| Lateral movement | One Pod reaching multiple workloads or management endpoints | Flow direction, identity, allowed paths, auth results |
| Node/host reconnaissance | Connections to node services or metadata paths | CNI/host firewall, node audit, cloud logs |
| Unauthorized mining | Sustained CPU/GPU, egress to mining-like endpoints, unknown process | Workload purpose, image, binary provenance, pool/proxy evidence |
| Abuse of legitimate compute | Batch/ML job increasing resources outside schedule/owner | Job schedule, model/run ID, queue and quota |
| Egress data theft | Unusual upload volume/timing/destination | Proxy/DLP/storage audit, data classification |
| Persistence | Cron/job/sidecar/container changed outside change window | Kubernetes audit, GitOps drift, runtime file events |

An attacker may use legitimate protocols, and a legitimate workload may generate rare traffic. Therefore, detection must combine **identity + context + behavior + asset criticality**, rather than matching only an IP or port.

### 2.3. What This Lesson Does Not Assume

- Do not assume every new connection is malicious.
- Do not assume high CPU equals cryptomining.
- Do not assume Pods in different namespaces are network-isolated.
- Do not assume a NetworkPolicy is effective if the CNI does not support/enforce it.
- Do not assume TLS/SNI/DNS logs are always complete or always show the hostname.
- Do not assume missing telemetry means no activity occurred.
- Do not conclude the host/kernel is compromised solely because a Pod has an unfamiliar process.

## 3. Telemetry Model: Connecting Data into One Story

### 3.1. Primary Data Sources

| Source | Useful Fields | Questions Answered | Limitations |
|---|---|---|---|
| CNI/eBPF flow logs | src/dst IP, port, protocol, bytes, packets, verdict, time | Which Pod talked to which endpoint? | Needs IP→Pod UID mapping; visibility depends on CNI |
| Cloud VPC flow logs | src/dst, accept/reject, bytes, interface, time | Traffic across cloud network paths? | May be aggregated/sampled, lacks process identity |
| DNS resolver logs | query name/type, response, client, rcode | Which domains did the workload look up? | Cache, DoH, encrypted DNS, shared resolver |
| Egress proxy | principal, host, method, bytes, status, policy | Where did the workload send requests? | Proxy bypass or limited TLS visibility |
| Service mesh telemetry | source/destination workload identity, service, status, latency | East-west traffic by service identity? | Sidecar/ambient mode, sampling, and config affect visibility |
| Kubernetes audit | user, verb, resource, namespace, subresource, response | Who created a Pod, ran exec, or performed token/API actions? | Does not record every packet/process |
| Runtime/EDR events | process, parent, executable, UID, capabilities, file events | Which process initiated the connection? | Agent coverage, overhead, node visibility |
| Container/Pod status | image, imageID, restart, node, SA, container ID | Workload identity and lifecycle? | Does not contain full network behavior |
| Metrics | CPU, GPU, memory, network, filesystem, throttling | Are resources deviating from baseline? | Metrics are usually aggregated, do not explain root cause |
| Cloud IAM/audit | principal, API, resource, result, region | Which cloud APIs did the identity access? | May not map directly to a Pod if identity is shared |
| Registry/CI provenance | digest, signer, build workflow, deploy record | Does the artifact match an approved release? | Does not show what the runtime process is doing |

### 3.2. Normalized Event Record

Normalize at least the following minimum fields:

```json
{
  "timestamp": "2026-12-14T03:00:00Z",
  "cluster": "prod-example",
  "namespace": "payments",
  "pod": "payments-api-7d9f",
  "pod_uid": "synthetic-pod-uid",
  "container": "api",
  "container_id": "runtime://synthetic-id",
  "node": "worker-pool-a-03",
  "service_account": "payments-runtime",
  "image_digest": "sha256:synthetic-digest",
  "process": {
    "pid": 418,
    "executable": "/app/server",
    "parent": "/usr/bin/container-entrypoint",
    "uid": 10001
  },
  "network": {
    "direction": "egress",
    "destination_ip": "203.0.113.40",
    "destination_port": 443,
    "protocol": "TCP",
    "bytes_out": 12000,
    "bytes_in": 8500,
    "verdict": "allowed"
  },
  "dns_name": "api.partner.example",
  "sensor": "synthetic-flow"
}
```

This is an illustrative schema using TEST-NET addresses and synthetic data. Production requires defining UTC timestamps, schema versions, source sensors, sampling, data retention, tenant/privacy scope, and how to map IPs/container IDs to Pod UIDs at event time.

### 3.3. Entity Resolution Matters More Than an IP

Pod IPs can be reused; container restarts can create new container IDs; Pods can be rescheduled to different nodes. To avoid misattribution:

- Use **Pod UID**, not just Pod name.
- Record namespace, cluster, and node alongside the timestamp.
- Map container IDs to runtime events and the process tree.
- Store ServiceAccount, workload owner (Deployment/Job/DaemonSet), and image digest.
- Record source/destination identity in the service mesh when available.
- Do not treat a private IP as a trusted identity.
- Retain IP assignment/IPAM history long enough to reconcile historical events.

### 3.4. Time and Synchronization

Flow logs, DNS, audit, and runtime sensors may arrive at the SIEM late or with clock skew. Standardize on UTC, retain both event time and ingest time, and monitor clock drift, watermarks/late events, and correlation windows. A late-arriving event does not mean the activity occurred after the alert.

## 4. Behavioral Baselines: "Normal" Must Have Context

### 4.1. Multi-Dimensional Baselines

A baseline is not a single cluster-wide IP list. Build it along:

- Workload/service and owner.
- Namespace/tenant/environment.
- ServiceAccount or cloud principal.
- Container image digest and version/release.
- Node pool/runtime class.
- Destination service/domain/ASN/region per policy.
- Port/protocol, direction, and traffic volume.
- Time-of-day, weekday, batch schedule, deployment windows.
- CPU/GPU/memory/network usage and concurrency.
- Job type, queue, request volume, model/run ID.

### 4.2. Baselines Must Not Blindly "Learn" Everything

If an attacker is already present during the training period, an adaptive baseline can learn malicious behavior as normal. Ways to reduce this risk:

1. Start from the dependency inventory and approved architecture.
2. Use reviewed historical telemetry, excluding incident windows.
3. Separate baselines by release/rollout; do not mix versions with different behavior.
4. Require a minimum observation window and confidence score.
5. Do not auto-allow a destination merely because traffic appeared a few times.
6. Maintain separate deny policies/allowlists for sensitive paths.
7. Require an owner, change ticket, and audit for rebaselining.

### 4.3. Baseline Examples for Three Workloads

| Workload | Assumed Normal Behavior | Behavior Requiring Review |
|---|---|---|
| payments-api | Ingress via gateway; egress to payments-db and approved payment provider | DNS query to new domain; egress to node/metadata; many east-west connections |
| image-worker | Pulls from queue; reads object storage; uploads results to approved bucket | Connections to unrelated databases; long-lived outbound stream to unknown host |
| nightly-report | Scheduled batch; high CPU during 02:00–03:00 window | High CPU all day off-schedule; ServiceAccount calling Kubernetes API; new binary in writable path |

This table is hypothetical. Production baselines must come from owners, architecture, release docs, and sufficiently long observation.

## 5. Network Connections: Concepts to Distinguish

### 5.1. Ingress, Egress, and East-West

- **Ingress:** traffic entering the workload from a client/gateway/peer.
- **Egress:** traffic leaving the workload toward a service, proxy, DNS, the Internet, or cloud APIs.
- **North-south:** traffic between the internal environment and outside (concept depends on the network diagram).
- **East-west:** traffic between workloads/services inside the environment.
- **Node-local:** traffic to node services/host endpoints.
- **Control-plane:** traffic to Kubernetes API, cloud APIs, management services.

A workload might have no Internet egress yet still move laterally through east-west services or the Kubernetes API. Detection must monitor each zone.

### 5.2. Flow Fields and Interpretation

| Field | Meaning | Pitfall |
|---|---|---|
| 5-tuple (src/dst IP, src/dst port, protocol) | Network connection | Does not identify process/identity |
| Direction | Ingress/egress | Must be determined from the workload perspective |
| Bytes/packets | Volume | Does not tell what content was exfiltrated |
| Start/end/duration | Timing | Sampling can distort duration |
| TCP flags/state | Handshake/termination clues | Does not replace packet capture/endpoint state |
| Verdict | Allowed/denied | Deny logs may be sampled |
| NAT/translated address | Address after/before NAT | Mapping requires timestamp |
| Interface/zone | Network location | Cloud/provider-specific |
| Workload labels | Pod/namespace/service | Labels can change; store identity snapshot |
| Sensor confidence | Source reliability | Need to know coverage and failure state |

### 5.3. New Connections Can Be Legitimate

A rollout may add a telemetry exporter, external API, certificate authority, object store, or service discovery target. Before closing an alert, cross-check the change ticket, release, dependency owner, and destination identity. A legitimate domain can also suffer DNS takeover or account compromise; "already allowed" does not exempt it from investigation.

### 5.4. Denied Connections Are Still Signals

A workload repeatedly attempting destinations blocked by NetworkPolicy may just be misconfigured, or it may be discovery or an abused credentialed process. Track denied flows by source Pod UID, destination class, attempt rate, and process context. Do not disable NetworkPolicy "to see if the app needs it."

## 6. DNS Telemetry and Unusual Domain Detection

### 6.1. DNS Is a Discovery/Egress Signal

DNS queries can reveal a workload searching for new services, rare domains, unusual subdomain spikes, or off-allowlist domains. Useful signals:

- New domain for the workload/namespace/ServiceAccount.
- Sudden spike in NXDOMAIN rate.
- Many queries to subdomains not in the service inventory.
- Query rate or name length deviating from baseline.
- DNS responses pointing to IPs/regions/ASNs outside expected destinations.
- A Pod querying service names belonging to another namespace/team.
- Repeated queries to domains with bad reputation from verified threat intel.

### 6.2. DNS Does Not Show Every Connection

- Resolver caching can cause flows without accompanying new queries.
- DoH/DoT can eliminate visibility in resolver logs if policy does not control it.
- An application may use hardcoded IPs.
- A shared node resolver can obscure client mapping.
- A DNS query may succeed without the application connecting.
- A domain may legitimately return multiple IPs/CDNs/geo responses.

### 6.3. Safe Detection Logic

```text
IF workload queries a new external domain
AND domain is not in approved dependency inventory
AND query volume or follow-up connection exceeds baseline
THEN create an investigation signal

IF DNS NXDOMAIN ratio rises sharply for one Pod UID
AND the same workload creates many distinct queries
THEN raise discovery/misconfiguration suspicion

Do not classify a domain as malicious from novelty alone.
```

### 6.4. Checking Domains by Owner

Threat-intel feeds can be wrong or stale. Record source, confidence, last-updated, domain age/reputation, and evidence. A new domain deployed by a business partner requires owner confirmation; a compromised domain may still have a normal reputation.

## 7. TLS, SNI, Certificates, and Observation Limits

### 7.1. TLS Protects Content While Leaving Metadata

In many architectures, flow logs still show IP/port/duration/bytes, and proxies or service meshes can log identity/host/status. SNI may be observable in some TLS handshakes but can be hidden or altered depending on TLS version/Encrypted ClientHello; certificate subject/SAN does not always reflect a reliable business owner.

### 7.2. Do Not Decrypt TLS by Default for Monitoring

TLS interception impacts privacy, legal obligations, certificate pinning, application behavior, and secrets. Prioritize telemetry at the client/proxy/service mesh, workload identity, destination metadata, and egress policy. If an organization performs authorized TLS inspection, it must have legal/security approval, scope, retention, and access controls.

### 7.3. Notable Signals

- Workload starts using an unexpected certificate chain/issuer.
- TLS handshake failures increase after a rollout.
- Destination IP/port changes while service identity is unclear.
- One Pod creates many TLS sessions to endpoints outside the dependency map.
- mTLS identity does not match the ServiceAccount/workload identity.
- Expired certificate or chain change outside a maintenance window.

Do not conclude "unusual TLS = exfiltration." Check certificate rotation, service mesh config, egress proxy, and provider/CDN changes first.

## 8. Egress Monitoring: Knowing Whom a Workload Can Talk To

### 8.1. Egress Inventory

A service should have an owner-backed egress list:

| Destination Class | Example | Policy |
|---|---|---|
| Internal database | payments-db | Authorized workloads only, specific ports |
| Internal API | inventory-service | Service identity/auth |
| DNS | cluster resolver | Managed resolvers only |
| Telemetry | approved collector | Narrow egress, TLS/auth |
| Registry | approved OCI registry | Pull/push by identity |
| Cloud API | object storage/KMS | Narrowly scoped workload identity |
| External partner | payment provider | Domain/API owner, TLS and change process |
| General Internet | arbitrary hosts | Deny by default for sensitive workloads or via controlled proxy |

### 8.2. Why Egress Matters

An attacker inside a workload can use existing permissions to call APIs, download additional components, exfiltrate data, or conduct remote command and control. If egress is unrestricted, the network boundary does not help limit blast radius. However, an egress allowlist must be sufficient for the application to function and requires a controlled process for adding dependencies.

### 8.3. Combining Three Sources

1. **CNI/cloud flow:** identifies IP/port/bytes/verdict.
2. **DNS/proxy:** identifies domain/host and request metadata.
3. **Runtime/process:** identifies the process and parent creating the socket.

When one source is missing, lower confidence and record the gap. For example, a flow log shows a Pod IP reaching an unfamiliar IP, but process identity is missing because the runtime sensor is not deployed; this is an investigable signal, not sufficient to conclude which binary performed it.

### 8.4. Egress Investigation Table

| Observation | Hypothesis | Additional Evidence Needed |
|---|---|---|
| New destination, large outbound bytes | Data transfer or new partner API | Proxy request, data owner, change ticket |
| Long-lived connection, steady traffic | Streaming/telemetry or command channel | Process, domain reputation, app owner |
| Many internal ports/destinations | Discovery or service mesh misconfig | Denied flows, process tree, service map |
| Repeated DNS queries and high NXDOMAIN | Misconfiguration/discovery | Query names, release change, client identity |
| Egress to cloud metadata range | Workload config or credential access attempt | Provider metadata logs, node/Pod route |
| Many denied outbound attempts | App retry or probing | Retry logic, process, policy and destination |

## 9. East-West Traffic and Lateral Movement Detection

### 9.1. Lateral Movement in Containers/Kubernetes

Lateral movement occurs when an actor with a foothold in a workload/identity attempts to reach other assets within the same environment or trust domain. In Kubernetes, targets may include:
- Services/Pods of another team.
- Databases, queues, object stores, or internal admin APIs.
- Kubernetes API server, kubelet, or node-local services.
- Cloud metadata/API, KMS, secret managers.
- Registries, CI runners, GitOps controllers, and observability endpoints.
- Shared volumes, caches, or management networks.

Not every east-west call is lateral movement. An API gateway calling a downstream service, a worker reading a queue, or a sidecar sending telemetry is legitimate behavior if approved in the architecture.

### 9.2. Network Signals

- A Pod starts connecting to multiple services/ports never present in the dependency map.
- A workload calls endpoints in an unusual sequence/cadence, especially with denied flows.
- Multiple different Pods simultaneously create anomalous connections to a sensitive target.
- A ServiceAccount/namespace newly starts calling services belonging to another tenant.
- Direct connections to node IPs/host services not in the design.
- Sharp increase in connection attempts, short-lived connections, or fan-out.
- Source workload has no business dependency yet exchanges significant data with the target.
- A workload newly opens a listener or starts receiving inbound traffic outside its service declaration.

### 9.3. East-West Diagram to Monitor

```mermaid
flowchart LR
    GW["API Gateway"] --> API["payments-api"]
    API --> DB["payments-db"]
    API --> PSP["approved payment provider"]
    QUEUE["message queue"] --> WORKER["image-worker"]
    WORKER --> OBJ["object storage"]
    MON["telemetry collector"] <-->|"approved telemetry"| API
    API -.->|"unexpected flow"| ADMIN["internal admin endpoint"]
    WORKER -.->|"unexpected flow"| KUBE["Kubernetes API"]
    API -.->|"unexpected flow"| OTHER["other tenant service"]
```

Dashed lines represent **signals to investigate**, not proof of attack on their own.

### 9.4. Dependency Maps Must Have Owners

For every service edge, record source workload, destination service, protocol/port, purpose, owner, environment, authentication method, approval/change ID, and review date. If an edge is no longer used, remove the policy after confirmation; if a new edge needs opening, require an owner and change review rather than auto-allowing because traffic was observed.

## 10. Detecting Discovery, Scanning, and Service Enumeration

### 10.1. Notable Patterns

A normal workload typically has a relatively stable set of destinations aligned with its function. Discovery may manifest as:
- Many new destination IPs/ports within a short window.
- Many denied connections to different services.
- DNS queries for many unrelated service names/namespaces.
- Connection attempts with high fan-out or unusual ordering.
- A process that is not a service discovery agent starting to create a large number of outbound sockets.
- Traffic from a user-facing workload to node/control-plane endpoints.

### 10.2. Distinguishing from Legitimate Activity

Many legitimate activities generate fan-out: service mesh health checks, Kubernetes probes, autoscalers, monitoring, backups, approved inventory scanners, deployment rollouts, and distributed batch jobs. Detection must exclude based on **identity, owner, schedule, and approved scope**, rather than allowlisting solely by source IP.

### 10.3. Illustrative Detection Logic

```text
For each Pod UID and 5-minute window:
  count distinct destination services
  count distinct destination ports
  count denied connections
  compare with workload baseline and approved dependency map

Raise an investigation signal when:
  fanout is materially above the workload baseline
  AND destinations are not approved
  AND the actor is not an authorized scanner/monitor

Increase severity if:
  targets include control-plane, node, secret, registry, or other-tenant assets
  OR runtime process lineage is unexpected
```

Do not use a single fixed threshold across all namespaces. An ingress controller has different fan-out than a cron worker.

## 11. Kubernetes API Activity and Anomalous Identity

### 11.1. API Calls Are Lateral Movement Telemetry

An attacker may not need a kernel escape if the workload identity already has broad API permissions. Behaviors to monitor:

- ServiceAccount calling verbs/resources outside its expected role.
- Workload reading/listing many Pods/Secrets/Namespaces outside its scope.
- Creating or modifying Pods/Jobs/DaemonSets/RoleBindings.
- Calling sensitive subresources such as `pods/exec`, `pods/attach`, `pods/portforward`, or `pods/ephemeralcontainers`.
- Token requests/audience/identity changes outside approved flows.
- Requests from a namespace or node inconsistent with the ServiceAccount.
- Modifying Namespace labels, admission policies, webhook configs, RuntimeClass, or Node labels.
- A principal using the API at a never-before-seen hour, cluster, or source network.

### 11.2. Do Not Equate API Audit with Network Logs

Network flows may only show a Pod connecting to the API server IP/port. Kubernetes audit can reveal user/verb/resource/namespace/subresource and response. Runtime/process telemetry can show which process initiated the connection. Combining all three increases confidence.

### 11.3. Audit Fields Table

| Field | Meaning |
|---|---|
| `user.username` | Authenticated User/ServiceAccount identity |
| `user.groups` | Identity groups |
| `verb` | get/list/watch/create/update/patch/delete/... |
| `objectRef.resource` | Accessed resource |
| `objectRef.namespace` | Namespace scope |
| `objectRef.subresource` | E.g., exec/attach/ephemeralcontainers |
| `sourceIPs` | Source per API server audit |
| `requestURI` | API path; must sanitize if sensitive data is present |
| `responseStatus.code` | Request result |
| `userAgent` | Client metadata, not a trustworthy identity alone |
| `auditID` | Correlation identifier |

### 11.4. Detection Ideas

- A ServiceAccount not permitted to read Secrets generates `list secrets`: high severity, check role and audit.
- An app SA that normally calls only one API starts calling `create pods` or `create rolebindings`: high severity.
- An actor adds an ephemeral debug container outside an incident/change ticket: investigate.
- A Pod frequently calls the Kubernetes API despite `automountServiceAccountToken: false` being expected: check identity/credential path.
- Repeated denied API requests are also signals; denied does not mean the actor succeeded.

**Note:** Do not log or export Secret contents, bearer tokens, or private keys into SIEM/tickets. Audit policies must balance forensic value with privacy/data minimization.

## 12. Process Lineage and Runtime Events

### 12.1. Network Events Need Process Attribution

A flow log with only a Pod IP may not distinguish an app server, sidecar, debug shell, or new process. A runtime sensor can provide:
- PID and parent PID/process lineage.
- Executable path, inode/hash/signature when available.
- UID/GID, capabilities, namespaces, and container ID.
- Exec event/time, cwd, and command metadata per privacy policy.
- File create/rename/permission changes in sensitive paths.
- Socket open/connect/listen/accept events.
- Process exit, restart, signal, and cgroup/container mapping.

### 12.2. Anomalous Process Signals

- An app container expected to run only one binary spawns a shell/interpreter or package tool not part of the image design.
- Process executable runs from a writable temporary path or unexpected volume.
- Parent process chain does not match the entrypoint/worker architecture.
- Process UID/capability differs from policy.
- Process opens listeners or network sockets not belonging to the app.
- A sidecar starts spawning child processes outside its behavior contract.
- Process stays alive long after a Job completes or reappears after restart.
- Binary hash/path does not match the image/approved package inventory.

A shell in a container can be legitimate operational activity if there is an approved debug session; an unfamiliar process can be a legitimate plugin. Cross-check audit actor, ticket, image digest, release notes, and owner.

### 12.3. Avoid Excessive Command-Line Collection

Command-line arguments can contain PII, URLs with tokens, credentials, or customer data. Select only needed fields, redact at the sensor/collector, enforce strict RBAC, and apply appropriate retention. Do not enable process memory dumps or raw environment variable reads by default for investigation.

## 13. Node, Host, and Container Runtime Signals

### 13.1. Node-Level Signals

- Kubelet/containerd/CRI-O restarts or configuration drift.
- Node CPU/memory/disk/network rising above baseline.
- New process/daemon running outside approved package/service inventory.
- Changes to kernel modules, BPF programs, sysctl, or host firewall outside a change window.
- Unexpected listening ports on the node.
- Anomalous container runtime socket access.
- Unusual activity from kubelet certificate/identity or node cloud role.
- Spikes in kernel audit/LSM denials or host intrusion alerts.

### 13.2. Distinguishing Node Agents from Tenant Workloads

CNI, CSI, logging, monitoring, service mesh, and security agents may require host-level access. Identify approved DaemonSets/host services, image digests, signers, owners, node scopes, and update windows. Do not grant tenant workloads host privileges just because platform agents need them.

### 13.3. Node Telemetry Can Have Gaps

If a sensor runs inside a container on a compromised node, an attacker may attempt to blind the sensor or alter log paths. For high assurance, consider node/host-based telemetry, remote write, tamper detection, and provider audits. Document coverage explicitly: which nodes have the agent, which version, and which events are sampled/dropped.

## 14. Detecting Unauthorized Cryptomining

### 14.1. Why Cryptomining Appears in Container Environments

Compromised workloads can have their CPU/GPU abused to perform work unrelated to business purposes. Attackers may exploit free resources, weak quotas, altered images, or jobs/plugins allowed to execute arbitrary code. Indicators are typically a **combination of resource + process + network + identity**, not a single metric.

### 14.2. Resource Signal Group

- High, sustained CPU utilization compared to workload baseline.
- GPU utilization/compute engine usage appearing in workloads not registered for GPU.
- Changes in CPU throttling, run queue, load average, or node pressure.
- Memory/cache/network usage differing from known batch schedules.
- Pod exceeding quota or spawning unusually many replicas/jobs.
- Resource spikes during hours/namespaces with no corresponding workload schedule.

### 14.3. Process and Image Signal Group

- New executable/process not in the image inventory or workload manifest.
- Process running in a container without a business need for compute-intensive tasks.
- File/binary appearing in writable paths or volumes post-runtime.
- Image digest/release provenance changing outside a rollout.
- A Pod spawning multiple child processes or CPU-bound processes inconsistent with the job.
- New sidecar/init container or debug container appearing without approval.

Do not rely on process names to conclude; names can be spoofed, binaries can be renamed, and some legitimate applications also consume high CPU/GPU.

### 14.4. Network Signal Group

- Long-lived outbound connections to endpoints absent from the dependency inventory.
- Egress to new domains/IPs/ASNs, unapproved proxies, or relays.
- Repetitive traffic patterns, steady small byte exchanges, or connection durations inconsistent with the app.
- DNS queries to domains with bad reputation per trusted threat intel.
- Workload using ports/protocols outside the application design.
- Repeated denied egress after the workload begins consuming abnormal CPU/GPU.

A mining-like endpoint reputation is only an indicator. Check DNS history, TLS/proxy metadata, process identity, image provenance, and workload owner.

### 14.5. Legitimate Compute vs. False Positives

Legitimate workloads can consume heavy compute:
- ML training/inference, video encoding, image processing.
- Cryptographic services, compression, scientific computing.
- Batch analytics, compilation, simulation, and data transformation.
- Approved GPU device plugin tests and benchmarks.
- Scheduled jobs with hourly resource peaks.

Distinguish using **service purpose, job ID, model/run ID, owner, approved schedule, resource requests, node/GPU allocation, and release**. Do not auto-kill an ML job merely because GPU utilization is high.

### 14.6. Combining Signals

```text
Potential unauthorized mining:
  sustained CPU/GPU above service baseline
  AND process/image provenance is unexpected
  AND outbound destination or DNS is unusual
  AND no approved batch/ML/compute job explains the behavior

Raise severity based on:
  sensitive data/namespace criticality
  resource impact and number of affected nodes
  confirmed unauthorized binary/identity
  egress and lateral movement evidence

CPU/GPU alone = capacity/performance alert, not compromise verdict.
```

### 14.7. Do Not Hunt by Running Miners Yourself

Do not download miners or connect to mining pools to reproduce signals. Use synthetic metrics, test events, or lab data. When detectors must be tested on real systems, use an approved simulation framework authorized by SOC/platform, never running actual cryptomining code.

## 15. Detection Engineering: From Signals to Actionable Alerts

### 15.1. What Makes a Good Detection?

- **Scope:** clear cluster/namespace/workload/identity/host.
- **Signal:** specific data fields and source sensors.
- **Baseline:** compared against workload class and time window.
- **Threshold:** reasoned and calibrated using historical data.
- **Correlation:** enriched with process/image/identity/asset context.
- **Severity:** based on criticality, confidence, and potential impact.
- **False positives:** allowlists with owner, expiry, and audit.
- **Response:** clear playbook, no destructive automation unless approved.
- **Test:** positive/negative fixtures, version, and review cadence.

### 15.2. Detection Confidence Differs from Severity

- **Confidence:** degree of certainty that the event is interpreted accurately.
- **Severity:** impact level if the hypothesis is true.
- **Priority:** handling urgency combining confidence, severity, asset criticality, and blast radius.

A low-confidence event in a namespace containing sensitive data still requires prompt triage, but should not be labeled "confirmed intrusion." A high-confidence alert about an approved scanner may carry low severity.

### 15.3. Example Detection Rule — Egress Novelty

```text
RULE: workload-new-egress

SCOPE:
  one cluster + namespace + Pod UID

SIGNAL:
  outbound flow to a destination not in approved dependency inventory

CONTEXT:
  DNS/proxy destination is new for this workload
  OR denied-flow attempts exceed workload baseline
  OR process identity is unexpected

SUPPRESS:
  approved rollout window with matching change ID
  approved scanner/monitor identity and exact scope

OUTPUT:
  workload identity, destination, bytes, process (if available),
  first_seen, baseline comparison, sensor coverage, confidence
```

### 15.4. Example Detection Rule — Lateral Movement Suspicion

```text
RULE: east-west-fanout-anomaly

WINDOW: 5 minutes per Pod UID

FEATURES:
  distinct internal destination services
  distinct destination ports
  denied connection attempts
  new target namespaces / sensitive service class
  unexpected process lineage

TRIGGER:
  multiple features exceed service-specific baseline
  AND targets are not in approved dependency map

BOOST:
  Kubernetes API activity or node/metadata target
  confirmed unapproved ServiceAccount usage

OUTPUT:
  source Pod UID, SA, owner, destinations, API audit links,
  process evidence, allowed/denied split, confidence
```

### 15.5. Example Detection Rule — Mining Suspicion

```text
RULE: compute-abuse-candidate

WINDOW: sustained 15 minutes, adjusted by workload class

FEATURES:
  CPU/GPU above approved profile
  unknown process or image/runtime drift
  new long-lived outbound destination
  no approved job/model/run ID or schedule

TRIGGER:
  resource anomaly AND at least one independent behavior signal

DO NOT TRIGGER solely on:
  CPU/GPU high
  one rare DNS query
  a single external connection
```

The intervals/thresholds above are illustrative examples for rule authoring; calibrate them according to workload, sampling, batch schedule, and alert latency requirements.

## 16. Correlation and Timeline Construction

### 16.1. Sample Evidence Chain

```text
10:02:11Z  Pod UID P-123 starts new child process
10:02:18Z  Process PID 418 opens outbound TCP connection
10:02:19Z  DNS log resolves a previously unseen domain
10:02:22Z  Proxy records sustained upload to external destination
10:03:01Z  Same ServiceAccount performs unexpected API list request
10:04:10Z  CPU rises above workload baseline
10:06:00Z  Node runtime sensor reports new executable in writable path
```

This is synthetic data, not an attack sequence to execute. Such a timeline raises confidence because multiple independent sensors support the hypothesis. You still must check deployment changes, job owner, approved integrations, process image, and audit identity.

### 16.2. Join Keys

- UTC event time + ingest time.
- Cluster, namespace, Pod UID, node.
- Container ID, image digest, process PID/parent PID.
- ServiceAccount, cloud principal, workload owner.
- Source/destination IP/port/protocol, DNS name, proxy host.
- Kubernetes auditID/request identity.
- Release/change ticket, Job ID, incident ID.

### 16.3. Correlation Traps

- Identical Pod name after recreation, but different UID.
- Pod IP reused after Pod deletion.
- NAT/proxy changing flow source to node/proxy IP.
- Shared ServiceAccount giving multiple workloads the same identity.
- DNS cache or DoH causing missing query events.
- Sensor sampling distorting bytes/duration relative to reality.
- Skew between event time and ingest time.
- Process PID reused after exit.
- Sidecar/proxy initiating connections on behalf of the app process.
- Autoscalers/monitoring generating normal fan-out.

### 16.4. Recording Confidence Levels

Reports should separate:
- **Observed:** what sensors directly recorded.
- **Inferred:** conclusions deduced from multiple events.
- **Hypothesis:** explanation currently under verification.
- **Unknown:** sensor/permission/time gaps not yet verified.

Do not turn "unfamiliar process" into "malware," "outbound bytes" into "confirmed data exfiltration," or "Pod API request" into "cluster admin compromise" if evidence is insufficient.

## 17. Designing Telemetry Pipelines for Kubernetes and Container Runtimes

### 17.1. Reference Architecture

```mermaid
flowchart LR
    NODE["Nodes: CNI/eBPF/CRI/runtime sensors"] --> COLLECT["Node-local collectors"]
    K8S["Kubernetes API audit/status"] --> COLLECTOR["Control-plane collector"]
    DNS["DNS / egress proxy / service mesh"] --> COLLECT
    CLOUD["Cloud flow / IAM audit"] --> COLLECTOR
    COLLECT --> BUS["Authenticated event pipeline"]
    COLLECTOR --> BUS
    BUS --> NORM["Normalize, enrich, deduplicate"]
    NORM --> STORE["Hot search + retention archive"]
    NORM --> DETECT["Rules / baselines / correlation"]
    DETECT --> ALERT["Alert queue / case management"]
    ALERT --> SOC["SRE / SOC / workload owner"]
    SOC --> RESP["Approved containment and recovery"]
```

### 17.2. Collectors and Event Pipeline

- Agents on nodes require integrity protection, signed images, least privilege, and an update/rollback process.
- Agents/DaemonSets may require host visibility; grant only the host mounts/capabilities needed for the job, and do not share sockets with tenants.
- Collectors authenticate producers, distinguish cluster/node identity, and prevent spoofing of event metadata.
- Pipeline uses TLS/mTLS or equivalent authentication; restrict who can publish events.
- Normalize schema version, UTC timestamps, event source, and sensor coverage.
- Deduplicate/reconcile sampled events while retaining raw evidence per retention policy.
- Queues/buffers must have backpressure, disk limits, encryption, retry, and dead-letter handling.
- SIEM/indexing access follows RBAC; do not grant every developer access to all network/process logs.
- Remote/immutable storage for critical audit logs when required by the threat model.
- Monitor collector health, dropped events, sampling, clock drift, and pipeline latency.

### 17.3. Node-Local vs. Remote Collection

Node-local collection can enrich events with Pod/container metadata faster, but carries risk if the node is compromised or the agent is disabled. Remote collection separates storage and investigation privileges from the node, but requires securing transport/identity and may lose context. Combine both: collect near the source, authenticate, stream to an independent system, and monitor for sensor tampering.

### 17.4. Retention and Cost

Retaining raw data at high granularity is expensive and may contain sensitive metadata. Tier it:
- High-value security/audit events: longer retention per policy.
- Flow summaries: aggregation/retention appropriate for investigation.
- DNS/proxy/process events: constrained by data classification and privacy.
- Metrics: downsampling after the detailed retention window.
- Incident evidence: separate legal hold/retention per case.
- Sampling must be explicitly documented; never claim full visibility when only sampled flows are stored.

## 18. Selecting Sensors: eBPF, CNI, Service Mesh, EDR, and Audit

### 18.1. CNI/eBPF Flow Visibility

CNIs can record flows by Pod/namespace/identity, verdict, and byte counts; some implementations use eBPF to observe/enforce in the kernel. Advantages include network context close to the workload and visibility into allowed/denied flows. Limitations include kernel support, CNI version, node coverage, sampling, NAT mapping, encryption, and host-level agent privileges.

Do not enable an eBPF program outside the platform change process; eBPF can impact the kernel/network and requires high privileges.

### 18.2. Service Mesh Telemetry

Service meshes can add source/destination workload identity, mTLS status, HTTP/gRPC metadata, status codes, and latency. However:
- Sidecar/ambient components may generate their own traffic.
- Off-mesh traffic or bypass paths may not be observed as expected.
- TLS passthrough/encrypted traffic limits HTTP visibility.
- Proxy version/config changes can create false positives.
- Mesh identity does not replace Kubernetes API audit or process identity.

### 18.3. Runtime/EDR Telemetry

Runtime sensors observe process/file/socket/capabilities per node/container. This is a critical source for knowing which process generated network behavior. However, you must verify:
- Coverage across nodes, runtimes, and kernels.
- Agent privileges and tamper resistance.
- Process/container identity mapping.
- Event loss/rate limits/overhead.
- Data redaction and privacy.
- False-positive handling and version updates.

### 18.4. Kubernetes Audit and Cloud Logs

Audit reveals API actor/verb/resource/result; cloud logs reveal identities calling storage/network/KMS APIs. Together, these help detect lateral movement via the management plane, even when network traffic travels over legitimate HTTPS. Limitations are that audit policies may not record every event or may sanitize/truncate; cloud principals may be shared if workload identities are not separated.

### 18.5. Sensor Coverage Matrix

| Signal | Flow/CNI | DNS/Proxy | Mesh | Runtime/EDR | K8s Audit | Cloud Audit |
|---|---:|---:|---:|---:|---:|---:|
| Egress destination | Strong | Strong | Yes | Has process context | Weak | Partial |
| DNS novelty | Indirect | Strong | Indirect | Possible | No | No |
| Process creating socket | Limited | No | Workload identity | Strong | No | No |
| Lateral service fan-out | Strong | Yes | Strong | Yes | Partial | Partial |
| API misuse | No | No | No | Partial | Strong | Partial |
| Cloud data access | Flow-level | Proxy-level | No | Process context | No | Strong |
| Crypto mining | Resource/flow clues | Domain clues | Partial | Process/CPU/GPU | Job identity | Cost/compute events |

No single sensor covers the entire threat model; strong detection typically combines at least two independent sources.

## 19. Detecting Resource Anomalies and Quota Abuse

### 19.1. Resource Metrics by Workload

Monitor:
- CPU usage, throttling, throttled periods, run queue/load.
- Memory working set/RSS, OOM kills, page faults.
- GPU utilization/memory/compute processes when supported by the platform.
- Network bytes/packets, connection count, and retransmissions.
- Filesystem write/read, ephemeral storage, inode usage.
- Pod restarts, replicas, Jobs, pending queues, scheduling latency.
- Node allocatable pressure and per-namespace quotas.

### 19.2. Purpose-Driven Baselines

A compiler/build runner having high CPU for a few minutes is normal; a payments API holding 95% CPU continuously during low traffic warrants review. ML training has high GPU utilization, but it must tie to an approved model/run ID, namespace, job owner, and schedule. Detection must understand **resource requests/limits and workload contracts**, not just percentage thresholds.

### 19.3. Spikes vs. Sustained Usage

Use a combination of:
- **Absolute threshold:** exceeding node-protection bounds.
- **Relative threshold:** multiplying above the workload baseline.
- **Duration:** sustained long enough to filter transient spikes.
- **Rate of change:** sharp jump after deploy or process start.
- **Peer comparison:** divergence from workloads in the same class.
- **Business context:** traffic, queue depth, schedule, model/run ID.
- **Independent signals:** process/egress/image/API behavior.

### 19.4. Resource Exhaustion Signals That Are Not Mining

High CPU/GPU can stem from memory leaks, infinite loops, traffic spikes, bad queries, retry storms, or legitimate batch jobs. Use neutral alert names like `compute-abuse-candidate`/`resource-anomaly` before mining evidence exists; classify the incident after triage.

## 20. Maintainable Detection Rules and Query Design

### 20.1. Do Not Hard-Code a Single Cluster-Wide Threshold

Rules must be scoped by workload class, namespace, job type, and time window. For example, 20 internal destinations may be normal for a service mesh gateway but anomalous for a payments API Pod that only calls two downstream services.

### 20.2. Pseudocode Query Example — New Egress

```sql
-- PSEUDOCODE, field/table names depend on SIEM/data lake.
SELECT
  cluster, namespace, pod_uid, service_account,
  destination_domain, destination_ip, destination_port,
  COUNT(*) AS connection_count,
  SUM(bytes_out) AS bytes_out,
  MIN(event_time) AS first_seen,
  MAX(event_time) AS last_seen
FROM network_events
WHERE direction = 'egress'
  AND event_time >= NOW() - INTERVAL '15 minutes'
  AND approved_dependency = FALSE
GROUP BY
  cluster, namespace, pod_uid, service_account,
  destination_domain, destination_ip, destination_port
HAVING COUNT(*) >= workload_specific_threshold;
```

Table and syntax are illustrative; production requires parameterization, time zones, late events, sampling, NAT mapping, and workload-specific thresholds.

### 20.3. Pseudocode Query Example — API Identity

```sql
-- PSEUDOCODE.
SELECT
  cluster, user_name, namespace, verb, resource, subresource,
  COUNT(*) AS request_count,
  COUNT_IF(response_code >= 400) AS denied_or_failed
FROM kubernetes_audit
WHERE event_time >= NOW() - INTERVAL '10 minutes'
  AND (
    resource IN ('secrets', 'roles', 'rolebindings', 'nodes')
    OR subresource IN ('exec', 'attach', 'portforward', 'ephemeralcontainers')
    OR verb IN ('create', 'patch', 'update', 'delete')
  )
GROUP BY cluster, user_name, namespace, verb, resource, subresource;
```

Not every event in this set is malicious; correlate with RBAC grants, workload purpose, approved automation identities, and change tickets.

### 20.4. Pseudocode Query Example — Compute Anomaly

```text
For each workload class:
  baseline_cpu = rolling_median(cpu_usage, healthy_period)
  baseline_gpu = rolling_median(gpu_usage, healthy_period)

  flag_resource_anomaly when:
    cpu_usage > class_threshold
    OR gpu_usage > class_threshold
    for sustained_window

  elevate only when independent signals exist:
    unknown process / image drift / new egress / missing job owner
```

### 20.5. Rule Lifecycle

- Version control rules + test fixtures.
- Review by SOC, SRE, and service owner.
- Unit tests for positive/negative and regression cases.
- Canary/observe mode before enforcement.
- Tuning with ticket/owner/expiry; no indefinite allowlists.
- Measure precision, recall proxy, false-positive rate, time-to-detect.
- Re-evaluate after Kubernetes/CNI/runtime/mesh upgrades.
- Roll back rule changes if noise or blind spots increase.
- Document dependencies/sensor coverage and known limitations.

## 21. False Positives, Suppression, and Safe Allowlisting

### 21.1. Common False Positives

- Autoscalers/health probes/monitoring agents.
- Service mesh proxy updates and certificate rotation.
- New partner APIs/CDNs/registry mirrors.
- Batch/backup/ETL/ML workloads.
- Vulnerability scanners/approved penetration tests within scope.
- DNS retries, resolver outages, or service discovery churn.
- Rolling deployments, failovers, autoscaling, and node rescheduling.
- Legitimate debugging under an incident ticket.
- Cloud provider control-plane and node maintenance.

### 21.2. Allowlists Require an Owner

A proper exception contains:
- Exact workload identity/namespace/cluster.
- Destination/service/process identity or approved job type.
- Business purpose/change/incident ID.
- Source owner and approver.
- Start/end UTC, expiry, and review cadence.
- Port/protocol/rate/volume bounds.
- Revocation and audit conditions.
- Positive/negative tests after changes.

Do not allowlist an entire subnet/IP range just for one legitimate endpoint; do not allow process names like `python`/`java` broadly; do not suppress all events from a critical namespace.

### 21.3. Suppression Differs from Triage Closure

Suppression prevents repeated alerting per rule/scope; closure is the outcome of investigating a specific case. An alert suppressed today may still contain evidence for another incident. Retain raw events and suppression audits per policy.

### 21.4. Tracking Detector Quality

| Metric | Question |
|---|---|
| Alert volume | How many alerts does the rule generate per day/namespace? |
| True-positive rate | How many alerts become confirmed incidents? |
| False-positive rate | How many alerts are explained by changes/expected behavior? |
| Time to detect | How long from the first event to alert? |
| Time to triage | How long until SOC/SRE identifies the owner and scope? |
| Coverage | How many nodes/workloads have complete sensors? |
| Event loss | How many events are dropped/sampled/late? |
| Suppression age | Which exceptions have existed past expiration? |
| Rule drift | Which rules have not been tested after an upgrade? |

## 22. Protecting Telemetry: The Monitoring System Is Also an Asset

### 22.1. Risks to Sensors and Pipelines

- Attackers or overprivileged workloads stopping/killing agents, disconnecting collectors, or altering configs.
- Event metadata spoofed via untrusted labels/annotations.
- Logs deleted, retention shortened, or unauthorized index modifications.
- Shared SIEM credentials abused to publish/erase evidence.
- Process arguments/DNS/proxy logs inadvertently containing secrets or PII.
- Clock drift skewing timelines.
- Sampling/queue overload dropping critical events.
- Detection rules or allowlists modified outside change control.

### 22.2. Required Controls

- Authenticate collectors/producers and protect node identities.
- Remote-write security logs to a domain separated from workload nodes.
- Audit who modifies rules, suppressions, retention, and access.
- Alert when sensor heartbeats, dropped events, or queue lag cross thresholds.
- Integrity-protect agent config and versions; only platform owners may deploy.
- Role/tenant-based RBAC; sanitize sensitive values.
- Encrypt transport/storage and rotate credentials.
- Use immutable retention/legal hold when incidents require it.
- Version-control detection logic and review changes.
- Monitor pipeline health like a critical service.

### 22.3. Sensor Outages Must Generate Signals

If a node stops sending runtime events while peer nodes in the same pool remain normal, generate a **telemetry gap** alert. Never interpret "no strange processes seen" as "no strange processes exist." Dashboards should display coverage, last event, agent version, sampling, and missing nodes.

### 22.4. Separation of Operational and Investigative Duties

- Node/platform operators manage agent lifecycles.
- SOC analysts search, open cases, and preserve evidence.
- SIEM admins manage indices/retention under dual control.
- Workload owners confirm business behavior/changes.
- Incident commanders approve containment.
- Auditors have read-only access to protected evidence.

Do not allow a single workload or admin identity to generate events, delete logs, and close alerts unilaterally without audit.

## 23. Privacy, Data Minimization, and Access Control

Network/process telemetry can expose user behavior, domains, URLs, customer IDs, command arguments, or sensitive data. Before collecting:

- Define the security purpose and minimum data fields.
- Redact tokens/passwords/query strings and payloads.
- Classify data, retention, region, and legal basis per organizational policy.
- Restrict analyst access on a need-to-know basis.
- Log all sensitive accesses/exports/searches.
- Maintain a legal hold/incident evidence process.
- Avoid dumping memory, environment variables, or request bodies unless explicitly approved by IR/legal.
- Use pseudonymous tenant/workload IDs in aggregate dashboards when user names are unnecessary.
- Review vendor/SaaS telemetry processors, data residency, and retention terms.

### 23.1. Process Command Lines and URLs Can Contain Secrets

For example, command lines can include query parameters, credentials, or signed object storage URLs. Collect only needed metadata (process path/hash/parent/UID, socket events, redacted args) and omit raw command lines from routine alerts. If detailed evidence is needed, restrict access, retention duration, and approvals.

### 23.2. DNS/Proxy Data Can Be Sensitive

Domains/subdomains sometimes contain account IDs, user IDs, or workflow names. Proxy URLs can contain query strings. Implement redaction at the collector before indexing; keep raw evidence under case-specific legal hold when necessary rather than storing full payloads by default.

## 24. Severity, Confidence, and Alert Routing

### 24.1. Three Concepts That Must Not Be Conflated

- **Confidence:** degree of certainty that the event is interpreted accurately.
- **Severity:** impact level if the hypothesis is true.
- **Priority:** handling urgency combining confidence, severity, asset criticality, blast radius, and response SLA.

A low-confidence event in a namespace holding sensitive data still needs prompt triage, but should not be labeled "confirmed intrusion." A high-confidence alert for an approved scanner may be low severity.

### 24.2. Reference Severity Levels

| Level | Example | Action |
|---|---|---|
| Critical | Clear evidence of unauthorized access to control-plane/tenant data; active mining impacting critical node pool | Immediate incident commander/SOC/platform |
| High | Critical workload with new egress + unfamiliar process + anomalous API activity | Urgent triage, prepare containment |
| Medium | Egress novelty or fan-out exceeding baseline without independent evidence yet | Owner/SRE verifies within SLA |
| Low/Info | Single rare DNS event, known scan, or partially explained resource spike | Observe/tune, preserve evidence |

Actual severity follows organizational incident policy; do not escalate to Critical solely from domain reputation or high CPU.

### 24.3. Alert Routing by Owner

- **SOC:** triage identity/network/runtime signals, correlate incidents.
- **Platform SRE:** node/CRI/CNI/RuntimeClass/NetworkPolicy, capacity.
- **Workload owner:** business dependency, deployment/job schedule, app behavior.
- **Cloud/IAM team:** metadata, storage, KMS, principal audit.
- **Network team:** egress gateway, DNS, VPC/flow logs.
- **Registry/CI owner:** image provenance, signer, artifact revocation.
- **Incident commander/legal/privacy:** impact, containment, notification, and retention.

### 24.4. Minimum Alert Payload

A useful alert must include:
- Cluster, namespace, workload owner, Pod UID, and node.
- ServiceAccount/cloud principal.
- Event/ingest UTC, sensor, and rule version.
- Destination/process/image digest when available.
- Baseline comparison and approved dependency status.
- Allowed/denied split, bytes/duration, and API audit links.
- Confidence, severity, known sensor gaps.
- Change ticket/schedule/exception for verification.
- Recommended next action and recipient.

Do not send raw Secrets, bearer tokens, customer payloads, or full URLs containing query parameters in notifications.

## 25. Investigation Workflow: From Alert to Conclusion

### 25.1. Step 1 — Validate the Alert

- Check sensor/source, event time, and ingest time.
- Check sensor coverage, sampling, and clock drift.
- Check Pod UID/namespace/cluster/node.
- Check deployment/Job/rollout/change window.
- Check rule version, threshold, allowlist, and suppression.
- Check whether the event could be retries, health probes, autoscaler, or an approved scanner.

### 25.2. Step 2 — Build Workload Context

- Owner, business function, and expected dependencies.
- Image digest, signer/provenance, SBOM/CVE state.
- ServiceAccount/cloud identity and RBAC.
- Runtime class, securityContext, mounts, capabilities.
- NetworkPolicy, egress proxy, service mesh identity.
- Resource requests/limits, job schedule, CPU/GPU profile.
- Sidecars/init/ephemeral containers and recent API changes.

### 25.3. Step 3 — Correlate Signals

- Network flow: source/destination/direction/bytes/verdict.
- DNS/proxy/TLS: name, resolver, host, cert metadata.
- Runtime: process lineage, file events, socket owner.
- Kubernetes audit: identity/verb/resource/subresource/result.
- Cloud audit: principal/API/resource/result.
- Metrics: CPU/GPU/memory/network and baseline deviation.
- Registry/CI: image digest and release change.

### 25.4. Step 4 — Scope Blast Radius

- Related Pod/containers/sidecars/init/ephemeral containers.
- ReplicaSet/Deployment/Job/DaemonSet and nodes.
- Same ServiceAccount or shared cloud identity.
- Shared volumes, caches, secrets, data stores.
- Other namespaces/tenants reachable via network/API.
- Similar destinations/processes/image digests on other clusters.
- Registry artifacts and CI runners using the same credentials.

### 25.5. Step 5 — Record Evidence Conclusions

Document three categories:

- **Confirmed:** directly supported by logs/audit/telemetry.
- **Suspected:** multiple signals align, but legitimate explanations are not yet ruled out.
- **Unknown:** lacking sensors/identity/retention or permissions to verify.

Do not wait to resolve every unknown before acting if the impact is severe; however, containment must clearly state the rationale and scope.

### 25.6. Investigating a Mining Candidate

1. Verify job owner, business purpose, schedule, and model/run ID.
2. Compare CPU/GPU against workload class and requests/limits.
3. Inspect process lineage, image digest, and runtime file changes.
4. Correlate DNS/proxy/flow destinations with the approved egress inventory.
5. Check cloud compute/GPU billing and resource allocation.
6. Search for other Pods/Jobs sharing the same image, ServiceAccount, node, or destination.
7. Verify whether persistence/rollout changes or unauthorized job creation occurred.
8. Do not conclude mining from CPU/GPU alone; require independent process/network/identity evidence.

### 25.7. Investigating a Lateral Movement Candidate

1. Identify source Pod UID, ServiceAccount, and process/socket owner.
2. Identify target service, namespace, node, or API resource.
3. Check flow verdict and NetworkPolicy/CNI enforcement.
4. Check target logs: did requests succeed, and who was the auth principal?
5. Check Kubernetes audit/cloud IAM audit for actions and results.
6. Check whether the source identity holds legitimate permissions or if credentials were misused.
7. Check target data access, shared secrets, and subsequent activity.
8. Conclude node/host compromise only when corresponding evidence exists.

## 26. Containment: Limiting Impact Without Destroying Evidence

### 26.1. Rules Before Acting

Containment can cause outages, destroy volatile evidence, or cause an attacker to shift behavior. Act only under IR/change authority; record approver, timestamp, target, expected impact, and rollback. In labs, only write runbooks or operate on dummy namespaces.

### 26.2. Scoped Containment Options

| Action | When to Consider | Risks / Must Verify |
|---|---|---|
| Block exact egress destination | Destination verified malicious or unauthorized | Shared endpoint/CDN may impact legitimate traffic |
| Apply temporary deny policy to Pod/namespace | Need to block lateral traffic | May break dependencies/business services |
| Quarantine workload via approved controller | Suspected workload compromise | Preserve evidence, replica availability |
| Scale/disable Job | Suspected unauthorized batch/mining | Job data/state and retry behavior |
| Revoke ServiceAccount/cloud token | Evidence of identity compromise | Impacts workloads sharing identity; need scoped identity |
| Revoke registry credentials/signer | Supply-chain/credential compromise | CI/CD releases may be halted |
| Isolate node | Indicators of node/runtime compromise | Pod eviction, capacity/HA, and forensic evidence |
| Disable affected image rollout | Compromised image digest/provenance | Existing Pods do not vanish automatically; runtime action needed |
| Preserve Pod/VM/node snapshot | Forensics required | Data sensitivity, encryption, legal retention |

### 26.3. Avoid Overly Broad Containment by Default

- Do not block the entire Internet across all namespaces because one Pod has unusual egress.
- Do not drain the entire cluster without node-level evidence.
- Do not delete Pods/Jobs before capturing needed metadata/evidence.
- Do not grant cluster-admin to SOC "for quick investigation."
- Do not dump Secrets/memory/command lines into chat or tickets.
- Do not delete logs or disable sensors to reduce noise.

### 26.4. Containment for a Mining Candidate

If corroborating process/resource/egress evidence exists:
1. Verify job owner/schedule and compute authorization.
2. Record Pod UID, node, image digest, process/network/metrics.
3. If unauthorized, stop/close the job via workload owner/IR-approved path.
4. Isolate egress at exact scope and revoke affected credentials.
5. Check other Pods/Jobs using the same image/SA/node.
6. Preserve evidence and identify the source image/code.
7. Rebuild from trusted source and redeploy using an approved digest.
8. Monitor CPU/GPU/network after containment.

### 26.5. Containment for Lateral Movement

- Block paths to sensitive targets narrowly by identity/service/port.
- Revoke identity tokens/credentials within scope.
- Check API audit to determine whether actions succeeded or were denied.
- Check target service logs/data audits.
- Check shared ServiceAccounts and RoleBindings.
- Determine whether node/host compromise evidence exists or only Pod/identity compromise.
- Do not reopen NetworkPolicy before running positive/negative tests.

## 27. Eradication, Recovery, and Clean Verification

### 27.1. Remove Root Cause, Not Just the Process

After containment, identify and eliminate the root cause:
- Vulnerable application/dependency or exposed endpoint.
- Untrusted image digest or tampered CI/CD artifact.
- Overly broad ServiceAccount/Cloud IAM or exposed credential.
- Misconfigured NetworkPolicy/egress rule.
- Unapproved runtime/node agent/DaemonSet.
- Unauthorized job/sidecar/ephemeral debug process outside change control.
- Detection gap or telemetry tampering.

Do not simply kill the process and bring the workload back with the same vulnerable image/credential/policy.

### 27.2. Rebuild and Redeploy

- Build from reviewed source/commit with a trusted builder identity.
- Pin base images and dependency versions; rescan SBOM/CVEs.
- Sign the image by its new digest and retain provenance/attestation.
- Promote through an approved registry/release gate.
- Deploy canary with proper NetworkPolicy/ServiceAccount/runtime controls.
- Confirm Pod UID, imageID, process tree, and dependency map post-rollout.
- Revoke old images/digests per process; do not delete needed evidence.
- If credentials were affected, rotate/revoke within scope and confirm no workloads continue using old tokens.

### 27.3. Recovery Verification

A workload is considered recovered when:
- Service health/SLOs are restored.
- Image digest and runtime identity match the release.
- CPU/GPU/network behavior returns to a reasonable baseline.
- Anomalous destinations/identities are gone or have an owner-approved explanation.
- Kubernetes/cloud audits show no anomalous activity.
- Sensors are healthy, with coverage/event loss within thresholds.
- Suspected compromised secrets/credentials have been remediated.
- Negative tests continue to deny unauthorized paths.
- Owner and incident commander confirm residual risk.

### 27.4. Do Not Treat a Quiet Window as Absolute Proof

An attacker may pause activity, sensors may miss events, or traffic may shift to another path. Recovery requires multiple sources, a risk-appropriate observation window, and re-evaluation after workload scaling/rollouts.

## 28. Post-Incident Review and Improvement

### 28.1. Questions to Answer

1. Is the initial access/trigger known yet?
2. Which detection triggered first, and what telemetry supported it?
3. How much time elapsed between the first event, alert, triage, and containment?
4. Which sensors were missing, dropped/sampled events, or failed identity mapping?
5. Did the workload have excessive permissions/egress/APIs beyond its need?
6. Were there image/provenance, secrets, runtime configuration, or registry issues?
7. What was the actual blast radius and which tenants/targets were affected?
8. Did false positives or suppressions obscure the signal?
9. Did containment cause an outage or destroy evidence?
10. Which positive/negative tests prove remediation?
11. Which actions need owners, due dates, and verification?
12. Do risk tiers, baselines, or ADRs need updating?

### 28.2. Blameless with Accountability

The goal is to understand systemic conditions that allowed the behavior to occur or go undetected. Every corrective action must still have an owner, due date, severity, completion evidence, and reviewer. Do not blame on-call staff for a rule lacking context; nor ignore overly broad permissions/exceptions.

### 28.3. Measurable Action Items

| Finding | Action | Success Evidence |
|---|---|---|
| Shared ServiceAccount across services | Split identities and least privilege | RBAC diff + API audit tests |
| Unapproved egress | Default-deny and scoped allow | Positive/negative flow tests |
| Runtime sensor missing on node pool | Deploy supported agent via change | Coverage dashboard and heartbeat |
| CPU alert too noisy | Add workload-class baseline and independent signals | Precision/alert volume trend |
| Mining candidate lacked process context | Add runtime process/socket telemetry | Correlation test fixture |
| SIEM retention too short | Extend scoped security event retention | Retention policy and audit |
| Credentials reused by jobs | Short-lived per-job identity | IAM audit and revocation test |

### 28.4. Retest After Changes

A new rule is not complete merely because it compiles. Test positive, negative, false-positive, late/missing event, Pod restart, IP reuse, sensor outage, and suppression expiry fixtures. Record rule version/hash and regression results.

## 29. Metrics for Runtime Detection and Incident Response

### 29.1. Security Coverage Metrics

- % of nodes with healthy runtime/network sensors.
- % of workloads with owner, namespace, Pod UID, and ServiceAccount mapping.
- % of critical services with a dependency map/egress owner.
- % of clusters with policy-compliant Kubernetes audit coverage.
- % of cloud principals with workload mapping.
- % of alerts containing process/image/identity context.
- % of network paths with allow/deny policies and tests.
- Sensor dropped events, sampling rate, and pipeline latency.

### 29.2. Detection/Response Metrics

| Metric | Suggested Definition |
|---|---|
| MTTD | Time from first evidenced event to detection |
| MTTA | Time from alert to analyst acknowledgement |
| MTTI | Time to incident classification |
| MTTC | Time to approved containment |
| MTTR | Time to recovery per organizational definition |
| False-positive rate | Investigated alerts that were non-threats / total reviewed alerts |
| Detection coverage | Percentage of priority scenarios with rules + telemetry tests |
| Sensor availability | Percentage of time sensors/pipelines are healthy |
| Reopen rate | Closed cases reopened due to the same root cause |
| Exception age | Age of suppressions/allowlists/temporary policies |

Metric definitions must standardize event-time vs. ingest-time and how pauses/escalations are counted; do not compare MTTD across teams using different formulas.

### 29.3. Do Not Optimize One Metric at the Expense of Another

Reducing alert volume by suppressing an entire namespace can increase false negatives. Reducing MTTC by auto-deleting every high-CPU Pod can cause outages and destroy evidence. Every metric must be paired with quality, availability, and auditability guardrails.

## 30. Sample Playbooks for the Three Detection Categories

### 30.1. Playbook A — Unusual Egress Connection

**Trigger:** Pod UID initiates egress to a destination absent from the approved dependency map.

1. Attach Pod UID, namespace, node, owner, SA, image digest, and timestamp.
2. Check DNS/proxy/flow details, direction, bytes, duration, and verdict.
3. Correlate process/socket owner if supported by the sensor.
4. Check release/change/partner dependency and destination ownership.
5. Determine data classification and what permissions the endpoint holds.
6. If confirmed unauthorized, request an exact egress block or workload isolation per IR.
7. Preserve evidence and inspect other Pods using the same image/SA.
8. Rebuild/rotate credentials if needed; verify positive/negative egress tests.

**Do not automatically block all external traffic** if only one destination is unverified.

### 30.2. Playbook B — Lateral Movement Suspicion

**Trigger:** workload exhibits east-west/API fan-out exceeding baseline, especially targeting control-plane/node/other tenants.

1. Identify source identity and process.
2. List destination services/ports/namespaces/API resources.
3. Check allowed/denied flows and audit responses.
4. Check source/target ServiceAccounts, RoleBindings, and cloud IAM.
5. Determine whether requests succeeded or were denied.
6. Scope target data/services/other workloads.
7. Isolate the exact identity/path and preserve logs.
8. Review shared credentials and admission/runtime policies.
9. Re-test allowed service paths and denied cross-tenant paths.

### 30.3. Playbook C — Unauthorized Mining Candidate

**Trigger:** sustained CPU/GPU anomaly plus an independent process/image/network signal, with no approved compute job.

1. Confirm workload owner, job ID, schedule, and resource purpose.
2. Record metrics, process lineage, image digest, and node/GPU allocation.
3. Check DNS/egress/proxy and destination reputation/source.
4. Check Job/Pod creation audit, SA/IAM, recent deployments, and writable paths.
5. Distinguish legitimate ML/batch/cryptographic workloads.
6. If unauthorized, stop the job/isolate egress via IR-approved action.
7. Check other Pods/Jobs sharing the same artifact/identity.
8. Rebuild the image and rotate credentials if evidence requires it.
9. Verify resource/network baselines, alert quality, and exception expiry.

### 30.4. Decision Tree: Should You Contain Immediately?

```mermaid
flowchart TD
    A["Alert: unusual connection / lateral / compute"] --> B{"Is sensor data reliable and identity mapped?"}
    B -->|"No"| C["Raise confidence gap; collect more telemetry"]
    B -->|"Yes"| D{"Independent signals and critical asset impact?"}
    D -->|"No"| E["Owner validation, baseline/change review"]
    D -->|"Yes"| F{"Active access/resource harm confirmed or high risk?"}
    F -->|"No"| G["Preserve evidence; prepare scoped controls"]
    F -->|"Yes"| H["IR-approved scoped containment"]
    H --> I["Scope blast radius and preserve logs"]
    G --> I
    C --> I
    E --> I
    I --> J["Eradicate, recover, test, post-incident review"]
```

This is a reasoning guide, not a replacement for your organization's incident severity matrix and emergency authority.

## 31. Lab 1 — Inventory Telemetry and Assess Sensor Coverage

### 31.1. Objective

Identify which data sources can prove egress, lateral movement, and mining signals; explicitly document what is **not visible**. Tabletop lab; do not install agents or modify clusters.

### 31.2. Hypothetical Architecture

```text
Cluster: prod-lab
Namespaces:
  payments
  image-processing
  sandbox-jobs

Sensors:
  CNI flow logs: all worker nodes, 5-minute aggregation
  DNS resolver logs: shared resolver, client Pod IP partially mapped
  Egress proxy: only workloads configured to use proxy
  Service mesh: payments namespace only
  Kubernetes audit: metadata and response status, no request bodies
  Runtime EDR: 80% of nodes, missing one GPU node pool
  Cloud flow logs: sampled
  Cloud IAM audit: enabled for storage/KMS
  Metrics: CPU/memory all namespaces, GPU only in image-processing
```

### 31.3. Tasks

1. List sources capable of identifying destination IP/port.
2. List sources capable of identifying DNS domains.
3. Which source can map a process to a socket?
4. Which source reveals API actor/verb/resource?
5. Can we conclude all egress goes through the proxy? No, only configured workloads.
6. What blind spot does Runtime EDR missing on the GPU node create?
7. Can sampled cloud flow logs miss short-lived events? Yes.
8. Can partial mapping on a shared DNS resolver misattribute a Pod?
9. When a sensor stops sending data, what alert type is needed?
10. Which events carry high privacy risk and require redaction?

### 31.4. Coverage Matrix Deliverable

| Detection Objective | Required Telemetry | Available? | Gap/Owner |
|---|---|---|---|
| New egress destination | CNI/cloud flow + Pod UID | Partial/Yes/No | |
| New domain | DNS/proxy with client mapping | Partial/Yes/No | |
| East-west fan-out | CNI/mesh service identity | Partial/Yes/No | |
| API lateral movement | Kubernetes audit | Partial/Yes/No | |
| Process-created connection | Runtime socket/process events | Partial/Yes/No | |
| Mining resource anomaly | CPU/GPU metrics | Partial/Yes/No | |
| Mining process provenance | Runtime EDR/image inventory | Partial/Yes/No | |
| Cloud data access | Cloud IAM/storage audit | Partial/Yes/No | |
| Sensor tampering/outage | Agent heartbeat/pipeline health | Partial/Yes/No | |

### 31.5. Pass Criteria

Correctly identify at least five sensor gaps with owners and remediation plans; do not claim "full coverage" when EDR/flow sampling or DNS mapping is incomplete.

## 32. Lab 2 — Build Baselines for Three Workloads and Handle Legitimate Changes

### 32.1. 7-Day Synthetic Data

| Workload | Normal Dependencies | Normal CPU/GPU | Schedule |
|---|---|---|---|
| payments-api | gateway, payments-db, payment-provider, telemetry | CPU 10–35%, GPU none | 24/7 |
| image-worker | queue, object-store, telemetry | CPU 20–70%, GPU none | Queue-driven |
| model-trainer | object-store, approved model registry, telemetry | CPU 20–80%, GPU 50–95% | 02:00–06:00, weekdays |

### 32.2. Day 8 Events

- payments-api begins egress to `new-partner.example` after a release with ticket `CHG-100`.
- image-worker calls a new object-store endpoint due to regional failover, with a cloud change record.
- model-trainer uses 90% GPU at 03:00 with an approved model run ID.
- payments-api hits 92% CPU at 14:00 with normal request traffic; process inventory not yet checked.
- image-worker queries 200 distinct DNS names in 2 minutes with no deployment/job change.

### 32.3. Classification

| Event | Initial Assessment | Next Evidence |
|---|---|---|
| Partner domain + approved change | Likely expected, still verify | Owner, cert, destination and release |
| Regional object-store failover | Likely expected | Cloud change, endpoint ownership, flow |
| Model-trainer GPU 90% during approved run | Expected candidate | Run ID, model, node/GPU allocation |
| payments-api CPU 92% without process context | Resource anomaly | Process, request latency, logs, egress |
| image-worker 200 new DNS names | High-interest discovery signal | Query names, process lineage, job config |

### 32.4. Tasks

1. Write baseline dependencies for each workload.
2. Identify which events require temporary suppression and which do not.
3. If adding a partner domain to the allowlist, which fields must be recorded? Owner, purpose, change ID, exact scope, expiry.
4. Why not allowlist an entire external domain suffix?
5. If model-trainer runs off-schedule, is it definitely mining? No, requires job owner/run ID.
6. If a DNS spike is caused by resolver retries, what sensor/query context should be checked?
7. Which baselines must be separated by release version?
8. When must rebaselining require approval?

### 32.5. Pass Criteria

Each workload has its own baseline, at least two false positives are resolved with context, and not all new events are auto-allowed.

## 33. Lab 3 — Triage Unusual Egress Using Flow, DNS, and Process Evidence

### 33.1. Synthetic Data

```text
Event A:
  Pod UID: P-A1, namespace payments, SA payments-runtime
  Destination: 203.0.113.40:443, domain api.partner.example
  Bytes out: 12 KB, bytes in: 8 KB
  DNS: first seen for this release
  Process: /app/server
  Change: approved CHG-100 for partner integration

Event B:
  Pod UID: P-B7, namespace image-processing, SA image-worker
  Destination: 198.51.100.55:443, domain unknown.example
  Bytes out: 85 MB over 20 minutes
  DNS: not in dependency inventory
  Process: unknown child process under worker entrypoint
  Change: none found

Event C:
  Pod UID: P-C2, namespace sandbox-jobs
  Destination: 192.0.2.25:443
  Flow: denied repeatedly by egress policy
  Process: approved job process
  Job: retry behavior changed in latest release
```

IP addresses belong to TEST-NET ranges reserved for documentation; domains/identities are synthetic data.

### 33.2. Tasks

1. Classify A/B/C by confidence and severity, without concluding from destination alone.
2. Can Event A be closed immediately? Must verify partner endpoint, TLS/proxy identity, approved release, and owner.
3. What independent signals does Event B have? New destination, large outbound volume, unfamiliar process, no change.
4. Has Event B proven data exfiltration yet? No, must determine data/target/auth/access.
5. Could Event C be probing? Possibly, but release retry behavior is a hypothesis to test.
6. Which source maps Process B to the socket?
7. If NAT translates the source IP to the node IP, which join keys are needed?
8. Should all egress from the `image-processing` namespace be blocked? Not by default; scoped action is required.

### 33.3. Submission Output

```text
Event ID:
Pod UID / namespace / SA / node:
Destination / domain / port:
Process / image digest:
Bytes and duration:
DNS / proxy / flow evidence:
Approved dependency/change:
Confidence:
Severity:
Confirmed / suspected / unknown:
Next action and owner:
```

### 33.4. Pass Criteria

Event B is escalated for investigation due to multiple independent signals; A is verified against the change; C distinguishes retry misconfiguration from discovery. Exfiltration is not asserted without data evidence.

## 34. Lab 4 — Investigate Suspected Lateral Movement Across Network and Kubernetes API

### 34.1. Synthetic Timeline

```text
10:00 Pod payments-api P-123 healthy.
10:02 P-123 opens new connections to 6 internal services.
10:03 CNI logs show 3 allowed and 8 denied flows.
10:04 Same ServiceAccount makes an unexpected list request to a resource.
10:05 API audit shows request was denied (403).
10:06 Process telemetry maps connections to a newly spawned helper process.
10:07 Target service logs show no successful authentication.
```

### 34.2. Tasks

1. Is this confirmed lateral movement? There are discovery/lateral attempt signals, but target auth was denied.
2. What succeeded? Allowed connections to three services; must verify app-level requests.
3. Does a denied API request require triage? Yes, though it is not successful access.
4. Which Role/RoleBinding and ServiceAccount need inspection?
5. If the source Pod shares its SA with 10 workloads, how does the blast radius expand?
6. Does the helper process belong to the approved image digest/entrypoint?
7. Is immediate node isolation needed? Only if node compromise evidence/indicators exist or risk is sufficiently high.
8. What positive control is needed to prove policies still permit approved dependencies?

### 34.3. API Audit Fields to Record

- `user.username` and groups.
- verb/resource/namespace/subresource.
- `sourceIPs`, response code, `auditID`, event time.
- source Pod UID/ServiceAccount mapping.
- Role/RoleBinding snapshot and change history.
- Target service authentication logs.

Do not store request bodies containing Secrets/tokens. In this exercise, use synthetic data.

### 34.4. Evidence-Based Response

- If only denied attempts: preserve evidence, verify source process and RBAC, and consider applying a temporary scoped block per policy.
- If successful access to target: expand scope, revoke identity, and investigate target data access.
- If node/kernel signals are also anomalous: escalate platform/host investigation.
- If the helper is an approved release component: record an exception/owner and tune detection with expiration.

**Pass Criteria:** distinguish attempted movement from successful access; do not infer host escape from Pod-to-Pod flows.

## 35. Lab 5 — Distinguish Unauthorized Mining from Legitimate Batch/ML Workloads

### 35.1. Synthetic Data

| Workload | CPU/GPU | Process/Image | Network | Job Context |
|---|---|---|---|---|
| A: model-trainer | GPU 92% during 02:00–04:00 | Approved trainer image/digest | Model registry + object store | Approved model run ID |
| B: payments-api | CPU 88% for 45 minutes | New child process absent from image inventory | Egress to new destination | No batch/job record |
| C: nightly-report | CPU 95% during 02:00–03:00 | Approved report binary | Database + object store | Scheduled run with valid owner |
| D: image-worker | CPU 70%, GPU none | Unknown executable in writable path | Long-lived egress to unknown host | No release/job change |
| E: build-runner | 10-minute CPU spike | Approved compiler process | Internal artifact registry | Valid Job ID and quota |

### 35.2. Classification Tasks

1. Is Workload A mining? Cannot conclude; it has an approved run and matching dependencies.
2. Does Workload B warrant investigation? Yes; sustained CPU + new process + new egress + no job context.
3. Should Workload C be killed for 95% CPU? No; schedule and process are legitimate, though node pressure should still be checked.
4. Does Workload D have sufficient evidence of mining? Not yet; however, multiple independent indicators make it a High-priority investigation.
5. Could Workload E be a false positive from a build job? Yes; cross-check Job ID/quota.
6. If A runs off-schedule, check owner/model run/queue and changes.
7. If B only has high CPU with no process/network signals, how should severity be treated? Resource anomaly; mining not yet concluded.
8. If D's egress is denied while CPU is high, it could be misconfiguration or a mining attempt; process provenance and runtime evidence are needed.

### 35.3. Illustrative Signal Scoring Matrix

| Signal | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| Resource anomaly vs baseline | Yes | Yes | Yes vs off-hours baseline | Yes | Expected spike |
| Unknown process/image | No | Yes | No | Yes | No |
| New/unapproved egress | No | Yes | No | Yes | No |
| Approved job/run ID | Yes | No | Yes | No | Yes |
| Independent corroboration | Low | High | Low | High | Low |
| Investigation priority | Low/verify | High | Low/monitor | High | Low/verify |

Scores are illustrative examples and do not replace your organization's severity matrix.

### 35.4. Submission Output

```text
Workload:
Expected compute purpose:
CPU/GPU baseline and duration:
Image digest/process provenance:
DNS/flow/proxy destination:
Job/model/run ID and owner:
Independent corroborating signals:
False-positive explanation:
Confidence and severity:
Next action:
```

### 35.5. Pass Criteria

Never label mining solely from CPU/GPU; B and D are investigated due to multiple independent signals, while A/C/E are explained by context with owners.

## 36. Lab 6 — Correlate Flow, DNS, Process, Audit, and Metrics into a Timeline

### 36.1. Synthetic Event Set

```text
Event 1: 14:00:00Z, Pod UID P-77, payments namespace, image digest D1.
Event 2: 14:00:10Z, runtime sensor reports child process PID 412 under app entrypoint.
Event 3: 14:00:12Z, PID 412 opens outbound TCP to 203.0.113.55:443.
Event 4: 14:00:13Z, DNS resolver logs a first-seen domain for P-77.
Event 5: 14:00:20Z, egress proxy records 4 MB outbound.
Event 6: 14:01:00Z, ServiceAccount performs unexpected list request; audit response 403.
Event 7: 14:02:00Z, CPU rises from 22% baseline to 76%.
Event 8: 14:03:00Z, rollout record shows no matching deployment/change.
```

### 36.2. Correlation Tasks

1. Use Pod UID as the join key, not just Pod name.
2. Map PID 412 to container ID/image digest/node.
3. Compare DNS query and flow destination; verify domain→IP mapping at event time.
4. Check proxy bytes: is the outbound transfer real or sampled/aggregated?
5. API audit 403 proves the request was denied; it does not prove data access.
6. CPU spike occurred after process start; potentially related, but app behavior must be checked.
7. Absence of a change ticket reduces the likelihood of a legitimate explanation, but does not prove an attack by itself.
8. Search for other Pods/ServiceAccounts with the same destination/process/image.
9. Identify sensor gaps and event ingest delays.
10. Document confidence/severity and missing evidence.

### 36.3. Timeline Report

```text
Event time UTC:
Ingest time UTC:
Cluster / namespace / Pod UID / node:
Container ID / image digest:
Process PID / parent / executable:
Source and destination:
DNS/proxy correlation:
API audit actor/verb/resource/status:
CPU/GPU and baseline:
Change/job context:
Observed:
Inferred:
Hypothesis:
Unknown:
Confidence / severity:
```

### 36.4. Traps to Avoid

- Pod name reused, but Pod UID differs.
- IP was NATed or reassigned to another Pod.
- PID reused after process exit.
- Proxy/sidecar created the socket instead of the app.
- DNS query cached/DoH causing missing query events.
- Events arriving late due to ingest lag.
- Sampled flow logs making bytes inexact.
- Shared ServiceAccount making actor mapping ambiguous.

### 36.5. Pass Criteria

Timeline is ordered accurately by event-time, attributes Pod UID/process correctly, and clearly notes the denied API action. Conclusion is **high-priority suspected behavior** rather than asserting confirmed exfiltration/host compromise.

## 37. Lab 7 — Plan Scoped Containment and Preserve Evidence

### 37.1. Scenario Context

Workload `image-worker` shows a new process, unapproved egress, and rising CPU. The Pod belongs to a 4-replica Deployment in a namespace serving image processing. The same ServiceAccount is used by two other Jobs. No evidence of node compromise exists yet.

### 37.2. Options

| Action | Priority | Conditions / Controls |
|---|---|---|
| Preserve Pod UID, imageID, process/network/metrics evidence | Immediate | Sanitized, timestamped, evidence owner |
| Verify owner/job/deployment/change | Immediate | Workload owner/SRE |
| Block exact destination temporarily | Consider early | Network owner/IR approval, check shared endpoint |
| Revoke shared SA credential | If credential compromised | Identify the two affected Jobs, replace with scoped identity |
| Scale Deployment to zero immediately | Not by default | Availability/state/evidence impact |
| Isolate whole node | Insufficient evidence | Only when node/runtime indicators appear or IR decides |
| Delete all Pods/Jobs | No | Evidence loss, wide blast radius |
| Preserve snapshot | If forensic need | Encryption/access/retention |
| Rebuild image and redeploy | After eradication | Signed digest and release gate |
| Re-run ALLOW/DENY tests | Before closure | Verify dependencies and denied paths |

### 37.3. Tasks

1. Select actions in sequence and identify the approver.
2. Why not drain the entire node pool? No node-level evidence yet; impacts availability.
3. What blast radius does the shared ServiceAccount create? Two other Jobs may share the credential.
4. What evidence must be recorded before terminating a Pod?
5. If blocking the destination breaks partner traffic, what rollback/exception is required?
6. If a Pod is recreated, will the new UID break correlation? History must be preserved.
7. When should a node be isolated? When runtime/kernel/node evidence exists or risk is high enough per IR.
8. After containment, what should be done with the image digest and credentials?

### 37.4. Containment Record

```text
Incident / change ID:
Scope: exact cluster/namespace/Pod UID/SA/destination:
Evidence preserved:
Action and rationale:
Approver:
Start/end UTC:
Expected business impact:
Rollback condition:
Related workloads/identities:
Credential rotation:
Recovery verification:
Residual risk:
```

### 37.5. Pass Criteria

Containment is narrow, with approver/rollback/evidence preservation; does not drain the cluster/node pool or delete Pods speculatively.

## 38. Lab 8 — Write Detection Tests, False-Positive Tuning, and an Incident Report

### 38.1. Objective

Create a testable, operational rule set for three categories: egress novelty, lateral fan-out, and mining candidate.

### 38.2. Test Fixtures

| Test | Input | Expected |
|---|---|---|
| T1 | payments-api calls approved DB/provider | No alert |
| T2 | payments-api egresses to new domain, with approved change + signer | Low/owner validation |
| T3 | image-worker hits multiple denied destinations + unfamiliar process | High investigation |
| T4 | approved inventory scanner fan-out within scope/time | Suppressed with ticket, still audited |
| T5 | ServiceAccount lists secrets outside RBAC | High/Critical per policy |
| T6 | model-trainer GPU at 90% during approved run | No mining alert |
| T7 | payments-api high CPU only, no other signal | Resource alert, not mining verdict |
| T8 | Sustained CPU/GPU + unknown process + new egress + no job owner | High mining candidate |
| T9 | EDR sensor missing on node | Telemetry-gap alert |
| T10 | Event arrives late, Pod IP reused | Resolve by event-time + Pod UID |
| T11 | Approved destination changes IP/CDN | Re-evaluate domain/service identity |
| T12 | Suppression expiry passes | Rule becomes active again |

### 38.3. Rule Card

```text
Rule name:
Version/hash:
Threat behavior:
Data sources:
Required fields:
Workload scope:
Baseline source and period:
Threshold/window:
Correlation logic:
Allowlist/suppression conditions:
False-positive cases:
Severity/confidence:
Alert payload:
Response owner and SLA:
Positive tests:
Negative tests:
Sensor gaps:
Last reviewed:
```

### 38.4. Tabletop Incident Report

```text
Incident ID and UTC timeline:
Cluster / namespace / workload / Pod UID:
Image digest / ServiceAccount / cloud identity:
Initial detection rule and sensor:
Unusual destination/process/resource evidence:
Lateral movement attempts and results:
Mining indicators and approved job context:
Data access confirmed / suspected / unknown:
Other workloads/nodes/tenants in scope:
Containment actions and approvers:
Evidence preserved:
Eradication and recovery:
Credential rotation decision:
Detection rule tuning:
Positive/negative regression results:
Residual risks / owner / due date:
```

### 38.5. Self-Assessment Questions

1. Can the rule distinguish an expected partner rollout from unknown egress?
2. Does it map processes back to Pod UID and node?
3. Does it audit denied and successful API actions separately?
4. Does it identify sensor coverage/dropped events?
5. Does the mining detector require CPU/GPU plus an independent behavior signal?
6. Do false positives have owners and expiration dates?
7. Is containment scoped to destination/identity rather than blocking an entire namespace?
8. Is re-testing performed after runtime/CNI/mesh upgrades?

### 38.6. Pass Criteria

Includes 12 fixtures with expected outcomes, at least three false-positive cases, a complete alert payload, an incident report distinguishing confirmed/suspected/unknown, and a regression plan.

## 39. Operational Checklist for Detecting Unusual Connections, Lateral Movement, and Mining

### 39.1. Asset Inventory and Identity

- [ ] Every cluster, namespace, node pool, workload owner, and environment is inventoried.
- [ ] Pod UID, container ID, image digest, node, and ServiceAccount are mapped by event time.
- [ ] Workloads have owners, business purposes, expected dependencies, and job schedules.
- [ ] Cloud workload identities, IAM principals, and registry/CI identities are documented.
- [ ] Shared ServiceAccounts are minimized or have justification/owner/expiry.
- [ ] RuntimeClasses, sidecar/init/ephemeral containers are inventoried.
- [ ] Tenant boundaries, critical services, and sensitive data stores are marked.
- [ ] Node/host sensors have tracked coverage and owners.

### 39.2. Network/DNS/Proxy Baselines

- [ ] Ingress/egress/east-west/control-plane flows are distinguished.
- [ ] Dependency map records source/destination, port/protocol, owner, and purpose.
- [ ] CNI flow logs map to Pod UID/namespace/node by timestamp.
- [ ] DNS logs include client identity mapping, rcode, query name/type, and time.
- [ ] Proxy/service mesh logs record principal/destination/status per policy.
- [ ] NAT/proxy address translations retain history for correlation.
- [ ] Egress allowlists specify exact scope, owner, change ID, and expiry.
- [ ] Denied flow attempts are monitored, not just allowed traffic.
- [ ] DoH/DoT/hardcoded IP/proxy-bypass visibility gaps are threat-modeled.
- [ ] New domains/destinations are not auto-allowed merely upon appearance.

### 39.3. Kubernetes API and Runtime Telemetry

- [ ] Audit policy records user/verb/resource/namespace/subresource/response.
- [ ] Sensitive API actions (Secrets, RoleBindings, Pods, nodes, exec/ephemeral) are monitored.
- [ ] Audit data is sanitized to avoid Secret/token values.
- [ ] Runtime sensors record process lineage, executable, UID, container ID, and socket events.
- [ ] Sensor coverage/version/heartbeat/drop rate are monitored.
- [ ] Node/runtime configuration changes are audited.
- [ ] Pod restarts/IP reuse/PID reuse are handled via identity/time mapping.
- [ ] Cloud IAM/storage/KMS audits correlate back to workload identities.
- [ ] Registry/CI provenance supports image digest investigations.
- [ ] EDR/eBPF agents have least privilege, signed updates, and tamper monitoring.

### 39.4. Baselines and Detection Rules

- [ ] Baselines are separated by workload class, owner, environment, release, and schedule.
- [ ] Baseline data excludes incident windows and is reviewed by owners.
- [ ] All new traffic is not auto-learned into an allowlist.
- [ ] Egress novelty rules have thresholds/windows and approved-change suppression.
- [ ] East-west fan-out rules use service-specific baselines.
- [ ] Kubernetes API rules evaluate identity, verb, resource, and response.
- [ ] Mining rules require sustained resource anomalies + an independent signal.
- [ ] High CPU/GPU alone does not automatically conclude mining.
- [ ] Rules have positive/negative fixtures and version/hash tracking.
- [ ] Exceptions/suppressions have exact scope, owner, ticket, expiry, and audit.
- [ ] Severity and confidence are stored separately.
- [ ] Rules are re-tested after CNI/CRI/runtime/mesh/Kubernetes upgrades.

### 39.5. Telemetry Security and Privacy

- [ ] Collectors/producers are authenticated.
- [ ] Logs are remote-written outside the node/workload trust boundary.
- [ ] Retention, sampling, event loss, and clock drift are visible.
- [ ] Sensor outages generate telemetry-gap alerts.
- [ ] Transport/storage are encrypted and access-controlled via RBAC.
- [ ] Process args/URL/DNS/proxy fields redact tokens/PII.
- [ ] Memory/environment variables are not dumped by default.
- [ ] Sensitive SIEM searches/exports are audited.
- [ ] Immutable/legal hold procedures exist for incidents.
- [ ] Sensor configs, detection rules, and suppression changes are reviewed.

### 39.6. Investigation, Containment, and Recovery

- [ ] Alerts include Pod UID/owner/SA/node/image digest/time/source sensor.
- [ ] Investigations check releases/changes/job schedules and approved dependencies.
- [ ] Network, DNS, proxy, process, audit, cloud IAM, and metrics are correlated.
- [ ] Confirmed/suspected/unknown are clearly distinguished.
- [ ] Blast radius covers shared identities, Pods, Jobs, nodes, namespaces, tenants.
- [ ] Containment includes approver, scope, UTC time, expected impact, and rollback.
- [ ] Evidence is preserved before delete/restart/scale when appropriate.
- [ ] Full egress is not blocked, clusters are not drained, and all Pods are not killed by default.
- [ ] Credentials are revoked/rotated within evidenced scope.
- [ ] Affected images are rebuilt/signed/deployed through the release gate.
- [ ] Runtime/network/resource behavior is verified post-recovery.
- [ ] Post-incident actions have owners, due dates, and regression evidence.

## 40. Common Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "One new connection is malicious." | It may be a partner rollout, failover, telemetry, or new dependency. |
| "Private IPs are trustworthy." | Private addresses do not prove identity or authorization. |
| "Different namespaces mean networks are isolated." | Requires CNI/NetworkPolicy and application auth. |
| "Pod IP is sufficient for long-term identification." | IPs can be reused; use Pod UID and event time. |
| "Flow logs tell which process opened the socket." | Usually requires runtime/EDR process telemetry to map. |
| "A DNS query proves the app connected." | Queries may be cached, fail, or go unused. |
| "No DNS event means no outbound traffic." | Hardcoded IPs, caches, DoH/DoT, or sensor gaps. |
| "TLS/SNI always shows the real domain." | Encrypted ClientHello, passthrough, and visibility limits can hide metadata. |
| "TLS inspection must always be enabled to detect." | Proxy/mesh/identity/flow telemetry suffices for many detections; interception carries privacy/legal costs. |
| "Denied egress needs no investigation." | Repeated denied attempts can indicate discovery or credential abuse. |
| "High CPU equals cryptomining." | Can be batch, ML, compilation, retry storms, or performance bugs. |
| "High GPU equals a miner." | ML training/inference can legitimately consume GPU. |
| "Mining detection only needs domain reputation." | Requires process/resource/identity/network correlation. |
| "Process name is proof of malware." | Names can be spoofed; check path/hash/provenance and behavior. |
| "A shell process is always an attack." | Could be approved debugging; check actor/ticket/time. |
| "An unfamiliar process proves host escape." | It only proves an anomalous process within the observed scope. |
| "Pod RCE means the node is compromised." | Separate node/kernel/runtime compromise evidence is required. |
| "A denied API request means lateral movement succeeded." | Denied responses prove the request was rejected at the API layer. |
| "API audit replaces network flows." | Audit logs API actions, not every packet/process. |
| "Network flows replace API audit." | Flows do not always reveal actor/verb/resource/result. |
| "Service mesh sees all traffic." | Off-mesh traffic/bypass paths may go unobserved. |
| "eBPF agents need no high privileges." | Many sensors/enforcers require kernel privileges; review scope carefully. |
| "No alerts means the workload is safe." | Sensor gaps, sampling, suppressions, or rule misses can hide activity. |
| "Self-learning baselines alone are enough." | Attackers can poison baselines; approved dependency inventories and reviews are needed. |
| "Allowlisting one IP solves it long-term." | IPs/CDNs/regions change; allowlists need owners/expiry and identity. |
| "Suppression and incident closure are the same." | Suppression reduces repeat alerts; closure is an investigation outcome. |
| "Disabling a sensor to cut noise is fine." | Loses coverage; tune rules and audit changes instead. |
| "Log as much as possible." | Creates privacy/secrets/cost risks; apply data minimization. |
| "Process command lines do not hold secrets." | URLs/tokens/arguments can contain credentials or PII. |
| "Pod name suffices for correlation." | Pod UID, container ID, node, and timestamp reduce misattribution. |
| "NAT source IP identifies the origin Pod." | Translation mappings and time correlation are required. |
| "PIDs are never reused." | PIDs can be reused; container/cgroup/time context is required. |
| "Cloud IAM is unrelated to lateral movement." | Workload identities can access APIs/data planes without kernel escape. |
| "A VM or sandbox blocks all cloud APIs." | IAM/metadata/network controls remain independent planes. |
| "Network timeout proves policy deny." | The endpoint might be down; positive controls are needed. |
| "Blocking a whole namespace is the best containment." | Can cause outages and a larger blast radius than necessary. |
| "Immediately deleting a Pod removes the threat." | Can destroy volatile evidence while the workload is recreated. |
| "Draining the whole cluster guarantees safety." | Use only when node/cluster-wide evidence and IR approval warrant it. |
| "Credential rotation should always be system-wide." | Scope by evidence; broad rotation can cause outages. |
| "A rule that compiles is production-ready." | Needs positive/negative fixtures, tuning, owners, and regression tests. |
| "A high-confidence alert is always Critical." | Confidence and impact/severity are two distinct dimensions. |
| "CPU mining alerts need auto-kill." | Requires verifying job context and IR-approved containment. |
| "Blocking egress ends the incident." | Identity, process, data access, persistence, and recovery remain. |
| "Seeing no exfiltration bytes means no data theft." | Telemetry/retention/sensor coverage may be lacking; state gaps clearly. |
| "One unfamiliar destination suffices to conclude exfiltration." | Requires data, process, authorization, and transfer context evidence. |
| "All flow logs are complete and real-time." | They may be sampled, aggregated, delayed, or dropped. |
| "Alerts only need IP and severity." | They need workload identity, Pod UID, process, context, evidence links, and owner. |
| "Runtime monitoring replaces image signing and admission." | Runtime detection complements supply-chain controls, not replaces them. |
| "A rebaseline needs no approval." | Baseline changes can learn malicious behavior; require owner/ticket/audit. |
| "Only SOC needs to handle incidents." | SRE, workload, IAM, network, registry, and legal/privacy owners all have roles. |
| "No evidence means no risk." | Record UNKNOWN and sensor gaps; do not mark PASS. |

## 41. Review Questions and Guiding Answers

### 41.1. Telemetry, Baselines, and Network Behavior

1. **Why is Pod UID more reliable than Pod name during correlation?** Pod names can be reused; UID uniquely identifies a single Pod instance.
2. **What does a 5-tuple flow log show?** Source/destination IP/port and protocol; it does not identify the process or identity by itself.
3. **Which source can map which process opened a socket?** Runtime/EDR/eBPF process telemetry if coverage supports it.
4. **What does Kubernetes audit log show?** Actor, verb, resource, namespace/subresource, and response.
5. **What can sampled cloud flow logs miss?** Some short/low-packet flows or details lost to aggregation.
6. **Does a DNS query prove a connection succeeded?** No; the query may go unused or the connection may fail.
7. **How do DoH/DoT affect DNS monitoring?** Resolver logs may miss hostnames if encrypted DNS is not observed per policy.
8. **Is SNI always visible in TLS?** No; TLS version/ECH/passthrough can restrict visibility.
9. **What baseline should egress novelty be compared against?** Workload/namespace/SA/release/schedule and the approved dependency map.
10. **Why not use one shared baseline for the whole cluster?** Workload roles and dependency/compute patterns differ.
11. **How can a baseline be poisoned?** Malicious behavior appears during the training window and gets learned as normal.
12. **What does rebaselining require?** Owner, review, clean observation period, change ticket, and audit.
13. **Should denied flows be monitored?** Yes; repeated denied attempts can indicate discovery or misconfiguration.
14. **Does a private IP prove a trusted workload?** No; identity and authorization are required.
15. **What correlation error can NAT cause?** Source IP no longer maps directly to the Pod; translation history/time is needed.
16. **How do sidecars complicate process-to-flow mapping?** Proxies/sidecars may open sockets on behalf of the app process.
17. **How does event time differ from ingest time?** Event time is when the action occurred; ingest time is when the system received the event.
18. **How should sensor coverage gaps be displayed?** Dashboards/alerts showing missing nodes, last event, version, and sampling/drop rates.
19. **Why does telemetry need a schema version?** To interpret fields consistently as sensors/pipelines evolve.
20. **Do large outbound network bytes prove exfiltration?** No; data context, process, destination, and authorization evidence are needed.

### 41.2. Lateral Movement and Cryptomining

21. **What is lateral movement?** An actor/workload/identity with an existing foothold attempting to reach other assets or tenants.
22. **Is east-west traffic always lateral movement?** No; many service dependencies are legitimate.
23. **What signals indicate anomalous fan-out?** Many new destination services/ports/namespaces, denied attempts, and unfamiliar process lineage.
24. **What does a 403 Kubernetes API request prove?** The request was rejected by the API server; it does not prove successful access.
25. **What should be done when a ServiceAccount calls `list secrets` outside its role?** Check RBAC/audit, identity, and source Pod; handle according to severity.
26. **Are `pods/exec` and `pods/ephemeralcontainers` the same action?** No; they are distinct subresources requiring separate auditing.
27. **Is a Pod in another namespace blocked on the network by default?** No; CNI/NetworkPolicy and application authorization are required.
28. **Is a new helper process automatically malware?** No; check image inventory, release, owner, and process provenance.
29. **Is high CPU alone enough to conclude mining?** No; it could be batch, ML, compilation, or a performance issue.
30. **Is 90% GPU during an approved model run mining?** Not automatically; check job/model/run context.
31. **Which signal groups should a mining detector combine?** Sustained CPU/GPU anomaly, process/image provenance, unusual egress/DNS, and missing job approval.
32. **Why not rely on miner process names?** Names can be spoofed or legitimate; binary/provenance/behavior context is needed.
33. **Is a mining-like endpoint reputation sufficient proof?** No; threat intel is one indicator requiring verification.
34. **Can a workload suffer CPU abuse without unusual egress?** Yes; local compute abuse can still occur.
35. **Does a VM block lateral movement via cloud IAM?** No; IAM/API authorization is a separate plane.
36. **Why inspect target service logs?** To determine whether requests succeeded, the identity used, and actual data access.
37. **Why inspect shared ServiceAccounts?** One credential can expand blast radius across multiple workloads.
38. **Does an unfamiliar process prove the host kernel is compromised?** No; separate node/kernel/runtime evidence is required.
39. **Can unusual egress stem from a partner rollout?** Yes; verify change ticket, owner, endpoint identity, and release.
40. **Why is a positive control needed when testing NetworkPolicy?** To prove the endpoint is healthy and the policy genuinely distinguishes allow/deny.

### 41.3. Detection Engineering and Incident Response

41. **How does confidence differ from severity?** Confidence is certainty of interpretation; severity is impact if the hypothesis holds.
42. **What determines priority?** Confidence, severity, asset criticality, blast radius, and response SLA.
43. **What fields does a safe allowlist need?** Exact workload/destination, purpose, owner, ticket, expiry, scope, and audit.
44. **How does suppression differ from incident closure?** Suppression reduces repeat alerts; closure is the result of case investigation.
45. **What should production rules test?** Positive/negative fixtures, false positives, late/missing events, and regressions.
46. **Why should CPU/GPU anomalies not auto-kill by default?** Could be legitimate compute; requires owner/job verification and IR authority.
47. **What alert type should telemetry pipeline outages produce?** Sensor/pipeline coverage-gap alerts.
48. **Why not dump process environments by default?** Can expose tokens, credentials, and PII.
49. **When should an exact egress destination be blocked?** When the destination is verified unauthorized/malicious and the action is approved.
50. **Why not block an entire namespace immediately?** Can cause outages and a larger blast radius than needed.
51. **When should a node be isolated?** When indicators/evidence of node/runtime compromise exist or IR decides based on risk.
52. **Why preserve evidence before delete/restart?** Retains timeline/process/network/audit state needed for forensics.
53. **How should credential rotation be scoped?** To identities/secrets with evidence of exposure and their consumers.
54. **Does admission/network containment automatically delete running Pods?** No; runtime remediation/redeployment is a separate step.
55. **What must recovery verify?** Approved image, identity, runtime behavior, network/resource baseline, and sensor health.
56. **What must post-incident actions include?** Owner, due date, success evidence, and reviewer.
57. **What do MTTD and MTTC measure?** Time to detect and time to contain per standardized definitions.
58. **Can false-positive tuning create false negatives?** Yes, if suppressions are too broad or allowlists lack expiration.
59. **When should baselines/ADRs be reviewed?** When code trust, dependencies, tenants, runtimes, data, policies, or threats change.
60. **What is the ultimate principle of runtime monitoring?** Link identity, behavior, context, and evidence; detect early, but conclude and contain strictly according to certainty and blast radius.

## 42. References, Synthesis Diagram, and Conclusion

### 42.1. Kubernetes and Container Runtimes

The following resources help reconcile APIs/telemetry with your **actual Kubernetes version, CNI, CRI, and runtime**. Field names/schemas in this lesson are normalized examples; not every platform outputs the exact same format.

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Ingress/egress policies, namespace/pod selectors, and CNI-dependent limitations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit events, actors, verbs, resources, subresources, and audit policies.
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Metrics API, metrics-server, and resource metrics.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, AppArmor/SELinux, and privilege controls.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity and token behavior.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug containers and subresource lifecycles.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Container process/runtime configuration.

### 42.2. Network Observability, eBPF, and Detection

- [Cilium Hubble — Observability](https://docs.cilium.io/en/stable/observability/hubble/) — Flow visibility, identities, verdicts, and service dependencies.
- [Cilium — Network Policy](https://docs.cilium.io/en/stable/security/policy/) — CNI enforcement and policy visibility; applies only when Cilium is the CNI.
- [Falco Documentation](https://falco.org/docs/) — Runtime threat detection rules, events, engine, and deployment.
- [Falco Rules](https://github.com/falcosecurity/rules) — Rule examples; must be reviewed/tuned per workload and version.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/) — Metrics collection/querying and alerting concepts.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — Logs, metrics, traces, context propagation, and collector pipelines.
- [eBPF Documentation](https://ebpf.io/what-is-ebpf/) — eBPF overview; production deployment requires kernel/platform review.

### 42.3. Threat Modeling, Incident Response, and Container Security

- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/) — Container-related tactics/techniques; use as a taxonomy, not treating a technique match as proof.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — Container image, registry, orchestrator, runtime, and host security.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response integrated with cybersecurity risk management.
- [CISA — Logging Made Easy / Logging Guidance](https://www.cisa.gov/resources-tools/resources/guide-for-security-focused-configuration-management-logging) — Logging architecture and collection considerations.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) — Govern, identify, protect, detect, respond, and recover.

**How to use these sources:** Choose documentation versions matching your running cluster/runtime. A CNI may have its own flow log schema; a service mesh may alter identity fields; an EDR may sample process events; cloud provider flow logs may aggregate. Document sensors/versions/coverage in detection docs. Never treat a sample Falco/Cilium/Prometheus rule as a pre-validated policy for every environment.

### 42.4. End-to-End Synthesis Diagram from Telemetry to Response

```mermaid
flowchart TD
    SOURCES["Flow / DNS / Proxy / Mesh / Runtime / K8s Audit / Cloud IAM / Metrics"] --> NORMAL["Normalize and map Pod UID, SA, process, image, node"]
    NORMAL --> BASE["Compare workload-specific baseline and approved dependencies"]
    BASE --> DETECT{"Independent anomaly signals?"}
    DETECT -->|"No"| OBSERVE["Keep telemetry, tune baseline, monitor coverage"]
    DETECT -->|"Yes"| CORR["Correlate process, network, API, resource and change context"]
    CORR --> CLASS{"Confirmed / suspected / unknown"}
    CLASS --> TRIAGE["Set confidence, severity, blast radius and owner"]
    TRIAGE --> CONTAIN["IR-approved scoped containment"]
    CONTAIN --> RECOVER["Eradicate, rebuild, rotate, restore"]
    RECOVER --> VERIFY["Positive/negative tests and runtime verification"]
    VERIFY --> IMPROVE["Post-incident review and detection improvement"]
    IMPROVE --> BASE
```

This diagram illustrates a logical workflow, not an out-of-the-box automated SIEM/EDR product. Each step requires owners, evidence, policies, and failure handling.

### 42.5. Six Principles to Remember

**One — Anomalous behavior must bind to identity.** IP/port alone is not enough. Use Pod UID, container ID, ServiceAccount/cloud principal, process lineage, image digest, node, and timestamp to accurately identify the workload.

**Two — Baselines must reflect business purpose.** New egress could be a partner integration; high CPU/GPU could be ML training; high fan-out could be service mesh traffic. Compare by workload, release, schedule, owner, and approved dependency map.

**Three — Detect lateral movement across both data plane and control plane.** CNI/flow logs reveal connections; Kubernetes audit reveals API actor/verb/resource/result; runtime telemetry reveals the process. A denied API request is an attempted action, not successful access.

**Four — Cryptomining requires multiple independent signals.** Sustained CPU/GPU anomaly is one signal. Combine process/image provenance, egress/DNS, job/run ID, and identity. Never run a miner to test, and never auto-kill legitimate workloads solely for high compute.

**Five — Detection quality depends on telemetry health.** Sensor coverage, event loss, sampling, clock drift, privacy/redaction, and pipeline latency must be visible. Zero alerts when a sensor stops reporting does not mean the system is safe.

**Six — Containment must be scoped, approved, and evidence-preserving.** Block exact destinations/identities, quarantine workloads, or isolate nodes based on evidence and risk. Preserve logs, scope blast radius, recover with trusted images/identities, and run regression tests.

### 42.6. Conclusion

**Detecting unusual connections, lateral movement, and cryptomining is a problem of correlating multiple telemetry sources by identity and behavior—not hunting for a single IP, process name, or CPU threshold.** CNI/flow logs, DNS/proxy, service mesh, runtime process events, Kubernetes audit, cloud IAM, and CPU/GPU metrics each answer one piece of the puzzle. When normalized and correlated by Pod UID, ServiceAccount, image digest, node, and event time, they form an investigable timeline.

In **DEVSECOPS_CONTAINER_SECURITY**, a reliable runtime monitoring workflow follows the chain: **inventory assets and dependencies → build per-workload baselines → collect telemetry with integrity/privacy → detect egress and east-west anomalies → correlate process/API/resource context → classify confidence/severity → IR-approved containment → eradication/recovery → regression tests and detection improvement**.

**Closing question:** *Which workload generated this behavior, does it align with its function and granted permissions, what evidence shows whether access succeeded, and what is the narrowest action to reduce risk while preserving evidence?*

