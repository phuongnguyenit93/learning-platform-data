# Collecting Network Devices via SNMP When Needed

An application can communicate slowly even when hosts look healthy. The bottleneck to investigate sometimes lies in a switch, router, firewall, or uplink path traversed by the application. Process-level metrics do not directly reveal whether a physical network port is throwing errors, nearing capacity, or experiencing hardware issues.

SNMP is an appropriate collection path when devices expose required management objects. In Datadog, **Network Device Monitoring**, abbreviated **NDM**, brings device data into the same operational context as infrastructure and applications.

This lesson belongs to the **Network and Dependencies** section of the Datadog curriculum. You will scope SNMP collection, place collectors, configure authentication, check profiles, and read interface data accurately. The goal is adding evidence when network device investigation is needed, rather than polling every OID simply because it can be read.

Product details are referenced as of **2026-11-29**. Before deployment, re-check Agent, firmware, and documentation matching actual hardware.

## 1. Learning objectives

After this lesson, you can:

- Determine when SNMP is needed versus when other signals are required.
- Distinguish the SNMP agent on a device from the Datadog Agent acting as collector.
- Plan the polling connectivity path from collector to device.
- Select suitable SNMP versions, credentials, and read permissions.
- Understand OIDs, MIBs, `sysObjectID`, and the role of device profiles.
- Configure a single device before expanding Autodiscovery.
- Verify interface identity, status, counters, and rates.
- Distinguish unreachable devices, authentication errors, missing OIDs, and profile issues.
- Design actionable monitors with clear owners and device scope.

You do not need hardware from every vendor. A test device or simulated data suffices to practice reading and planning; results not run against real hardware must be recorded as unverified.

## 2. When is SNMP the right data path?

Start by asking:

> Which device state or measurement do I need to know, and does the device expose it over SNMP?

| Need | How SNMP can help per support | Other signals that may be needed |
|---|---|---|
| Know uplink port status | Read interface status | Logs/traps for transitions between polls |
| Track data volume through a port | Read corresponding counters and rates | Flow data to break down contributing sources/targets |
| Check errors or discards | Read interface counters | Logs and device inspection to find root cause |
| Monitor device CPU, temperature, or power | Vendor-supported OIDs and fitting profile | Vendor APIs or management tools |
| Know where an app request slowed down | SNMP adds device context | APM, logs, CNM, or Network Path |
| See how device configuration changed | Cannot infer from polling metrics | Supported configuration management mechanisms |

