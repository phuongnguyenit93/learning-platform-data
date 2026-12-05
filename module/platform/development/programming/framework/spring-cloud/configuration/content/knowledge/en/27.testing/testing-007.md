# Testing Multi-Instance Bus Refresh and Destinations

Spring Cloud Bus broadcasts management events across multiple Spring Boot instances via a message broker. When testing a cluster of Config Clients, you must verify that the intended instances receive the refresh, all instances of the same service update when targeting by service destination, and out-of-scope services remain unaffected. A test that only checks whether the endpoint returns HTTP 200 is insufficient: Bus delivers events asynchronously, and each client still has to reload configuration and apply the new values.

This article builds a test scenario with multiple replicas of `orders-service` and one replica of `payment-service`. It focuses on service IDs, destination patterns, shared brokers, the `/actuator/busrefresh` endpoint, verifying results per instance, and troubleshooting missed events.

## 1. Multi-Instance Testing Architecture

A minimal test environment should include:

- A Config Server or mock configuration source serving the current revision.
- Two instances of the same Config Client, e.g., `orders-service`.
- One instance of a different service, e.g., `payment-service`.
- A shared message broker such as RabbitMQ or Kafka.
- A management point authorized to invoke the Bus endpoint.
- A way to read a release ID or test value on each instance.

~~~mermaid
flowchart TD
    OP[Operator / Integration Test] -->|POST busrefresh destination| O1[orders-service instance A]
    O1 -->|publish event| B[Spring Cloud Bus / Broker]
    B --> O1
    B --> O2[orders-service instance B]
    B --> P1[payment-service instance A]
    O1 -->|fetch config| CS[Config Server]
    O2 -->|fetch config| CS
    P1 -->|fetch config| CS
    O1 --> V1[Verify release ID]
    O2 --> V2[Verify release ID]
    P1 --> V3[Verify release ID]
~~~

All instances participating in a Bus must connect to the same broker and same bus destination. When an event is published, receiving nodes match the destination pattern against their own service ID. Only nodes matching the destination process the refresh; non-matching nodes ignore that event.

Use a dedicated integration test environment with test brokers and a test Config Server. Never send test events to a production broker or expose management endpoints publicly.

## 2. Dependencies and Basic Configuration

Each application participating in the Bus requires a Spring Cloud Bus starter, Actuator, and Config Client if fetching configuration from Spring Cloud Config Server. Maven example with RabbitMQ:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

If using Kafka, replace `spring-cloud-starter-bus-amqp` with `spring-cloud-starter-bus-kafka`. Do not include both starters if the application uses only one transport. Manage versions through a Spring Cloud BOM compatible with the project's Spring Boot version.

Example Config Client configuration:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: test
  config:
    import: "configserver:http://config-server:8888"
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
~~~

Config Server also needs the Bus starter and broker connection if it is the component publishing events. All nodes must use the same broker, appropriate credentials, and consistent Bus destination configuration. With Kafka, configure `spring.kafka.bootstrap-servers` and matching security settings instead of RabbitMQ.

The `busrefresh` endpoint must be exposed on the application receiving the command. Only expose endpoints that are truly necessary; in this example, `env`, `busenv`, or `busshutdown` are not opened because the test only needs refresh.

## 3. Service ID Must Be Unique per Instance

Spring Cloud Bus identifies each instance by a service ID. This value can be set directly via `spring.cloud.bus.id`. If unset, the default ID is generated from environment metadata, typically in the form:

~~~text
app:index:id
~~~

Where:

- `app`: application name, usually taken from `spring.application.name`.
- `index`: instance index, which may come from `spring.application.index`, local/server port, or platform metadata.
- `id`: platform-provided instance ID or a random value.

Example of three instances:

| Instance | Service ID |
| --- | --- |
| orders replica A | `orders-service:0:orders-a` |
| orders replica B | `orders-service:1:orders-b` |
| payment replica A | `payment-service:0:payment-a` |

In a test environment, you can set explicit IDs so destinations are predictable:

~~~yaml
spring:
  cloud:
    bus:
      id: ${spring.application.name}:${BUS_INSTANCE_INDEX}:${BUS_INSTANCE_ID}
~~~

