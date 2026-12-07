# Collecting JMX with JMXFetch

A Java application may show normal CPU usage while thread count rises steadily or processing time degrades alongside memory pressure. Infrastructure metrics show machine status, whereas JVM data and Java components may need to be read via JMX.

**JMXFetch** is the component Datadog uses in supported JMX collection flows to read MBean data and convert it into metrics. It helps bring indicators such as threads, memory, garbage collection, or the state of Java systems exposing MBeans into the same observability context.

This lesson explains the collection path, attribute-selection configuration, JMX/RMI prerequisites, and verification methods. Examples are scoped configuration snippets; security requirements and connection options must be checked against the actual JVM, integration, and Agent versions.

## 1. Learning objectives

After this lesson, you can:

- Distinguish JMX, MBean, attribute, and JMXFetch.
- Describe the data path from JVM to Datadog metrics.
- Identify the Java runtime requirement where the collector runs.
- Write a configuration selecting numeric attributes with a bounded value set.
- Distinguish the RMI registry port from the connection address advertised by the registry.
- Verify authentication, TLS, read permissions, and collected data.
- Control metric count, cardinality, and collection load.

You should know that Java runs in a JVM, Agent checks have `init_config` and `instances`, and metrics can carry tags. This lesson does not require opening JMX on a production service.

## 2. What types of data does JMX provide?

JMX (Java Management Extensions) is a management and observability mechanism in the Java ecosystem. A JVM or application can register MBeans in an MBean server.

### MBean

An MBean is a managed object with a name and exposed members. Object names usually consist of a domain and key-value property pairs.

Example:

```text
java.lang:type=Threading
```

Here:

- `java.lang` is the domain.
- `type=Threading` describes the JVM thread management object.

### Attribute

An attribute is a property readable from an MBean according to source permissions and capabilities. For instance, `ThreadCount` is the number of live threads in the JVM at read time per that indicator's semantics.

A numeric attribute can be converted into a metric when properly configured.

### Operation

An MBean can also expose operations. Some operations mutate state. Observing metrics does not imply needing permission to execute every administrative operation.

Collection permission design must be based on actual read needs. Do not grant broad control privileges just because one MBean cannot be read.

## 3. Where does JMXFetch sit in the data path?

An Agent JMX collection model can be pictured as follows:

```mermaid
flowchart LR
    A[Application JVM: MBean server] -->|Configured JMX connection| B[JMXFetch in Agent environment]
    C[Instance config and attribute selectors] --> B
    B --> D[Agent metrics pipeline]
    D --> E[Destination Datadog site and organization]
```

Internal communication and packaging depend on deployment. The key point is having a component that reads MBeans, configuration that maps data to metrics, and a forwarding path to Datadog.

### Source JVM differs from collector runtime

The Java application has its own JVM. JMXFetch also requires a compatible Java environment where it runs, according to the supported packaging.

Java already present in the application container does not prove the Agent container has the runtime JMXFetch needs. For container Agents, choose an image or runtime-provisioning approach that supports JMX for your deployment. Do not assume all image variants contain the same components.

Verify compatibility across the collector runtime, Agent version, and integration—not only the application's Java version.

### JMX metrics differ from APM traces

JMXFetch reads states or counters exposed by MBeans. It does not by itself describe per-request paths, every method call, or all business errors.

APM tracing requires appropriate instrumentation in the application. JMX data adds JVM context to correlate with latency and errors observed via APM.

## 4. Built-in integration or custom JMX configuration

If the Java technology already has a suitable integration, prioritize checking that integration's configuration and metric list. It may already define the MBeans and attributes to collect.

Custom configuration is useful when the application exposes custom MBeans or you have a requirement not covered by existing metric sets.

Before adding metrics, specify:

```text
Operational question:
MBean containing the info:
Attribute to read:
Type and unit:
Metric alias:
Tags to keep:
Required cadence:
```

Do not read every MBean simply because it can be listed. A Java system can expose many objects and attributes that serve no current operational goal.

## 5. Semantically minimal custom JMX configuration

