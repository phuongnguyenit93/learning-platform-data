# Notifying via Spring Cloud Bus When Supported by the Release

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, Spring Cloud Bus is a way to deliver configuration update notifications through a broker instead of having the watcher call HTTP on every instance. This approach is useful when the system already operates messaging infrastructure and wants a single management event channel across many instances.

The condition "when supported by the release" is critical. A profile name appearing in one version's documentation does not prove a watcher image of another version includes the same implementation, binder, or recipient selection rules.

This lesson uses **Spring Cloud Kubernetes 5.1.0** watcher as a concrete baseline and selects RabbitMQ for the primary flow. Spring Boot, Spring Cloud Bus, and Spring Cloud Stream versions in the application must be managed by a compatible BOM; component project version numbers may differ.

## 1. Checking Release Capabilities Before Configuring

Verify both the deployed artifact and the receiving application's libraries:

| Item | Required Evidence |
| --- | --- |
| Watcher includes messaging implementation | Version-matched documentation and implementation in the artifact |
| Supported profile | Profile name, bean creation conditions, and accompanying settings |
| Packaged binder | Rabbit or Kafka dependency actually present in the image/JAR |
| Receiving app includes Bus | Matching starter in the application's dependency graph |
| Version compatibility | Dependency set governed by the chosen release train/BOM |
| Routing rules | Destination address construction rules and how recipients match Bus IDs |
| Update strategy | Configuration refresh vs. application shutdown |

At milestone 5.1.0, the watcher POM declares both the Bus AMQP and Bus Kafka starters. This is evidence for that version's source artifact, not for every custom image. See [Watcher POM at tag v5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/pom.xml).

Two bundled profiles have notable contents:

| Watcher Profile | Configuration Activated in Reference Build |
| --- | --- |
| `bus-amqp` | Enables Bus and sets default binder to `rabbit` |
| `bus-kafka` | Enables Bus and sets default binder to `kafka` |

You can inspect [application-bus-amqp.yaml](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application-bus-amqp.yaml) and [application-bus-kafka.yaml](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application-bus-kafka.yaml) directly.

Setting `SPRING_PROFILES_ACTIVE=bus-amqp` on an artifact lacking the matching profile or dependencies does not magically add a messaging implementation. In particular, the watcher's profile and the business application's dependencies must be configured separately.

If the release in use lacks a supported Bus path, choose HTTP or a rollout according to requirements. Do not copy properties from a newer version onto an older image and treat successful startup as proof the feature works.

## 2. Bus Transports the Signal; the Application Still Must Read the Source

Conceptual flow:

```mermaid
sequenceDiagram
    participant K as Kubernetes API
    participant W as Configuration Watcher
    participant B as Broker / Bus
    participant A as orders instance A
    participant C as orders instance B
    W->>K: Watch selected resources
    K-->>W: Resource changed
    W->>B: Publish RefreshRemoteApplicationEvent
    B-->>A: Deliver event per Bus topology
    B-->>C: Deliver event per Bus topology
    A->>A: Check destination and execute refresh
    C->>C: Check destination and execute refresh
    A->>K: Reload source if using API path
    C->>K: Reload source if using API path
```