Each process must receive distinct `BUS_INSTANCE_INDEX` and `BUS_INSTANCE_ID` values. For example:

~~~text
# orders replica A
BUS_INSTANCE_INDEX=0
BUS_INSTANCE_ID=orders-a

# orders replica B
BUS_INSTANCE_INDEX=1
BUS_INSTANCE_ID=orders-b
~~~

Do not copy the same `spring.cloud.bus.id` to all replicas. Duplicate IDs prevent Bus from distinguishing sender and receivers properly; Spring documentation warns that instances sharing the same ID may cause events not to be processed as expected. If using `spring.application.index` instead of custom IDs, index values must also differ across replicas.

## 4. Which Instances Does a Destination Select?

The Bus endpoint accepts the destination as the path segment after the endpoint name. The destination is matched against service IDs using Spring's `PathMatcher`, with a colon `:` as the separator.

There are three common scopes:

| Scope | Destination | Endpoint Example |
| --- | --- | --- |
| All nodes participating in Bus | No destination passed | `POST /actuator/busrefresh` |
| One specific instance | Full service ID | `POST /actuator/busrefresh/orders-service:0:orders-a` |
| All instances of one service | Pattern ending in `:**` | `POST /actuator/busrefresh/orders-service:**` |

With the IDs from the previous table:

- `orders-service:0:orders-a` matches only replica A.
- `orders-service:**` matches both replicas of `orders-service`.
- `payment-service:**` matches `payment-service` instances.
- Omitting the destination broadcasts refresh to all applications participating in Bus.

`**` acts as a wildcard for the remainder of the service ID. Because colon is the separator, the pattern `orders-service:**` scopes by the leading application name regardless of index or instance ID.

The destination is a Bus-side event filter, not a direct HTTP address to each pod. Operators do not need to call each instance individually when targeting all replicas of a service.

## 5. Testing Refresh of Exactly One Instance

Suppose Config Server returns `config.release-id=release-test-2` for `orders-service`, while clients are currently running `release-test-1`.

Call the full targeted endpoint:

~~~bash
curl --fail --silent --show-error -X POST \
  "http://orders-service-admin:8080/actuator/busrefresh/orders-service:0:orders-a"
~~~

After the event is processed, expected state:

| Instance | Release ID Before | Release ID After |
| --- | --- | --- |
| `orders-service:0:orders-a` | `release-test-1` | `release-test-2` |
| `orders-service:1:orders-b` | `release-test-1` | `release-test-1` |
| `payment-service:0:payment-a` | `release-test-1` | Unchanged |

This table assumes Config Server has updated configuration for `orders-service` and `payment-service` is unchanged. If the endpoint is invoked on an instance belonging to the target group itself, the sending instance may also be a node matched by the destination; account for it in the expected result set.

After sending the command, do not check the result immediately with a single request. Wait within a finite timeout and read the release ID on each instance. Bus delivers events asynchronously, so update timing can vary across nodes.

## 6. Testing Refresh of an Entire Service

To refresh all replicas of `orders-service`, use the pattern:

~~~bash
curl --fail --silent --show-error -X POST \
  "http://orders-service-admin:8080/actuator/busrefresh/orders-service:**"
~~~

Expected results:

| Instance | Matches Destination? | Expected Result |
| --- | --- | --- |
| `orders-service:0:orders-a` | Yes | Loads new revision |
| `orders-service:1:orders-b` | Yes | Loads new revision |
| `payment-service:0:payment-a` | No | Keeps old revision |

This is the most important test for verifying service-level patterns. If only one `orders` replica refreshes, check whether the other replica's ID has the `orders-service:` prefix and whether it is connected to the same broker and bus destination.

If `payment-service` also refreshes, verify that the destination was passed properly. A common mistake is leaving the destination empty or using an overly broad pattern like `**`, causing every application to receive the event.

## 7. Testing Bus-Wide Broadcast

When destination is omitted, Bus broadcasts refresh to every participating node:

~~~bash
curl --fail --silent --show-error -X POST \
  "http://bus-admin:8080/actuator/busrefresh"
~~~

Expect both `orders-service` and `payment-service` to reload their Environment. Only use broadcast when a change truly applies across all applications or when there is a clear operational reason.