The following example selects two numeric attributes from the thread-management MBean:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: false
  conf:
    - include:
        domain: java.lang
        type: Threading
        attribute:
          ThreadCount:
            alias: lab.jvm.thread_count
            metric_type: gauge
          DaemonThreadCount:
            alias: lab.jvm.daemon_thread_count
            metric_type: gauge

instances:
  - host: jvm-lab.internal
    port: 9010
    user: jmx_monitor
    password: ENC[jmx_monitor_password]
    tags:
      - env:lab
      - service:java-jmx-lab
      - project:jmx-learning
```

This is an illustrative snippet for an Agent-check style JMXFetch configuration. File location, TLS options, and source declarations must follow the integration and version in use.

`ENC[jmx_monitor_password]` only works when a secret backend mechanism is properly configured. It does not generate a password or encrypt the connection on its own.

### Role of each section

| Section | Meaning in example |
| --- | --- |
| `is_jmx: true` | Indicates the config uses the corresponding JMX collection path |
| `collect_default_metrics: false` | Focuses the example on custom selectors rather than adding defaults |
| `conf` | List of rules selecting MBeans and attributes |
| `domain`, `type` | Selects objects within the scope to read |
| `attribute` | Selects attributes and how to convert them into metrics |
| `alias` | Metric name used to identify emitted data |
| `metric_type: gauge` | Represents instantaneous values matching the semantics of both thread metrics |
| `instances` | Individual JMX sources and connection details |

Do not arbitrarily move options between `init_config` and `instances`. Supported placement depends on schema and configuration semantics.

### Choose metric type by semantics

Live thread count is a value that can rise or fall, so `gauge` fits the question in the example. A cumulative counter since JVM startup has different semantics and must be handled appropriately, including across JVM restarts.

Do not pick a metric type merely because an attribute is numeric. You must know whether it is an instantaneous value, cumulative total, duration, or another quantity.

## 6. Simple attributes differ from composite data

Not every attribute is a simple number. JMX can return strings, composite data, tables, or specialized types.

For example, memory info may contain multiple fields such as `used`, `committed`, and `max`. How subfields are selected and turned into metrics must follow JMXFetch configuration capabilities.

Before configuring:

1. Confirm the MBean and attribute actually exist.
2. Check data type and unit.
3. Identify needed subfields if data is composite.
4. Choose an appropriate alias and metric type.
5. Verify output with sample data.

Do not force a status string into a gauge or treat a composite object as a single value without understanding the schema.

## 7. Remote JMX connections often involve RMI

A JMX/RMI connection can involve more steps than opening a single port:

```text
Collector connects to the RMI registry
        ↓
Receives destination info of the JMX connector
        ↓
Connects to the advertised address and port
        ↓
