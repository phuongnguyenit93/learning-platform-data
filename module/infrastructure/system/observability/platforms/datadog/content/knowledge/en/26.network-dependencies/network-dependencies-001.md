# Distinguishing Cloud Network Monitoring and Network Device Monitoring

When an API is slow, the application team needs to know which service is calling which, which flow has increased latency, and which connections are failing. When an uplink is unstable, the network team needs to know which device is affected, which interface is seeing increased errors, or which bandwidth is near its limit. The two perspectives are related but require different data sources.

In Datadog, **Cloud Network Monitoring (CNM)** focuses on communication between endpoints and workloads; **Network Device Monitoring (NDM)** focuses on network devices along with their interfaces and status. This lesson belongs to the **Network and Dependencies** chapter, guiding how to choose the right perspective, understand limitations, and combine data for investigation. The topologies, service names, and figures in this lesson are hypothetical examples, not data collected from a real system.

## 1. Start from the operational question

Do not choose a product solely because the system is on cloud or on-premises. Specify what needs to be explained:

| Question | Perspective to prioritize | Next evidence |
| --- | --- | --- |
| Which endpoints is the orders service communicating with? | CNM | Workload tags, client/server direction, and time |
| Is the flow from a group of pods to the database abnormal? | CNM | TCP, traffic volume, metadata, and APM/DBM |
| Does the switch have interface errors or near-saturated bandwidth? | NDM | Counters, throughput rate, status, and profile |
| Does the router or firewall have a hardware issue? | NDM | Supported device metrics, traps/logs |
| Which traffic is consuming the uplink? | Flow records from the device if available | NetFlow Monitoring and interface metrics |
| Which hops do packets traverse, and where does the path change? | Network Path or appropriate path measurement | Source perspective, protocol, and response limitations |
| Why did a request return HTTP 500? | APM, logs, and application data | Network may be one contributing component |

A good question contains the target, scope, and time. "Is the network broken?" is too broad. "Did connections from orders in zone A to database B show increased RTT after 10:00?" can be verified with concrete data.

## 2. Brief comparison of the two perspectives

| Criterion | Cloud Network Monitoring | Network Device Monitoring |
| --- | --- | --- |
| Primary targets | Endpoints, hosts, containers, services, and communication | Routers, switches, firewalls, physical or virtual appliances |
| Unit of analysis | Client–server pairs and tag-based groupings | Devices, interfaces, components, or managed objects |
| Typical sources | Host-level connection observation and metadata | SNMP polling, vendor APIs, and supplementary sources |
| Where is the Agent typically placed? | On supported hosts/workloads to be observed | Collector with management reachability to devices |
| Strong questions | Who communicates with whom, and how do traffic and connections fluctuate? | Are devices/ports healthy and do they have remaining capacity? |
| Typical map | Observed communication relationships | Collected device/interface relationships |
| What needs supplementation | Request logic, hop path, and unobserved network segments | Application context and detailed traffic if flow data is absent |

This is a way to pick a starting point, not a closed feature list. Each product has integrations and extensibility; verify support for your current environment and version before designing a deployment.

"Cloud" in CNM does not mean it can only be used for machines in a public cloud. "Device" in NDM also does not mean it is only for physical hardware in a data center. The target objects and collection mechanism determine the fit.

## 3. How does CNM organize communication data?