Do not use broadcast as the default choice for a service-specific change. Wide events increase load on Config Server and the broker, and can trigger unintended runtime changes outside the desired scope.

## 8. Distinguishing busrefresh from Local Refresh

| Endpoint | Scope | Purpose |
| --- | --- | --- |
| `POST /actuator/refresh` | One application instance | Refreshes Environment and supported beans on that single instance |
| `POST /actuator/busrefresh` | All nodes on the Bus | Broadcasts a refresh event across the entire Bus |
| `POST /actuator/busrefresh/{destination}` | Nodes matching destination | Broadcasts a targeted refresh event |

Bus refresh clears the `RefreshScope` cache and rebinds `@ConfigurationProperties` beans via Spring Cloud Context. It does not automatically restart every singleton or replace all runtime resources. Beans holding values in fields, connection pools, or self-managed clients may require a dedicated update mechanism.

A successful `busrefresh` request only indicates that the endpoint accepted the request to publish the event. It is not an acknowledgment that all clients have fetched configuration and all beans have applied the new values. Each instance must be checked after publishing the event.

## 9. Preparing Data to Verify Results

Do not use passwords or secrets to prove a refresh occurred. Add a non-sensitive property to test configuration:

~~~yaml
config:
  release-id: release-test-2

orders:
  feature:
    banner: "config-test-2"
~~~

In a test environment, you can read the property on each client via Actuator:

~~~bash
curl --fail --silent --show-error \
  "http://orders-a:8081/actuator/env/config.release-id"

curl --fail --silent --show-error \
  "http://orders-b:8082/actuator/env/config.release-id"

curl --fail --silent --show-error \
  "http://payment-a:8083/actuator/env/config.release-id"
~~~

For the commands above to work, the integration-test profile needs to expose `env` as well, e.g., `management.endpoints.web.exposure.include: health,info,busrefresh,env`. Only open this endpoint in isolated, authenticated test environments. In production, prefer a health contributor or metric that returns only the release ID; do not broadly expose Environment just to test Bus.

The `env` endpoint can reveal configuration details. Only expose it in test environments or administrative networks, enable authentication/authorization, and keep sanitization enabled. In production, prefer a health contributor or metric returning only an approved release ID.

If you want to verify bound beans, expose `configprops` in tests or create a test-only endpoint returning only non-sensitive values. Never return the full Environment or beans containing secrets.

## 10. Multi-Context Integration Test Scenario

You can run three application contexts inside one integration test or as three separate processes:

- Context A: `orders-service:0:orders-a`.
- Context B: `orders-service:1:orders-b`.
- Context C: `payment-service:0:payment-a`.

The contexts share a RabbitMQ Testcontainer or Kafka Testcontainer. The test Config Server returns a release ID per application. Once all three contexts connect to the broker, the test invokes the `busrefresh` endpoint with a specific destination.

A sequential test flow:

1. Start the broker.
2. Start the test Config Server with release 1 configuration.
3. Start the three client contexts and wait for health/readiness of all three.
4. Confirm all three instances are using release 1.
5. Update `orders-service` configuration in the test backend to release 2.
6. Call `/actuator/busrefresh/orders-service:0:orders-a`.
7. Wait for `orders-a` to reach release 2; confirm `orders-b` and `payment-a` remain on release 1.
8. Call `/actuator/busrefresh/orders-service:**`.
9. Wait for both `orders` instances to reach release 2; confirm `payment-a` is unchanged.
10. Update shared configuration, invoke broadcast without destination, and verify all nodes receive the new value.
11. Stop contexts and broker cleanly so subsequent tests do not receive stale events.

If the test uses a Git backend, update the repository and ensure Config Server sees the new revision before sending the refresh event. If Config Server still returns release 1, Bus may work properly while clients still receive the old value.

## 11. Example Asynchronous Check with Awaitility

Because Bus processes events asynchronously, tests should wait for the final condition instead of sleeping for a fixed duration. Illustrative example with a helper reading each instance's release ID:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import static org.awaitility.Awaitility.await;

class BusDestinationIntegrationTest {

    private final ConfigTestClient client = new ConfigTestClient();