Authenticates, establishes appropriate protection, and reads MBeans
```

You can reach the registry yet still fail to read data if the advertised address is unreachable from where JMXFetch runs.

### Routing settings commonly needed to understand

JVMs with remote JMX management mechanisms may use properties such as:

```text
com.sun.management.jmxremote.port
com.sun.management.jmxremote.rmi.port
java.rmi.server.hostname
```

These names only illustrate routing; they do not form a complete security configuration. You must add and verify authentication, TLS, permission files, or management mechanisms appropriate to the JVM and environment.

`java.rmi.server.hostname` relates to the address advertised to connecting clients. Do not treat it as a firewall rule or assume it is the bind address of every socket.

### Common problem in containers

A JVM might advertise a name or address meaningful only inside its container, while JMXFetch runs outside that network. Mapping a port successfully is not enough if the next hop uses a different address.

Check:

- Where is the hostname in instance config resolved from?
- Where is the registry located?
- Which address and port does the connector advertise?
- Are both hops reachable from JMXFetch?
- Do any NATs, proxies, or network policies interfere?

Do not open access indiscriminately to avoid understanding RMI. Pick controllable ports and addresses, then grant network paths matching actual needs.

## 8. Authentication, TLS, and read permissions are separate conditions

| Layer | Must confirm |
| --- | --- |
| Network path | Where JMXFetch runs can reach the required addresses and ports |
| Destination verification | TLS configuration and certificates match the connection |
| Identity | Account or auth mechanism accepted by the JVM |
| Permissions | Identity is authorized to read the required attributes |
| Collection config | Selectors match MBeans and convert data properly |

### Observability permissions should not open all operations

JMX is a management interface that can include state-mutating operations. The collection account needs appropriate observability permissions, not broad control privileges by default.

Even read-only mode can expose substantial JVM information. Evaluate what data is exposed and who has access rather than treating "read-only" as zero data risk.

### TLS involves JMXFetch's JVM

When the source requires TLS, the runtime making the connection must trust the appropriate certificate and have the required auth configuration. Adding a certificate to another container does not automatically fix JMXFetch's trust.

Trust store option names, connector or registry auth settings, and how they are supplied must follow the integration and version. Do not skip certificate verification to mask an unisolated error.

### Source credentials differ from the Datadog API key

The JMX account is used to read the source JVM. The Datadog API key is used for sending data to the organization. An incorrect JMX password is not solved by rotating the Datadog API key.

Never print passwords or secret parameters into diagnostic logs. Use secret reference names and redacted error messages.

## 9. Checking JMXFetch status

On an appropriate deployment, start with Agent status:

```bash
sudo datadog-agent status
```

Locate the section related to JMXFetch or JMX instances per your version's output. Answer:

- Did the collection component initialize the runtime?
- Were instances recognized and connected?
- Are there authentication, TLS, or RMI errors?
- Do collected metric counts and data match the selectors?
- Are there limits or warnings affecting data?

Do not use still-appearing host CPU metrics as proof JMXFetch is working. Those may belong to a different pipeline.

### Listing commands that assist diagnosis

Some Agent versions provide a `jmx` command group to inspect matched or collected beans and attributes. Check supported options first:

```bash
sudo datadog-agent jmx --help
```

Examples of common operations in the command group:

```bash
sudo datadog-agent jmx list matching
sudo datadog-agent jmx list collected
```

Syntax and check-scoping options must match the version in use. These commands may connect to and read source data; do not treat them as reading only a local status file.

MBean or attribute lists can contain internal details. Collect only the necessary scope and review contents before sharing.

### Matching differs from collected

A selector matching an object does not guarantee all attributes were successfully read and turned into metrics. Distinguish:

```text
Does the object exist?
→ Does the selector match?
→ Can the attribute be read?
→ Is the data type handled?
→ Is the metric created and sent?
```

If metrics are missing, identify the last hop with evidence rather than changing many options at once.

## 10. Confirming data in Datadog

With the example configuration, look for metrics:

```text
lab.jvm.thread_count
lab.jvm.daemon_thread_count
```

Choose the right organization, site, and time range. Cross-check tags such as:

```text
env:lab
service:java-jmx-lab
project:jmx-learning
```

Do not expect thread count to be a constant number. It depends on the JVM, libraries, thread pools, and lab activity.

To verify freshness, observe data samples in a window matching the collection interval. A chart still showing old values or interpolation is insufficient to confirm a fresh read succeeded.

If the instance read data yet metrics do not appear, check forwarding, alias names, tags, view permissions, and filters. If a new alias was recently deployed, historical data may still carry the previous name.

## 11. Cardinality and metric count limits

MBeans can be created per cache, queue, tenant, or application object. Overly broad wildcards can collect vast numbers of attributes and turn dynamic values into tags or metric contexts.

Before broadening selectors:

- How many MBeans match under normal conditions?
- Does the object count grow with users or requests?
- How many metrics does each object produce?
- Which properties become data dimensions?
- Does the integration or configuration have metric count limits to note?

Limits and handling depend on integration and version. Check status and docs for the exact config in use rather than relying on a single universal number across all sources.

### Example of a choice needing care

Suppose a dedicated MBean is created per request with a name containing `request_id`. Collecting all attributes from every such bean can create a constantly growing catalog. For operational metrics, it is usually better to emit counts, durations, or aggregated statuses across a bounded set of dimensions.

Per-request details are better suited to tracing or logs designed for that purpose, subject to appropriate permissions and data policies.

## 12. Collection load and interpreting JVM indicators

Reading JMX consumes resources on both the source and the collector. Short intervals, many MBeans, or expensive-to-compute attributes can increase load.

Choose the interval based on required freshness and source capacity. Measure impact under representative conditions rather than enabling broad selectors on a real system upfront.

### Some readings requiring context

| Observation | What else to check |
| --- | --- |
| Thread count rises | Traffic, thread pools, thread types, and trend over time |
| Heap used is high | How the JVM uses memory, GC activity, and usage after suitable cycles |
| GC counter rises | Units, counter type, JVM uptime, and impact on requests |
| Metric suddenly drops to baseline | Did the JVM restart or did the collection source change? |

A high heap value does not by itself prove a memory leak. A large thread count does not by itself prove a deadlock. JMX provides evidence to form and test hypotheses, which must be cross-checked with logs, traces, and application conditions.

## 13. Fault isolation table

| Symptom | Hop to examine |
| --- | --- |
| JMXFetch fails to initialize | Java runtime in Agent environment, config, and compatibility |
| Cannot connect to registry | Host, port, DNS, and network path from JMXFetch |
| Connects to registry then fails next hop | Advertised RMI address or port and reachability |
| Authentication rejected | JMX account, valid secret, and auth mechanism |
| Certificate error | Trust and TLS config of the connecting runtime |
| Connects but target attribute missing | MBean existence, selector, permissions, and source version |
| Attribute matches but no metric emitted | Data type, conversion rules, limits, and warnings |
| Local data exists yet Datadog is empty | Sending pipeline, alias, site, organization, time, and tags |
| Metric count spikes unexpectedly | Wildcards, dynamic MBeans, and generated dimensions |

Each row is a direction to inspect, not an automatic conclusion. One failure can involve multiple factors, such as both an unreachable advertised address and missing certificate trust.

## 14. Reasoning practice exercise

An application has the MBean `java.lang:type=Threading`. The Agent is in a separate container. A learner configures `host` as `localhost`; the Agent has CPU metrics, yet JMXFetch produces no metrics. After changing `host`, the registry connects, but the connector returns an unreachable internal address.

Answer:

1. Why do CPU metrics not confirm JMXFetch is working?
2. What does `localhost` mean inside the Agent container?
3. Which RMI connection hops must be checked?
4. Where and from which perspective must the advertised address be determined?
5. Which authentication, TLS, and read permission conditions remain to be checked?
6. How do you confirm `ThreadCount` is selected and converted into the right metric?
7. What evidence confirms data reached the right organization?

Next, suppose the learner replaces the narrow selector with a wildcard across all MBeans. State three things to evaluate before applying: metric count, cardinality, and source load.

Your solution meets requirements when it does not open broad permissions or networks just to bypass errors, checks the runtime where collection occurs, and separates each hop before drawing conclusions.

## 15. JMX configuration record template

```text
Application / JVM / environment:
Agent and integration:
Runtime executing JMXFetch:

JMX source:
Registry and connector:
Advertised address:
TLS / authentication mechanism:
Observability identity and secret reference:

Selected MBeans / attributes:
Type and unit:
Alias and metric type:
Tags to retain:
Cadence and expected metric count:

Connectivity evidence:
Collected attribute evidence:
Datadog metric evidence:
Remaining limits or gaps:
```

Do not record passwords, API keys, or sensitive MBean details in the form. Use reference IDs and enough description for an authorized person to reproduce the check.

## 16. Self-check

1. What roles do JMX, MBeans, attributes, and JMXFetch play in the collection path?
2. Why is Java in the application container insufficient to confirm JMXFetch's environment is ready?
3. How do JMX metrics differ from per-request tracing?
4. Why is opening a single registry port not necessarily enough for a JMX/RMI connection?
5. In what role should `java.rmi.server.hostname` be understood?
6. How does matching an attribute differ from successfully reading and generating a metric?
7. Why must metric types be chosen by semantics rather than solely by numeric type?
8. How can MBean wildcards affect cardinality and load?
9. What additional data is needed before concluding high heap usage is a memory leak?

Answer following the chain: source MBean, JMX connection, attribute-selection config, generated metric, and fresh data in Datadog. This perspective adds JVM visibility while keeping permissions, volume, and data semantics under control.