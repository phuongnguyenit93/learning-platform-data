# Targeting System-Wide, Single-Service, or Single-Instance Destinations

Spring Cloud Bus distributes events via a message broker so multiple Spring Cloud applications can receive the same notification, such as a configuration refresh request. When publishing an event, an operator can select the target scope: the entire system, all instances of one service, or a specific instance.

This scope is specified using a **destination pattern** matched against each application's Bus ID. Patterns limit the blast radius of an event, though they only work accurately when every instance has a clear, unique ID. Distinguish this destination pattern from the exchange or topic name the broker uses to transport events: the two values serve different purposes.

This lesson explains how Spring Cloud Bus identifies instances, how to select broadcast, service-level, and instance-level targets, how to send refresh or Environment changes to the intended scope, and how to secure endpoints and verify events were processed.

After this lesson, you will be able to:

- Distinguish a Bus event's logical destination from the physical exchange/topic on the broker.
- Explain the role of <code>spring.cloud.bus.id</code> and instance ID uniqueness.
- Send events to the entire system, all instances of a service, or a single specific instance.
- Use destination patterns following `PathMatcher` rules.
- Choose the appropriate scope for <code>busrefresh</code> and <code>busenv</code>.
- Inspect the broker, endpoint, IDs, and processing state when events fail to reach the intended target.
- Restrict event-publishing permissions to avoid unintended refreshes outside the required scope.

## 1. What Does Destination Mean in Spring Cloud Bus?

A system may consist of many applications and replicas:

~~~mermaid
flowchart TD
    O["Operator / automation"] -->|"POST busrefresh + destination"| A["One Bus instance"]
    A --> B["Message broker"]
    B --> C["orders-service instance 1"]
    B --> D["orders-service instance 2"]
    B --> E["inventory-service instance 1"]
    B --> F["billing-service instance 1"]
    C --> G["Match destination?"]
    D --> H["Match destination?"]
    E --> I["Match destination?"]
    F --> J["Match destination?"]
~~~

A Bus event can carry origin metadata and a destination pattern. Applications participating in the same Bus receive the event from the broker; each instance matches the destination against its own ID to decide whether to take action.

The destination pattern answers the question: **which instances are requested to process the event?**

It is not an instance's HTTP address, IP, hostname, or a per-application queue name. Operators do not need to call each replica directly. They emit one event onto the Bus and let the logical routing mechanism select matching instances.

Examples:

- <code>**</code>: all instances participating in the Bus.
- <code>orders-service:**</code>: all instances whose Bus ID belongs to the <code>orders-service</code> group.
- <code>orders-service:8082:pod-7</code>: a single instance with this exact Bus ID.

Example strings depend on your system's ID convention. If the actual Bus ID does not have the prefix <code>orders-service</code>, the pattern <code>orders-service:**</code> will not match.

## 2. Bus ID Identifies Each Instance

Each application joining the Bus has an ID distinguishing it from other instances. The key configuration property is:

~~~yaml
spring:
  cloud:
    bus:
      id: orders-service:8082:pod-7
~~~

In this example, <code>orders-service:8082:pod-7</code> illustrates one instance's ID. A common convention combines the application name with the port and a platform-supplied instance identifier.

It can be configured dynamically:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      id: "${spring.application.name}:${server.port}:${INSTANCE_ID}"
~~~

<code>INSTANCE_ID</code> should be supplied individually per replica by the deployment platform, such as pod name, shortened container ID, or an instance index stable for the process lifecycle. If replicas share one ID, a specific destination may match multiple instances or events may be handled ambiguously.

### Do Not Assume the ID Is Only the Application Name

If every replica has ID <code>orders-service</code>, the Bus cannot tell one instance apart from another. Whenever you need to target a single replica, the ID must include a segment that differentiates instances.

Some versions or environments generate the Bus ID automatically from application name, port, index, or a random value. The default structure may vary across versions and deployment environments. In operations, verify the actual ID of each instance; if you need a stable convention, configure <code>spring.cloud.bus.id</code> explicitly.