NDM is designed to observe physical or virtual appliances such as routers, switches, and firewalls. It does not mean you have granular details of every request crossing the device. [Network Device Monitoring](https://docs.datadoghq.com/network_monitoring/devices/).

A switch may forward many types of traffic. Total bytes on an interface reveal aggregate load, yet cannot by themselves tell how many bytes the `checkout` service generated within that mix.

### 2.1. Do not replace every network capability with one protocol

Distinguish:

- **SNMP polling:** collector queries and reads values periodically.
- **SNMP traps:** device proactively sends notifications.
- **Flow data:** provides traffic views based on exporter and pipeline capabilities.
- **Syslog:** carries device logs per configuration.
- **CNM/APM:** observes connections or application activity within supported scope.

These paths complement one another. Setting up polling cleanly does not prove traps, flows, or syslog are arriving.

## 3. Collection architecture: collector sits near the management network

```mermaid
flowchart LR
    C[Datadog Agent as collector] -->|SNMP request| D[SNMP agent on device]
    D -->|SNMP response| C
    C -->|Data per profile| O[Datadog NDM]

    D -->|Traps if configured separately| T[Trap listener]
    T --> O

    A[App metrics and traces] --> I[Joint investigation by time]
    O --> I
```

In the diagram, the word "agent" appears with two meanings:

| Component | Role |
|---|---|
| Device SNMP agent | Software on the device exposing management data |
| Datadog Agent | Collector polling data and shipping to Datadog |

Typically, you do not install the Datadog Agent directly onto a switch or router just to use SNMP. You place a collector where it can reach the device's management address.

Datadog documents SNMP polling on default port 161; the collector ships data to Datadog over HTTPS. Devices can be declared individually or discovered via subnets. [SNMP Metrics](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/).

### 3.1. Collector placement determines vantage point

A collector in data center A and one in cloud B may have differing reachability to the same device.

Record:

- Which site or region the collector belongs to.
- Actual source IP seen by the device.
- Required routing or VPN paths.
- NAT if present.
- Access controls on the device.
- Egress path from collector to Datadog.

A polling error can stem from an interrupted management path even while the device's data plane forwards traffic normally.

Therefore, "collector cannot read SNMP" is insufficient to conclude the device stopped forwarding traffic.

### 3.2. Three distinct connectivity paths

| Path | Direction to check |
|---|---|
| Polling | Collector initiates to device and receives responses |
| Traps | Device sends to chosen listener |
| Datadog shipping | Collector initiates outbound to appropriate site/intake |

Successful `ping` does not prove UDP SNMP works. Testing a TCP port also does not prove the corresponding UDP port responds.

When containerizing collectors, verify actual source IP and network path from the container/host. Never test solely from an admin laptop and assume the collector holds identical access.

## 4. Build an inventory and initial scope

Pick a small group with a clear operational purpose.

Example:

> Poll distribution switches and WAN uplinks at site A to monitor port status, load, and errors affecting internal applications.

Inventory table:

| Attribute | Example content to record |
|---|---|
| Device | Managed name, model, serial if available |
| Address | Management IP and containing network |
| Firmware | Actual version |
| Role | Edge router, distribution switch, or firewall |
| Owner | Team managing the device |
| SNMP | Version, user, or credential reference |
| Collector | Assigned instance and placement |
| Critical interfaces | Port name, alias, role, and bandwidth |
| Signals to collect | Status, counters, CPU, or hardware per need |
| Control group | Devices or interfaces excluded from scope |

Do not use IP as a sole business identifier. Addresses can change or overlap across isolated networks.

Also do not use `sysName` as a unique key if the organization has identically named devices. Retain site context, device identity, and management info together.

### 4.1. Limiting discovery is an operational decision

Before picking a CIDR, verify:

- The range truly lies within assigned scope.
- The collector can route to that exact network.
- Which device group uses which credentials.
- Whether any devices are sensitive to query volume.
- Who owns any newly discovered targets.

A larger subnet does not automatically yield better coverage. It can lengthen scan times, hit unneeded IPs, and complicate troubleshooting.

Exercises should progress from one known IP to a verified small subnet before expanding further.

## 5. OID, MIB, and sysObjectID

| Concept | Meaning |
|---|---|
| OID | Hierarchical address of a managed object |
| MIB | Defines names, types, meanings, and structure of objects |
| Scalar | A single object with a specific instance |
| Table | Collection of rows/columns, such as multiple interfaces |
| sysObjectID | System type identifier advertised by the device |
| Profile | Datadog config selecting data, conversions, and tags |

System objects like `sysObjectID` and `sysName` are defined in standard SNMP MIBs. `sysObjectID` identifies the system type, not the unique serial of an individual unit. [RFC 3418](https://www.rfc-editor.org/rfc/rfc3418).

### 5.1. Reading one OID does not mean reading all of them

A user/view may permit reading system info while restricting other branches. Firmware or models may also omit certain tables.

If `sysName` reads cleanly while interface counters are missing, check:

- Does that OID exist on the device?
- Does the view permit reading it?
- Is a specific context or instance required?
- Does the profile query the right table/column?
- Does the returned type match expectations?

Do not treat every missing-metric issue as a network failure.

### 5.2. Table indexes must tie to the right interface

A counter inside an interface table must link to its matching row. A column name alone is not enough.

Conceptual example:

```text
ifIndex = 12
ifName  = uplink-1
ifAlias = WAN site A
counter = data for interface row 12
```

Across firmware updates, reboots, or config changes, confirm how the device persists interface identity. Never assume a numeric index permanently maps to the same port in all situations.

Keep meaningful names/aliases so on-call engineers recognize ports, while preserving index and device identity for investigation.

## 6. Choosing authentication and read permissions

### 6.1. SNMP version is more than just a number

SNMPv2c typically uses a community string. With SNMPv3, user configs can include authentication and payload protection according to the selected security level.

SNMPv3 does not automatically imply encrypted traffic. You must verify authentication mode, privacy, and algorithms are configured on both sides. The User-based Security Model specifies SNMPv3 message protection capabilities. [RFC 3414](https://www.rfc-editor.org/rfc/rfc3414).

Design table:

| Item | What to align |
|---|---|
| User/community | Credential reference for the right device group |
| Permissions | Read-only OIDs/views needed for the goal |
| Authentication | Whether used, algorithm, and matching key |
| Privacy | Whether used, algorithm, and matching key |
| Context | Device-required value if applicable |
| Source IP | Which collectors the device permits |
| Lifecycle | Who manages credential rotation |

Never use default example community strings in production deployments. Read-only metric collection never requires SNMP `SET` write permissions.

### 6.2. Algorithms must match on both device and collector

A valid key with a mismatched `authProtocol` or `privProtocol` will still fail.

Do not treat AES name variants as interchangeable simply because they contain "AES." Cross-check exact names and support in both firmware and Agent.

Configurations should state choices explicitly rather than relying on defaults unknown to the deployer.

### 6.3. Credentials do not belong in public inventories

In documentation, write:

```text
Credential reference:
  secret vault / managed entry owned by the network team

Do not record:
  actual community strings or auth/privacy keys
```

If using the Agent's secret backend, confirm the backend is configured and readable by the Agent's user. An `ENC[...]` string in YAML works only when the corresponding secret resolution mechanism is present.

## 7. Configure a single device first

An SNMPv3 example in `conf.d/snmp.d/conf.yaml`:

```yaml
init_config:
  loader: core
  use_device_id_as_hostname: true

instances:
  - ip_address: '192.0.2.10'
    port: 161
    snmp_version: 3
    user: 'observability-reader'
    authProtocol: 'SHA256'
    authKey: 'ENC[snmp_site_a_auth]'
    privProtocol: 'AES'
    privKey: 'ENC[snmp_site_a_priv]'
    tags:
      - 'site:site-a'
      - 'team:network'
      - 'env:staging'
```

Addresses and secret names are illustrative only. Substitute an authorized device, algorithms supported by both sides, and prepared credential handling.

Check schemas and parameters against your Agent version. Official sample configs also document loader choices, identity, timeouts, retries, and related options. [SNMP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/snmp/datadog_checks/snmp/data/conf.yaml.example).

### 7.1. Configuration on the collector alone is not enough

The device needs:

- SNMP enabled on the right management interface.
- Exact user or community.
- Views covering objects to read.
- Access controls matching collector source IP.
- Context or special requirements if needed by the model.

The collector needs:

- Network reachability to the device.
- Valid check configuration.
- Active credentials.
- Fitting profile.
- Working egress path to Datadog.

Verify each part to avoid tweaking collector files when the issue resides on the device.

### 7.2. Do not confuse device hostname with collector hostname

`use_device_id_as_hostname` reports metrics/checks under device identity. Official configuration describes device IDs combining namespace and IP in that model.

For networks with overlapping IPs, design contextual namespaces/identities before scaling out. Do not rename namespaces casually after dashboards and monitors rely on those identities.

Changing identity does not alter the physical device, yet makes data appear as a separate object in the tool.

## 8. Profiles determine which data is collected

Datadog uses profiles to describe metrics, metadata, and tags to collect, typically matched via the device's `sysObjectID`. A fitting profile captures meaningful data without manually entering every OID. [NDM Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/).

### 8.1. Three steps to check a profile

1. Verify the device is recognized under the right vendor/model or family.
2. Inspect which profile is applied.
3. Reconcile at least one metric and one interface against device data.

A generic profile can provide a baseline set. It does not guarantee every vendor-specific hardware indicator is included.

If an uncollected vendor OID is needed, state its operational purpose before adding it.

### 8.2. MIBs do not always need compiling on the collector

Profiles can reference numeric OIDs alongside conversion rules. Collection does not require installing and compiling every vendor MIB onto the Agent.

Profile-authoring docs recommend researching device models, versions, and OIDs; MIBs help understand objects yet do not always need bundling as collection artifacts. [Advanced Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/advanced_profiles/).

When writing custom profiles, retain:

- Vendor OID definition source.
- Data type.
- Unit and scaling.
- Scalar/table and index.
- Associated tags.
- Tested models/firmware versions.

Official profile format references document metrics fields, table tagging, and modifiers. [Profile Format Reference](https://datadoghq.dev/integrations-core/tutorials/snmp/profile-format/).

### 8.3. Profile Manager is a conditional option

Datadog provides SNMP Profile Manager with corresponding Agent, Remote Configuration, and management permission requirements. Device scanning and UI-driven profile deployment are distinct capabilities requiring preparation. [Getting Started with Device Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/device_profiles/).

You do not need full device scanning merely to prove polling works for one declared device.

When using scanning or bulk profile changes:

1. Check current firmware requirements and limits.
2. Select a test scope.
3. Review the list of affected devices.
4. Save and deploy the change.
5. Check collection alongside device load.

Editing a shared profile can impact many devices. Do not treat it as a UI tweak on one single device.

## 9. Scaling out with controlled Autodiscovery

Once the first device is validated, select a small subnet within confirmed scope.

Example for compatible current Agent syntax:

```yaml
network_devices:
  autodiscovery:
    workers: 4
    discovery_interval: 3600
    loader: core
    use_device_id_as_hostname: true
    configs:
      - network_address: '192.0.2.0/29'
        snmp_version: 3
        user: 'observability-reader'
        authProtocol: 'SHA256'
        authKey: 'ENC[snmp_site_a_auth]'
        privProtocol: 'AES'
        privKey: 'ENC[snmp_site_a_priv]'
        tags:
          - 'site:site-a'
          - 'team:network'
```

This uses an illustrative documentation IP range. Adjust CIDR, credentials, and concurrency for your environment.

Autodiscovery belongs in `datadog.yaml`, differing from manual device check configuration. Syntax in documentation has version requirements; do not copy modern templates onto older unverified Agents. [SNMP Autodiscovery](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/#configuration).

### 9.1. Discovery interval differs from polling interval

- Discovery interval controls how often the range is rescanned for devices.
- Polling/collection interval controls the check's data-reading cadence for known devices.
- Device scans/profile exploration are separate operations depending on enabled features.

Shortening the discovery interval does not make interface metrics update at that cadence.

When adjusting frequencies, state clearly which operation is changing and why.

### 9.2. Avoid duplicate collection across manual and discovery

If device A has both a manual instance and sits inside a discovery range, verify current mechanisms and configs prevent unwanted duplication.

When multiple collectors reach the same subnet, design ownership explicitly. Do not assume collectors automatically split devices simply because both ship to Datadog.

For redundancy, Datadog supports SNMP active/standby options subject to HA feature requirements. Use a supported design rather than accidentally running two collectors as an unmanaged pair. [High Availability Support](https://docs.datadoghq.com/integrations/guide/high_availability/).

## 10. Reading interface counters accurately

### 10.1. Counters differ from gauges and states

| Type | Conceptual example | Interpretation |
|---|---|---|
| Counter | Total octets received | Cumulative over a defined lifetime |
| Gauge | Temperature or current usage | Value at observation instant |
| Enum/status | Interface state | Status code needing mapping |
| Rate | Increase over time | Must know unit and calculation |

Never sum an octet counter across timestamps and call it total traffic in the interval. That repeatedly adds cumulative figures.

Some Datadog metrics already arrive as rates. Before wrapping another rate function, check metric metadata and meaning.

NDM documentation lists metrics such as `snmp.ifHCInOctets`, `snmp.ifHCOutOctets`, `.rate` variants, interface status, and bandwidth usage by profile. Not every device exposes every catalog metric. [SNMP Metrics Reference](https://docs.datadoghq.com/network_monitoring/devices/data/).

### 10.2. Example calculating from raw counters

Suppose two reads of the same interface occur continuously without discontinuity:

```text
10:00:00: 1,000,000 octets
10:01:00: 61,000,000 octets

Difference:
  60,000,000 octets in 60 seconds

Average rate:
  1,000,000 octets/second
  = 8,000,000 bits/second
  ≈ 8 Mbps in decimal units
```

This is an arithmetic example to build intuition. In Datadog, the profile/check may already emit a rate metric; do not multiply or apply rate again without checking what is displayed.

If a link has a capacity denominator of 100 Mbps, 8 Mbps corresponds to 8% in this illustrative calculation.

### 10.3. Counter resets and wraps

Counters can undergo discontinuity when a device or management entity reinitializes. Finite-width counters can also wrap.

`IF-MIB` includes counter discontinuity indicators; computing deltas must account for them alongside source state. 64-bit counters extend range over 32-bit counters, yet do not eliminate the need to handle resets. [RFC 2863: Interfaces Group MIB](https://www.rfc-editor.org/rfc/rfc2863).

If a later reading is smaller than an earlier one, do not treat it as negative traffic. Check reboots, counter resets, wraps, and how the check handles the source.

### 10.4. Link speed differs from provisioned bandwidth

A 1 Gbps physical port can connect a service circuit provisioned at only 100 Mbps. Using a 1 Gbps denominator makes utilization charts look low even as the circuit nears saturation.

Document explicitly:

- Physical port speed.
- Provisioned service bandwidth or true threshold to track.
- In/out direction from the interface's vantage point.
- Units and any override settings used.

Never copy a speed value from an example while ignoring schema units.

For full duplex, do not assume summing in and out and dividing once by port speed is always right. Both directions must be interpreted against capacity and the operational question.

## 11. Interface status and errors require administrative intent

A planned `administratively down` port differs from an expected-active port going `operational down`.

When designing alerts, record:

| Info | Purpose |
|---|---|
| Intended state | Is it allowed to be down? |
| Port role | Critical uplink or unused access port? |
| Observed state | What does the device currently report? |
| Flapping | Are there repeated transitions in a window? |
| Redundancy group | Are backup paths still active? |

Do not page urgently for every down interface, including unplugged ports.

### 11.1. Errors and discards differ

Errors and discards carry distinct MIB definitions. Do not label every discard as a bad cable or every error as sharing one cause.

Cross-check:

- Interface and direction.
- Rate or counter delta.
- Total traffic over the same interval.
- Queuing/congestion and vendor data if available.
- Related logs or physical link status.
- Configuration or firmware changes.

A tiny ratio on very high traffic versus a rising counter on an idle port require different evaluations.

### 11.2. Do not infer request packet loss from one aggregate counter

An interface discard counter reports what the device counts under that OID definition. It does not directly prove a specific `checkout` request lost packets there.

Linking to application impact requires topology, timing, traffic paths, and fitting supplementary signals.

SNMP narrows the investigation area; it does not provide contents of every packet.

## 12. Traps supplement when polling may miss brief transitions

Suppose a port flaps down and back up between two polling runs. Periodic metrics may miss the full transition.

Traps are device-emitted notifications requiring a separate listener and configuration. Datadog turns SNMP traps into logs, searchable via `source:snmp-traps`. Do not assume they are polling metrics or appear automatically like generic Datadog events. [SNMP Traps](https://docs.datadoghq.com/network_monitoring/devices/snmp_traps/).

### 12.1. Setting up traps is a separate rollout

Verify:

- Which address the device is configured to target.
- Actual listening port.
- Version, community, or user on the trap path.
- Firewall rules from device to listener.
- Port-binding permissions if needed.
- Device identity/namespace correlation.
- Verification log received.

SNMP polling port 161 is not the trap listener port. For example, Datadog can use listener port 9162; choosing privileged ports below 1024 on Linux requires resolving bind privileges per deployment. Never switch the whole collector to `root` just over an unanalyzed port-bind error.

### 12.2. Absence of traps does not always mean no event occurred

The device might not emit that trap type, source config could be wrong, the path blocked, or the listener failed to receive.

Traps also do not replace polling for continuous trends. Design both paths by objective and validate independently.

When ingesting traps/logs, account for volume and retention policies. A flapping link can generate bursts of notifications.

## 13. Validating from source to Datadog

### Step 1: Confirm at the device

The network team confirms:

- Management IP.
- Model/firmware.
- SNMP version and read permissions.
- One OID or data group to check.
- Target interface.
- Status or reading at verification time.

Keep evidence free of credentials.

### Step 2: Check from the actual collector

Use Agent tools where the collector runs:

```bash
sudo -u dd-agent datadog-agent status

sudo -u dd-agent datadog-agent snmp walk 192.0.2.10
```

Address is illustrative. The `walk` command needs matching credentials; when omitted directly, the Agent may look up running configs as supported by the tool. Ensure you do not inadvertently test with different credentials than polling uses.

Datadog troubleshooting docs provide OS/version examples with authentication flags. Never copy real keys into shell histories or shared reports. [NDM Troubleshooting](https://docs.datadoghq.com/network_monitoring/devices/troubleshooting/).

Avoid repeated full walks. Pick a read scope and cadence sufficient to isolate errors.

### Step 3: Inspect check and profile

In status output, inspect the SNMP check, instance, config source, and errors.

`snmp.can_check` distinguishes full collection, failure, and partial operation per configuration. It reports collector-side collection health, not proof that the device is healthy in every aspect. [SNMP Service Checks](https://docs.datadoghq.com/network_monitoring/devices/data/#service-checks).

If the check works partially, identify which OIDs/metrics are missing instead of marking the entire exercise successful.

### Step 4: Cross-check device and interface in NDM

Verify:

- Device matches site and model.
- No unexpected duplicate objects.
- Interface name/alias/index match.
- Fresh data points arrive.
- Appropriate profile matched.
- Status and measurements match the source.

Do not use a device merely appearing in inventory as proof all interfaces and metrics are right.

### Step 5: Compare numbers with identical scope

When comparing against device-native tools:

- Same interface and direction.
- Same time range.
- Same unit.
- Same aggregation.
- Same bandwidth denominator.
- Account for delay and polling interval.

Two rate charts over different intervals need not match point-for-point.

### Step 6: Verify excluded items

Pick a device or interface outside the designed scope. Confirm it is not collected via the new pipeline.

If the device name still appears, distinguish stale data, neighbors discovered via topology, or another collection path.

NDM topology can use LLDP/CDP information; a known neighbor does not prove it is being polled directly. [Device Topology Map](https://docs.datadoghq.com/network_monitoring/devices/topology/).

## 14. Classify errors before editing configurations

| Symptom | Cause group to inspect |
|---|---|
| Timeout, no response | SNMP disabled, routing/ACL, version/credentials, overloaded device |
| Ping works yet SNMP silent | UDP path and SNMP permissions still need checking |
| Wrong digest or decryption error | User, auth/privacy protocol, and keys mismatch |
| System info reads yet table missing | View, context, firmware, OID, or profile |
| Wrong model recognized | `sysObjectID` and profile matching |
| Check OK yet unfamiliar interfaces | Index/name mapping or metadata source |
| Rate shows odd spike | Reset/wrap, sample gap, units, or counter handling |
| Utilization lower than reality | Wrong capacity denominator or wrong interface |
| Two objects for same device | Namespace/identity, manual + discovery overlap, or multiple collectors |
| Polling works yet traps missing | Separate trap path incomplete |
| All devices lose data simultaneously | Collector, shared credentials, or shipping path worth checking |

One timeout is insufficient to conclude a device is down. A profile mismatch should not be "fixed" by opening up all SNMP permissions.

### 14.1. Change one layer based on evidence

A short workflow:

1. Confirm exact IP and collector.
2. Read check errors.
3. Check network path.
4. Verify authentication.
5. Test one known object.
6. Inspect profile and mapping.
7. Check fresh data in Datadog.

Do not change credentials, CIDRs, polling intervals, and profiles simultaneously. If results shift, attributing the cause becomes difficult.

### 14.2. Collectors also require monitoring

Track:

- Agent/check still running.
- Collection duration.
- Errors or unexpected request spikes.
- Collector CPU/memory.
- Whether intervals overrun.
- Shipping path to Datadog.
- Assigned device scope.

Check duration approaching or exceeding the expected cadence points to workload and config review. Raising concurrency can increase pressure on collectors or devices and is not a default cure.

## 15. Managing cost and collection load

SNMP consists primarily of reads, yet large numbers of OIDs, interfaces, devices, and high frequencies can impose significant load.

A sound collection plan covers:

| Decision | Rationale |
|---|---|
| Priority devices | Protect operationally impactful points |
| Monitored interfaces | Avoid alerts on unused ports |
| Metric set | Sufficient to answer operational questions |
| Cadence | Balance freshness and load |
| Discovery | Appropriate range and frequency |
| Profile changes | Validated before broad rollout |
| Collector ownership | Prevent duplicate polling and blind spots |
| Traps/logs | Dedicated purpose and data policies |

Do not slow polling excessively and still expect to catch brief blips. Nor should you poll ultra-fast to substitute for traps or better-suited signals.

Evaluate Datadog usage and collector resources against actual scope. Never estimate costs from a raw IP count in a CIDR; know which devices are discovered, what data is collected, and which products apply.

### 15.1. Profile changes need a lifecycle

When adding vendor metrics:

1. Record the question to answer.
2. Confirm OID, unit, and type.
3. Test on one representative device.
4. Check interface/tag mapping.
5. Measure check duration and load.
6. Apply to the exact device group.
7. Keep a rollback plan if issues arise.

Do not edit default profiles directly where Agent upgrades can overwrite them. For file-based setups, use the documented custom profiles directory. [NDM Profile Configuration](https://docs.datadoghq.com/network_monitoring/devices/profiles/).

## 16. Dashboards and monitors with concrete actions

A minimal site dashboard can include:

- Collection status per device.
- Critical interfaces and intended states.
- In/out rates alongside right capacities.
- Errors/discards by direction and interface.
- Hardware health where device-supported.
- Related traps/logs if configured.
- Links to inventory and owners.

Do not sum site-wide bandwidth across all ports to represent every uplink. Traffic may be counted across multiple interfaces along a path, so ignoring topology risks double counting.

### 16.1. Monitors to keep distinct

| Monitor | Meaning to convey |
|---|---|
| SNMP collection failed | Collector cannot read from device |
| Critical interface down | Observed status deviates from administrative intent |
| Sustained high utilization | Capacity may need inspection |
| Abnormal errors/discards | Inspect interface alongside workload |
| Hardware reports degraded state | Inspect sensor/component and device |
| Collector missing data | Insufficient evidence to judge the device |

Thresholds must reflect baselines, interface roles, and response capability. Do not page for every down port or every single error counter increment.

### 16.2. Losing SNMP differs from losing service

If a management ACL breaks after a change, SNMP may stop while application traffic continues flowing.

Conversely, a device answering SNMP does not prove all forwarding paths and applications are healthy.

Alerts should state precisely:

> Site A collector failed to collect SNMP from device X within the check window.

Then instruct checking the management path, device, and corresponding application impact.

Never wire automated device resets or config changes onto alerts solely because polling failed.

## 17. Scenario: WAN link near saturation yet dashboard looks low

Suppose site A users report slow applications. CNM/APM reveal outbound communication issues needing investigation, yet do not explain uplink state.

The team adds SNMP on the edge router.

### 17.1. Verify identity and data

The team confirms:

- Exact device and WAN interface.
- Counter rate read in the right direction.
- No resets in the window.
- Units understood.
- Profile and timestamps accurate.

Observed speed is around 80 Mbps. The physical port reports 1 Gbps, yet the service circuit is provisioned for only 100 Mbps.

### 17.2. Analyze capacity accurately

With physical port denominator:

```text
80 Mbps / 1,000 Mbps = 8%
```

With the evaluated service denominator:

```text
80 Mbps / 100 Mbps = 80%
```

The two calculations do not contradict; they answer two different questions.

The team records true capacity and configures display appropriately, then checks discards, queues, or available vendor data. They do not conclude every error stems from bandwidth solely from the 80% figure.

### 17.3. Combine signals

| Source | Role |
|---|---|
| SNMP | Device interface load and state |
| Traps/logs | Brief transitions or device notifications |
| Flow data if available | Flows contributing to traffic |
| CNM | Observed communications and dependencies |
| App APM/logs | Request and dependency impact |

After tuning, the team monitors request latency and business outcomes alongside interface load. A cleaner utilization chart alone does not prove users are free of trouble.

## 18. Practice exercise and completion criteria

### Task

Select a network device in an authorized environment.

1. Write the operational question SNMP needs to answer.
2. Record management IP, model, firmware, and owner.
3. Choose the collector along with its real network path.
4. Verify version, user/view, and credential reference.
5. Configure one manual instance.
6. Inspect check, profile, and system data.
7. Pick an interface; cross-check identity and state.
8. Read counters/rates with matching units and window.
9. Record the capacity used when evaluating utilization.
10. Expand discovery only after the small test meets requirements.
11. If traps are needed, validate that path separately.
12. Design dashboards/monitors and document remaining limits.

Do not generate heavy load or bounce production ports just to create data. Use existing state, lab hardware, or environment-approved tests.

### Report template

```text
Operational question:
Site and scope:
Device/model/firmware:
Management address:
Collector and source IP:
SNMP version:
User/view and credential reference:
Profile:
Device identity/namespace:
Interface index/name/alias:
Verified metric/OID:
Type and unit:
Interval and time window:
Capacity denominator:
Counter resets/discontinuities checked:
Traps if applicable:
Reconciliation sources:
Monitor and owner:
Limitations/unverified items:
Next steps:
```

### Completion criteria

The exercise meets requirements when:

- There is a clear rationale for adding SNMP.
- The collector is not confused with the device's SNMP agent.
- Scope and source IP are verified from the real collector.
- Authentication and read permissions are described accurately.
- Profiles and OIDs are checked on the documented model/firmware.
- One interface is fully reconciled across identity, status, and metrics.
- Counters are not confused with rates, nor bytes with bits.
- The capacity denominator reflects the question under evaluation.
- Polling, traps, and other paths track separate validation statuses.
- Alerts point to impacts to inspect along with the responsible team.

The outcome is an operable network device collection path: right device, right measurements, right scope, and enough context to connect with infrastructure and application investigations.