CNM aggregates connection data at the IP, port, and process levels into relationships between meaningful endpoints such as services, containers, hosts, or availability zones. Tags help operators read traffic according to system structure rather than IP addresses alone. [Datadog: Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

For example, an infrastructure has three workload groups:

```text
orders-api -> inventory-api
orders-api -> orders-db
orders-api -> external payment service
```

From the application perspective, these are dependencies. From the host perspective, they are represented by connections with specific addresses and ports. When tags and metadata are complete, users can group many ephemeral pods into a single easier-to-track entity.

A communication edge only indicates observed activity between two ends under the current collection method. It does not by itself confirm that a business transaction succeeded, that a request was processed properly, or that the system always depends on that edge. A backup job can also generate heavy traffic without being on the direct API request path.

## 4. How does NDM organize device data?

NDM provides visibility into network devices and interfaces: status, traffic, utilization, and metrics supported by the device/profile. The Agent typically runs on a collector with reachability to the device, rather than being installed like regular software onto each switch. [Datadog: Network Device Monitoring](https://docs.datadoghq.com/network_monitoring/devices/), [NDM Setup](https://docs.datadoghq.com/network_monitoring/devices/setup/).

Example of a network group to monitor:

```text
switch-rack-a
  uplink-1: status, byte rate, errors, discards
  access-ports: connected devices and utilization

edge-firewall
  device status, resources, interfaces, and supported events
```

Not every device provides the same metric set. A profile identifies the model and maps the required managed objects; some indicators only exist on specific vendors, firmware versions, or configurations.

A management interface still responding does not prove all traffic passing through it is healthy. A data-carrying interface can fail while the management plane remains healthy. Conversely, a collector failing to read SNMP does not by itself prove the device has stopped forwarding traffic.

## 5. CNM data sources and deployment prerequisites

On supported Linux systems, CNM uses observation mechanisms such as eBPF; on Windows, it uses an appropriate network driver. Kernel, Agent, container runtime, and managed platform requirements differ. Some environments have specific deployment methods, so do not take one permission recipe from a Linux host and apply it to every cluster. [Datadog: Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Having the Agent installed for basic metrics does not prove that `system-probe` or the network component is operational. You must check effective configuration, collection status, permissions, and an identifiable test flow.

Host-based collection creates clear observation boundaries: if a workload or environment is unsupported, lacks the required collector, or the path lies outside collection scope, data may be missing. Traffic to an endpoint without the Agent installed can be seen from the observed side, but metadata depth and two-sided details may differ.

Prepare sufficient collectors to observe critical communication paths. A trial install on a single machine without representative workloads is usually insufficient to evaluate the value of a dependency map.

## 6. NDM data sources: polling, API, and events

SNMP polling reads managed objects periodically. The Agent needs reachability to the management address, credentials, and an appropriate profile. NDM supports SNMP v1/v2/v3; available metrics also depend on the objects exposed by the device. [Datadog: SNMP Metrics](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/).

Vendor API integrations can collect from a controller or manager. That source has its own authentication lifecycle, API rate limits, latency, and device scope; do not assume results from SNMP and API are always identical.

SNMP traps are notifications sent by a device when an event occurs. They can supplement short-lived changes between polling intervals, but do not replace the full metric series. Both sender, receiver, and network path must be configured; enabling polling does not automatically enable the trap receiver. [Datadog: SNMP Traps](https://docs.datadoghq.com/network_monitoring/devices/snmp_traps/).

Syslog and configuration data, if collected through a supported path, also help explain changes. "NDM detected the device" does not mean all supplementary sources are enabled. Validate each source and explicitly document which parts are missing.

## 7. Two map types do not share the same meaning

```mermaid
flowchart TB
    subgraph Workload_view[CNM: observed communication]
        A[orders-api] --> B[inventory-api]
        A --> C[orders-db]
    end
    subgraph Device_view[NDM: device and interface relationships]
        D[Rack switch] --- E[Aggregation switch]
        E --- F[Firewall or router]
    end
```

The two diagrams may relate to the same live traffic but do not automatically map one-to-one. An `orders→database` edge may traverse multiple hops; a single uplink may carry traffic for hundreds of services.

Device Topology Map relies on topology data provided by devices; prerequisites such as LLDP/CDP and SNMP must be met according to the documentation. It is not a record of the actual path of every packet. [Datadog: Device Topology Map](https://docs.datadoghq.com/network_monitoring/devices/topology/).

Similarly, a CNM map does not automatically draw the exact sequence of physical ports between two workloads. Asymmetric routing, overlays, NAT, load balancers, or firewalls may require additional evidence to map.

When handing over map screenshots, state clearly what relationship the edges represent. Avoid calling every diagram with nodes and edges "the entire network topology" without stating its source and boundaries.

## 8. Distinguishing network metrics from application metrics

In CNM Network Analytics, there are views for volume, throughput, TCP retransmits, and RTT by selected endpoint pair or data group. Unresolved metadata may appear as unidentified, which does not mean there is no traffic. [Datadog: Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

Read quantities within the same scope:

| Metric | Can help reveal | Does not by itself prove |
| --- | --- | --- |
| Throughput/volume | Observed data volume over time | Number of successful business transactions |
| TCP RTT | Transport-layer round-trip characteristics per measurement method | Total API latency |
| Retransmissions | TCP is retransmitting data | Exact packet loss rate on a specific port |
| Connection failures | Collected connection failure groups | All HTTP errors or application logic failures |
| DNS metrics | Observed DNS query characteristics | Every name resolution mechanism of all workloads |

Low RTT can still accompany a very slow API caused by database, CPU, or pool waiting. Increased RTT can reinforce a network-related hypothesis, but does not point out which router has a fault.

Retransmissions have multiple contexts such as packet loss, congestion, or link behavior. Cross-check send rate, timing, endpoints, and device data before blaming a single hop.

## 9. Reading interface metrics alongside real capacity

NDM typically provides an interface-level view, but the counter and unit of each metric must be verified. A cumulative byte counter differs from a bytes-per-second rate. Physical port speed differs from provisioned circuit bandwidth or shaping limits.

For example, a 1Gbps port connects a circuit provisioned for only 100Mbps. If a dashboard uses 1Gbps as the denominator, 90Mbps of traffic looks like 9%; relative to the 100Mbps circuit, it is already 90%. Utilization metrics require a denominator suited to the operational goal.

Units must also be consistent: bytes/second multiplied by eight equals bits/second before applying corresponding prefixes. Do not compare an MB/s widget directly against an Mbps threshold using the raw number.

Errors and discards values are clues according to device definitions. Do not equate every discard with a bad cable; queue policy, congestion, or other underlying mechanisms may be involved. Distinguish admin down, operational down, and the expected state of unused ports.

Counters can reset after a reboot or interface change; identifiers/ifIndex can change depending on the device. Verify the source and rate calculation method before interpreting an anomalous spike as a real traffic incident.

## 10. NetFlow Monitoring differs from CNM connection data

Datadog NetFlow Monitoring receives flow records from capable exporting devices, such as NetFlow, IPFIX, or sFlow via supported paths. It is useful for analyzing top talkers and traffic through devices/interfaces. SNMP collection is not strictly required to receive flows, though device metadata can add value. [Datadog: NetFlow Monitoring](https://docs.datadoghq.com/network_monitoring/netflow/).

The word "flow" is used in multiple contexts. CNM has connection data from the host perspective; NetFlow has records exported from devices. Do not assume enabling CNM means devices are sending NetFlow, or enabling SNMP polling means traffic details are already available.

Flow exports may have sampling, timeout/flush intervals, and differing interface scopes. When comparing volume against interface metrics, understand filters, ingress/egress direction, and which portion of traffic the records represent.

Do not sum volumes from CNM, flow exports, and interface counters as three independent sets. The same data may be observed at multiple locations, even across multiple hops. Choose the source fitting the question and reconcile with explanations to avoid double counting.

## 11. What do Network Path and APM add?

Network Path serves path measurements from a probe source to a destination. It can supplement hop information and measured path characteristics according to configuration, differing from observed workload communication data. Scheduled/dynamic test features should be checked against the actual version and setup. [Datadog: Network Path Setup](https://docs.datadoghq.com/network_monitoring/network_path/setup/).

A hop not responding to probes does not by itself prove it is dropping application traffic. A device may rate-limit or omit responses for the probe type used. The measured path may also vary by protocol, source, time, or route.

APM helps inspect requests, spans, and dependencies at the application layer when instrumented. It answers questions such as SQL wait time or HTTP errors, but does not automatically provide all switch port counters. CNM can see connections where the application is not yet instrumented, yet it does not replace all request semantics of APM.

Keep each source in its proper role: APM for request context, CNM for workload communication, NDM for device health, NetFlow for device-exported traffic, and Network Path for path measurement. There is no need to enable everything if the current question already has sufficient evidence.

## 12. Tags and identity determine data correlation capability

For CNM, verify that endpoints carry the right service, environment, cluster, namespace, or zone tags used by queries. Missing metadata can cause traffic to appear under raw IPs or unresolved groups. Do not remove that traffic from the investigation simply because the labels look messy.

For NDM, manage device identity, site/location, role, vendor/model, and interfaces. Overlapping management addresses in two isolated networks must be distinguished in an appropriate namespace/identity design. A collector's name should not be mistaken for the name of every device it polls.

Example self-designed catalog for coordinating two teams:

```text
workload group: orders-api / staging / cluster-a
network area:  staging-rack-a
uplink owner:  network-platform
collector:     collector-staging-01
```

The catalog only suggests connection points; it does not prove every `orders` packet traversed a specific interface. Assigning that relationship requires topology, routing, flows, or other appropriate data.

Keep tag cardinality controlled. Do not add request IDs, session IDs, or arbitrary full DNS names into custom metric tags. Granular identifiers belong in appropriate lookup sources and must comply with allowed data scope.

## 13. NAT, proxies, load balancers, and service meshes create boundaries

Traffic from an application may pass through a proxy or sidecar, have its IP translated by NAT, and then reach a load balancer. A host-level observation may see the nearest peer or a system-resolved identity, depending on collection capability and metadata.

Investigate by drawing each segment:

```text
Application -> sidecar/proxy -> load balancer -> backend
```

Confirm which source sees which segment. Do not infer a single proxy endpoint represents every backend behind it; nor assign a shared public IP to one specific service without identifying data.

Encryption does not erase all observable connection information such as addresses and traffic volume, nor does it guarantee visibility into request contents. Protocol, TLS termination, and instrumentation placement determine what semantics are available. Do not treat CNM as a system that automatically decrypts all payloads.

For UDP or protocols without TCP-like characteristics, do not apply TCP RTT/retransmission interpretation verbatim. Capabilities and metrics may differ; inspect actual workload data rather than letting one TCP table represent the entire network.

## 14. Scenario for choosing CNM as the starting point

After a deploy, only the `orders` pod group in one zone calls `inventory` more slowly. The network team sees no uplink errors reported. The initial question is which workload group is affected and where the traffic goes.

A workflow can filter environment, client workload, and destination in CNM; break down by zone/host if real tags exist. Read collected throughput, RTT, retransmits, and connection failures in the same window. Link error traces to determine request impact.

If only one group of hosts has network anomalies, check configuration, routing, DNS, policies, or resources of that group. If RTT is normal while traces show `inventory` processing taking longer, pivot to the application/database based on the evidence.

NDM does not need to be the first stop if there is no specific device issue, though it can be added when affected flows traverse a common network area. "NDM has no alerts" does not rule out an incident because polling, scope, and metric types have limits.

## 15. Scenario for choosing NDM as the starting point

Multiple applications degrade simultaneously when traversing a network region. A dashboard shows a device with interface flapping or rising errors. The initial question is device/port health and blast radius.

Open the specific device/interface over time. Check status, traffic, errors/discards, true capacity, and change events if collected. Cross-check the peer device, topology, and viewable configuration events.

Then use CNM to narrow down the affected workload group and APM to identify affected requests/business operations. Flow records can be added to identify sudden traffic spikes on that path. A high utilization chart is only one piece of evidence; queues, policies, and device-provided metrics still need review.

Do not change routing, reset an interface, or reboot a device based on a single metric line. The output of the observation step is a hypothesis and scope clear enough for operational action under established procedures.

## 16. Combining both perspectives in one investigation

Suppose at 09:40, APIs from site A to services in site B start timing out. CNM shows related endpoint pairs experiencing increased RTT/retransmits. NDM shows discards rising concurrently on the site A uplink; flow records capture a backup job consuming extra traffic.

The chain of evidence may support a bandwidth contention hypothesis on that network segment. However, verify source scope, traffic direction, circuit speed, and timing before concluding. All three curves rising together does not automatically rule out another common cause.

Reports should state confidence levels:

```text
Confirmed: communication group A->B and the designated uplink
show anomalies in the same window; backup job increased traffic in collected records.

Unconfirmed: whether all timeouts traverse that uplink;
impact of throttling the backup job has not yet been verified.
```

If permitted to test a change, keep the scope small and define stop conditions. Monitor both network metrics and application outcomes after the change. An interface clearing its discards while the API still times out indicates another part of the cause remains to be investigated.

## 17. Build a coverage matrix before broad rollout

| Component | Where does CNM observe? | Where is NDM/device source? | Gaps to document |
| --- | --- | --- | --- |
| Application VM | Supported hosts | Network region devices if available | Hosts without network collection enabled |
| Kubernetes | Nodes/workloads per supported path | Underlay via manageable devices | Overlays/metadata and uncovered nodes |
| Managed database | Typically from client side and available metadata | Appropriate API/cloud metrics | Cannot install Agent on provider-managed hosts |
| Switch/router | Do not assume CNM workload Agent exists | SNMP/API/profile | Unsupported models or metrics |
| External SaaS | Client-side view if observable | Typically no management access to target devices | Provider internal network out of scope |

This is a planning template, not a support guarantee for every platform. Fill it in according to actual versions, permissions, and configurations. Every gap should be recorded as an investigation limitation, not as a zero value.

Especially in tightly managed or serverless environments, do not assume permission to deploy required host components. Choose a supported path or alternative source and re-evaluate which questions can be answered.

## 18. Minimal test configuration sketch

Conceptual example for CNM on a Linux host meeting prerequisites, in the corresponding `system-probe` configuration:

```yaml
network_config:
  enabled: true
```

These three lines only represent a feature flag, excluding Agent installation, permissions, kernel compatibility, restart procedures, or container specifics. Consult the official deployment guide for your environment before applying.

For NDM, example of an SNMPv3 lab device in the SNMP check configuration:

```yaml
init_config:
  loader: core
  use_device_id_as_hostname: true

instances:
  - ip_address: '192.0.2.10'
    snmp_version: 3
    user: 'dd_monitor_lab'
    authProtocol: 'SHA256'
    authKey: 'ENC[lab_snmp_auth]'
    privProtocol: 'AES'
    privKey: 'ENC[lab_snmp_priv]'
    tags:
      - env:lab
      - location:lab-a
```

The IP belongs to an illustrative range, not a reachable device. Credentials, algorithms, and read views must match the device; a secret backend must be configured to resolve `ENC[...]`. SNMPv3 requires configuring the authentication/privacy modes supported by both sides, not merely changing the version number in YAML.

Configure only one authorized target in the initial test. Autodiscovery is an active scoped scan/collection operation; do not open up the entire network just because the tool supports automatic discovery.

## 19. Permissions and data to manage

CNM may require system components and host observation privileges. NDM requires a management path, SNMP credentials, or vendor API tokens. Both involve telemetry egress paths to Datadog and user permissions to view ingested data.

Permissions for read-only monitoring do not mean the data is benign. IPs, hostnames, service relationships, device names, locations, and topologies can describe internal architecture. Review collection scope, secret storage, and viewer access before expanding.

Keep credentials dedicated to monitoring, restricting network sources and managed objects where devices allow. For secrets, use the Agent's supported mechanism; a placeholder does not protect a password already written into logs or a code repository. [Datadog: Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Diagnose with just enough data. Packet capture or deep debugging may be necessary in a separate investigation but carries different costs, permissions, and data exposure; do not enable it broadly as a default step to distinguish CNM from NDM.

## 20. Dashboards and monitors aligned with required actions

Prepare one widget group for application impact, one for workload communication, and one for related devices. Clearly document sources, units, windows, and filters. Do not place host throughput next to interface rate and treat them as two numbers that must match exactly.

CNM monitors can target endpoint pairs or communication groups based on the issue to detect. NDM monitors can track devices/interfaces, status, and capacity. Thresholds must reflect role: a standby port that is administratively down may be expected, unlike an active uplink dropping on its own.

Account for polling intervals, flow export timing, and telemetry latency. A brief event may fall between two polling cycles; traps or other sources only help if collected properly. Missing data needs dedicated handling so a stopped collector does not appear as a healthy device.

Do not alert on every new edge without context. Deploys, autoscaling, and legitimate batch jobs can create new relationships. Choose alerts with clear owners and verification steps, and validate them on representative data before using them for paging.

## 21. Lab practice for distinguishing in a lab environment

Prepare two observable hosts/workloads and, if available, one lab device supporting an appropriate management source. You do not need to own a physical switch to complete the conceptual part; illustrative data can be used while clearly marking the NDM portion as unverified.

### Step 1: Choose the question and scope

CNM example: confirm workload A communicates with B and an external target. NDM example: confirm the collector reads the correct lab device/interface. Record owner, addresses, sources, timing, and allowed target count.

### Step 2: Check collection prerequisites

For CNM, confirm platform, Agent, and network component per the appropriate guide. For NDM, confirm management route, SNMP/API, credentials, and profile. Do not fix an error by opening up all permissions or network scope.

### Step 3: Generate small, identifiable activity

Send a limited number of requests between A and B, recording timestamps and workload names. Do not induce packet loss, saturate uplinks, or flap interfaces on shared systems just to produce an anomalous metric curve.

### Step 4: Read both screens against the question

In CNM, locate the communication and correct tags; record volume and actual metrics. In NDM, check device identity, interfaces, status, and related metrics. Annotate areas without data instead of treating them as zero.

### Step 5: Explain one limitation

Pick one thing that cannot yet be known, such as CNM not confirming a specific physical port, or SNMP not showing which service generated the traffic. Propose the right supplementary source to collect without enabling it if outside lab scope.

### Step 6: Wrap up

Stop the test request source, revert unneeded debug/configurations, and verify the collector retains only the agreed targets. Save the evidence and limitations table. The learning outcome is choosing the right perspective, not enabling as many features as possible.

## 22. Handoff documentation template

```text
Operational question:
  Target, impact, and time window:

Chosen perspective:
  CNM / NDM / supplementary sources and rationale:

Collection scope:
  Host/workload or device/interface:
  Agent/platform/profile/protocol:
  Confirmed tags and identity:

Evidence:
  Observed communication or status:
  Metric, unit, direction, and aggregation:
  What type of relationship the map depicts:

Limitations:
  Unresolved endpoints, uncovered devices/path segments:
  Polling/sampling/export delay and missing data:

Next steps:
  Hypothesis to verify, supplementary sources, and owner:
  Stop/rollback conditions for test configurations:
```

Distinguishing CNM and NDM means choosing sources by the question: workload communication or device/interface health. When combining them, keep the source, time, and scope of each piece of evidence clear to turn a broad network symptom into a testable, actionable investigation.