    @Test
    void refreshOnlyTheTargetedOrdersInstance() {
        client.updateConfig("orders-service", "release-test-2");

        client.postBusRefresh(
                "http://bus-admin:8080",
                "orders-service:0:orders-a");

        await().atMost(Duration.ofSeconds(30)).untilAsserted(() -> {
            assertThat(client.releaseId("http://orders-a:8081"))
                    .isEqualTo("release-test-2");
            assertThat(client.releaseId("http://orders-b:8082"))
                    .isEqualTo("release-test-1");
            assertThat(client.releaseId("http://payment-a:8083"))
                    .isEqualTo("release-test-1");
        });
    }
}
~~~

`ConfigTestClient` is a test helper responsible for updating the backend, calling the authenticated endpoint, and reading the release ID from a test-only endpoint. This is an illustrative scaffold, not a built-in Spring Cloud Bus class. Configure the helper to hit the right URLs and check response statuses.

For the service-wide test, change the destination to `orders-service:**` and expect both `orders-a` and `orders-b` to move to the new revision. For broadcast, omit the destination and expect all three instances to move to the new revision.

Do not use `Thread.sleep()` to guess when events arrive. Awaitility waits for a condition with a defined timeout and reports contextual errors if the cluster does not converge.

## 12. Checking Duplicate IDs and Mismatched Destinations

Two configuration mistakes can cause destination tests to fail:

**Duplicate IDs**

If two replicas both declare `spring.cloud.bus.id=orders-service:0:orders-a`, Bus cannot distinguish them as two separate nodes. Inspect the runtime configuration of each process, not just shared YAML files.

**Mismatched destinations**

If an instance has ID `orders-service:1:orders-b` but the test sends `orders:*`, the pattern may fail to match the actual service ID. Destinations must be constructed from the IDs that each instance actually registers on the Bus.

You can log the registered service ID at startup or expose a non-sensitive diagnostic value. Do not log broker passwords or tokens when enabling debug logging for investigation.

## 13. Checking the Broker and Event Delivery Path

When an event does not reach the intended instance, check in order:

1. Do Config Server/clients have the corresponding Bus starter on the classpath?
2. Are all nodes connected to the same RabbitMQ/Kafka cluster?
3. Do nodes share the same Bus destination and environment configuration?
4. Does the broker show active connections/consumers/subscriptions for the instances?
5. Are there authentication, TLS, virtual host, topic ACL, or network errors?
6. Is each instance's service ID unique?
7. Does the destination pattern accurately match the IDs?
8. Did the client receive the event, yet fail to fetch from Config Server?

With RabbitMQ, inspect connections, channels, exchanges, and queues matching the topology created by the binder. With Kafka, inspect topics, consumer groups, partition assignments, and consumer lag. Specific resource names depend on the binder and Spring Cloud Stream version; do not hardcode topology assumptions without checking the actual broker.

You can temporarily disconnect one client in a test environment to verify the system detects the unconverged instance. After reconnecting, check whether the client receives missed events or needs an explicit refresh. Do not assume every broker or consumer configuration retains events long enough for an offline instance.

## 14. Verifying Events Are Processed Only Within Scope

Do not only count HTTP requests to the endpoint. A single event broadcast can be received by many nodes, with each node deciding whether to process or ignore it based on the destination. Verify:

- Targeted nodes update their release ID.
- Nodes outside the destination do not change their release ID.
- Nodes of other services are unaffected by a service-scoped pattern.
- One event does not cause the application to execute business logic repeatedly by accident.
- Refresh can be called repeatedly without corrupting state or causing dangerous side effects.

Bus refresh is primarily a configuration reload operation. If custom application listeners perform side effects on Environment changes, those listeners must be designed to be idempotent. Tests should not assume the broker guarantees exactly-once execution for all business behavior.

## 15. Securing Bus Endpoints in Testing and Production

The `busrefresh` endpoint can change the behavior of one or many instances. Only expose it and permit calls from authorized operational identities.

Example exposing only `health`, `info`, and `busrefresh`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
~~~

Required safeguards:

- Protect the endpoint with Spring Security or an administrative gateway.
- Restrict access by administrative network and service identity.
- Use TLS for HTTP and broker connections.
- Grant least-privilege broker permissions for publishers/consumers.
- Audit the caller, timestamp, destination, and target release ID.
- Never log `Authorization` headers, broker credentials, or secrets in the Environment.
- Do not expose `busenv` or `busshutdown` unless the problem genuinely requires them.
- Never use test-only endpoints to read full configuration in production.

