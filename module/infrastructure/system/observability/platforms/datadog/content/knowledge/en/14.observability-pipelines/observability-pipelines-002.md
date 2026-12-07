# Roles of the Control Plane and Observability Pipelines Worker

When logs from multiple sources need to be normalized, filtered, or routed before reaching their receivers, a pipeline system must solve two distinct jobs: managing configuration and actually processing data.

In the Datadog Observability Pipelines model, the control plane provides pipeline management capabilities according to supported features. The Observability Pipelines Worker is the runtime component deployed in the organization's environment to receive data, apply processing steps, and send to configured destinations.

Separating these two roles makes it clear where changes are decided, where payloads travel, and who is responsible when a hop fails. This lesson examines a logs stream; do not assume every telemetry type or every connector is supported by any given Worker version.

## 1. What are the control plane and data plane?

| Scope | Core question | Role in this lesson |
| --- | --- | --- |
| Control plane | Which configuration should the system run and who may change it? | Designs/manages pipelines, distributes or makes configurations available, and tracks status per product capabilities |
| Data plane | Where does data travel and how is it processed? | Worker receives logs, runs processors, buffers, and sends to destinations |

A valid configuration in the control plane does not prove every Worker has loaded it properly. A running Worker also does not prove logs have reached the destination with the expected content.

```mermaid
flowchart TD
    U[Administrator or configuration workflow] --> CP[Datadog control plane]
    CP -->|Configuration and management info per supported mechanism| W[Observability Pipelines Worker]
    W -->|Status and management telemetry| CP
    S[Log sources] -->|Payload| W
    W -->|Processed payload| D[Configured destination]
```

Management arrows and payload arrows serve different purposes. The diagram does not replace a network and authentication map of a real deployment.

## 2. Role of the control plane

### 2.1. Describing processing intent

A pipeline defines sections such as:

```text
Source receiving data
  → parse/normalize/filter/mask steps per supported capabilities
  → routing conditions
  → target destinations
```

The control plane is where configurations and product-provided operations are managed. Control names, validation methods, deployment, and versioning depend on account features and product version.

What must be preserved in the workflow is a canonical configuration with an owner, scope of application, and verification method.

### 2.2. Change management

A change can modify a filter, service mapping, processor, or destination. It must be evaluated by its data impact, not only configuration validity.

For example, changing a filter can reduce outbound logs while also dropping data needed for a metric or investigation. Changing a unit processor can make durations wrong even while the delivery path stays healthy.

The control plane assists the configuration process; operators still need fixtures, rollout criteria, and a suitable rollback plan.

### 2.3. Observing management status

Status and telemetry from the Worker help show which deployments are active, whether errors exist, or whether configuration drift exists per what the system provides.

You must check the freshness of that information. A status reported before the Worker lost network connectivity does not prove the Worker can currently receive or send data.

### 2.4. Managing change permissions

Someone viewing pipeline health does not necessarily need permission to change destinations or processing logic. Configuration changes can affect both data and delivery scope, so permissions must match the role.

Do not treat an environment tag or a UI filter as an authorization mechanism. Verify the permissions actually enforced per account capabilities.

## 3. Role of the Observability Pipelines Worker

### 3.1. Receiving data from sources

The Worker opens or consumes sources configured via supported connectors. A source may be a route from an Agent, a log protocol, or another intermediary component.

Example model:

```text
Application → Datadog Agent collects logs → Worker → Datadog Logs
```

The Agent and Worker can appear together without doing the exact same jobs. An Agent close to workloads can read files/containers and enrich metadata; the Worker performs centralized pipeline steps by design.

Do not move every Agent function to the Worker by assumption. Infrastructure metrics, tracing, and other capabilities must be evaluated along their respective collection paths.

### 3.2. Executing processors

The Worker applies the steps present in the loaded configuration, such as:

- Parsing supported data structures.
- Normalizing or adding attributes.
- Selecting/filtering/sampling per processor capabilities.
- Masking or transforming content per rules.
- Routing records to suitable destinations.

Steps do not exist automatically just because the Worker is installed. Configuration, input schemas, and meaningful ordering are required.

### 3.3. Managing outbound data streams

The Worker sends to supported and configured destinations. Each destination has its own endpoint, authentication, limits, and responses.

Successful delivery to one destination does not prove all other branches are healthy. A pipeline with multiple outputs must be observed branch by branch.

### 3.4. Consuming real resources

The Worker consumes CPU, RAM, network, and potentially disk depending on buffer/configuration settings. Complex parsing, high volume, or slow outputs can create pressure.

The control plane does not supply compute capacity on behalf of self-deployed Workers. Data plane sizing and availability must be designed for the workload.

## 4. Where does data travel?

The appeal of running a Worker in the organization's environment is the ability to process payloads before they go to the next destination. However, you must map actual data flows.

### 4.1. Log payloads

Payloads travel from the source into the Worker, through processors, and out to the chosen destination. The destination can be Datadog or another supported destination by design.

A masking rule at the Worker only takes effect from that hop onward. If an application or upstream collector already stored the original content, the Worker does not retroactively alter those copies.