Spring Cloud Bus uses a broker to link nodes and broadcast management events such as refresh requests. The project provides starters for RabbitMQ and Kafka; see [Spring Cloud Bus: Introduction](https://docs.spring.io/spring-cloud-bus/reference/index.html).

`RefreshRemoteApplicationEvent` does not replace a ConfigMap PropertySource and is not a new configuration store. Upon receiving the request, the application still needs a proper load path, proper read permissions, and a suitable bean update mechanism.

In the reference Bus implementation, `RefreshListener` checks whether the event targets the current instance and then calls `ContextRefresher.refresh()`; it does not make an HTTP call into the application itself. See [RefreshListener](https://github.com/spring-cloud/spring-cloud-bus/blob/v5.0.4/spring-cloud-bus/src/main/java/org/springframework/cloud/bus/event/RefreshListener.java).

Therefore, keep three conclusions separate:

1. The watcher successfully published the event.
2. The instance received and handled the matching event.
3. Business beans/clients adopted the new configuration.

Success at an earlier step does not prove the next step. A healthy broker still will not help an application read a ConfigMap in the wrong namespace or bind a mis-typed value.

## 3. Three Types of "Destination" and Easily Confused Identifiers

| Value | Role | Example |
| --- | --- | --- |
| `spring.cloud.bus.destination` | Middleware channel name used by Bus nodes | `commerce-prod-config-bus` |
| Event destination | Recipient address pattern on an event | `orders-service:**` |
| `spring.cloud.bus.id` | Identifier of a single Bus instance | `orders-service:pod-uid-a` |
| ConfigMap name | Resource read by the application | `orders-service` |
| Kubernetes namespace | Kubernetes resource/API scope | `commerce-prod` |

`spring.cloud.bus.destination` must be configured consistently across publishers and subscribers of the same Bus domain. It is the middleware destination name, not the name of the application to refresh. Broker settings and this property are described in [Spring Cloud Bus: Configuration](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html).

Configuring the watcher with `commerce-prod-config-bus` while the application retains the default destination creates two systems that both connect cleanly to the broker yet never exchange events.

### Bus IDs Must Distinguish Individual Instances

Bus addresses can use colon-delimited segments. When setting IDs manually, keep the leading segment aligned with the application name convention and a trailing segment distinguishing each instance:

```text
orders-service:pod-uid-a
orders-service:pod-uid-b
inventory-service:pod-uid-c
```

The pattern `orders-service:**` matches both `orders` instances in the example. Never assign the same static ID `orders-service` to every replica.

The Bus mechanism also uses IDs to distinguish the sender origin from the receiving instance itself; duplicate IDs can prevent events from being processed as expected. See [Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html).

Do not prepend the namespace to the ID—such as `commerce-prod:orders-service:...`—and still expect an event targeting `orders-service:**` to match unchanged. ID conventions and the watcher's address construction must be designed together.

## 4. Selecting Receiving Applications Per Version Behavior

In the watcher 5.1.0 source code, resource metadata is translated into a set of application names or a label set used to look up applications. Without an application-name annotation, the resource name is the default target. See [KubernetesSourceProvider 5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/KubernetesSourceProvider.java).

Example explicitly selecting `orders-service`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: commerce-prod
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-service"
data:
  app.config.revision: "cfg-21"
  app.banner: "Orders configuration revision 21"
```

The label indicates the resource belongs to the watcher's watched set under default conventions. The annotation selects the notified application; it does not make the application automatically read that ConfigMap unless the application has a matching load source.

### Application-Name Targeting and Broker Distribution Are Two Layers

In tag 5.1.0, `BusRefreshTrigger` publishes an event for each selected application name. With name `orders-service`, Bus destination matching targets instances of that application. See [BusRefreshTrigger](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/BusRefreshTrigger.java) and [PathDestinationFactory](https://github.com/spring-cloud/spring-cloud-bus/blob/v5.0.4/spring-cloud-bus/src/main/java/org/springframework/cloud/bus/event/PathDestinationFactory.java).

Do not assume that broad broker fan-out means every instance refreshes; recipients still filter by event destination. At the same time, do not treat that filtering mechanism as a broker access-control boundary.

Watcher docs provide a general description of broadcasting to Bus instances. When scoping blast radius, inspect the destination-building rule of the exact tag/image and verify the actual recipient set. This lesson uses the application-name behavior of the 5.1.0 codebase as the basis for its examples.

### When Using Label-Based Annotations

The reference version also supports `spring.cloud.kubernetes.configmap.labels`. The watcher uses `ReactiveDiscoveryClient` to look up `ServiceInstance`s, compares labels against metadata, and reduces the result to distinct service IDs.

As a consequence, labels can select **services**, yet the subsequent event is sent by service ID. It does not inherently guarantee that only a canary Pod within that service refreshes. When narrowing down to specific instance subsets, inspect both the discovery step and the final Bus ID pattern.

The main example uses an explicit application name to avoid needing an extra label-based discovery path. That does not mean every Bus setup can disable discovery on the watcher: your chosen targeting feature determines that requirement.

## 5. Configuring the Watcher With RabbitMQ

Assume the illustrative environment already has:

- Namespace `commerce-prod`.
- RabbitMQ at `rabbitmq.messaging.svc.cluster.local`, with virtual host `commerce-prod`.
- ServiceAccount `configuration-watcher` along with required Role/RoleBinding.
- Secret `config-bus-rabbit-watcher` in the watcher's namespace, containing keys `username` and `password`.
- Network paths for the watcher to reach the Kubernetes API and the broker.

Illustrative Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: configuration-watcher
  namespace: commerce-prod
spec:
  replicas: 1
  selector:
    matchLabels:
      app: configuration-watcher
  template:
    metadata:
      labels:
        app: configuration-watcher
    spec:
      serviceAccountName: configuration-watcher
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:5.1.0
          env:
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: SPRING_PROFILES_ACTIVE
              value: bus-amqp
            - name: SPRING_CLOUD_BUS_ID
              value: "configuration-watcher:$(POD_UID)"
            - name: SPRING_CLOUD_BUS_DESTINATION
              value: commerce-prod-config-bus
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: commerce-prod
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHSTRATEGY
              value: refresh
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "5000"
            - name: SPRING_RABBITMQ_HOST
              value: rabbitmq.messaging.svc.cluster.local
            - name: SPRING_RABBITMQ_PORT
              value: "5672"
            - name: SPRING_RABBITMQ_VIRTUAL_HOST
              value: commerce-prod
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: config-bus-rabbit-watcher
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: config-bus-rabbit-watcher
                  key: password
```

This is a Deployment manifest for the illustrative flow, excluding broker provisioning, Secrets, RBAC, or probes. Production pipelines should pin the actual image by verified digest.

`POD_UID` is declared before being referenced in `SPRING_CLOUD_BUS_ID`. The `$(POD_UID)` syntax here is Kubernetes Pod environment variable expansion; it differs from Spring's `${...}` placeholder syntax.

### Explaining Key Choices

| Choice | Purpose |
| --- | --- |
| `bus-amqp` profile | Selects messaging via Rabbit binder in the reference watcher |
| Dedicated Bus destination | Isolates this example's notification domain |
| Bus ID with Pod UID | Distinguishes watcher instances |
| Specific watch namespace | Limits resource scope by design |
| Disable Secrets | Lesson only needs to watch non-sensitive data |
| `refresh-strategy=refresh` | Emits configuration refresh requests |
| 5000 ms delay | Illustrative wait before emitting notifications |
| Credentials from Secret | Avoids placing auth values inside lesson ConfigMaps |

`refresh-strategy=shutdown` is an alternative strategy: it can emit shutdown events instead of refresh. This lesson deliberately picks `refresh`. Reference enums and properties can be inspected at [ConfigurationWatcherConfigurationProperties](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java).

Do not enable both `bus-amqp` and `bus-kafka` in the example and let profile ordering pick the binder. Choose one verified transport.

A 5-second delay is not an SLA or a universal fit for every cluster. With volumes, compare it against how long data takes to reach the application's filesystem. With the API, still measure end-to-end latency rather than inferring from the delay alone.

## 6. Configuring the Receiving Application: Dependencies and Source Reading Path

An `orders-service` application needs its own Bus setup. Add the appropriate dependencies under project dependency management, for example in Maven:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The first dependency provides Bus/Rabbit, the second provides the example's Kubernetes configuration reading path, and the third provides Actuator and related observability infrastructure. Do not hardcode separate versions on each starter when a BOM already manages them.

Bus auto-configuration from classpath and starters is presented in [Spring Cloud Bus: Quickstart](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html).

An application configuration can look like:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  rabbitmq:
    host: rabbitmq.messaging.svc.cluster.local
    port: 5672
    virtual-host: commerce-prod
    username: "${BUS_RABBIT_USERNAME}"
    password: "${BUS_RABBIT_PASSWORD}"
  cloud:
    bus:
      enabled: true
      destination: commerce-prod-config-bus
      id: "${spring.application.name}:${POD_UID}"
    stream:
      default-binder: rabbit
    kubernetes:
      config:
        enabled: true
        name: orders-service
        namespace: commerce-prod
      secrets:
        enabled: false
      discovery:
        enabled: false
      reload:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health
```

Reading ConfigMaps via `spring.config.import: "kubernetes:"` is described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). Do not load the same data simultaneously via both legacy bootstrap and Config Data.

Rabbit connection properties use the `spring.rabbitmq.*` group; see [Spring Boot: AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html). Host, port, and vhost in the lesson are illustrative environment assumptions; add TLS/CA and authentication policies matching the real broker.

The application needs the following variables supplied in its Pod template:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: BUS_RABBIT_USERNAME
    valueFrom:
      secretKeyRef:
        name: config-bus-rabbit-orders
        key: username
  - name: BUS_RABBIT_PASSWORD
    valueFrom:
      secretKeyRef:
        name: config-bus-rabbit-orders
        key: password
```

The application's Secret must exist in the application's namespace. You can use a separate broker account from the watcher and grant permissions matching the actual Bus topology, including publish, consume, or binding-creation operations required by the deployment.

The application still needs Kubernetes permissions to read the ConfigMap via the API. Receiving events from a broker does not grant additional configuration read permissions.

### Why Not Enable Every Kubernetes Feature?

The application in the example only needs to read configuration and receive Bus events. It does not need to enable DiscoveryClient or Spring Cloud LoadBalancer merely to be notified by Bus.

`reload.enabled=false` in the application keeps the example on a single notification path from the watcher via Bus, rather than running an additional watch/reload loop inside every application pod. This is configuration for the receiving app; the watcher has its own configuration.

Disabling the Secrets PropertySource does not prevent Kubernetes from injecting broker credentials via `secretKeyRef`. Supplying environment variables from a Secret and having the application call the Kubernetes API to read Secrets are two separate mechanisms.

### Beans Must Be Capable of Applying Configuration

When Bus triggers a refresh, the application remains subject to Spring Cloud Context limits. Configuration JavaBeans rebind differently from `@RefreshScope` targets; a client that copied a value at initialization time does not update automatically just because a properties bean changed.

Constructor binding/configuration records, non-refreshable DataSources, or AOT/native image constraints must be evaluated per version. See [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

The example has not yet supplied a bean reading `app.banner` and `app.config.revision`. A hands-on application needs a tested refreshable component and a way to observe these two non-sensitive fields.

## 7. Choosing Kafka Instead of RabbitMQ

If the watcher artifact and release train support Kafka, swap the watcher profile to `bus-kafka`. The receiving application uses `spring-cloud-starter-bus-kafka` instead of the AMQP starter and connects to the same chosen Kafka Bus domain.

Illustrative binder configuration for both sides:

```yaml
spring:
  cloud:
    bus:
      destination: commerce-prod-config-bus
    stream:
      default-binder: kafka
      kafka:
        binder:
          brokers:
            - kafka-0.messaging.svc.cluster.local:9092
            - kafka-1.messaging.svc.cluster.local:9092
```

This fragment replaces only the transport section; keep the Bus ID, source reading path, and other application settings.

The `spring.cloud.stream.kafka.binder.brokers` property lists the Kafka binder's brokers. Do not configure only a producer setting and assume consumers and other binder components automatically point to the right cluster. Options are documented in [Kafka Binder Configuration Options](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/config-options.html).

Kafka also requires topic policies, ACLs, SASL/TLS, and accounts per environment. The example does not decide partition counts, replication, or auto-topic-creation permissions for administrators.

### Preserving the Multi-Instance Broadcast Model

Do not arbitrarily place all replicas into a shared competing consumer group for Bus internal bindings. In Spring Cloud Stream's consumer group model, each group receives the data, yet a single message goes to only one member within the same group. See [Consumer Groups](https://docs.spring.io/spring-cloud-stream/reference/spring-cloud-stream/consumer-groups.html).

If you change the topology to competing consumers like a work queue, only one Pod may refresh while the remaining Pods keep old values. Keep the default topology established by Bus, and customize groups/bindings only after proving every target instance receives the required signals.

What must be proven is Bus-wide fan-out per update requirements, not merely "one consumer on the topic received a message."

## 8. Receiving Bus Events Does Not Require Exposing the HTTP Refresh Endpoint

The watcher → broker → Bus listener path does not call `POST /actuator/refresh` on each application. Therefore, you do not have to expose HTTP refresh on every Pod just to receive Bus events.

`/actuator/busrefresh` is a way to **initiate** a refresh via HTTP and publish it onto the Bus. It differs from consumers receiving events from the broker. The [Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html) docs describe this endpoint and its effects.

If manual endpoint testing is needed in an authorized environment, you can expose:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,busrefresh
```

Once the endpoint exists, is permitted by access policy, and has an authorized management route, a PowerShell example is:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/actuator/busrefresh/orders-service:**'
```

Local port 18080 is an example assumption; add authentication per your environment. This command has not been executed in the lesson.

Do not call the endpoint without a destination on a large Bus domain if your test target is only `orders-service`. Moreover, a successful manual `busrefresh` call does not prove the watcher is publishing notifications properly from Kubernetes.

There is no need to use `busenv` to push ConfigMap contents in the illustrative flow. The canonical source remains the resource the application is configured to read; pushing Environment overrides over another channel can obscure which source is effective.

## 9. Namespaces, Broker ACLs, and Kubernetes Permissions Are Different Boundaries

Scoping the watcher by namespace restricts only **which change sources the watcher observes**. It does not create namespaces for events inside the broker.

Suppose two environments both have Bus IDs starting with `orders-service:`, share the same broker/vhost, and use the same Bus destination. An event targeting `orders-service:**` can match instances in both environments. The ConfigMap's namespace name is not automatically prepended to that address pattern.

Watcher documentation also notes that broker connection reach can span beyond Kubernetes namespaces; see [Messaging Implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#_messaging_implementation).

You can design the notification domain across layers:

| Layer | Decision Required |
| --- | --- |
| Kubernetes watch | Which namespaces and resources are observed |
| Watcher API read permissions | Which requests are allowed per enabled implementation |
| Application API read permissions | Which ConfigMaps/Secrets the application needs to reload |
| Broker | Accounts, TLS, vhost/topics, and ACLs |
| Bus destination | Which nodes share the same notification domain |
| Event destination | Which Bus IDs are instructed to process the event |
| Configuration contract | Which application versions can consume the new data |

Distinct destination names help separate flows, but broker ACLs are required to control which principals may publish/consume each stream. Destination filtering on the application side does not replace broker authentication or authorization.

### RBAC Does Not Disappear When Switching to Bus

The watcher still needs permission to observe selected resources. Applications using the API to reload ConfigMaps still need their own read permissions. If metadata-based discovery targeting is used, the watcher also needs permissions to read discovery resources.

Do not apply a get-only Role to a watcher using informers/list/watch just because the target application reads a single ConfigMap by name.

Broker credentials injected via a Secret do not imply the application's ServiceAccount needs API permissions to read all Secrets. Kubernetes can inject values via `secretKeyRef`; permissions for an app calling the API itself are a separate decision.

Refresh notifications can cause many beans or clients to change state. Any principal able to publish onto the Bus domain therefore holds significant operational impact; accounts and network paths for this channel belong in configuration governance design.

## 10. Latency, Duplicate Events, and Temporarily Absent Instances

A single change can pass through several waiting periods:

```text
Time to take effect
  = detecting resource change
  + watcher refreshDelay
  + publishing and distributing via broker
  + reloading source in the application
  + binding/recreating beans
  + point when business components use the new values
```

When using volumes, also account for when data is projected into the Pod. ConfigMap mounts update over time; environment variables from ConfigMaps do not change inside a running process. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

A fixed delay does not prove every Pod has the new file. An early event can cause an application to reload stale data from the file, with no subsequent event arriving when the final data finally appears. Inspect the active mechanism and provide a post-update revision check.

### Do Not Treat Refresh Events as Configuration Snapshots

Suppose a resource transitions sequentially from `cfg-21` to `cfg-22` and then `cfg-23`. When an instance processes a queued notification, it may load the current state `cfg-23`.

Under a "please reload the source" signal model, this can be entirely appropriate. If business logic requires processing every single configuration version strictly in order, a dedicated versioned release protocol is needed; a generic refresh event cannot represent that requirement.

Replaying an old event also does not restore `cfg-21` contents. To roll back data, restore the source or switch to an appropriate snapshot reference and trigger a reload.

### Events Can Arrive Twice or Be Missed

Never build a refresh callback whose business side effects are only allowed to happen once. Reconnects, retries, uncoordinated multiple watchers, or rapid consecutive edits can generate multiple update requests.

Conversely, do not assume an offline Pod will always receive missed notifications upon return. That depends on binder, consumer group, queue/subscription, retention, and broker settings.

Operations needs at least one mechanism to detect revision-drifted instances and bring them back to desired state, such as post-release verification or controlled rollouts. New Pod startup must also load the proper configuration without depending on an event emitted before the Pod existed.

### Scaling Watcher Replicas Requires Version-Appropriate Coordination

The illustrative Deployment sets one replica to keep observation straightforward. If scaling to multiple replicas, verify the exact image's HA/leader election support and the API permissions that mechanism requires.

Adding replicas does not automatically ensure one change emits only one event. Even with publisher-side coordination, receivers must still tolerate duplicate refreshes.

## 11. Verifying From Broker to Effective Configuration

A verification run should include at least two `orders` instances and one non-target application. The goal is to prove both proper fan-out and absence of out-of-scope refreshes.

### Illustrative Verification Sequence

1. Record watcher image, profile, binder, broker/vhost/topic, and Bus destination.
2. Confirm each instance's Bus ID is unique and matches the application name convention.
3. Confirm `orders` A and B are currently using `cfg-21`.
4. Update the illustrative ConfigMap to `cfg-22` and change `app.banner`.
5. Observe the watcher publishing an event with the matching origin/event destination.
6. Observe the Bus consumer on each target instance.
7. Read the revision and banner the application is actually serving.
8. Verify the non-target application does not refresh merely because it shares the transport.
9. Compare restart counts to distinguish refresh from an accidental container restart.

Expected outcome:

| Instance | Event Destination Matches? | Effective Configuration After Check |
| --- | --- | --- |
| `orders` A | Yes | `cfg-22`, new banner |
| `orders` B | Yes | `cfg-22`, new banner |
| `inventory` C | No | Keeps `inventory` config; does not refresh on `orders` event |

This is an expected outcome, not live cluster test output. The application must actively expose revision/banner evidence; a ConfigMap containing `cfg-22` does not prove clients see `cfg-22`.

### Different Types of Confirmation Have Different Meanings

| Evidence | What It Confirms |
| --- | --- |
| Broker accepts publish | Publisher placed the message onto the transport under that mechanism |
| Consumer receives message | A delivery path to the consumer exists |
| Bus event/ack recorded | A Bus processing step occurred under the active observation mechanism |
| Listener starts refresh | Execution reached the refresh path inside the application |
| Effective revision changes | The observed component saw the fresh data |
| Functional test passes | Configuration produced the intended behavior in the tested area |

A broker or Bus ack is not a guarantee that every bean/client applied the update cleanly. Never use published message count as the sole denominator to conclude every Pod updated.

When observing events, log event ID, origin, event destination, recipient Bus ID, Pod, and applied revision. Never log the full Environment, Secret payloads, or broker credentials.

Illustrative Kubernetes inspection commands:

```powershell
kubectl logs -n commerce-prod deployment/configuration-watcher --tail=100
kubectl get pods -n commerce-prod -l app=orders-service -o wide
```

These commands have not been executed here. Watcher logs must be paired with logs/diagnostics from each target Pod; a single call through a Service may hit different Pods.

## 12. Diagnosing Each Stage of the Flow

| Symptom | What to Check |
| --- | --- |
| Watcher starts, yet no Bus publisher exists | Profile, artifact, dependencies, and conditional configuration of the exact version |
| Profile is right, yet binder fails to initialize | Whether binder exists in the image and default binder is selected properly |
| Both sides connect to broker, yet no event reaches app | Whether broker/vhost/cluster and Bus destination match |
| Only one replica updates configuration | Consumer group topology, duplicate Bus IDs, or an unconnected Pod |
| Event arrives, yet recipient ignores it | Whether event destination matches Bus ID, application name, and prefix |
| Resource has label, yet no event is emitted | Watch namespace, RBAC, detector, change condition, and delay |
| Label targeting finds no targets | Discovery metadata, resource read permissions, and selected service ID scope |
| Wrong environment/namespace refreshes | Shared Bus domain, colliding ID prefixes, and missing broker/destination isolation |
| Listener runs, yet revision stays stale | Wrong load source, overrides, un-updated file, or beans/clients caching copies |
| Message received, yet validation fails | Invalid data; transport cannot fix contract violations |
| One change causes multiple refreshes | Multiple watchers, retries, reconnects, or multiple resource events |
| Configured `shutdown` thinking it was refresh | Check `refresh-strategy` and actual remote event type |

If the broker experiences an outage, do not assume the watcher automatically falls back to HTTP. Maintain a supported, tested recovery procedure instead of accidentally letting both HTTP and Bus emit duplicate notifications.

Do not tie broker liveness into application health in a way that restarts every healthy serving application simultaneously simply because the config update channel lost connectivity. Readiness, liveness, and management channel alerts must reflect actual operational policies.

When a new source is invalid, halt rollout of the change, restore a valid dataset, and re-verify revisions and behavior. Bus does not retain a known-good backup for every bean and does not automatically roll back ConfigMaps.

## 13. What Must Be Proven Before Choosing Bus

A thorough test suite should cover:

- Editing a ConfigMap and observing every target replica.
- Checking non-target apps, including identically named apps in other environments if infrastructure is shared.
- Losing broker connectivity and recovering a single instance.
- A Pod created after a change has already occurred.
- Duplicate events and rapid consecutive changes.
- Type-mismatched data or validation failures.
- Consumer received the update yet client has not applied it.
- Rolling back the configuration source and re-verifying all instances.

These are scenarios to run in your environment, not tests already executed in this lesson.

Use this decision table:

| System Condition | Direction to Evaluate |
| --- | --- |
| Well-operated broker already exists and refresh signals must reach many instances | Bus may fit if supported by the exact release |
| No broker exists and recipient scope is small | Weigh Bus operational overhead against the HTTP path |
| Strict coupling between image–config pair and recovery is required | Snapshotted configuration with rollout may fit better |
| Beans/clients do not support safe refresh | Switching transport does not solve lifecycle; use rollout or redesign |
| Cannot prove reception scope by namespace/application | Do not expand the Bus domain yet |

An explainable Bus deployment must identify **which artifact supports it, which transport is chosen, which Bus IDs events target, and which revision each instance applied**. Only from there should you decide whether a broker, discovery, or refresh mechanism is truly needed for running Spring on Kubernetes.