The broader the destination pattern, the larger the blast radius. Before broadcasting across the entire Bus, identify participating services and confirm the change applies to all of them.

## 16. Suggested Test Case Table

| ID | Scenario | Destination | Outcome to Verify |
| --- | --- | --- | --- |
| BUS-01 | Single instance within a service | `orders-service:0:orders-a` | Only `orders-a` changes release ID |
| BUS-02 | All replicas of one service | `orders-service:**` | `orders-a` and `orders-b` update; `payment` stays unchanged |
| BUS-03 | Bus-wide broadcast | No destination | All instances update |
| BUS-04 | Unmatched destination | `unknown-service:**` | No instance in the cluster changes |
| BUS-05 | Duplicate ID | Two nodes with same bus ID | Test detects invalid ID configuration |
| BUS-06 | One client disconnected from broker | By service or instance | Flags node that missed event; verifies recovery |
| BUS-07 | Config Server lacks new revision | By service | Event may arrive but client still reads old revision; test fails against expected release |
| BUS-08 | Bean does not support refresh | By instance | Environment changes yet runtime assertion detects stale value in bean |
| BUS-09 | Broker rejects authentication | Broadcast | Publish/consume failure is recorded |
| BUS-10 | Duplicate event delivery | Same destination | Final configuration is correct with no dangerous duplicate side effects |

Test BUS-04 requires understanding the scope: the event may be published successfully while zero instances match the destination. The HTTP response from the command-issuing node does not necessarily reflect the number of matching receivers.

## 17. Diagnosing Unexpected Results

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Endpoint returns 404 | Actuator or `busrefresh` is not exposed | Check dependencies and exposure include list |
| Endpoint returns 401/403 | Security policy rejected the call | Check authentication/authorization |
| Endpoint succeeds but no node updates | Destination mismatch or event did not reach broker | Check bus IDs, broker, and logs |
| One replica does not refresh | Duplicate ID, broker disconnect, or node offline | Verify the instance's service ID and connection |
| Other service also refreshes | Destination omitted or overly broad pattern | Check the path sent to the endpoint |
| Client receives event but values stay unchanged | Config Server lacks new revision or wrong label | Query the Environment endpoint directly |
| Environment updates but bean stays stale | Bean does not support rebind/RefreshScope | Check bean lifecycle or restart |
| Local test passes but cluster fails | Local processes use distinct ports while cluster sets fixed ID | Configure unique ID per replica |
| Flaky test results | Assertion runs before event completes | Use Awaitility with an appropriate timeout |

When diagnosing, trace the event path: endpoint → publish → broker → receiver → destination match → Config Server fetch → bean/runtime apply. Each step should have correlation logs or metrics to see where the event stopped.

## 18. Testing and Operational Principles

- Run at least two replicas of the same service and one instance of a different service to test scoping.
- Assign a unique service ID to each instance.
- Use the same broker and Bus destination for nodes in the same cluster.
- Test exact instance IDs, service-level wildcards, and Bus-wide broadcasts.
- Update the revision on Config Server before publishing the refresh.
- Verify results on each instance using a non-sensitive release ID.
- Use Awaitility or polling with timeouts instead of fixed sleeps.
- Verify nodes outside the destination retain their previous state.
- Separate fetch failures, event delivery failures, and bean refresh failures.
- Protect Actuator endpoints, broker credentials, and configuration data.
- Never treat HTTP 200 as proof that all instances have converged.

Multi-instance Bus testing must prove both directions: targeted instances received and applied the refresh, and out-of-scope instances were unaffected. Unique service IDs let Bus distinguish nodes; destination patterns limit event scope; the broker transports events; Config Client fetches configuration and updates beans according to supported lifecycles. By verifying each instance via a release ID and awaiting convergence within a defined timeout, teams can rely more confidently on selective configuration refresh in multi-replica Spring Boot systems.

## References

- [Spring Cloud Bus – Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html)
- [Spring Cloud Bus – Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Bus – Quickstart](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html)