### 4.2. Configuration and management telemetry

The Worker also exchanges management information per supported mechanisms: configuration, status, metrics, or related operational metadata.

Do not infer from a diagram that no sensitive data can ever leave the environment. Content in names/tags, telemetry, preview/sampling features, or output destinations must be checked against actual usage.

### 4.3. Secrets

Different credentials may be required for sources, destinations, and management relationships. Supply them using a secret mechanism supported by the deployment/Worker, and never put real values into examples or diagnostic logs.

A key for the control plane does not grant permission to read cloud sources. A destination credential is also not pipeline administration permission.

## 5. Four management responsibilities to separate clearly

| Responsibility | Example work | Owner to identify |
| --- | --- | --- |
| Data contract | Fields, units, event types, and retention conditions | Application/data team |
| Pipeline configuration | Processors, filters, routing, and dependencies | Pipeline management team |
| Worker runtime | Installation, version, networking, resources, and fault tolerance | Platform/operations team |
| Destination | Permissions, endpoints, received data, and limits | Destination owner team |

An organization can combine roles within the same team, but responsibilities still need to be documented clearly. During an incident, knowing who checks the source, configuration, or runtime narrows the issue faster.

## 6. Verifiable configuration rollout flow

```text
Design configuration
  → test fixtures and compatibility conditions
  → make configuration available via management mechanism
  → Worker receives and loads it
  → verify actual loaded configuration
  → verify end-to-end data
```

The exact push/pull configuration mechanism depends on version and deployment method. Do not assume all Workers receive updates at the same time or switch configurations atomically across the fleet.

### 6.1. Desired state vs. actual state

A change record should include:

- Target pipeline/configuration.
- Corresponding Worker version.
- Target Worker group or environment.
- Revision/hash/status information if provided by the system.
- Timestamp when loading was verified.
- Fixtures and results at destinations.

If the control plane displays the new configuration while the Worker has not yet picked it up, the data plane may still be running the previous intent. Do not use those two states interchangeably.

### 6.2. Invalid configurations

Behavior when a configuration is invalid or incompatible must be understood per runtime: rejecting the load, continuing with the previous version, component errors, or other supported behavior.

Do not assume it always automatically rolls back to a good version or always halts safely. Test in a lab and document how to detect and recover.

## 7. Example: Worker processing checkout logs

Suppose a lab source emits:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "request_completed",
  "duration_ms": 1200,
  "auth_token": "DEMO_ONLY_TOKEN",
  "message": "Synthetic checkout completed"
}
```

Pipeline intent:

1. Receive from the right log source.
2. Parse JSON per contract.
3. Keep fields needed for investigation.
4. Mask the synthetic token per a supported rule.
5. Send to the lab destination.

### Role of each part

| Part | What it must do |
| --- | --- |
| Control plane / config workflow | Manage intent, scope, and configuration version |
| Worker | Actually receive, parse, mask, and send records |
| Deployment system | Provide runtime, networking, secrets, and resources |
| Destination | Receive and allow data inspection per policy |

A preview screen showing the right result helps test logic within its scope. You still need to send new fixtures through a real Worker to verify sources, credentials, networking, and destinations.

## 8. Analyzing failure scenarios

### 8.1. Control plane unreachable

You need to know which configuration the Worker is currently running and its behavior when management connectivity is lost per version/deployment. Some designs may continue processing with the existing state under supported conditions, but should not be promised to run offline indefinitely.

Check:

- Does source → Worker → destination data still flow?
- Can the Worker load/change configurations?
- Is management telemetry still fresh?
- Which authentication or operational conditions are affected?

Losing the management path and losing payloads are two phenomena that must be observed separately.

### 8.2. Worker stopped or restarting repeatedly

The control plane may still be reachable while payloads are not passing through the Worker. Check processes, resources, configuration, and runtime events.

If sources were pointed to the Worker and only a single Worker exists, it can become a single point of disruption on the log path. Data plane availability must be designed separately.

### 8.3. Destination slow or rejecting

The Worker can buffer/retry depending on capabilities and configuration. Growing queues, rising latency, or dropped data beyond limits are signals to watch.

With multiple destinations, you need to understand how one slow branch affects other branches. Do not assume branches are completely independent or always have identical backpressure behavior.

### 8.4. Payload does not match schema

A record that fails parsing needs explicit behavior: pass through as-is, route to an error branch, drop, or another option per supported processors. Do not silently drop data that operators rely on.

If a fallback retains raw data, verify the content complies with data policy before sending. A masking rule that only runs after parsing may not cover a raw fallback as intended.

### 8.5. New configuration drops needed data

The Worker may run smoothly and the destination may still receive logs, yet a new filter dropped an entire event type. This is a semantic bug rather than necessarily a process failure.

Use fixtures covering kept, dropped, and transformed records to verify, instead of looking only at runtime status.

## 9. Buffers and backpressure are a data plane responsibility

You need to know whether buffers reside in RAM or on disk, their limits, and behavior when full or when the process stops. No finite buffer can absorb every outage indefinitely.

A simple estimation model:

```text
Additional queued capacity ≈
  max(0, ingress rate - egress rate) × duration