### Rules for IDs

- Unique across instances participating in the same Bus.
- Stable long enough for operators to target reliably.
- Has a consistent service-name prefix if you want to use service-wide patterns.
- Has a replica-differentiating segment when single-instance targeting is needed.
- Contains no secrets or personal data.
- Does not change arbitrarily across restarts if automation relies on the ID.

## 3. Broadcasting to the Entire System

When you want all instances participating in the Bus to process an event, you can send a broadcast without specifying a destination:

~~~http
POST /actuator/busrefresh
~~~

Or use a catch-all destination pattern when the endpoint supports path destinations:

~~~http
POST /actuator/busrefresh/**
~~~

<code>**</code> is a broad pattern that typically matches every Bus ID. This scope has the widest impact. For shared configuration changes, broadcasting can be appropriate, provided candidates are validated first and results are monitored across all instances.

Illustrative invocation command:

~~~bash
curl -X POST \
  -H "Authorization: Bearer $BUS_OPERATOR_TOKEN" \
  https://config-admin.internal/actuator/busrefresh
~~~

The token in the example is issued by the deployment environment's authentication system. Never write real tokens into scripts in a repository or shared shell history.

Broadcasting does not mean all instances change configuration at the exact same instant. The event is transported asynchronously via the broker; each instance processes it when received and according to its own state.

## 4. Sending Events to All Instances of One Service

When a change applies only to one application, use a pattern scoped to that service's Bus ID prefix.

Suppose instances have IDs:

~~~text
orders-service:8081:pod-a
orders-service:8082:pod-b
orders-service:8083:pod-c
inventory-service:8081:pod-d
billing-service:8081:pod-e
~~~

To refresh every instance of <code>orders-service</code>, send:

~~~http
POST /actuator/busrefresh/orders-service:**
~~~

The pattern <code>orders-service:**</code> matches IDs starting with <code>orders-service:</code> followed by any remainder. Instances of <code>inventory-service</code> and <code>billing-service</code> fall outside this scope.

If IDs are organized by environment, such as:

~~~text
orders-service:prod:pod-a
orders-service:prod:pod-b
orders-service:staging:pod-c
~~~

you can choose a narrower pattern:

~~~http
POST /actuator/busrefresh/orders-service:prod:**
~~~

This is helpful when multiple environments or deployment groups share one Bus. Only use patterns once the ID structure is standardized and match/non-match behavior has been tested.

### Service Name Must Match Bus ID

Destination patterns match against the Bus ID, not automatically inferred from deployment names, Kubernetes Services, or Eureka service IDs. If the actual ID is set to <code>orders:pod-a</code>, the pattern <code>orders-service:**</code> will not match.

During design, pick a single convention, for example:

~~~text
<application-name>:<environment>:<instance-id>
~~~

Then configure all replicas with the same convention. Patterns organized by service and environment are easier to read and audit.

## 5. Sending Events to a Specific Instance

When running a canary or handling a faulty replica, use a pattern matching that exact instance's Bus ID.

Given the ID list above, you can send:

~~~http
POST /actuator/busrefresh/orders-service:8082:pod-b
~~~

This is an exact target if the instance currently has ID <code>orders-service:8082:pod-b</code>. If IDs are auto-generated, read the active value from logs or safe diagnostic information instead of guessing from ports.

Important considerations:

- Ensure the ID is unique on the Bus.
- Confirm the instance is still running and connected to the broker.
- Verify the destination matches exactly one ID.
- Watch logs and metrics for that specific instance after sending.
- If the instance was replaced or restarted and its ID changed, update the target before resending.

Targeting one instance is well suited to testing new configuration on a canary. Once that instance passes checks, you can expand to the service group or the whole system.

## 6. PathMatcher and How to Read Destination Patterns

Spring Cloud Bus uses pattern matching for destinations. Common examples follow Ant-style wildcards:

| Pattern | Intended Meaning |
|---|---|
| <code>**</code> | Any Bus ID |
| <code>orders-service:**</code> | Every instance under prefix <code>orders-service</code> |
| <code>orders-service:prod:**</code> | Every orders instance in prod if IDs follow this convention |
| <code>orders-service:8082:pod-b</code> | Exact ID of a single instance |

In a pattern, <code>*</code> typically matches within a single segment, whereas <code>**</code> can match the remainder across multiple segments. Because Bus IDs are typically delimited strings like <code>:</code>, test patterns against the exact `PathMatcher` and ID structure of the running version.

Do not treat example patterns as regular expressions. Do not use regex syntax like <code>.*</code> unless your application's matcher mechanism is explicitly configured to support it.

A routing test should verify both cases:

- **Positive match:** intended IDs are selected.
- **Negative match:** out-of-scope IDs do not process the event.

This is especially important with broad patterns like <code>orders-service:**</code> or <code>**</code>.

## 7. Destination Patterns Differ from Broker Exchange/Topic Names

Spring Cloud Bus requires a message broker to transmit events. Depending on dependencies, the broker may be RabbitMQ or Kafka.

Illustrative configuration:

~~~yaml
spring:
  cloud:
    bus:
      destination: springCloudBus
~~~

<code>spring.cloud.bus.destination</code> specifies the physical destination name that the Bus uses on the broker for the given binder and version—for example, an exchange or topic. It is not the pattern selecting which applications process an event.

Two layers must be kept distinct:

| Concept | Example | Purpose |
|---|---|---|
| Broker destination | <code>springCloudBus</code> | Where messages are published/consumed on the broker |
| Bus ID | <code>orders-service:8082:pod-b</code> | Identity of one instance |
| Event destination pattern | <code>orders-service:**</code> | Selects which instances process the event |

If you rename the broker destination, all applications joining the same Bus must be configured compatibly so they communicate over the right broker destination. If a group of clients listens to a different topic, they will not receive events even when the destination pattern is right.

Conversely, if the broker destination matches but the pattern does not match the Bus ID, the message may arrive at the application yet the application takes no action.

### Examples with RabbitMQ and Kafka

With RabbitMQ, the Bus typically uses an exchange to fan out or route messages according to binder configuration. With Kafka, the Bus typically uses a topic that instances subscribe to. Physical names, exchange types, consumer groups, and binder settings depend on the starter and version.

Do not manually create a separate queue per Bus ID just to target a single instance. Instance selection is performed by Bus event destination matching; broker topology must still follow the model expected by the Spring Cloud Bus binder.

## 8. Using Destinations with busrefresh and busenv

Spring Cloud Bus can publish several types of remote events. Two common endpoints are:

- <code>POST /actuator/busrefresh</code>: instructs clients to refresh configuration.
- <code>POST /actuator/busenv</code>: broadcasts an `Environment` change, such as updating a property on selected instances.

You can combine a destination with each endpoint if your version provides the corresponding path mapping:

~~~http
POST /actuator/busrefresh/orders-service:**
POST /actuator/busenv/orders-service:prod:**
~~~

<code>busrefresh</code> normally causes clients to re-fetch configuration from Config Server and refresh supported components. <code>busenv</code> sends an `Environment` change over the Bus; it does not replace configuration governance in Git and should be used cautiously because it can create state diverging from the canonical configuration source.

With <code>busenv</code>, verify exact key, value, scope, and persistence behavior for your version. Do not use this endpoint to transmit secrets or sensitive data in the payload.

Endpoints and exposure behavior can vary across Spring Cloud versions. Verify the actual registered Actuator endpoints before integrating them into automation.

## 9. Choosing Scope by Operational Goal

Not every change needs a broadcast.

| Scenario | Scope to Consider | Reason |
|---|---|---|
| Changing a parameter belonging only to orders | <code>orders-service:**</code> | Does not affect other applications |
| Testing a candidate on one replica | Exact ID of the canary | Limits test blast radius |
| Changing shared configuration used by all apps | <code>**</code> after testing | Needs broad rollout |
| One replica has drifted configuration | Exact ID of that replica | Targeted remediation |
| Change applies only to orders production | <code>orders-service:prod:**</code> | Does not touch staging |
| Changing broker or Bus topology | Separate infrastructure rollout plan | All participants must remain compatible |

A safe strategy is expanding scope gradually:

1. Send to one canary instance.
2. Verify refresh and business flows.
3. Send to remaining replicas of the service.
4. Monitor errors and config versions.
5. Broadcast system-wide only when the change truly applies to everything.

If a change carries high risk, do not use a broadcast as the first step.

## 10. Configuring IDs and Broker in Applications

Configuration example for an orders instance:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      id: "${spring.application.name}:${server.port}:${INSTANCE_ID}"
      destination: springCloudBus
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: ${BUS_USERNAME}
    password: ${BUS_PASSWORD}
~~~

In this example:

- <code>spring.application.name</code> identifies the service.
- <code>spring.cloud.bus.id</code> identifies the instance.
- <code>spring.cloud.bus.destination</code> picks the physical destination on the broker.
- RabbitMQ properties define the broker connection.

Each replica must have a different <code>INSTANCE_ID</code>. When running multiple applications across multiple environments, include the environment in the ID so patterns can scope to the intended group.

With Kafka, broker and binder properties differ; the Bus ID and destination pattern logic remain the Bus's logical routing layer.

Do not write real usernames/passwords into committed configuration files. Use a secret manager, environment variables, or the platform's credential injection mechanism. In production, broker connections should use TLS and ACLs restricting publish/consume permissions as needed.

## 11. Enabling and Securing Bus Endpoints

To invoke endpoints over HTTP, the application needs the appropriate Bus dependency—such as the RabbitMQ or Kafka Bus starter—along with Actuator.

Example exposing required endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh,busenv
~~~

Exposing endpoints does not mean they are protected. Configure Spring Security so only authorized operator accounts or service accounts can invoke POST endpoints.

Required safeguards:

- Expose Bus endpoints only on the administrative network or via an internal gateway.
- Require strong authentication and a dedicated role for refreshes.
- Separate system-wide broadcast permissions from single-service targeting permissions.
- Validate destination patterns against an allowlist if exposed through an external orchestration API.
- Audit caller, timestamp, endpoint, destination, and event ID.
- Protect the broker with TLS, authentication, and ACLs.
- Do not log tokens, passwords, or secret payloads.

Permission to call <code>/actuator/busrefresh/**</code> can impact many services. Restrict privileges according to least privilege and require approval for wide-scope broadcasts.

## 12. Asynchronous Events: Successful Send Does Not Equal Successful Processing

When the endpoint receives a request, the application publishes an event onto the Bus. The broker receives and distributes the message according to configured topology. Instances receive the message and match the destination. Therefore, a successful HTTP response from the endpoint only confirms the emit step was accepted under the current mechanism; it does not prove all target instances refreshed successfully.

What can happen:

- An instance is stopped or disconnected from the broker.
- The broker retries or redelivers a message.
- An instance receives the event but Config Server refresh fails.
- An instance refreshes successfully, yet a recreated bean or resource fails on the next request.
- Replicas process the event at different times.

Therefore, monitor outcomes per instance:

- Bus ID and application name.
- Event ID or correlation ID if present.
- Destination pattern.
- Loaded config label/commit.
- Event receipt timestamp and refresh outcome.
- Errors during property binding or bean instantiation.
- Readiness and business metrics after refresh.

If full confirmation is required, build an acknowledgement or rollout-state tracking mechanism at the operations layer. Do not assume Spring Cloud Bus provides a built-in synchronous completion report across all instances.

## 13. Diagnosing When Destinations Fail to Reach the Right Target

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No instance processes event | Wrong broker destination or no consumers | Inspect connections, topic/exchange, and binder logs |
| All apps refresh when only one service intended | Pattern too broad or Bus IDs do not follow convention | Record actual IDs and test `PathMatcher` |
| No instance in the target service is selected | Pattern prefix does not match Bus ID | Compare <code>spring.cloud.bus.id</code> with destination |
| Specific instance misses target | Wrong ID, instance restarted, or duplicate ID | Fetch current ID from that exact replica |
| Event reaches broker but no action occurs | Destination mismatch or unsupported event type | Check matcher and event type |
| Some replicas refresh, others do not | Broker disconnect, consumer error, or replica unready | Inspect per-instance status |
| Endpoint returns 401/403 | Missing permission or invalid token | Check security policy |
| Endpoint returns 404 | Endpoint not enabled/exposed or path mapping differs by version | Check dependencies and Actuator mappings |
| Refresh processed yet flow still errors | New config invalid or bean does not support refresh | Inspect config version, binding, and resource lifecycle |

Follow this investigation order:

1. Confirm the endpoint and event type are enabled.
2. Confirm the emitting application is connected to the broker.
3. Confirm all participants use the same broker destination.
4. Retrieve actual Bus IDs of target instances.
5. Check whether the pattern matches those exact IDs.
6. Inspect event-receipt and refresh logs on each instance.
7. Compare Config Server label/commit with effective values after refresh.

Do not use a single successful call on the emitting node as proof that all target nodes processed the event.

## 14. Complete Example: Canary, Service, Then System-Wide Refresh

Suppose instances have IDs:

~~~text
orders-service:prod:pod-a
orders-service:prod:pod-b
inventory-service:prod:pod-c
billing-service:prod:pod-d
~~~

**Step 1: Canary one orders instance**

~~~http
POST /actuator/busrefresh/orders-service:prod:pod-a
~~~

Verify `pod-a` loaded the right label and business flows work.

**Step 2: Expand to orders production**

~~~http
POST /actuator/busrefresh/orders-service:prod:**
~~~

Monitor both `pod-a` and `pod-b`, confirming both run the expected configuration version.

**Step 3: Broadcast system-wide if the change is shared configuration**

~~~http
POST /actuator/busrefresh/**
~~~

Monitor `orders`, `inventory`, and `billing`. If the change belongs only to `orders`, stop at Step 2; no broadcast is needed.

This example assumes Bus IDs are configured consistently per convention. Before running in production, verify destination paths, `PathMatcher` behavior, endpoint mappings, and operator permissions for the Spring Cloud version you use.

## 15. Destination Design and Operations Checklist

- [ ] Every instance has a unique Bus ID within the system.
- [ ] Bus IDs follow a clear application prefix and replica identifier convention.
- [ ] Actual IDs have been verified rather than assuming a default structure.
- [ ] Destination patterns are clearly distinguished from broker <code>spring.cloud.bus.destination</code>.
- [ ] Tested pattern <code>**</code>, service-level patterns, and exact IDs.
- [ ] Confirmed <code>busrefresh</code>/<code>busenv</code> endpoints and path mappings for your version.
- [ ] Selected the smallest scope appropriate for the change.
- [ ] Canary is refreshed and verified before expanding scope.
- [ ] Broker has TLS, authentication, and proper ACLs.
- [ ] Actuator POST endpoints are open only to authorized operator identities.
- [ ] Caller, destination, event, and timestamp are audited.
- [ ] Per-instance processing outcomes are monitored; do not rely solely on the emitting node's HTTP response.
- [ ] Plans exist for offline instances, event retries, and failed refreshes.
- [ ] Secrets are never transmitted or logged in event payloads.

Spring Cloud Bus allows sending the same event type to different scopes using destination patterns: the entire system, a service's instance group, or a single instance. For reliable routing, configure unique Bus IDs per convention, keep the broker destination consistent across participants, and verify patterns match runtime IDs. Combining canary rollouts, endpoint security, and per-instance outcome tracking ensures refresh events target the right scope and remain verifiable after dispatch.