```

If ingress continuously exceeds egress, the queue will grow until the system blocks, drops, or hits configured limits. This model does not include overhead, compression, or actual storage structure.

You must determine what an ACK at each hop guarantees. A source receiving an acknowledgement from the Worker does not prove the record is stored and queryable at the destination.

## 10. Scaling and fault tolerance

### 10.1. Multiple Workers require a source distribution mechanism

Multiple Workers can be deployed using supported patterns. You need to define load balancing, partitions/consumers, or source assignment appropriate for each connector.

Do not spin up multiple Workers reading the same source and assume there will be no duplicate records. Two instances may process the same records if the source design does not partition as intended.

### 10.2. The control plane does not replace Worker HA

An available management service does not provide processing capacity on stopped machines or Pods. Conversely, many healthy Workers do not guarantee users currently have permissions or the ability to push configuration changes when needed.

Design both the management path and data path according to operational requirements.

### 10.3. Failover must preserve data policy

A direct bypass route can skip mandatory masking or filtering on the Worker. Do not use it as a default fallback just to keep logs flowing.

If failover is needed, design an alternative path with equivalent processing requirements or appropriate stop/buffer behavior. You must know which policies remain enforced during a failure.

## 11. Observing the Worker with multiple types of evidence

| Layer | Useful evidence |
| --- | --- |
| Runtime | Process/container, restarts, CPU, RAM, disk |
| Configuration | Loaded version, apply errors, drift from desired state |
| Sources | Receive rate, connection/parse errors, silent sources |
| Processors | Transformed/dropped/error records per available telemetry |
| Buffer | Fill level, data age, backpressure, and dropped data |
| Destinations | Send rate, retries, error responses, and latency |
| End-to-end | Fixtures arrive at the right destination with accurate timestamps/fields/content |

Specific metric or status names depend on the deployment. A Worker dashboard without high CPU is not enough to conclude sources are active; no data might be arriving.

Health telemetry sent over a failing path can also be lost. Retain local inspection capability or suitable complementary operational procedures.

## 12. A deployment contract that can be recorded

Example intent document, not a Worker configuration schema:

```yaml
pipeline_intent:
  owner: observability-team
  scope:
    env: lab
    source: learning-checkout-api
  runtime:
    version: "<CHOSEN_WORKER_VERSION>"
    deployment_source: "<CANONICAL_CONFIG_SOURCE>"
  processing:
    - parse_supported_json
    - validate_required_context
    - mask_synthetic_token
  destination:
    alias: approved-lab-destination
  verification:
    - config_loaded
    - source_receives_probe
    - output_has_expected_fields
    - sensitive_fixture_value_is_masked
```

Intent must be translated into real configuration using the sources, processors, and destinations supported by the version. Do not add a conceptual key into the runtime and expect it to execute on its own.

## 13. Managing secrets, networking, and permissions

Separate three relationships:

1. Sources are allowed to send data to the Worker, or the Worker is allowed to read sources.
2. The Worker is allowed to send to destinations.
3. The Worker/administrators are allowed to participate in the configuration management system.

Each relationship has its own endpoints, authentication, and permissions. Check DNS, TLS, proxies, or network policies from where components actually run.

Do not place keys inside pipeline names, tags, or fixtures. Preview/sampling features must also use approved data so sensitive content scope is not accidentally expanded.

## 14. Common architectural misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| Healthy control plane means logs are flowing | Payloads depend on the Worker, sources, and destinations |
| Installing the Worker means all processing is active | Valid configuration and matching schemas are required |
| Saved configuration means the fleet has loaded it | Actual status must be verified per scope |
| Successful send to one destination means all branches are healthy | Each output must be observed individually |
| Losing the control plane always has the same impact as stopping the Worker | Both paths must have their behavior tested separately |
| Buffers make data loss impossible | Buffers have finite limits and lifecycle semantics |
| Adding Workers automatically avoids duplicates | Sources need an appropriate distribution/consumption mechanism |
| Bypass is always a safe recovery method | It can skip mandatory data processing steps |
| Correct preview means the real path works | Fixtures through real sources and Workers are still required |

## 15. Lab exercise: separating control plane and Worker

In an approved environment, or by design if no runtime is available yet:

1. Draw the configuration/status path and the log payload path separately.
2. Identify where the Worker runs and which sources and destinations are used.
3. Record owners for configuration, runtime, data, and destinations.
4. Pick a synthetic fixture with known expected processing output.
5. Describe the desired state and the evidence that the Worker loaded it properly.
6. Create or design a data test through a real Worker.
7. Verify both output content and metadata, not only process status.
8. Analyze the impact when the control plane disconnects, the Worker stops, and output slows down.
9. Document buffer limits and the policy when data cannot be processed.
10. Propose how to scale/failover while preserving data requirements.

This lesson is complete when you can state who manages intent and which component actually processes each record. Separating the control plane from the Observability Pipelines Worker helps design Datadog pipelines with clear ownership, verifiable changes, and operations grounded in the actual health of both management and data paths.